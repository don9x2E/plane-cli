from __future__ import annotations

import asyncio
import re
from datetime import date, datetime, timedelta

from plane_cli.core.errors import APIError, NotFoundError, ValidationError
from plane_cli.plane.gateway import (
    PlaneGateway,
    PlaneGatewayError,
    PlaneNotFoundError,
    PlaneValidationError,
)
from plane_cli.plane.models import State, WorkItem
from plane_cli.session.context import ContextManager
from plane_cli.session.store import Session, update_session


class WorkItemsService:
    def __init__(self, gateway: PlaneGateway, session: Session):
        self.gateway = gateway
        self.session = session
        self.context_manager = ContextManager()

    async def list_items(
        self,
        assignee: str | None = None,
        state: str | None = None,
        priority: str | None = None,
        date_range: str | None = None,
    ) -> list[WorkItem]:
        project_id = self._require_project()
        filters: dict[str, str] = {}

        if assignee:
            filters["assignee"] = await self._resolve_assignee(assignee)

        if priority:
            filters["priority"] = self._normalize_priority(priority)

        if state:
            state_id = await self._resolve_state_id(state, project_id)
            filters["state"] = state_id

        try:
            items = await asyncio.to_thread(self.gateway.list_work_items, project_id, filters)
        except PlaneValidationError as exc:
            raise ValidationError(f"작업 항목 조회 필터가 올바르지 않습니다: {exc}") from exc
        except PlaneGatewayError as exc:
            raise APIError(f"작업 항목 목록을 불러오지 못했습니다: {exc}") from exc

        if date_range:
            start, end = self._resolve_date_range(date_range)
            items = [
                item for item in items if item.updated_at and start <= item.updated_at.date() <= end
            ]

        self.context_manager.update_list(self.session, items)
        update_session(self.session)
        return items

    async def get_item(self, identifier: str) -> WorkItem:
        if not identifier.strip():
            raise ValidationError("조회할 작업 항목 식별자를 입력해 주세요.")

        try:
            item = await asyncio.to_thread(self.gateway.get_work_item, identifier.strip())
        except PlaneNotFoundError as exc:
            raise NotFoundError(f"작업 항목을 찾을 수 없습니다: {identifier}") from exc
        except PlaneGatewayError as exc:
            raise APIError(f"작업 항목을 불러오지 못했습니다: {exc}") from exc

        self.context_manager.update_focus(self.session, item)
        update_session(self.session)
        return item

    async def create_item(
        self,
        title: str,
        description: str | None = None,
        item_type: str = "task",
        priority: str = "none",
        assignee: str | None = None,
    ) -> WorkItem:
        if not title.strip():
            raise ValidationError("작업 항목 제목은 비어 있을 수 없습니다.")

        project_id = self._require_project()
        payload: dict[str, object] = {
            "name": title.strip(),
            "priority": self._normalize_priority(priority),
            "type": self._normalize_item_type(item_type),
        }
        if description:
            payload["description"] = description
        if assignee:
            payload["assignees"] = [await self._resolve_assignee(assignee)]

        try:
            item = await asyncio.to_thread(self.gateway.create_work_item, project_id, payload)
        except PlaneValidationError as exc:
            raise ValidationError(f"작업 항목 생성 요청이 올바르지 않습니다: {exc}") from exc
        except PlaneGatewayError as exc:
            raise APIError(f"작업 항목을 생성하지 못했습니다: {exc}") from exc

        self.session.last_created_id = item.id
        self.context_manager.update_focus(self.session, item)
        self.context_manager.update_list(self.session, [item])
        update_session(self.session)
        return item

    async def move_item(self, identifier: str, target_state: str) -> WorkItem:
        current_item = await self.get_item(identifier)
        project_id = self._require_project()
        state_id = await self._resolve_state_id(target_state, project_id)

        try:
            updated = await asyncio.to_thread(
                self.gateway.move_work_item, current_item.id, state_id
            )
        except PlaneValidationError as exc:
            raise ValidationError(f"상태 변경 요청이 올바르지 않습니다: {exc}") from exc
        except PlaneGatewayError as exc:
            raise APIError(f"작업 항목 상태를 변경하지 못했습니다: {exc}") from exc

        self.context_manager.update_focus(self.session, updated)
        update_session(self.session)
        return updated

    async def delete_item(self, identifier: str) -> bool:
        item = await self.get_item(identifier)
        try:
            deleted = await asyncio.to_thread(self.gateway.delete_work_item, item.id)
        except PlaneGatewayError as exc:
            raise APIError(f"작업 항목을 삭제하지 못했습니다: {exc}") from exc

        if self.session.last_focus_id == item.id:
            self.session.last_focus_id = None
            self.session.last_focus_sequence_id = None
        if self.session.last_created_id == item.id:
            self.session.last_created_id = None
        self.session.last_list = [
            entry for entry in self.session.last_list if entry.get("id") != item.id
        ]
        update_session(self.session)
        return deleted

    async def search_items(self, query: str) -> list[WorkItem]:
        text = query.strip()
        if not text:
            raise ValidationError("검색어를 입력해 주세요.")

        try:
            items = await asyncio.to_thread(self.gateway.search_work_items, text)
        except PlaneGatewayError as exc:
            raise APIError(f"작업 항목 검색에 실패했습니다: {exc}") from exc

        self.context_manager.update_list(self.session, items)
        update_session(self.session)
        return items

    def _require_project(self) -> str:
        if self.session.project:
            return self.session.project
        raise ValidationError(
            "프로젝트가 선택되지 않았습니다. --project 옵션 또는 설정을 확인해 주세요."
        )

    async def _resolve_assignee(self, assignee: str) -> str:
        normalized = assignee.strip()
        if not normalized:
            raise ValidationError("담당자 값이 비어 있습니다.")

        lowered = normalized.lower()
        try:
            if lowered in {"me", "myself", "나", "내", "저"}:
                user = await asyncio.to_thread(self.gateway.get_current_user)
                return user.id

            workspace = self.session.workspace
            if not workspace:
                raise ValidationError("담당자 이름 검색을 위해 워크스페이스가 필요합니다.")
            users = await asyncio.to_thread(self.gateway.list_users, workspace)
        except PlaneGatewayError as exc:
            raise APIError(f"담당자 정보를 조회하지 못했습니다: {exc}") from exc

        for user in users:
            if user.id == normalized:
                return user.id
            if user.display_name and user.display_name.lower() == lowered:
                return user.id
            if user.email and user.email.lower() == lowered:
                return user.id

        raise NotFoundError(f"담당자를 찾을 수 없습니다: {assignee}")

    async def _resolve_state_id(self, state_name: str, project_id: str) -> str:
        normalized = state_name.strip()
        if not normalized:
            raise ValidationError("상태 이름이 비어 있습니다.")

        try:
            states = await asyncio.to_thread(self.gateway.list_states, project_id)
        except PlaneGatewayError as exc:
            raise APIError(f"프로젝트 상태 목록을 불러오지 못했습니다: {exc}") from exc

        state = _match_state(states, normalized)
        if state is None:
            raise NotFoundError(f"상태를 찾을 수 없습니다: {state_name}")
        return state.id

    def _resolve_date_range(self, raw: str) -> tuple[date, date]:
        today = date.today()
        normalized = raw.strip().lower()
        if normalized in {"today", "오늘"}:
            return today, today
        if normalized in {"yesterday", "어제"}:
            target = today - timedelta(days=1)
            return target, target
        if normalized in {"this_week", "this week", "이번주", "이번 주"}:
            start = today - timedelta(days=today.weekday())
            return start, start + timedelta(days=6)
        if normalized in {"last_week", "last week", "지난주", "지난 주"}:
            this_monday = today - timedelta(days=today.weekday())
            start = this_monday - timedelta(days=7)
            return start, start + timedelta(days=6)

        iso_range = re.match(r"^(\d{4}-\d{2}-\d{2})\s*~\s*(\d{4}-\d{2}-\d{2})$", raw)
        if iso_range:
            start = datetime.strptime(iso_range.group(1), "%Y-%m-%d").date()
            end = datetime.strptime(iso_range.group(2), "%Y-%m-%d").date()
            if start > end:
                raise ValidationError("날짜 범위의 시작일이 종료일보다 늦습니다.")
            return start, end

        try:
            point = datetime.strptime(raw, "%Y-%m-%d").date()
            return point, point
        except ValueError as exc:
            raise ValidationError(
                "날짜 범위를 해석할 수 없습니다. 예: 오늘, 이번주, 2026-03-28, 2026-03-01~2026-03-07"
            ) from exc

    def _normalize_priority(self, value: str) -> str:
        normalized = value.strip().lower()
        mapping = {
            "none": "none",
            "없음": "none",
            "urgent": "urgent",
            "긴급": "urgent",
            "high": "high",
            "높음": "high",
            "medium": "medium",
            "보통": "medium",
            "low": "low",
            "낮음": "low",
        }
        if normalized in mapping:
            return mapping[normalized]
        raise ValidationError(f"지원하지 않는 우선순위입니다: {value}")

    def _normalize_item_type(self, value: str) -> str:
        normalized = value.strip().lower()
        mapping = {
            "task": "task",
            "태스크": "task",
            "작업": "task",
            "bug": "bug",
            "버그": "bug",
            "feature": "feature",
            "기능": "feature",
            "voc": "voc",
            "요청": "voc",
        }
        if normalized in mapping:
            return mapping[normalized]
        raise ValidationError(f"지원하지 않는 항목 타입입니다: {value}")


def _match_state(states: list[State], state_name: str) -> State | None:
    lowered = state_name.lower()
    for state in states:
        if state.id == state_name:
            return state
        if state.name.lower() == lowered:
            return state

    for state in states:
        if lowered in state.name.lower() or state.name.lower() in lowered:
            return state

    return None
