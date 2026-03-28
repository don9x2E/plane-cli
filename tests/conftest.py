"""Pytest configuration and fixtures."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from typing import Generator

# Configure pytest-asyncio
pytest_plugins = ("pytest_asyncio",)


@pytest.fixture
def mock_config():
    """Mock configuration."""
    from plane_cli.core.models import ProfileConfig, GlobalConfig

    return GlobalConfig(
        default_profile="default",
        profiles={
            "default": ProfileConfig(
                host="https://plane.example.com",
                workspace="test-workspace",
                project="test-project",
                output_format="table",
                language="ko",
                llm_base_url="https://llm.example.com/v1",
                llm_model="gpt-4o",
            )
        },
    )


@pytest.fixture
def mock_session_context():
    """Mock session context."""
    from plane_cli.session.context import SessionContext

    return SessionContext(
        current_workspace="test-workspace",
        current_project="test-project",
        last_focus_id="item-uuid-123",
        last_focus_sequence_id="PROJ-123",
    )


@pytest.fixture
def mock_llm_client():
    """Mock LLM client for testing."""
    client = MagicMock()
    client.chat = MagicMock()
    client.chat.completions = MagicMock()
    client.chat.completions.create = AsyncMock()
    return client


@pytest.fixture
def mock_httpx_client():
    """Mock httpx client for REST API testing."""
    client = MagicMock()
    client.get = AsyncMock()
    client.post = AsyncMock()
    client.patch = AsyncMock()
    client.delete = AsyncMock()
    return client


@pytest.fixture
def mock_plane_sdk():
    """Mock plane-sdk client."""
    sdk = MagicMock()
    sdk.work_items = MagicMock()
    sdk.work_items.list = AsyncMock()
    sdk.work_items.retrieve = AsyncMock()
    sdk.work_items.create = AsyncMock()
    sdk.work_items.update = AsyncMock()
    sdk.work_items.delete = AsyncMock()
    sdk.projects = MagicMock()
    sdk.projects.list = AsyncMock()
    sdk.projects.retrieve = AsyncMock()
    return sdk


@pytest.fixture
def sample_work_item():
    """Sample work item for testing."""
    from plane_cli.plane.models import WorkItem, State, User, Label

    return WorkItem(
        id="550e8400-e29b-41d4-a716-446655440000",
        sequence_id="PROJ-123",
        name="로그인 페이지 수정",
        description_html="<p>로그인 페이지 UI 개선</p>",
        state=State(
            id="state-uuid-1",
            name="Todo",
            color="#gray",
            group="backlog",
        ),
        priority="high",
        assignees=[
            User(
                id="user-uuid-1",
                email="hong@example.com",
                display_name="홍길동",
            )
        ],
        labels=[
            Label(
                id="label-uuid-1",
                name="Frontend",
                color="#blue",
            )
        ],
        created_at="2024-01-15T10:30:00Z",
        updated_at="2024-01-15T14:20:00Z",
    )


@pytest.fixture
def sample_nlu_result():
    """Sample NLU result for testing."""
    from plane_cli.nlu.schemas import Intent, NLUResult, EntityExtraction

    return NLUResult(
        intent=Intent.LIST_WORK_ITEMS,
        confidence=0.95,
        entities=EntityExtraction(
            assignee="me",
            state_from=None,
            state_to=None,
        ),
        missing_fields=[],
        needs_confirmation=False,
    )


# Auto-use fixtures for all tests
@pytest.fixture(autouse=True)
def setup_test_env(monkeypatch, tmp_path):
    """Set up test environment."""
    # Use temp directory for config
    monkeypatch.setenv("PLANE_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("PLANE_DATA_DIR", str(tmp_path / "data"))

    # Disable actual API calls
    monkeypatch.setenv("PLANE_API_KEY", "test-api-key")
    monkeypatch.setenv("LLM_API_KEY", "test-llm-key")
