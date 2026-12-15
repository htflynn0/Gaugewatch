import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta, timezone
from itertools import pairwise

import pytest

from gaugewatch.site import charts
from gaugewatch.site.charts import (
    data_table,
    line_chart,
    nice_ticks,
    split_at_gaps,
    x_ticks,
)

SVG = "{http://www.w3.org/2000/svg}"
START = datetime(2026, 12, 14, tzinfo=UTC)
# A viewBox whose plot area is exactly 100 x 100, from (48, 24) to (148, 124).
SIZE = {
    "width": charts.MARGIN_LEFT + 100 + charts.MARGIN_RIGHT,
    "height": charts.MARGIN_TOP + 100 + charts.MARGIN_BOTTOM,
}


def hourly(
    values: list[float], start: datetime = START
) -> list[tuple[datetime, float]]:
    return [(start + timedelta(hours=h), v) for h, v in enumerate(values)]


def chart(points: list[tuple[datetime, float]], **kwargs: object) -> ET.Element:
    options: dict[str, object] = {"title": "T", "description": "D", **SIZE, **kwargs}
    return parse(line_chart(points, **options))  # type: ignore[arg-type]


def parse(markup: str) -> ET.Element:
    # Parses markup this module just generated, never outside input.
    return ET.fromstring(markup)  # noqa: S314


def by_class(root: ET.Element, cls: str) -> list[ET.Element]:
    return [el for el in root.iter() if el.get("class") == cls]


def path_coords(path: ET.Element) -> list[tuple[float, float]]:
    numbers = re.findall(r"(-?[\d.]+),(-?[\d.]+)", path.get("d", ""))
    return [(float(x), float(y)) for x, y in numbers]


# Values 1 to 9 over hours 0 to 10: padded, the value axis runs 0 to 10 in steps of 2,
# so a value v sits at y = 124 - 10 v, and hour h at x = 48 + 10 h.
RISING = hourly([1 + 0.8 * h for h in range(11)])


# nice_ticks


@pytest.mark.parametrize(
    ("low", "high", "count", "expected"),
    [
        (0, 1, 5, [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]),
        (1, 0, 5, [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]),
        (0.27, 0.53, 5, [0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55]),
        (-3, 7, 5, [-4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0]),
        (0, 1000, 5, [0.0, 200.0, 400.0, 600.0, 800.0, 1000.0]),
        (0, 4, 5, [0.0, 1.0, 2.0, 3.0, 4.0]),
        (0, 16, 5, [0.0, 5.0, 10.0, 15.0, 20.0]),
        (0, 8, 2, [0.0, 10.0]),
        (0, 0.3, 4, [0.0, 0.1, 0.2, 0.3]),
        (0.5, 3, 1, [0.0, 2.0, 4.0]),
        (5, 5, 5, [5]),
    ],
)
def test_nice_ticks(low: float, high: float, count: int, expected: list[float]) -> None:
    assert nice_ticks(low, high, count) == expected


def test_nice_ticks_never_show_negative_zero() -> None:
    ticks = nice_ticks(-0.1, 0.3)
    assert "-0.0" not in [str(t) for t in ticks]


# x_ticks


def test_x_ticks_for_fourteen_days_are_every_other_midnight() -> None:
    start = START.timestamp()
    ticks = x_ticks(start, start + 14 * 86400, 7)
    # Two-day steps count from the Unix epoch, so they fall on odd days here.
    assert [label for _, label in ticks] == [
        "15 Dec",
        "17 Dec",
        "19 Dec",
        "21 Dec",
        "23 Dec",
        "25 Dec",
        "27 Dec",
    ]
    assert all(when.hour == 0 and when.tzinfo is UTC for when, _ in ticks)


def test_x_ticks_within_a_day_show_hours_and_date_at_midnight() -> None:
    start = (START - timedelta(hours=6)).timestamp()
    ticks = x_ticks(start, start + 12 * 3600, 4)
    assert [label for _, label in ticks] == [
        "18:00",
        "21:00",
        "14 Dec",
        "03:00",
        "06:00",
    ]


def test_x_ticks_cross_the_new_year() -> None:
    start = datetime(2026, 12, 31, 12, tzinfo=UTC).timestamp()
    ticks = x_ticks(start, start + 86400, 1)
    assert [label for _, label in ticks] == ["1 Jan"]


def test_x_ticks_fall_back_to_the_largest_step_for_very_long_spans() -> None:
    start = START.timestamp()
    ticks = x_ticks(start, start + 20 * 365 * 86400, 2)
    steps = {(b[0] - a[0]) for a, b in pairwise(ticks)}
    assert steps == {timedelta(hours=8736)}


# split_at_gaps


def test_split_at_gaps_breaks_at_missing_hours() -> None:
    series = hourly([1, 2, 3]) + hourly([4, 5], START + timedelta(hours=6))
    segments = split_at_gaps(series)
    assert [[v for _, v in seg] for seg in segments] == [[1, 2, 3], [4, 5]]


def test_split_at_gaps_keeps_a_step_of_exactly_twice_the_usual() -> None:
    series = hourly([1, 2]) + hourly([3], START + timedelta(hours=3))
    assert len(split_at_gaps(series)) == 1


def test_split_at_gaps_uses_the_series_own_interval() -> None:
    quarter_hours = [(START + timedelta(minutes=15 * i), 1.0) for i in range(8)]
    assert len(split_at_gaps(quarter_hours)) == 1
    with_gap = quarter_hours + [(START + timedelta(hours=3), 1.0)]
    assert len(split_at_gaps(with_gap)) == 2


def test_split_at_gaps_of_empty_and_repeated_times() -> None:
    assert split_at_gaps([]) == []
    assert split_at_gaps([(START, 1.0), (START, 2.0)]) == [[(START, 1.0), (START, 2.0)]]


# line_chart: geometry


def test_points_scale_to_known_coordinates() -> None:
    root = chart(RISING)
    (path,) = by_class(root, "gw-chart-line")
    expected = [(48 + 10 * h, 124 - 10 * (1 + 0.8 * h)) for h in range(11)]
    flat = [n for xy in path_coords(path) for n in xy]
    assert flat == pytest.approx([n for xy in expected for n in xy])
    assert path.get("d", "").startswith("M48,114 L58,106 L68,98")
    assert path.get("fill") == "none"


def test_y_ticks_label_round_values_on_grid_lines() -> None:
    root = chart(RISING)
    grid = by_class(root, "gw-chart-grid")
    assert [float(line.get("y1", "")) for line in grid] == [124, 104, 84, 64, 44, 24]
    labels = [el.text for el in by_class(root, "gw-chart-label")]
    assert labels[:6] == ["0", "2", "4", "6", "8", "10"]


def test_y_tick_labels_have_the_steps_decimal_places() -> None:
    root = chart(hourly([0.31, 0.42, 0.55]))
    labels = [el.text for el in by_class(root, "gw-chart-label")]
    assert labels[:8] == [
        "0.25",
        "0.30",
        "0.35",
        "0.40",
        "0.45",
        "0.50",
        "0.55",
        "0.60",
    ]


def test_x_ticks_sit_at_their_times() -> None:
    root = chart(RISING)
    texts = {
        el.text: float(el.get("x", ""))
        for el in by_class(root, "gw-chart-label")
        if el.get("text-anchor") == "middle"
    }
    assert texts == {"14 Dec": 48, "06:00": 108}


def test_axes_frame_the_plot_area() -> None:
    root = chart(RISING)
    axes = [
        (a.get("x1"), a.get("y1"), a.get("x2"), a.get("y2"))
        for a in by_class(root, "gw-chart-axis")
    ]
    assert ("48", "24", "48", "124") in axes
    assert ("48", "124", "148", "124") in axes


def test_gaps_split_the_line_into_paths() -> None:
    series = hourly([1, 2, 3]) + hourly([4, 5], START + timedelta(hours=6))
    paths = by_class(chart(series), "gw-chart-line")
    assert [len(path_coords(p)) for p in paths] == [3, 2]
    first_end, second_start = path_coords(paths[0])[-1], path_coords(paths[1])[0]
    assert second_start[0] - first_end[0] == pytest.approx(100 * 4 / 7, abs=0.01)


def test_lone_reading_between_gaps_is_drawn_as_a_dot() -> None:
    series = hourly([1, 2, 3, 4]) + hourly([5], START + timedelta(hours=8))
    paths = by_class(chart(series), "gw-chart-line")
    assert paths[-1].get("d", "").endswith(" h0")
    assert paths[-1].get("stroke-linecap") == "round"


def test_band_is_drawn_behind_the_line_at_its_values() -> None:
    root = chart(RISING, band=(6, 2))
    (band,) = by_class(root, "gw-chart-band")
    assert band.attrib == {
        "class": "gw-chart-band",
        "x": "48",
        "y": "64",
        "width": "100",
        "height": "40",
    }
    order = [el.get("class") for el in root]
    assert order.index("gw-chart-band") < order.index("gw-chart-line")


def test_band_widens_the_value_axis() -> None:
    root = chart(hourly([4, 5, 6]), band=(0, 20))
    grid = [float(line.get("y1", "")) for line in by_class(root, "gw-chart-grid")]
    labels = [el.text for el in by_class(root, "gw-chart-label")][: len(grid)]
    assert labels[0] == "-5" and labels[-1] == "25"


def test_latest_marker_sits_on_its_reading() -> None:
    root = chart(RISING, latest=RISING[-1], unit="m")
    (marker,) = by_class(root, "gw-chart-latest")
    assert (marker.get("cx"), marker.get("cy")) == ("148", "34")
    assert marker.findtext(f"{SVG}title") == "Latest: 9 m at 2026-12-14 10:00 UTC"


def test_latest_outside_the_series_widens_both_axes() -> None:
    series = hourly([1, 2, 3, 4, 5])
    root = chart(series, latest=(START + timedelta(hours=10), 9.0))
    (marker,) = by_class(root, "gw-chart-latest")
    assert (marker.get("cx"), marker.get("cy")) == ("148", "34")
    (path,) = by_class(root, "gw-chart-line")
    assert path_coords(path)[-1] == (88, 74)
    assert marker.findtext(f"{SVG}title") == "Latest: 9 at 2026-12-14 10:00 UTC"


# line_chart: edge cases


def test_empty_series_says_no_readings() -> None:
    root = chart([], latest=(START, 1.0))
    assert [el.text for el in by_class(root, "gw-chart-label")] == ["No readings"]
    assert by_class(root, "gw-chart-line") == []
    assert root.get("role") == "img"


def test_single_point_is_centred_and_dotted() -> None:
    root = chart([(START, 5.0)])
    (path,) = by_class(root, "gw-chart-line")
    assert path.get("d") == "M98,74 h0"
    labels = [el.text for el in by_class(root, "gw-chart-label")]
    assert labels[:7] == ["4.4", "4.6", "4.8", "5.0", "5.2", "5.4", "5.6"]
    assert "13 Dec" not in labels and "23:00" in labels and "14 Dec" in labels


def test_flat_series_is_a_level_line_inside_the_plot() -> None:
    root = chart(hourly([0.3] * 5))
    (path,) = by_class(root, "gw-chart-line")
    ys = {y for _, y in path_coords(path)}
    assert len(ys) == 1
    assert 24 < ys.pop() < 124


def test_points_are_sorted_and_converted_to_utc() -> None:
    plus_one = timezone(timedelta(hours=1))
    shuffled = [RISING[3], RISING[0], RISING[10]]
    shuffled[1] = (RISING[0][0].astimezone(plus_one), RISING[0][1])
    (path,) = by_class(chart(shuffled), "gw-chart-line")
    assert [x for x, _ in path_coords(path)] == [48, 78, 148]


def test_naive_times_are_refused() -> None:
    with pytest.raises(ValueError, match="no time zone"):
        line_chart([(datetime(2026, 12, 14), 1.0)], title="T", description="D")
    with pytest.raises(ValueError, match="no time zone"):
        line_chart(RISING, title="T", description="D", latest=(datetime(2026, 1, 1), 1))
    with pytest.raises(ValueError, match="no time zone"):
        data_table([(datetime(2026, 12, 14), 1.0)], caption="C")


# line_chart: markup


def test_svg_is_labelled_for_screen_readers() -> None:
    svg = line_chart(
        RISING, title="River Exe at Thorverton", description="Hourly levels", unit="m"
    )
    root = parse(svg)
    assert root.tag == f"{SVG}svg"
    assert root.get("class") == "gw-chart"
    assert root.get("role") == "img"
    assert root.get("viewBox") == "0 0 640 240"
    assert root.get("aria-labelledby") == "gw-chart-title gw-chart-desc"
    assert root.findtext(f"{SVG}title") == "River Exe at Thorverton"
    assert root.find(f"{SVG}title").get("id") == "gw-chart-title"  # type: ignore[union-attr]
    assert root.findtext(f"{SVG}desc") == "Hourly levels"
    labels = [el.text for el in by_class(root, "gw-chart-label")]
    assert "m" in labels and "UTC" in labels


def test_chart_id_sets_unique_ids() -> None:
    root = chart(RISING, chart_id="exe")
    assert root.get("aria-labelledby") == "exe-title exe-desc"
    assert root.find(f"{SVG}desc").get("id") == "exe-desc"  # type: ignore[union-attr]


def test_text_is_escaped() -> None:
    nasty = "<b>Mill & \"Weir\" 'Pool'</b>"
    root = chart(RISING, title=nasty, description=nasty, unit=nasty, chart_id='a"b')
    assert root.findtext(f"{SVG}title") == nasty
    assert root.findtext(f"{SVG}desc") == nasty
    assert nasty in [el.text for el in by_class(root, "gw-chart-label")]
    empty = chart([], title=nasty)
    assert empty.findtext(f"{SVG}title") == nasty


def test_svg_has_no_colours_and_only_known_classes() -> None:
    svg = line_chart(
        RISING, title="T", description="D", band=(2, 6), latest=RISING[-1], unit="m"
    )
    assert re.findall(r'fill="([^"]*)"', svg) == ["none"]
    assert "stroke=" not in svg
    assert "#" not in svg and "rgb" not in svg and "style=" not in svg
    classes = set(re.findall(r'class="([^"]*)"', svg))
    assert classes == {
        "gw-chart",
        "gw-chart-line",
        "gw-chart-band",
        "gw-chart-latest",
        "gw-chart-axis",
        "gw-chart-grid",
        "gw-chart-label",
    }


def test_coordinates_have_at_most_two_decimals() -> None:
    points = [(START + timedelta(minutes=7 * i), i / 3) for i in range(50)]
    svg = line_chart(points, title="T", description="D", band=(0.1, 9.9))
    coordinates = re.findall(r'\b(?:x|y|x1|y1|x2|y2|cx|cy|width|height)="([^"]*)"', svg)
    coordinates += re.findall(r"-?\d+\.?\d*", " ".join(re.findall(r'd="([^"]*)"', svg)))
    assert coordinates
    assert all(re.fullmatch(r"-?\d+(\.\d{1,2})?", c) for c in coordinates)


def test_compact_number_format() -> None:
    assert charts._num(100.0) == "100"
    assert charts._num(100, 0) == "100"
    assert charts._num(-0.001) == "0"
    assert charts._num(1.005, 3) == "1.005"
    assert charts._num(2.50) == "2.5"


def test_fourteen_days_of_hourly_readings() -> None:
    points = hourly([0.5 + (h % 24) / 100 for h in range(14 * 24)])
    svg = line_chart(points, title="T", description="D", band=(0.2, 0.9))
    root = parse(svg)
    (path,) = by_class(root, "gw-chart-line")
    assert len(path_coords(path)) == 14 * 24
    dates = [
        el.text
        for el in by_class(root, "gw-chart-label")
        if el.get("text-anchor") == "middle"
    ]
    assert dates == [
        "15 Dec",
        "17 Dec",
        "19 Dec",
        "21 Dec",
        "23 Dec",
        "25 Dec",
        "27 Dec",
    ]


# data_table


def test_data_table_lists_readings_in_utc_and_time_order() -> None:
    plus_one = timezone(timedelta(hours=1))
    points = [(START + timedelta(hours=1), 0.25), (START.astimezone(plus_one), 1 / 3)]
    html = data_table(points, caption="Levels & flows", unit="m")
    root = parse(html)
    assert root.findtext("caption") == "Levels & flows"
    headers = root.findall("thead/tr/th")
    assert [h.text for h in headers] == ["Time (UTC)", "Value (m)"]
    assert {h.get("scope") for h in headers} == {"col"}
    rows = [[td.text for td in tr] for tr in root.findall("tbody/tr")]
    assert rows == [["2026-12-14 00:00", "0.333"], ["2026-12-14 01:00", "0.250"]]


def test_data_table_without_unit_or_readings() -> None:
    root = parse(data_table([], caption="<None>"))
    assert root.findtext("caption") == "<None>"
    assert [h.text for h in root.findall("thead/tr/th")] == ["Time (UTC)", "Value"]
    (cell,) = root.findall("tbody/tr/td")
    assert (cell.text, cell.get("colspan")) == ("No readings", "2")
