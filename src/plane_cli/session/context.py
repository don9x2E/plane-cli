from __future__ import annotations

import re

from plane_cli.plane.models import WorkItem
from plane_cli.session.store import Session


_INDEX_MAP = {
    "첫": 0,
    "첫째": 0,
    "첫번째": 0,
    "첫 번째": 0,
    "두": 1,
    "둘": 1,
    "둘째": 1,
    "두번째": 1,
    "두 번째": 1,
    "세": 2,
    "셋": 2,
    "셋째": 2,
    "세번째": 2,
    "세 번째": 2,
    "네": 3,
    "넷": 3,
    "넷째": 3,
    "네번째": 3,
    "네 번째": 3,
}


class ContextManager:
    def resolve_reference(self, ref: str, session: Session) -> str | None:
        normalized = ref.strip().lower()
        if not normalized:
            return None

        if normalized in {"그거", "그것", "방금 본 거", "방금 본것", "이거", "저거"}:
            return session.last_focus_id

        if normalized in {"방금 만든 거", "방금 만든것", "방금 생성한 거"}:
            return session.last_created_id

        list_index = self._resolve_list_index(normalized)
        if list_index is None:
            return None
        if list_index >= len(session.last_list):
            return None
        item = session.last_list[list_index]
        return item.get("id")

    def update_focus(self, session: Session, work_item: WorkItem) -> None:
        session.last_focus_id = work_item.id
        if work_item.sequence_id is None:
            session.last_focus_sequence_id = None
        else:
            session.last_focus_sequence_id = str(work_item.sequence_id)

    def update_list(self, session: Session, items: list[WorkItem]) -> None:
        session.last_list = [
            {
                "id": item.id,
                "sequence_id": str(item.sequence_id) if item.sequence_id is not None else None,
                "title": item.name,
            }
            for item in items
        ]

    def _resolve_list_index(self, normalized_ref: str) -> int | None:
        if normalized_ref in _INDEX_MAP:
            return _INDEX_MAP[normalized_ref]

        match = re.search(r"(\d+)\s*(번째|번)?", normalized_ref)
        if match:
            return int(match.group(1)) - 1

        for key, index in _INDEX_MAP.items():
            if key in normalized_ref and ("카드" in normalized_ref or "항목" in normalized_ref):
                return index

        return None
