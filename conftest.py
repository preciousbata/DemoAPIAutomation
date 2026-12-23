"""Shared pytest configuration, CLI hooks, and fixtures."""

from __future__ import annotations

from collections.abc import Generator

import pytest

from clients.auth_client import AuthClient
from clients.booking_client import BookingClient
from config.settings import Settings, load_settings
from factories.booking_factory import BookingFactory
from schemas.auth import AuthSuccessResponse


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register custom pytest CLI options."""
    parser.addoption(
        "--base-url",
        action="store",
        default=None,
        help="Override base URL for Restful-Booker API.",
    )


@pytest.fixture(scope="session")
def settings(request: pytest.FixtureRequest) -> Settings:
    """Provide immutable configuration settings for the test session."""
    cli_base_url = request.config.getoption("--base-url")
    return load_settings(base_url=cli_base_url)


@pytest.fixture(scope="session")
def auth_client(settings: Settings) -> Generator[AuthClient, None, None]:
    """Provide a stateless AuthClient closed at session teardown."""
    client = AuthClient(
        base_url=settings.base_url,
        timeout=settings.request_timeout,
    )
    try:
        yield client
    finally:
        client.close()


@pytest.fixture(scope="session")
def booking_client(settings: Settings) -> Generator[BookingClient, None, None]:
    """Provide a stateless BookingClient closed at session teardown."""
    client = BookingClient(
        base_url=settings.base_url,
        timeout=settings.request_timeout,
    )
    try:
        yield client
    finally:
        client.close()


@pytest.fixture(scope="function")
def auth_token(auth_client: AuthClient, settings: Settings) -> str:
    """Acquire a fresh auth token via POST /auth for each test function."""
    response = auth_client.create_token(settings.username, settings.password)
    assert response.status_code == 200, (
        f"Failed to acquire auth token: status={response.status_code}, "
        f"body={response.text}"
    )
    parsed = AuthSuccessResponse.model_validate(response.json())
    return parsed.token


@pytest.fixture(scope="function")
def booking_factory(
    booking_client: BookingClient,
    auth_client: AuthClient,
    settings: Settings,
) -> Generator[BookingFactory, None, None]:
    """Yield tracked booking factory and delete created bookings on exit."""
    factory = BookingFactory(
        booking_client=booking_client,
        auth_client=auth_client,
        settings=settings,
    )
    try:
        yield factory
    finally:
        factory.cleanup()
