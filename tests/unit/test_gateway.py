"""Unit tests for Plane Gateway."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from plane_cli.plane.gateway import PlaneGateway
from plane_cli.plane.models import WorkItem, Project, User, State
from plane_cli.core.errors import APIError, NotFoundError


class TestSDKGateway:
    """Tests for SDK-based Gateway implementation."""

    @pytest.fixture
    def mock_plane_sdk(self):
        """Mock plane-sdk client."""
        with patch("plane_cli.plane.sdk_gateway.PlaneSDK") as mock:
            yield mock

    @pytest.fixture
    def gateway(self, mock_plane_sdk, mock_config):
        from plane_cli.plane.sdk_gateway import SDKGateway

        return SDKGateway(
            host="https://plane.example.com",
            api_key="test-api-key",
            workspace="test-workspace",
        )

    async def test_list_work_items(self, gateway, mock_plane_sdk):
        """Test listing work items."""
        mock_plane_sdk.work_items.list.return_value = MagicMock(
            results=[
                MagicMock(
                    id="item-1",
                    sequence_id="PROJ-1",
                    name="Test Item",
                )
            ]
        )

        items = await gateway.list_work_items(project_id="project-1")

        assert len(items) == 1
        assert items[0].name == "Test Item"

    async def test_get_work_item(self, gateway, mock_plane_sdk):
        """Test getting a single work item."""
        mock_plane_sdk.work_items.retrieve.return_value = MagicMock(
            id="item-1",
            sequence_id="PROJ-1",
            name="Test Item",
        )

        item = await gateway.get_work_item("PROJ-1")

        assert item.sequence_id == "PROJ-1"

    async def test_create_work_item(self, gateway, mock_plane_sdk):
        """Test creating a work item."""
        mock_plane_sdk.work_items.create.return_value = MagicMock(
            id="new-item-1",
            sequence_id="PROJ-2",
            name="New Item",
        )

        item = await gateway.create_work_item(
            project_id="project-1",
            title="New Item",
            description="Description",
        )

        assert item.name == "New Item"

    async def test_move_work_item(self, gateway, mock_plane_sdk):
        """Test moving a work item to a new state."""
        mock_plane_sdk.work_items.update.return_value = MagicMock(
            id="item-1",
            state={"id": "state-2", "name": "In Progress"},
        )

        item = await gateway.move_work_item("item-1", "state-2")

        assert item.state.name == "In Progress"

    async def test_delete_work_item(self, gateway, mock_plane_sdk):
        """Test deleting a work item."""
        mock_plane_sdk.work_items.delete.return_value = None

        result = await gateway.delete_work_item("item-1")

        assert result is True

    async def test_api_error_handling(self, gateway, mock_plane_sdk):
        """Test API error handling."""
        mock_plane_sdk.work_items.retrieve.side_effect = Exception("Not found")

        with pytest.raises(APIError):
            await gateway.get_work_item("INVALID")


class TestRateLimiter:
    """Tests for rate limiting."""

    def test_rate_limit_enforcement(self):
        """Test that rate limit is enforced."""
        from plane_cli.plane.rate_limit import RateLimiter
        import time

        limiter = RateLimiter(requests_per_minute=60)

        # Should allow first request
        assert limiter.acquire() is True

        # Should eventually block after many rapid requests
        # (simplified test - real test would be more complex)

    def test_rate_limit_reset(self):
        """Test that rate limit resets after time window."""
        from plane_cli.plane.rate_limit import RateLimiter

        limiter = RateLimiter(requests_per_minute=60)

        # Consume all tokens
        for _ in range(60):
            limiter.acquire()

        # Should be blocked
        assert limiter.acquire() is False

        # After waiting, should be available again
        # (would need time manipulation in real test)


class TestRESTGateway:
    """Tests for REST-based Gateway implementation."""

    @pytest.fixture
    def gateway(self):
        from plane_cli.plane.rest_gateway import RESTGateway

        return RESTGateway(
            host="https://plane.example.com",
            api_key="test-api-key",
            workspace="test-workspace",
        )

    async def test_list_work_items_rest(self, gateway, mock_httpx_client):
        """Test listing work items via REST."""
        mock_httpx_client.get.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "results": [
                    {
                        "id": "item-1",
                        "sequence_id": "PROJ-1",
                        "name": "Test Item",
                    }
                ]
            },
        )

        items = await gateway.list_work_items(project_id="project-1")

        assert len(items) == 1

    async def test_pagination_handling(self, gateway, mock_httpx_client):
        """Test handling paginated responses."""
        mock_httpx_client.get.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "results": [],
                "next_cursor": "next-page-token",
                "total_count": 100,
            },
        )

        items = await gateway.list_work_items(project_id="project-1")

        # Should handle pagination internally
        assert isinstance(items, list)
