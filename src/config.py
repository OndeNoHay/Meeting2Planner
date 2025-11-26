"""Application configuration using pydantic-settings."""

from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Microsoft Azure AD / Entra ID
    AZURE_TENANT_ID: str = Field(..., description="Azure AD Tenant ID")
    AZURE_CLIENT_ID: str = Field(..., description="Azure AD Client ID")
    AZURE_CLIENT_SECRET: str = Field(..., description="Azure AD Client Secret")
    AZURE_CLIENT_CERTIFICATE_PATH: Optional[str] = Field(
        None, description="Path to client certificate (alternative to secret)"
    )

    # Microsoft Graph API
    GRAPH_API_BASE_URL: str = Field(
        "https://graph.microsoft.com/v1.0",
        description="Microsoft Graph API base URL"
    )
    GRAPH_API_BETA_URL: str = Field(
        "https://graph.microsoft.com/beta",
        description="Microsoft Graph API beta URL"
    )

    # Users and Resources to Monitor
    MONITORED_USER_IDS: str = Field(
        ...,
        description="Comma-separated list of user IDs to monitor"
    )
    PLANNER_PLAN_ID: str = Field(..., description="Microsoft Planner plan ID")
    PLANNER_DEFAULT_BUCKET_ID: str = Field(
        ...,
        description="Default bucket ID for new tasks"
    )
    PLANNER_GROUP_ID: str = Field(
        ...,
        description="M365 Group ID associated with the plan"
    )

    # Ollama - Local LLM
    OLLAMA_BASE_URL: str = Field(
        "http://localhost:11434",
        description="Ollama server base URL"
    )
    OLLAMA_MODEL: str = Field(
        "llama3.1:8b",
        description="Ollama model to use"
    )
    OLLAMA_TIMEOUT: int = Field(
        120,
        description="Timeout for Ollama requests in seconds"
    )
    OLLAMA_TEMPERATURE: float = Field(
        0.3,
        description="Temperature for LLM generation (0.0-1.0)"
    )

    # Service Configuration
    POLLING_INTERVAL_SECONDS: int = Field(
        300,
        description="Polling interval in seconds"
    )
    API_PORT: int = Field(8000, description="FastAPI server port")
    LOG_LEVEL: str = Field("INFO", description="Logging level")
    DATA_PATH: str = Field("/app/data", description="Path for persistent data")

    # Optional Configuration
    TIMEZONE: str = Field("Europe/Madrid", description="Timezone for dates")
    PRIMARY_LANGUAGE: str = Field(
        "es",
        description="Primary language of meetings"
    )
    MAX_MEETINGS_PER_CYCLE: int = Field(
        10,
        description="Maximum meetings to process per polling cycle"
    )

    @property
    def monitored_user_ids_list(self) -> List[str]:
        """Get monitored user IDs as a list."""
        return [uid.strip() for uid in self.MONITORED_USER_IDS.split(",") if uid.strip()]

    @property
    def graph_scopes(self) -> List[str]:
        """Get required Microsoft Graph API scopes."""
        return ["https://graph.microsoft.com/.default"]


# Global settings instance
settings = Settings()
