"""Read and filter tests for GET /booking and GET /booking/{id}."""

from __future__ import annotations

import uuid

import pytest

from clients.booking_client import BookingClient
from factories.booking_factory import BookingFactory
from schemas.booking import Booking, BookingIdItem


@pytest.mark.smoke
def test_get_booking_ids_bounded_schema(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
) -> None:
    """Verify GET /booking returns 200 and non-empty BookingIdItem objects."""
    created = booking_factory.create()
    response = booking_client.get_booking_ids()

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) >= 1
    for item in body[:20]:
        BookingIdItem.model_validate(item)
    assert any(item["bookingid"] == created.booking_id for item in body)


@pytest.mark.regression
@pytest.mark.parametrize(
    "filter_keys",
    [
        ("firstname",),
        ("lastname",),
        ("firstname", "lastname"),
    ],
    ids=["by_firstname", "by_lastname", "by_firstname_and_lastname"],
)
def test_filter_bookings_by_unique_name(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    filter_keys: tuple[str, ...],
) -> None:
    """Verify UUID-suffixed firstname/lastname filters yield exact match."""
    created = booking_factory.create()
    params = {key: created.payload[key] for key in filter_keys}

    response = booking_client.get_booking_ids(params=params)

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    parsed_items = [BookingIdItem.model_validate(item) for item in body]
    returned_ids = [item.bookingid for item in parsed_items]
    assert returned_ids == [created.booking_id]


@pytest.mark.regression
def test_filter_bookings_by_nonexistent_name_returns_empty(
    booking_client: BookingClient,
) -> None:
    """Verify filtering by a non-existent UUID firstname returns empty list."""
    response = booking_client.get_booking_ids(
        params={"firstname": f"Missing-{uuid.uuid4().hex}"}
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.regression
@pytest.mark.parametrize(
    "params",
    [
        {"checkin": "2026-07-09"},
        {"checkout": "2026-07-15"},
        {"checkin": "2026-07-09", "checkout": "2026-07-15"},
    ],
    ids=["checkin_only", "checkout_only", "checkin_and_checkout"],
)
def test_filter_bookings_by_dates_membership(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    params: dict[str, str],
) -> None:
    """Verify date filters include created booking ID (xdist-safe)."""
    created = booking_factory.create(
        checkin="2026-07-10",
        checkout="2026-07-15",
    )

    response = booking_client.get_booking_ids(params=params)

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    for item in body[:20]:
        BookingIdItem.model_validate(item)
    returned_ids = [item["bookingid"] for item in body]
    assert created.booking_id in returned_ids


@pytest.mark.smoke
def test_get_booking_by_id_happy_path(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
) -> None:
    """Verify GET /booking/{id} returns 200 and matches created payload."""
    created = booking_factory.create()

    response = booking_client.get_booking(created.booking_id)

    assert response.status_code == 200
    fetched = Booking.model_validate(response.json())
    expected = Booking.model_validate(created.payload)
    assert fetched == expected


@pytest.mark.regression
@pytest.mark.parametrize(
    "invalid_id",
    [999999999, -1, 0, "nonexistent-id"],
    ids=["nonexistent_positive", "negative", "zero", "non_numeric"],
)
def test_get_booking_invalid_ids_return_404(
    booking_client: BookingClient,
    invalid_id: int | str,
) -> None:
    """Verify GET /booking/{id} returns 404 for invalid or missing IDs."""
    response = booking_client.get_booking(invalid_id)

    assert response.status_code == 404


@pytest.mark.regression
def test_get_deleted_booking_returns_404(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
) -> None:
    """Verify GET /booking/{id} returns 404 after booking is deleted."""
    created = booking_factory.create()
    delete_resp = booking_client.delete_booking(
        created.booking_id, token=auth_token
    )
    assert delete_resp.status_code == 201

    get_resp = booking_client.get_booking(created.booking_id)
    assert get_resp.status_code == 404


@pytest.mark.regression
@pytest.mark.parametrize(
    "accept_header",
    ["text/plain", "application/invalid"],
    ids=["text_plain", "application_invalid"],
)
def test_get_booking_invalid_accept_header_returns_418(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    accept_header: str,
) -> None:
    """Verify GET /booking/{id} returns 418 for unsupported Accept headers."""
    created = booking_factory.create()

    response = booking_client.get_booking(
        created.booking_id,
        headers={"Accept": accept_header},
    )

    assert response.status_code == 418
