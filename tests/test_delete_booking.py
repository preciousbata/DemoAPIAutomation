"""Delete booking tests for Restful-Booker DELETE /booking/{id} endpoint."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from clients.booking_client import BookingClient
from config.settings import Settings
from factories.booking_factory import BookingFactory
from schemas.booking import Booking


@pytest.mark.smoke
def test_delete_booking_with_cookie_token(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify DELETE with Cookie token returns 201 and removes resource."""
    created = booking_factory.create()

    response = booking_client.delete_booking(
        created.booking_id,
        token=auth_token,
    )

    assert response.status_code == 201
    assert response.headers.get("Content-Type", "").startswith("text/plain")

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 404
    assert get_response.headers.get("Content-Type", "").startswith(
        "text/plain"
    )


@pytest.mark.regression
def test_delete_booking_with_basic_auth(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    settings: Settings,
) -> None:
    """Verify DELETE with Basic auth returns 201 and removes resource."""
    created = booking_factory.create()

    response = booking_client.delete_booking(
        created.booking_id,
        basic_auth=(settings.username, settings.password),
    )

    assert response.status_code == 201
    assert response.headers.get("Content-Type", "").startswith("text/plain")

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 404
    assert get_response.headers.get("Content-Type", "").startswith(
        "text/plain"
    )


@pytest.mark.regression
@pytest.mark.parametrize(
    ("case_name", "kwargs_builder"),
    [
        ("missing_auth", lambda tok: {}),
        ("invalid_token", lambda tok: {"token": "invalid-token-12345"}),
        (
            "wrong_cookie_name",
            lambda tok: {
                "headers": {
                    "Content-Type": "application/json",
                    "Cookie": f"auth={tok}",
                }
            },
        ),
        (
            "wrong_auth_scheme",
            lambda tok: {
                "headers": {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {tok}",
                }
            },
        ),
        (
            "invalid_basic_auth",
            lambda tok: {"basic_auth": ("wrong-user", "wrong-password")},
        ),
    ],
    ids=[
        "missing_auth",
        "invalid_token",
        "wrong_cookie_name",
        "wrong_auth_scheme",
        "invalid_basic_auth",
    ],
)
def test_delete_booking_negative_auth_returns_403_and_preserves_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    case_name: str,
    kwargs_builder: Callable[[str], dict[str, Any]],
) -> None:
    """Verify unauthorized DELETE returns 403 and preserves booking."""
    created = booking_factory.create()
    auth_kwargs = kwargs_builder(auth_token)

    response = booking_client.delete_booking(
        created.booking_id,
        **auth_kwargs,
    )

    assert response.status_code == 403, (
        f"Auth case '{case_name}' expected 403, got {response.status_code}"
    )
    assert response.headers.get("Content-Type", "").startswith("text/plain")

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert (
        Booking.model_validate(get_response.json())
        == Booking.model_validate(created.payload)
    )


@pytest.mark.regression
@pytest.mark.parametrize(
    ("case_name", "kwargs_builder"),
    [
        (
            "valid_token_with_invalid_basic",
            lambda tok, s: {
                "token": tok,
                "basic_auth": ("wrong-user", "wrong-password"),
            },
        ),
        (
            "invalid_token_with_valid_basic",
            lambda tok, s: {
                "token": "invalid-token-12345",
                "basic_auth": (s.username, s.password),
            },
        ),
    ],
    ids=[
        "valid_token_with_invalid_basic",
        "invalid_token_with_valid_basic",
    ],
)
def test_delete_booking_conflicting_auth_precedence(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    settings: Settings,
    case_name: str,
    kwargs_builder: Callable[[str, Settings], dict[str, Any]],
) -> None:
    """Verify DELETE authorizes when either Cookie token or Basic is valid."""
    created = booking_factory.create()
    auth_kwargs = kwargs_builder(auth_token, settings)

    response = booking_client.delete_booking(
        created.booking_id,
        **auth_kwargs,
    )

    assert response.status_code == 201, (
        f"Conflict case '{case_name}' expected 201, "
        f"got {response.status_code}"
    )
    assert response.headers.get("Content-Type", "").startswith("text/plain")

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 404
    assert get_response.headers.get("Content-Type", "").startswith(
        "text/plain"
    )


@pytest.mark.regression
def test_delete_nonexistent_booking_returns_405(
    booking_client: BookingClient,
    auth_token: str,
) -> None:
    """Verify DELETE returns 405 Method Not Allowed for non-existent ID."""
    response = booking_client.delete_booking(999999999, token=auth_token)

    assert response.status_code == 405
    assert response.headers.get("Content-Type", "").startswith("text/plain")


@pytest.mark.regression
def test_delete_already_deleted_booking_returns_405(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify re-deleting a deleted booking returns 405 Method Not Allowed."""
    created = booking_factory.create()

    first_delete = booking_client.delete_booking(
        created.booking_id, token=auth_token
    )
    assert first_delete.status_code == 201
    assert first_delete.headers.get("Content-Type", "").startswith(
        "text/plain"
    )

    second_delete = booking_client.delete_booking(
        created.booking_id, token=auth_token
    )
    assert second_delete.status_code == 405
    assert second_delete.headers.get("Content-Type", "").startswith(
        "text/plain"
    )
