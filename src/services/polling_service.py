"""Background polling service for monitoring Teams meetings."""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Set, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from src.config import settings
from src.services.graph_client import graph_client
from src.services.transcript_service import transcript_service
from src.services.ollama_service import ollama_service
from src.services.planner_service import planner_service
from src.utils.logger import logger


class PollingService:
    """Service for polling Teams meetings and processing transcripts."""

    def __init__(self):
        """Initialize polling service."""
        self.scheduler = AsyncIOScheduler()
        self.is_running = False
        self.processed_meetings_file = Path(settings.DATA_PATH) / "processed_meetings.json"
        self.processed_meetings: Set[str] = set()
        self.last_cycle_time: Optional[datetime] = None
        self.total_cycles = 0
        self.total_meetings_processed = 0
        self.total_tasks_created = 0

        # Load prompt template
        self.prompt_template = self._load_prompt_template()

        # Ensure data directory exists
        Path(settings.DATA_PATH).mkdir(parents=True, exist_ok=True)

        # Load processed meetings
        self._load_processed_meetings()

    def _load_prompt_template(self) -> str:
        """Load prompt template for task extraction.

        Returns:
            Prompt template string
        """
        prompt_file = Path("prompts/task_extraction.txt")
        if prompt_file.exists():
            return prompt_file.read_text(encoding="utf-8")
        else:
            logger.warning("prompt_template_not_found", using_default=True)
            # Return default prompt
            return """Eres un asistente experto en análisis de reuniones corporativas. Tu tarea es identificar TODOS los action items (tareas pendientes) mencionados en la transcripción.

INSTRUCCIONES CRÍTICAS:
1. Identifica SOLO tareas concretas y accionables, NO comentarios generales
2. Una tarea debe tener un verbo de acción (revisar, enviar, preparar, contactar, etc.)
3. Asocia cada tarea al responsable EXACTO mencionado en la reunión
4. Si no se menciona responsable explícito, usa "Sin asignar"
5. Extrae fechas límite si se mencionan (hoy, mañana, próxima semana, día específico)
6. Infiere prioridad del contexto (urgente, importante, normal)

PARTICIPANTES DE LA REUNIÓN:
{participants_list}

TRANSCRIPCIÓN:
{transcript_text}

RESPONDE ÚNICAMENTE CON UN OBJETO JSON VÁLIDO (sin explicaciones adicionales):
{{
    "meeting_summary": "Resumen breve de la reunión en 2-3 frases",
    "main_topics": ["tema1", "tema2"],
    "tasks": [
        {{
            "title": "Título conciso de la tarea (máx 100 caracteres)",
            "description": "Descripción detallada incluyendo contexto de la reunión",
            "assignee_name": "Nombre exacto del responsable tal como aparece en participantes",
            "due_date": "YYYY-MM-DD o null si no se especifica",
            "priority": "alta|media|baja",
            "mentioned_by": "Nombre de quien asignó/mencionó la tarea",
            "context_quote": "Frase textual de la transcripción donde se menciona"
        }}
    ],
    "decisions_made": ["decisión1", "decisión2"],
    "follow_up_meeting_needed": true/false
}}"""

    def _load_processed_meetings(self):
        """Load processed meetings from file."""
        if self.processed_meetings_file.exists():
            try:
                with open(self.processed_meetings_file, "r") as f:
                    data = json.load(f)
                    self.processed_meetings = set(data.get("meetings", []))
                logger.info(
                    "processed_meetings_loaded",
                    count=len(self.processed_meetings),
                )
            except Exception as e:
                logger.error(
                    "failed_to_load_processed_meetings",
                    error=str(e),
                    exc_info=True,
                )
                self.processed_meetings = set()
        else:
            logger.info("no_processed_meetings_file", creating_new=True)

    def _save_processed_meetings(self):
        """Save processed meetings to file."""
        try:
            data = {
                "meetings": list(self.processed_meetings),
                "last_updated": datetime.utcnow().isoformat(),
                "total_processed": len(self.processed_meetings),
            }
            with open(self.processed_meetings_file, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(
                "failed_to_save_processed_meetings",
                error=str(e),
                exc_info=True,
            )

    def _mark_as_processed(self, meeting_id: str):
        """Mark a meeting as processed.

        Args:
            meeting_id: Meeting ID to mark as processed
        """
        self.processed_meetings.add(meeting_id)
        self._save_processed_meetings()

    def is_already_processed(self, meeting_id: str) -> bool:
        """Check if meeting has been processed.

        Args:
            meeting_id: Meeting ID to check

        Returns:
            True if already processed, False otherwise
        """
        return meeting_id in self.processed_meetings

    async def polling_cycle(self):
        """Execute one polling cycle to check for new meetings."""
        self.total_cycles += 1
        cycle_start = datetime.utcnow()

        logger.info(
            "polling_cycle_started",
            cycle_number=self.total_cycles,
            users_count=len(settings.monitored_user_ids_list),
        )

        # Check Ollama health before processing
        if not await ollama_service.health_check():
            logger.error("ollama_not_available", skipping_cycle=True)
            return

        meetings_processed_this_cycle = 0

        # Process each monitored user
        for user_id in settings.monitored_user_ids_list:
            try:
                # Get recent meetings
                meetings = await graph_client.get_recent_meetings(
                    user_id=user_id,
                    hours_back=24,
                )

                for meeting in meetings[:settings.MAX_MEETINGS_PER_CYCLE]:
                    # Skip if already processed
                    if self.is_already_processed(meeting.id):
                        logger.debug(
                            "meeting_already_processed",
                            meeting_id=meeting.id[:20] + "...",
                        )
                        continue

                    # Skip if meeting hasn't ended yet
                    if meeting.end_time > datetime.utcnow():
                        logger.debug(
                            "meeting_not_ended_yet",
                            meeting_id=meeting.id[:20] + "...",
                            end_time=meeting.end_time.isoformat(),
                        )
                        continue

                    logger.info(
                        "processing_meeting",
                        meeting_id=meeting.id[:20] + "...",
                        subject=meeting.subject,
                    )

                    # Get transcript
                    transcript = await transcript_service.get_meeting_transcript(
                        user_id=user_id,
                        meeting_id=meeting.id,
                    )

                    if not transcript:
                        logger.warning(
                            "transcript_not_available",
                            meeting_id=meeting.id[:20] + "...",
                            reason="not_enabled_or_empty",
                        )
                        # Mark as processed so we don't keep trying
                        self._mark_as_processed(meeting.id)
                        continue

                    # Extract tasks with LLM
                    analysis = await ollama_service.extract_tasks_from_transcript(
                        transcript_text=transcript.get_formatted_text(),
                        participants=transcript.get_speakers_list(),
                        meeting_id=meeting.id,
                        prompt_template=self.prompt_template,
                    )

                    if not analysis:
                        logger.error(
                            "task_extraction_failed",
                            meeting_id=meeting.id[:20] + "...",
                        )
                        continue

                    # Create tasks in Planner
                    tasks_created = 0
                    for task in analysis.tasks:
                        planner_task = await planner_service.create_task_from_extracted(
                            extracted_task=task
                        )
                        if planner_task:
                            tasks_created += 1

                    logger.info(
                        "meeting_processed_successfully",
                        meeting_id=meeting.id[:20] + "...",
                        tasks_created=tasks_created,
                        total_tasks_extracted=len(analysis.tasks),
                    )

                    # Mark as processed
                    self._mark_as_processed(meeting.id)
                    meetings_processed_this_cycle += 1
                    self.total_meetings_processed += 1
                    self.total_tasks_created += tasks_created

            except Exception as e:
                logger.error(
                    "error_processing_user",
                    user_id=user_id[:10] + "...",
                    error=str(e),
                    exc_info=True,
                )

        cycle_duration = (datetime.utcnow() - cycle_start).total_seconds()
        self.last_cycle_time = datetime.utcnow()

        logger.info(
            "polling_cycle_completed",
            cycle_number=self.total_cycles,
            meetings_processed=meetings_processed_this_cycle,
            duration_seconds=cycle_duration,
            total_meetings_processed=self.total_meetings_processed,
            total_tasks_created=self.total_tasks_created,
        )

    def start(self):
        """Start the polling service."""
        if self.is_running:
            logger.warning("polling_service_already_running")
            return

        logger.info(
            "starting_polling_service",
            interval_seconds=settings.POLLING_INTERVAL_SECONDS,
        )

        # Schedule polling job
        self.scheduler.add_job(
            self.polling_cycle,
            trigger=IntervalTrigger(seconds=settings.POLLING_INTERVAL_SECONDS),
            id="polling_job",
            replace_existing=True,
        )

        self.scheduler.start()
        self.is_running = True

        logger.info("polling_service_started")

    def stop(self):
        """Stop the polling service."""
        if not self.is_running:
            logger.warning("polling_service_not_running")
            return

        logger.info("stopping_polling_service")
        self.scheduler.shutdown(wait=True)
        self.is_running = False
        logger.info("polling_service_stopped")

    def get_status(self) -> Dict:
        """Get current status of polling service.

        Returns:
            Status dictionary
        """
        return {
            "is_running": self.is_running,
            "total_cycles": self.total_cycles,
            "total_meetings_processed": self.total_meetings_processed,
            "total_tasks_created": self.total_tasks_created,
            "last_cycle_time": self.last_cycle_time.isoformat() if self.last_cycle_time else None,
            "polling_interval_seconds": settings.POLLING_INTERVAL_SECONDS,
            "monitored_users_count": len(settings.monitored_user_ids_list),
        }


# Global polling service instance
polling_service = PollingService()
