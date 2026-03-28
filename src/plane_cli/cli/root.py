# pyright: reportMissingImports=false
from __future__ import annotations

import typer

from plane_cli import __version__

app = typer.Typer(
    name="plane",
    help="Plane CLI - 프로젝트 관리 도구",
    no_args_is_help=True,
    rich_markup_mode="rich",
)


def _version_callback(show_version: bool) -> None:
    if show_version:
        typer.echo(f"plane-cli {__version__}")
        raise typer.Exit()


@app.callback()
def root_callback(
    ctx: typer.Context,
    profile: str | None = typer.Option(None, "--profile", help="사용할 프로필 이름"),
    workspace: str | None = typer.Option(None, "--workspace", help="워크스페이스 슬러그"),
    project: str | None = typer.Option(None, "--project", help="프로젝트 ID"),
    output_format: str | None = typer.Option(
        None,
        "--format",
        help="출력 형식 (table, json, yaml, markdown)",
    ),
    debug: bool = typer.Option(False, "--debug", help="디버그 모드"),
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="버전 출력 후 종료",
    ),
) -> None:
    ctx.obj = {
        "profile": profile,
        "workspace": workspace,
        "project": project,
        "format": output_format,
        "debug": debug,
    }


def register_subcommands() -> None:
    from plane_cli.cli import ask, auth, chat, config, issue, report, version

    app.add_typer(auth.app, name="auth", help="인증 관리")
    app.add_typer(config.app, name="config", help="설정 관리")
    app.add_typer(issue.app, name="issue", help="이슈 관리")
    app.add_typer(report.app, name="report", help="리포트 생성")
    app.command("ask")(ask.ask_command)
    app.command("chat")(chat.chat_command)
    app.command("version")(version.version_command)


register_subcommands()
