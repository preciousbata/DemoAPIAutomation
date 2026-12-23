"""End-to-end CRUD lifecycle test for Restful-Booker /booking endpoints."""

from __future__ import annotations

import copy

import pytest

from clients.booking_client import BookingClient
from config.settings import Settings
from factories.booking_factory import BookingFactory, build_booking_payload
from schemas.booking import Booking, CreateBookingResponse


@pytest.mark.smoke
def test_full_booking_crud_lifecycle(
    booking_client: BookingClient,
    booking_factory: BookingFactory,
    auth_token: str,
    settings: Settings,
) -> None:
    """Verify full lifecycle: POST -> GET -> PUT -> PATCH -> DELETE -> GET."""
    # 1. Create
    initial_payload = build_booking_payload(
        totalprice=200,
        depositpaid=True,
        checkin="2026-06-10",
        checkout="2026-06-15",
        additionalneeds="Breakfast",
    )
    create_resp = booking_client.create_booking(initial_payload)
    assert create_resp.status_code == 200
    created = CreateBookingResponse.model_validate(create_resp.json())
    booking_id = booking_factory.track(created.bookingid)
    assert created.booking == Booking.model_validate(initial_payload)

    # 2. Read created booking
    get_after_create = booking_client.get_booking(booking_id)
    assert get_after_create.status_code == 200
    assert Booking.model_validate(get_after_create.json()) == created.booking

    # 3. Full update (PUT via Cookie token)
    put_payload = build_booking_payload(
        totalprice=450,
        depositpaid=False,
        checkin="2026-07-01",
        checkout="2026-07-08",
        additionalneeds="Dinner",
    )
    put_resp = booking_client.update_booking(
        booking_id, put_payload, token=auth_token
    )
    assert put_resp.status_code == 200
    expected_after_put = Booking.model_validate(put_payload)
    assert Booking.model_validate(put_resp.json()) == expected_after_put

    get_after_put = booking_client.get_booking(booking_id)
    assert get_after_put.status_code == 200
    assert Booking.model_validate(get_after_put.json()) == expected_after_put

    # 4. Partial update (PATCH via Basic auth)
    patch_payload = {
        "totalprice": 475,
        "additionalneeds": "Dinner and Spa",
    }
    patch_resp = booking_client.partial_update_booking(
        booking_id,
        patch_payload,
        basic_auth=(settings.username, settings.password),
    )
    assert patch_resp.status_code == 200
    expected_after_patch_dict = copy.deepcopy(put_payload)
    expected_after_patch_dict.update(patch_payload)
    expected_after_patch = Booking.model_validate(expected_after_patch_dict)
    assert Booking.model_validate(patch_resp.json()) == expected_after_patch

    get_after_patch = booking_client.get_booking(booking_id)
    assert get_after_patch.status_code == 200
    assert (
        Booking.model_validate(get_after_patch.json()) == expected_after_patch
    )

    # 5. Delete (Cookie token)
    delete_resp = booking_client.delete_booking(booking_id, token=auth_token)
    assert delete_resp.status_code == 201

    # 6. Verify deleted
    get_after_delete = booking_client.get_booking(booking_id)
    assert get_after_delete.status_code == 404
