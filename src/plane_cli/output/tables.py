from __future__ import annotations

WORK_ITEM_COLUMNS: list[tuple[str, str]] = [
    ("sequence_id", "번호"),
    ("name", "제목"),
    ("state", "상태"),
    ("priority", "우선순위"),
    ("assignees", "담당자"),
]

PROJECT_COLUMNS: list[tuple[str, str]] = [
    ("id", "ID"),
    ("name", "이름"),
    ("identifier", "식별자"),
]

COMMENT_COLUMNS: list[tuple[str, str]] = [
    ("actor", "작성자"),
    ("comment_html", "내용"),
    ("created_at", "작성일"),
]
