# pyright: reportMissingImports=false
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProfileConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    host: str
    workspace: str | None = None
    project: str | None = None
    output_format: Literal["table", "json", "yaml"] = "table"
    language: Literal["ko", "en"] = "ko"
    llm_base_url: str | None = None
    llm_model: str | None = None
    api_key: str | None = Field(default=None, repr=False)

    @field_validator("host")
    @classmethod
    def validate_host(cls, value: str) -> str:
        normalized = value.rstrip("/")
        if not normalized.startswith(("http://", "https://")):
            raise ValueError("host는 http:// 또는 https://로 시작해야 합니다.")
        return normalized

    @field_validator("workspace", "project", "llm_base_url", "llm_model", mode="before")
    @classmethod
    def empty_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class GlobalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    default_profile: str = "default"
    profiles: dict[str, ProfileConfig] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_default_profile(self) -> GlobalConfig:
        if self.profiles and self.default_profile not in self.profiles:
            available = ", ".join(sorted(self.profiles))
            raise ValueError(
                f"default_profile '{self.default_profile}'을 찾을 수 없습니다. 사용 가능한 프로필: {available}"
            )
        return self


class SessionContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_workspace: str | None = None
    current_project: str | None = None
    last_focus_id: str | None = None
    last_list: list[dict[str, Any]] = Field(default_factory=list)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    host: str
    workspace: str | None = None
    api_key: str = Field(min_length=1, repr=False)
    source: Literal["keyring", "env", "config"]
