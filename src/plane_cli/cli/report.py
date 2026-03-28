# pyright: reportMissingImports=false
from __future__ import annotations

from datetime import date, datetime, timedelta

import typer
from rich.console import Console

from plane_cli.cli.common import build_gateway, get_runtime_profile, resolve_output_format
from plane_cli.output.renderers import render_by_format

app = typer.Typer(help="리포트 생성")
console = Console()


def _coerce_date(value: str | None, *, default: date) -> date:
    if value is None:
        return default
    return datetime.strptime(value, "%Y-%m-%d").date()


@app.command("daily")
def daily_report(
    ctx: typer.Context,
    assignee: str = typer.Option("me", "--assignee", help="담당자"),
    date_value: str | None = typer.Option(None, "--date", help="조회 날짜 (YYYY-MM-DD)"),
) -> None:
    try:
        profile = get_runtime_profile(ctx)
        if not profile.project:
            raise typer.BadParameter(
                "프로젝트가 필요합니다. --project 옵션 또는 설정을 확인하세요."
            )

        target_date = _coerce_date(date_value, default=date.today())
        gateway = build_gateway(ctx)
        filters = {"assignee": assignee}
        items = gateway.list_work_items(profile.project, filters)

        done_items = [item for item in items if item.state and item.state.group == "completed"]
        in_progress_items = [item for item in items if item.state and item.state.group == "started"]

        markdown = [
            f"# 일일 리포트 ({target_date.isoformat()})",
            f"- 담당자: {assignee}",
            f"- 프로젝트: {profile.project}",
            "",
            "## 완료",
        ]
        markdown.extend(
            [f"- {item.sequence_id or item.id}: {item.name}" for item in done_items] or ["- 없음"]
        )
        markdown.append("")
        markdown.append("## 진행 중")
        markdown.extend(
            [f"- {item.sequence_id or item.id}: {item.name}" for item in in_progress_items]
            or ["- 없음"]
        )

        output_format = resolve_output_format(ctx, "markdown")
        render_by_format(output_format, "\n".join(markdown))
    except Exception as exc:
        console.print(f"[red]일일 리포트 생성 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("weekly")
def weekly_report(
    ctx: typer.Context,
    assignee: str = typer.Option("me", "--assignee", help="담당자"),
    start_date: str | None = typer.Option(None, "--start-date", help="주 시작일 (YYYY-MM-DD)"),
) -> None:
    try:
        profile = get_runtime_profile(ctx)
        if not profile.project:
            raise typer.BadParameter(
                "프로젝트가 필요합니다. --project 옵션 또는 설정을 확인하세요."
            )

        today = date.today()
        monday = today - timedelta(days=today.weekday())
        start = _coerce_date(start_date, default=monday)
        end = start + timedelta(days=6)

        gateway = build_gateway(ctx)
        filters = {"assignee": assignee}
        items = gateway.list_work_items(profile.project, filters)

        by_state: dict[str, int] = {}
        for item in items:
            state_name = item.state.name if item.state else "미분류"
            by_state[state_name] = by_state.get(state_name, 0) + 1

        markdown = [
            f"# 주간 리포트 ({start.isoformat()} ~ {end.isoformat()})",
            f"- 담당자: {assignee}",
            f"- 프로젝트: {profile.project}",
            "",
            "## 상태별 개수",
        ]
        markdown.extend(
            [f"- {name}: {count}건" for name, count in sorted(by_state.items())] or ["- 없음"]
        )

        output_format = resolve_output_format(ctx, "markdown")
        render_by_format(output_format, "\n".join(markdown))
    except Exception as exc:
        console.print(f"[red]주간 리포트 생성 실패:[/red] {exc}")
        raise typer.Exit(1) from exc
