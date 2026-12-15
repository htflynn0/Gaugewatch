"""A placeholder home page, until the overview page (T06) replaces this module."""

from html import escape

from gaugewatch.site import layout
from gaugewatch.site.build import SiteInput


def build(site: SiteInput) -> dict[str, str]:
    """Return ``index.html``: what the site is, and when the data was collected."""
    latest = site.latest
    if latest:
        figure = layout.headline_number(
            f"{len(latest.readings):,}",
            "measures read in the latest hourly collection.",
            note=f"Data collected {latest.taken_at:%Y-%m-%d %H:%M} UTC.",
        )
        when = (
            f"Data collected {latest.taken_at:%Y-%m-%d %H:%M} UTC from "
            f"{len(latest.readings):,} measures."
        )
    else:
        figure = ""
        when = "No data collected yet."
    body = f"""<span class="gw-kicker">England's river gauges</span>
<h1>Which river gauges can we trust right now?</h1>
<p class="gw-lede">Gaugewatch checks every Environment Agency river-level gauge each
hour, and flags the ones that have gone quiet or report readings far outside their
record. The full site is being built.</p>
{figure}
<p class="gw-muted">{escape(when)}</p>
{
        layout.callout(
            "<p>This page is a placeholder. The design is on show in the "
            '<a href="style-guide.html">style guide</a>.</p>',
            title="Work in progress",
        )
    }"""
    return {"index.html": layout.page(layout.SITE_NAME, body, current="index.html")}
