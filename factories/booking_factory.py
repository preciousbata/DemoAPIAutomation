"""Test data builders and tracked booking factory with guaranteed teardown."""

from __future__ import annotations

import copy
import logging
import uuid
from dataclasses import dataclass
from typing import Any

import requests

from clients.auth_client import AuthClient
from clients.booking_client import BookingClient
from config.settings import Settings
from schemas.auth import AuthSuccessResponse
from schemas.booking import CreateBookingResponse

logger = logging.getLogger(__name__)


def build_booking_payload(
    *,
    firstname: str | None = None,
    lastname: str | None = None,
    totalprice: Any = 150,
    depositpaid: Any = True,
    checkin: str = "2026-06-01",
    checkout: str = "2026-06-05",
    additionalneeds: str | None = "Breakfast",
    extra_fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a valid booking payload with UUID-suffixed names."""
    suffix = uuid.uuid4().hex[:8]
    payload: dict[str, Any] = {
        "firstname": f"John-{suffix}" if firstname is None else firstname,
        "lastname": f"Doe-{suffix}" if lastname is None else lastname,
        "totalprice": totalprice,
        "depositpaid": depositpaid,
        "bookingdates": {
            "checkin": checkin,
            "checkout": checkout,
        },
    }
    if additionalneeds is not None:
        payload["additionalneeds"] = additionalneeds
    if extra_fields:
        payload.update(extra_fields)
    return payload


@dataclass(frozen=True)
class CreatedBooking:
    """Container representing a booking created by BookingFactory."""

    booking_id: int
    payload: dict[str, Any]
    response: requests.Response


class BookingFactory:
    """Create helper tracking created booking IDs for teardown cleanup."""

    def __init__(
        self,
        booking_client: BookingClient,
        auth_client: AuthClient,
        settings: Settings,
    ) -> None:
        self._booking_client = booking_client
        self._auth_client = auth_client
        self._settings = settings
        self.created_ids: list[int] = []

    def track(self, booking_id: int) -> int:
        """Register an externally created booking ID for teardown deletion."""
        if booking_id not in self.created_ids:
            self.created_ids.append(booking_id)
        return booking_id

    def untrack(self, booking_id: int) -> None:
        """Remove a booking ID from teardown tracking."""
        if booking_id in self.created_ids:
            self.created_ids.remove(booking_id)

    def create(
        self, payload: dict[str, Any] | None = None, **overrides: Any
    ) -> CreatedBooking:
        """Create a booking via POST /booking and track its ID."""
        request_payload = (
            copy.deepcopy(payload)
            if payload is not None
            else build_booking_payload(**overrides)
        )
        response = self._booking_client.create_booking(request_payload)
        assert response.status_code == 200, (
            f"BookingFactory expected 200 on POST /booking, "
            f"got {response.status_code}: {response.text}"
        )
        parsed = CreateBookingResponse.model_validate(response.json())
        self.track(parsed.bookingid)
        return CreatedBooking(
            booking_id=parsed.bookingid,
            payload=request_payload,
            response=response,
        )

    def __call__(
        self, payload: dict[str, Any] | None = None, **overrides: Any
    ) -> CreatedBooking:
        return self.create(payload=payload, **overrides)

    def _resolve_teardown_auth(
        self,
    ) -> tuple[str | None, tuple[str, str] | None]:
        """Acquire a fresh token for teardown, falling back to Basic auth."""
        try:
            auth_resp = self._auth_client.create_token(
                self._settings.username,
                self._settings.password,
            )
            if auth_resp.status_code == 200:
                parsed = AuthSuccessResponse.model_validate(auth_resp.json())
                return parsed.token, None
        except Exception as exc:  # pragma: no cover - defensive fallback
            logger.warning(
                "Teardown token fetch failed (%s); falling back to Basic.",
                exc,
            )
        return None, (self._settings.username, self._settings.password)

    def cleanup(self) -> None:
        """Delete all tracked booking IDs safely during fixture teardown."""
        if not self.created_ids:
            return

        token, basic_auth = self._resolve_teardown_auth()
        ids_to_delete = list(reversed(self.created_ids))
        self.created_ids.clear()

        for booking_id in ids_to_delete:
            try:
                resp = self._booking_client.delete_booking(
                    booking_id,
                    token=token,
                    basic_auth=basic_auth,
                    is_teardown=True,
                )
                if resp.status_code not in (201, 404, 405):
                    logger.warning(
                        "Unexpected status %d cleaning up booking %s: %s",
                        resp.status_code,
                        booking_id,
                        resp.text[:200],
                    )
            except Exception as exc:
                logger.warning(
                    "Failed to clean up booking %s during teardown: %s",
                    booking_id,
                    exc,
                )
