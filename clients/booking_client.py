"""Client for Restful-Booker /booking endpoints."""

from __future__ import annotations

from typing import Any

import requests
from requests.auth import HTTPBasicAuth

from clients.base_client import BaseClient

_DEFAULT_JSON_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
}
_DEFAULT_ACCEPT_HEADERS = {"Accept": "application/json"}


class BookingClient(BaseClient):
    """API client wrapping Restful-Booker /booking CRUD endpoints."""

    @staticmethod
    def _prepare_headers_and_auth(
        *,
        default_headers: dict[str, str],
        headers: dict[str, str] | None = None,
        token: str | None = None,
        basic_auth: tuple[str, str] | HTTPBasicAuth | None = None,
    ) -> tuple[dict[str, str], HTTPBasicAuth | None]:
        req_headers = (
            dict(default_headers) if headers is None else dict(headers)
        )
        if token is not None:
            req_headers["Cookie"] = f"token={token}"

        auth_obj: HTTPBasicAuth | None = None
        if isinstance(basic_auth, HTTPBasicAuth):
            auth_obj = basic_auth
        elif basic_auth is not None:
            auth_obj = HTTPBasicAuth(basic_auth[0], basic_auth[1])

        return req_headers, auth_obj

    def get_booking_ids(
        self,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """Call GET /booking with optional query parameters."""
        req_headers = (
            dict(_DEFAULT_ACCEPT_HEADERS) if headers is None else dict(headers)
        )
        return self.request(
            "GET", "/booking", headers=req_headers, params=params
        )

    def get_booking(
        self,
        booking_id: int | str,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """Call GET /booking/{id}."""
        req_headers = (
            dict(_DEFAULT_ACCEPT_HEADERS) if headers is None else dict(headers)
        )
        return self.request(
            "GET", f"/booking/{booking_id}", headers=req_headers
        )

    def create_booking(
        self,
        payload: dict[str, Any] | None = None,
        *,
        data: str | bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """Call POST /booking with a dict payload or raw string/bytes body."""
        req_headers = (
            dict(_DEFAULT_JSON_HEADERS) if headers is None else dict(headers)
        )
        if data is not None:
            return self.request(
                "POST", "/booking", headers=req_headers, data=data
            )
        return self.request(
            "POST", "/booking", headers=req_headers, json=payload
        )

    def _mutate_booking(
        self,
        method: str,
        booking_id: int | str,
        payload: dict[str, Any] | None = None,
        *,
        data: str | bytes | None = None,
        token: str | None = None,
        basic_auth: tuple[str, str] | HTTPBasicAuth | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        req_headers, auth_obj = self._prepare_headers_and_auth(
            default_headers=_DEFAULT_JSON_HEADERS,
            headers=headers,
            token=token,
            basic_auth=basic_auth,
        )
        if data is not None:
            return self.request(
                method,
                f"/booking/{booking_id}",
                headers=req_headers,
                data=data,
                auth=auth_obj,
            )
        return self.request(
            method,
            f"/booking/{booking_id}",
            headers=req_headers,
            json=payload,
            auth=auth_obj,
        )

    def update_booking(
        self,
        booking_id: int | str,
        payload: dict[str, Any] | None = None,
        *,
        data: str | bytes | None = None,
        token: str | None = None,
        basic_auth: tuple[str, str] | HTTPBasicAuth | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """Call PUT /booking/{id}."""
        return self._mutate_booking(
            "PUT",
            booking_id,
            payload,
            data=data,
            token=token,
            basic_auth=basic_auth,
            headers=headers,
        )

    def partial_update_booking(
        self,
        booking_id: int | str,
        payload: dict[str, Any] | None = None,
        *,
        data: str | bytes | None = None,
        token: str | None = None,
        basic_auth: tuple[str, str] | HTTPBasicAuth | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """Call PATCH /booking/{id}."""
        return self._mutate_booking(
            "PATCH",
            booking_id,
            payload,
            data=data,
            token=token,
            basic_auth=basic_auth,
            headers=headers,
        )

    def delete_booking(
        self,
        booking_id: int | str,
        *,
        token: str | None = None,
        basic_auth: tuple[str, str] | HTTPBasicAuth | None = None,
        headers: dict[str, str] | None = None,
        is_teardown: bool = False,
    ) -> requests.Response:
        """Call DELETE /booking/{id}; retries enabled when is_teardown=True."""
        req_headers, auth_obj = self._prepare_headers_and_auth(
            default_headers={"Content-Type": "application/json"},
            headers=headers,
            token=token,
            basic_auth=basic_auth,
        )
        return self.request(
            "DELETE",
            f"/booking/{booking_id}",
            headers=req_headers,
            auth=auth_obj,
            allow_retry=is_teardown,
        )
