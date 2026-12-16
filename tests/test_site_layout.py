"""Tests for the page shell, the generated stylesheet and the style guide."""

import re
from datetime import UTC, datetime
from html import escape
from html.parser import HTMLParser
from pathlib import Path

import pytest

from gaugewatch.site import layout
from gaugewatch.site.build import ASSETS, SiteInput, render
from gaugewatch.site.pages import stylesheet
from gaugewatch.site.tokens import (
    DARK,
    FONT_FACES,
    FONTS,
    HEALTH_STATES,
    LIGHT,
    SPACING,
    TYPE_SCALE,
)

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
EMPTY = SiteInput(built_at=NOW, snapshots=(), stations=None, problems=())
VOID = {"meta", "link", "br", "hr", "img", "input", "source", "wbr"}
SVG_SELF_CLOSING = {"line", "rect", "polyline", "circle", "path"}

SHARED_CLASSES = [
    *(f"gw-{state}" for state in HEALTH_STATES),
    "gw-chart",
    "gw-chart-line",
    "gw-chart-band",
    "gw-chart-latest",
    "gw-chart-axis",
    "gw-chart-grid",
    "gw-chart-label",
    "gw-map",
    "gw-map-dot",
]


class _Nesting(HTMLParser):
    """Check that every element is closed, in order."""

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: object) -> None:
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: object) -> None:
        pass

    def handle_endtag(self, tag: str) -> None:
        assert self.stack, f"</{tag}> closes nothing"
        assert self.stack.pop() == tag, f"</{tag}> closes the wrong element"


def assert_well_formed(html: str) -> None:
    parser = _Nesting()
    parser.feed(html)
    parser.close()
    assert parser.stack == []


# The page shell


def test_page_is_a_complete_document_with_landmarks() -> None:
    html = layout.page("Method", "<p>Body</p>", current="method.html")
    assert_well_formed(html)
    assert html.startswith('<!DOCTYPE html>\n<html lang="en-GB">')
    assert (
        '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
    )
    assert "<title>Method – Gaugewatch</title>" in html
    assert (
        f'<meta name="description" content="{escape(layout.DEFAULT_DESCRIPTION)}"'
        in html
    )
    assert '<link rel="stylesheet" href="style.css">' in html
    assert '<a class="gw-skip-link" href="#main">' in html
    assert html.index("gw-skip-link") < html.index("<header")
    assert '<nav class="gw-nav" aria-label="Site">' in html
    assert '<main id="main">' in html
    assert "<footer" in html
    assert "<p>Body</p>" in html
    assert '<a href="index.html">Overview</a>' in html
    assert '<a href="method.html" aria-current="page">Method</a>' in html


def test_page_footer_carries_the_licence_and_not_endorsed_note() -> None:
    html = layout.page("X", "")
    footer = html[html.index("<footer") :]
    assert (
        "Uses Environment Agency flood and river level data from the real-time data "
        "API (Beta), licensed under the "
        '<a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/'
        'version/3/">Open Government Licence v3.0</a>. '
        "Gaugewatch is not endorsed by the Environment Agency."
    ) in footer


def test_page_links_relative_to_the_root_for_pages_in_folders() -> None:
    html = layout.page("Gauge", "", path_to_root="../")
    assert '<link rel="stylesheet" href="../style.css">' in html
    assert '<script defer src="../assets/site.js"></script>' in html
    assert '<a class="gw-site-name" href="../index.html">Gaugewatch</a>' in html
    assert '<a href="../method.html">Method</a>' in html
    assert "aria-current" not in html


def test_page_escapes_inserted_text_but_not_the_body() -> None:
    html = layout.page(
        "<Tees> & Co",
        "<p><b>bold</b></p>",
        description='say "hi" <now>',
        path_to_root='"><x',
    )
    assert "<title>&lt;Tees&gt; &amp; Co – Gaugewatch</title>" in html
    assert 'content="say &quot;hi&quot; &lt;now&gt;"' in html
    assert 'href="&quot;&gt;&lt;xstyle.css"' in html
    assert "<p><b>bold</b></p>" in html


def test_the_home_title_is_just_the_site_name() -> None:
    assert "<title>Gaugewatch</title>" in layout.page("Gaugewatch", "")


# Helpers


def test_headline_number_escapes_and_has_an_optional_note_and_health() -> None:
    plain = layout.headline_number("1,204", "gauges <read>")
    assert_well_formed(plain)
    assert '<span class="gw-figure-value">1,204</span>' in plain
    assert "gauges &lt;read&gt;" in plain
    assert "gw-figure-note" not in plain
    full = layout.headline_number(
        "9", "flagged", note="At 18:00 & later", health="stale"
    )
    assert '<span class="gw-figure-value gw-stale">9</span>' in full
    assert '<span class="gw-figure-note">At 18:00 &amp; later</span>' in full


def test_callout_has_an_optional_escaped_title() -> None:
    assert (
        layout.callout("<p>x</p>") == '<aside class="gw-callout">\n<p>x</p>\n</aside>'
    )
    titled = layout.callout("<p>x</p>", title="Note & caveat")
    assert '<p class="gw-callout-title">Note &amp; caveat</p>' in titled


def test_health_badge_and_class() -> None:
    assert (
        layout.health_badge("out-of-range", "Far <outside>")
        == '<span class="gw-badge gw-out-of-range">Far &lt;outside&gt;</span>'
    )
    with pytest.raises(ValueError, match="unknown health state 'broken'"):
        layout.health_class("broken")
    with pytest.raises(ValueError, match="unknown health state"):
        layout.headline_number("1", "x", health="red")


# The stylesheet


def _custom_properties(block: str) -> dict[str, str]:
    return dict(re.findall(r"--gw-([\w-]+): ([^;]+);", block))


def test_the_stylesheet_page_returns_style_css() -> None:
    assert stylesheet.build(EMPTY) == {"style.css": stylesheet.stylesheet()}


def test_the_stylesheet_declares_both_themes_from_the_tokens() -> None:
    css = stylesheet.stylesheet()
    root = css[css.index(":root {") : css.index("@media (prefers-color-scheme: dark)")]
    dark = css[
        css.index("@media (prefers-color-scheme: dark)") : css.index("@media print")
    ]
    declared = _custom_properties(root)
    for name, colour in LIGHT.items():
        assert declared[name] == colour
    for name, size in TYPE_SCALE.items():
        assert declared[f"size-{name}"] == size
    for name, space in SPACING.items():
        assert declared[f"space-{name}"] == space
    for name, family in FONTS.items():
        assert declared[f"font-{name}"] == family
    assert _custom_properties(dark) == DARK
    assert "color-scheme: light dark;" in root


def test_printing_uses_the_light_theme() -> None:
    css = stylesheet.stylesheet()
    printed = css[css.index("@media print {") :]
    assert _custom_properties(printed[: printed.index("}")]) == LIGHT


def test_rules_use_custom_properties_not_literal_colours() -> None:
    css = stylesheet.stylesheet()
    without_tokens = re.sub(r"--gw-[\w-]+: [^;]+;", "", css)
    assert re.findall(r"#[0-9A-Fa-f]{3,8}\b|rgba?\(|hsla?\(", without_tokens) == []


def test_every_custom_property_used_is_defined() -> None:
    css = stylesheet.stylesheet()
    defined = set(re.findall(r"(--gw-[\w-]+):", css))
    used = set(re.findall(r"var\((--gw-[\w-]+)", css))
    assert used <= defined


@pytest.mark.parametrize("name", SHARED_CLASSES)
def test_every_shared_class_is_styled(name: str) -> None:
    assert re.search(rf"\.{re.escape(name)}(?![\w-])", stylesheet.stylesheet())


def test_health_classes_colour_badges_and_svg() -> None:
    css = stylesheet.stylesheet()
    for state in HEALTH_STATES:
        assert f".gw-{state} {{ --gw-status: var(--gw-{state}); }}" in css
        assert f"svg .gw-{state}" in css
    assert "fill: var(--gw-status, var(--gw-unknown));" in css


def test_tables_use_tabular_figures_and_focus_is_visible() -> None:
    css = stylesheet.stylesheet()
    num = css[css.index("th.gw-num, td.gw-num {") :]
    assert "font-variant-numeric: tabular-nums" in num[: num.index("}")]
    assert ":focus-visible {\n  outline: 3px solid var(--gw-focus);" in css


def test_font_faces_point_at_the_self_hosted_files() -> None:
    css = stylesheet.stylesheet()
    urls = re.findall(r'url\("([^"]+)"\)', css)
    assert urls == [f"assets/fonts/{file}" for _, file, _ in FONT_FACES]
    for url in urls:
        assert (Path(str(ASSETS)) / url.removeprefix("assets/")).is_file()
    assert "http" not in css.split("@media print")[0]


# The pages


def test_every_page_is_well_formed_and_uses_the_layout() -> None:
    pages = render(EMPTY)
    assert {"index.html", "style-guide.html", "style.css"} <= pages.keys()
    for path, text in pages.items():
        if path.endswith(".html"):
            assert_well_formed(text)
            assert '<link rel="stylesheet" href="style.css">' in text
            assert '<script defer src="assets/site.js"></script>' in text
            assert "not endorsed by the Environment Agency" in text


def test_the_overview_is_the_current_page_and_links_the_style_guide() -> None:
    html = render(EMPTY)["index.html"]
    assert '<a href="index.html" aria-current="page">Overview</a>' in html
    assert '<a href="style-guide.html">style guide</a>' in html


def test_the_style_guide_shows_the_design_system() -> None:
    html = render(EMPTY)["style-guide.html"]
    assert "<title>Style guide – Gaugewatch</title>" in html
    for name in SHARED_CLASSES:
        assert re.search(rf'class="[^"]*\b{re.escape(name)}\b', html), name
    for colour in (*LIGHT.values(), *DARK.values()):
        assert colour in html
    for name in TYPE_SCALE:
        assert f"var(--gw-size-{name})" in html
    assert "FAILS" not in html
    assert "gw-callout" in html
    assert '<td class="gw-num">' in html


def test_unflagged_map_dots_are_coloured_by_stroke() -> None:
    css = stylesheet.build(EMPTY)["style.css"]
    rule = css.split(".gw-map-dots {", 1)[1].split("}", 1)[0]
    assert "fill: none;" in rule
    assert "stroke: var(--gw-status" in rule


# The site script (assets/site.js). Its behaviour isn't tested here (ADR-0003);
# these tests hold it to the ticket's limits and keep it in step with the pages.

SITE_JS = (Path(str(ASSETS)) / "site.js").read_text(encoding="utf-8")


def test_the_site_script_is_small_and_has_no_dependencies() -> None:
    assert len(SITE_JS.encode()) < 15 * 1024
    assert "import " not in SITE_JS
    assert "require(" not in SITE_JS
    assert "http" not in SITE_JS


@pytest.mark.parametrize(
    "name",
    ["gw-tooltip", "gw-is-active", "gw-is-dimmed", "gw-filter", "gw-filter-status"],
)
def test_every_class_the_script_adds_is_styled(name: str) -> None:
    assert name in SITE_JS
    assert re.search(rf"\.{re.escape(name)}(?![\w-])", stylesheet.stylesheet())


def test_the_script_finds_what_the_pages_mark_up() -> None:
    # The hooks site.js relies on: the map, its dots, and the flagged-table rows.
    for hook in ('"svg.gw-map"', '"circle.gw-map-dot"', '"tbody tr[data-health]"'):
        assert hook in SITE_JS
