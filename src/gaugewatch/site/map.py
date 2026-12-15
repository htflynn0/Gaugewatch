"""A dots-only SVG map of gauges, drawn from British National Grid coordinates.

Grid eastings and northings are already metres on a flat plane, so the map is a
linear scale of them with north up: no outline and no projection maths. The SVG
carries no colours; the site's stylesheet colours each dot by its health class.

This module is pure: it builds strings and touches no files or network.
"""

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from html import escape

# Health values, in the order the summary lists them. Each is also a CSS class
# suffix: ``gw-healthy``, ``gw-late`` and so on.
HEALTHS = ("healthy", "late", "stale", "out-of-range", "unknown")
# Dots with these healths are drawn first (underneath) and smaller.
UNFLAGGED = frozenset({"healthy", "unknown"})

# A fixed view of England (min easting, min northing, max easting, max northing),
# used when there are no points to take bounds from.
ENGLAND_BOUNDS = (130_000.0, 0.0, 660_000.0, 660_000.0)
# The margin around the data: a share of the larger span, but at least this many metres.
MARGIN_SHARE = 0.03
MIN_MARGIN_METRES = 2_000.0
DEFAULT_WIDTH = 600.0

_SUMMARY_WORDS = {
    "healthy": "healthy",
    "late": "flagged as late",
    "stale": "flagged as stale",
    "out-of-range": "flagged as out of range",
    "unknown": "of unknown health",
}
# Characters XML 1.0 doesn't allow, even escaped.
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


@dataclass(frozen=True)
class MapPoint:
    """One gauge to plot.

    Attributes:
        easting: British National Grid easting, in metres.
        northing: British National Grid northing, in metres.
        health: One of :data:`HEALTHS`.
        label: The gauge's name, shown on hover.
        href: The gauge's page, if it has one; the dot links to it.
    """

    easting: float
    northing: float
    health: str
    label: str
    href: str | None = None

    def __post_init__(self) -> None:
        """Reject a health the stylesheet has no class for.

        Raises:
            ValueError: If ``health`` isn't one of :data:`HEALTHS`.
        """
        if self.health not in HEALTHS:
            msg = f"health must be one of {HEALTHS}, not {self.health!r}"
            raise ValueError(msg)

    @property
    def flagged(self) -> bool:
        """Whether a rule flagged this gauge (late, stale or out of range)."""
        return self.health not in UNFLAGGED


@dataclass(frozen=True)
class Projection:
    """A linear, north-up mapping from grid metres to SVG units.

    Attributes:
        min_easting: The easting at the left edge.
        max_northing: The northing at the top edge.
        scale: SVG units per metre, the same on both axes.
        width: The SVG's width, in SVG units.
        height: The SVG's height, in SVG units.
    """

    min_easting: float
    max_northing: float
    scale: float
    width: float
    height: float

    def __call__(self, easting: float, northing: float) -> tuple[float, float]:
        """Return the SVG ``(x, y)`` of a grid point, rounded to 1 decimal place."""
        x = (easting - self.min_easting) * self.scale
        y = (self.max_northing - northing) * self.scale
        return round(x, 1), round(y, 1)


def projection(points: Sequence[MapPoint], width: float = DEFAULT_WIDTH) -> Projection:
    """Fit a projection to the points, with a small margin, at the given width.

    The height follows from the data's aspect ratio. With no points, the bounds are
    :data:`ENGLAND_BOUNDS`.

    Args:
        points: The points to fit.
        width: The SVG's width, in SVG units.

    Returns:
        The projection.

    Raises:
        ValueError: If ``width`` isn't positive.
    """
    if width <= 0:
        msg = f"width must be positive, not {width!r}"
        raise ValueError(msg)
    if points:
        eastings = [p.easting for p in points]
        northings = [p.northing for p in points]
        low_e, high_e = min(eastings), max(eastings)
        low_n, high_n = min(northings), max(northings)
        margin = max(
            MARGIN_SHARE * max(high_e - low_e, high_n - low_n), MIN_MARGIN_METRES
        )
        low_e, high_e = low_e - margin, high_e + margin
        low_n, high_n = low_n - margin, high_n + margin
    else:
        low_e, low_n, high_e, high_n = ENGLAND_BOUNDS
    scale = width / (high_e - low_e)
    return Projection(
        min_easting=low_e,
        max_northing=high_n,
        scale=scale,
        width=width,
        height=round((high_n - low_n) * scale, 1),
    )


def gauge_map(
    points: Iterable[MapPoint],
    *,
    title: str,
    description: str,
    width: float = DEFAULT_WIDTH,
    id_prefix: str = "gw-map",
) -> str:
    """Draw the points as an accessible SVG map.

    Unflagged dots (healthy and unknown, about 90% of gauges) are drawn first as one
    ``<path>`` per health, each dot a zero-length round-capped stroke (``M x y h0``):
    about 14 bytes a dot instead of about 170, which keeps a 4,000-gauge map inside
    the PRD's page budget. They have no pages, so they need no links or tooltips.

    Flagged dots are drawn after (on top of) them as individual, slightly larger
    circles, each with ``data-label`` and ``data-health`` attributes for scripts, a
    ``<title>`` for hover without JavaScript, and a link when it has an ``href``.

    Args:
        points: The gauges to plot, in a stable order.
        title: The map's accessible name.
        description: A text summary of the map, such as :func:`map_summary` gives.
        width: The SVG's width, in SVG units; the height follows the data.
        id_prefix: Prefix for the title and description element IDs, unique on
            the page.

    Returns:
        The ``<svg>`` element, as a string.
    """
    ordered = sorted(points, key=lambda p: p.flagged)  # stable: keeps input order
    project = projection(ordered, width)
    large = _number(width / 170)
    title_id, desc_id = f"{id_prefix}-title", f"{id_prefix}-desc"
    opening = (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="gw-map" role="img" '
        f'viewBox="0 0 {_number(project.width)} {_number(project.height)}" '
        f'aria-labelledby="{_text(title_id)} {_text(desc_id)}">'
    )
    parts = [
        opening,
        f'<title id="{_text(title_id)}">{_text(title)}</title>',
        f'<desc id="{_text(desc_id)}">{_text(description)}</desc>',
    ]
    for health in HEALTHS:
        moves = [
            "M{} {}h0".format(*map(_number, project(p.easting, p.northing)))
            for p in ordered
            if not p.flagged and p.health == health
        ]
        if moves:
            parts.append(
                f'<path class="gw-map-dots gw-{health}" fill="none" '
                f'stroke-linecap="round" stroke-width="{_number(width / 150)}" '
                f'd="{"".join(moves)}"/>'
            )
    for point in (p for p in ordered if p.flagged):
        x, y = project(point.easting, point.northing)
        label = _text(point.label)
        dot = (
            f'<circle class="gw-map-dot gw-{point.health}" cx="{_number(x)}" '
            f'cy="{_number(y)}" r="{large}" '
            f'data-label="{label}" data-health="{point.health}">'
            f"<title>{label}</title></circle>"
        )
        if point.href is not None:
            dot = f'<a href="{_text(point.href)}">{dot}</a>'
        parts.append(dot)
    parts.append("</svg>")
    return "\n".join(parts)


def map_summary(points: Iterable[MapPoint]) -> str:
    """Summarise the points by health, for the map's accessible description.

    Args:
        points: The gauges on the map.

    Returns:
        One sentence, such as "3 gauges: 2 healthy, 1 flagged as late."
    """
    counts = Counter(p.health for p in points)
    total = sum(counts.values())
    if not total:
        return "No gauges to plot."
    parts = [f"{counts[h]:,} {_SUMMARY_WORDS[h]}" for h in HEALTHS if counts[h]]
    noun = "gauge" if total == 1 else "gauges"
    return f"{total:,} {noun}: {', '.join(parts)}."


def _number(value: float) -> str:
    """Format a number compactly: 1 decimal place, no trailing ``.0``."""
    return f"{value:.1f}".removesuffix(".0")


def _text(value: str) -> str:
    """Escape text for an XML attribute or element, dropping characters XML forbids."""
    return escape(_NOT_XML.sub("", value), quote=True)
