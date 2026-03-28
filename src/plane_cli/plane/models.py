# pyright: reportMissingImports=false

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class PlaneBaseModel(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True, from_attributes=True)


class User(PlaneBaseModel):
    id: str
    email: str | None = None
    display_name: str | None = None
    avatar_url: str | None = None


class Project(PlaneBaseModel):
    id: str
    name: str
    identifier: str | None = None
    description: str | None = None


class State(PlaneBaseModel):
    id: str
    name: str
    color: str | None = None
    group: Literal["backlog", "unstarted", "started", "completed"] | None = None


class Label(PlaneBaseModel):
    id: str
    name: str
    color: str | None = None


class Cycle(PlaneBaseModel):
    id: str
    name: str
    start_date: date | None = None
    end_date: date | None = None


class Module(PlaneBaseModel):
    id: str
    name: str
    status: str | None = None


class WorkItem(PlaneBaseModel):
    id: str
    sequence_id: int | str | None = None
    name: str
    description: str | None = None
    state: State | None = None
    priority: str | None = None
    assignees: list[User] = []
    labels: list[Label] = []
    created_at: datetime | None = None
    updated_at: datetime | None = None


class Comment(PlaneBaseModel):
    id: str
    comment_html: str | None = None
    created_at: datetime | None = None
    actor: User | None = None
