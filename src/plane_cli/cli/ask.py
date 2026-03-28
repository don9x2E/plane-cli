# pyright: reportMissingImports=false
from __future__ import annotations

import typer
from rich.console import Console

from plane_cli.core.models import SessionContext
from plane_cli.nlu.engine import MockNLUEngine
from plane_cli.session.store import add_message, create_session

console = Console()


def ask_command(
    query: str = typer.Argument(..., help="자연어 질의"),
) -> None:
    try:
        engine = MockNLUEngine()
        result = engine.process(query, SessionContext())

        session = create_session()
        add_message(session.id, "user", query, None)
        add_message(session.id, "assistant", f"intent={result.intent.value}", result.intent.value)

        console.print(f"의도: {result.intent.value}")
        console.print(f"신뢰도: {result.confidence:.2f}")
        if result.missing_fields:
            console.print(f"추가 정보 필요: {', '.join(result.missing_fields)}")
        elif result.clarification_message:
            console.print(result.clarification_message)
        else:
            console.print("요청을 처리할 준비가 되었습니다.")
    except Exception as exc:
        console.print(f"[red]질의 처리 실패:[/red] {exc}")
        raise typer.Exit(1) from exc
