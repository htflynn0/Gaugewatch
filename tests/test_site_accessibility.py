"""Tests for the accessibility and size checks, and for the built site against them."""

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from gaugewatch.models import Reading
from gaugewatch.parse import parse_readings, parse_stations
from gaugewatch.site.build import SiteInput, render, write_site
from gaugewatch.site.checks import (
    check_charts,
    check_headings,
    check_ids,
    check_images,
    check_lang,
    check_links,
    check_skip_link,
    check_svgs,
    check_tables,
    contrast_problems,
    page_problems,
    parse,
    site_problems,
    size_problems,
)
from gaugewatch.site.tokens import (
    AA_MINIMUM,
    CONTRAST_PAIRS,
    THEMES,
    contrast_ratio,
)
from gaugewatch.snapshots import Snapshot

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
DATA = Path(__file__).parent / "data" / "ea"

GOOD_PAGE = """<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><title>T</title></head><body>
<a class="gw-skip-link" href="#main">Skip</a>
<main id="main"><h1>Title</h1><h2>A</h2><h3>B</h3><h2>C</h2>
<img src="a.png" alt=""><br/>
<figure class="gw-chart-figure">
<svg class="gw-chart" role="img"><title>Chart</title><line/></svg>
<figcaption>Levels</figcaption>
<details><table><caption>Data</caption></table></details>
</figure>
<svg aria-hidden="true"></svg>
<a href="x.html">Text</a> <a href="y.html" aria-label="Y"></a>
<a href="z.html"><svg role="img"><title>Z</title></svg></a> <a name="anchor"></a>
<table aria-label="Unlabelled table"></table>
</main></body></html>
"""

# Problems the built pages have today, whose fixes live outside this ticket's files.
# The style guide's hand-drawn sample chart and map use aria-label instead of a
# <title>, and the sample chart has no figure or data table. Remove each line when
# the page is fixed: the test fails until this list matches exactly.


def _body(html: str) -> str:
    return f'<html lang="en"><body>{html}</body></html>'


def test_a_good_page_has_no_problems() -> None:
    assert page_problems("p.html", GOOD_PAGE) == []


def test_page_problems_name_the_page() -> None:
    assert page_problems("p.html", "<p>hi</p>") == [
        "p.html: no <html> element",
        "p.html: expected one <h1>, found 0",
        "p.html: no skip link (a.gw-skip-link)",
    ]


def test_the_parser_closes_open_elements_and_ignores_stray_end_tags() -> None:
    root = parse("<div><p>one<span>two</div></span><p>three &amp; four")
    (div, p) = [e for e in root.children if not isinstance(e, str)]
    assert div.tag == "div"
    assert div.text() == "onetwo"
    assert p.text() == "three & four"


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ('<html lang="en-GB"></html>', []),
        ("<html></html>", ["<html> has no lang"]),
        ('<html lang=" "></html>', ["<html> has no lang"]),
        ("<body></body>", ["no <html> element"]),
    ],
)
def test_lang(html: str, expected: list[str]) -> None:
    assert check_lang(parse(html)) == expected


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<h1>A</h1><h2>B</h2><h3>C</h3><h2>D</h2><h3>E</h3>", []),
        ("<h1>A</h1><h2>B</h2><h3>C</h3><h1>Z</h1>", ["expected one <h1>, found 2"]),
        (
            "<h2>B</h2>",
            [
                "expected one <h1>, found 0",
                "heading level skipped: <h2> 'B' after no heading",
            ],
        ),
        (
            "<h1>A</h1><h2>B</h2><h4> C </h4>",
            ["heading level skipped: <h4> 'C' after <h2>"],
        ),
    ],
)
def test_headings(html: str, expected: list[str]) -> None:
    assert check_headings(parse(html)) == expected


def test_images_need_alt() -> None:
    assert check_images(parse('<img src="a.png" alt=""><img src="b.png">')) == [
        "<img> 'b.png' has no alt"
    ]


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ('<svg role="img"><title>T</title></svg>', []),
        ('<svg aria-hidden="true"></svg>', []),
        (
            '<svg class="gw-map" aria-label="Map"></svg>',
            [
                '<svg class="gw-map"> has no role="img"',
                '<svg class="gw-map"> has no <title>',
            ],
        ),
        # A title on a child shape doesn't name the SVG.
        (
            '<svg id="s" role="img"><circle><title>Dot</title></circle></svg>',
            ['<svg id="s"> has no <title>'],
        ),
    ],
)
def test_svgs(html: str, expected: list[str]) -> None:
    assert check_svgs(parse(html)) == expected


CHART = '<svg class="gw-chart" role="img"><title>C</title></svg>'


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        (f'<figure class="gw-chart-figure">{CHART}<table></table></figure>', []),
        ('<figure class="gw-chart-figure"><table></table></figure>', []),
        ("<figure><img alt=''></figure>", []),
        (
            f'<figure class="gw-chart-figure">{CHART}</figure>',
            ['<figure class="gw-chart-figure"> has a chart but no <table>'],
        ),
        (
            f"<figure>{CHART}<table></table></figure>",
            ['<svg class="gw-chart"> is not inside <figure class="gw-chart-figure">'],
        ),
    ],
)
def test_charts(html: str, expected: list[str]) -> None:
    assert check_charts(parse(html)) == expected


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ('<a href="a">Text</a>', []),
        ('<a href="a"><span> Nested </span></a>', []),
        ('<a href="a" aria-label="A"></a>', []),
        ('<a href="a"><svg><title>A</title></svg></a>', []),
        ('<a name="anchor"></a>', []),
        ('<a href="a"> </a>', ["link to 'a' has no text"]),
        ('<a href="a" aria-label=" "></a>', ["link to 'a' has no text"]),
        ('<a href="a"><svg><title> </title></svg></a>', ["link to 'a' has no text"]),
    ],
)
def test_links(html: str, expected: list[str]) -> None:
    assert check_links(parse(html)) == expected


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<table><caption>C</caption><tr><td>1</td></tr></table>", []),
        ('<table aria-label="T"></table>', []),
        (
            "<table><tr><td>1</td></tr></table>",
            ["<table> has no <caption> or aria-label"],
        ),
        (
            '<table class="x" aria-label=""></table>',
            ['<table class="x"> has no <caption> or aria-label'],
        ),
    ],
)
def test_tables(html: str, expected: list[str]) -> None:
    assert check_tables(parse(html)) == expected


def test_ids_are_unique() -> None:
    assert check_ids(parse('<p id="a"></p><p id="b"><span id="a"></span></p>')) == [
        "duplicate id 'a'"
    ]
    assert check_ids(parse('<p id="a"></p><p></p>')) == []


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ('<a class="gw-skip-link" href="#main">S</a><main id="main"></main>', []),
        ("<main id='main'></main>", ["no skip link (a.gw-skip-link)"]),
        (
            '<a class="gw-skip-link" href="#content">S</a><main id="main"></main>',
            ["skip link target '#content' isn't on the page"],
        ),
        (
            '<a class="gw-skip-link" href="main.html">S</a><main id="main"></main>',
            ["skip link target 'main.html' isn't on the page"],
        ),
        (
            '<a class="gw-skip-link">S</a><main id="main"></main>',
            ["skip link target '' isn't on the page"],
        ),
    ],
)
def test_skip_link(html: str, expected: list[str]) -> None:
    assert check_skip_link(parse(html)) == expected


def test_site_problems_check_only_html_files() -> None:
    rendered = {"b.html": _body("<p></p>"), "a.css": "<p>", "index.html": GOOD_PAGE}
    assert site_problems(rendered) == [
        "b.html: expected one <h1>, found 0",
        "b.html: no skip link (a.gw-skip-link)",
    ]


# Contrast: moved here from test_site_tokens.py, one test per pair and theme.
@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize(
    ("foreground", "background", "kind"),
    CONTRAST_PAIRS,
    ids=[f"{f}-on-{b}" for f, b, _ in CONTRAST_PAIRS],
)
def test_every_colour_pair_meets_wcag_aa(
    theme: str, foreground: str, background: str, kind: str
) -> None:
    colours = THEMES[theme]
    ratio = contrast_ratio(colours[foreground], colours[background])
    assert ratio >= AA_MINIMUM[kind], f"{ratio:.2f}:1 in {theme}"  # type: ignore[index]


def test_the_design_tokens_have_no_contrast_problems() -> None:
    assert contrast_problems() == []


def test_contrast_problems_use_the_minimum_for_each_kind() -> None:
    # #767676 on white is 4.54:1; #949494 on white is 3.03:1.
    themes = {"t": {"grey": "#767676", "pale": "#949494", "white": "#FFFFFF"}}
    pairs = [
        ("grey", "white", "text"),
        ("pale", "white", "text"),
        ("pale", "white", "large-text"),
        ("pale", "white", "ui"),
        ("white", "white", "ui"),
    ]
    assert contrast_problems(pairs, themes) == [  # type: ignore[arg-type]
        "t: pale on white is 3.03:1, below 4.5:1 for text",
        "t: white on white is 1.00:1, below 3.0:1 for ui",
    ]


def test_size_problems() -> None:
    assert size_problems({"a.html": 300 * 1024, "font.woff2": 1024}) == []
    assert size_problems(
        {"a.html": 11, "b.html": 9, "big.woff2": 50},
        page_budget=10,
        site_budget=60,
    ) == [
        "a.html is 11 bytes, over the 10-byte page budget",
        "the site is 70 bytes, over the 60-byte budget",
    ]


def _fixture_site() -> SiteInput:
    stations, _ = parse_stations(
        json.loads((DATA / "stations-full-sample.json").read_text())
    )
    readings, _ = parse_readings(
        json.loads((DATA / "readings-latest-sample.json").read_text())
    )
    return SiteInput(
        built_at=NOW,
        snapshots=(Snapshot(NOW, tuple(readings)),),
        stations=tuple(stations),
        problems=(),
    )


def _flagged_site() -> SiteInput:
    """The recorded stations with a day of hourly readings, then three days of silence.

    The recorded readings are for other stations, so the fixture site alone judges
    nothing. Here every level gauge is flagged: the first far outside its record, the
    rest as silent, so both kinds of gauge page, with charts, are built and checked.
    """
    stations = _fixture_site().stations or ()
    measures = [m.measure_id for st in stations for m in st.measures]
    far_out = next(m for m in measures if "-level-stage-" in m)
    hourly = tuple(
        Snapshot(
            NOW + timedelta(hours=hour),
            tuple(
                Reading(
                    measure,
                    NOW + timedelta(hours=hour),
                    (100.0 if measure == far_out else 0.5) + hour / 100,
                )
                for measure in measures
            ),
        )
        for hour in range(24)
    )
    silent = Snapshot(NOW + timedelta(days=4), hourly[-1].readings)
    return SiteInput(
        built_at=silent.taken_at,
        snapshots=(*hourly, silent),
        stations=stations,
        problems=(),
    )


def _empty_site() -> SiteInput:
    return SiteInput(built_at=NOW, snapshots=(), stations=None, problems=())


SITES: dict[str, Callable[[], SiteInput]] = {
    "fixtures": _fixture_site,
    "flagged": _flagged_site,
    "empty": _empty_site,
}


@pytest.mark.parametrize("name", SITES)
def test_every_built_page_passes_the_checks(name: str) -> None:
    # render() discovers every page module, so new pages are checked automatically.
    rendered = render(SITES[name]())
    assert any(path.endswith(".html") for path in rendered)
    assert site_problems(rendered) == []


@pytest.mark.parametrize("name", SITES)
def test_the_built_site_is_within_the_size_budget(name: str, tmp_path: Path) -> None:
    write_site(render(SITES[name]()), tmp_path)
    sizes = {
        path.relative_to(tmp_path).as_posix(): path.stat().st_size
        for path in tmp_path.rglob("*")
        if path.is_file()
    }
    assert "index.html" in sizes
    assert size_problems(sizes) == []
