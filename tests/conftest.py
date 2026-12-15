"""Shared fixtures: recorded Environment Agency responses from tests/data/ea/."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

EA_DATA = Path(__file__).parent / "data" / "ea"


@pytest.fixture
def ea_json() -> Callable[[str], Any]:
    """Load a recorded API response by file name."""

    def load(name: str) -> Any:
        return json.loads((EA_DATA / name).read_text(encoding="utf-8"))

    return load
