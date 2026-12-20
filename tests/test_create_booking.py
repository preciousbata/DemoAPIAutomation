"""Create booking tests for Restful-Booker POST /booking endpoint."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest
from pydantic import ValidationError

from clients.booking_client import BookingClient
from factories.booking_factory import BookingFactory, build_booking_payload
from schemas.booking import Booking, BookingDates, CreateBookingResponse


def _track_if_created(
    booking_factory: BookingFactory, response_json: Any
) -> None:
    """Track a bookingid if a negative test unexpectedly created one."""
    if isinstance(response_json, dict) and isinstance(
        response_json.get("bookingid"), int
    ):
        booking_factory.track(response_json["bookingid"])


@pytest.mark.smoke
@pytest.mark.parametrize(
    "additionalneeds",
    ["Late Checkout", None],
    ids=["with_additionalneeds", "without_additionalneeds"],
)
def test_create_booking_happy_path_and_persisted(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    additionalneeds: str | None,
) -> None:
    """Verify POST /booking creates a booking and persists it via GET."""
    payload = build_booking_payload(additionalneeds=additionalneeds)

    response = booking_client.create_booking(payload)

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    parsed = CreateBookingResponse.model_validate(response.json())
    booking_factory.track(parsed.bookingid)

    expected_booking = Booking.model_validate(payload)
    assert parsed.booking == expected_booking

    get_response = booking_client.get_booking(parsed.bookingid)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    persisted = Booking.model_validate(get_response.json())
    assert persisted == expected_booking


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
def test_create_booking_missing_required_fields_returns_500(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    missing_path: tuple[str, ...],
) -> None:
    """Verify POST /booking returns 500 when required fields are omitted."""
    if not missing_path:
        payload: dict[str, Any] = {}
    else:
        payload = copy.deepcopy(build_booking_payload())
        target = payload
        for key in missing_path[:-1]:
            target = target[key]
        del target[missing_path[-1]]

    response = booking_client.create_booking(payload)
    try:
        _track_if_created(booking_factory, response.json())
    except ValueError:
        pass

    assert response.status_code == 500
    assert response.headers.get("Content-Type", "").startswith("text/plain")


@pytest.mark.regression
def test_create_booking_malformed_json_returns_400(
    booking_client: BookingClient,
) -> None:
    """Verify POST /booking returns 400 Bad Request for malformed JSON."""
    response = booking_client.create_booking(
        data='{"firstname": "Broken",',
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )

    assert response.status_code == 400
    assert response.headers.get("Content-Type", "").startswith("text/plain")


@pytest.mark.regression
def test_create_booking_missing_content_type_returns_500(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
) -> None:
    """Verify POST /booking fails with 500 when Content-Type is omitted."""
    payload = build_booking_payload()
    response = booking_client.create_booking(
        data=json.dumps(payload),
        headers={"Accept": "application/json"},
    )
    try:
        _track_if_created(booking_factory, response.json())
    except ValueError:
        pass

    assert response.status_code == 500
    assert response.headers.get("Content-Type", "").startswith("text/plain")


@pytest.mark.regression
@pytest.mark.parametrize(
    ("case_name", "overrides"),
    [
        ("zero_totalprice", {"totalprice": 0}),
        ("negative_totalprice", {"totalprice": -100}),
        (
            "same_day_dates",
            {"checkin": "2026-08-01", "checkout": "2026-08-01"},
        ),
        ("extra_fields_ignored", {"extra_fields": {"unexpected": "ignored"}}),
    ],
    ids=[
        "zero_totalprice",
        "negative_totalprice",
        "same_day_dates",
        "extra_fields_ignored",
    ],
)
def test_create_booking_boundary_values_valid_schema(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    case_name: str,
    overrides: dict[str, Any],
) -> None:
    """Verify accepted boundary inputs validate against strict Booking."""
    payload = build_booking_payload(**overrides)

    response = booking_client.create_booking(payload)

    assert response.status_code == 200, (
        f"Boundary case '{case_name}' failed: {response.text}"
    )
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    parsed = CreateBookingResponse.model_validate(response.json())
    booking_factory.track(parsed.bookingid)

    extra_keys = set(overrides.get("extra_fields", {}))
    expected_clean = {
        k: v for k, v in payload.items() if k not in extra_keys
    }

    assert parsed.booking == Booking.model_validate(expected_clean)

    get_response = booking_client.get_booking(parsed.bookingid)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == parsed.booking


@pytest.mark.regression
def test_create_booking_float_totalprice_boundary(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
) -> None:
    """Verify float totalprice is coerced via parseInt to int 123."""
    payload = build_booking_payload(totalprice=123.45)

    response = booking_client.create_booking(payload)

    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    body = response.json()
    _track_if_created(booking_factory, body)

    returned_price = body["booking"]["totalprice"]
    assert type(returned_price) is int
    assert returned_price == 123
    parsed = CreateBookingResponse.model_validate(body)

    get_response = booking_client.get_booking(parsed.bookingid)
    assert get_response.status_code == 200
    assert get_response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    assert Booking.model_validate(get_response.json()) == parsed.booking


@pytest.mark.regression
@pytest.mark.parametrize(
    ("bad_checkin", "bad_checkout"),
    [
        ("not-a-date", "2026-08-05"),
        ("2026-13-45", "2026-08-05"),
    ],
    ids=["non_date_string", "out_of_range_calendar_date"],
)
def test_create_booking_invalid_date_strings_quirk(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    bad_checkin: str,
    bad_checkout: str,
) -> None:
    """Verify 0NaN-aN-aN date quirk via raw payload with strict schema."""
    payload = build_booking_payload(checkin=bad_checkin, checkout=bad_checkout)

    response = booking_client.create_booking(payload)

    # Restful-Booker coerces invalid dates to "0NaN-aN-aN" and returns 200;
    # assert status and Content-Type first, then verify raw quirk cleanly.
    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith(
        "application/json"
    )
    body = response.json()
    _track_if_created(booking_factory, body)

    assert isinstance(body.get("bookingid"), int)
    returned_dates = body["booking"]["bookingdates"]
    assert returned_dates["checkin"] == "0NaN-aN-aN"
    assert returned_dates["checkout"] == bad_checkout

    with pytest.raises(ValidationError):
        BookingDates.model_validate(returned_dates)
