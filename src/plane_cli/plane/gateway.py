from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Mapping, Protocol

from plane_cli.plane.models import Comment, Cycle, Label, Module, Project, State, User, WorkItem


class PlaneGatewayError(Exception):
    pass


class PlaneAuthenticationError(PlaneGatewayError):
    pass


class PlanePermissionError(PlaneGatewayError):
    pass


class PlaneNotFoundError(PlaneGatewayError):
    pass


class PlaneRateLimitError(PlaneGatewayError):
    pass


class PlaneValidationError(PlaneGatewayError):
    pass


class PlaneGatewayConfig(Protocol):
    host: str
    api_key: str
    workspace: str
    timeout_seconds: float


FilterMap = Mapping[str, Any]
PayloadMap = Mapping[str, Any]


class PlaneGateway(ABC):
    @abstractmethod
    def get_current_user(self) -> User:
        raise NotImplementedError

    @abstractmethod
    def list_work_items(self, project_id: str, filters: FilterMap | None = None) -> list[WorkItem]:
        raise NotImplementedError

    @abstractmethod
    def get_work_item(self, identifier: str) -> WorkItem:
        raise NotImplementedError

    @abstractmethod
    def create_work_item(self, project_id: str, data: PayloadMap) -> WorkItem:
        raise NotImplementedError

    @abstractmethod
    def update_work_item(self, work_item_id: str, data: PayloadMap) -> WorkItem:
        raise NotImplementedError

    @abstractmethod
    def delete_work_item(self, work_item_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def move_work_item(self, work_item_id: str, state_id: str) -> WorkItem:
        raise NotImplementedError

    @abstractmethod
    def list_comments(self, work_item_id: str) -> list[Comment]:
        raise NotImplementedError

    @abstractmethod
    def add_comment(self, work_item_id: str, text: str) -> Comment:
        raise NotImplementedError

    @abstractmethod
    def list_projects(self) -> list[Project]:
        raise NotImplementedError

    @abstractmethod
    def get_project(self, project_id: str) -> Project:
        raise NotImplementedError

    @abstractmethod
    def list_states(self, project_id: str) -> list[State]:
        raise NotImplementedError

    @abstractmethod
    def list_labels(self, project_id: str) -> list[Label]:
        raise NotImplementedError

    @abstractmethod
    def list_cycles(self, project_id: str) -> list[Cycle]:
        raise NotImplementedError

    @abstractmethod
    def list_modules(self, project_id: str) -> list[Module]:
        raise NotImplementedError

    @abstractmethod
    def list_users(self, workspace: str) -> list[User]:
        raise NotImplementedError

    @abstractmethod
    def search_work_items(self, query: str) -> list[WorkItem]:
        raise NotImplementedError
