"""A placeholder home page, until the overview page (T06) replaces this module."""

from html import escape

from gaugewatch.site.build import SiteInput

# The OGL attribution and not-endorsed note; T02's layout takes this over.
ATTRIBUTION_HTML = (
    "Uses Environment Agency flood and river level data from the real-time data API "
    '(Beta), licensed under the <a href="https://www.nationalarchives.gov.uk/doc/'
    'open-government-licence/version/3/">Open Government Licence v3.0</a>. '
    "Gaugewatch is not endorsed by the Environment Agency."
)


def build(site: SiteInput) -> dict[str, str]:
    """Return ``index.html``: when the data was collected, and the licence."""
    latest = site.latest
    when = (
        f"Data collected {latest.taken_at:%Y-%m-%d %H:%M} UTC from "
        f"{len(latest.readings):,} measures."
        if latest
        else "No data collected yet."
    )
    html = f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gaugewatch</title>
</head>
<body>
<main>
<h1>Gaugewatch</h1>
<p>The health of England's river-level gauges. The full site is being built.</p>
<p>{escape(when)}</p>
</main>
<footer><p>{ATTRIBUTION_HTML}</p></footer>
</body>
</html>
"""
    return {"index.html": html}
