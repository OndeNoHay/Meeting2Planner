"""Task data models."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ExtractedTask(BaseModel):
    """Model for a task extracted from meeting transcript by LLM."""

    title: str = Field(..., max_length=100, description="Task title (max 100 characters)")
    description: str = Field(..., description="Detailed task description with context")
    assignee_name: str = Field(..., description="Name of the person assigned to the task")
    due_date: Optional[str] = Field(None, description="Due date in YYYY-MM-DD format")
    priority: str = Field("media", description="Task priority: alta, media, baja")
    mentioned_by: Optional[str] = Field(None, description="Person who mentioned/assigned the task")
    context_quote: Optional[str] = Field(None, description="Quote from transcript where task was mentioned")

    class Config:
        """Pydantic config."""

        json_schema_extra = {
            "example": {
                "title": "Revisar requisitos del cliente XYZ",
                "description": "Revisar los nuevos requisitos enviados por el cliente XYZ y preparar estimación de esfuerzo",
                "assignee_name": "María López",
                "due_date": "2024-12-01",
                "priority": "alta",
                "mentioned_by": "Juan García",
                "context_quote": "María, necesitamos que revises los requisitos que nos envió el cliente esta semana",
            }
        }


class MeetingAnalysis(BaseModel):
    """Model for the complete analysis of a meeting transcript."""

    meeting_id: str = Field(..., description="ID of the analyzed meeting")
    meeting_summary: str = Field(..., description="Brief summary of the meeting (2-3 sentences)")
    main_topics: List[str] = Field(default_factory=list, description="Main topics discussed")
    tasks: List[ExtractedTask] = Field(default_factory=list, description="Extracted action items")
    decisions_made: List[str] = Field(default_factory=list, description="Decisions made during meeting")
    follow_up_meeting_needed: bool = Field(False, description="Whether a follow-up meeting is needed")
    analyzed_at: datetime = Field(default_factory=datetime.utcnow, description="When analysis was performed")

    class Config:
        """Pydantic config."""

        json_schema_extra = {
            "example": {
                "meeting_id": "meeting-123",
                "meeting_summary": "Reunión de planificación del sprint Q4. Se discutieron las prioridades del próximo sprint y se asignaron tareas al equipo.",
                "main_topics": ["Planificación sprint", "Requisitos cliente", "Estimaciones"],
                "tasks": [
                    {
                        "title": "Revisar requisitos del cliente",
                        "description": "Revisar y analizar los nuevos requisitos",
                        "assignee_name": "María López",
                        "due_date": "2024-12-01",
                        "priority": "alta",
                        "mentioned_by": "Juan García",
                        "context_quote": "María, revisa los requisitos por favor",
                    }
                ],
                "decisions_made": ["Priorizar feature X para el próximo sprint"],
                "follow_up_meeting_needed": True,
                "analyzed_at": "2024-11-26T12:00:00Z",
            }
        }


class PlannerTask(BaseModel):
    """Model for a task in Microsoft Planner."""

    id: Optional[str] = Field(None, description="Task ID in Planner (after creation)")
    plan_id: str = Field(..., description="Planner plan ID")
    bucket_id: str = Field(..., description="Planner bucket ID")
    title: str = Field(..., max_length=100, description="Task title")
    description: Optional[str] = Field(None, description="Task description")
    assignee_id: Optional[str] = Field(None, description="User ID of the assignee")
    due_date_time: Optional[datetime] = Field(None, description="Task due date and time")
    priority: Optional[int] = Field(None, description="Task priority (1-10, 5=medium)")
    etag: Optional[str] = Field(None, description="ETag for optimistic concurrency")

    class Config:
        """Pydantic config."""

        json_schema_extra = {
            "example": {
                "id": "task-planner-789",
                "plan_id": "plan-123",
                "bucket_id": "bucket-456",
                "title": "Revisar requisitos del cliente",
                "description": "Revisar los nuevos requisitos del cliente XYZ",
                "assignee_id": "user-id-456",
                "due_date_time": "2024-12-01T17:00:00Z",
                "priority": 3,
            }
        }
