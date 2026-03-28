from __future__ import annotations

import importlib
from datetime import date, datetime
from typing import Any, Callable, Mapping

from plane_cli.plane.gateway import (
    FilterMap,
    PayloadMap,
    PlaneAuthenticationError,
    PlaneGateway,
    PlaneGatewayConfig,
    PlaneGatewayError,
    PlaneNotFoundError,
    PlanePermissionError,
    PlaneRateLimitError,
    PlaneValidationError,
)
from plane_cli.plane.models import Comment, Cycle, Label, Module, Project, State, User, WorkItem
from plane_cli.plane.rate_limit import RateLimiter


class SdkPlaneGateway(PlaneGateway):
    def __init__(
        self,
        config: PlaneGatewayConfig,
        *,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self._workspace = config.workspace
        self._rate_limiter = rate_limiter or RateLimiter(max_requests=60, window_seconds=60.0)
        self._client = self._build_client(config)

    def get_current_user(self) -> User:
        raw = self._invoke_candidates(
            ("get_current_user", []),
            ("me", []),
            ("users.me", []),
        )
        return _to_user(_to_data(raw))

    def list_work_items(self, project_id: str, filters: FilterMap | None = None) -> list[WorkItem]:
        raw = self._invoke_candidates(
            ("list_work_items", [project_id], dict(filters or {})),
            ("issues.list", [project_id], dict(filters or {})),
            ("list_issues", [project_id], dict(filters or {})),
        )
        return [_to_work_item(item) for item in _to_list(_to_data(raw))]

    def get_work_item(self, identifier: str) -> WorkItem:
        raw = self._invoke_candidates(
            ("get_work_item", [identifier]),
            ("issues.get", [identifier]),
            ("get_issue", [identifier]),
        )
        return _to_work_item(_to_data(raw))

    def create_work_item(self, project_id: str, data: PayloadMap) -> WorkItem:
        payload = dict(data)
        raw = self._invoke_candidates(
            ("create_work_item", [project_id], payload),
            ("issues.create", [project_id], payload),
            ("create_issue", [project_id], payload),
        )
        return _to_work_item(_to_data(raw))

    def update_work_item(self, work_item_id: str, data: PayloadMap) -> WorkItem:
        payload = dict(data)
        raw = self._invoke_candidates(
            ("update_work_item", [work_item_id], payload),
            ("issues.update", [work_item_id], payload),
            ("update_issue", [work_item_id], payload),
        )
        return _to_work_item(_to_data(raw))

    def delete_work_item(self, work_item_id: str) -> bool:
        self._invoke_candidates(
            ("delete_work_item", [work_item_id]),
            ("issues.delete", [work_item_id]),
            ("delete_issue", [work_item_id]),
        )
        return True

    def move_work_item(self, work_item_id: str, state_id: str) -> WorkItem:
        raw = self._invoke_candidates(
            ("move_work_item", [work_item_id, state_id]),
            ("issues.move", [work_item_id, state_id]),
        )
        return _to_work_item(_to_data(raw))

    def list_comments(self, work_item_id: str) -> list[Comment]:
        raw = self._invoke_candidates(
            ("list_comments", [work_item_id]),
            ("comments.list", [work_item_id]),
        )
        return [_to_comment(item) for item in _to_list(_to_data(raw))]

    def add_comment(self, work_item_id: str, text: str) -> Comment:
        raw = self._invoke_candidates(
            ("add_comment", [work_item_id, text]),
            ("comments.create", [work_item_id], {"comment_html": text}),
        )
        return _to_comment(_to_data(raw))

    def list_projects(self) -> list[Project]:
        raw = self._invoke_candidates(
            ("list_projects", [self._workspace]),
            ("projects.list", [self._workspace]),
        )
        return [_to_project(item) for item in _to_list(_to_data(raw))]

    def get_project(self, project_id: str) -> Project:
        raw = self._invoke_candidates(
            ("get_project", [project_id]),
            ("projects.get", [project_id]),
        )
        return _to_project(_to_data(raw))

    def list_states(self, project_id: str) -> list[State]:
        raw = self._invoke_candidates(
            ("list_states", [project_id]),
            ("states.list", [project_id]),
        )
        return [_to_state(item) for item in _to_list(_to_data(raw))]

    def list_labels(self, project_id: str) -> list[Label]:
        raw = self._invoke_candidates(
            ("list_labels", [project_id]),
            ("labels.list", [project_id]),
        )
        return [_to_label(item) for item in _to_list(_to_data(raw))]

    def list_cycles(self, project_id: str) -> list[Cycle]:
        raw = self._invoke_candidates(
            ("list_cycles", [project_id]),
            ("cycles.list", [project_id]),
        )
        return [_to_cycle(item) for item in _to_list(_to_data(raw))]

    def list_modules(self, project_id: str) -> list[Module]:
        raw = self._invoke_candidates(
            ("list_modules", [project_id]),
            ("modules.list", [project_id]),
        )
        return [_to_module(item) for item in _to_list(_to_data(raw))]

    def list_users(self, workspace: str) -> list[User]:
        raw = self._invoke_candidates(
            ("list_users", [workspace]),
            ("users.list", [workspace]),
        )
        return [_to_user(item) for item in _to_list(_to_data(raw))]

    def search_work_items(self, query: str) -> list[WorkItem]:
        raw = self._invoke_candidates(
            ("search_work_items", [query]),
            ("issues.search", [query]),
            ("search_issues", [query]),
        )
        return [_to_work_item(item) for item in _to_list(_to_data(raw))]

    def _build_client(self, config: PlaneGatewayConfig) -> Any:
        last_exc: Exception | None = None
        for module_name in ("plane_sdk", "plane"):
            try:
                mod = importlib.import_module(module_name)
            except Exception as exc:
                last_exc = exc
                continue

            for client_name in ("Plane", "PlaneClient", "Client"):
                client_cls = getattr(mod, client_name, None)
                if client_cls is None:
                    continue
                try:
                    return client_cls(
                        api_key=config.api_key,
                        host=config.host,
                        workspace=config.workspace,
                        timeout=config.timeout_seconds,
                    )
                except TypeError:
                    try:
                        return client_cls(api_key=config.api_key, host=config.host)
                    except Exception as exc:
                        last_exc = exc
                        continue
                except Exception as exc:
                    last_exc = exc
                    continue

        raise PlaneGatewayError("Unable to initialize plane-sdk client") from last_exc

    def _invoke_candidates(self, *candidates: tuple[Any, ...]) -> Any:
        errors: list[Exception] = []
        for candidate in candidates:
            method_path = candidate[0]
            args = candidate[1] if len(candidate) > 1 else []
            kwargs = candidate[2] if len(candidate) > 2 else {}

            func = self._resolve_callable(str(method_path))
            if func is None:
                continue

            self._rate_limiter.acquire()
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                converted = _convert_sdk_error(exc)
                if isinstance(converted, PlaneGatewayError):
                    errors.append(converted)
                else:
                    errors.append(exc)

        if errors:
            raise errors[-1]
        raise PlaneGatewayError("No compatible plane-sdk API method found")

    def _resolve_callable(self, path: str) -> Callable[..., Any] | None:
        current: Any = self._client
        for part in path.split("."):
            current = getattr(current, part, None)
            if current is None:
                return None
        if callable(current):
            return current
        return None


def _convert_sdk_error(exc: Exception) -> PlaneGatewayError:
    name = exc.__class__.__name__.lower()
    message = str(exc)

    if "auth" in name or "unauthorized" in name:
        return PlaneAuthenticationError(message)
    if "permission" in name or "forbidden" in name:
        return PlanePermissionError(message)
    if "notfound" in name or "404" in message:
        return PlaneNotFoundError(message)
    if "ratelimit" in name or "429" in message:
        return PlaneRateLimitError(message)
    if "validation" in name or "badrequest" in name:
        return PlaneValidationError(message)
    return PlaneGatewayError(message)


def _to_data(raw: Any) -> Any:
    if hasattr(raw, "model_dump"):
        return raw.model_dump()
    if hasattr(raw, "dict") and callable(getattr(raw, "dict")):
        return raw.dict()
    return raw


def _to_list(raw: Any) -> list[Any]:
    payload = _to_data(raw)
    if isinstance(payload, list):
        return payload
    if isinstance(payload, Mapping):
        for key in ("results", "data", "items"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    return []


def _ensure_mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    raise PlaneValidationError("Expected object payload")


def _to_user(raw: Any) -> User:
    data = _ensure_mapping(_to_data(raw))
    return User(
        id=str(data.get("id") or ""),
        email=_to_opt_str(data.get("email")),
        display_name=_to_opt_str(data.get("display_name") or data.get("name")),
        avatar_url=_to_opt_str(data.get("avatar") or data.get("avatar_url")),
    )


def _to_project(raw: Any) -> Project:
    data = _ensure_mapping(_to_data(raw))
    return Project(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        identifier=_to_opt_str(data.get("identifier")),
        description=_to_opt_str(data.get("description")),
    )


def _to_state(raw: Any) -> State:
    data = _ensure_mapping(_to_data(raw))
    return State(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        color=_to_opt_str(data.get("color")),
        group=_to_opt_str(data.get("group")),
    )


def _to_label(raw: Any) -> Label:
    data = _ensure_mapping(_to_data(raw))
    return Label(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        color=_to_opt_str(data.get("color")),
    )


def _to_cycle(raw: Any) -> Cycle:
    data = _ensure_mapping(_to_data(raw))
    return Cycle(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        start_date=_to_opt_date(data.get("start_date")),
        end_date=_to_opt_date(data.get("end_date")),
    )


def _to_module(raw: Any) -> Module:
    data = _ensure_mapping(_to_data(raw))
    return Module(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        status=_to_opt_str(data.get("status")),
    )


def _to_work_item(raw: Any) -> WorkItem:
    data = _ensure_mapping(_to_data(raw))
    assignees_value = data.get("assignees", [])
    labels_value = data.get("labels", [])
    assignees: list[Any] = assignees_value if isinstance(assignees_value, list) else []
    labels: list[Any] = labels_value if isinstance(labels_value, list) else []
    state = data.get("state")

    return WorkItem(
        id=str(data.get("id") or ""),
        sequence_id=data.get("sequence_id") or data.get("sequence"),
        name=str(data.get("name") or ""),
        description=_to_opt_str(data.get("description")),
        state=_to_state(state) if isinstance(state, Mapping) else None,
        priority=_to_opt_str(data.get("priority")),
        assignees=[_to_user(item) for item in assignees if isinstance(item, Mapping)],
        labels=[_to_label(item) for item in labels if isinstance(item, Mapping)],
        created_at=_to_opt_datetime(data.get("created_at")),
        updated_at=_to_opt_datetime(data.get("updated_at")),
    )


def _to_comment(raw: Any) -> Comment:
    data = _ensure_mapping(_to_data(raw))
    actor = data.get("actor")
    return Comment(
        id=str(data.get("id") or ""),
        comment_html=_to_opt_str(data.get("comment_html") or data.get("comment")),
        created_at=_to_opt_datetime(data.get("created_at")),
        actor=_to_user(actor) if isinstance(actor, Mapping) else None,
    )


def _to_opt_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None


def _to_opt_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        normalized = value.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(normalized)
        except ValueError:
            return None
    return None


def _to_opt_date(value: Any) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None
