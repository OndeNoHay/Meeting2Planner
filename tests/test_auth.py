"""Tests for Microsoft authentication."""

import pytest
from unittest.mock import Mock, patch
import time

from src.auth.microsoft_auth import MicrosoftAuthClient


@pytest.fixture
def auth_client():
    """Create MicrosoftAuthClient instance."""
    with patch.dict('os.environ', {
        'AZURE_TENANT_ID': 'test-tenant-id',
        'AZURE_CLIENT_ID': 'test-client-id',
        'AZURE_CLIENT_SECRET': 'test-client-secret'
    }):
        return MicrosoftAuthClient()


def test_auth_client_initialization(auth_client):
    """Test authentication client initialization."""
    assert auth_client.tenant_id == 'test-tenant-id'
    assert auth_client.client_id == 'test-client-id'
    assert auth_client.client_secret == 'test-client-secret'
    assert auth_client.authority == 'https://login.microsoftonline.com/test-tenant-id'


def test_get_access_token_success(auth_client):
    """Test successful token acquisition."""
    mock_result = {
        'access_token': 'test-access-token',
        'expires_in': 3600
    }

    with patch.object(auth_client.app, 'acquire_token_for_client', return_value=mock_result):
        token = auth_client.get_access_token()

        assert token == 'test-access-token'
        assert auth_client._cached_token == mock_result


def test_get_access_token_from_cache(auth_client):
    """Test getting token from cache."""
    # Set up cached token
    auth_client._cached_token = {'access_token': 'cached-token'}
    auth_client._token_expires_at = time.time() + 1000

    token = auth_client.get_access_token()

    assert token == 'cached-token'


def test_get_access_token_cache_expired(auth_client):
    """Test token refresh when cache expired."""
    # Set up expired token
    auth_client._cached_token = {'access_token': 'old-token'}
    auth_client._token_expires_at = time.time() - 100

    mock_result = {
        'access_token': 'new-token',
        'expires_in': 3600
    }

    with patch.object(auth_client.app, 'acquire_token_for_client', return_value=mock_result):
        token = auth_client.get_access_token()

        assert token == 'new-token'


def test_get_access_token_failure(auth_client):
    """Test token acquisition failure."""
    mock_result = {
        'error': 'invalid_client',
        'error_description': 'Invalid client credentials'
    }

    with patch.object(auth_client.app, 'acquire_token_for_client', return_value=mock_result):
        with pytest.raises(Exception) as exc_info:
            auth_client.get_access_token()

        assert 'Authentication failed' in str(exc_info.value)


def test_is_token_valid(auth_client):
    """Test token validity check."""
    # No token
    assert auth_client._is_token_valid() is False

    # Valid token
    auth_client._cached_token = {'access_token': 'token'}
    auth_client._token_expires_at = time.time() + 1000
    assert auth_client._is_token_valid() is True

    # Expired token
    auth_client._token_expires_at = time.time() - 100
    assert auth_client._is_token_valid() is False


def test_refresh_token_if_needed(auth_client):
    """Test proactive token refresh."""
    # Token expires soon (within 10 minutes)
    auth_client._cached_token = {'access_token': 'old-token'}
    auth_client._token_expires_at = time.time() + 300  # 5 minutes

    mock_result = {
        'access_token': 'refreshed-token',
        'expires_in': 3600
    }

    with patch.object(auth_client.app, 'acquire_token_for_client', return_value=mock_result):
        token = auth_client.refresh_token_if_needed()

        assert token == 'refreshed-token'


def test_refresh_token_not_needed(auth_client):
    """Test that refresh is skipped when not needed."""
    # Token expires in 30 minutes
    auth_client._cached_token = {'access_token': 'current-token'}
    auth_client._token_expires_at = time.time() + 1800

    result = auth_client.refresh_token_if_needed()

    assert result is None


def test_get_auth_header(auth_client):
    """Test authorization header generation."""
    mock_result = {
        'access_token': 'test-token',
        'expires_in': 3600
    }

    with patch.object(auth_client.app, 'acquire_token_for_client', return_value=mock_result):
        header = auth_client.get_auth_header()

        assert 'Authorization' in header
        assert header['Authorization'] == 'Bearer test-token'


def test_force_refresh(auth_client):
    """Test forcing token refresh."""
    # Set up cached token
    auth_client._cached_token = {'access_token': 'old-token'}
    auth_client._token_expires_at = time.time() + 1000

    mock_result = {
        'access_token': 'new-token',
        'expires_in': 3600
    }

    with patch.object(auth_client.app, 'acquire_token_for_client', return_value=mock_result):
        token = auth_client.get_access_token(force_refresh=True)

        assert token == 'new-token'
        assert auth_client._cached_token['access_token'] == 'new-token'
