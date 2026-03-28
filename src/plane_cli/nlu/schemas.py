# pyright: reportMissingImports=false
"""NLU schema models."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Intent(str, Enum):
    LIST_WORK_ITEMS = "list_work_items"
    VIEW_WORK_ITEM = "view_work_item"
    MOVE_WORK_ITEM = "move_work_item"
    CREATE_WORK_ITEM = "create_work_item"
    DELETE_WORK_ITEM = "delete_work_item"
    LIST_COMMENTS = "list_comments"
    SEARCH_WORK_ITEMS = "search_work_items"
    GENERATE_DAILY_REPORT = "generate_daily_report"
    GENERATE_WEEKLY_REPORT = "generate_weekly_report"
    HELP = "help"
    CLARIFY = "clarify"
    UNKNOWN = "unknown"


class WorkItemReference(BaseModel):
    id: str | None = None
    sequence_id: str | None = None
    reference: str | None = None

    def has_value(self) -> bool:
        return bool(self.id or self.sequence_id or self.reference)


class EntityExtraction(BaseModel):
    work_item: WorkItemReference | None = None
    assignee: str | None = None
    state_from: str | None = None
    state_to: str | None = None
    priority: str | None = None
    item_type: str | None = None
    title: str | None = None
    description: str | None = None
    date_range: str | None = None
    report_scope: str | None = None
    search_query: str | None = None

    def get_missing_required_fields(self, intent: Intent) -> list[str]:
        missing: list[str] = []
        work_item_intents = {
            Intent.VIEW_WORK_ITEM,
            Intent.MOVE_WORK_ITEM,
            Intent.DELETE_WORK_ITEM,
            Intent.LIST_COMMENTS,
        }
        if intent in work_item_intents and (
            self.work_item is None or not self.work_item.has_value()
        ):
            missing.append("work_item")
        if intent == Intent.MOVE_WORK_ITEM and not self.state_to:
            missing.append("state_to")
        if intent == Intent.CREATE_WORK_ITEM and not self.title:
            missing.append("title")
        return missing


class NLUResult(BaseModel):
    intent: Intent
    confidence: float = Field(ge=0.0, le=1.0)
    entities: EntityExtraction = Field(default_factory=EntityExtraction)
    missing_fields: list[str] = Field(default_factory=list)
    needs_confirmation: bool = False
    clarification_message: str | None = None
    reasoning: str | None = None

    def needs_clarification(self) -> bool:
        return bool(self.clarification_message) or bool(self.missing_fields)


class SessionInfo(BaseModel):
    session_id: str
    current_workspace: str | None = None
    current_project: str | None = None
    last_focus_id: str | None = None
    last_focus_sequence_id: str | None = None
    last_created_id: str | None = None
    last_list: list[dict[str, str | None]] = Field(default_factory=list)

    def to_context_dict(self) -> dict[str, object]:
        return {
            "session_id": self.session_id,
            "current_workspace": self.current_workspace,
            "current_project": self.current_project,
            "last_focus_id": self.last_focus_id,
            "last_focus_sequence_id": self.last_focus_sequence_id,
            "last_created_id": self.last_created_id,
            "last_list": self.last_list,
        }
