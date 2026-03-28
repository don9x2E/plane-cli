from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta

from plane_cli.core.errors import APIError, NotFoundError, ValidationError
from plane_cli.nlu.schemas import WorkItemReference
from plane_cli.plane.gateway import PlaneGateway, PlaneGatewayError
from plane_cli.plane.models import State
from plane_cli.session.context import ContextManager
from plane_cli.session.store import Session


class EntityResolver:
    def __init__(self, gateway: PlaneGateway, session: Session):
        self.gateway = gateway
        self.session = session
        self.context_manager = ContextManager()

    async def resolve_assignee(self, assignee: str) -> str:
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
                raise ValidationError("담당자 이름을 해석하려면 워크스페이스가 필요합니다.")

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

    async def resolve_state(self, state_name: str, project_id: str) -> str:
        normalized = state_name.strip()
        if not normalized:
            raise ValidationError("상태 이름이 비어 있습니다.")
        if not project_id.strip():
            raise ValidationError("상태 해석을 위해 project_id가 필요합니다.")

        try:
            states = await asyncio.to_thread(self.gateway.list_states, project_id)
        except PlaneGatewayError as exc:
            raise APIError(f"상태 목록을 조회하지 못했습니다: {exc}") from exc

        match = _match_state(states, normalized)
        if match is None:
            raise NotFoundError(f"상태를 찾을 수 없습니다: {state_name}")
        return match.id

    async def resolve_work_item(self, ref: WorkItemReference) -> str:
        if ref.id:
            return ref.id

        identifier = ref.sequence_id
        if not identifier and ref.reference:
            resolved = self.context_manager.resolve_reference(ref.reference, self.session)
            if resolved:
                return resolved
            identifier = ref.reference

        if not identifier:
            raise ValidationError("작업 항목 참조값이 비어 있습니다.")

        try:
            item = await asyncio.to_thread(self.gateway.get_work_item, identifier)
        except PlaneGatewayError as exc:
            raise NotFoundError(f"작업 항목을 찾을 수 없습니다: {identifier}") from exc
        return item.id

    async def resolve_date_range(self, range_str: str) -> tuple[date, date]:
        raw = range_str.strip()
        if not raw:
            raise ValidationError("날짜 범위 값이 비어 있습니다.")

        today = date.today()
        lowered = raw.lower()
        if lowered in {"오늘", "today"}:
            return today, today
        if lowered in {"어제", "yesterday"}:
            target = today - timedelta(days=1)
            return target, target
        if lowered in {"이번주", "이번 주", "this_week", "this week"}:
            monday = today - timedelta(days=today.weekday())
            return monday, monday + timedelta(days=6)
        if lowered in {"지난주", "지난 주", "last_week", "last week"}:
            this_monday = today - timedelta(days=today.weekday())
            monday = this_monday - timedelta(days=7)
            return monday, monday + timedelta(days=6)

        if "~" in raw:
            start_text, end_text = [part.strip() for part in raw.split("~", maxsplit=1)]
            start_date = _parse_iso_date(start_text)
            end_date = _parse_iso_date(end_text)
            if start_date > end_date:
                raise ValidationError("날짜 범위 시작일이 종료일보다 늦습니다.")
            return start_date, end_date

        single_date = _parse_iso_date(raw)
        return single_date, single_date


def _match_state(states: list[State], state_name: str) -> State | None:
    lowered = state_name.lower()
    alias_to_group = {
        "todo": "unstarted",
        "to do": "unstarted",
        "할 일": "unstarted",
        "진행중": "started",
        "진행 중": "started",
        "in progress": "started",
        "done": "completed",
        "완료": "completed",
        "취소": "backlog",
        "cancelled": "backlog",
    }

    for state in states:
        if state.id == state_name:
            return state
        if state.name.lower() == lowered:
            return state

    for state in states:
        if lowered in state.name.lower() or state.name.lower() in lowered:
            return state

    expected_group = alias_to_group.get(lowered)
    if expected_group:
        for state in states:
            if state.group == expected_group:
                return state
    return None


def _parse_iso_date(raw: str) -> date:
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError(f"날짜 형식이 올바르지 않습니다: {raw} (예: 2026-03-28)") from exc
