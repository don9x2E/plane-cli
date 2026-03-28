from __future__ import annotations

import asyncio

from plane_cli.core.errors import APIError, ValidationError
from plane_cli.plane.gateway import PlaneGateway, PlaneGatewayError
from plane_cli.plane.models import Comment
from plane_cli.session.store import Session, update_session


class CommentsService:
    def __init__(self, gateway: PlaneGateway, session: Session):
        self.gateway = gateway
        self.session = session

    async def list_comments(self, work_item_id: str) -> list[Comment]:
        identifier = work_item_id.strip()
        if not identifier:
            raise ValidationError("코멘트를 조회할 작업 항목 ID가 비어 있습니다.")

        try:
            comments = await asyncio.to_thread(self.gateway.list_comments, identifier)
        except PlaneGatewayError as exc:
            raise APIError(f"코멘트 목록을 불러오지 못했습니다: {exc}") from exc

        self.session.last_focus_id = identifier
        update_session(self.session)
        return comments

    async def add_comment(
        self,
        work_item_id: str,
        text: str,
        access: str = "INTERNAL",
    ) -> Comment:
        identifier = work_item_id.strip()
        message = text.strip()
        if not identifier:
            raise ValidationError("코멘트를 작성할 작업 항목 ID가 비어 있습니다.")
        if not message:
            raise ValidationError("코멘트 내용이 비어 있습니다.")

        normalized_access = access.strip().upper()
        if normalized_access not in {"INTERNAL", "EXTERNAL"}:
            raise ValidationError("코멘트 공개 범위는 INTERNAL 또는 EXTERNAL만 지원합니다.")

        payload_text = message
        if normalized_access == "EXTERNAL":
            payload_text = f"[EXTERNAL] {message}"

        try:
            comment = await asyncio.to_thread(self.gateway.add_comment, identifier, payload_text)
        except PlaneGatewayError as exc:
            raise APIError(f"코멘트를 추가하지 못했습니다: {exc}") from exc

        self.session.last_focus_id = identifier
        update_session(self.session)
        return comment
