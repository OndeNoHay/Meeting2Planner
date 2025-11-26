"""Tests for task extraction with Ollama service."""

import pytest
from unittest.mock import AsyncMock, patch

from src.services.ollama_service import OllamaService
from src.models.task import MeetingAnalysis, ExtractedTask


@pytest.fixture
def ollama_service():
    """Create Ollama service instance."""
    return OllamaService()


@pytest.fixture
def sample_transcript():
    """Sample transcript text."""
    return """Juan García: Buenos días a todos, empezamos la reunión.
María López: Sí, yo tengo que revisar los requisitos del cliente para el viernes.
Pedro Sánchez: Perfecto, y yo voy a preparar la presentación para la próxima semana.
Juan García: Excelente, María asegúrate de enviarme el informe cuando termines."""


@pytest.fixture
def sample_participants():
    """Sample participants list."""
    return "Juan García, María López, Pedro Sánchez"


@pytest.fixture
def sample_llm_response():
    """Sample LLM response for task extraction."""
    return {
        "meeting_summary": "Reunión de seguimiento del proyecto con asignación de tareas.",
        "main_topics": ["Requisitos del cliente", "Presentación"],
        "tasks": [
            {
                "title": "Revisar requisitos del cliente",
                "description": "Revisar y analizar los requisitos enviados por el cliente",
                "assignee_name": "María López",
                "due_date": "2024-12-01",
                "priority": "alta",
                "mentioned_by": "María López",
                "context_quote": "yo tengo que revisar los requisitos del cliente para el viernes"
            },
            {
                "title": "Preparar presentación",
                "description": "Preparar la presentación para la próxima reunión",
                "assignee_name": "Pedro Sánchez",
                "due_date": None,
                "priority": "media",
                "mentioned_by": "Pedro Sánchez",
                "context_quote": "yo voy a preparar la presentación para la próxima semana"
            }
        ],
        "decisions_made": ["María revisará los requisitos", "Pedro preparará la presentación"],
        "follow_up_meeting_needed": True
    }


@pytest.mark.asyncio
async def test_health_check_success(ollama_service):
    """Test Ollama health check success."""
    with patch('httpx.AsyncClient') as mock_client:
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"models": [{"name": "llama3.1:8b"}]}

        mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)

        result = await ollama_service.health_check()
        assert result is True


@pytest.mark.asyncio
async def test_health_check_failure(ollama_service):
    """Test Ollama health check failure."""
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(
            side_effect=Exception("Connection refused")
        )

        result = await ollama_service.health_check()
        assert result is False


@pytest.mark.asyncio
async def test_extract_tasks_from_transcript(
    ollama_service,
    sample_transcript,
    sample_participants,
    sample_llm_response
):
    """Test task extraction from transcript."""
    prompt_template = "Extract tasks from: {transcript_text}\nParticipants: {participants_list}"

    with patch.object(ollama_service, 'generate', new_callable=AsyncMock) as mock_generate:
        mock_generate.return_value = sample_llm_response

        result = await ollama_service.extract_tasks_from_transcript(
            transcript_text=sample_transcript,
            participants=sample_participants,
            meeting_id="meeting-123",
            prompt_template=prompt_template
        )

        assert result is not None
        assert isinstance(result, MeetingAnalysis)
        assert result.meeting_id == "meeting-123"
        assert len(result.tasks) == 2
        assert result.tasks[0].assignee_name == "María López"
        assert result.tasks[1].assignee_name == "Pedro Sánchez"
        assert result.follow_up_meeting_needed is True


@pytest.mark.asyncio
async def test_extract_tasks_json_parse_error(
    ollama_service,
    sample_transcript,
    sample_participants
):
    """Test handling of JSON parse errors."""
    prompt_template = "Extract: {transcript_text}"

    with patch.object(ollama_service, 'generate', new_callable=AsyncMock) as mock_generate:
        mock_generate.return_value = None  # Simulate parse failure

        result = await ollama_service.extract_tasks_from_transcript(
            transcript_text=sample_transcript,
            participants=sample_participants,
            meeting_id="meeting-123",
            prompt_template=prompt_template
        )

        assert result is None


def test_meeting_analysis_model_validation():
    """Test MeetingAnalysis model validation."""
    analysis = MeetingAnalysis(
        meeting_id="test-123",
        meeting_summary="Test summary",
        main_topics=["topic1", "topic2"],
        tasks=[
            ExtractedTask(
                title="Test task",
                description="Test description",
                assignee_name="John Doe",
                priority="alta"
            )
        ],
        decisions_made=["Decision 1"],
        follow_up_meeting_needed=False
    )

    assert analysis.meeting_id == "test-123"
    assert len(analysis.tasks) == 1
    assert analysis.tasks[0].priority == "alta"
