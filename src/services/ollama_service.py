"""Ollama service for local LLM inference."""

import asyncio
import json
from typing import Dict, Any, Optional

import httpx

from src.config import settings
from src.models.task import MeetingAnalysis
from src.utils.logger import logger


class OllamaService:
    """Service for interacting with Ollama local LLM."""

    def __init__(self):
        """Initialize Ollama service."""
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.timeout = httpx.Timeout(settings.OLLAMA_TIMEOUT, connect=10.0)
        self.temperature = settings.OLLAMA_TEMPERATURE

    async def health_check(self) -> bool:
        """Check if Ollama server is available.

        Returns:
            True if server is healthy, False otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0)) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                if response.status_code == 200:
                    models = response.json().get("models", [])
                    logger.info("ollama_health_check_passed", models_count=len(models))
                    return True
                else:
                    logger.warning(
                        "ollama_health_check_failed",
                        status_code=response.status_code,
                    )
                    return False
        except Exception as e:
            logger.error("ollama_health_check_error", error=str(e))
            return False

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        format_json: bool = True,
        max_retries: int = 3,
    ) -> Optional[Dict[str, Any]]:
        """Generate completion using Ollama.

        Args:
            prompt: The prompt to send to the model
            system_prompt: Optional system prompt
            format_json: Request JSON formatted output
            max_retries: Maximum number of retries on failure

        Returns:
            Generated response as dict, or None if failed
        """
        for attempt in range(max_retries):
            try:
                # Use chat endpoint for better control
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})

                request_data = {
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": self.temperature,
                        "num_predict": 2048,
                    },
                }

                if format_json:
                    request_data["format"] = "json"

                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        f"{self.base_url}/api/chat",
                        json=request_data,
                    )

                    if response.status_code == 200:
                        result = response.json()
                        content = result.get("message", {}).get("content", "")

                        if format_json:
                            # Parse JSON response
                            try:
                                parsed = json.loads(content)
                                logger.info(
                                    "ollama_generation_successful",
                                    model=self.model,
                                    response_length=len(content),
                                )
                                return parsed
                            except json.JSONDecodeError as e:
                                logger.warning(
                                    "ollama_json_parse_error",
                                    error=str(e),
                                    content_preview=content[:200],
                                )
                                # Try to extract JSON from markdown code blocks
                                if "```json" in content:
                                    json_start = content.find("```json") + 7
                                    json_end = content.find("```", json_start)
                                    json_str = content[json_start:json_end].strip()
                                    try:
                                        parsed = json.loads(json_str)
                                        return parsed
                                    except:
                                        pass
                                if attempt < max_retries - 1:
                                    continue
                                return None
                        else:
                            return {"content": content}
                    else:
                        logger.error(
                            "ollama_request_failed",
                            status_code=response.status_code,
                            response_text=response.text[:500],
                        )
                        if attempt < max_retries - 1:
                            await asyncio.sleep(2 ** attempt)
                            continue
                        return None

            except httpx.TimeoutException:
                logger.warning(
                    "ollama_request_timeout",
                    attempt=attempt + 1,
                    max_retries=max_retries,
                )
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
                    continue
                return None

            except Exception as e:
                logger.error(
                    "ollama_request_exception",
                    error=str(e),
                    attempt=attempt + 1,
                    exc_info=True,
                )
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
                    continue
                return None

        return None

    async def extract_tasks_from_transcript(
        self,
        transcript_text: str,
        participants: str,
        meeting_id: str,
        prompt_template: str,
    ) -> Optional[MeetingAnalysis]:
        """Extract tasks from meeting transcript using LLM.

        Args:
            transcript_text: The full transcript text
            participants: Comma-separated list of participants
            meeting_id: ID of the meeting
            prompt_template: Template for the extraction prompt

        Returns:
            MeetingAnalysis object with extracted tasks, or None if failed
        """
        try:
            # Build the prompt
            prompt = prompt_template.format(
                participants_list=participants,
                transcript_text=transcript_text,
            )

            logger.info(
                "extracting_tasks_from_transcript",
                meeting_id=meeting_id[:20] + "...",
                transcript_length=len(transcript_text),
                participants_count=len(participants.split(",")),
            )

            # Generate analysis
            result = await self.generate(prompt=prompt, format_json=True)

            if not result:
                logger.error(
                    "task_extraction_failed",
                    meeting_id=meeting_id[:20] + "...",
                )
                return None

            # Parse into MeetingAnalysis model
            analysis = MeetingAnalysis(
                meeting_id=meeting_id,
                meeting_summary=result.get("meeting_summary", ""),
                main_topics=result.get("main_topics", []),
                tasks=result.get("tasks", []),
                decisions_made=result.get("decisions_made", []),
                follow_up_meeting_needed=result.get("follow_up_meeting_needed", False),
            )

            logger.info(
                "tasks_extracted",
                meeting_id=meeting_id[:20] + "...",
                tasks_count=len(analysis.tasks),
                topics_count=len(analysis.main_topics),
            )

            return analysis

        except Exception as e:
            logger.error(
                "task_extraction_exception",
                meeting_id=meeting_id[:20] + "...",
                error=str(e),
                exc_info=True,
            )
            return None


# Global service instance
ollama_service = OllamaService()
