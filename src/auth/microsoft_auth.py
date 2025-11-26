"""Microsoft authentication using MSAL (Microsoft Authentication Library)."""

import time
from typing import Optional

from msal import ConfidentialClientApplication

from src.config import settings
from src.utils.logger import logger


class MicrosoftAuthClient:
    """Client for Microsoft OAuth 2.0 authentication using Client Credentials Flow."""

    def __init__(self):
        """Initialize the authentication client."""
        self.tenant_id = settings.AZURE_TENANT_ID
        self.client_id = settings.AZURE_CLIENT_ID
        self.client_secret = settings.AZURE_CLIENT_SECRET
        self.scopes = settings.graph_scopes

        # Authority URL for Azure AD
        self.authority = f"https://login.microsoftonline.com/{self.tenant_id}"

        # Initialize MSAL client
        self.app = ConfidentialClientApplication(
            client_id=self.client_id,
            client_credential=self.client_secret,
            authority=self.authority,
        )

        # Token cache
        self._cached_token: Optional[dict] = None
        self._token_expires_at: float = 0

        logger.info(
            "microsoft_auth_initialized",
            tenant_id=self.tenant_id[:8] + "...",
            client_id=self.client_id[:8] + "...",
        )

    def get_access_token(self, force_refresh: bool = False) -> str:
        """Get a valid access token, using cache when possible.

        Args:
            force_refresh: Force token refresh even if cached token is valid

        Returns:
            Valid access token string

        Raises:
            Exception: If authentication fails
        """
        # Check if we have a valid cached token
        if not force_refresh and self._is_token_valid():
            logger.debug("using_cached_token")
            return self._cached_token["access_token"]

        # Get new token
        logger.info("acquiring_new_token")
        try:
            result = self.app.acquire_token_for_client(scopes=self.scopes)

            if "access_token" in result:
                self._cached_token = result
                # Set expiration time (usually 3600 seconds, refresh 5 minutes early)
                expires_in = result.get("expires_in", 3600)
                self._token_expires_at = time.time() + expires_in - 300

                logger.info(
                    "token_acquired_successfully",
                    expires_in_seconds=expires_in,
                )
                return result["access_token"]
            else:
                error = result.get("error", "unknown_error")
                error_description = result.get("error_description", "No description")
                logger.error(
                    "token_acquisition_failed",
                    error=error,
                    error_description=error_description,
                )
                raise Exception(f"Authentication failed: {error} - {error_description}")

        except Exception as e:
            logger.error("authentication_exception", error=str(e), exc_info=True)
            raise

    def _is_token_valid(self) -> bool:
        """Check if cached token is still valid.

        Returns:
            True if token is valid, False otherwise
        """
        if not self._cached_token:
            return False

        # Check if token has expired
        if time.time() >= self._token_expires_at:
            logger.debug("cached_token_expired")
            return False

        return True

    def refresh_token_if_needed(self) -> Optional[str]:
        """Refresh token if it's close to expiration.

        Returns:
            New token if refreshed, None if current token is still valid
        """
        # Refresh if token expires in less than 10 minutes
        if time.time() >= self._token_expires_at - 600:
            logger.info("refreshing_token_proactively")
            return self.get_access_token(force_refresh=True)

        return None

    def get_auth_header(self) -> dict[str, str]:
        """Get authorization header for API requests.

        Returns:
            Dictionary with Authorization header
        """
        token = self.get_access_token()
        return {"Authorization": f"Bearer {token}"}


# Global auth client instance
auth_client = MicrosoftAuthClient()
