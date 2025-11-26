"""Tests for Microsoft Planner integration."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch

from src.services.planner_service import PlannerService
from src.services.graph_client import GraphAPIClient
from src.models.task import ExtractedTask, PlannerTask


@pytest.fixture
def planner_service():
    """Create PlannerService instance."""
    return PlannerService()


@pytest.fixture
def graph_client():
    """Create GraphAPIClient instance."""
    return GraphAPIClient()


@pytest.fixture
def sample_extracted_task():
    """Sample extracted task."""
    return ExtractedTask(
        title="Revisar requisitos del cliente",
        description="Revisar los requisitos enviados por el cliente XYZ",
        assignee_name="María López",
        due_date="2024-12-15",
        priority="alta",
        mentioned_by="Juan García",
        context_quote="María, necesitas revisar los requisitos esta semana"
    )


@pytest.mark.asyncio
async def test_create_planner_task_success(graph_client):
    """Test successful creation of a Planner task."""
    with patch.object(graph_client, '_make_request', new_callable=AsyncMock) as mock_request:
        mock_request.return_value = {
            "id": "task-123",
            "planId": "plan-456",
            "bucketId": "bucket-789",
            "title": "Test Task",
            "@odata.etag": "W/\"JzEtVGFzayAgQEBAQEBAQEBAQEBAQEBARCc=\""
        }

        result = await graph_client.create_planner_task(
            plan_id="plan-456",
            bucket_id="bucket-789",
            title="Test Task",
            assignee_id="user-123",
            due_date=datetime(2024, 12, 15, 17, 0, 0)
        )

        assert result is not None
        assert result["id"] == "task-123"
        assert result["title"] == "Test Task"


@pytest.mark.asyncio
async def test_resolve_user_by_email(graph_client):
    """Test resolving user ID by email."""
    with patch.object(graph_client, '_make_request', new_callable=AsyncMock) as mock_request:
        mock_request.return_value = {
            "value": [
                {
                    "id": "user-123",
                    "displayName": "María López",
                    "mail": "maria.lopez@company.com"
                }
            ]
        }

        result = await graph_client.resolve_user_by_name_or_email(
            "maria.lopez@company.com"
        )

        assert result == "user-123"


@pytest.mark.asyncio
async def test_resolve_user_not_found(graph_client):
    """Test user resolution when user not found."""
    with patch.object(graph_client, '_make_request', new_callable=AsyncMock) as mock_request:
        mock_request.return_value = {"value": []}

        result = await graph_client.resolve_user_by_name_or_email(
            "nonexistent@company.com"
        )

        assert result is None


@pytest.mark.asyncio
async def test_create_task_from_extracted(planner_service, sample_extracted_task):
    """Test creating Planner task from extracted task."""
    with patch('src.services.planner_service.graph_client') as mock_client:
        # Mock user resolution
        mock_client.resolve_user_by_name_or_email = AsyncMock(return_value="user-123")

        # Mock task creation
        mock_client.create_planner_task = AsyncMock(return_value={
            "id": "task-456",
            "title": sample_extracted_task.title,
            "@odata.etag": "W/\"xyz\""
        })

        # Mock task details update
        mock_client.update_planner_task_details = AsyncMock(return_value=True)

        result = await planner_service.create_task_from_extracted(sample_extracted_task)

        assert result is not None
        assert isinstance(result, PlannerTask)
        assert result.title == sample_extracted_task.title
        assert result.assignee_id == "user-123"


@pytest.mark.asyncio
async def test_create_task_without_assignee(planner_service):
    """Test creating task without assignee."""
    task = ExtractedTask(
        title="General task",
        description="Task without specific assignee",
        assignee_name="Sin asignar",
        priority="media"
    )

    with patch('src.services.planner_service.graph_client') as mock_client:
        mock_client.create_planner_task = AsyncMock(return_value={
            "id": "task-789",
            "title": task.title,
            "@odata.etag": "W/\"abc\""
        })

        mock_client.update_planner_task_details = AsyncMock(return_value=True)

        result = await planner_service.create_task_from_extracted(task)

        assert result is not None
        assert result.assignee_id is None


@pytest.mark.asyncio
async def test_update_task_details(graph_client):
    """Test updating Planner task details."""
    with patch.object(graph_client, '_make_request', new_callable=AsyncMock) as mock_request:
        mock_request.return_value = {}

        result = await graph_client.update_planner_task_details(
            task_id="task-123",
            description="Updated description",
            etag="W/\"test-etag\""
        )

        assert result is True


def test_build_task_description(planner_service, sample_extracted_task):
    """Test task description formatting."""
    description = planner_service._build_task_description(sample_extracted_task)

    assert sample_extracted_task.description in description
    assert sample_extracted_task.priority in description
    assert sample_extracted_task.mentioned_by in description
    assert sample_extracted_task.context_quote in description
    assert "automáticamente" in description
