# pyright: reportMissingImports=false
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from platformdirs import user_config_dir
from pydantic import ValidationError as PydanticValidationError

from plane_cli.core.errors import ConfigurationError, NotFoundError
from plane_cli.core.models import GlobalConfig, ProfileConfig


CONFIG_FILE_NAME = "config.yaml"
LOCAL_CONFIG_DIR = ".plane-cli"


def _global_config_path() -> Path:
    return Path(user_config_dir("plane-cli")) / CONFIG_FILE_NAME


def _find_local_config_path(start: Path | None = None) -> Path | None:
    current = (start or Path.cwd()).resolve()
    for base in (current, *current.parents):
        candidate = base / LOCAL_CONFIG_DIR / CONFIG_FILE_NAME
        if candidate.is_file():
            return candidate
    return None


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigurationError(f"설정 파일을 읽을 수 없습니다: {path}") from exc
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"YAML 형식이 올바르지 않습니다: {path}") from exc

    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ConfigurationError(f"설정 파일 최상위는 객체(dict)여야 합니다: {path}")
    return raw


def _validate_global_config(raw: dict[str, Any], source: str) -> GlobalConfig:
    try:
        return GlobalConfig.model_validate(raw)
    except PydanticValidationError as exc:
        raise ConfigurationError(f"{source} 설정 검증 실패: {exc}") from exc


def _profile_overrides(raw: Any, source: str) -> dict[str, dict[str, Any]]:
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ConfigurationError(f"{source}의 profiles는 객체(dict)여야 합니다.")

    overrides: dict[str, dict[str, Any]] = {}
    for name, value in raw.items():
        if not isinstance(name, str):
            raise ConfigurationError(f"{source} 프로필 이름은 문자열이어야 합니다.")
        if not isinstance(value, Mapping):
            raise ConfigurationError(f"{source}의 프로필 '{name}' 값은 객체(dict)여야 합니다.")
        overrides[name] = dict(value)
    return overrides


def merge_configs(
    global_cfg: ProfileConfig,
    local_cfg: ProfileConfig | Mapping[str, Any] | None,
) -> ProfileConfig:
    if local_cfg is None:
        return global_cfg

    if isinstance(local_cfg, ProfileConfig):
        override_data = local_cfg.model_dump(exclude_unset=True, exclude_none=True)
    else:
        override_data = dict(local_cfg)

    base_data = global_cfg.model_dump(exclude_none=True)
    base_data.update(override_data)
    try:
        return ProfileConfig.model_validate(base_data)
    except PydanticValidationError as exc:
        raise ConfigurationError(f"프로필 병합 검증 실패: {exc}") from exc


def load_config() -> GlobalConfig:
    global_path = _global_config_path()
    local_path = _find_local_config_path()

    global_raw = _read_yaml(global_path)
    global_cfg = _validate_global_config(global_raw, "전역")

    local_raw = _read_yaml(local_path) if local_path else {}
    local_default_profile = local_raw.get("default_profile")
    if local_default_profile is not None and not isinstance(local_default_profile, str):
        raise ConfigurationError("로컬 default_profile은 문자열이어야 합니다.")

    local_profiles = _profile_overrides(local_raw.get("profiles"), "로컬 설정")

    merged_profiles: dict[str, ProfileConfig] = {}
    global_profiles = global_cfg.profiles

    for name, profile in global_profiles.items():
        merged_profiles[name] = merge_configs(profile, local_profiles.get(name))

    for name, local_profile in local_profiles.items():
        if name in merged_profiles:
            continue
        try:
            merged_profiles[name] = ProfileConfig.model_validate(local_profile)
        except PydanticValidationError as exc:
            raise ConfigurationError(
                f"로컬 프로필 '{name}' 검증 실패: 전역 프로필 없이 host 등 필수값이 필요합니다."
            ) from exc

    default_profile = local_default_profile or global_cfg.default_profile
    try:
        return GlobalConfig(default_profile=default_profile, profiles=merged_profiles)
    except PydanticValidationError as exc:
        raise ConfigurationError(f"병합된 설정 검증 실패: {exc}") from exc


def save_config(config: GlobalConfig) -> None:
    target = _global_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = config.model_dump(exclude_none=True)
    try:
        target.write_text(
            yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
    except OSError as exc:
        raise ConfigurationError(f"설정 파일을 저장할 수 없습니다: {target}") from exc


def get_active_profile() -> ProfileConfig:
    config = load_config()
    profile = config.profiles.get(config.default_profile)
    if profile is None:
        raise NotFoundError(
            f"활성 프로필 '{config.default_profile}'을 찾을 수 없습니다. 먼저 프로필을 설정해 주세요."
        )
    return profile


def set_active_profile(name: str) -> None:
    global_path = _global_config_path()
    raw = _read_yaml(global_path)
    global_cfg = _validate_global_config(raw, "전역")

    if name not in global_cfg.profiles:
        available = ", ".join(sorted(global_cfg.profiles)) or "없음"
        raise NotFoundError(
            f"프로필 '{name}'이(가) 존재하지 않습니다. 사용 가능한 프로필: {available}"
        )

    global_cfg.default_profile = name
    save_config(global_cfg)
