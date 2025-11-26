"""Service for handling meeting transcripts."""

from typing import Optional

from src.models.transcript import Transcript
from src.services.graph_client import graph_client
from src.utils.logger import logger
from src.utils.vtt_parser import parse_vtt_content, merge_consecutive_entries


class TranscriptService:
    """Service for downloading and processing meeting transcripts."""

    async def get_meeting_transcript(
        self,
        user_id: str,
        meeting_id: str,
    ) -> Optional[Transcript]:
        """Get and parse transcript for a meeting.

        Args:
            user_id: User ID who organized the meeting
            meeting_id: Meeting ID

        Returns:
            Parsed Transcript object, or None if not available
        """
        try:
            # Get list of transcripts for the meeting
            transcripts = await graph_client.get_meeting_transcripts(
                user_id=user_id,
                meeting_id=meeting_id,
            )

            if not transcripts:
                logger.warning(
                    "no_transcripts_found",
                    meeting_id=meeting_id[:20] + "...",
                )
                return None

            # Use the first (usually only) transcript
            transcript_id = transcripts[0].get("id")
            if not transcript_id:
                logger.warning(
                    "transcript_id_missing",
                    meeting_id=meeting_id[:20] + "...",
                )
                return None

            # Download transcript content
            vtt_content = await graph_client.get_transcript_content(
                user_id=user_id,
                meeting_id=meeting_id,
                transcript_id=transcript_id,
                format_type="text/vtt",
            )

            if not vtt_content:
                logger.warning(
                    "transcript_content_empty",
                    meeting_id=meeting_id[:20] + "...",
                    transcript_id=transcript_id[:20] + "...",
                )
                return None

            # Parse VTT content
            transcript = parse_vtt_content(
                vtt_content=vtt_content,
                meeting_id=meeting_id,
                transcript_id=transcript_id,
            )

            # Merge consecutive entries for better readability
            transcript.entries = merge_consecutive_entries(transcript.entries)

            logger.info(
                "transcript_processed",
                meeting_id=meeting_id[:20] + "...",
                entries_count=len(transcript.entries),
                speakers_count=len(transcript.speakers),
                duration_seconds=transcript.duration_seconds,
            )

            return transcript

        except Exception as e:
            logger.error(
                "transcript_processing_failed",
                meeting_id=meeting_id[:20] + "...",
                error=str(e),
                exc_info=True,
            )
            return None


# Global service instance
transcript_service = TranscriptService()
