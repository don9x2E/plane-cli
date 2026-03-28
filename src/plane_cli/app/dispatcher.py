from __future__ import annotations

import importlib
from typing import Any

from pydantic import BaseModel, Field

from plane_cli.core.errors import PlaneCLIError, ValidationError
from plane_cli.nlu.schemas import Intent, NLUResult
from plane_cli.session.store import Session


class DispatchResult(BaseModel):
    success: bool
    intent: Intent
    data: Any | None = None
    message: str | None = None
    requires_confirmation: bool = False
    confirmation_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class IntentDispatcher:
    def __init__(self, services: dict, session: Session):
        self.services = services
        self.session = session
        resolvers_module = importlib.import_module("plane_cli.app.resolvers")
        self.resolver = resolvers_module.EntityResolver(services["gateway"], session)

    async def dispatch(self, nlu_result: NLUResult) -> DispatchResult:
        if nlu_result.needs_clarification():
            return DispatchResult(
                success=False,
                intent=nlu_result.intent,
                message=nlu_result.clarification_message or "요청을 처리하기에 정보가 부족합니다.",
                metadata={"missing_fields": nlu_result.missing_fields},
            )

        try:
            data = await self._route(nlu_result)
            return DispatchResult(success=True, intent=nlu_result.intent, data=data)
        except PlaneCLIError as exc:
            return DispatchResult(success=False, intent=nlu_result.intent, message=str(exc))
        except Exception as exc:
            return DispatchResult(
                success=False,
                intent=nlu_result.intent,
                message=f"요청 처리 중 알 수 없는 오류가 발생했습니다: {exc}",
            )

    async def execute_with_confirmation(
        self,
        nlu_result: NLUResult,
        auto_confirm: bool = False,
    ) -> DispatchResult:
        if nlu_result.intent == Intent.DELETE_WORK_ITEM and not auto_confirm:
            return DispatchResult(
                success=False,
                intent=nlu_result.intent,
                requires_confirmation=True,
                confirmation_message="정말 삭제할까요? 이 작업은 되돌릴 수 없습니다.",
            )

        if nlu_result.needs_confirmation and not auto_confirm:
            return DispatchResult(
                success=False,
                intent=nlu_result.intent,
                requires_confirmation=True,
                confirmation_message="이 작업을 실행할까요?",
            )

        return await self.dispatch(nlu_result)

    async def _route(self, nlu_result: NLUResult) -> Any:
        intent = nlu_result.intent
        entities = nlu_result.entities

        work_items = self.services.get("work_items")
        comments = self.services.get("comments")
        reports = self.services.get("reports")

        if intent == Intent.LIST_WORK_ITEMS:
            if work_items is None:
                raise ValidationError("work_items 서비스가 초기화되지 않았습니다.")
            return await work_items.list_items(
                assignee=entities.assignee,
                state=entities.state_from,
                priority=entities.priority,
                date_range=entities.date_range,
            )

        if intent == Intent.VIEW_WORK_ITEM:
            if work_items is None:
                raise ValidationError("work_items 서비스가 초기화되지 않았습니다.")
            if not entities.work_item:
                raise ValidationError("조회할 작업 항목이 필요합니다.")
            item_id = await self.resolver.resolve_work_item(entities.work_item)
            return await work_items.get_item(item_id)

        if intent == Intent.CREATE_WORK_ITEM:
            if work_items is None:
                raise ValidationError("work_items 서비스가 초기화되지 않았습니다.")
            if not entities.title:
                raise ValidationError("생성할 작업 항목 제목이 필요합니다.")
            return await work_items.create_item(
                title=entities.title,
                description=entities.description,
                item_type=entities.item_type or "task",
                priority=entities.priority or "none",
                assignee=entities.assignee,
            )

        if intent == Intent.MOVE_WORK_ITEM:
            if work_items is None:
                raise ValidationError("work_items 서비스가 초기화되지 않았습니다.")
            if not entities.work_item:
                raise ValidationError("이동할 작업 항목이 필요합니다.")
            if not entities.state_to:
                raise ValidationError("변경할 상태가 필요합니다.")
            item_id = await self.resolver.resolve_work_item(entities.work_item)
            return await work_items.move_item(item_id, entities.state_to)

        if intent == Intent.DELETE_WORK_ITEM:
            if work_items is None:
                raise ValidationError("work_items 서비스가 초기화되지 않았습니다.")
            if not entities.work_item:
                raise ValidationError("삭제할 작업 항목이 필요합니다.")
            item_id = await self.resolver.resolve_work_item(entities.work_item)
            return await work_items.delete_item(item_id)

        if intent == Intent.SEARCH_WORK_ITEMS:
            if work_items is None:
                raise ValidationError("work_items 서비스가 초기화되지 않았습니다.")
            if not entities.search_query:
                raise ValidationError("검색어가 필요합니다.")
            return await work_items.search_items(entities.search_query)

        if intent == Intent.LIST_COMMENTS:
            if comments is None:
                raise ValidationError("comments 서비스가 초기화되지 않았습니다.")
            if not entities.work_item:
                raise ValidationError("코멘트를 조회할 작업 항목이 필요합니다.")
            item_id = await self.resolver.resolve_work_item(entities.work_item)
            return await comments.list_comments(item_id)

        if intent == Intent.GENERATE_DAILY_REPORT:
            if reports is None:
                raise ValidationError("reports 서비스가 초기화되지 않았습니다.")
            return await reports.generate_daily_report(
                assignee=entities.assignee or "me",
                date=entities.date_range or "today",
            )

        if intent == Intent.GENERATE_WEEKLY_REPORT:
            if reports is None:
                raise ValidationError("reports 서비스가 초기화되지 않았습니다.")
            return await reports.generate_weekly_report(
                assignee=entities.assignee or "me",
                start_date=entities.date_range or "this_week",
            )

        if intent == Intent.HELP:
            return {
                "message": "가능한 작업: 목록 조회, 상세 조회, 생성, 이동, 삭제, 코멘트 조회, 검색, 일일/주간 리포트",
            }

        if intent in {Intent.CLARIFY, Intent.UNKNOWN}:
            return {"message": "요청을 다시 설명해 주세요."}

        raise ValidationError(f"지원하지 않는 의도입니다: {intent.value}")
