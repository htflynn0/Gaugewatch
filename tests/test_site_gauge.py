"""Tests for the gauge pages: one page per flagged gauge, with its evidence."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from gaugewatch.models import Measure, Reading, StageScale, Station, StationStatus
from gaugewatch.parse import parse_stations
from gaugewatch.rules import (
    Freshness,
    FreshnessJudgement,
    RangeJudgement,
    RangeStatus,
)
from gaugewatch.site.build import SiteInput
from gaugewatch.site.model import GaugeHealth, Health
from gaugewatch.site.pages import gauge
from gaugewatch.site.paths import gauge_path
from gaugewatch.snapshots import Snapshot

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
DATA = Path(__file__).parent / "data" / "ea"
SCALE = StageScale(0.2, 1.0, 0.0, 2.0)
MAX_PAGE_BYTES = 300_000


def _station(
    ref: str = "S1",
    *,
    label: str = "Station One",
    river: str | None = "River Test",
    scale: StageScale | None = SCALE,
    qualifier: str = "Stage",
    grid: tuple[float, float] | None = (417990.0, 219610.0),
) -> Station:
    measure = Measure(f"http://x/measures/{ref}-level", "level", 900, "m", qualifier)
    east, north = grid if grid else (None, None)
    downstage = scale if qualifier == "Downstream Stage" else None
    return Station(
        ref,
        label,
        river,
        StationStatus.ACTIVE,
        (measure,),
        scale,
        downstage_scale=downstage,
        easting=east,
        northing=north,
    )


def _site(stations: list[Station], snapshots: list[Snapshot]) -> SiteInput:
    return SiteInput(NOW, tuple(snapshots), tuple(stations), ())


def _hourly(
    station: Station, hours: int, value: float, age_hours: int = 0
) -> list[Snapshot]:
    """Snapshots, one per hour, whose newest reading is ``age_hours`` old."""
    measure_id = station.measures[0].measure_id
    snaps = []
    for h in range(hours, -1, -1):
        reading_time = NOW - timedelta(hours=max(h, age_hours))
        snaps.append(
            Snapshot(
                NOW - timedelta(hours=h),
                (Reading(measure_id, reading_time, value + h * 0.001),),
            )
        )
    return snaps


def _gauge(
    health: Health,
    *,
    station: Station | None = None,
    age: timedelta | None = timedelta(hours=72),
    judged: RangeJudgement | None = None,
    series: tuple[tuple[datetime, float], ...] = (),
) -> GaugeHealth:
    station = station or _station()
    measure = station.measures[0]
    fresh = (
        FreshnessJudgement(measure.measure_id, NOW - age, age, Freshness.STALE)
        if age is not None
        else None
    )
    return GaugeHealth(station, measure, fresh, judged, series, health)


def test_one_page_per_flagged_gauge_at_its_stable_path() -> None:
    silent = _station("S1", label="Silent")
    healthy = _station("S2", label="Healthy")
    snaps = _hourly(silent, 100, 0.5, age_hours=80)
    snaps[-1] = Snapshot(
        snaps[-1].taken_at,
        snaps[-1].readings + (Reading(healthy.measures[0].measure_id, NOW, 0.5),),
    )
    pages = gauge.build(_site([silent, healthy], snaps))
    assert list(pages) == [gauge_path(silent.measures[0].measure_id)]
    html = pages["gauges/S1-level.html"]
    assert "<h1>Silent</h1>" in html
    assert 'class="gw-badge gw-stale"' in html
    assert (
        "This gauge has been flagged as silent: its last reading was 3 days ago."
        in (html)
    )
    assert 'href="../style.css"' in html
    assert 'href="../index.html">Back to the overview' in html
    assert 'href="../method.html"' in html
    assert "Accuracy isn" in html
    assert "Open Government Licence" in html
    assert "broken" not in html


def test_no_flagged_gauges_means_no_pages() -> None:
    assert gauge.build(_site([], [])) == {}


def test_the_chart_has_band_latest_caption_and_table() -> None:
    station = _station()
    points = tuple((NOW - timedelta(hours=h), 0.5 + h / 100) for h in range(10, -1, -1))
    html = gauge.chart_section(_gauge(Health.STALE, station=station, series=points))
    assert html.startswith('<figure class="gw-chart-figure">')
    assert html.endswith("</figure>")
    assert '<svg class="gw-chart"' in html
    assert 'class="gw-chart-band"' in html
    assert 'class="gw-chart-latest"' in html
    assert 'id="gw-gauge-chart-title"' in html
    assert "<figcaption>" in html
    assert "range on record, 0 m to 2 m: the lowest" in html
    assert "<details>" in html
    assert "<table>" in html
    assert "<td>2026-12-15 18:00</td><td>0.500</td>" in html


def test_without_a_range_on_record_the_caption_says_there_is_no_band() -> None:
    station = _station(scale=StageScale(0.2, 1.0, None, 2.0))
    points = ((NOW - timedelta(hours=1), 0.5), (NOW, 0.6))
    html = gauge.chart_section(_gauge(Health.STALE, station=station, series=points))
    assert "gw-chart-band" not in html
    assert "No range on record for this gauge" in html


@pytest.mark.parametrize("count", [0, 1])
def test_short_history_says_insufficient_history(count: int) -> None:
    series = ((NOW, 1.0),)[:count]
    html = gauge.chart_section(_gauge(Health.STALE, series=series))
    assert "Insufficient history" in html
    assert "<svg" not in html


def test_out_of_range_above_and_below() -> None:
    above = RangeJudgement("m", 2.92, 0.0, 2.5, RangeStatus.OUT_OF_RANGE)
    assert gauge.range_finding(above, "m") == (
        "Its latest reading is far outside its record: 2.92 m, 0.42 m above the "
        "highest it has recorded."
    )
    below = RangeJudgement("m", -1.5, 0.0, 2.0, RangeStatus.OUT_OF_RANGE)
    assert gauge.range_finding(below, None).endswith(
        "-1.5, 1.5 below the lowest it has recorded."
    )
    page = gauge.gauge_page(_gauge(Health.OUT_OF_RANGE, judged=above))
    assert "far outside its record: 2.92 m" in page
    assert 'class="gw-badge gw-out-of-range"' in page
    assert "<dt>Value judged</dt><dd>2.92 m</dd>" in page
    assert "by more than 50% of that range" in page


def test_findings_for_late_and_missing_readings() -> None:
    late = _gauge(Health.LATE, age=timedelta(hours=9))
    assert (
        gauge.finding(late)
        == "This gauge's latest reading is late: it was 9 hours ago."
    )
    assert gauge.finding(_gauge(Health.LATE, age=None)) == (
        "This gauge has no reading in the latest collection."
    )
    assert "no new reading for 6 hours" in gauge.gauge_page(late)


def test_badge_labels() -> None:
    assert gauge.badge_label(Health.STALE) == "Flagged as silent"
    assert gauge.badge_label(Health.HEALTHY) == "Healthy"
    assert gauge.badge_label(Health.OUT_OF_RANGE) == "Far outside its record"


def test_evidence_lists_the_last_reading_range_and_thresholds() -> None:
    station = _station(qualifier="Downstream Stage")
    series = ((NOW - timedelta(hours=72), 0.734),)
    html = gauge.evidence(_gauge(Health.STALE, station=station, series=series))
    assert "<dt>Last reading</dt><dd>2026-12-12 18:00 UTC, 0.734 m (3 days ago" in html
    assert "0 m to 2 m (from the station&#x27;s downstage scale)" in html
    assert "Flagged as silent: no new reading for 48 hours." in html
    assert "Late after 6 hours without a reading; flagged as silent after 48 hours" in (
        html
    )
    assert "more than 50% of its range" in html
    assert "Value judged" not in html


def test_evidence_without_a_reading_value_or_record() -> None:
    no_record = _station(scale=StageScale(0.1, 0.2, None, None))
    html = gauge.evidence(_gauge(Health.STALE, station=no_record))
    assert "<dd>2026-12-12 18:00 UTC (3 days ago" in html
    assert "Not recorded for this measure" in html
    assert "Not recorded" in gauge.evidence(
        _gauge(Health.STALE, station=_station(scale=None))
    )
    assert "No reading in the latest collection" in gauge.evidence(
        _gauge(Health.LATE, age=None)
    )


def test_station_details() -> None:
    html = gauge.station_details(_station())
    assert "<dt>River</dt><dd>River Test</dd>" in html
    assert "Easting 417990, northing 219610 (British National Grid)" in html
    assert "<dt>Status</dt><dd>Active</dd>" in html
    assert (
        'href="https://environment.data.gov.uk/flood-monitoring/id/stations/S1"' in html
    )
    bare = gauge.station_details(_station(river=None, grid=None))
    assert "River" not in bare
    assert "Grid reference" not in bare


def test_station_details_from_the_recorded_fixture() -> None:
    raw = json.loads((DATA / "stations-full-sample.json").read_text(encoding="utf-8"))
    stations, _ = parse_stations(raw)
    first = stations[0]
    html = gauge.station_details(first)
    assert f"<dd>{first.label}</dd>" in html
    assert first.reference in html


def test_values_from_the_api_are_escaped() -> None:
    station = _station(
        "<b>&", label="<script>alert(1)</script> & Co", river="River <i>&amp;"
    )
    page = gauge.gauge_page(
        _gauge(Health.STALE, station=station, series=((NOW, 1.0), (NOW, 1.1)))
    )
    assert "<script>alert" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; Co" in page
    assert "River &lt;i&gt;&amp;amp;" in page
    assert "<b>" not in page
    assert "stations/%3Cb%3E%26" in page


def test_a_full_window_of_hourly_readings_stays_small() -> None:
    station = _station()
    snaps = _hourly(station, 14 * 24, 0.5, age_hours=50)
    pages = gauge.build(_site([station], snaps))
    (html,) = pages.values()
    assert html.count("<tr>") > 14 * 24 - 50
    assert len(html.encode("utf-8")) < MAX_PAGE_BYTES


def test_format_age() -> None:
    assert gauge.format_age(timedelta(hours=1, minutes=30)) == "1 hour ago"
    assert gauge.format_age(timedelta(minutes=-5)) == "0 hours ago"
    assert gauge.format_age(timedelta(hours=47)) == "47 hours ago"
    assert gauge.format_age(timedelta(hours=48)) == "2 days ago"
    assert gauge.format_age(timedelta(days=1, hours=0)) == "24 hours ago"


def test_with_unit() -> None:
    assert gauge.with_unit(0.92, "m") == "0.92 m"
    assert gauge.with_unit(-0.0001, None) == "0"
    assert gauge.with_unit(2.0, "mASD") == "2 mASD"


def test_a_downstream_gauge_is_named_as_such() -> None:
    station = _station(qualifier="Downstream Stage")
    html = gauge.gauge_page(_gauge(Health.STALE, station=station))
    assert "<h1>Station One, downstream gauge</h1>" in html
    assert "<title>Station One, downstream gauge – Gaugewatch</title>" in html


def test_a_main_gauge_is_named_after_its_station() -> None:
    assert gauge.gauge_name(_gauge(Health.STALE)) == "Station One"
