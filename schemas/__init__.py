"""Strict Pydantic v2 schema package."""

from schemas.auth import AuthErrorResponse, AuthSuccessResponse
from schemas.booking import (
    Booking,
    BookingDates,
    BookingIdItem,
    CreateBookingResponse,
)

__all__ = [
    "AuthErrorResponse",
    "AuthSuccessResponse",
    "Booking",
    "BookingDates",
    "BookingIdItem",
    "CreateBookingResponse",
]
