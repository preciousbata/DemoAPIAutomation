"""Strict Pydantic v2 schemas for Restful-Booker booking endpoints."""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class BookingDates(BaseModel):
    """Schema validating strict ISO-8601 YYYY-MM-DD checkin/checkout dates."""

    model_config = ConfigDict(strict=True, extra="forbid")

    checkin: str
    checkout: str

    @field_validator("checkin", "checkout")
    @classmethod
    def validate_iso_date(cls, value: str) -> str:
        """Ensure value matches YYYY-MM-DD and is a valid calendar date."""
        if not _ISO_DATE_PATTERN.fullmatch(value):
            raise ValueError(
                f"Date '{value}' must strictly match ISO YYYY-MM-DD format."
            )
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(
                f"Date '{value}' is not a valid calendar date."
            ) from exc
        return value


class Booking(BaseModel):
    """Schema for a Restful-Booker booking resource."""

    model_config = ConfigDict(strict=True, extra="forbid")

    firstname: str
    lastname: str
    totalprice: int
    depositpaid: bool
    bookingdates: BookingDates
    additionalneeds: Optional[str] = None


class CreateBookingResponse(BaseModel):
    """Schema for POST /booking response."""

    model_config = ConfigDict(strict=True, extra="forbid")

    bookingid: int = Field(gt=0)
    booking: Booking


class BookingIdItem(BaseModel):
    """Schema for each entry returned by GET /booking."""

    model_config = ConfigDict(strict=True, extra="forbid")

    bookingid: int = Field(gt=0)
