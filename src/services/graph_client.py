"""Microsoft Graph API client for Teams, transcripts, and Planner operations."""

import asyncio
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

import httpx

from src.auth.microsoft_auth import auth_client
from src.config import settings
from src.models.meeting import Meeting, MeetingParticipant
from src.utils.logger import logger


class GraphAPIClient:
    """Client for Microsoft Graph API operations."""

    def __init__(self):
        """Initialize the Graph API client."""
        self.base_url = settings.GRAPH_API_BASE_URL
        self.beta_url = settings.GRAPH_API_BETA_URL
        self.timeout = httpx.Timeout(30.0, connect=10.0)

    async def _make_request(
        self,
        method: str,
        url: str,
        use_beta: bool = False,
        headers: Optional[Dict[str, str]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        """Make an HTTP request to Graph API with retry logic.

        Args:
            method: HTTP method (GET, POST, PATCH, etc.)
            url: Endpoint URL (relative or absolute)
            use_beta: Use beta API endpoint
            headers: Additional headers
            json_data: JSON body for POST/PATCH requests
            max_retries: Maximum number of retries

        Returns:
            Response JSON data

        Raises:
            Exception: If request fails after retries
        """
        # Build full URL if relative
        if not url.startswith("http"):
            base = self.beta_url if use_beta else self.base_url
            url = f"{base}/{url.lstrip('/')}"

        # Prepare headers
        request_headers = auth_client.get_auth_header()
        if headers:
            request_headers.update(headers)

        # Retry logic with exponential backoff
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.request(
                        method=method,
                        url=url,
                        headers=request_headers,
                        json=json_data,
                    )

                    # Handle rate limiting (429)
                    if response.status_code == 429:
                        retry_after = int(response.headers.get("Retry-After", 60))
                        logger.warning(
                            "rate_limited",
                            retry_after_seconds=retry_after,
                            attempt=attempt + 1,
                        )
                        await asyncio.sleep(retry_after)
                        continue

                    # Handle authentication errors
                    if response.status_code == 401:
                        logger.warning("token_expired_refreshing", attempt=attempt + 1)
                        auth_client.get_access_token(force_refresh=True)
                        request_headers = auth_client.get_auth_header()
                        continue

                    # Success
                    if response.status_code in (200, 201, 204):
                        if response.status_code == 204:
                            return {}
                        return response.json()

                    # Other errors
                    logger.error(
                        "graph_api_error",
                        status_code=response.status_code,
                        response_text=response.text[:500],
                        url=url,
                    )
                    response.raise_for_status()

            except httpx.TimeoutException:
                logger.warning("request_timeout", url=url, attempt=attempt + 1)
                if attempt == max_retries - 1:
                    raise
                await asyncio.sleep(2 ** attempt)

            except httpx.HTTPStatusError as e:
                if attempt == max_retries - 1:
                    raise
                await asyncio.sleep(2 ** attempt)

            except Exception as e:
                logger.error("request_exception", error=str(e), url=url, exc_info=True)
                if attempt == max_retries - 1:
                    raise
                await asyncio.sleep(2 ** attempt)

        raise Exception(f"Request failed after {max_retries} attempts: {url}")

    async def get_recent_meetings(
        self,
        user_id: str,
        hours_back: int = 24,
    ) -> List[Meeting]:
        """Get recent online meetings for a user.

        Args:
            user_id: User ID to query
            hours_back: How many hours back to look for meetings

        Returns:
            List of Meeting objects
        """
        try:
            # Calculate time filter
            start_time = datetime.utcnow() - timedelta(hours=hours_back)
            start_time_str = start_time.strftime("%Y-%m-%dT%H:%M:%SZ")

            # Query meetings
            url = f"users/{user_id}/onlineMeetings"
            # Note: The filter might not work as expected, Graph API has limitations
            # We'll filter client-side if needed

            response = await self._make_request("GET", url, use_beta=True)

            meetings = []
            for item in response.get("value", []):
                # Parse meeting data
                meeting = Meeting(
                    id=item.get("id"),
                    subject=item.get("subject", "No subject"),
                    start_time=datetime.fromisoformat(
                        item.get("startDateTime", "").replace("Z", "+00:00")
                    ),
                    end_time=datetime.fromisoformat(
                        item.get("endDateTime", "").replace("Z", "+00:00")
                    ),
                    organizer_id=user_id,
                    join_url=item.get("joinUrl"),
                )
                meetings.append(meeting)

            logger.info(
                "meetings_retrieved",
                user_id=user_id[:10] + "...",
                count=len(meetings),
            )
            return meetings

        except Exception as e:
            logger.error(
                "failed_to_get_meetings",
                user_id=user_id[:10] + "...",
                error=str(e),
                exc_info=True,
            )
            return []

    async def get_meeting_transcripts(
        self,
        user_id: str,
        meeting_id: str,
    ) -> List[Dict[str, Any]]:
        """Get transcripts for a meeting.

        Args:
            user_id: User ID who organized the meeting
            meeting_id: Meeting ID

        Returns:
            List of transcript metadata
        """
        try:
            url = f"users/{user_id}/onlineMeetings/{meeting_id}/transcripts"
            response = await self._make_request("GET", url, use_beta=True)

            transcripts = response.get("value", [])
            logger.info(
                "transcripts_retrieved",
                meeting_id=meeting_id[:20] + "...",
                count=len(transcripts),
            )
            return transcripts

        except Exception as e:
            logger.error(
                "failed_to_get_transcripts",
                meeting_id=meeting_id[:20] + "...",
                error=str(e),
                exc_info=True,
            )
            return []

    async def get_transcript_content(
        self,
        user_id: str,
        meeting_id: str,
        transcript_id: str,
        format_type: str = "text/vtt",
    ) -> Optional[str]:
        """Get the actual content of a transcript.

        Args:
            user_id: User ID who organized the meeting
            meeting_id: Meeting ID
            transcript_id: Transcript ID
            format_type: Content type (text/vtt or docx)

        Returns:
            Transcript content as string, or None if not available
        """
        try:
            url = f"users/{user_id}/onlineMeetings/{meeting_id}/transcripts/{transcript_id}/content"
            headers = {"Accept": format_type}

            response = await self._make_request(
                "GET",
                url,
                use_beta=True,
                headers=headers,
            )

            # If response is dict, it's an error
            if isinstance(response, dict):
                return None

            logger.info(
                "transcript_content_downloaded",
                meeting_id=meeting_id[:20] + "...",
                transcript_id=transcript_id[:20] + "...",
                length=len(str(response)),
            )

            # Response should be text content
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                full_url = f"{self.beta_url}/users/{user_id}/onlineMeetings/{meeting_id}/transcripts/{transcript_id}/content"
                request_headers = auth_client.get_auth_header()
                request_headers["Accept"] = format_type

                resp = await client.get(full_url, headers=request_headers)
                if resp.status_code == 200:
                    return resp.text
                else:
                    logger.warning(
                        "transcript_content_not_available",
                        status_code=resp.status_code,
                    )
                    return None

        except Exception as e:
            logger.error(
                "failed_to_get_transcript_content",
                transcript_id=transcript_id[:20] + "...",
                error=str(e),
                exc_info=True,
            )
            return None

    async def resolve_user_by_name_or_email(
        self,
        name_or_email: str,
    ) -> Optional[str]:
        """Resolve user ID from display name or email.

        Args:
            name_or_email: Display name or email address

        Returns:
            User ID if found, None otherwise
        """
        try:
            # Try email format first
            if "@" in name_or_email:
                filter_query = f"mail eq '{name_or_email}'"
            else:
                filter_query = f"displayName eq '{name_or_email}'"

            url = f"users?$filter={filter_query}"
            response = await self._make_request("GET", url)

            users = response.get("value", [])
            if users:
                user_id = users[0].get("id")
                logger.info(
                    "user_resolved",
                    name_or_email=name_or_email,
                    user_id=user_id[:10] + "...",
                )
                return user_id
            else:
                logger.warning("user_not_found", name_or_email=name_or_email)
                return None

        except Exception as e:
            logger.error(
                "failed_to_resolve_user",
                name_or_email=name_or_email,
                error=str(e),
                exc_info=True,
            )
            return None

    async def create_planner_task(
        self,
        plan_id: str,
        bucket_id: str,
        title: str,
        assignee_id: Optional[str] = None,
        due_date: Optional[datetime] = None,
    ) -> Optional[Dict[str, Any]]:
        """Create a task in Microsoft Planner.

        Args:
            plan_id: Planner plan ID
            bucket_id: Bucket ID for the task
            title: Task title
            assignee_id: User ID to assign task to
            due_date: Due date for the task

        Returns:
            Created task data, or None if failed
        """
        try:
            task_data = {
                "planId": plan_id,
                "bucketId": bucket_id,
                "title": title,
            }

            # Add assignments if provided
            if assignee_id:
                task_data["assignments"] = {
                    assignee_id: {
                        "@odata.type": "#microsoft.graph.plannerAssignment",
                        "orderHint": " !",
                    }
                }

            # Add due date if provided
            if due_date:
                task_data["dueDateTime"] = due_date.strftime("%Y-%m-%dT%H:%M:%SZ")

            url = "planner/tasks"
            response = await self._make_request("POST", url, json_data=task_data)

            task_id = response.get("id")
            logger.info(
                "planner_task_created",
                task_id=task_id[:20] + "..." if task_id else "unknown",
                title=title,
            )

            return response

        except Exception as e:
            logger.error(
                "failed_to_create_planner_task",
                title=title,
                error=str(e),
                exc_info=True,
            )
            return None

    async def update_planner_task_details(
        self,
        task_id: str,
        description: str,
        etag: str,
    ) -> bool:
        """Update planner task details (description).

        Args:
            task_id: Task ID in Planner
            description: Task description
            etag: ETag for optimistic concurrency control

        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"planner/tasks/{task_id}/details"
            headers = {"If-Match": etag}
            data = {"description": description}

            await self._make_request(
                "PATCH",
                url,
                headers=headers,
                json_data=data,
            )

            logger.info("planner_task_details_updated", task_id=task_id[:20] + "...")
            return True

        except Exception as e:
            logger.error(
                "failed_to_update_task_details",
                task_id=task_id[:20] + "...",
                error=str(e),
                exc_info=True,
            )
            return False


# Global client instance
graph_client = GraphAPIClient()
