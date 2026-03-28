# pyright: reportMissingImports=false
from __future__ import annotations

from typing import Any

import typer
from rich.console import Console

from plane_cli.cli.common import build_gateway, get_runtime_profile, resolve_output_format
from plane_cli.output.renderers import render_by_format
from plane_cli.output.tables import COMMENT_COLUMNS, WORK_ITEM_COLUMNS
from plane_cli.session.context import ContextManager
from plane_cli.session.store import Session, get_session, update_session

app = typer.Typer(help="결정적 이슈 명령")
console = Console()
context_manager = ContextManager()


def _session_id_for(profile_workspace: str | None, project: str | None) -> str:
    workspace_key = profile_workspace or "default-workspace"
    project_key = project or "default-project"
    return f"{workspace_key}:{project_key}"


def _load_or_create_session(workspace: str | None, project: str | None) -> Session:
    session_id = _session_id_for(workspace, project)
    session = get_session(session_id)
    if session is not None:
        return session

    session = Session(id=session_id, workspace=workspace, project=project)
    update_session(session)
    return session


def _normalize_work_item(item: Any) -> dict[str, Any]:
    assignees = ", ".join([user.display_name or user.email or user.id for user in item.assignees])
    return {
        "id": item.id,
        "sequence_id": str(item.sequence_id or item.id),
        "name": item.name,
        "state": item.state.name if item.state else "",
        "priority": item.priority or "",
        "assignees": assignees,
        "description": item.description or "",
        "updated_at": item.updated_at.isoformat() if item.updated_at else "",
    }


def _normalize_comment(item: Any) -> dict[str, Any]:
    actor = item.actor.display_name if item.actor and item.actor.display_name else ""
    created = item.created_at.isoformat() if item.created_at else ""
    return {
        "actor": actor,
        "comment_html": item.comment_html or "",
        "created_at": created,
    }


@app.command("list")
def list_issues(
    ctx: typer.Context,
    assignee: str | None = typer.Option(None, "--assignee", help="담당자 (me 또는 사용자 ID)"),
    state: str | None = typer.Option(None, "--state", help="상태 이름 또는 ID"),
    priority: str | None = typer.Option(None, "--priority", help="우선순위"),
    output_format: str | None = typer.Option(None, "--format", help="출력 형식"),
) -> None:
    try:
        profile = get_runtime_profile(ctx)
        if not profile.project:
            raise typer.BadParameter(
                "프로젝트가 필요합니다. --project 옵션 또는 설정을 확인하세요."
            )

        filters = {
            k: v
            for k, v in {"assignee": assignee, "state": state, "priority": priority}.items()
            if v
        }
        gateway = build_gateway(ctx)
        items = gateway.list_work_items(profile.project, filters)
        normalized = [_normalize_work_item(item) for item in items]

        session = _load_or_create_session(profile.workspace, profile.project)
        context_manager.update_list(session, items)
        update_session(session)

        render_by_format(
            resolve_output_format(ctx, output_format), normalized, columns=WORK_ITEM_COLUMNS
        )
    except Exception as exc:
        console.print(f"[red]이슈 목록 조회 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("view")
def view_issue(ctx: typer.Context, id: str = typer.Argument(..., help="이슈 ID 또는 참조")) -> None:
    try:
        profile = get_runtime_profile(ctx)
        session = _load_or_create_session(profile.workspace, profile.project)
        target_id = context_manager.resolve_reference(id, session) or id

        gateway = build_gateway(ctx)
        item = gateway.get_work_item(target_id)

        context_manager.update_focus(session, item)
        update_session(session)

        render_by_format("yaml", _normalize_work_item(item))
    except Exception as exc:
        console.print(f"[red]이슈 조회 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("create")
def create_issue(
    ctx: typer.Context,
    title: str = typer.Option(..., "--title", help="이슈 제목"),
    description: str | None = typer.Option(None, "--description", help="이슈 설명"),
    type: str = typer.Option("task", "--type", help="이슈 타입"),
    priority: str = typer.Option("none", "--priority", help="우선순위"),
) -> None:
    try:
        profile = get_runtime_profile(ctx)
        if not profile.project:
            raise typer.BadParameter(
                "프로젝트가 필요합니다. --project 옵션 또는 설정을 확인하세요."
            )

        gateway = build_gateway(ctx)
        payload: dict[str, Any] = {
            "name": title,
            "description": description,
            "type": type,
            "priority": priority,
        }
        item = gateway.create_work_item(profile.project, payload)

        session = _load_or_create_session(profile.workspace, profile.project)
        context_manager.update_focus(session, item)
        session.last_created_id = item.id
        update_session(session)

        console.print(f"[green]이슈 생성 완료:[/green] {item.sequence_id or item.id}")
    except Exception as exc:
        console.print(f"[red]이슈 생성 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("move")
def move_issue(
    ctx: typer.Context,
    id: str = typer.Argument(..., help="이슈 ID 또는 참조"),
    to: str = typer.Option(..., "--to", help="이동할 상태 ID 또는 이름"),
) -> None:
    try:
        profile = get_runtime_profile(ctx)
        session = _load_or_create_session(profile.workspace, profile.project)
        target_id = context_manager.resolve_reference(id, session) or id

        gateway = build_gateway(ctx)
        moved = gateway.move_work_item(target_id, to)

        context_manager.update_focus(session, moved)
        update_session(session)
        console.print(f"[green]상태 변경 완료:[/green] {moved.sequence_id or moved.id} -> {to}")
    except Exception as exc:
        console.print(f"[red]이슈 이동 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("delete")
def delete_issue(
    ctx: typer.Context, id: str = typer.Argument(..., help="이슈 ID 또는 참조")
) -> None:
    try:
        profile = get_runtime_profile(ctx)
        session = _load_or_create_session(profile.workspace, profile.project)
        target_id = context_manager.resolve_reference(id, session) or id

        if not typer.confirm(f"정말 '{id}' 이슈를 삭제하시겠습니까?", default=False):
            console.print("삭제를 취소했습니다.")
            raise typer.Exit()

        gateway = build_gateway(ctx)
        gateway.delete_work_item(target_id)
        console.print(f"[green]삭제 완료:[/green] {id}")
    except Exception as exc:
        console.print(f"[red]이슈 삭제 실패:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("comments")
def list_comments(
    ctx: typer.Context, id: str = typer.Argument(..., help="이슈 ID 또는 참조")
) -> None:
    try:
        profile = get_runtime_profile(ctx)
        session = _load_or_create_session(profile.workspace, profile.project)
        target_id = context_manager.resolve_reference(id, session) or id

        gateway = build_gateway(ctx)
        comments = gateway.list_comments(target_id)
        normalized = [_normalize_comment(comment) for comment in comments]
        render_by_format(resolve_output_format(ctx), normalized, columns=COMMENT_COLUMNS)
    except Exception as exc:
        console.print(f"[red]코멘트 조회 실패:[/red] {exc}")
        raise typer.Exit(1) from exc
