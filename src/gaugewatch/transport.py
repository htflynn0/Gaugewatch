"""Fetch JSON over HTTP with the standard library (ADR-0002).

The :class:`Transport` protocol is what the rest of Gaugewatch depends on; tests use a
fake. :class:`UrllibTransport` adds timeouts, a size cap and a small number of retries
for failures that are worth retrying (server errors and timeouts), never for client
errors such as 404.
"""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from types import TracebackType
from typing import Any, Protocol, Self

USER_AGENT = "gaugewatch (+https://github.com/htflynn0/gaugewatch)"
DEFAULT_TIMEOUT_SECONDS = 60.0
# The largest response seen in the API check was about 7 MB; leave generous headroom.
DEFAULT_MAX_BYTES = 64 * 1024 * 1024


class FetchError(Exception):
    """A request failed, after any retries."""


class HTTPStatusError(FetchError):
    """The server answered with an error status."""

    def __init__(self, url: str, status: int) -> None:
        """Record the URL and the status code."""
        super().__init__(f"HTTP {status} from {url}")
        self.url = url
        self.status = status


class Transport(Protocol):
    """Something that can GET a URL and return the decoded JSON."""

    def get_json(self, url: str) -> Any:
        """Return the decoded JSON body of ``url``, or raise :class:`FetchError`."""
        ...


class _Response(Protocol):
    def read(self, amt: int, /) -> bytes: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
        /,
    ) -> None: ...


Opener = Callable[[urllib.request.Request, float], _Response]


def _urlopen(request: urllib.request.Request, timeout: float) -> _Response:
    response: _Response = urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 - https URLs built by EAClient
    return response


class UrllibTransport:
    """A :class:`Transport` built on :mod:`urllib.request`."""

    def __init__(
        self,
        *,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_bytes: int = DEFAULT_MAX_BYTES,
        attempts: int = 3,
        backoff_seconds: float = 5.0,
        opener: Opener = _urlopen,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Configure the transport.

        Args:
            timeout: Seconds to wait for each attempt.
            max_bytes: Larger responses are rejected rather than read into memory.
            attempts: Total tries for retryable failures (server errors, timeouts).
            backoff_seconds: Wait before the second try; doubles after each failure.
            opener: Opens a request; replaced in tests.
            sleep: Waits between attempts; replaced in tests.
        """
        if attempts < 1:
            msg = "attempts must be at least 1"
            raise ValueError(msg)
        self._timeout = timeout
        self._max_bytes = max_bytes
        self._attempts = attempts
        self._backoff = backoff_seconds
        self._open = opener
        self._sleep = sleep

    def get_json(self, url: str) -> Any:
        """Return the decoded JSON body of ``url``.

        Args:
            url: The full URL to fetch.

        Returns:
            The decoded JSON value.

        Raises:
            HTTPStatusError: The server answered 4xx, or 5xx on every attempt.
            FetchError: The response was too large or not JSON, or the network failed
                on every attempt.
        """
        request = urllib.request.Request(  # noqa: S310 - https URLs built by EAClient
            url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
        )
        delay = self._backoff
        for attempt in range(1, self._attempts + 1):
            try:
                body = self._read(request)
            except HTTPStatusError as err:
                if err.status < 500 or attempt == self._attempts:
                    raise
            except (urllib.error.URLError, TimeoutError) as err:
                if attempt == self._attempts:
                    msg = f"{url}: {err} (after {attempt} attempts)"
                    raise FetchError(msg) from err
            else:
                return _decode(url, body)
            self._sleep(delay)
            delay *= 2
        msg = "unreachable"  # pragma: no cover - the loop always returns or raises
        raise AssertionError(msg)  # pragma: no cover

    def _read(self, request: urllib.request.Request) -> bytes:
        try:
            with self._open(request, self._timeout) as response:
                body = response.read(self._max_bytes + 1)
        except urllib.error.HTTPError as err:
            raise HTTPStatusError(request.full_url, err.code) from err
        if len(body) > self._max_bytes:
            msg = f"{request.full_url}: response larger than {self._max_bytes} bytes"
            raise FetchError(msg)
        return body


def _decode(url: str, body: bytes) -> Any:
    try:
        return json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        msg = f"{url}: response is not valid JSON ({err})"
        raise FetchError(msg) from err
