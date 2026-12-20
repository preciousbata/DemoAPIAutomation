"""Application settings management for the Restful-Booker test suite."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_BASE_URL = "https://restful-booker.herokuapp.com"
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "password123"
DEFAULT_REQUEST_TIMEOUT = 10.0


def normalize_base_url(url: str) -> str:
    """Normalize a base URL by stripping whitespace and trailing slashes."""
    normalized = url.strip().rstrip("/")
    if not normalized or not normalized.startswith(("http://", "https://")):
        raise ValueError(
            f"Invalid BASE_URL '{url}': expected an http:// or https:// URL."
        )
    return normalized


@dataclass(frozen=True)
class Settings:
    """Immutable configuration loaded from env, .env, and CLI options."""

    base_url: str
    username: str
    password: str
    request_timeout: float


def load_settings(
    base_url: str | None = None,
    dotenv_path: str | os.PathLike[str] | None = None,
) -> Settings:
    """Load settings from .env, env vars, and optional CLI override.

    Precedence: CLI `--base-url` > OS env `BASE_URL` > `.env` > defaults.
    """
    if dotenv_path is not None:
        load_dotenv(dotenv_path=dotenv_path, override=False)
    else:
        load_dotenv(override=False)

    raw_base_url = (
        base_url
        if base_url is not None and base_url.strip() != ""
        else os.getenv("BASE_URL", DEFAULT_BASE_URL)
    )
    normalized_url = normalize_base_url(raw_base_url)

    username = os.getenv("BOOKER_USERNAME", DEFAULT_USERNAME)
    password = os.getenv("BOOKER_PASSWORD", DEFAULT_PASSWORD)

    raw_timeout = os.getenv("REQUEST_TIMEOUT", str(DEFAULT_REQUEST_TIMEOUT))
    try:
        request_timeout = float(raw_timeout)
    except ValueError as exc:
        raise ValueError(
            f"Invalid REQUEST_TIMEOUT '{raw_timeout}': "
            "must be a positive number."
        ) from exc

    if request_timeout <= 0:
        raise ValueError(
            f"Invalid REQUEST_TIMEOUT '{request_timeout}': "
            "must be greater than 0."
        )

    return Settings(
        base_url=normalized_url,
        username=username,
        password=password,
        request_timeout=request_timeout,
    )
