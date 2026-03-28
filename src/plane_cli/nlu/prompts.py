from __future__ import annotations

import json
from typing import Any

from plane_cli.nlu.intents import INTENT_REGISTRY
from plane_cli.nlu.schemas import Intent


NLU_SYSTEM_PROMPT = """
당신은 Plane CLI용 한국어 NLU 엔진이다.
목표: 사용자 발화를 intent와 entities로 구조화한다.

반드시 JSON 객체만 출력한다. 마크다운 금지.
{
  "intent": "list_work_items|view_work_item|move_work_item|create_work_item|delete_work_item|list_comments|search_work_items|generate_daily_report|generate_weekly_report|help|clarify|unknown",
  "confidence": 0.0,
  "entities": {
    "work_item": {"id": null, "sequence_id": null, "reference": null},
    "assignee": null,
    "state_from": null,
    "state_to": null,
    "priority": null,
    "item_type": null,
    "title": null,
    "description": null,
    "date_range": null,
    "report_scope": null,
    "search_query": null
  },
  "missing_fields": [],
  "needs_confirmation": false,
  "clarification_message": null,
  "reasoning": null
}

한국어 규칙:
- 띄어쓰기 오타, 존댓말/반말을 동일 의미로 해석한다.
- "그거", "그 카드", "방금 본 거" -> work_item.reference="last_focus".
- "방금 만든 거" -> work_item.reference="last_created".
- "첫 번째", "두 번째" -> "last_list[0]", "last_list[1]".
- "나", "내", "나에게" -> assignee="me".
- 상태값은 Todo, In Progress, Done, Cancelled로 정규화.
- priority는 urgent|high|medium|low, item_type은 task|bug|voc|feature.
- confidence < 0.7이면 clarify intent 또는 clarification_message를 사용.
- delete_work_item 또는 일괄 변경은 needs_confirmation=true.

의도 예시:
- list_work_items: "나에게 할당된 모든 work-items 보여줘"
- move_work_item: "Todo -> In Progress로 옮겨줘"
- create_work_item: "신규 VOC 'XXX' 아이템 추가해줘"
- delete_work_item: "삭제해줘"
- generate_daily_report: "Daily Report 작성해줘"
""".strip()


INTENT_CLASSIFICATION_PROMPT = """
아래 사용자 입력의 intent만 분류하라.
출력 JSON: {"intent":"...","confidence":0.0,"reasoning":"..."}
""".strip()


ENTITY_EXTRACTION_PROMPT = """
주어진 intent에 맞게 entities를 추출하라.
출력 JSON:
{
  "entities": {...},
  "missing_fields": [],
  "needs_confirmation": false,
  "clarification_message": null,
  "confidence": 0.0,
  "reasoning": "..."
}
""".strip()


CLARIFICATION_PROMPT = """
입력이 모호하거나 정보가 부족하다.
사용자에게 한국어로 1문장 질문을 만든다.
출력 JSON: {"clarification_message":"..."}
""".strip()


def _intent_reference_text() -> str:
    lines: list[str] = []
    for intent, info in INTENT_REGISTRY.items():
        lines.append(
            f"- {intent.value}: patterns={info.get('korean_patterns', [])}, required={info.get('required_entities', [])}, examples={info.get('examples', [])}"
        )
    return "\n".join(lines)


def format_context(context: Any) -> str:
    if context is None:
        return "{}"
    if hasattr(context, "model_dump"):
        return json.dumps(context.model_dump(), ensure_ascii=False)
    if isinstance(context, dict):
        return json.dumps(context, ensure_ascii=False)
    return "{}"


def build_intent_messages(text: str, context: Any) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": NLU_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"{INTENT_CLASSIFICATION_PROMPT}\n"
                f"intent_reference:\n{_intent_reference_text()}\n"
                f"session_context={format_context(context)}\n"
                f"user_input={text}"
            ),
        },
    ]


def build_entity_messages(text: str, intent: Intent, context: Any) -> list[dict[str, str]]:
    intent_meta = INTENT_REGISTRY.get(intent, {})
    return [
        {"role": "system", "content": NLU_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"{ENTITY_EXTRACTION_PROMPT}\n"
                f"intent={intent.value}\n"
                f"required_entities={intent_meta.get('required_entities', [])}\n"
                f"optional_entities={intent_meta.get('optional_entities', [])}\n"
                f"session_context={format_context(context)}\n"
                f"user_input={text}"
            ),
        },
    ]


def build_clarification_messages(result_json: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": NLU_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"{CLARIFICATION_PROMPT}\ncurrent_result={result_json}",
        },
    ]
