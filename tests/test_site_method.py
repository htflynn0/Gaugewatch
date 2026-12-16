"""Tests for the method page: thresholds from the code, links, limits and structure."""

import re
from datetime import UTC, datetime, timedelta
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

import pytest

from gaugewatch import rules
from gaugewatch.site.build import SiteInput
from gaugewatch.site.pages import method

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
EMPTY = SiteInput(built_at=NOW, snapshots=(), stations=None, problems=())
ADR_DIR = Path(__file__).parents[1] / "docs" / "adr"


def _html() -> str:
    pages = method.build(EMPTY)
    assert list(pages) == ["method.html"]
    return pages["method.html"]


def _text(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def test_the_page_states_the_current_thresholds() -> None:
    text = _text(_html())
    assert "latest reading is 6 hours old or more" in text
    assert "flagged as silent when its latest reading is 48 hours old" in text
    assert "by more than 50% of the range between them" in text


def test_changing_a_constant_changes_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rules, "LATE_AFTER", timedelta(hours=1))
    monkeypatch.setattr(rules, "STALE_AFTER", timedelta(hours=72, minutes=30))
    monkeypatch.setattr(rules, "OUT_OF_RANGE_MARGIN", 0.25)
    text = _text(_html())
    assert "latest reading is 1 hour old or more" in text
    assert "latest reading is 72.5 hours old or more" in text
    assert "by more than 25% of the range" in text
    assert "48 hours" not in text
    assert "50%" not in text


def test_formatting_helpers() -> None:
    assert method.hours(timedelta(hours=1)) == "1 hour"
    assert method.hours(timedelta(hours=6)) == "6 hours"
    assert method.percent(0.5) == "50%"


def test_the_page_links_every_adr_the_prd_and_the_repo() -> None:
    html = _html()
    adrs = sorted(p.name for p in ADR_DIR.glob("[0-9]*.md"))
    assert adrs == sorted(name for name, _ in method.ADRS)
    for name in adrs:
        assert (
            f'href="https://github.com/htflynn0/gaugewatch/blob/main/docs/adr/{name}"'
            in html
        )
    assert (
        'href="https://github.com/htflynn0/gaugewatch/blob/main/docs/prd/0001-next-round.md"'
        in html
    )
    assert 'href="https://github.com/htflynn0/gaugewatch"' in html
    assert 'href="style-guide.html"' in html


def test_the_page_states_the_limits_and_non_goals() -> None:
    text = _text(_html())
    assert "England only" in text
    assert "sends no alerts" in text
    assert "not for any safety-critical use" in text
    assert "GOV.UK flood warnings service" in text
    assert "Accuracy isn't measured yet" in text
    assert "precision" in text
    assert "recall" in text
    assert "offline for planned maintenance" in text
    assert "suspended or closed" in text
    assert "readings?latest" in text
    assert "14-day window" in text


def test_the_page_carries_the_licence_and_marks_itself_current() -> None:
    html = _html()
    assert "Open Government Licence v3.0" in html
    assert "not endorsed by the Environment Agency" in html
    assert '<a href="method.html" aria-current="page">Method</a>' in html


def test_the_page_never_calls_a_gauge_broken_or_faulty_as_fact() -> None:
    text = _text(_html()).lower()
    assert "faulty" not in text
    assert "never called broken" in text
    assert text.count("broken") == 1


class _Headings(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.levels: list[int] = []

    def handle_starttag(self, tag: str, attrs: object) -> None:
        if re.fullmatch(r"h[1-6]", tag):
            self.levels.append(int(tag[1]))


def test_one_h1_and_no_skipped_heading_levels() -> None:
    parser = _Headings()
    parser.feed(_html())
    assert parser.levels.count(1) == 1
    assert parser.levels[0] == 1
    for before, after in zip(parser.levels, parser.levels[1:], strict=False):
        assert after <= before + 1
    assert parser.levels.count(2) >= 7
