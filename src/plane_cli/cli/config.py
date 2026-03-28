# pyright: reportMissingImports=false
from __future__ import annotations

import typer
from rich.console import Console

from plane_cli.core.config import load_config, set_active_profile

app = typer.Typer(help="설정 관리")
console = Console()


@app.command("show")
def show_config() -> None:
    config = load_config()
    console.print(f"기본 프로필: {config.default_profile}")
    for name, profile in config.profiles.items():
        console.print(
            f"- {name}: host={profile.host}, workspace={profile.workspace}, project={profile.project}"
        )


@app.command("use")
def use_profile(name: str = typer.Argument(..., help="활성화할 프로필 이름")) -> None:
    try:
        set_active_profile(name)
        console.print(f"활성 프로필을 '{name}'(으)로 변경했습니다.")
    except Exception as exc:
        console.print(f"[red]프로필 변경 실패:[/red] {exc}")
        raise typer.Exit(1) from exc
