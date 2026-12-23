"""Strict Pydantic v2 schemas for Restful-Booker authentication endpoints."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AuthSuccessResponse(BaseModel):
    """Schema for a successful POST /auth token response."""

    model_config = ConfigDict(strict=True, extra="forbid")

    token: str = Field(min_length=1)


class AuthErrorResponse(BaseModel):
    """Schema for a failed POST /auth credentials response."""

    model_config = ConfigDict(strict=True, extra="forbid")

    reason: str = Field(min_length=1)
