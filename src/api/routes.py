"""API endpoints for the Teams Task Extractor."""

from typing import Dict, Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from src.config import settings
from src.services.polling_service import polling_service
from src.services.ollama_service import ollama_service
from src.utils.logger import logger


router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str
    version: str
    ollama_available: bool


class StatusResponse(BaseModel):
    """Status response model."""

    polling_service: Dict[str, Any]
    ollama_available: bool


class MessageResponse(BaseModel):
    """Generic message response."""

    message: str
    details: Dict[str, Any] = {}


@router.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Health check endpoint.

    Returns:
        Health status of the service
    """
    ollama_ok = await ollama_service.health_check()

    return HealthResponse(
        status="healthy" if ollama_ok else "degraded",
        version="1.0.0",
        ollama_available=ollama_ok,
    )


@router.get("/status", response_model=StatusResponse, tags=["Status"])
async def get_status():
    """Get current status of the service.

    Returns:
        Current status including polling service info
    """
    polling_status = polling_service.get_status()
    ollama_ok = await ollama_service.health_check()

    return StatusResponse(
        polling_service=polling_status,
        ollama_available=ollama_ok,
    )


@router.post("/polling/start", response_model=MessageResponse, tags=["Polling"])
async def start_polling():
    """Start the polling service.

    Returns:
        Success message
    """
    try:
        polling_service.start()
        logger.info("polling_started_via_api")
        return MessageResponse(
            message="Polling service started successfully",
            details=polling_service.get_status(),
        )
    except Exception as e:
        logger.error("failed_to_start_polling", error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start polling: {str(e)}",
        )


@router.post("/polling/stop", response_model=MessageResponse, tags=["Polling"])
async def stop_polling():
    """Stop the polling service.

    Returns:
        Success message
    """
    try:
        polling_service.stop()
        logger.info("polling_stopped_via_api")
        return MessageResponse(
            message="Polling service stopped successfully",
            details=polling_service.get_status(),
        )
    except Exception as e:
        logger.error("failed_to_stop_polling", error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to stop polling: {str(e)}",
        )


@router.get("/meetings/processed", tags=["Meetings"])
async def get_processed_meetings():
    """Get list of processed meetings.

    Returns:
        List of processed meeting IDs
    """
    return {
        "processed_meetings": list(polling_service.processed_meetings),
        "total_count": len(polling_service.processed_meetings),
    }


@router.get("/meetings/pending", tags=["Meetings"])
async def get_pending_meetings():
    """Get list of pending meetings (not yet processed).

    Returns:
        List of pending meetings
    """
    # This would require querying Graph API for all meetings
    # and filtering out processed ones - not implemented for efficiency
    return {
        "message": "Pending meetings can be viewed through Microsoft Teams directly",
        "note": "This endpoint would require querying all meetings which is resource intensive",
    }


@router.post("/process/meeting/{meeting_id}", tags=["Meetings"])
async def process_meeting_manually(meeting_id: str, user_id: str):
    """Manually trigger processing of a specific meeting.

    Args:
        meeting_id: Meeting ID to process
        user_id: User ID who organized the meeting

    Returns:
        Processing result
    """
    try:
        logger.info(
            "manual_meeting_processing_requested",
            meeting_id=meeting_id[:20] + "...",
        )

        # Check if already processed
        if polling_service.is_already_processed(meeting_id):
            return MessageResponse(
                message="Meeting already processed",
                details={"meeting_id": meeting_id},
            )

        # Get transcript
        from src.services.transcript_service import transcript_service
        transcript = await transcript_service.get_meeting_transcript(
            user_id=user_id,
            meeting_id=meeting_id,
        )

        if not transcript:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transcript not available for this meeting",
            )

        # Extract tasks
        analysis = await ollama_service.extract_tasks_from_transcript(
            transcript_text=transcript.get_formatted_text(),
            participants=transcript.get_speakers_list(),
            meeting_id=meeting_id,
            prompt_template=polling_service.prompt_template,
        )

        if not analysis:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to extract tasks from transcript",
            )

        # Create tasks in Planner
        from src.services.planner_service import planner_service
        tasks_created = 0
        for task in analysis.tasks:
            planner_task = await planner_service.create_task_from_extracted(task)
            if planner_task:
                tasks_created += 1

        # Mark as processed
        polling_service._mark_as_processed(meeting_id)

        logger.info(
            "manual_meeting_processed",
            meeting_id=meeting_id[:20] + "...",
            tasks_created=tasks_created,
        )

        return MessageResponse(
            message="Meeting processed successfully",
            details={
                "meeting_id": meeting_id,
                "tasks_extracted": len(analysis.tasks),
                "tasks_created": tasks_created,
                "summary": analysis.meeting_summary,
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "manual_processing_failed",
            meeting_id=meeting_id[:20] + "...",
            error=str(e),
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process meeting: {str(e)}",
        )


@router.get("/config", tags=["Configuration"])
async def get_config():
    """Get current configuration (without secrets).

    Returns:
        Configuration dictionary
    """
    return {
        "polling_interval_seconds": settings.POLLING_INTERVAL_SECONDS,
        "ollama_model": settings.OLLAMA_MODEL,
        "ollama_base_url": settings.OLLAMA_BASE_URL,
        "monitored_users_count": len(settings.monitored_user_ids_list),
        "max_meetings_per_cycle": settings.MAX_MEETINGS_PER_CYCLE,
        "timezone": settings.TIMEZONE,
        "primary_language": settings.PRIMARY_LANGUAGE,
        "log_level": settings.LOG_LEVEL,
    }
