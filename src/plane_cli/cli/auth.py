# pyright: reportMissingImports=false
from __future__ import annotations

import typer
from rich.console import Console

from plane_cli.core.auth import delete_api_key, get_api_key, store_api_key
from plane_cli.core.config import load_config, save_config
from plane_cli.core.errors import ConfigurationError
from plane_cli.core.models import ProfileConfig

app = typer.Typer(help="인증 관리")
console = Console()


@app.command("login")
def login(
    host: str = typer.Option(..., "--host", help="Plane API 호스트 URL"),
    api_key: str = typer.Option(..., "--api-key", help="Plane API 키", hide_input=True),
    workspace: str = typer.Option(..., "--workspace", help="워크스페이스 슬러그"),
    profile: str = typer.Option("default", "--profile", help="저장할 프로필 이름"),
) -> None:
    try:
        store_api_key(host, workspace, api_key)
        config = load_config()
        config.profiles[profile] = ProfileConfig(host=host, workspace=workspace)
        config.default_profile = profile
        save_config(config)
        console.print(f"[green]로그인 완료[/green] (프로필: {profile})")
    except Exception as exc:
        console.print(f"[red]로그인 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("status")
def status(ctx: typer.Context) -> None:
    try:
        config = load_config()
        selected = (ctx.obj or {}).get("profile") or config.default_profile
        profile = config.profiles.get(selected)
        if profile is None:
            raise ConfigurationError(f"프로필 '{selected}'을(를) 찾을 수 없습니다.")

        saved_key = get_api_key(profile.host, profile.workspace or "")
        console.print(f"프로필: {selected}")
        console.print(f"호스트: {profile.host}")
        console.print(f"워크스페이스: {profile.workspace or '미설정'}")
        console.print(f"프로젝트: {profile.project or '미설정'}")
        console.print("API 키: 저장됨" if saved_key else "API 키: 미설정")
    except Exception as exc:
        console.print(f"[red]상태 조회 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("logout")
def logout(ctx: typer.Context) -> None:
    try:
        config = load_config()
        selected = (ctx.obj or {}).get("profile") or config.default_profile
        profile = config.profiles.get(selected)
        if profile is None:
            raise ConfigurationError(f"프로필 '{selected}'을(를) 찾을 수 없습니다.")

        delete_api_key(profile.host, profile.workspace or "")
        del config.profiles[selected]

        if not config.profiles:
            config.default_profile = "default"
        elif config.default_profile == selected:
            config.default_profile = next(iter(config.profiles.keys()))

        save_config(config)
        console.print(f"[green]로그아웃 완료[/green] (프로필: {selected})")
    except Exception as exc:
        console.print(f"[red]로그아웃 실패:[/red] {exc}")
        raise typer.Exit(1) from exc
