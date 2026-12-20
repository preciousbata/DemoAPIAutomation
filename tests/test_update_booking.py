"""Full update tests for Restful-Booker PUT /booking/{id} endpoint."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from clients.booking_client import BookingClient
from config.settings import Settings
from factories.booking_factory import BookingFactory, build_booking_payload
from schemas.booking import Booking


@pytest.mark.smoke
def test_update_booking_with_cookie_token(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PUT with Cookie token returns 200 and persists changes."""
    created = booking_factory.create()
    updated_payload = build_booking_payload(
        totalprice=350,
        depositpaid=False,
        checkin="2026-09-01",
        checkout="2026-09-10",
        additionalneeds="Airport Shuttle",
    )

    response = booking_client.update_booking(
        created.booking_id,
        updated_payload,
        token=auth_token,
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected = Booking.model_validate(updated_payload)
    assert Booking.model_validate(response.json()) == expected

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == expected


@pytest.mark.regression
def test_update_booking_with_basic_auth(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    settings: Settings,
) -> None:
    """Verify PUT with HTTP Basic auth returns 200 and persists changes."""
    created = booking_factory.create()
    updated_payload = build_booking_payload(
        totalprice=420,
        depositpaid=True,
        checkin="2026-10-01",
        checkout="2026-10-07",
        additionalneeds="Late Checkout",
    )

    response = booking_client.update_booking(
        created.booking_id,
        updated_payload,
        basic_auth=(settings.username, settings.password),
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected = Booking.model_validate(updated_payload)
    assert Booking.model_validate(response.json()) == expected

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == expected


@pytest.mark.regression
@pytest.mark.xfail(
    reason=(
        "Upstream Restful-Booker bug: PUT retains prior additionalneeds "
        "when omitted instead of full replacement"
    ),
    raises=AssertionError,
    strict=True,
)
def test_update_booking_omitting_optional_additionalneeds(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PUT omitting optional additionalneeds replaces it with None."""
    created = booking_factory.create(additionalneeds="Breakfast")
    updated_payload = build_booking_payload(
        totalprice=430,
        depositpaid=False,
        checkin="2026-10-10",
        checkout="2026-10-14",
        additionalneeds=None,
    )

    response = booking_client.update_booking(
        created.booking_id,
        updated_payload,
        token=auth_token,
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected = Booking.model_validate(updated_payload)
    assert Booking.model_validate(response.json()) == expected

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == expected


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
                    "Accept": "application/json",
                    "Cookie": f"auth={tok}",
                }
            },
        ),
        (
            "wrong_auth_scheme",
            lambda tok: {
                "headers": {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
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
def test_update_booking_negative_auth_returns_403_and_preserves_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    case_name: str,
    kwargs_builder: Callable[[str], dict[str, Any]],
) -> None:
    """Verify unauthorized PUT returns 403 and leaves resource untouched."""
    created = booking_factory.create()
    new_payload = build_booking_payload(totalprice=999)

    auth_kwargs = kwargs_builder(auth_token)
    response = booking_client.update_booking(
        created.booking_id,
        new_payload,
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
def test_update_booking_conflicting_auth_precedence(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    settings: Settings,
    case_name: str,
    kwargs_builder: Callable[[str, Settings], dict[str, Any]],
) -> None:
    """Verify PUT authorizes when either Cookie token or Basic is valid."""
    created = booking_factory.create()
    new_payload = build_booking_payload(totalprice=888)
    auth_kwargs = kwargs_builder(auth_token, settings)

    response = booking_client.update_booking(
        created.booking_id,
        new_payload,
        **auth_kwargs,
    )

    assert response.status_code == 200, (
        f"Conflict case '{case_name}' expected 200, "
        f"got {response.status_code}"
    )
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected = Booking.model_validate(new_payload)
    assert Booking.model_validate(response.json()) == expected

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == expected


@pytest.mark.regression
@pytest.mark.parametrize(
    "missing_path",
    [
        ("firstname",),
        ("lastname",),
        ("totalprice",),
        ("depositpaid",),
        ("bookingdates",),
        ("bookingdates", "checkin"),
        ("bookingdates", "checkout"),
        (),
    ],
    ids=[
        "missing_firstname",
        "missing_lastname",
        "missing_totalprice",
        "missing_depositpaid",
        "missing_bookingdates",
        "missing_checkin",
        "missing_checkout",
        "empty_payload",
    ],
)
def test_update_booking_missing_fields_returns_400_and_preserves_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    missing_path: tuple[str, ...],
) -> None:
    """Verify PUT returns 400 when required fields are omitted."""
    created = booking_factory.create()
    if not missing_path:
        invalid_payload: dict[str, Any] = {}
    else:
        invalid_payload = copy.deepcopy(build_booking_payload())
        target = invalid_payload
        for key in missing_path[:-1]:
            target = target[key]
        del target[missing_path[-1]]

    response = booking_client.update_booking(
        created.booking_id,
        invalid_payload,
        token=auth_token,
    )

    assert response.status_code == 400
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
def test_update_booking_malformed_json_returns_400_and_preserves_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PUT returns 400 for malformed JSON without modifying data."""
    created = booking_factory.create()

    response = booking_client.update_booking(
        created.booking_id,
        data='{"firstname": "Broken",',
        token=auth_token,
    )

    assert response.status_code == 400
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
    "invalid_id",
    [999999999, 0, -1, "abc"],
    ids=["nonexistent_positive", "zero", "negative", "non_numeric"],
)
def test_update_nonexistent_booking_returns_405(
    booking_client: BookingClient,
    auth_token: str,
    invalid_id: int | str,
) -> None:
    """Verify PUT returns 405 Method Not Allowed for non-existent IDs."""
    response = booking_client.update_booking(
        invalid_id,
        build_booking_payload(),
        token=auth_token,
    )

    assert response.status_code == 405
    assert response.headers.get("Content-Type", "").startswith("text/plain")


@pytest.mark.regression
def test_update_deleted_booking_returns_405(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PUT returns 405 Method Not Allowed for a deleted ID."""
    created = booking_factory.create()
    del_resp = booking_client.delete_booking(
        created.booking_id, token=auth_token
    )
    assert del_resp.status_code == 201
    assert del_resp.headers.get("Content-Type", "").startswith("text/plain")

    response = booking_client.update_booking(
        created.booking_id,
        build_booking_payload(),
        token=auth_token,
    )

    assert response.status_code == 405
    assert response.headers.get("Content-Type", "").startswith("text/plain")
