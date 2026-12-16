"""The method page, ``method.html``: the data, the rules, and their limits.

Every threshold is read from :mod:`gaugewatch.rules` when the page is built, so the
page can't drift from the code. Links to the docs are absolute GitHub URLs, because
the docs aren't part of the site.
"""

from datetime import timedelta

from gaugewatch import rules
from gaugewatch.site import layout
from gaugewatch.site.build import SiteInput

REPO_URL = "https://github.com/htflynn0/gaugewatch"
DOCS_URL = f"{REPO_URL}/blob/main/docs"
API_URL = "https://environment.data.gov.uk/flood-monitoring/doc/reference"
FLOOD_WARNINGS_URL = "https://www.gov.uk/check-flooding"
HANDBOOK_URL = "https://htflynn0.github.io/engineering-handbook/"

# The decision records in docs/adr: (file name, title).
ADRS = (
    (
        "0001-collect-hourly-and-keep-a-rolling-window.md",
        "ADR-0001: Collect hourly and keep a rolling window",
    ),
    (
        "0002-use-the-standard-library-for-http.md",
        "ADR-0002: Use the standard library for HTTP",
    ),
    (
        "0003-publish-a-static-site-with-pages.md",
        "ADR-0003: Publish a static site to GitHub Pages from Actions",
    ),
    (
        "0004-test-the-site-script-in-a-headless-browser.md",
        "ADR-0004: Test the site script in a headless browser with Playwright",
    ),
)
PRD = ("prd/0001-next-round.md", "PRD-0001: the plan for this round of work")


def build(site: SiteInput) -> dict[str, str]:
    """Return ``method.html``."""
    sections = (
        _data(),
        _what_counts(),
        _rules(),
        _limits(),
        _accuracy(),
        _licence(),
        _how_built(),
    )
    body = (
        '<span class="gw-kicker">Method</span>\n'
        "<h1>How Gaugewatch works</h1>\n"
        '<p class="gw-lede">Gaugewatch reads the Environment Agency\'s open '
        "river-level data every hour and applies a few simple rules to each "
        "gauge. This page sets out the data, the rules and their thresholds, "
        "and what the rules can't tell you.</p>\n"
        + layout.callout(
            "<p>We haven't yet measured how often a flag matches a real fault. "
            'Read a flag as "worth a look", not as proof.</p>',
            title="Accuracy isn't measured yet",
        )
        + "\n"
        + "\n".join(sections)
    )
    return {
        "method.html": layout.page(
            "Method",
            body,
            description=(
                "How Gaugewatch judges England's river-level gauges: the data, "
                "the rules and their thresholds, and the limits."
            ),
            current="method.html",
        )
    }


def hours(delta: timedelta) -> str:
    """Format a duration in whole or fractional hours, such as ``"6 hours"``."""
    value = delta.total_seconds() / 3600
    unit = "hour" if value == 1 else "hours"
    return f"{value:g} {unit}"


def percent(share: float) -> str:
    """Format a share as a whole percentage, such as ``"50%"``."""
    return f"{share:.0%}"


def _section(heading: str, body_html: str) -> str:
    return f"<section>\n<h2>{heading}</h2>\n{body_html}\n</section>"


def _data() -> str:
    return _section(
        "Where the data comes from",
        "<p>All readings come from the Environment Agency's "
        f'<a href="{API_URL}">real-time flood-monitoring API</a>.</p>\n'
        "<ul>\n"
        "<li>Once an hour, Gaugewatch makes one request for every gauge's latest "
        "reading (<code>readings?latest</code>). It never asks more often than "
        "every 15 minutes.</li>\n"
        "<li>Once a day, it fetches the list of level stations, with each station's "
        "status and its lowest and highest readings on record.</li>\n"
        "<li>It keeps a rolling 14-day window of the hourly readings. Older ones "
        "are dropped. If that store is lost, the window starts again from empty, "
        "and the site says the history is short until it refills.</li>\n"
        "</ul>\n"
        "<p>The site is rebuilt after every hourly collection.</p>",
    )


def _what_counts() -> str:
    return _section(
        "Which gauges are judged",
        "<p>Gaugewatch judges river-level gauges only. Rainfall, flow and "
        "groundwater measures are left out for now.</p>\n"
        "<p>Gauges at stations the Environment Agency lists as suspended or closed "
        "aren't expected to report, so they aren't judged. They are counted "
        "separately.</p>",
    )


def _rules() -> str:
    late = hours(rules.LATE_AFTER)
    stale = hours(rules.STALE_AFTER)
    margin = percent(rules.OUT_OF_RANGE_MARGIN)
    return _section(
        "The rules",
        "<p>Each rule looks at one gauge in the latest hourly collection. Ages are "
        "measured from when that collection was taken.</p>\n"
        "<h3>Late</h3>\n"
        f"<p>A gauge is late when its latest reading is {late} old or more. Gauges "
        "usually read every 15 minutes, and most report within the hour.</p>\n"
        "<h3>Flagged as silent</h3>\n"
        f"<p>A gauge is flagged as silent when its latest reading is {stale} old "
        "or more.</p>\n"
        "<h3>Far outside its record</h3>\n"
        "<p>Each station's record gives the lowest and highest levels it has "
        "measured. A reading is far outside its record when it is beyond the "
        f"highest or lowest on record by more than {margin} of the range between "
        "them. Small breaches are common, because records are incomplete and low "
        "water sets new minimums, so only large ones are flagged.</p>\n"
        "<p>This rule only applies to a station's main stage gauge or its "
        "downstream stage gauge, and only when the record gives both a lowest and "
        "a highest value.</p>\n"
        "<h3>Bad records</h3>\n"
        "<p>Some station records give a lowest value that isn't below the highest. "
        "Nothing can be judged against such a record, so Gaugewatch lists these "
        "separately rather than judging the gauge's range.</p>\n"
        "<h3>When a gauge breaks more than one rule</h3>\n"
        "<p>Far outside its record comes first, then flagged as silent, then late. "
        "A gauge with no reading at all in the latest collection is shown as "
        "unknown.</p>",
    )


def _limits() -> str:
    return _section(
        "What it can't tell you",
        "<ul>\n"
        "<li>A silent gauge may simply be offline for planned maintenance. "
        "Gaugewatch can't see the Environment Agency's maintenance schedule.</li>\n"
        "<li>The ranges on record can themselves be wrong, which can make a "
        "healthy reading look far outside its record.</li>\n"
        "<li>Readings aren't checked against neighbouring gauges, so a gauge that "
        "drifts slowly within its record isn't caught.</li>\n"
        "<li>It covers England only: the Environment Agency's gauges.</li>\n"
        "<li>It sends no alerts. The site is updated each hour, and that's all.</li>\n"
        "</ul>\n"
        + layout.callout(
            "<p>Gaugewatch is not a flood warning service and is not for any "
            "safety-critical use. For flood warnings, use the official "
            f'<a href="{FLOOD_WARNINGS_URL}">GOV.UK flood warnings service</a>.</p>',
            title="Not for flood warnings",
        ),
    )


def _accuracy() -> str:
    return _section(
        "How accurate it is",
        "<p>We don't know yet. Until we do, the site uses careful words: a gauge "
        "is &ldquo;flagged as silent&rdquo; or &ldquo;far outside its record&rdquo;, "
        "never called broken.</p>\n"
        "<p>The next stage of the project will measure it. About 40 flagged and 40 "
        "unflagged gauges will be drawn at random, and each one labelled by hand "
        "as a fault, healthy or unsure, from its evidence alone, without seeing "
        "Gaugewatch's verdict. From those labels we'll publish each rule's "
        "precision (how many flags were real faults) and recall (how many real "
        "faults were flagged), with 95% confidence intervals.</p>",
    )


def _licence() -> str:
    return _section(
        "Licence and attribution",
        "<p>Gaugewatch uses Environment Agency flood and river level data from the "
        "real-time data API (Beta), under the "
        f'<a href="{layout.OGL_URL}">Open Government Licence v3.0</a>. Gaugewatch is '
        "not affiliated with or endorsed by the Environment Agency.</p>\n"
        "<p>The code is open source under the MIT licence, in the "
        f'<a href="{REPO_URL}">Gaugewatch repository</a>.</p>',
    )


def _how_built() -> str:
    adrs = "\n".join(
        f'<li><a href="{DOCS_URL}/adr/{name}">{title}</a></li>' for name, title in ADRS
    )
    return _section(
        "How it was built",
        "<p>Gaugewatch is written by AI coding agents, working under htflynn0's "
        f'rules in the <a href="{HANDBOOK_URL}">engineering handbook</a>. htflynn0 '
        "reviews every change and is the only one who merges.</p>\n"
        "<p>The main decisions are written down:</p>\n"
        f"<ul>\n{adrs}\n"
        f'<li><a href="{DOCS_URL}/{PRD[0]}">{PRD[1]}</a></li>\n'
        "</ul>\n"
        f'<p>The <a href="{REPO_URL}">repository</a> holds the code and its '
        'history, and the <a href="style-guide.html">style guide</a> shows how '
        "the site is designed.</p>",
    )
