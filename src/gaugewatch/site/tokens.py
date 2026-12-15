"""Design tokens: the single source of truth for the site's colours, type and spacing.

The stylesheet (:mod:`gaugewatch.site.pages.stylesheet`) turns these into CSS custom
properties named ``--gw-<token>``, so nothing else in the site hard-codes a colour.
:data:`CONTRAST_PAIRS` lists every foreground and background the CSS puts together,
so the WCAG 2.2 AA contrast of both themes can be tested from this module alone.
"""

from typing import Final, Literal

ContrastKind = Literal["text", "large-text", "ui"]

# The health states a gauge can be in. Each has a colour token of the same name and a
# CSS class ``gw-<state>`` used on map dots and badges.
HEALTH_STATES: Final = ("healthy", "late", "stale", "out-of-range", "unknown")

# Light theme: warm newsprint paper and near-black ink.
LIGHT: Final[dict[str, str]] = {
    "bg": "#FAF7F2",  # page background
    "surface": "#F0EBE2",  # callouts, the header band, table headings
    "text": "#1F1D1A",  # body text and headline numbers
    "text-muted": "#5C564E",  # labels, captions, secondary text
    "rule": "#D6CEC1",  # hairline borders (decorative; not a contrast pair)
    "accent": "#0F5499",  # links
    "focus": "#B8400B",  # keyboard focus ring
    "series": "#0F5499",  # chart line and latest-reading marker
    "band": "#E2DBCE",  # chart range-on-record fill
    "band-edge": "#867E71",  # chart range-on-record outline
    "axis": "#6E675E",  # chart axis lines and ticks
    "grid": "#E6E0D6",  # chart gridlines (decorative; not a contrast pair)
    "healthy": "#1F6F78",
    "late": "#8A5A00",
    "stale": "#B3261E",
    "out-of-range": "#7A3E9D",
    "unknown": "#69635B",
}

# Dark theme: the same roles on a deep blue-black.
DARK: Final[dict[str, str]] = {
    "bg": "#121416",
    "surface": "#1D2024",
    "text": "#EDE9E3",
    "text-muted": "#A9A39A",
    "rule": "#353A40",
    "accent": "#7DB9F0",
    "focus": "#FF9A5C",
    "series": "#7DB9F0",
    "band": "#2A323B",
    "band-edge": "#7D8794",
    "axis": "#8D877E",
    "grid": "#252A30",
    "healthy": "#5CBFC8",
    "late": "#E2A33B",
    "stale": "#FF7F72",
    "out-of-range": "#C9A0EE",
    "unknown": "#A39D95",
}

THEMES: Final[dict[str, dict[str, str]]] = {"light": LIGHT, "dark": DARK}

# Every pairing the stylesheet uses: (foreground, background, kind). WCAG 2.2 AA needs
# 4.5:1 for "text", and 3:1 for "large-text" and "ui" (graphics and focus rings).
CONTRAST_PAIRS: Final[list[tuple[str, str, ContrastKind]]] = [
    ("text", "bg", "text"),
    ("text", "surface", "text"),
    ("text-muted", "bg", "text"),
    ("text-muted", "surface", "text"),
    ("accent", "bg", "text"),
    ("accent", "surface", "text"),
    # Health colours are used as badge text, and as map dots on the page.
    *((state, "bg", "text") for state in HEALTH_STATES),
    *((state, "surface", "text") for state in HEALTH_STATES),
    ("focus", "bg", "ui"),
    ("focus", "surface", "ui"),
    ("series", "bg", "ui"),
    ("series", "band", "ui"),
    ("band-edge", "bg", "ui"),
    ("axis", "bg", "ui"),
]

# Minimum contrast ratio for each kind of pair (WCAG 2.2 AA).
AA_MINIMUM: Final[dict[ContrastKind, float]] = {
    "text": 4.5,
    "large-text": 3.0,
    "ui": 3.0,
}

# Font families: a newspaper serif for headlines and prose, and a sans with tabular
# figures for numbers, labels and tables. Both are self-hosted (SIL OFL 1.1).
FONTS: Final[dict[str, str]] = {
    "serif": '"Source Serif 4", Georgia, Cambria, "Times New Roman", serif',
    "sans": (
        'Inter, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", '
        "Arial, sans-serif"
    ),
}

# The self-hosted font files under ``assets/fonts/``: (family, file, weight).
FONT_FACES: Final[list[tuple[str, str, int]]] = [
    ("Source Serif 4", "SourceSerif4-Regular.ttf.woff2", 400),
    ("Source Serif 4", "SourceSerif4-Semibold.ttf.woff2", 600),
    ("Inter", "Inter-Regular.woff2", 400),
    ("Inter", "Inter-SemiBold.woff2", 600),
]

# Type scale, roughly a major third (1.25) from a 17px-equivalent body size. The
# display size, for headline numbers, grows with the viewport.
TYPE_SCALE: Final[dict[str, str]] = {
    "xs": "0.8125rem",
    "sm": "0.9375rem",
    "base": "1.0625rem",
    "md": "1.25rem",
    "lg": "1.5625rem",
    "xl": "2rem",
    "2xl": "clamp(2.25rem, 1.6rem + 2.6vw, 3rem)",
    "display": "clamp(3rem, 2rem + 5vw, 5.5rem)",
}

# Spacing scale, on a 4px (0.25rem) grid.
SPACING: Final[dict[str, str]] = {
    "1": "0.25rem",
    "2": "0.5rem",
    "3": "0.75rem",
    "4": "1rem",
    "5": "1.5rem",
    "6": "2rem",
    "7": "3rem",
    "8": "4.5rem",
}

# Line lengths: prose stays readable; the page frame holds charts and tables.
MEASURE: Final = "38rem"
PAGE_WIDTH: Final = "72rem"


def relative_luminance(colour: str) -> float:
    """Return the WCAG relative luminance of a ``#RRGGBB`` colour, from 0 to 1."""
    value = colour.removeprefix("#")
    channels = (int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))
    r, g, b = (
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(foreground: str, background: str) -> float:
    """Return the WCAG contrast ratio of two ``#RRGGBB`` colours, from 1 to 21."""
    lighter, darker = sorted(
        (relative_luminance(foreground), relative_luminance(background)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)
