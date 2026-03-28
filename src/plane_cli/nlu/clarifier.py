from __future__ import annotations

from typing import Any

from plane_cli.nlu.schemas import Intent, NLUResult


class Clarifier:
    def __init__(self, threshold: float = 0.7) -> None:
        self.threshold = threshold

    def apply(self, text: str, result: NLUResult, context: Any | None = None) -> NLUResult:
        context_data = self._context_dict(context)
        if result.intent == Intent.DELETE_WORK_ITEM:
            result.needs_confirmation = True
        if self._is_bulk_operation(text, result.intent):
            result.needs_confirmation = True

        if not result.clarification_message:
            if result.missing_fields:
                result.clarification_message = self._missing_fields_message(result)
            elif self._ambiguous_reference(result, context_data):
                result.clarification_message = (
                    "대상 항목이 모호합니다. ID(예: PROJ-123)를 알려주세요."
                )
            elif result.confidence < self.threshold:
                result.clarification_message = self._low_confidence_message(result)

        if result.clarification_message and result.intent == Intent.UNKNOWN:
            result.intent = Intent.CLARIFY

        return result

    def suggest_alternatives(self, text: str) -> list[str]:
        base = [
            "나에게 할당된 모든 work-items 보여줘",
            "PROJ-123을 In Progress로 옮겨줘",
            "Daily Report 작성해줘",
        ]
        if "삭제" in text:
            return ["삭제할 항목 ID를 알려줘", "PROJ-123 삭제해줘"]
        return base

    def _missing_fields_message(self, result: NLUResult) -> str:
        if "work_item" in result.missing_fields:
            return "어떤 work-item인지 알려주세요. ID(예: PROJ-123)나 '방금 본 거'라고 입력할 수 있어요."
        if "state_to" in result.missing_fields:
            return "어떤 상태로 옮길까요? (Todo, In Progress, Done, Cancelled)"
        if "title" in result.missing_fields:
            return "새로 만들 항목의 제목을 알려주세요."
        if "search_query" in result.missing_fields:
            return "검색할 키워드를 알려주세요."
        return "요청 처리에 필요한 정보가 부족합니다. 조금 더 구체적으로 알려주세요."

    def _low_confidence_message(self, result: NLUResult) -> str:
        intent_hint = ", ".join(self._intent_hint(result.intent))
        return f"요청을 완전히 이해하지 못했어요. 원하시는 작업이 {intent_hint} 중 어떤 것인지 알려주세요."

    def _intent_hint(self, intent: Intent) -> list[str]:
        mapping = {
            Intent.LIST_WORK_ITEMS: ["목록 조회", "검색"],
            Intent.MOVE_WORK_ITEM: ["상태 변경", "상세 조회"],
            Intent.CREATE_WORK_ITEM: ["신규 생성", "목록 조회"],
            Intent.DELETE_WORK_ITEM: ["삭제", "상세 조회"],
        }
        return mapping.get(intent, ["목록 조회", "상태 변경", "신규 생성"])

    def _ambiguous_reference(self, result: NLUResult, context: dict[str, Any]) -> bool:
        if not result.entities.work_item:
            return False
        ref = result.entities.work_item.reference
        if ref != "last_focus":
            return False
        return not context.get("last_focus_id")

    def _is_bulk_operation(self, text: str, intent: Intent) -> bool:
        if intent != Intent.MOVE_WORK_ITEM:
            return False
        return any(token in text for token in ["모든", "전체", "일괄", "bulk"])

    def _context_dict(self, context: Any | None) -> dict[str, Any]:
        if context is None:
            return {}
        if hasattr(context, "model_dump"):
            data = context.model_dump()
            if isinstance(data, dict):
                return data
            return {}
        if isinstance(context, dict):
            return context
        return {}
