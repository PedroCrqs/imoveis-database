"""
Sincroniza a descrição dos imóveis com ImovelStatus = 'Disponível'.

Fonte da verdade: o arquivo "Descrição.txt" na pasta apontada por
Imoveis.CaminhoDrive ("Opções Diretas", sincronizada pelo rclone).

Para cada imóvel cuja descrição difere do banco, o script:
  1. copia o arquivo para DRIVE_DIR/imoveis/imovel_{id}/ (armazenamento no Drive);
  2. copia o arquivo para data/imoveis/imovel_{id}/ (pasta local de imóveis);
  3. atualiza Imoveis.Descricao no banco (só depois de as cópias darem certo).

Uso:
    python src/sync_descricoes.py            # dry-run, não altera nada
    python src/sync_descricoes.py --apply    # copia os arquivos e atualiza o banco
"""

import argparse
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import psycopg

from backup import IMOVEIS_DRIVE, IMOVEIS_LOCAL
from database import pool
from repository import get_available_properties, get_drive_path

DESC_FILENAME = "Descrição.txt"


@dataclass
class SyncItem:
    """Represents a non-unchanged property encountered during description sync."""

    property_id: int
    status: str  # "updated" | "missing" | "error"
    detail: str
    source: Path | None = None


@dataclass
class SyncReport:
    """Aggregated summary of a description synchronization run."""

    apply: bool
    total_checked: int = 0
    updated: int = 0
    unchanged: int = 0
    missing: int = 0
    errors: int = 0
    items: list[SyncItem] = field(default_factory=list)


def find_description_file(property_id: int) -> Path | None:
    folder = get_drive_path(property_id)
    if folder is None:
        return None
    candidate = folder / DESC_FILENAME
    return candidate if candidate.is_file() else None


def _apply_property_sync(
    property_id: int, desc_file: Path, new_description: str
) -> str | None:
    """Copy Descrição.txt to Drive and local imoveis folders, then update DB.

    Returns an error message string if any step fails, or None on success.
    """
    # Caminho completo do arquivo: se a pasta não existir no Drive, o copy2 falha
    # com FileNotFoundError em vez de criar um arquivo "imovel_X" solto.
    drive_dest = IMOVEIS_DRIVE / f"imovel_{property_id}" / DESC_FILENAME
    local_dest = IMOVEIS_LOCAL / f"imovel_{property_id}" / DESC_FILENAME

    # 1) Pasta de armazenamento no Drive primeiro: se falhar, o banco não é tocado.
    try:
        shutil.copy2(desc_file, drive_dest)
    except FileNotFoundError:
        return f"pasta '{drive_dest.parent}' não existe."
    except OSError as exc:
        return f"falha ao copiar para '{drive_dest}' ({exc})."

    # 2) Pasta local (data/imoveis/imovel_{id}/Descrição.txt) para manter
    #    paridade imediata com o Drive durante a sessão da CLI.
    try:
        local_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(desc_file, local_dest)
    except OSError as exc:
        return f"falha ao copiar para pasta local '{local_dest}' ({exc})."

    # 3) Banco por último.
    try:
        with pool.connection() as conn:
            conn.execute(
                "UPDATE Imoveis SET Descricao = %s WHERE ImovelID = %s",
                (new_description, property_id),
            )
    except psycopg.Error as exc:
        return f"arquivos copiados, mas o banco falhou ({exc})."

    return None


def sync_descriptions(apply: bool, verbose: bool = True) -> SyncReport:
    report = SyncReport(apply=apply)
    properties = get_available_properties()
    if not properties:
        if verbose:
            print("Nenhum imóvel com status 'Disponível' encontrado.")
        return report

    report.total_checked = len(properties)

    for prop in properties:
        property_id = prop["imovelid"]
        current_description = (prop.get("descricao") or "").strip()

        desc_file = find_description_file(property_id)
        if desc_file is None:
            detail = (
                f"'{DESC_FILENAME}' não encontrado em CaminhoDrive "
                "(coluna vazia, pasta ausente, ou rclone ainda não sincronizou)."
            )
            if verbose:
                print(f"[FALTANDO]  Imóvel {property_id}: {detail}")
            report.missing += 1
            report.items.append(SyncItem(property_id, "missing", detail))
            continue

        try:
            new_description = desc_file.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError) as exc:
            detail = f"falha ao ler '{desc_file}' ({exc})."
            if verbose:
                print(f"[ERRO]      Imóvel {property_id}: {detail}")
            report.errors += 1
            report.items.append(SyncItem(property_id, "error", detail, desc_file))
            continue

        if not new_description:
            detail = f"'{desc_file}' está vazio."
            if verbose:
                print(f"[ERRO]      Imóvel {property_id}: {detail}")
            report.errors += 1
            report.items.append(SyncItem(property_id, "error", detail, desc_file))
            continue

        if new_description == current_description:
            report.unchanged += 1
            continue

        detail = f"{len(current_description)} -> {len(new_description)} caracteres"
        if verbose:
            print(
                f"[ATUALIZAR] Imóvel {property_id}: descrição muda "
                f"({detail}) [Origem: {desc_file}]"
            )

        if apply:
            error_msg = _apply_property_sync(property_id, desc_file, new_description)
            if error_msg is not None:
                if verbose:
                    print(f"[ERRO]      Imóvel {property_id}: {error_msg}")
                report.errors += 1
                report.items.append(SyncItem(property_id, "error", error_msg, desc_file))
                continue

        report.updated += 1
        report.items.append(SyncItem(property_id, "updated", detail, desc_file))

    if verbose:
        print("\n--- Resumo ---")
        print(
            f"Atualizados:            {report.updated}"
            f"{'' if apply else '  (dry-run, nada foi salvo — rode com --apply)'}"
        )
        print(f"Sem alteração:          {report.unchanged}")
        print(f"Arquivo não encontrado: {report.missing}")
        print(f"Erros:                  {report.errors}")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help=(
            "Copia o arquivo para o Drive (imoveis), para a pasta local "
            "e atualiza o banco. Sem essa flag, roda em modo dry-run."
        ),
    )
    args = parser.parse_args()

    sync_descriptions(apply=args.apply, verbose=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
