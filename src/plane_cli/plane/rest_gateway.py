# pyright: reportMissingImports=false

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, datetime
from typing import Any

import httpx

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


class RestPlaneGateway(PlaneGateway):
    def __init__(
        self,
        config: PlaneGatewayConfig,
        *,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self._workspace = config.workspace
        self._rate_limiter = rate_limiter or RateLimiter(max_requests=60, window_seconds=60.0)
        self._client = httpx.Client(
            base_url=f"{config.host.rstrip('/')}/api/v1",
            headers={"X-API-Key": config.api_key},
            timeout=config.timeout_seconds,
        )

    def get_current_user(self) -> User:
        payload = self._request_json("GET", "/users/me")
        return _to_user(payload)

    def list_work_items(self, project_id: str, filters: FilterMap | None = None) -> list[WorkItem]:
        endpoint = f"/workspaces/{self._workspace}/projects/{project_id}/issues"
        return [
            _to_work_item(item) for item in self._paginate(endpoint, params=dict(filters or {}))
        ]

    def get_work_item(self, identifier: str) -> WorkItem:
        primary = self._request_json_opt(
            "GET", f"/workspaces/{self._workspace}/issues/{identifier}"
        )
        if primary is not None:
            return _to_work_item(primary)

        fallback = self._request_json(
            "GET",
            f"/workspaces/{self._workspace}/issues",
            params={"identifier": identifier, "limit": 1},
        )
        if isinstance(fallback, dict):
            values = _extract_items(fallback)
            if values:
                return _to_work_item(values[0])
        raise PlaneNotFoundError(f"Work item not found: {identifier}")

    def create_work_item(self, project_id: str, data: PayloadMap) -> WorkItem:
        endpoint = f"/workspaces/{self._workspace}/projects/{project_id}/issues"
        payload = self._request_json("POST", endpoint, json=dict(data))
        return _to_work_item(payload)

    def update_work_item(self, work_item_id: str, data: PayloadMap) -> WorkItem:
        endpoint = f"/workspaces/{self._workspace}/issues/{work_item_id}"
        payload = self._request_json("PATCH", endpoint, json=dict(data))
        return _to_work_item(payload)

    def delete_work_item(self, work_item_id: str) -> bool:
        endpoint = f"/workspaces/{self._workspace}/issues/{work_item_id}"
        self._request_json("DELETE", endpoint)
        return True

    def move_work_item(self, work_item_id: str, state_id: str) -> WorkItem:
        return self.update_work_item(work_item_id, {"state": state_id})

    def list_comments(self, work_item_id: str) -> list[Comment]:
        endpoint = f"/workspaces/{self._workspace}/issues/{work_item_id}/comments"
        return [_to_comment(item) for item in self._paginate(endpoint)]

    def add_comment(self, work_item_id: str, text: str) -> Comment:
        endpoint = f"/workspaces/{self._workspace}/issues/{work_item_id}/comments"
        payload = self._request_json("POST", endpoint, json={"comment_html": text})
        return _to_comment(payload)

    def list_projects(self) -> list[Project]:
        endpoint = f"/workspaces/{self._workspace}/projects"
        return [_to_project(item) for item in self._paginate(endpoint)]

    def get_project(self, project_id: str) -> Project:
        payload = self._request_json("GET", f"/workspaces/{self._workspace}/projects/{project_id}")
        return _to_project(payload)

    def list_states(self, project_id: str) -> list[State]:
        endpoint = f"/workspaces/{self._workspace}/projects/{project_id}/states"
        return [_to_state(item) for item in self._paginate(endpoint)]

    def list_labels(self, project_id: str) -> list[Label]:
        endpoint = f"/workspaces/{self._workspace}/projects/{project_id}/labels"
        return [_to_label(item) for item in self._paginate(endpoint)]

    def list_cycles(self, project_id: str) -> list[Cycle]:
        endpoint = f"/workspaces/{self._workspace}/projects/{project_id}/cycles"
        return [_to_cycle(item) for item in self._paginate(endpoint)]

    def list_modules(self, project_id: str) -> list[Module]:
        endpoint = f"/workspaces/{self._workspace}/projects/{project_id}/modules"
        return [_to_module(item) for item in self._paginate(endpoint)]

    def list_users(self, workspace: str) -> list[User]:
        endpoint = f"/workspaces/{workspace}/members"
        return [
            _to_user(item.get("member") if isinstance(item, dict) else item)
            for item in self._paginate(endpoint)
        ]

    def search_work_items(self, query: str) -> list[WorkItem]:
        endpoint = f"/workspaces/{self._workspace}/issues"
        return [_to_work_item(item) for item in self._paginate(endpoint, params={"search": query})]

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Mapping[str, Any] | None = None,
    ) -> Any:
        self._rate_limiter.acquire()
        try:
            response = self._client.request(method, path, params=params, json=json)
            response.raise_for_status()
            if response.status_code == 204:
                return {}
            return response.json()
        except httpx.HTTPStatusError as exc:
            raise _convert_http_error(exc) from exc
        except httpx.HTTPError as exc:
            raise PlaneGatewayError(str(exc)) from exc

    def _request_json_opt(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Mapping[str, Any] | None = None,
    ) -> Any | None:
        try:
            return self._request_json(method, path, params=params, json=json)
        except PlaneNotFoundError:
            return None

    def _paginate(self, path: str, *, params: Mapping[str, Any] | None = None) -> list[Any]:
        all_items: list[Any] = []
        cursor: str | None = None
        base_params = dict(params or {})

        while True:
            page_params = dict(base_params)
            if cursor:
                page_params["cursor"] = cursor

            payload = self._request_json("GET", path, params=page_params)
            if isinstance(payload, list):
                all_items.extend(payload)
                break

            if not isinstance(payload, dict):
                raise PlaneGatewayError("Unexpected paginated payload")

            items = _extract_items(payload)
            all_items.extend(items)
            cursor = _extract_cursor(payload)
            if not cursor:
                break

        return all_items


def _convert_http_error(exc: httpx.HTTPStatusError) -> PlaneGatewayError:
    code = exc.response.status_code
    if code == 401:
        return PlaneAuthenticationError("Authentication failed")
    if code == 403:
        return PlanePermissionError("Permission denied")
    if code == 404:
        return PlaneNotFoundError("Resource not found")
    if code == 429:
        return PlaneRateLimitError("Rate limit exceeded")
    if code in {400, 422}:
        return PlaneValidationError("Invalid request payload")
    return PlaneGatewayError(f"Plane API error ({code})")


def _extract_items(payload: Mapping[str, Any]) -> list[Any]:
    for key in ("results", "data", "items"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
    return []


def _extract_cursor(payload: Mapping[str, Any]) -> str | None:
    value = payload.get("next_cursor") or payload.get("next") or payload.get("cursor")
    if isinstance(value, str) and value:
        return value
    return None


def _ensure_mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    raise PlaneValidationError("Expected object payload from API")


def _to_user(raw: Any) -> User:
    data = _ensure_mapping(raw)
    display_name = data.get("display_name") or data.get("name")
    return User(
        id=str(data.get("id") or ""),
        email=_to_opt_str(data.get("email")),
        display_name=_to_opt_str(display_name),
        avatar_url=_to_opt_str(data.get("avatar") or data.get("avatar_url")),
    )


def _to_project(raw: Any) -> Project:
    data = _ensure_mapping(raw)
    return Project(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        identifier=_to_opt_str(data.get("identifier")),
        description=_to_opt_str(data.get("description")),
    )


def _to_state(raw: Any) -> State:
    data = _ensure_mapping(raw)
    return State(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        color=_to_opt_str(data.get("color")),
        group=_to_opt_str(data.get("group")),
    )


def _to_label(raw: Any) -> Label:
    data = _ensure_mapping(raw)
    return Label(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        color=_to_opt_str(data.get("color")),
    )


def _to_cycle(raw: Any) -> Cycle:
    data = _ensure_mapping(raw)
    return Cycle(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        start_date=_to_opt_date(data.get("start_date")),
        end_date=_to_opt_date(data.get("end_date")),
    )


def _to_module(raw: Any) -> Module:
    data = _ensure_mapping(raw)
    return Module(
        id=str(data.get("id") or ""),
        name=str(data.get("name") or ""),
        status=_to_opt_str(data.get("status")),
    )


def _to_work_item(raw: Any) -> WorkItem:
    data = _ensure_mapping(raw)
    state_data = data.get("state")
    assignees_data = _as_list(data.get("assignees"))
    labels_data = _as_list(data.get("labels"))

    return WorkItem(
        id=str(data.get("id") or ""),
        sequence_id=data.get("sequence_id") or data.get("sequence"),
        name=str(data.get("name") or ""),
        description=_to_opt_str(data.get("description")),
        state=_to_state(state_data) if isinstance(state_data, Mapping) else None,
        priority=_to_opt_str(data.get("priority")),
        assignees=[_to_user(item) for item in assignees_data if isinstance(item, Mapping)],
        labels=[_to_label(item) for item in labels_data if isinstance(item, Mapping)],
        created_at=_to_opt_datetime(data.get("created_at")),
        updated_at=_to_opt_datetime(data.get("updated_at")),
    )


def _to_comment(raw: Any) -> Comment:
    data = _ensure_mapping(raw)
    actor_data = data.get("actor")
    return Comment(
        id=str(data.get("id") or ""),
        comment_html=_to_opt_str(data.get("comment_html") or data.get("comment")),
        created_at=_to_opt_datetime(data.get("created_at")),
        actor=_to_user(actor_data) if isinstance(actor_data, Mapping) else None,
    )


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, Iterable) and not isinstance(value, (str, bytes, Mapping)):
        return list(value)
    return []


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
