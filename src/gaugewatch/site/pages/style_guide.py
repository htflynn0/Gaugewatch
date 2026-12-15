"""The style guide, ``style-guide.html``: the design system on one page, for review.

It shows the type scale, both colour themes with every contrast pair, and samples
of the shared blocks and CSS classes (headline numbers, badges, a callout, a table,
a chart and a map), all built with the same code the real pages use.
"""

from html import escape

from gaugewatch.site import layout
from gaugewatch.site.build import SiteInput
from gaugewatch.site.tokens import (
    AA_MINIMUM,
    CONTRAST_PAIRS,
    DARK,
    HEALTH_STATES,
    LIGHT,
    TYPE_SCALE,
    contrast_ratio,
)

# Short descriptions of the shared classes, for the reference table.
CLASSES = (
    (
        "gw-healthy, gw-late, gw-stale, gw-out-of-range, gw-unknown",
        "Health state: sets the colour of a map dot, badge or headline number.",
    ),
    ("gw-badge", "A small label with a coloured dot; combine with a health class."),
    ("gw-chart", "The root of a chart's inline SVG."),
    ("gw-chart-line", "The reading series."),
    ("gw-chart-band", "The range on record, behind the line."),
    ("gw-chart-latest", "The latest-reading marker."),
    ("gw-chart-axis", "Axis lines and ticks."),
    ("gw-chart-grid", "Gridlines (quiet, decorative)."),
    ("gw-chart-label", "Axis and annotation text."),
    ("gw-map", "The root of the map's inline SVG."),
    ("gw-map-dot", "Every gauge dot; combine with a health class."),
    ("gw-num", "A numeric table cell: right-aligned, tabular figures."),
    (
        "gw-figures, gw-figure",
        "A row of headline numbers (see layout.headline_number).",
    ),
    ("gw-callout", "An aside, such as a caveat (see layout.callout)."),
    ("gw-lede, gw-kicker, gw-muted", "Opening paragraph, section label, quiet text."),
    ("gw-grid, gw-aside-layout", "Equal columns; a short explanation beside a chart."),
)

SAMPLE_ROWS = (
    ("Sample gauge A", "stale", "Flagged as silent", "3", "61", "1.21"),
    ("Sample gauge B", "late", "Late", "0", "7", "2.08"),
    ("Sample gauge C", "out-of-range", "Far outside its record", "1", "1", "12.47"),
    ("Sample gauge D", "healthy", "Healthy", "0", "0", "0.94"),
)


def build(site: SiteInput) -> dict[str, str]:
    """Return ``style-guide.html``."""
    lede = (
        "The type, colours and shared blocks every Gaugewatch page is built from. "
        "Switch your system between light and dark mode to see both themes."
    )
    sections = (
        _headline_numbers(),
        _type_scale(),
        _colours(),
        _components(),
        _table(),
        _chart_and_map(),
        _class_reference(),
    )
    body = (
        '<span class="gw-kicker">Design system</span>\n<h1>Style guide</h1>\n'
        f'<p class="gw-lede">{lede}</p>\n' + "\n".join(sections)
    )
    return {
        "style-guide.html": layout.page(
            "Style guide",
            body,
            description="The Gaugewatch design system: type, colours and components.",
        )
    }


def _headline_numbers() -> str:
    figures = "\n".join(
        [
            layout.headline_number(
                "312",
                "gauges flagged as silent for more than 48 hours.",
                health="stale",
            ),
            layout.headline_number(
                "4,021",
                "river-level measures read this hour.",
                note="Sample figures, not live data.",
            ),
            layout.headline_number(
                "7.8%",
                "of gauges flagged, up from 6.9% a week ago.",
            ),
        ]
    )
    return (
        '<section class="gw-section" aria-labelledby="sg-numbers">\n'
        '<h2 id="sg-numbers">Headline numbers</h2>\n'
        f'<div class="gw-figures">\n{figures}\n</div>\n'
        "</section>"
    )


def _type_scale() -> str:
    rows = "\n".join(
        f'<p style="font-size: var(--gw-size-{name}); line-height: 1.2; '
        f'margin-bottom: var(--gw-space-3)"><span class="gw-kicker">{escape(name)} '
        f"· {escape(size)}</span>River levels across England</p>"
        for name, size in TYPE_SCALE.items()
    )
    return f"""<section class="gw-section" aria-labelledby="sg-type">
<h2 id="sg-type">Type</h2>
<div class="gw-aside-layout">
<div>
<p><strong>Source Serif 4</strong> sets headlines and prose: a newspaper serif with
old-style figures in running text, such as 1,204 gauges in 2026.</p>
<p class="gw-sans"><strong>Inter</strong> sets numbers, labels and tables, with
tabular figures so columns line up: 1,111.10 and 8,888.80.</p>
</div>
<div>
{rows}
</div>
</div>
</section>"""


def _swatches(theme: dict[str, str]) -> str:
    return "\n".join(
        f'<li><span class="sg-swatch" style="background: {colour}"></span>'
        f'<span class="gw-sans">{escape(name)}</span> '
        f'<span class="gw-sans gw-muted gw-num">{colour}</span></li>'
        for name, colour in theme.items()
    )


def _pair_rows() -> str:
    rows = []
    for foreground, background, kind in CONTRAST_PAIRS:
        cells = [f"<th scope='row'>{foreground} on {background}</th><td>{kind}</td>"]
        for theme in (LIGHT, DARK):
            ratio = contrast_ratio(theme[foreground], theme[background])
            verdict = "passes" if ratio >= AA_MINIMUM[kind] else "FAILS"
            cells.append(
                f'<td><span class="sg-sample" style="color: {theme[foreground]}; '
                f'background: {theme[background]}">Aa</span></td>'
                f'<td class="gw-num">{ratio:.2f}:1 <span class="gw-muted">'
                f"{verdict}</span></td>"
            )
        rows.append(f"<tr>{''.join(cells)}</tr>")
    return "\n".join(rows)


def _colours() -> str:
    return f"""<section class="gw-section" aria-labelledby="sg-colour">
<h2 id="sg-colour">Colour</h2>
<p>Warm newsprint and ink in light mode, a deep blue-black in dark mode. Health
colours are distinct in hue and lightness, and every pairing below meets WCAG 2.2 AA:
4.5:1 for text, 3:1 for large text and graphics.</p>
<div class="gw-grid">
<div><h3>Light</h3><ul class="sg-swatches">
{_swatches(LIGHT)}
</ul></div>
<div><h3>Dark</h3><ul class="sg-swatches">
{_swatches(DARK)}
</ul></div>
</div>
<div class="gw-table-wrap">
<table>
<caption>Contrast of every colour pair</caption>
<thead><tr><th scope="col">Pair</th><th scope="col">Kind</th>
<th scope="col">Light</th><th scope="col" class="gw-num">Ratio</th>
<th scope="col">Dark</th><th scope="col" class="gw-num">Ratio</th></tr></thead>
<tbody>
{_pair_rows()}
</tbody>
</table>
</div>
</section>"""


def _components() -> str:
    badges = " ".join(
        layout.health_badge(state, state.replace("-", " ").capitalize())
        for state in HEALTH_STATES
    )
    note = layout.callout(
        "<p>Gaugewatch hasn't yet measured how often its flags are right. A flag "
        "means a gauge looks silent or far outside its record, not that it is "
        "broken.</p>",
        title="Accuracy isn't measured yet",
    )
    return f"""<section class="gw-section" aria-labelledby="sg-components">
<h2 id="sg-components">Badges, links and callouts</h2>
<p>{badges}</p>
<p>A <a href="index.html">link in running text</a> is underlined. Press Tab to see
the focus ring on links and controls.</p>
{note}
</section>"""


def _table() -> str:
    rows = "\n".join(
        f'<tr><th scope="row">{escape(name)}</th>'
        f"<td>{layout.health_badge(state, label)}</td>"
        f'<td class="gw-num">{days}</td><td class="gw-num">{hours}</td>'
        f'<td class="gw-num">{level}</td></tr>'
        for name, state, label, days, hours, level in SAMPLE_ROWS
    )
    return f"""<section class="gw-section" aria-labelledby="sg-table">
<h2 id="sg-table">Tables</h2>
<div class="gw-table-wrap">
<table>
<caption>Sample gauges (invented figures)</caption>
<thead><tr><th scope="col">Gauge</th><th scope="col">Flag</th>
<th scope="col" class="gw-num">Days flagged</th>
<th scope="col" class="gw-num">Hours since reading</th>
<th scope="col" class="gw-num">Level (m)</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
</div>
</section>"""


def _chart_and_map() -> str:
    dots = "\n".join(
        f'<circle class="gw-map-dot gw-{state}" cx="{40 + 70 * i}" '
        f'cy="{30 + 18 * (i % 2)}" r="9"><title>{escape(state)}</title></circle>'
        for i, state in enumerate(HEALTH_STATES)
    )
    return f"""<section class="gw-section" aria-labelledby="sg-chart">
<h2 id="sg-chart">Chart and map classes</h2>
<div class="gw-aside-layout">
<div>
<p>A 14-day level chart: the dashed band is the gauge's range on record, the line
is the readings, and the dot is the latest reading.</p>
<p class="gw-muted gw-small">Sample shapes drawn by hand; the real charts come from
<code>gaugewatch.site.charts</code>.</p>
</div>
<svg class="gw-chart" viewBox="0 0 600 220" role="img"
 aria-label="Sample chart: a level line inside its range on record">
<line class="gw-chart-grid" x1="50" y1="40" x2="590" y2="40"/>
<line class="gw-chart-grid" x1="50" y1="110" x2="590" y2="110"/>
<rect class="gw-chart-band" x="50" y="60" width="540" height="110"/>
<polyline class="gw-chart-line"
 points="50,140 120,132 190,128 260,100 330,92 400,118 470,124 540,80 580,72"/>
<circle class="gw-chart-latest" cx="580" cy="72" r="5"/>
<line class="gw-chart-axis" x1="50" y1="180" x2="590" y2="180"/>
<line class="gw-chart-axis" x1="50" y1="30" x2="50" y2="180"/>
<text class="gw-chart-label" x="44" y="44" text-anchor="end">2.0</text>
<text class="gw-chart-label" x="44" y="114" text-anchor="end">1.0</text>
<text class="gw-chart-label" x="50" y="200">1 Dec</text>
<text class="gw-chart-label" x="590" y="200" text-anchor="end">14 Dec</text>
</svg>
</div>
<svg class="gw-map" viewBox="0 0 380 70" role="img"
 aria-label="Sample map dots, one for each health state">
{dots}
</svg>
</section>"""


def _class_reference() -> str:
    rows = "\n".join(
        f"<tr><th scope='row'><code>{escape(name)}</code></th>"
        f"<td>{escape(text)}</td></tr>"
        for name, text in CLASSES
    )
    return f"""<section class="gw-section" aria-labelledby="sg-classes">
<h2 id="sg-classes">Shared CSS classes</h2>
<div class="gw-table-wrap">
<table>
<caption>Classes pages and SVG use; colours come only from these</caption>
<thead><tr><th scope="col">Class</th><th scope="col">Use</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
</div>
</section>"""
