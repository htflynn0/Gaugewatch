"""Tests for gaugewatch.site.map: geometry, draw order, links and markup."""

import re
import xml.etree.ElementTree as ET

import pytest

from gaugewatch.site.map import (
    ENGLAND_BOUNDS,
    HEALTHS,
    MapPoint,
    gauge_map,
    map_summary,
    projection,
)

SVG = "{http://www.w3.org/2000/svg}"


def _parse(svg: str) -> ET.Element:
    # Our own output, not untrusted input.
    return ET.fromstring(svg)  # noqa: S314


def _dots(svg: str) -> list[ET.Element]:
    return list(_parse(svg).iter(f"{SVG}circle"))


def _path_dots(svg: str) -> list[tuple[str, float, float]]:
    """The unflagged dots, read back from each path's ``M x y h0`` moves."""
    found = []
    for path in _parse(svg).iter(f"{SVG}path"):
        health = (path.get("class") or "").removeprefix("gw-map-dots gw-")
        for x, y in re.findall(r"M([\d.]+) ([\d.]+)h0", path.get("d") or ""):
            found.append((health, float(x), float(y)))
    return found


def _point(
    easting: float = 400_000,
    northing: float = 300_000,
    health: str = "healthy",
    label: str = "Gauge",
    href: str | None = None,
) -> MapPoint:
    return MapPoint(easting, northing, health, label, href)


def _map(points: list[MapPoint], width: float = 600) -> str:
    return gauge_map(points, title="Gauges", description="A map.", width=width)


# --- projection ---------------------------------------------------------------------

# Two points 300 km apart east-west and 600 km north-south. The margin is 3% of the
# larger span (18 km), so the bounds are 82,000-418,000 E and 82,000-718,000 N, and
# at a width of 600 the scale is 600 / 336,000 = 1/560 SVG units per metre.
SOUTH_WEST = _point(100_000, 100_000, label="south-west")
NORTH_EAST = _point(400_000, 700_000, label="north-east")


def test_known_points_land_on_known_coordinates() -> None:
    project = projection([SOUTH_WEST, NORTH_EAST], width=600)
    assert project.scale == pytest.approx(1 / 560)
    assert project(100_000, 100_000) == (32.1, 1103.6)
    assert project(400_000, 700_000) == (567.9, 32.1)


def test_north_is_up() -> None:
    project = projection([SOUTH_WEST, NORTH_EAST])
    _, y_south = project(250_000, 200_000)
    _, y_north = project(250_000, 600_000)
    assert y_north < y_south


def test_east_is_right() -> None:
    project = projection([SOUTH_WEST, NORTH_EAST])
    x_west, _ = project(200_000, 400_000)
    x_east, _ = project(300_000, 400_000)
    assert x_west < x_east


def test_the_aspect_ratio_matches_the_data() -> None:
    project = projection([SOUTH_WEST, NORTH_EAST], width=600)
    assert project.width == 600
    assert project.height == 1135.7  # 636,000 m tall at 1/560
    assert project.width / project.height == pytest.approx(336_000 / 636_000, 1e-4)


def test_the_svg_viewbox_matches_the_projection() -> None:
    root = _parse(_map([SOUTH_WEST, NORTH_EAST]))
    assert root.get("viewBox") == "0 0 600 1135.7"


def test_the_scale_is_linear() -> None:
    project = projection([SOUTH_WEST, NORTH_EAST], width=560)
    # At a width of 560 the scale is 1/600, so 60 km is 100 units on either axis.
    x0, y0 = project(200_000, 200_000)
    x1, y1 = project(260_000, 260_000)
    assert (x1 - x0, y0 - y1) == pytest.approx((100, 100))


def test_a_single_point_gets_the_minimum_margin() -> None:
    project = projection([_point(300_000, 300_000)], width=100)
    # 2 km either side: a 4 km square, centred.
    assert (project.width, project.height) == (100, 100)
    assert project(300_000, 300_000) == (50, 50)


def test_no_points_fall_back_to_england() -> None:
    low_e, low_n, high_e, high_n = ENGLAND_BOUNDS
    project = projection([], width=530)
    assert project(low_e, high_n) == (0, 0)
    assert project(high_e, low_n) == (530, 660)


@pytest.mark.parametrize("width", [0, -10])
def test_the_width_must_be_positive(width: float) -> None:
    with pytest.raises(ValueError, match="width must be positive"):
        projection([], width=width)


def test_every_dot_lies_inside_the_viewbox() -> None:
    points = [
        _point(e, n, health=h)
        for e, n in [(134_000, 11_000), (655_000, 657_000)]
        for h in ("healthy", "stale")
    ]
    svg = _map(points)
    root = _parse(svg)
    _, _, width, height = map(float, (root.get("viewBox") or "").split())
    positions = [(float(d.get("cx", "")), float(d.get("cy", ""))) for d in _dots(svg)]
    positions += [(x, y) for _, x, y in _path_dots(svg)]
    assert len(positions) == 4
    for x, y in positions:
        assert 0 < x < width
        assert 0 < y < height


# --- dots ---------------------------------------------------------------------------


def test_flagged_dots_are_drawn_after_healthy_ones() -> None:
    points = [
        _point(label="a", health="late", href="a.html"),
        _point(100_000, 100_000, label="b"),
        _point(label="c", health="out-of-range", href="c.html"),
        _point(label="d", health="unknown"),
        _point(label="e", health="stale", href="e.html"),
        _point(200_000, 200_000, label="f"),
    ]
    svg = _map(points)
    # Unflagged dots come first, as one path per health, keeping input order...
    assert [h for h, _, _ in _path_dots(svg)] == ["healthy", "healthy", "unknown"]
    healthy = [(x, y) for h, x, y in _path_dots(svg) if h == "healthy"]
    assert healthy[0][0] < healthy[1][0]  # b (further west) before f
    # ...then the flagged circles, on top, in input order.
    assert svg.rindex("<path") < svg.index("<circle")
    assert [dot.get("data-label") for dot in _dots(svg)] == ["a", "c", "e"]


def test_flagged_dots_are_larger() -> None:
    root = _parse(_map([_point(health="stale"), _point(health="healthy")]))
    (circle,) = root.iter(f"{SVG}circle")
    (path,) = root.iter(f"{SVG}path")
    # A round-capped zero-length stroke is a dot of radius stroke-width / 2.
    assert float(circle.get("r", "")) > float(path.get("stroke-width", "")) / 2


@pytest.mark.parametrize("health", HEALTHS)
def test_each_dot_has_the_shared_classes_and_data(health: str) -> None:
    svg = _map([_point(health=health, label="Kew Bridge")])
    if MapPoint(0, 0, health, "x").flagged:
        (dot,) = _dots(svg)
        assert dot.get("class") == f"gw-map-dot gw-{health}"
        assert dot.get("data-health") == health
        assert dot.get("data-label") == "Kew Bridge"
        assert dot.findtext(f"{SVG}title") == "Kew Bridge"
    else:
        (path,) = _parse(svg).iter(f"{SVG}path")
        assert path.get("class") == f"gw-map-dots gw-{health}"
        assert [h for h, _, _ in _path_dots(svg)] == [health]
        assert _dots(svg) == []


def test_the_svg_carries_no_colours() -> None:
    svg = _map([_point(health=h) for h in HEALTHS])
    # Only geometry: fill="none" on the paths, never a colour or inline style.
    assert re.findall(r'\bfill="([^"]*)"', svg) == ["none", "none"]
    assert not re.search(r'\bstroke="|style=|#[0-9a-fA-F]{3}|rgb\(', svg)


def test_dots_with_a_page_link_to_it() -> None:
    root = _parse(
        _map([_point(label="a"), _point(label="b", health="late", href="g/b.html")])
    )
    links = list(root.iter(f"{SVG}a"))
    assert len(links) == 1
    assert links[0].get("href") == "g/b.html"
    circle = links[0].find(f"{SVG}circle")
    assert circle is not None
    assert circle.get("data-label") == "b"


def test_an_unknown_health_is_rejected() -> None:
    with pytest.raises(ValueError, match="health must be one of"):
        _point(health="broken")


def test_flagged_means_any_health_but_healthy_or_unknown() -> None:
    flagged = {h for h in HEALTHS if _point(health=h).flagged}
    assert flagged == {"late", "stale", "out-of-range"}


# --- markup -------------------------------------------------------------------------


def test_the_svg_is_an_accessible_image() -> None:
    svg = gauge_map(
        [_point()], title="Level gauges", description="1 gauge.", id_prefix="m1"
    )
    root = _parse(svg)
    assert root.tag == f"{SVG}svg"
    assert root.get("class") == "gw-map"
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "m1-title m1-desc"
    title, desc = root[0], root[1]
    assert (title.tag, title.get("id"), title.text) == (
        f"{SVG}title",
        "m1-title",
        "Level gauges",
    )
    assert (desc.tag, desc.get("id"), desc.text) == (
        f"{SVG}desc",
        "m1-desc",
        "1 gauge.",
    )


def test_labels_and_links_are_escaped() -> None:
    label = '<b>Tom\'s "Weir"</b> & Mill\x01'
    href = 'g.html?a=1&b="2"'
    svg = gauge_map(
        [_point(label=label, health="late", href=href)],
        title="A & B <map>",
        description="x < y",
    )
    assert "<b>" not in svg
    root = _parse(svg)
    (dot,) = root.iter(f"{SVG}circle")
    clean = label.removesuffix("\x01")
    assert dot.get("data-label") == clean
    assert dot.findtext(f"{SVG}title") == clean
    assert next(root.iter(f"{SVG}a")).get("href") == href
    assert root[0].text == "A & B <map>"
    assert root[1].text == "x < y"


def test_an_empty_map_is_valid_and_has_no_dots() -> None:
    svg = _map([])
    root = _parse(svg)
    assert _dots(svg) == []
    assert root.get("viewBox") == "0 0 600 747.2"  # England's 530 x 660 km


def test_output_is_deterministic_and_rounded() -> None:
    points = [
        _point(123_456.789, 234_567.891),
        _point(345_678.9, 456_789.1, health="stale"),
    ]
    svg = _map(points)
    assert svg == _map(points)
    numbers = re.findall(r'(?:cx|cy|r|stroke-width)="([^"]+)"', svg)
    numbers += [n for _, x, y in _path_dots(svg) for n in (str(x), str(y))]
    numbers += re.findall(r"M([\d.]+) ([\d.]+)h0", svg)[0]
    assert len(numbers) >= 6
    assert all(re.fullmatch(r"\d+(\.\d)?", n) for n in numbers)


def test_a_large_map_stays_compact() -> None:
    points = [
        _point(
            134_000 + i * 130,
            11_000 + (i * 7919) % 646_000,
            health="healthy" if i % 10 else "late",
            label=f"Gauge number {i:04d}",
            href=None if i % 10 else f"g/{i:04d}.html",
        )
        for i in range(4_000)
    ]
    svg = _map(points)
    assert len(_dots(svg)) == 400
    assert len(_path_dots(svg)) == 3_600
    # The PRD's budget is 300 KB a page; the map must leave room for the rest.
    # About 15 bytes per healthy dot and 190 per flagged one: about 130 KB here.
    assert len(svg.encode()) < 150_000


# --- summary ------------------------------------------------------------------------


def test_the_summary_counts_by_health_in_a_fixed_order() -> None:
    points = [
        _point(health="stale"),
        _point(health="healthy"),
        _point(health="healthy"),
        _point(health="unknown"),
        _point(health="out-of-range"),
    ]
    assert map_summary(points) == (
        "5 gauges: 2 healthy, 1 flagged as stale, 1 flagged as out of range, "
        "1 of unknown health."
    )


def test_the_summary_of_one_gauge() -> None:
    assert map_summary([_point(health="late")]) == "1 gauge: 1 flagged as late."


def test_the_summary_uses_thousands_separators() -> None:
    assert map_summary([_point()] * 1_234) == "1,234 gauges: 1,234 healthy."


def test_the_summary_of_no_gauges() -> None:
    assert map_summary([]) == "No gauges to plot."
