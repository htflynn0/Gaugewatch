"""Tests for gaugewatch.transport, with a fake opener: no test touches the network."""

import io
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from email.message import Message
from typing import Any

import pytest

from gaugewatch.transport import (
    USER_AGENT,
    FetchError,
    HTTPStatusError,
    UrllibTransport,
)

URL = "https://example.test/data"


class _Body(io.BytesIO):
    """A response body that works as a context manager, like urlopen's."""


Outcome = bytes | Exception


def _opener(
    outcomes: list[Outcome], seen: list[urllib.request.Request]
) -> Callable[[urllib.request.Request, float], _Body]:
    def open_(request: urllib.request.Request, timeout: float) -> _Body:
        seen.append(request)
        assert timeout > 0
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return _Body(outcome)

    return open_


def _http_error(status: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(URL, status, "error", Message(), None)


def _transport(
    outcomes: list[Outcome], **kwargs: Any
) -> tuple[UrllibTransport, list[urllib.request.Request], list[float]]:
    seen: list[urllib.request.Request] = []
    sleeps: list[float] = []
    transport = UrllibTransport(
        opener=_opener(outcomes, seen), sleep=sleeps.append, **kwargs
    )
    return transport, seen, sleeps


def test_returns_decoded_json_and_identifies_itself() -> None:
    transport, seen, sleeps = _transport([json.dumps({"items": []}).encode()])
    assert transport.get_json(URL) == {"items": []}
    assert seen[0].get_header("User-agent") == USER_AGENT
    assert sleeps == []


def test_retries_server_errors_with_backoff() -> None:
    transport, seen, sleeps = _transport(
        [_http_error(503), _http_error(502), b"[]"], backoff_seconds=2.0
    )
    assert transport.get_json(URL) == []
    assert len(seen) == 3
    assert sleeps == [2.0, 4.0]


def test_retries_timeouts_and_network_errors() -> None:
    transport, _, _ = _transport(
        [TimeoutError("slow"), urllib.error.URLError("dns"), b"{}"]
    )
    assert transport.get_json(URL) == {}


def test_does_not_retry_client_errors() -> None:
    transport, seen, _ = _transport([_http_error(404), b"{}"])
    with pytest.raises(HTTPStatusError) as caught:
        transport.get_json(URL)
    assert caught.value.status == 404
    assert len(seen) == 1


def test_gives_up_on_server_errors_after_every_attempt() -> None:
    transport, seen, _ = _transport([_http_error(500)] * 3)
    with pytest.raises(HTTPStatusError):
        transport.get_json(URL)
    assert len(seen) == 3


def test_gives_up_on_network_errors_after_every_attempt() -> None:
    transport, _, _ = _transport([TimeoutError("slow")] * 2, attempts=2)
    with pytest.raises(FetchError, match="after 2 attempts"):
        transport.get_json(URL)


def test_rejects_an_oversized_response() -> None:
    transport, _, _ = _transport([b"[" + b"1," * 50 + b"1]"], max_bytes=10)
    with pytest.raises(FetchError, match="larger than 10 bytes"):
        transport.get_json(URL)


@pytest.mark.parametrize("body", [b"<html>maintenance</html>", b"\xff\xfe"])
def test_rejects_a_body_that_is_not_json(body: bytes) -> None:
    transport, _, _ = _transport([body])
    with pytest.raises(FetchError, match="not valid JSON"):
        transport.get_json(URL)


def test_needs_at_least_one_attempt() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        UrllibTransport(attempts=0)


def test_the_real_opener_reads_a_local_file(tmp_path: Any) -> None:
    path = tmp_path / "response.json"
    path.write_text('{"items": [1]}', encoding="utf-8")
    assert UrllibTransport().get_json(path.as_uri()) == {"items": [1]}
