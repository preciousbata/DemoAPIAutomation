"""Stateless HTTP base client with log sanitization and bounded retries."""

from __future__ import annotations

import json as json_lib
import logging
import re
import time
from typing import Any, Mapping

import requests
from requests.auth import HTTPBasicAuth

logger = logging.getLogger(__name__)

_REDACTED = "***REDACTED***"
_SENSITIVE_HEADERS = frozenset(
    {"authorization", "cookie", "set-cookie", "x-api-key", "token"}
)
_SENSITIVE_KEYS = frozenset(
    {"password", "token", "secret", "authorization", "cookie"}
)
_TRANSIENT_ERRORS = (requests.Timeout, requests.ConnectionError)

_KEY_PATTERN = r"(?:password|token|secret|authorization|cookie)"
_QUOTED_JSON_KV_RE = re.compile(
    rf'(["\']?{_KEY_PATTERN}["\']?\s*:\s*["\'])(?:\\.|[^"\'\r\n}}])*',
    re.IGNORECASE,
)
_UNQUOTED_COLON_KV_RE = re.compile(
    rf'(["\']?{_KEY_PATTERN}["\']?\s*:\s*)(?!["\'])([^,\s}}\]\r\n]+)',
    re.IGNORECASE,
)
_EQUALS_KV_RE = re.compile(
    rf'(\b{_KEY_PATTERN}\s*=\s*)([^&;\s"\'\r\n]+)',
    re.IGNORECASE,
)
_AUTH_SCHEME_RE = re.compile(
    r'(\b(?:Bearer|Basic)\s+)([^\s"\',;\r\n}]+)',
    re.IGNORECASE,
)


def sanitize_headers(headers: Mapping[str, str] | None) -> dict[str, str]:
    """Return a copy of headers with sensitive header values masked."""
    if not headers:
        return {}
    return {
        key: _REDACTED if key.lower() in _SENSITIVE_HEADERS else str(value)
        for key, value in headers.items()
    }


def _sanitize_raw_string(text: str) -> str:
    """Mask sensitive credentials in malformed JSON, query, or raw text."""
    masked = _QUOTED_JSON_KV_RE.sub(rf"\g<1>{_REDACTED}", text)
    masked = _AUTH_SCHEME_RE.sub(rf"\g<1>{_REDACTED}", masked)
    masked = _EQUALS_KV_RE.sub(rf"\g<1>{_REDACTED}", masked)
    masked = _UNQUOTED_COLON_KV_RE.sub(rf"\g<1>{_REDACTED}", masked)
    return masked


def sanitize_value(value: Any) -> Any:
    """Recursively mask sensitive fields in mappings, lists, or strings."""
    if isinstance(value, Mapping):
        return {
            key: (
                _REDACTED
                if str(key).lower() in _SENSITIVE_KEYS
                else sanitize_value(val)
            )
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [sanitize_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_value(item) for item in value)
    if isinstance(value, bytes):
        return _sanitize_raw_string(value.decode("utf-8", errors="replace"))
    if isinstance(value, str):
        stripped = value.lstrip()
        if stripped.startswith(("{", "[")):
            try:
                parsed = json_lib.loads(value)
            except ValueError:
                return _sanitize_raw_string(value)
            return json_lib.dumps(sanitize_value(parsed))
        return _sanitize_raw_string(value)
    return value


def _describe_auth(auth: Any) -> str:
    """Return a sanitized description of auth without leaking secrets."""
    if auth is None:
        return "None"
    if isinstance(auth, HTTPBasicAuth):
        return (
            f"HTTPBasicAuth(username={auth.username!r}, password={_REDACTED})"
        )
    if isinstance(auth, tuple) and len(auth) == 2:
        return f"BasicTuple(username={auth[0]!r}, password={_REDACTED})"
    return _REDACTED


class BaseClient:
    """Stateless HTTP client wrapping requests.Session."""

    def __init__(
        self,
        base_url: str,
        timeout: float = 10.0,
        max_retries: int = 2,
        backoff_factor: float = 0.3,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.session = requests.Session()

    def __enter__(self) -> BaseClient:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying requests session."""
        self.session.close()

    def _build_url(self, path: str) -> str:
        clean_path = path.lstrip("/")
        return f"{self.base_url}/{clean_path}" if clean_path else self.base_url

    def _can_retry(self, method: str, allow_retry: bool) -> bool:
        normalized = method.upper()
        if normalized == "GET":
            return True
        return normalized == "DELETE" and allow_retry

    def _log_request(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str] | None,
        params: Mapping[str, Any] | None,
        payload: Any,
        auth: Any,
        attempt: int,
    ) -> None:
        logger.debug(
            "HTTP Request [attempt=%d]: %s %s | params=%s | headers=%s | "
            "auth=%s | body=%s",
            attempt,
            method,
            url,
            sanitize_value(params) if params else None,
            sanitize_headers(headers),
            _describe_auth(auth),
            sanitize_value(payload),
        )

    def _log_response(self, response: requests.Response) -> None:
        body_preview: Any
        content_type = response.headers.get("Content-Type", "")
        if "json" in content_type.lower():
            try:
                body_preview = sanitize_value(response.json())
            except ValueError:
                body_preview = sanitize_value(response.text[:500])
        else:
            body_preview = sanitize_value(response.text[:500])

        logger.debug(
            "HTTP Response: %s %s -> %d | headers=%s | body=%s",
            response.request.method if response.request else "?",
            response.url,
            response.status_code,
            sanitize_headers(response.headers),
            body_preview,
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json: Any = None,
        data: Any = None,
        auth: Any = None,
        timeout: float | None = None,
        allow_retry: bool = False,
    ) -> requests.Response:
        """Execute a stateless HTTP request and return raw Response."""
        normalized_method = method.upper()
        url = self._build_url(path)
        effective_timeout = self.timeout if timeout is None else timeout
        attempts = (
            1 + self.max_retries
            if self._can_retry(normalized_method, allow_retry)
            else 1
        )
        logged_body = json if json is not None else data

        last_exc: Exception | None = None
        for attempt in range(1, attempts + 1):
            # Never allow cookies from prior responses to leak across calls.
            self.session.cookies.clear()
            self._log_request(
                normalized_method,
                url,
                headers,
                params,
                logged_body,
                auth,
                attempt,
            )
            try:
                response = self.session.request(
                    method=normalized_method,
                    url=url,
                    headers=headers,
                    params=params,
                    json=json,
                    data=data,
                    auth=auth,
                    timeout=effective_timeout,
                )
            except _TRANSIENT_ERRORS as exc:
                last_exc = exc
                logger.warning(
                    "Transient network error on %s %s (attempt %d/%d): %s",
                    normalized_method,
                    url,
                    attempt,
                    attempts,
                    exc,
                )
                if attempt < attempts:
                    time.sleep(self.backoff_factor * (2 ** (attempt - 1)))
                    continue
                raise
            finally:
                self.session.cookies.clear()

            self._log_response(response)
            return response

        assert last_exc is not None  # pragma: no cover
        raise last_exc
