# pyright: reportMissingImports=false
from __future__ import annotations

import os

import typer

from plane_cli.core.auth import ENV_API_KEY, get_api_key
from plane_cli.core.config import load_config
from plane_cli.core.errors import AuthenticationError, ConfigurationError
from plane_cli.core.models import ProfileConfig
from plane_cli.plane.factory import GatewayConfig, create_gateway
from plane_cli.plane.gateway import PlaneGateway


def get_runtime_profile(ctx: typer.Context) -> ProfileConfig:
    config = load_config()
    ctx_obj = ctx.obj or {}
    profile_name = ctx_obj.get("profile") or config.default_profile

    if profile_name not in config.profiles:
        raise ConfigurationError(f"프로필 '{profile_name}'을(를) 찾을 수 없습니다.")

    profile = config.profiles[profile_name].model_copy(deep=True)
    workspace_override = ctx_obj.get("workspace")
    project_override = ctx_obj.get("project")

    if workspace_override:
        profile.workspace = workspace_override
    if project_override:
        profile.project = project_override

    return profile


def resolve_output_format(ctx: typer.Context, command_format: str | None = None) -> str:
    if command_format:
        return command_format
    ctx_obj = ctx.obj or {}
    configured = ctx_obj.get("format")
    if configured:
        return configured
    profile = get_runtime_profile(ctx)
    return profile.output_format


def build_gateway(ctx: typer.Context) -> PlaneGateway:
    profile = get_runtime_profile(ctx)
    if not profile.workspace:
        raise ConfigurationError(
            "워크스페이스가 설정되지 않았습니다. --workspace 또는 auth login을 사용하세요."
        )

    api_key = get_api_key(profile.host, profile.workspace)
    if not api_key:
        env_key = os.getenv(ENV_API_KEY)
        api_key = env_key or profile.api_key
    if not api_key:
        raise AuthenticationError("API 키를 찾을 수 없습니다. plane auth login을 먼저 실행하세요.")

    gateway_config = GatewayConfig(
        host=profile.host,
        api_key=api_key,
        workspace=profile.workspace,
    )
    return create_gateway(gateway_config)
