"""Rich terminal UI components and formatting helpers for Imóveis Database CLI."""

from decimal import Decimal
from typing import Any

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

CLI_THEME = Theme(
    {
        "brand": "bold cyan",
        "accent": "bold yellow",
        "success": "bold green",
        "error": "bold red",
        "warning": "bold yellow",
        "muted": "dim white",
    }
)

console = Console(theme=CLI_THEME)

STATUS_STYLES = {
    "Disponível": "bold green",
    "Vendido": "bold blue",
    "Alugado": "bold yellow",
    "Retirado de Venda": "bold red",
}


def format_brl(value: Decimal | float | int | None) -> str:
    """Format a numeric value as Brazilian Real currency (R$ 1.234,56)."""
    if value is None:
        return "N/A"
    formatted = f"{float(value):,.2f}"
    # Swap US thousand/decimal separators to pt-BR standard
    return "R$ " + formatted.replace(",", "_").replace(".", ",").replace("_", ".")


def status_badge(status: str) -> str:
    """Return a Rich-styled status indicator."""
    style = STATUS_STYLES.get(status, "white")
    return f"[{style}]● {status}[/]"


def display_na(raw: Any) -> str:
    """Return raw value if truthy, otherwise 'N/A'."""
    return str(raw) if raw else "N/A"


def show_banner() -> None:
    """Render the main application banner."""
    title = Text("IMÓVEIS DATABASE", style="bold cyan")
    subtitle = Text("Gestão de Portfólio Imobiliário  •  Majesto", style="dim white")
    content = Text.assemble(title, "\n", subtitle)
    console.print()
    console.print(
        Panel(
            content,
            box=box.ROUNDED,
            border_style="cyan",
            padding=(0, 2),
            expand=False,
        )
    )


def show_menu() -> None:
    """Render the grouped interactive main menu."""
    cadastros = Table.grid(padding=(0, 1))
    cadastros.add_column(style="bold cyan", no_wrap=True)
    cadastros.add_column(style="white", no_wrap=True)
    cadastros.add_row("[1]", "Adicionar bairro")
    cadastros.add_row("[2]", "Adicionar proprietário")
    cadastros.add_row("[3]", "Adicionar condomínio")
    cadastros.add_row("[4]", "Adicionar imóvel")

    atualizacoes = Table.grid(padding=(0, 1))
    atualizacoes.add_column(style="bold yellow", no_wrap=True)
    atualizacoes.add_column(style="white", no_wrap=True)
    atualizacoes.add_row("[5]", "Atualizar status do imóvel")
    atualizacoes.add_row("[6]", "Atualizar valores")
    atualizacoes.add_row("[7]", "Corrigir um campo")
    atualizacoes.add_row("[13]", "Atualizar nome do condomínio")
    atualizacoes.add_row("[14]", "Sincronizar descrições")

    consultas = Table.grid(padding=(0, 1))
    consultas.add_column(style="bold green", no_wrap=True)
    consultas.add_column(style="white", no_wrap=True)
    consultas.add_row("[8]", "Buscar imóvel por ID")
    consultas.add_row("[9]", "Buscar imóveis por bairro")
    consultas.add_row("[10]", "Listar imóveis disponíveis")
    consultas.add_row("[11]", "Buscar proprietário por ID")
    consultas.add_row("[12]", "Buscar imóveis por condomínio")

    left_col = Table.grid(padding=(0, 0))
    left_col.add_row(
        Panel(cadastros, title="[bold cyan]Cadastros[/]", box=box.ROUNDED, border_style="cyan", padding=(0, 1))
    )
    left_col.add_row(
        Panel(atualizacoes, title="[bold yellow]Atualizações[/]", box=box.ROUNDED, border_style="yellow", padding=(0, 1))
    )

    right_col = Panel(
        consultas,
        title="[bold green]Consultas[/]",
        box=box.ROUNDED,
        border_style="green",
        padding=(0, 1),
    )

    layout = Table.grid(padding=(0, 1))
    layout.add_column()
    layout.add_column()
    layout.add_row(left_col, right_col)

    console.print()
    console.print(
        Panel(
            layout,
            title="[bold white]Menu Principal[/]",
            subtitle="[dim]Digite [bold red]0[/] para sair[/]",
            box=box.ROUNDED,
            border_style="bright_black",
            padding=(0, 1),
            expand=False,
        )
    )


def header(title: str) -> None:
    """Render a styled section header."""
    console.print()
    console.print(Rule(f"[bold cyan] {title} [/]", style="cyan"))


def ok(msg: str) -> None:
    """Render a success message."""
    console.print(f"  [bold green]✔[/] [green]{msg}[/]")


def err(msg: str) -> None:
    """Render an error message."""
    console.print(f"  [bold red]✖[/] [red]{msg}[/]")


def info(msg: str) -> None:
    """Render an informational message."""
    console.print(f"  [bold cyan]ℹ[/] [dim white]{msg}[/]")


def prompt(label: str) -> str:
    """Prompt the user for a text value."""
    return console.input(f"  [bold cyan]›[/] {label}: ").strip()


def prompt_int(label: str) -> int:
    """Prompt the user for an integer value."""
    return int(prompt(label))


def prompt_float(label: str) -> float:
    """Prompt the user for a floating-point value."""
    return float(prompt(label))


def prompt_optional_float(label: str) -> float | None:
    """Prompt the user for an optional floating-point value."""
    raw = console.input(f"  [bold cyan]›[/] {label} [dim](Enter para pular)[/]: ").strip()
    return float(raw) if raw else None


def confirm(label: str) -> bool:
    """Prompt the user for a yes/no confirmation (default No)."""
    raw = console.input(f"  [bold yellow]?[/] {label} [dim][s/N][/]: ").strip().lower()
    return raw in {"s", "sim", "y", "yes"}


def prompt_choice(label: str, options: list[str], title: str | None = None) -> str:
    """Display indexed options in a compact table and return the chosen value."""
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    table.add_column("Idx", style="bold cyan", justify="right", no_wrap=True)
    table.add_column("Opção", style="white")
    for idx, option in enumerate(options):
        table.add_row(f"[{idx}]", option)

    if title:
        console.print(f"  [dim]{title}:[/]")
    console.print(table)

    idx = prompt_int(label)
    if not 0 <= idx < len(options):
        raise ValueError(f"Opção inválida: escolha um número entre 0 e {len(options) - 1}.")
    return options[idx]


def render_property_card(
    prop: dict[str, Any],
    owner: dict[str, Any] | None,
    condo_name: str,
    neighborhood_name: str,
    public_link: str,
) -> None:
    """Render a detailed property card inside a Rich panel."""
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="bold cyan", no_wrap=True)
    grid.add_column(style="white")
    grid.add_column(style="bold cyan", no_wrap=True)
    grid.add_column(style="white")

    grid.add_row("Tipologia:", str(prop["tipologia"]), "Metragem:", f"{prop['metragem']} m²")
    grid.add_row("Quartos:", str(prop["quartos"]), "Vagas:", str(prop.get("vagas", "N/A")))
    grid.add_row("Sol:", display_na(prop.get("sol")), "Status:", status_badge(prop["imovelstatus"]))
    grid.add_row("", "", "", "")
    grid.add_row("Valor:", f"[bold green]{format_brl(prop['valor'])}[/]", "Condomínio:", format_brl(prop.get("valorcondominio")))
    grid.add_row("IPTU:", format_brl(prop.get("iptu")), "Endereço:", display_na(prop.get("endereco")))

    if owner:
        grid.add_row("", "", "", "")
        grid.add_row("Proprietário:", owner["nome"], "Telefone:", owner["telefone"])

    link_text = f"[link={public_link}][cyan underline]{public_link}[/][/link]" if public_link != "N/A" else "[dim]N/A[/]"

    console.print()
    console.print(
        Panel(
            grid,
            title=f"[bold cyan]Imóvel #{prop['imovelid']}[/] — [bold white]{condo_name}[/]",
            subtitle=f"[dim]{neighborhood_name}  •  Drive:[/] {link_text}",
            box=box.ROUNDED,
            border_style="cyan",
            padding=(1, 2),
            expand=False,
        )
    )


def render_properties_table(title: str, rows: list[dict[str, Any]]) -> None:
    """Render a list of properties as a formatted Rich table."""
    if not rows:
        info("Nenhum imóvel encontrado.")
        return

    table = Table(
        title=f"[bold cyan]{title}[/]",
        box=box.ROUNDED,
        header_style="bold cyan",
        border_style="bright_black",
        row_styles=["", "dim"],
    )
    table.add_column("ID", style="bold cyan", justify="right", no_wrap=True)
    table.add_column("Condomínio", style="white")
    table.add_column("Bairro", style="white")
    table.add_column("Tipologia", style="white", no_wrap=True)
    table.add_column("Qts", justify="center", no_wrap=True)
    table.add_column("Área", justify="right", no_wrap=True)
    table.add_column("Valor", style="bold green", justify="right", no_wrap=True)
    table.add_column("Status", no_wrap=True)

    for item in rows:
        table.add_row(
            str(item["imovelid"]),
            item["condo_name"],
            item["neighborhood_name"],
            str(item["tipologia"]),
            str(item["quartos"]),
            f"{item['metragem']} m²",
            format_brl(item["valor"]),
            status_badge(item["imovelstatus"]),
        )

    console.print()
    console.print(table)
    console.print(f"  [dim]Total: {len(rows)} imóvel(is)[/]")


def render_owner_card(owner_id: int, owner: dict[str, Any]) -> None:
    """Render an owner details card inside a Rich panel."""
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="bold cyan", no_wrap=True)
    grid.add_column(style="white")
    grid.add_row("Nome:", owner["nome"])
    grid.add_row("Telefone:", owner["telefone"])
    grid.add_row("E-mail:", display_na(owner["email"]))

    console.print()
    console.print(
        Panel(
            grid,
            title=f"[bold cyan]Proprietário #{owner_id}[/]",
            box=box.ROUNDED,
            border_style="cyan",
            padding=(1, 2),
            expand=False,
        )
    )


def render_sync_report(report: Any) -> None:
    """Render a description synchronization report as a Rich table and summary."""
    if report.total_checked == 0:
        info("Nenhum imóvel com status 'Disponível' encontrado.")
        return

    mode_label = "Aplicado" if report.apply else "Prévia (dry-run)"

    if report.items:
        table = Table(
            title=f"[bold cyan]Sincronização de Descrições — {mode_label}[/]",
            box=box.ROUNDED,
            header_style="bold cyan",
            border_style="bright_black",
            row_styles=["", "dim"],
        )
        table.add_column("ID", style="bold cyan", justify="right", no_wrap=True)
        table.add_column("Status", no_wrap=True)
        table.add_column("Detalhe", style="white")

        status_labels = {
            "updated": "[bold green]✔ Atualizado[/]" if report.apply else "[bold cyan]↻ Atualizar[/]",
            "missing": "[bold yellow]! Faltando[/]",
            "error": "[bold red]✖ Erro[/]",
        }

        for item in report.items:
            table.add_row(
                str(item.property_id),
                status_labels.get(item.status, item.status),
                item.detail,
            )

        console.print()
        console.print(table)

    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold cyan", no_wrap=True)
    summary.add_column(style="white", justify="right")
    updated_label = "Atualizados:" if report.apply else "Pendentes:"
    summary.add_row("Verificados:", str(report.total_checked))
    summary.add_row(updated_label, f"[bold green]{report.updated}[/]")
    summary.add_row("Sem alteração:", str(report.unchanged))
    summary.add_row("Arquivo ausente:", f"[bold yellow]{report.missing}[/]" if report.missing else "0")
    summary.add_row("Erros:", f"[bold red]{report.errors}[/]" if report.errors else "0")

    console.print()
    console.print(
        Panel(
            summary,
            title=f"[bold white]Resumo ({mode_label})[/]",
            box=box.ROUNDED,
            border_style="cyan" if report.errors == 0 else "yellow",
            padding=(0, 2),
            expand=False,
        )
    )
