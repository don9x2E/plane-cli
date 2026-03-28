from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from typing import Any

from pydantic import BaseModel

from plane_cli.core.errors import APIError, ValidationError
from plane_cli.nlu.client import OpenAICompatibleNLUClient
from plane_cli.plane.gateway import PlaneGateway, PlaneGatewayError
from plane_cli.plane.models import WorkItem
from plane_cli.session.store import Session


class DailyReport(BaseModel):
    date: date
    assignee: str
    completed_items: list[WorkItem]
    in_progress_items: list[WorkItem]
    total_comments: int
    total_time_logged: int
    summary: str


class WeeklyReport(BaseModel):
    start_date: date
    end_date: date
    assignee: str
    completed_count: int
    created_count: int
    in_progress_count: int
    total_time_logged: int
    items_detail: list[WorkItem]
    summary: str


class ReportsService:
    def __init__(
        self,
        gateway: PlaneGateway,
        session: Session,
        llm_client: OpenAICompatibleNLUClient | None = None,
    ) -> None:
        self.gateway = gateway
        self.session = session
        self.llm_client = llm_client

    async def generate_daily_report(
        self,
        assignee: str = "me",
        date: str = "today",
    ) -> DailyReport:
        project_id = self._require_project()
        target_date = self._resolve_single_date(date)
        assignee_id = await self._resolve_assignee(assignee)
        filters = {"assignee": assignee_id}

        try:
            items = await asyncio.to_thread(self.gateway.list_work_items, project_id, filters)
        except PlaneGatewayError as exc:
            raise APIError(f"일일 리포트 데이터를 수집하지 못했습니다: {exc}") from exc

        completed_items = [
            item
            for item in items
            if item.state
            and item.state.group == "completed"
            and item.updated_at
            and item.updated_at.date() == target_date
        ]
        in_progress_items = [item for item in items if item.state and item.state.group == "started"]

        report_items = _unique_items(completed_items + in_progress_items)
        total_comments, total_time_logged = await self._collect_activity(
            report_items, target_date, target_date
        )
        summary = await self._generate_daily_summary(
            target_date=target_date,
            assignee=assignee,
            completed_items=completed_items,
            in_progress_items=in_progress_items,
            total_comments=total_comments,
            total_time_logged=total_time_logged,
        )

        return DailyReport(
            date=target_date,
            assignee=assignee,
            completed_items=completed_items,
            in_progress_items=in_progress_items,
            total_comments=total_comments,
            total_time_logged=total_time_logged,
            summary=summary,
        )

    async def generate_weekly_report(
        self,
        assignee: str = "me",
        start_date: str = "this_week",
    ) -> WeeklyReport:
        project_id = self._require_project()
        week_start, week_end = self._resolve_week_range(start_date)
        assignee_id = await self._resolve_assignee(assignee)
        filters = {"assignee": assignee_id}

        try:
            items = await asyncio.to_thread(self.gateway.list_work_items, project_id, filters)
        except PlaneGatewayError as exc:
            raise APIError(f"주간 리포트 데이터를 수집하지 못했습니다: {exc}") from exc

        completed_items = [
            item
            for item in items
            if item.state
            and item.state.group == "completed"
            and item.updated_at
            and week_start <= item.updated_at.date() <= week_end
        ]
        created_items = [
            item
            for item in items
            if item.created_at and week_start <= item.created_at.date() <= week_end
        ]
        in_progress_items = [item for item in items if item.state and item.state.group == "started"]

        detail_items = _unique_items(completed_items + created_items + in_progress_items)
        _, total_time_logged = await self._collect_activity(detail_items, week_start, week_end)
        summary = await self._generate_weekly_summary(
            week_start=week_start,
            week_end=week_end,
            assignee=assignee,
            completed_count=len(completed_items),
            created_count=len(created_items),
            in_progress_count=len(in_progress_items),
            total_time_logged=total_time_logged,
        )

        return WeeklyReport(
            start_date=week_start,
            end_date=week_end,
            assignee=assignee,
            completed_count=len(completed_items),
            created_count=len(created_items),
            in_progress_count=len(in_progress_items),
            total_time_logged=total_time_logged,
            items_detail=detail_items,
            summary=summary,
        )

    def _require_project(self) -> str:
        if self.session.project:
            return self.session.project
        raise ValidationError("리포트 생성을 위해 프로젝트가 필요합니다.")

    async def _resolve_assignee(self, assignee: str) -> str:
        normalized = assignee.strip()
        if not normalized:
            raise ValidationError("리포트 담당자가 비어 있습니다.")

        lowered = normalized.lower()
        if lowered in {"me", "myself", "나", "내", "저"}:
            try:
                user = await asyncio.to_thread(self.gateway.get_current_user)
            except PlaneGatewayError as exc:
                raise APIError(f"현재 사용자 조회에 실패했습니다: {exc}") from exc
            return user.id

        return normalized

    def _resolve_single_date(self, raw: str) -> date:
        today = date.today()
        normalized = raw.strip().lower()
        if normalized in {"today", "오늘"}:
            return today
        if normalized in {"yesterday", "어제"}:
            return today - timedelta(days=1)
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValidationError(
                "날짜 형식을 해석할 수 없습니다. 예: today, 오늘, 2026-03-28"
            ) from exc

    def _resolve_week_range(self, raw: str) -> tuple[date, date]:
        today = date.today()
        normalized = raw.strip().lower()
        if normalized in {"this_week", "this week", "이번주", "이번 주"}:
            start = today - timedelta(days=today.weekday())
            return start, start + timedelta(days=6)
        if normalized in {"last_week", "last week", "지난주", "지난 주"}:
            this_monday = today - timedelta(days=today.weekday())
            start = this_monday - timedelta(days=7)
            return start, start + timedelta(days=6)
        try:
            start = datetime.strptime(raw, "%Y-%m-%d").date()
            return start, start + timedelta(days=6)
        except ValueError as exc:
            raise ValidationError(
                "주 시작일 형식을 해석할 수 없습니다. 예: this_week, 이번주, 2026-03-24"
            ) from exc

    async def _collect_activity(
        self,
        items: list[WorkItem],
        start: date,
        end: date,
    ) -> tuple[int, int]:
        total_comments = 0
        total_time_logged = 0
        for item in items:
            total_time_logged += _extract_time_logged(item, start, end)
            try:
                comments = await asyncio.to_thread(self.gateway.list_comments, item.id)
            except PlaneGatewayError:
                continue
            total_comments += sum(
                1
                for comment in comments
                if comment.created_at and start <= comment.created_at.date() <= end
            )
        return total_comments, total_time_logged

    async def _generate_daily_summary(
        self,
        *,
        target_date: date,
        assignee: str,
        completed_items: list[WorkItem],
        in_progress_items: list[WorkItem],
        total_comments: int,
        total_time_logged: int,
    ) -> str:
        payload = {
            "date": target_date.isoformat(),
            "assignee": assignee,
            "completed_count": len(completed_items),
            "in_progress_count": len(in_progress_items),
            "total_comments": total_comments,
            "total_time_logged": total_time_logged,
            "completed_titles": [item.name for item in completed_items[:8]],
            "in_progress_titles": [item.name for item in in_progress_items[:8]],
        }
        prompt = (
            "다음 일일 업무 데이터로 한국어 2~3문장 요약을 작성하세요. "
            '객관적 사실만 사용하고 과장하지 마세요. JSON {"summary":"..."} 형식으로 답하세요.'
        )
        return await self._generate_summary(
            payload, prompt, fallback="일일 리포트 요약을 생성하지 못했습니다."
        )

    async def _generate_weekly_summary(
        self,
        *,
        week_start: date,
        week_end: date,
        assignee: str,
        completed_count: int,
        created_count: int,
        in_progress_count: int,
        total_time_logged: int,
    ) -> str:
        payload = {
            "start_date": week_start.isoformat(),
            "end_date": week_end.isoformat(),
            "assignee": assignee,
            "completed_count": completed_count,
            "created_count": created_count,
            "in_progress_count": in_progress_count,
            "total_time_logged": total_time_logged,
        }
        prompt = (
            "다음 주간 업무 데이터로 한국어 3문장 이내 요약을 작성하세요. "
            '진행 추세를 1문장 포함하고 JSON {"summary":"..."} 형식으로 답하세요.'
        )
        return await self._generate_summary(
            payload, prompt, fallback="주간 리포트 요약을 생성하지 못했습니다."
        )

    async def _generate_summary(self, payload: dict[str, Any], prompt: str, fallback: str) -> str:
        if self.llm_client is None:
            return fallback

        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": str(payload)},
        ]
        try:
            result = await asyncio.to_thread(
                self.llm_client.chat_json, messages=messages, temperature=0.0
            )
            summary = result.get("summary")
            if isinstance(summary, str) and summary.strip():
                return summary.strip()
        except Exception:
            return fallback
        return fallback


def _extract_time_logged(item: WorkItem, start: date, end: date) -> int:
    extra = item.model_extra or {}
    if not isinstance(extra, dict):
        return 0

    date_scoped = extra.get("time_logged_by_date")
    if isinstance(date_scoped, dict):
        minutes = 0
        for raw_date, value in date_scoped.items():
            try:
                key_date = datetime.strptime(str(raw_date), "%Y-%m-%d").date()
            except ValueError:
                continue
            if start <= key_date <= end:
                minutes += _to_minutes(value)
        return minutes

    for key in ("total_time_logged", "time_logged", "logged_minutes"):
        if key in extra:
            return _to_minutes(extra[key])
    return 0


def _to_minutes(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return max(value, 0)
    if isinstance(value, float):
        return max(int(value), 0)
    if isinstance(value, str):
        text = value.strip().lower()
        if not text:
            return 0
        if text.endswith("h"):
            try:
                return max(int(float(text[:-1]) * 60), 0)
            except ValueError:
                return 0
        if text.endswith("m"):
            try:
                return max(int(float(text[:-1])), 0)
            except ValueError:
                return 0
        try:
            return max(int(float(text)), 0)
        except ValueError:
            return 0
    return 0


def _unique_items(items: list[WorkItem]) -> list[WorkItem]:
    seen: set[str] = set()
    unique: list[WorkItem] = []
    for item in items:
        if item.id in seen:
            continue
        seen.add(item.id)
        unique.append(item)
    return unique
