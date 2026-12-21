import asyncio
import inspect
import shutil
import webbrowser
from pathlib import Path

import psycopg

from add_ref import _patch_txt
from backup import (
    DRIVE_DIR,
    get_drive_public_link,
    sync_photos,
    update_description_prices,
)
from repository import (
    IMOVEIS_UPDATABLE,
    VALID_STATUS,
    add_condo,
    add_neighborhood,
    add_photos,
    add_property,
    add_seller,
    get_available_properties,
    get_condo,
    get_condo_name,
    get_drive_path,
    get_folder_path,
    get_neighborhood_name,
    get_owner,
    get_property,
    get_property_by_condo,
    get_property_by_neighborhood,
    get_public_link,
    update_condo_name,
    update_field,
    update_prices,
    update_status,
)
from sync_descricoes import sync_descriptions
from ui import (
    confirm,
    console,
    display_na,
    err,
    header,
    info,
    ok,
    prompt,
    prompt_choice,
    prompt_float,
    prompt_int,
    prompt_optional_float,
    render_owner_card,
    render_properties_table,
    render_property_card,
    render_sync_report,
    show_banner,
    show_menu,
)

OP_DIR_PATH = DRIVE_DIR / "Opções Diretas"
DESKTOP_PATH = Path("/home/pedrocrqs/Desktop")

# ─────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────


def parse_optional_int(raw: str) -> int | None:
    return int(raw) if raw else None


def open_folder(folder_path: Path | str) -> None:
    path = Path(folder_path).resolve()
    if path.exists():
        webbrowser.open(path.as_uri())
    else:
        err(f"Caminho não encontrado: {folder_path}")


async def run_sync(direction: str, subpath: str | None = None) -> None:
    """Run Drive photo sync with a terminal status spinner."""
    label = "Baixando arquivos do Google Drive..." if direction == "download" else "Sincronizando alterações com o Google Drive..."
    with console.status(f"[cyan]{label}[/]", spinner="dots"):
        await sync_photos(direction, subpath=subpath)


def _enrich_properties(
    prop_list: list[dict],
    fixed_condo: str | None = None,
    fixed_neighborhood: str | None = None,
) -> list[dict]:
    """Attach condo and neighborhood names to property rows for table rendering."""
    enriched = []
    for prop in prop_list:
        condo_name = fixed_condo if fixed_condo is not None else display_na(get_condo_name(prop["condominioid"]))
        neighborhood_name = (
            fixed_neighborhood
            if fixed_neighborhood is not None
            else display_na(get_neighborhood_name(prop["bairroid"]))
        )
        enriched.append({**prop, "condo_name": condo_name, "neighborhood_name": neighborhood_name})
    return enriched


# ─────────────────────────────────────────────
#  Handlers — INSERT
# ─────────────────────────────────────────────

ZONES = ["Zona Oeste", "Zona Sudoeste", "Zona Sul", "Zona Norte", "Zona Central"]
SUN_OPTS = ["Manhã", "Tarde", "Passante"]
TIPOLOGIA = ["Apartamento", "Casa", "Cobertura", "Studio", "Garden", "Loja"]


def handle_add_neighborhood() -> None:
    header("Adicionar Bairro")
    name = prompt("Nome")
    zone = prompt_choice("Zona", ZONES, title="Zonas disponíveis")
    row_id = add_neighborhood(name, zone)
    ok(f"Bairro '{name}' adicionado com ID {row_id}.")


def handle_add_seller() -> None:
    header("Adicionar Proprietário")
    name = prompt("Nome completo")
    phone = prompt("Telefone")
    email = prompt("E-mail")
    row_id = add_seller(name, phone, email)
    ok(f"Proprietário '{name}' adicionado com ID {row_id}.")


def handle_add_condo() -> None:
    header("Adicionar Condomínio")
    name = prompt("Nome")
    address = prompt("Endereço")
    infra = prompt("Infraestrutura (ex: piscina, academia, portaria)")
    neighborhood_id = prompt_int("ID do Bairro")
    row_id = add_condo(name, address, infra, neighborhood_id)
    ok(f"Condomínio '{name}' adicionado com ID {row_id}.")


BLOCK_PREFIXES = ("bloco", "bl.", "bl ")
APARTMENT_PREFIXES = (
    "apto",
    "apt.",
    "apt ",
    "apartamento",
    "casa",
    "cobertura",
    "loja",
    "sala",
    "unidade",
    "lote",
)
HOUSE_PREFIXES = (
    "casa",
    "lote",
    "lt.",
    "lt ",
    "unidade",
    "quadra",
    "qd.",
    "qd ",
    "rua",
    "r.",
    "r ",
    "avenida",
    "av.",
    "av ",
    "alameda",
    "al.",
    "al ",
    "travessa",
    "tv.",
    "tv ",
    "estrada",
    "est.",
    "est ",
    "praça",
    "praca",
    "pç.",
    "largo",
    "via",
    "caminho",
    "beco",
    "servidão",
    "servidao",
    "rodovia",
    "rod.",
)


def _format_address_part(
    value: str,
    default_prefix: str,
    known_prefixes: tuple[str, ...],
) -> str:
    """Prefix a block/unit complement unless the user already supplied a label."""
    cleaned = value.strip()
    if not cleaned:
        return ""
    lowered = cleaned.lower()
    if any(lowered.startswith(prefix) for prefix in known_prefixes):
        return cleaned
    return f"{default_prefix} {cleaned}"


def _format_house_complement(value: str) -> str:
    """Format a condo house number or internal street address without adding 'Casa' to streets."""
    cleaned = value.strip()
    if not cleaned:
        return ""
    lowered = cleaned.lower()
    if any(lowered.startswith(prefix) for prefix in HOUSE_PREFIXES):
        return cleaned
    if "," in cleaned and not cleaned[0].isdigit():
        return cleaned
    return f"Casa {cleaned}"


def _build_condo_address(
    base_address: str,
    block: str = "",
    apartment: str = "",
    tipologia: str = "Apartamento",
) -> str:
    """Combine a condo base address with optional block/unit or house complements."""
    base = base_address.strip()
    if tipologia == "Casa":
        complement = _format_house_complement(apartment)
        return f"{base} - {complement}" if complement else base

    parts = [
        _format_address_part(block, "Bloco", BLOCK_PREFIXES),
        _format_address_part(apartment, "Apto", APARTMENT_PREFIXES),
    ]
    complement = ", ".join(part for part in parts if part)
    if not complement:
        return base
    return f"{base} - {complement}"


def _resolve_property_location(
    condo_id: int | None,
    tipologia: str = "Apartamento",
) -> tuple[int, str]:
    """Resolve neighborhood ID and full address from an optional condo ID."""
    if condo_id is None:
        neighborhood_id = prompt_int("ID do Bairro")
        address = prompt("Endereço")
        return neighborhood_id, address

    condo = get_condo(condo_id)
    if condo is None:
        raise LookupError(f"Nenhum condomínio encontrado com o ID {condo_id}.")

    neighborhood_id = condo["bairroid"]
    neighborhood_name = display_na(get_neighborhood_name(neighborhood_id))
    condo_address = (condo.get("endereco") or "").strip()

    summary = f"Condomínio: {condo['nome']} | Bairro: {neighborhood_name} (ID {neighborhood_id})"
    if condo_address:
        summary += f" | Endereço base: {condo_address}"
    info(summary)

    if not condo_address:
        info("Condomínio sem endereço base cadastrado.")
        return neighborhood_id, prompt("Endereço")

    if tipologia == "Casa":
        house_complement = prompt("Número da casa ou endereço interno (Enter para pular)")
        address = _build_condo_address(
            condo_address,
            apartment=house_complement,
            tipologia=tipologia,
        )
    else:
        block = prompt("Bloco (Enter para pular)")
        apartment = prompt("Apartamento (Enter para pular)")
        address = _build_condo_address(condo_address, block, apartment, tipologia=tipologia)

    info(f"Endereço completo: {address}")
    return neighborhood_id, address


async def handle_add_property() -> None:
    header("Adicionar Imóvel")
    tipologia = prompt_choice("Tipo", TIPOLOGIA, title="Tipologias")
    condo_id = parse_optional_int(prompt("ID do Condomínio (Enter para pular)"))
    neighborhood_id, address = _resolve_property_location(condo_id, tipologia)
    owner_id = prompt_int("ID do Proprietário")
    rooms = prompt_int("Quantidade de quartos")
    park = prompt_int("Vagas de garagem")
    price = prompt_float("Valor de venda (R$)")
    condo_fee = prompt_float("Condomínio (R$)")
    tax = prompt_float("IPTU (R$)")
    size = prompt_int("Metragem (m²)")
    sun = prompt_choice("Sol", SUN_OPTS, title="Posição do sol")
    folder_name = prompt("Nome da pasta")
    folder_path = DESKTOP_PATH / folder_name
    desc_file = folder_path / "Descrição.txt"
    if not desc_file.is_file():
        raise FileNotFoundError(f"'Descrição.txt' não encontrado em '{folder_path}'.")
    description = desc_file.read_text(encoding="utf-8").strip()

    drive_path = OP_DIR_PATH / folder_name
    if drive_path.exists():
        ok(f"Pasta do Drive '{folder_name}' já existe — mantendo.")
    else:
        shutil.copytree(str(folder_path), str(drive_path))
        ok(f"Pasta copiada para '{OP_DIR_PATH}'.")

    imovel_id = add_property(
        tipologia,
        owner_id,
        price,
        condo_fee,
        tax,
        rooms,
        park,
        size,
        sun,
        neighborhood_id,
        condo_id,
        address,
        description,
        str(drive_path),
        "",
    )
    ok(f"Imóvel adicionado com ID {imovel_id}.")

    local_folder = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "imoveis"
        / f"imovel_{imovel_id}"
    )
    shutil.copytree(str(folder_path), str(local_folder))
    ok(f"Pasta copiada para '{local_folder}'.")
    inserted = add_photos(str(local_folder), imovel_id)
    ok(f"{len(inserted)} foto(s) cadastrada(s).")
    shutil.rmtree(str(folder_path))

    _patch_txt(local_folder, imovel_id)
    _patch_txt(drive_path, imovel_id)
    new_desc = (local_folder / "Descrição.txt").read_text(encoding="utf-8").strip()
    update_field(imovel_id, "Descricao", new_desc)

    try:
        await run_sync("upload", subpath=f"imovel_{imovel_id}")
    except OSError as exc:
        err(
            f"Falha ao sincronizar 'imovel_{imovel_id}' com o Drive ({exc}). "
            "A pasta local foi preservada e será sincronizada posteriormente."
        )

    await _assign_public_link(imovel_id, folder_name)


async def _assign_public_link(property_id: int, folder_name: str) -> None:
    """Generate and persist the public Google Drive link for a property folder in 'Opções Diretas'."""
    with console.status("[cyan]Gerando link público no Google Drive via rclone...[/]", spinner="dots"):
        public_link = await get_drive_public_link(f"Opções Diretas/{folder_name}")

    if public_link:
        update_field(property_id, "LinkPublico", public_link)
        ok(f"Link público salvo automaticamente: {public_link}")
    else:
        info("Não foi possível obter o link público automaticamente via rclone.")
        manual_link = prompt("Link público do Google Drive (Enter para pular)")
        if manual_link:
            update_field(property_id, "LinkPublico", manual_link)
            ok("Link público salvo manualmente.")


# ─────────────────────────────────────────────
#  Handlers — UPDATE
# ─────────────────────────────────────────────


async def handle_update_status() -> None:
    header("Atualizar Status do Imóvel")
    property_id = prompt_int("ID do Imóvel")
    prop = get_property(property_id)
    if prop is None:
        err("Imóvel não encontrado.")
        return

    status = prompt_choice("Novo status", VALID_STATUS, title="Opções de status")
    update_status(property_id, status)

    drive_path = get_drive_path(property_id)
    restored_folder_name: str | None = None

    if status != "Disponível":
        if drive_path and drive_path.exists():
            local_folder = get_folder_path(property_id)
            if local_folder:
                hidden = local_folder / ".drive_folder_name.txt"
                hidden.write_text(drive_path.name, encoding="utf-8")
            shutil.rmtree(str(drive_path))
            ok(f"Pasta do Drive '{drive_path.name}' removida de 'Opções Diretas'.")

        update_field(property_id, "LinkPublico", "")
        ok("Link público removido.")

    elif status == "Disponível":
        local_folder = get_folder_path(property_id)
        if local_folder:
            hidden = local_folder / ".drive_folder_name.txt"
            if hidden.is_file():
                restored_folder_name = hidden.read_text(encoding="utf-8").strip()
                restored = OP_DIR_PATH / restored_folder_name
                if not restored.exists():
                    shutil.copytree(
                        str(local_folder),
                        str(restored),
                        ignore=shutil.ignore_patterns(".*"),
                    )
                    ok(f"Pasta do Drive '{restored_folder_name}' restaurada em 'Opções Diretas'.")
        if not restored_folder_name and drive_path and drive_path.exists():
            restored_folder_name = drive_path.name

    await run_sync("upload")
    if restored_folder_name:
        await _assign_public_link(property_id, restored_folder_name)
    ok(f"Imóvel {property_id} marcado como '{status}'.")


async def handle_update_prices() -> None:
    header("Atualizar Valores")
    info("Deixe em branco para manter o valor atual.")
    imovel_id = prompt_int("ID do Imóvel")
    price = prompt_optional_float("Novo valor de venda (R$)")
    condo_fee = prompt_optional_float("Novo condomínio (R$)")
    tax = prompt_optional_float("Novo IPTU (R$)")

    local_folder = get_folder_path(imovel_id)
    drive_folder = get_drive_path(imovel_id)

    if local_folder:
        update_description_prices(local_folder, price, condo_fee, tax)
        description = (
            (local_folder / "Descrição.txt").read_text(encoding="utf-8").strip()
        )
    else:
        description = None

    if drive_folder and drive_folder.exists():
        update_description_prices(drive_folder, price, condo_fee, tax)
    update_prices(imovel_id, price, condo_fee, tax, description)

    # Sincroniza as alterações de preço/descrição para o Drive
    await run_sync("upload", subpath=f"imovel_{imovel_id}")
    ok(f"Valores atualizados para o imóvel {imovel_id}.")


async def handle_update_field() -> None:
    header("Corrigir um Campo")
    info(f"Campos atualizáveis: {', '.join(sorted(IMOVEIS_UPDATABLE))}")
    imovel_id = prompt_int("ID do Imóvel")
    field = prompt("Nome do campo")
    value = prompt("Novo valor")
    update_field(imovel_id, field, value)

    # Sincroniza correções de campos para o Drive
    await run_sync("upload")
    ok(f"Campo '{field}' atualizado para o imóvel {imovel_id}.")


async def handle_update_condo_name() -> None:
    header("Atualizar Nome do Condomínio")
    condo_id = prompt_int("ID do Condomínio")
    name = prompt("Novo nome")
    update_condo_name(condo_id, name)

    # Sincroniza alterações estruturais para o Drive
    await run_sync("upload")
    ok(f"Nome do condomínio atualizado para o condomínio {condo_id}.")


async def handle_sync_descriptions() -> None:
    header("Sincronizar Descrições")
    info("Origem: Descrição.txt em 'Opções Diretas' → Drive (imoveis), pasta local e banco.")
    with console.status("[cyan]Verificando descrições em 'Opções Diretas'...[/]", spinner="dots"):
        preview = await asyncio.to_thread(sync_descriptions, False, False)

    render_sync_report(preview)

    if preview.updated == 0:
        info("Nenhuma descrição pendente de atualização.")
        prompt("Enter para voltar")
        return

    if not confirm("Aplicar alterações no Drive, pasta local e banco de dados?"):
        info("Sincronização cancelada — nenhuma alteração foi salva.")
        return

    with console.status("[cyan]Aplicando descrições no Drive, pasta local e banco...[/]", spinner="dots"):
        result = await asyncio.to_thread(sync_descriptions, True, False)

    render_sync_report(result)
    if result.errors == 0:
        ok(f"{result.updated} descrição(ões) sincronizada(s) com sucesso.")
    else:
        err(f"Sincronização concluída com {result.errors} erro(s). Verifique a tabela acima.")
    prompt("Enter para voltar")


# ─────────────────────────────────────────────
#  Handlers — SHOW
# ─────────────────────────────────────────────


def handle_find_property() -> None:
    header("Buscar Imóvel")
    property_id = prompt_int("ID do Imóvel")
    prop = get_property(property_id)

    if prop is None:
        err("Imóvel não encontrado.")
        return

    owner = get_owner(prop["proprietarioid"])
    condo_name = display_na(get_condo_name(prop["condominioid"]))
    neighborhood_name = display_na(get_neighborhood_name(prop["bairroid"]))
    local_folder = get_folder_path(property_id)
    public = display_na(get_public_link(property_id))

    render_property_card(prop, owner, condo_name, neighborhood_name, public)

    response = prompt("Enter para voltar / 0 para abrir pasta local")
    if response == "0" and local_folder:
        open_folder(local_folder)


def handle_find_property_by_neighborhood() -> None:
    header("Buscar Imóvel por Bairro")
    neighborhood_id = prompt_int("ID do Bairro")
    neighborhood_name = display_na(get_neighborhood_name(neighborhood_id))
    prop_list = get_property_by_neighborhood(neighborhood_id)
    rows = _enrich_properties(prop_list, fixed_neighborhood=neighborhood_name)
    render_properties_table(f"Imóveis em {neighborhood_name}", rows)
    prompt("Enter para voltar")


def handle_find_property_by_condo() -> None:
    header("Buscar Imóvel por Condomínio")
    condo_id = prompt_int("ID do Condomínio")
    condo_name = display_na(get_condo_name(condo_id))
    prop_list = get_property_by_condo(condo_id)
    rows = _enrich_properties(prop_list, fixed_condo=condo_name)
    render_properties_table(f"Imóveis em {condo_name}", rows)
    prompt("Enter para voltar")


def handle_show_available_properties() -> None:
    header("Imóveis Disponíveis")
    prop_list = get_available_properties()
    rows = _enrich_properties(prop_list)
    render_properties_table("Imóveis Disponíveis", rows)
    prompt("Enter para voltar")


def handle_find_owner() -> None:
    header("Buscar Proprietário")
    owner_id = prompt_int("ID do Proprietário")
    owner = get_owner(owner_id)
    if owner is None:
        err("Proprietário não encontrado.")
        return
    render_owner_card(owner_id, owner)
    prompt("Enter para voltar")


# ─────────────────────────────────────────────
#  Dispatch table
# ─────────────────────────────────────────────

HANDLERS = {
    1: handle_add_neighborhood,
    2: handle_add_seller,
    3: handle_add_condo,
    4: handle_add_property,
    5: handle_update_status,
    6: handle_update_prices,
    7: handle_update_field,
    8: handle_find_property,
    9: handle_find_property_by_neighborhood,
    10: handle_show_available_properties,
    11: handle_find_owner,
    12: handle_find_property_by_condo,
    13: handle_update_condo_name,
    14: handle_sync_descriptions,
}

# ─────────────────────────────────────────────
#  Main loop
# ─────────────────────────────────────────────


async def main() -> None:
    show_banner()
    await run_sync("download")
    while True:
        show_menu()
        try:
            choice = prompt_int("Selecione uma opção")
        except ValueError:
            err("Apenas números. Tente novamente.")
            continue

        if choice == 0:
            console.print("\n  [bold cyan]Até logo![/]\n")
            break

        handler = HANDLERS.get(choice)
        if handler is None:
            err("Opção inválida. Tente novamente.")
            continue

        try:
            if inspect.iscoroutinefunction(handler):
                await handler()
            else:
                handler()
        except ValueError as e:
            err(str(e))
            if "Status inválido" in str(e) or "Invalid status" in str(e):
                err(f"Opções válidas: {' | '.join(VALID_STATUS)}")
            elif "Campo não atualizável" in str(e) or "Field not updatable" in str(e):
                err(f"Campos permitidos: {', '.join(sorted(IMOVEIS_UPDATABLE))}")
        except LookupError as e:
            err(str(e))
        except psycopg.IntegrityError as e:
            err(f"Erro de integridade do banco de dados — {e}")
        except (NotADirectoryError, FileNotFoundError) as e:
            err(str(e))
        except Exception as e:
            err(f"Erro inesperado — {e}")


if __name__ == "__main__":
    asyncio.run(main())
