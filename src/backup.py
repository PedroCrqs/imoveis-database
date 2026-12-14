import asyncio
import errno
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Callable, TypeVar

from database import DATA_PATH

# Diretório do Google Drive montado localmente (rclone, Drive for Desktop, etc).
# Ajuste via variável de ambiente se o caminho variar entre ambientes.
DRIVE_DIR = Path(
    os.environ.get(
        "DRIVE_DIR",
        str(Path(__file__).resolve().parent.parent.parent.parent / "majesto-drive"),
    )
)

RCLONE_REMOTE = os.environ.get("RCLONE_REMOTE", "majesto-drive").rstrip(":")

IMOVEIS_LOCAL = DATA_PATH / "imoveis"
IMOVEIS_DRIVE = DRIVE_DIR / "imoveis"

# NOTA DE MIGRAÇÃO: a versão anterior deste módulo copiava o arquivo
# `imoveis.db` inteiro de/para o Drive antes e depois de cada operação
# (do_backup("download"/"upload")). Isso existia porque o SQLite é um
# arquivo local sem servidor — não havia outra forma de "compartilhar"
# o banco entre máquinas.
#
# Com PostgreSQL isso deixa de existir: o banco é um servidor que várias
# fontes (site, robô de disparo, sentinela, este CLI) acessam diretamente
# e concorrentemente. Manter a cópia do .db aqui seria, na melhor das
# hipóteses, inútil, e na pior, uma fonte de dados desatualizados sendo
# sobrescritos por engano.
#
# O que continua fazendo sentido é sincronizar as FOTOS dos imóveis com o
# Drive — isso é independente do motor de banco de dados.


_T = TypeVar("_T")

# Transient FUSE / rclone errors (e.g., Google Drive 403 rateLimitExceeded mapped to EIO).
_TRANSIENT_IO_ERRNOS = frozenset(
    {
        errno.EIO,
        errno.EAGAIN,
        errno.EBUSY,
        errno.ETIMEDOUT,
        errno.ESTALE,
    }
)


def _retry_io(
    func: Callable[..., _T],
    *args,
    retries: int = 4,
    base_delay: float = 2.0,
    **kwargs,
) -> _T:
    """Retry filesystem operations on transient FUSE/rclone I/O errors with linear backoff."""
    for attempt in range(1, retries + 1):
        try:
            return func(*args, **kwargs)
        except OSError as exc:
            if exc.errno not in _TRANSIENT_IO_ERRNOS or attempt == retries:
                raise
            time.sleep(base_delay * attempt)
    raise RuntimeError("Unreachable retry state")


def file_hash(path: Path) -> str:
    import hashlib

    return hashlib.md5(path.read_bytes()).hexdigest()


def sync_folder(src: Path, dst: Path) -> None:
    """Sincroniza apenas arquivos novos ou alterados."""
    _retry_io(dst.mkdir, parents=True, exist_ok=True)
    ensured_dirs: set[Path] = {dst}

    for src_file in src.rglob("*"):
        if not src_file.is_file():
            continue

        dst_file = dst / src_file.relative_to(src)
        parent = dst_file.parent
        if parent not in ensured_dirs:
            _retry_io(parent.mkdir, parents=True, exist_ok=True)
            ensured_dirs.add(parent)

        if not _retry_io(dst_file.exists):
            _retry_io(shutil.copy2, src_file, dst_file)
            continue

        src_stat = src_file.stat()
        dst_stat = _retry_io(dst_file.stat)

        if (
            src_stat.st_size != dst_stat.st_size
            or src_stat.st_mtime > dst_stat.st_mtime
        ):
            _retry_io(shutil.copy2, src_file, dst_file)


async def sync_photos(direction: str, subpath: str | None = None) -> None:
    """direction: 'upload' (local → Drive) ou 'download' (Drive → local).

    Quando `subpath` é informado (ex.: 'imovel_149'), sincroniza apenas essa
    subpasta em vez de varrer todo o diretório `imoveis/`.
    """
    local_dir = IMOVEIS_LOCAL / subpath if subpath else IMOVEIS_LOCAL
    drive_dir = IMOVEIS_DRIVE / subpath if subpath else IMOVEIS_DRIVE

    if direction == "upload":
        await asyncio.to_thread(sync_folder, local_dir, drive_dir)
    elif direction == "download":
        await asyncio.to_thread(sync_folder, drive_dir, local_dir)
    else:
        raise ValueError(f"Direção inválida: '{direction}'")


async def get_drive_public_link(
    remote_subpath: str,
    retries: int = 5,
    base_delay: float = 2.0,
) -> str | None:
    """Retrieve or create a public Google Drive link via `rclone link`.

    Retries with linear backoff to tolerate VFS cache flush latency right after
    copying a new folder into the mounted Drive directory.
    """
    remote_target = f"{RCLONE_REMOTE}:{remote_subpath.lstrip('/')}"

    for attempt in range(1, retries + 1):
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                ["rclone", "link", remote_target],
                capture_output=True,
                text=True,
                timeout=30,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            return None

        if result.returncode == 0:
            for line in reversed(result.stdout.splitlines()):
                candidate = line.strip()
                if candidate.startswith(("http://", "https://")):
                    return candidate

        if attempt < retries:
            await asyncio.sleep(base_delay * attempt)

    return None


def update_description_prices(
    folder: Path,
    price: float | None = None,
    condo_fee: float | None = None,
    tax: float | None = None,
) -> None:
    """Atualiza os valores no Descrição.txt dentro de folder."""
    desc_file = folder / "Descrição.txt"
    if not desc_file.is_file():
        raise FileNotFoundError(f"'Descrição.txt' não encontrado em '{folder}'.")

    text = desc_file.read_text(encoding="utf-8")

    if price is not None:
        text = re.sub(r"\*R\$ ?[\d.,]+\*", f"*R$ {_fmt(price)}*", text)

    if condo_fee is not None:
        text = re.sub(
            r"Condomínio: R\$ ?[\d.,]+", f"Condomínio: R$ {_fmt(condo_fee)}", text
        )

    if tax is not None:
        text = re.sub(r"IPTU: R\$ ?[\d.,]+", f"IPTU: R$ {_fmt(tax)}", text)

    desc_file.write_text(text, encoding="utf-8")


def _fmt(value: float) -> str:
    """Formata número no padrão brasileiro: 3.000,00"""
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
