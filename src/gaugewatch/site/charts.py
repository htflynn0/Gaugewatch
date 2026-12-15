"""Inline SVG line charts of a gauge's series, with a data table for each.

A pure module: it builds strings and touches no files or network. Colours come from
the stylesheet through the ``gw-chart*`` classes, so the SVG holds none of its own.

Times must be timezone-aware; they are drawn and labelled in UTC.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from html import escape
from itertools import pairwise
from math import ceil, floor, log10, sqrt
from statistics import median

Point = tuple[datetime, float]

# Space around the plot area for tick labels, the unit and the time zone.
MARGIN_LEFT = 48
MARGIN_RIGHT = 24
MARGIN_TOP = 24
MARGIN_BOTTOM = 32

Y_TICK_COUNT = 5
# Roughly the width an x tick label such as "14 Dec" needs, with room between labels.
X_TICK_SPACING = 72
# A step between readings more than this many times the typical step is a gap.
GAP_FACTOR = 2
LATEST_RADIUS = 3.5

_HOUR = 3600
# Candidate x tick steps, in hours: within a day, then whole days.
_X_STEPS_HOURS = (1, 2, 3, 6, 12, 24, 48, 72, 168, 336, 672, 1344, 2688, 8736)
# Fixed English month names, so labels don't depend on the machine's locale.
_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def nice_ticks(low: float, high: float, count: int = Y_TICK_COUNT) -> list[float]:
    """Return round tick values that cover ``low`` to ``high``.

    The step is 1, 2 or 5 times a power of ten, chosen so there are about ``count``
    ticks. The first tick is at or below ``low`` and the last at or above ``high``,
    so the ticks can serve as an axis's ends.

    Args:
        low: The smallest value to cover.
        high: The largest value to cover (swapped with ``low`` if smaller).
        count: About how many ticks to return; at least 2 is sensible.

    Returns:
        The tick values in ascending order, rounded to the step's decimal places.
        A single value if ``low`` equals ``high``.
    """
    low, high = min(low, high), max(low, high)
    if low == high:
        return [low]
    step = _nice_step((high - low) / max(count - 1, 1))
    decimals = max(0, -floor(log10(step)))
    # A small tolerance keeps float error (0.30000000000000004 / 0.1) off the ends.
    first = floor(low / step + 1e-9)
    last = ceil(high / step - 1e-9)
    return [round(i * step, decimals) + 0.0 for i in range(first, last + 1)]


def line_chart(
    points: Sequence[Point],
    *,
    title: str,
    description: str,
    band: tuple[float, float] | None = None,
    latest: Point | None = None,
    width: int = 640,
    height: int = 240,
    unit: str | None = None,
    chart_id: str = "gw-chart",
) -> str:
    """Draw a series as an inline SVG line chart.

    The line breaks wherever the step between readings is more than twice the
    series' typical (median) step, so missing hours show as gaps rather than as a
    straight line joining across them.

    Args:
        points: ``(time, value)`` pairs with timezone-aware times, in any order.
        title: A short title, read out by screen readers and shown as a tooltip.
        description: A longer description of what the chart shows.
        band: An optional ``(low, high)`` range on record, shaded behind the line.
        latest: An optional point to mark as the latest reading.
        width: The width of the SVG's coordinate system (its ``viewBox``).
        height: The height of the SVG's coordinate system.
        unit: The values' unit, such as ``"m"``, shown above the value axis.
        chart_id: A prefix for the element ids; must be unique within a page.

    Returns:
        An ``<svg>`` element with the ``gw-chart`` class. With no points, the SVG
        says "No readings" instead of drawing axes.

    Raises:
        ValueError: If a time is naive (has no time zone).
    """
    ident = escape(chart_id)
    head = (
        f'<svg class="gw-chart" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" role="img" font-size="11" '
        f'aria-labelledby="{ident}-title {ident}-desc">'
        f'<title id="{ident}-title">{escape(title)}</title>'
        f'<desc id="{ident}-desc">{escape(description)}</desc>'
    )
    if not points:
        return (
            f'{head}<text class="gw-chart-label" x="{_num(width / 2)}" '
            f'y="{_num(height / 2)}" text-anchor="middle">No readings</text></svg>'
        )

    series = sorted((_utc(when), value) for when, value in points)
    if latest is not None:
        latest = (_utc(latest[0]), latest[1])
    times = [when for when, _ in series] + ([latest[0]] if latest else [])
    values = [value for _, value in series] + ([latest[1]] if latest else [])
    values += list(band) if band else []

    plot_w = width - MARGIN_LEFT - MARGIN_RIGHT
    plot_h = height - MARGIN_TOP - MARGIN_BOTTOM
    t0, t1 = min(times).timestamp(), max(times).timestamp()
    if t0 == t1:
        t0, t1 = t0 - _HOUR, t1 + _HOUR
    y_ticks = nice_ticks(*_padded(min(values), max(values)))
    v0, v1 = y_ticks[0], y_ticks[-1]

    def x_at(when: datetime) -> float:
        return MARGIN_LEFT + (when.timestamp() - t0) / (t1 - t0) * plot_w

    def y_at(value: float) -> float:
        return MARGIN_TOP + (v1 - value) / (v1 - v0) * plot_h

    parts = [head]
    if band:
        top, bottom = y_at(max(band)), y_at(min(band))
        parts.append(
            f'<rect class="gw-chart-band" x="{MARGIN_LEFT}" y="{_num(top)}" '
            f'width="{plot_w}" height="{_num(bottom - top)}"/>'
        )
    left, right = MARGIN_LEFT, MARGIN_LEFT + plot_w
    base = MARGIN_TOP + plot_h
    decimals = max(0, -floor(log10(y_ticks[1] - y_ticks[0])))
    for tick in y_ticks:
        y = _num(y_at(tick))
        parts.append(
            f'<line class="gw-chart-grid" x1="{left}" y1="{y}" x2="{right}" y2="{y}"/>'
            f'<text class="gw-chart-label" x="{left - 6}" y="{y}" dy="0.32em" '
            f'text-anchor="end">{tick:.{decimals}f}</text>'
        )
    for when, label in x_ticks(t0, t1, max(2, plot_w // X_TICK_SPACING)):
        x = _num(x_at(when))
        parts.append(
            f'<line class="gw-chart-axis" x1="{x}" y1="{base}" x2="{x}" '
            f'y2="{base + 4}"/><text class="gw-chart-label" x="{x}" y="{base + 16}" '
            f'text-anchor="middle">{label}</text>'
        )
    parts.append(
        f'<line class="gw-chart-axis" x1="{left}" y1="{MARGIN_TOP}" x2="{left}" '
        f'y2="{base}"/><line class="gw-chart-axis" x1="{left}" y1="{base}" '
        f'x2="{right}" y2="{base}"/>'
    )
    if unit:
        parts.append(
            f'<text class="gw-chart-label" x="{left - 6}" y="{MARGIN_TOP - 10}" '
            f'text-anchor="end">{escape(unit)}</text>'
        )
    parts.append(f'<text class="gw-chart-label" x="0" y="{height - 4}">UTC</text>')
    for segment in split_at_gaps(series):
        steps = [f"{_num(x_at(when))},{_num(y_at(value))}" for when, value in segment]
        # A lone reading becomes a zero-length line: round caps draw it as a dot.
        path = "M" + " L".join(steps) + (" h0" if len(steps) == 1 else "")
        parts.append(
            f'<path class="gw-chart-line" fill="none" stroke-linecap="round" '
            f'stroke-linejoin="round" d="{path}"/>'
        )
    if latest is not None:
        when, value = latest
        suffix = f" {escape(unit)}" if unit else ""
        parts.append(
            f'<circle class="gw-chart-latest" cx="{_num(x_at(when))}" '
            f'cy="{_num(y_at(value))}" r="{LATEST_RADIUS}"><title>Latest: '
            f"{_num(value, 3)}{suffix} at {when:%Y-%m-%d %H:%M} UTC</title></circle>"
        )
    parts.append("</svg>")
    return "".join(parts)


def data_table(
    points: Sequence[Point], *, caption: str, unit: str | None = None
) -> str:
    """Return the chart's data as an HTML table, oldest reading first.

    Args:
        points: ``(time, value)`` pairs with timezone-aware times, in any order.
        caption: The table's caption.
        unit: The values' unit, shown in the value column's heading.

    Returns:
        A ``<table>`` element; with no points, one row says "No readings".

    Raises:
        ValueError: If a time is naive (has no time zone).
    """
    heading = f"Value ({escape(unit)})" if unit else "Value"
    rows = [
        f"<tr><td>{when:%Y-%m-%d %H:%M}</td><td>{value:.3f}</td></tr>"
        for when, value in sorted((_utc(when), value) for when, value in points)
    ] or ['<tr><td colspan="2">No readings</td></tr>']
    return (
        f"<table><caption>{escape(caption)}</caption>"
        f'<thead><tr><th scope="col">Time (UTC)</th><th scope="col">{heading}</th>'
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def split_at_gaps(series: Sequence[Point]) -> list[list[Point]]:
    """Split a time-ordered series wherever a step is much longer than usual.

    The usual step is the median of the positive steps between readings; a step
    more than ``GAP_FACTOR`` times that starts a new segment.

    Args:
        series: ``(time, value)`` pairs in time order.

    Returns:
        The segments in order; empty if the series is.
    """
    steps = [(b[0] - a[0]).total_seconds() for a, b in pairwise(series)]
    positive = [step for step in steps if step > 0]
    limit = GAP_FACTOR * median(positive) if positive else 0.0
    segments: list[list[Point]] = [[series[0]]] if series else []
    for point, step in zip(series[1:], steps, strict=True):
        if step > limit:
            segments.append([point])
        else:
            segments[-1].append(point)
    return segments


def x_ticks(start: float, end: float, max_ticks: int) -> list[tuple[datetime, str]]:
    """Choose time ticks between two POSIX timestamps, with en-GB labels.

    Steps within a day are labelled ``"06:00"``, with midnight labelled by its date
    (``"14 Dec"``); steps of a day or more are labelled by date. Ticks fall on whole
    multiples of the step since the Unix epoch, in UTC.

    Args:
        start: The first time on the axis.
        end: The last time on the axis.
        max_ticks: The most ticks that fit.

    Returns:
        ``(time, label)`` pairs for each tick within ``start`` to ``end``.
    """
    span_hours = (end - start) / _HOUR
    for step in _X_STEPS_HOURS:
        if span_hours / step <= max_ticks:
            break
    step_s = step * _HOUR
    ticks = []
    for i in range(ceil(start / step_s), floor(end / step_s) + 1):
        when = datetime.fromtimestamp(i * step_s, UTC)
        midnight = when.hour == 0
        label = f"{when.day} {_MONTHS[when.month - 1]}" if midnight else f"{when:%H:%M}"
        ticks.append((when, label))
    return ticks


def _nice_step(raw: float) -> float:
    """Round a raw step to 1, 2 or 5 times a power of ten (nearest, geometrically)."""
    magnitude = 10.0 ** floor(log10(raw))
    ratio = raw / magnitude
    if ratio >= sqrt(50):
        return 10 * magnitude
    if ratio >= sqrt(10):
        return 5 * magnitude
    if ratio >= sqrt(2):
        return 2 * magnitude
    return magnitude


def _padded(low: float, high: float) -> tuple[float, float]:
    """Widen a value range by 5% each way, or by 0.5 each way if it is flat."""
    pad = (high - low) * 0.05 or 0.5
    return low - pad, high + pad


def _utc(when: datetime) -> datetime:
    """Convert an aware time to UTC; refuse a naive one."""
    if when.utcoffset() is None:
        raise ValueError(f"time has no time zone: {when.isoformat()}")
    return when.astimezone(UTC)


def _num(value: float, decimals: int = 2) -> str:
    """Format a number compactly: at most ``decimals`` places, no trailing zeros."""
    text = f"{value:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text
