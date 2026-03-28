# pyright: reportMissingImports=false
from __future__ import annotations

import typer
from rich.console import Console
from rich.prompt import Prompt

from plane_cli.core.models import SessionContext
from plane_cli.nlu.engine import MockNLUEngine
from plane_cli.session.store import add_message, create_session, get_history

console = Console()


def chat_command() -> None:
    session = create_session()
    engine = MockNLUEngine()
    context = SessionContext()

    console.print("대화형 모드를 시작합니다. 'quit' 또는 'exit'로 종료하세요.")
    while True:
        user_input = Prompt.ask("질문")
        text = user_input.strip()
        if not text:
            continue
        if text.lower() in {"quit", "exit"}:
            console.print("대화를 종료합니다.")
            break

        result = engine.process(text, context)
        reply = f"의도={result.intent.value}, 신뢰도={result.confidence:.2f}"

        add_message(session.id, "user", text, None)
        add_message(session.id, "assistant", reply, result.intent.value)
        console.print(reply)

    history = get_history(session.id, limit=10)
    if history:
        console.print("최근 대화 기록:")
        for message in history:
            console.print(f"- {message.role}: {message.content}")
