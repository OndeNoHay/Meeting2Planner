"""Transcript data models."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class TranscriptEntry(BaseModel):
    """Model for a single entry in a transcript."""

    speaker: str = Field(..., description="Name of the speaker")
    text: str = Field(..., description="Text spoken by the speaker")
    start_time: str = Field(..., description="Start time in HH:MM:SS.mmm format")
    end_time: str = Field(..., description="End time in HH:MM:SS.mmm format")
    start_seconds: Optional[float] = Field(None, description="Start time in seconds")
    end_seconds: Optional[float] = Field(None, description="End time in seconds")

    class Config:
        """Pydantic config."""

        json_schema_extra = {
            "example": {
                "speaker": "Juan García",
                "text": "Bueno, empezamos la reunión de seguimiento del proyecto.",
                "start_time": "00:00:00.000",
                "end_time": "00:00:05.500",
                "start_seconds": 0.0,
                "end_seconds": 5.5,
            }
        }


class Transcript(BaseModel):
    """Model for a complete meeting transcript."""

    id: str = Field(..., description="Transcript ID from Microsoft Graph")
    meeting_id: str = Field(..., description="Associated meeting ID")
    created_datetime: Optional[datetime] = Field(None, description="When transcript was created")
    content_type: str = Field("text/vtt", description="Content type of the transcript")
    entries: List[TranscriptEntry] = Field(default_factory=list, description="List of transcript entries")
    speakers: List[str] = Field(default_factory=list, description="Unique list of speakers")
    duration_seconds: Optional[float] = Field(None, description="Total duration in seconds")
    raw_content: Optional[str] = Field(None, description="Raw VTT content")

    class Config:
        """Pydantic config."""

        json_schema_extra = {
            "example": {
                "id": "transcript-123",
                "meeting_id": "meeting-456",
                "created_datetime": "2024-11-26T11:05:00Z",
                "content_type": "text/vtt",
                "entries": [
                    {
                        "speaker": "Juan García",
                        "text": "Empezamos la reunión",
                        "start_time": "00:00:00.000",
                        "end_time": "00:00:03.000",
                    }
                ],
                "speakers": ["Juan García", "María López"],
                "duration_seconds": 3600.0,
            }
        }

    def get_plain_text(self) -> str:
        """Get transcript as plain text without speaker markers."""
        return " ".join(entry.text for entry in self.entries)

    def get_formatted_text(self) -> str:
        """Get transcript formatted with speaker markers."""
        lines = []
        for entry in self.entries:
            lines.append(f"{entry.speaker}: {entry.text}")
        return "\n".join(lines)

    def get_speakers_list(self) -> str:
        """Get formatted list of speakers for prompts."""
        return ", ".join(self.speakers)
