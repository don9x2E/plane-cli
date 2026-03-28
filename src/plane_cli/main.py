# pyright: reportMissingImports=false
from __future__ import annotations

import sys

import typer
from rich.console import Console

from plane_cli.cli.root import app
from plane_cli.core.errors import PlaneCLIError

console = Console()


def run() -> None:
    try:
        app()
    except PlaneCLIError as exc:
        console.print(f"[red]오류:[/red] {exc}")
        raise typer.Exit(1) from exc
    except KeyboardInterrupt:
        console.print("\n[yellow]작업이 취소되었습니다.[/yellow]")
        raise typer.Exit(130)
    except typer.Exit:
        raise
    except Exception as exc:
        console.print(f"[red]예상치 못한 오류가 발생했습니다:[/red] {exc}")
        if "--debug" in sys.argv:
            console.print_exception()
        raise typer.Exit(1) from exc


if __name__ == "__main__":
    run()
