from __future__ import annotations

import json
import re
from typing import Any

from plane_cli.core.errors import NLUError
from plane_cli.core.models import SessionContext
from plane_cli.nlu.clarifier import Clarifier
from plane_cli.nlu.client import OpenAICompatibleNLUClient
from plane_cli.nlu.intents import INTENT_REGISTRY
from plane_cli.nlu.prompts import (
    build_clarification_messages,
    build_entity_messages,
    build_intent_messages,
)
from plane_cli.nlu.schemas import EntityExtraction, Intent, NLUResult, WorkItemReference


class NLUEngine:
    def __init__(
        self,
        *,
        llm_base_url: str | None = None,
        llm_api_key: str | None = None,
        llm_model: str = "gpt-4o-mini",
        confidence_threshold: float = 0.7,
        llm_client: OpenAICompatibleNLUClient | None = None,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.client = llm_client or OpenAICompatibleNLUClient(
            api_key=llm_api_key,
            model=llm_model,
            base_url=llm_base_url,
        )
        self.clarifier = Clarifier(threshold=confidence_threshold)

    def process(self, text: str, context: SessionContext) -> NLUResult:
        if not text.strip():
            return NLUResult(
                intent=Intent.CLARIFY,
                confidence=0.0,
                entities=EntityExtraction(),
                clarification_message="요청을 입력해 주세요.",
            )

        try:
            intent, intent_confidence, intent_reasoning = self._classify_intent(text, context)
            result = self._extract_entities(text, intent, context)
            result.intent = intent
            result.confidence = self._confidence_score(intent_confidence, result.confidence, result)
            if intent_reasoning and not result.reasoning:
                result.reasoning = intent_reasoning
            result = self._validate_and_finalize(text, result, context)
            return result
        except Exception as exc:
            raise NLUError(f"NLU 처리에 실패했습니다: {exc}") from exc

    def _classify_intent(
        self, text: str, context: SessionContext
    ) -> tuple[Intent, float, str | None]:
        payload = self.client.chat_json(
            messages=build_intent_messages(text, context), temperature=0.0
        )
        intent_value = str(payload.get("intent", Intent.UNKNOWN.value))
        confidence = self._safe_float(payload.get("confidence"), 0.0)
        reasoning = payload.get("reasoning")
        try:
            intent = Intent(intent_value)
        except ValueError:
            intent = Intent.UNKNOWN
        if intent == Intent.UNKNOWN:
            fallback = self._pattern_intent_fallback(text)
            if fallback is not None:
                intent = fallback
                confidence = max(confidence, 0.65)
        return intent, confidence, reasoning if isinstance(reasoning, str) else None

    def _extract_entities(self, text: str, intent: Intent, context: SessionContext) -> NLUResult:
        payload = self.client.chat_json(
            messages=build_entity_messages(text, intent, context),
            temperature=0.0,
        )
        entities = self._parse_entities(payload.get("entities", {}))
        missing_fields = payload.get("missing_fields", [])
        if not isinstance(missing_fields, list):
            missing_fields = []

        result = NLUResult(
            intent=intent,
            confidence=self._safe_float(payload.get("confidence"), 0.0),
            entities=entities,
            missing_fields=[str(field) for field in missing_fields],
            needs_confirmation=bool(payload.get("needs_confirmation", False)),
            clarification_message=self._safe_str(payload.get("clarification_message")),
            reasoning=self._safe_str(payload.get("reasoning")),
        )
        return result

    def _parse_entities(self, value: Any) -> EntityExtraction:
        if not isinstance(value, dict):
            return EntityExtraction()

        work_item_value = value.get("work_item")
        work_item: WorkItemReference | None = None
        if isinstance(work_item_value, dict):
            work_item = WorkItemReference(
                id=self._safe_str(work_item_value.get("id")),
                sequence_id=self._safe_str(work_item_value.get("sequence_id")),
                reference=self._safe_str(work_item_value.get("reference")),
            )

        return EntityExtraction(
            work_item=work_item,
            assignee=self._safe_str(value.get("assignee")),
            state_from=self._safe_state(value.get("state_from")),
            state_to=self._safe_state(value.get("state_to")),
            priority=self._safe_priority(value.get("priority")),
            item_type=self._safe_item_type(value.get("item_type")),
            title=self._safe_str(value.get("title")),
            description=self._safe_str(value.get("description")),
            date_range=self._safe_str(value.get("date_range")),
            report_scope=self._safe_str(value.get("report_scope")),
            search_query=self._safe_str(value.get("search_query")),
        )

    def _validate_and_finalize(
        self, text: str, result: NLUResult, context: SessionContext
    ) -> NLUResult:
        required = INTENT_REGISTRY.get(result.intent, {}).get("required_entities", [])
        if isinstance(required, list):
            for field_name in required:
                if field_name == "work_item":
                    if not result.entities.work_item or not result.entities.work_item.has_value():
                        if "work_item" not in result.missing_fields:
                            result.missing_fields.append("work_item")
                    continue
                value = getattr(result.entities, str(field_name), None)
                if value in (None, "") and str(field_name) not in result.missing_fields:
                    result.missing_fields.append(str(field_name))

        result = self.clarifier.apply(text=text, result=result, context=context)

        if result.confidence < self.confidence_threshold and not result.clarification_message:
            alt = self.clarifier.suggest_alternatives(text)
            result.clarification_message = "요청이 모호합니다. 예: " + " / ".join(alt[:2])

        if result.intent == Intent.DELETE_WORK_ITEM:
            result.needs_confirmation = True

        if result.clarification_message and result.confidence < self.confidence_threshold:
            clarification = self._llm_clarification(result)
            if clarification:
                result.clarification_message = clarification
                if result.intent == Intent.UNKNOWN:
                    result.intent = Intent.CLARIFY

        return result

    def _llm_clarification(self, result: NLUResult) -> str | None:
        try:
            messages = build_clarification_messages(result.model_dump_json(ensure_ascii=False))
            payload = self.client.chat_json(messages=messages, temperature=0.0)
            message = payload.get("clarification_message")
            if isinstance(message, str) and message.strip():
                return message.strip()
        except Exception:
            return None
        return None

    def _confidence_score(
        self, intent_score: float, entity_score: float, result: NLUResult
    ) -> float:
        score = (intent_score * 0.55) + (entity_score * 0.45)
        if result.missing_fields:
            score -= 0.15
        if result.intent == Intent.UNKNOWN:
            score -= 0.25
        return max(0.0, min(1.0, round(score, 3)))

    def _pattern_intent_fallback(self, text: str) -> Intent | None:
        normalized = text.lower()
        if re.search(r"[a-z]+-\d+", text):
            if any(token in normalized for token in ["상세", "자세히", "정보"]):
                return Intent.VIEW_WORK_ITEM
        for intent, meta in INTENT_REGISTRY.items():
            patterns = meta.get("korean_patterns", [])
            if isinstance(patterns, list) and any(
                str(pattern).lower() in normalized for pattern in patterns
            ):
                return intent
        if "daily report" in normalized or "데일리" in text or "일일" in text:
            return Intent.GENERATE_DAILY_REPORT
        if "weekly report" in normalized or "위클리" in text or "주간" in text:
            return Intent.GENERATE_WEEKLY_REPORT
        return None

    def _safe_str(self, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    def _safe_float(self, value: Any, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _safe_state(self, value: Any) -> str | None:
        text = self._safe_str(value)
        if text is None:
            return None
        normalized = text.lower()
        mapping = {
            "todo": "Todo",
            "to do": "Todo",
            "in progress": "In Progress",
            "진행중": "In Progress",
            "진행 중": "In Progress",
            "done": "Done",
            "완료": "Done",
            "cancelled": "Cancelled",
            "취소": "Cancelled",
        }
        return mapping.get(normalized, text)

    def _safe_priority(self, value: Any) -> str | None:
        text = self._safe_str(value)
        if text is None:
            return None
        normalized = text.lower()
        mapping = {
            "긴급": "urgent",
            "urgent": "urgent",
            "높음": "high",
            "high": "high",
            "보통": "medium",
            "medium": "medium",
            "낮음": "low",
            "low": "low",
        }
        return mapping.get(normalized, normalized)

    def _safe_item_type(self, value: Any) -> str | None:
        text = self._safe_str(value)
        if text is None:
            return None
        normalized = text.lower()
        mapping = {
            "task": "task",
            "태스크": "task",
            "작업": "task",
            "bug": "bug",
            "버그": "bug",
            "voc": "voc",
            "고객 요청": "voc",
            "feature": "feature",
            "기능": "feature",
        }
        return mapping.get(normalized, normalized)


class MockNLUEngine(NLUEngine):
    def __init__(self, confidence_threshold: float = 0.7) -> None:
        self.confidence_threshold = confidence_threshold
        self.clarifier = Clarifier(threshold=confidence_threshold)
        self.client = None

    def process(self, text: str, context: SessionContext) -> NLUResult:
        stripped = text.strip()
        if not stripped:
            return NLUResult(
                intent=Intent.CLARIFY,
                confidence=0.30,
                entities=EntityExtraction(),
                clarification_message="요청을 입력해 주세요.",
            )

        normalized_text, used_fuzzy = self._normalize_text(stripped)
        lower = normalized_text.lower()

        intent = Intent.UNKNOWN
        entities = EntityExtraction()
        match_quality = "none"
        clarification_message: str | None = None

        if lower in {"도와줘", "도움말", "help", "사용법"} or any(
            token in lower for token in ["도와줘", "도움말", "사용법", "help"]
        ):
            intent = Intent.HELP
            match_quality = "exact"
        elif any(
            token in lower
            for token in ["daily report", "데일리", "일일", "오늘 한 일", "오늘 업무"]
        ):
            intent = Intent.GENERATE_DAILY_REPORT
            match_quality = "exact"
        elif any(token in lower for token in ["weekly report", "위클리", "주간", "이번 주 리포트"]):
            intent = Intent.GENERATE_WEEKLY_REPORT
            match_quality = "exact"
        elif any(token in lower for token in ["코멘트", "댓글", "의견"]):
            intent = Intent.LIST_COMMENTS
            match_quality = "exact"
            entities.work_item = self._extract_work_item_reference(normalized_text, context)
        elif any(token in lower for token in ["삭제", "지워", "제거", "없애"]):
            intent = Intent.DELETE_WORK_ITEM
            match_quality = "exact"
            entities.work_item = self._extract_work_item_reference(normalized_text, context)
            if entities.work_item is None and context.last_focus_id:
                entities.work_item = WorkItemReference(reference="last_focus")
            if entities.work_item is None and any(
                token in lower for token in ["그거", "이거", "방금 본"]
            ):
                clarification_message = (
                    "무엇을 삭제할지 모르겠어요. 먼저 항목을 선택하거나 ID를 알려주세요."
                )
                match_quality = "partial"
        elif any(token in lower for token in ["옮겨", "이동", "변경", "전환", "바꿔", "->", "→"]):
            intent = Intent.MOVE_WORK_ITEM
            match_quality = "exact"
            entities.work_item = self._extract_work_item_reference(normalized_text, context)
            state_from, state_to = self._extract_state_transition(normalized_text)
            entities.state_from = state_from
            entities.state_to = state_to
            if entities.work_item is None or entities.state_to is None:
                match_quality = "partial"
        elif self._looks_like_move_without_verb(normalized_text, context):
            intent = Intent.MOVE_WORK_ITEM
            match_quality = "partial"
            entities.work_item = self._extract_work_item_reference(normalized_text, context)
            state_from, state_to = self._extract_state_transition(normalized_text)
            entities.state_from = state_from
            entities.state_to = state_to
            if entities.work_item is not None and entities.state_to is not None:
                match_quality = "exact"
        elif self._looks_like_create_request(lower, normalized_text):
            intent = Intent.CREATE_WORK_ITEM
            match_quality = "exact"
            entities.title = self._extract_title(normalized_text)
            entities.item_type = self._extract_item_type(lower)
            entities.priority = self._extract_priority(lower)
            if entities.title is None:
                match_quality = "partial"
        elif any(token in lower for token in ["보여", "조회", "목록", "리스트", "찾아"]) or any(
            token in lower
            for token in [
                "work-items",
                "워크아이템",
                "워크 아이템",
                "이슈",
                "카드",
                "아이템",
                "작업들",
                "것들",
                "할당",
            ]
        ):
            intent = Intent.LIST_WORK_ITEMS
            match_quality = "exact"
            entities.assignee = self._extract_assignee(normalized_text)
            entities.state_from = self._extract_list_state(normalized_text)
            entities.priority = self._extract_priority(lower)
            entities.item_type = self._extract_item_type(lower)
            entities.date_range = self._extract_date_range(normalized_text)
        elif lower in {"버그", "이슈", "작업", "카드", "그거"}:
            intent = Intent.CLARIFY
            match_quality = "partial"
            if lower == "버그":
                clarification_message = "버그를 생성할까요, 아니면 버그 목록을 조회할까요?"
            elif lower == "그거":
                if context.last_focus_id:
                    clarification_message = (
                        "어떤 작업을 할까요? 조회, 이동, 삭제 중에서 선택해 주세요."
                    )
                else:
                    clarification_message = (
                        "참조할 항목이 없어요. 먼저 항목을 조회하거나 ID를 알려주세요."
                    )
            else:
                clarification_message = "요청 의도가 모호해요. 생성/조회/변경 중 무엇을 원하시나요?"

        if "proj-" in lower and re.search(r"\b[A-Z]+-[A-Z]+\b", normalized_text):
            intent = Intent.CLARIFY
            match_quality = "partial"
            clarification_message = "ID 형식이 올바르지 않아요. 예: PROJ-123 형태로 입력해 주세요."

        if self._ambiguous_date_expression(normalized_text):
            intent = Intent.CLARIFY
            match_quality = "partial"
            clarification_message = (
                "날짜 표현이 모호합니다. 예: 이번 주, 지난주처럼 다시 알려주세요."
            )

        if intent == Intent.UNKNOWN and any(
            token in lower for token in ["옮겨줘", "삭제", "생성", "버그"]
        ):
            intent = Intent.CLARIFY
            match_quality = "partial"
            if "버그" in lower:
                clarification_message = "'로그인 버그'가 생성 요청인지 검색 요청인지 알려주세요."

        if intent == Intent.UNKNOWN:
            match_quality = "none"

        if used_fuzzy and match_quality == "exact":
            match_quality = "fuzzy"

        confidence = self._match_confidence(match_quality)

        result = NLUResult(
            intent=intent,
            confidence=confidence,
            entities=entities,
            clarification_message=clarification_message,
        )
        required = INTENT_REGISTRY.get(intent, {}).get("required_entities", [])
        if isinstance(required, list):
            for field_name in required:
                if field_name == "work_item":
                    if not entities.work_item or not entities.work_item.has_value():
                        result.missing_fields.append("work_item")
                elif getattr(entities, str(field_name), None) in (None, ""):
                    result.missing_fields.append(str(field_name))

        if result.missing_fields and result.confidence > 0.60:
            result.confidence = 0.60

        return self.clarifier.apply(text=text, result=result, context=context)

    def _normalize_text(self, text: str) -> tuple[str, bool]:
        normalized = text
        replacements = {
            "삭제해죠": "삭제해줘",
            "워크아이템": "work-items",
            "워크 아이템": "work items",
            "진행 중": "in progress",
            "진행중": "in progress",
            "완료": "done",
        }
        used_fuzzy = False
        for source, target in replacements.items():
            if source in normalized:
                normalized = normalized.replace(source, target)
                used_fuzzy = True
        return normalized, used_fuzzy

    def _match_confidence(self, match_quality: str) -> float:
        mapping = {
            "exact": 0.95,
            "fuzzy": 0.80,
            "partial": 0.60,
            "none": 0.30,
        }
        return mapping.get(match_quality, 0.30)

    def _extract_work_item_reference(
        self, text: str, context: SessionContext
    ) -> WorkItemReference | None:
        sequence_match = re.search(r"(?<![A-Za-z0-9])([A-Z]{2,}-\d+)(?![A-Za-z0-9])", text)
        if sequence_match:
            return WorkItemReference(sequence_id=sequence_match.group(1))

        lowered = text.lower()
        if any(
            token in lowered
            for token in ["그거", "이거", "그 카드", "이 카드", "그 아이템", "이 아이템", "방금 본"]
        ):
            if context.last_focus_id:
                return WorkItemReference(reference="last_focus")
            return None

        list_index = self._resolve_list_index(lowered)
        if list_index is not None and list_index < len(context.last_list):
            item = context.last_list[list_index]
            sequence = item.get("sequence_id")
            item_id = item.get("id")
            if isinstance(sequence, str) and sequence.strip():
                return WorkItemReference(sequence_id=sequence)
            if isinstance(item_id, str) and item_id.strip():
                return WorkItemReference(id=item_id)

        return None

    def _extract_state_transition(self, text: str) -> tuple[str | None, str | None]:
        lowered = text.lower()
        state_from: str | None = None
        state_to: str | None = None

        arrow_match = re.search(
            r"(todo|in progress|done|cancelled)\s*(->|→)\s*(todo|in progress|done|cancelled)",
            lowered,
        )
        if arrow_match:
            state_from = self._safe_state(arrow_match.group(1))
            state_to = self._safe_state(arrow_match.group(3))
            return state_from, state_to

        target_patterns = [
            r"(todo|in progress|done|cancelled)\s*로",
            r"(todo|in progress|done|cancelled)\s*으로",
        ]
        for pattern in target_patterns:
            match = re.search(pattern, lowered)
            if match:
                state_to = self._safe_state(match.group(1))
                break

        if "진행중" in text or "진행 중" in text or "in progress" in lowered:
            state_to = "In Progress"
        if "완료" in text or "done" in lowered:
            state_to = "Done"
        if "취소" in text or "cancelled" in lowered:
            state_to = "Cancelled"
        if "todo" in lowered and state_to is None and "옮" in text:
            state_to = "Todo"

        return state_from, state_to

    def _extract_title(self, text: str) -> str | None:
        quote = re.search(r"['\"]([^'\"]+)['\"]", text)
        if quote:
            return quote.group(1).strip()

        direct_match = re.search(
            r"(?:버그|태스크|작업|기능|voc|이슈)\s+(.+?)\s*(?:추가|생성|등록|만들)",
            text,
            re.IGNORECASE,
        )
        if direct_match:
            title = direct_match.group(1).strip()
            return title if title else None
        return None

    def _extract_item_type(self, lower: str) -> str | None:
        if "voc" in lower or "고객 요청" in lower:
            return "voc"
        if "버그" in lower or "bug" in lower:
            return "bug"
        if "태스크" in lower or "task" in lower or "작업" in lower:
            return "task"
        if "기능" in lower or "feature" in lower:
            return "feature"
        if "이슈" in lower:
            return "task"
        return None

    def _extract_priority(self, lower: str) -> str | None:
        if any(token in lower for token in ["긴급", "urgent"]):
            return "urgent"
        if any(token in lower for token in ["높은", "높음", "high"]):
            return "high"
        if any(token in lower for token in ["낮은", "낮음", "low"]):
            return "low"
        return None

    def _extract_assignee(self, text: str) -> str | None:
        if any(token in text for token in ["나", "내", "내게", "나에게"]):
            return "me"
        assignee_match = re.search(r"([가-힣]{2,4})\s*(담당|에게 할당)", text)
        if assignee_match:
            return assignee_match.group(1)
        return None

    def _extract_list_state(self, text: str) -> str | None:
        lowered = text.lower()
        if "todo" in lowered:
            return "Todo"
        if "in progress" in lowered or "진행중" in text or "진행 중" in text:
            return "In Progress"
        if "done" in lowered or "완료" in text:
            return "Done"
        return None

    def _extract_date_range(self, text: str) -> str | None:
        if "이번 주" in text:
            return "this_week"
        if "지난주" in text or "지난 주" in text:
            return "last_week"
        if "오늘" in text:
            return "today"
        return None

    def _ambiguous_date_expression(self, text: str) -> bool:
        tokens = ["어제", "오늘", "내일", "모레"]
        found = [token for token in tokens if token in text]
        return len(found) >= 2

    def _resolve_list_index(self, lowered_text: str) -> int | None:
        index_map = {
            "첫": 0,
            "첫째": 0,
            "첫 번째": 0,
            "첫번째": 0,
            "두": 1,
            "둘": 1,
            "둘째": 1,
            "두 번째": 1,
            "두번째": 1,
            "세": 2,
            "셋": 2,
            "셋째": 2,
            "세 번째": 2,
            "세번째": 2,
        }

        for token, index in index_map.items():
            if token in lowered_text and any(
                keyword in lowered_text for keyword in ["카드", "아이템", "항목"]
            ):
                return index

        number_match = re.search(r"(\d+)\s*번째", lowered_text)
        if number_match:
            return int(number_match.group(1)) - 1
        return None

    def _looks_like_create_request(self, lower: str, original_text: str) -> bool:
        has_create_token = any(
            token in lower for token in ["추가", "생성", "만들", "등록", "신규", "새 "]
        )
        has_item_type = any(
            token in lower for token in ["버그", "태스크", "task", "voc", "기능", "이슈"]
        )
        has_title = self._extract_title(original_text) is not None
        return has_create_token or (has_item_type and has_title)

    def _looks_like_move_without_verb(self, text: str, context: SessionContext) -> bool:
        state_from, state_to = self._extract_state_transition(text)
        has_state_signal = state_to is not None or state_from is not None
        has_arrow = "->" in text or "→" in text
        has_target = self._extract_work_item_reference(text, context) is not None
        return has_state_signal and (has_arrow or has_target)
