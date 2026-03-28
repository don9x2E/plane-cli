# pyright: reportMissingImports=false
from __future__ import annotations

import logging
import os

import keyring
from keyring.errors import KeyringError

from plane_cli.core.config import get_active_profile
from plane_cli.core.errors import AuthenticationError
from plane_cli.core.models import Credentials


SERVICE_NAME = "plane-cli"
ENV_API_KEY = "PLANE_API_KEY"

logger = logging.getLogger(__name__)


def _credential_username(host: str, workspace: str) -> str:
    normalized_host = host.rstrip("/")
    normalized_workspace = workspace.strip()
    if normalized_host and normalized_workspace:
        return f"{normalized_host}:{normalized_workspace}"
    return "default"


def store_api_key(host: str, workspace: str, api_key: str) -> None:
    username = _credential_username(host, workspace)
    try:
        keyring.set_password(SERVICE_NAME, username, api_key)
    except KeyringError as exc:
        raise AuthenticationError(
            "API 키를 키링에 저장하지 못했습니다. 키링 설정을 확인해 주세요."
        ) from exc


def get_api_key(host: str, workspace: str) -> str | None:
    username = _credential_username(host, workspace)
    candidates = [username]
    if username != "default":
        candidates.append("default")

    for candidate in candidates:
        try:
            value = keyring.get_password(SERVICE_NAME, candidate)
        except KeyringError:
            logger.debug("키링 조회 실패: username=%s", candidate, exc_info=True)
            return None
        if value:
            return value
    return None


def delete_api_key(host: str, workspace: str) -> None:
    username = _credential_username(host, workspace)
    try:
        keyring.delete_password(SERVICE_NAME, username)
    except keyring.errors.PasswordDeleteError:
        return
    except KeyringError as exc:
        raise AuthenticationError("키링에서 API 키를 삭제하지 못했습니다.") from exc


def get_credentials() -> Credentials:
    profile = get_active_profile()
    workspace = profile.workspace or ""

    keyring_api_key = get_api_key(profile.host, workspace)
    if keyring_api_key:
        return Credentials(
            host=profile.host,
            workspace=profile.workspace,
            api_key=keyring_api_key,
            source="keyring",
        )

    env_api_key = os.getenv(ENV_API_KEY)
    if env_api_key:
        return Credentials(
            host=profile.host,
            workspace=profile.workspace,
            api_key=env_api_key,
            source="env",
        )

    if profile.api_key:
        logger.warning(
            "보안 경고: 설정 파일에 저장된 API 키를 사용합니다. 가능하면 keyring 또는 환경변수를 사용하세요."
        )
        return Credentials(
            host=profile.host,
            workspace=profile.workspace,
            api_key=profile.api_key,
            source="config",
        )

    raise AuthenticationError(
        "API 키를 찾을 수 없습니다. keyring 저장, PLANE_API_KEY 환경변수, 또는 설정 파일을 확인해 주세요."
    )
