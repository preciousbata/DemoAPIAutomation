"""Client for Restful-Booker /ping and /auth endpoints."""

from __future__ import annotations

from typing import Any

import requests

from clients.base_client import BaseClient

_DEFAULT_JSON_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
}


class AuthClient(BaseClient):
    """API client wrapping /ping and /auth endpoints."""

    def ping(self, headers: dict[str, str] | None = None) -> requests.Response:
        """Call GET /ping to verify API availability."""
        return self.request("GET", "/ping", headers=headers)

    def create_token(
        self,
        username: str,
        password: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """Call POST /auth with username and password credentials."""
        req_headers = (
            dict(_DEFAULT_JSON_HEADERS) if headers is None else dict(headers)
        )
        return self.request(
            "POST",
            "/auth",
            headers=req_headers,
            json={"username": username, "password": password},
        )

    def create_token_raw(
        self,
        *,
        json_body: Any = None,
        data: str | bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """Call POST /auth with arbitrary payload or raw body."""
        req_headers = (
            dict(_DEFAULT_JSON_HEADERS) if headers is None else dict(headers)
        )
        if data is not None:
            return self.request(
                "POST", "/auth", headers=req_headers, data=data
            )
        return self.request(
            "POST", "/auth", headers=req_headers, json=json_body
        )
