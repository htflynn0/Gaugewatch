"""The page shell every page shares, and small reusable HTML blocks.

Pages build their body HTML and pass it to :func:`page`, which adds the head, the
skip link, the header and navigation, the footer with the data licence, and the
site script (which only adds behaviour; every page is complete without it). Every
inserted string is escaped except the body HTML, which the page has built itself.
"""

from html import escape

from gaugewatch.site.tokens import HEALTH_STATES

SITE_NAME = "Gaugewatch"
DEFAULT_DESCRIPTION = (
    "How healthy are England's river-level gauges? Gaugewatch checks every "
    "Environment Agency gauge each hour and flags the ones that look silent or wrong."
)

# The site-wide navigation: (label, path from the site root).
NAV = (("Overview", "index.html"), ("Method", "method.html"))

OGL_URL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"

# The OGL attribution and the not-endorsed note, required on every page.
ATTRIBUTION_HTML = (
    "Uses Environment Agency flood and river level data from the real-time data API "
    f'(Beta), licensed under the <a href="{OGL_URL}">Open Government Licence v3.0</a>. '
    "Gaugewatch is not endorsed by the Environment Agency."
)


def page(
    title: str,
    body_html: str,
    *,
    description: str = DEFAULT_DESCRIPTION,
    path_to_root: str = "",
    current: str = "",
) -> str:
    """Return a complete HTML document around ``body_html``.

    Args:
        title: The page title; the browser title adds the site name after it.
        body_html: The contents of ``<main>``, already HTML. It is not escaped.
        description: The meta description, for search results and link previews.
        path_to_root: The relative path from this page to the site root, such as
            ``"../"`` for a page in a subfolder, so links work under any base URL.
        current: The navigation path of this page (such as ``"index.html"``), marked
            with ``aria-current`` in the header.

    Returns:
        The HTML document, ending with a newline.
    """
    root = escape(path_to_root)
    full_title = title if title == SITE_NAME else f"{title} – {SITE_NAME}"
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(full_title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="stylesheet" href="{root}style.css">
<script defer src="{root}assets/site.js"></script>
</head>
<body>
<a class="gw-skip-link" href="#main">Skip to main content</a>
<header class="gw-header">
<div class="gw-wrap">
<a class="gw-site-name" href="{root}index.html">{SITE_NAME}</a>
<nav class="gw-nav" aria-label="Site">
<ul>
{_nav_items(root, current)}
</ul>
</nav>
</div>
</header>
<main id="main">
<div class="gw-wrap">
{body_html}
</div>
</main>
<footer class="gw-footer">
<div class="gw-wrap">
<p>{ATTRIBUTION_HTML}</p>
</div>
</footer>
</body>
</html>
"""


def _nav_items(root: str, current: str) -> str:
    items = []
    for label, path in NAV:
        here = ' aria-current="page"' if path == current else ""
        items.append(f'<li><a href="{root}{path}"{here}>{label}</a></li>')
    return "\n".join(items)


def headline_number(value: str, label: str, *, note: str = "", health: str = "") -> str:
    """Return a big headline number with a short label beneath it.

    Args:
        value: The number as it should read, already formatted (such as ``"1,204"``).
        label: A short sentence saying what the number counts.
        note: An optional small note, such as the time of the data.
        health: An optional health state that colours the number.

    Raises:
        ValueError: If ``health`` is given but isn't a known health state.
    """
    classes = "gw-figure-value"
    if health:
        classes += f" {health_class(health)}"
    note_html = f'\n<span class="gw-figure-note">{escape(note)}</span>' if note else ""
    return (
        '<p class="gw-figure">\n'
        f'<span class="{classes}">{escape(value)}</span>\n'
        f'<span class="gw-figure-label">{escape(label)}</span>{note_html}\n'
        "</p>"
    )


def callout(body_html: str, *, title: str = "") -> str:
    """Return a callout box: a short aside such as a caveat about the data.

    Args:
        body_html: The callout's contents, already HTML. It is not escaped.
        title: An optional short heading, escaped.
    """
    title_html = f'<p class="gw-callout-title">{escape(title)}</p>\n' if title else ""
    return f'<aside class="gw-callout">\n{title_html}{body_html}\n</aside>'


def health_badge(health: str, label: str) -> str:
    """Return a small coloured badge for a health state, such as "Stale".

    Raises:
        ValueError: If ``health`` isn't a known health state.
    """
    return f'<span class="gw-badge {health_class(health)}">{escape(label)}</span>'


def health_class(health: str) -> str:
    """Return the CSS class for a health state (such as ``gw-stale``).

    Raises:
        ValueError: If ``health`` isn't a known health state.
    """
    if health not in HEALTH_STATES:
        msg = f"unknown health state {health!r}; expected one of {HEALTH_STATES}"
        raise ValueError(msg)
    return f"gw-{health}"
