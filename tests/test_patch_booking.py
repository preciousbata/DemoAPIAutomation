"""Partial update tests for Restful-Booker PATCH /booking/{id} endpoint."""

from __future__ import annotations

import copy
import uuid
from collections.abc import Callable
from typing import Any

import pytest

from clients.booking_client import BookingClient
from config.settings import Settings
from factories.booking_factory import BookingFactory
from schemas.booking import Booking


@pytest.mark.smoke
def test_patch_booking_single_field_smoke(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH updates a single field and persists via GET."""
    created = booking_factory.create()
    new_firstname = f"Patched-{uuid.uuid4().hex[:8]}"

    response = booking_client.partial_update_booking(
        created.booking_id,
        {"firstname": new_firstname},
        token=auth_token,
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected_dict = copy.deepcopy(created.payload)
    expected_dict["firstname"] = new_firstname
    expected = Booking.model_validate(expected_dict)
    assert Booking.model_validate(response.json()) == expected

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == expected


@pytest.mark.regression
@pytest.mark.parametrize(
    ("field_name", "new_value"),
    [
        ("lastname", f"PatchedLast-{uuid.uuid4().hex[:8]}"),
        ("totalprice", 777),
        ("depositpaid", False),
        ("additionalneeds", "Early Check-in"),
    ],
    ids=["lastname", "totalprice", "depositpaid", "additionalneeds"],
)
def test_patch_booking_single_fields_preserve_remaining_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    field_name: str,
    new_value: Any,
) -> None:
    """Verify single-field PATCH updates only the target field and persists."""
    created = booking_factory.create()
    patch_payload = {field_name: new_value}

    response = booking_client.partial_update_booking(
        created.booking_id,
        patch_payload,
        token=auth_token,
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected_dict = copy.deepcopy(created.payload)
    expected_dict[field_name] = new_value
    expected = Booking.model_validate(expected_dict)
    assert Booking.model_validate(response.json()) == expected

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == expected


@pytest.mark.regression
def test_patch_booking_multiple_fields_and_nested_dates(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH updates multiple fields and nested bookingdates."""
    created = booking_factory.create()
    patch_payload = {
        "firstname": f"Multi-{uuid.uuid4().hex[:8]}",
        "totalprice": 510,
        "bookingdates": {
            "checkin": "2026-11-01",
            "checkout": "2026-11-10",
        },
    }

    response = booking_client.partial_update_booking(
        created.booking_id,
        patch_payload,
        token=auth_token,
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected_dict = copy.deepcopy(created.payload)
    expected_dict.update(patch_payload)
    expected = Booking.model_validate(expected_dict)
    assert Booking.model_validate(response.json()) == expected

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == expected


@pytest.mark.regression
def test_patch_booking_with_basic_auth(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    settings: Settings,
) -> None:
    """Verify PATCH /booking/{id} succeeds with HTTP Basic auth."""
    created = booking_factory.create()
    patch_payload = {"additionalneeds": "Vegan Breakfast"}

    response = booking_client.partial_update_booking(
        created.booking_id,
        patch_payload,
        basic_auth=(settings.username, settings.password),
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected_dict = copy.deepcopy(created.payload)
    expected_dict.update(patch_payload)
    expected = Booking.model_validate(expected_dict)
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
        "Upstream Restful-Booker bug: PATCH shallow-merges bookingdates, "
        "corrupting omitted checkout to '0NaN-aN-aN'"
    ),
    raises=AssertionError,
    strict=True,
)
def test_patch_booking_partial_nested_bookingdates(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH with partial bookingdates preserves omitted checkout."""
    created = booking_factory.create()
    new_checkin = "2026-12-01"
    original_checkout = created.payload["bookingdates"]["checkout"]

    response = booking_client.partial_update_booking(
        created.booking_id,
        {"bookingdates": {"checkin": new_checkin}},
        token=auth_token,
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    patch_body = response.json()

    get_response = booking_client.get_booking(created.booking_id)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    get_body = get_response.json()

    assert get_body["bookingdates"]["checkout"] == original_checkout
    expected_dict = copy.deepcopy(created.payload)
    expected_dict["bookingdates"]["checkin"] = new_checkin
    expected = Booking.model_validate(expected_dict)
    assert Booking.model_validate(patch_body) == expected
    assert Booking.model_validate(get_body) == expected


@pytest.mark.regression
def test_patch_booking_empty_payload_preserves_booking(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH with empty JSON {} preserves existing booking."""
    created = booking_factory.create()

    response = booking_client.partial_update_booking(
        created.booking_id,
        {},
        token=auth_token,
    )

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected = Booking.model_validate(created.payload)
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
        ("empty_token", lambda tok: {"token": ""}),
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
        (
            "malformed_base64",
            lambda tok: {
                "headers": {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": "Basic !!!not-base64!!!",
                }
            },
        ),
    ],
    ids=[
        "missing_auth",
        "empty_token",
        "invalid_token",
        "wrong_cookie_name",
        "wrong_auth_scheme",
        "invalid_basic_auth",
        "malformed_base64",
    ],
)
def test_patch_booking_negative_auth_returns_403_and_preserves_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    case_name: str,
    kwargs_builder: Callable[[str], dict[str, Any]],
) -> None:
    """Verify unauthorized PATCH returns 403 and preserves booking."""
    created = booking_factory.create()
    auth_kwargs = kwargs_builder(auth_token)

    response = booking_client.partial_update_booking(
        created.booking_id,
        {"firstname": "UnauthorizedEdit"},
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
def test_patch_booking_conflicting_auth_precedence(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    settings: Settings,
    case_name: str,
    kwargs_builder: Callable[[str, Settings], dict[str, Any]],
) -> None:
    """Verify PATCH authorizes when either Cookie token or Basic is valid."""
    created = booking_factory.create()
    new_firstname = f"Conflict-{uuid.uuid4().hex[:8]}"
    auth_kwargs = kwargs_builder(auth_token, settings)

    response = booking_client.partial_update_booking(
        created.booking_id,
        {"firstname": new_firstname},
        **auth_kwargs,
    )

    assert response.status_code == 200, (
        f"Conflict case '{case_name}' expected 200, "
        f"got {response.status_code}"
    )
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    expected_dict = copy.deepcopy(created.payload)
    expected_dict["firstname"] = new_firstname
    expected = Booking.model_validate(expected_dict)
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
        "Upstream Restful-Booker bug: PATCH returns 500 instead of 418 "
        "for unsupported Accept: text/html header"
    ),
    raises=AssertionError,
    strict=True,
)
def test_patch_booking_invalid_accept_header_returns_418(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH returns 418 I'm a Teapot for unsupported Accept header."""
    created = booking_factory.create()

    response = booking_client.partial_update_booking(
        created.booking_id,
        {"firstname": "Teapot"},
        token=auth_token,
        headers={
            "Content-Type": "application/json",
            "Accept": "text/html",
        },
    )

    assert response.status_code == 418
    assert response.headers.get("Content-Type", "").startswith("text/plain")


@pytest.mark.regression
def test_patch_booking_malformed_json_returns_400_and_preserves_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH returns 400 on malformed JSON and leaves data intact."""
    created = booking_factory.create()

    response = booking_client.partial_update_booking(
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
@pytest.mark.xfail(
    reason=(
        "Upstream Restful-Booker bug: PATCH accepts totalprice='abc' with "
        "200 and corrupts totalprice to null instead of returning 400"
    ),
    raises=AssertionError,
    strict=True,
)
def test_patch_booking_wrong_type_totalprice_returns_400_and_preserves_data(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH with totalprice='abc' returns 400 and preserves data."""
    created = booking_factory.create()

    response = booking_client.partial_update_booking(
        created.booking_id,
        {"totalprice": "abc"},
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
def test_patch_nonexistent_booking_returns_405(
    booking_client: BookingClient,
    auth_token: str,
    invalid_id: int | str,
) -> None:
    """Verify PATCH returns 405 Method Not Allowed for non-existent IDs."""
    response = booking_client.partial_update_booking(
        invalid_id,
        {"firstname": "Ghost"},
        token=auth_token,
    )

    assert response.status_code == 405
    assert response.headers.get("Content-Type", "").startswith("text/plain")


@pytest.mark.regression
def test_patch_deleted_booking_returns_405(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify PATCH returns 405 Method Not Allowed for a deleted ID."""
    created = booking_factory.create()
    del_resp = booking_client.delete_booking(
        created.booking_id, token=auth_token
    )
    assert del_resp.status_code == 201
    assert del_resp.headers.get("Content-Type", "").startswith("text/plain")

    response = booking_client.partial_update_booking(
        created.booking_id,
        {"firstname": "Deleted"},
        token=auth_token,
    )

    assert response.status_code == 405
    assert response.headers.get("Content-Type", "").startswith("text/plain")
