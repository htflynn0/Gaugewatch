"""A client for the Environment Agency flood-monitoring API, as Gaugewatch uses it.

It makes the two calls ADR-0001 allows: every station's latest reading, and the level
stations with their stage scales. Both always pass ``_limit``, because the API stops at
500 items by default.
"""

from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode

from gaugewatch.models import Problem, Reading, Station
from gaugewatch.parse import parse_readings, parse_stations
from gaugewatch.transport import Transport

BASE_URL = "https://environment.data.gov.uk/flood-monitoring"
# Comfortably above the counts seen in the API check (about 5,400 latest readings and
# 4,300 level stations), so nothing is silently cut off.
ITEM_LIMIT = 20_000
# The API can return a few items fewer than ``_limit`` even when it cut results off
# (5 asked for, 4 returned), so an exact match can't detect truncation. Fail loudly
# well before the limit instead, so it gets raised long before data could be lost.
SAFE_ITEMS = ITEM_LIMIT // 2


class TruncatedResponseError(Exception):
    """A response used more than half the item limit, so results may be cut off."""


class EAClient:
    """Fetch and parse the data Gaugewatch needs."""

    def __init__(self, transport: Transport, base_url: str = BASE_URL) -> None:
        """Use ``transport`` for every request."""
        self._transport = transport
        self._base = base_url.rstrip("/")

    def latest_readings(self) -> tuple[list[Reading], list[Problem]]:
        """Return the latest reading of every measure, with any items that didn't parse.

        Raises:
            TruncatedResponseError: The response used more than half the item limit.
        """
        url = self._url("/data/readings", latest="", _limit=ITEM_LIMIT)
        return self._checked(url, parse_readings)

    def level_stations(self) -> tuple[list[Station], list[Problem]]:
        """Return every level station with its stage scale, and any unparsed items.

        Raises:
            TruncatedResponseError: The response used more than half the item limit.
        """
        return parse_stations(self.level_stations_payload())

    def level_stations_payload(self) -> Any:
        """Return the raw level-station response, for storing as-is.

        Raises:
            TruncatedResponseError: The response used more than half the item limit.
        """
        url = self._url(
            "/id/stations", parameter="level", _view="full", _limit=ITEM_LIMIT
        )
        payload = self._transport.get_json(url)
        items = payload.get("items") if isinstance(payload, dict) else None
        if isinstance(items, list):
            _guard(url, len(items))
        return payload

    def _url(self, path: str, **params: object) -> str:
        return f"{self._base}{path}?{urlencode(params)}"

    def _checked[T](
        self,
        url: str,
        parse: Callable[[Any], tuple[list[T], list[Problem]]],
    ) -> tuple[list[T], list[Problem]]:
        payload = self._transport.get_json(url)
        records, problems = parse(payload)
        _guard(url, len(records) + len(problems))
        return records, problems


def _guard(url: str, count: int) -> None:
    if count > SAFE_ITEMS:
        msg = (
            f"{url} returned {count:,} items, more than half the limit of "
            f"{ITEM_LIMIT:,}; raise ITEM_LIMIT before results get cut off"
        )
        raise TruncatedResponseError(msg)
