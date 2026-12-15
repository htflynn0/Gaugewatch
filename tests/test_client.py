"""Tests for gaugewatch.client, served from recorded fixtures by a fake transport."""

from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from gaugewatch import client as client_module
from gaugewatch.client import EAClient, TruncatedResponseError


class FakeTransport:
    """Serves one canned payload per path and records every URL requested."""

    def __init__(self, payloads: dict[str, Any]) -> None:
        self.payloads = payloads
        self.urls: list[str] = []

    def get_json(self, url: str) -> Any:
        self.urls.append(url)
        return self.payloads[urlsplit(url).path]


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True)


def test_latest_readings_asks_for_every_latest_reading(
    ea_json: Callable[[str], Any],
) -> None:
    fake = FakeTransport(
        {"/flood-monitoring/data/readings": ea_json("readings-latest-sample.json")}
    )
    readings, problems = EAClient(fake).latest_readings()
    assert len(readings) == 8
    assert problems == []
    query = _query(fake.urls[0])
    assert "latest" in query
    assert query["_limit"] == [str(client_module.ITEM_LIMIT)]


def test_level_stations_asks_for_the_full_view(
    ea_json: Callable[[str], Any],
) -> None:
    fake = FakeTransport(
        {"/flood-monitoring/id/stations": ea_json("stations-full-sample.json")}
    )
    stations, _ = EAClient(fake).level_stations()
    assert all(s.stage_scale is not None for s in stations)
    query = _query(fake.urls[0])
    assert query["parameter"] == ["level"]
    assert query["_view"] == ["full"]
    assert "_limit" in query


def test_a_response_over_half_the_limit_is_refused(
    ea_json: Callable[[str], Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_module, "SAFE_ITEMS", 7)
    fake = FakeTransport(
        {"/flood-monitoring/data/readings": ea_json("readings-latest-sample.json")}
    )
    with pytest.raises(TruncatedResponseError):
        EAClient(fake).latest_readings()


def test_base_url_trailing_slash_is_ignored() -> None:
    fake = FakeTransport({"/api/data/readings": {"items": []}})
    EAClient(fake, base_url="https://example.test/api/").latest_readings()
    assert fake.urls[0].startswith("https://example.test/api/data/readings?")


def test_a_response_at_the_safe_size_is_accepted(
    ea_json: Callable[[str], Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_module, "SAFE_ITEMS", 8)
    fake = FakeTransport(
        {"/flood-monitoring/data/readings": ea_json("readings-latest-sample.json")}
    )
    readings, _ = EAClient(fake).latest_readings()
    assert len(readings) == 8


def test_the_raw_station_payload_is_returned_unchanged(
    ea_json: Callable[[str], Any],
) -> None:
    payload = ea_json("stations-full-sample.json")
    fake = FakeTransport({"/flood-monitoring/id/stations": payload})
    assert EAClient(fake).level_stations_payload() is payload


def test_a_station_payload_over_half_the_limit_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(client_module, "SAFE_ITEMS", 1)
    fake = FakeTransport({"/flood-monitoring/id/stations": {"items": [{}, {}]}})
    with pytest.raises(TruncatedResponseError, match="more than half"):
        EAClient(fake).level_stations_payload()


def test_a_station_payload_without_items_is_left_for_the_caller() -> None:
    fake = FakeTransport({"/flood-monitoring/id/stations": {"oops": 1}})
    assert EAClient(fake).level_stations_payload() == {"oops": 1}
