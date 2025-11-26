"""Meeting data models."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class Meeting(BaseModel):
    """Model for a Microsoft Teams meeting."""

    id: str = Field(..., description="Meeting ID from Microsoft Graph")
    subject: str = Field(..., description="Meeting subject/title")
    start_time: datetime = Field(..., description="Meeting start time")
    end_time: datetime = Field(..., description="Meeting end time")
    organizer_id: str = Field(..., description="Meeting organizer user ID")
    organizer_name: Optional[str] = Field(None, description="Meeting organizer display name")
    join_url: Optional[str] = Field(None, description="Teams meeting join URL")
    has_transcript: bool = Field(False, description="Whether meeting has transcription")
    transcript_id: Optional[str] = Field(None, description="Transcript ID if available")
    processed: bool = Field(False, description="Whether meeting has been processed")
    processed_at: Optional[datetime] = Field(None, description="When meeting was processed")

    class Config:
        """Pydantic config."""

        json_schema_extra = {
            "example": {
                "id": "MSo1N2Y5ZGFjYy03MWJmLTQ3NDMtYjQxMy01M2EdFGkdRWHJlckB0aHJlYWQ",
                "subject": "Sprint Planning Q4",
                "start_time": "2024-11-26T10:00:00Z",
                "end_time": "2024-11-26T11:00:00Z",
                "organizer_id": "user-id-123",
                "organizer_name": "Juan García",
                "join_url": "https://teams.microsoft.com/l/meetup-join/...",
                "has_transcript": True,
                "transcript_id": "transcript-123",
                "processed": False,
            }
        }


class MeetingParticipant(BaseModel):
    """Model for a meeting participant."""

    user_id: Optional[str] = Field(None, description="User ID from Microsoft Graph")
    display_name: str = Field(..., description="Participant display name")
    email: Optional[str] = Field(None, description="Participant email address")
    role: Optional[str] = Field(None, description="Participant role in meeting")
    attendance_duration: Optional[int] = Field(None, description="Attendance duration in seconds")

    class Config:
        """Pydantic config."""

        json_schema_extra = {
            "example": {
                "user_id": "user-id-456",
                "display_name": "María López",
                "email": "maria.lopez@company.com",
                "role": "presenter",
                "attendance_duration": 3600,
            }
        }
