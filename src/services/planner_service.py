"""Service for creating tasks in Microsoft Planner."""

from datetime import datetime
from typing import Optional

from src.config import settings
from src.models.task import ExtractedTask, PlannerTask
from src.services.graph_client import graph_client
from src.utils.logger import logger


class PlannerService:
    """Service for managing Microsoft Planner tasks."""

    def __init__(self):
        """Initialize planner service."""
        self.plan_id = settings.PLANNER_PLAN_ID
        self.default_bucket_id = settings.PLANNER_DEFAULT_BUCKET_ID
        self.group_id = settings.PLANNER_GROUP_ID

    async def create_task_from_extracted(
        self,
        extracted_task: ExtractedTask,
    ) -> Optional[PlannerTask]:
        """Create a Planner task from an extracted task.

        Args:
            extracted_task: Task extracted from transcript

        Returns:
            Created PlannerTask object, or None if failed
        """
        try:
            # Resolve assignee ID if name provided
            assignee_id = None
            if extracted_task.assignee_name and extracted_task.assignee_name != "Sin asignar":
                assignee_id = await graph_client.resolve_user_by_name_or_email(
                    extracted_task.assignee_name
                )
                if not assignee_id:
                    logger.warning(
                        "assignee_not_resolved",
                        assignee_name=extracted_task.assignee_name,
                    )

            # Parse due date
            due_date = None
            if extracted_task.due_date:
                try:
                    due_date = datetime.fromisoformat(extracted_task.due_date)
                    # Set to end of day (17:00)
                    due_date = due_date.replace(hour=17, minute=0, second=0, microsecond=0)
                except ValueError:
                    logger.warning(
                        "invalid_due_date_format",
                        due_date=extracted_task.due_date,
                    )

            # Create task in Planner
            task_data = await graph_client.create_planner_task(
                plan_id=self.plan_id,
                bucket_id=self.default_bucket_id,
                title=extracted_task.title,
                assignee_id=assignee_id,
                due_date=due_date,
            )

            if not task_data:
                return None

            # Create PlannerTask model
            planner_task = PlannerTask(
                id=task_data.get("id"),
                plan_id=self.plan_id,
                bucket_id=self.default_bucket_id,
                title=extracted_task.title,
                description=extracted_task.description,
                assignee_id=assignee_id,
                due_date_time=due_date,
                etag=task_data.get("@odata.etag"),
            )

            # Update task details (description)
            if planner_task.id and planner_task.etag:
                await graph_client.update_planner_task_details(
                    task_id=planner_task.id,
                    description=self._build_task_description(extracted_task),
                    etag=planner_task.etag,
                )

            logger.info(
                "planner_task_created_from_extracted",
                task_id=planner_task.id[:20] + "..." if planner_task.id else "unknown",
                title=extracted_task.title,
                assignee=extracted_task.assignee_name,
            )

            return planner_task

        except Exception as e:
            logger.error(
                "failed_to_create_task_from_extracted",
                title=extracted_task.title,
                error=str(e),
                exc_info=True,
            )
            return None

    def _build_task_description(self, extracted_task: ExtractedTask) -> str:
        """Build formatted task description.

        Args:
            extracted_task: The extracted task

        Returns:
            Formatted description string
        """
        parts = [extracted_task.description]

        if extracted_task.priority:
            parts.append(f"\n\n**Prioridad:** {extracted_task.priority}")

        if extracted_task.mentioned_by:
            parts.append(f"\n**Asignado por:** {extracted_task.mentioned_by}")

        if extracted_task.context_quote:
            parts.append(f"\n\n**Contexto de la reunión:**\n> {extracted_task.context_quote}")

        parts.append("\n\n---\n*Tarea creada automáticamente desde transcripción de Teams*")

        return "".join(parts)


# Global service instance
planner_service = PlannerService()
