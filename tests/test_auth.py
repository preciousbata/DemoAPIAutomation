"""Authentication tests for Restful-Booker POST /auth endpoint."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from clients.auth_client import AuthClient
from config.settings import Settings
from schemas.auth import AuthErrorResponse, AuthSuccessResponse


@pytest.mark.smoke
def test_create_token_happy_path(
    auth_client: AuthClient, settings: Settings
) -> None:
    """Verify POST /auth returns 200 with a non-empty token."""
    response = auth_client.create_token(settings.username, settings.password)

    assert response.status_code == 200
    parsed = AuthSuccessResponse.model_validate(response.json())
    assert len(parsed.token) > 0


@pytest.mark.regression
@pytest.mark.parametrize(
    ("case_name", "payload_builder"),
    [
        (
            "wrong_username",
            lambda s: {"username": "wrong-user", "password": s.password},
        ),
        (
            "wrong_password",
            lambda s: {"username": s.username, "password": "wrong-password"},
        ),
        (
            "both_invalid",
            lambda s: {"username": "wrong-user", "password": "wrong-password"},
        ),
        (
            "missing_username",
            lambda s: {"password": s.password},
        ),
        (
            "missing_password",
            lambda s: {"username": s.username},
        ),
        (
            "empty_payload",
            lambda s: {},
        ),
        (
            "empty_strings",
            lambda s: {"username": "", "password": ""},
        ),
        (
            "non_string_types",
            lambda s: {"username": 12345, "password": 67890},
        ),
    ],
    ids=[
        "wrong_username",
        "wrong_password",
        "both_invalid",
        "missing_username",
        "missing_password",
        "empty_payload",
        "empty_strings",
        "non_string_types",
    ],
)
def test_create_token_bad_credentials(
    auth_client: AuthClient,
    settings: Settings,
    case_name: str,
    payload_builder: Callable[[Settings], dict[str, Any]],
) -> None:
    """Verify invalid credentials return 200 with Bad credentials."""
    payload = payload_builder(settings)
    response = auth_client.create_token_raw(json_body=payload)

    assert response.status_code == 200, (
        f"Case '{case_name}' failed: {response.text}"
    )
    parsed = AuthErrorResponse.model_validate(response.json())
    assert parsed.reason == "Bad credentials"


@pytest.mark.regression
def test_create_token_malformed_json(auth_client: AuthClient) -> None:
    """Verify malformed JSON body on POST /auth returns 400 Bad Request."""
    response = auth_client.create_token_raw(
        data='{"username": "testuser",',
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )

    assert response.status_code == 400
