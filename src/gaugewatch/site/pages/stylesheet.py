"""The site's stylesheet, ``style.css``, generated from the design tokens.

Colours, type sizes and spacing come only from :mod:`gaugewatch.site.tokens`, as CSS
custom properties (``--gw-<token>``). The rules below use ``var(...)`` and never a
literal colour, so changing a token changes the whole site, light and dark.
"""

from gaugewatch.site.build import SiteInput
from gaugewatch.site.tokens import (
    DARK,
    FONT_FACES,
    FONTS,
    HEALTH_STATES,
    LIGHT,
    MEASURE,
    PAGE_WIDTH,
    SPACING,
    TYPE_SCALE,
)


def build(site: SiteInput) -> dict[str, str]:
    """Return ``style.css``."""
    return {"style.css": stylesheet()}


def stylesheet() -> str:
    """Return the whole stylesheet: font faces, tokens, then the rules."""
    parts = (
        "/* Gaugewatch: generated from gaugewatch/site/tokens.py. Do not edit. */",
        _font_faces(),
        _root(),
        _RULES.strip(),
        _health_rules(),
    )
    return "\n".join(parts) + "\n"


def _font_faces() -> str:
    # style.css sits at the site root and the fonts are copied to assets/fonts/.
    return "\n".join(
        f'@font-face {{ font-family: "{family}"; font-style: normal; '
        f"font-weight: {weight}; font-display: swap; "
        f'src: url("assets/fonts/{file}") format("woff2"); }}'
        for family, file, weight in FONT_FACES
    )


def _declarations(prefix: str, values: dict[str, str]) -> list[str]:
    return [f"  --gw-{prefix}{name}: {value};" for name, value in values.items()]


def _root() -> str:
    light = [
        "  color-scheme: light dark;",
        *_declarations("", LIGHT),
        *_declarations("font-", FONTS),
        *_declarations("size-", TYPE_SCALE),
        *_declarations("space-", SPACING),
        f"  --gw-measure: {MEASURE};",
        f"  --gw-page-width: {PAGE_WIDTH};",
    ]
    dark = ["  " + line for line in _declarations("", DARK)]
    return "\n".join(
        [
            ":root {",
            *light,
            "}",
            "@media (prefers-color-scheme: dark) {",
            "  :root {",
            *dark,
            "  }",
            "}",
            "/* Print always uses the light theme. */",
            "@media print {",
            "  :root {",
            *["  " + line for line in _declarations("", LIGHT)],
            "  }",
            "}",
        ]
    )


def _health_rules() -> str:
    # Each health class names its colour in --gw-status; badges and SVG read it.
    lines = [
        f".gw-{state} {{ --gw-status: var(--gw-{state}); }}" for state in HEALTH_STATES
    ]
    selectors = ", ".join(f"svg .gw-{state}" for state in HEALTH_STATES)
    lines.append(f"{selectors} {{ fill: var(--gw-status); }}")
    return "\n".join(lines)


_RULES = """
/* Base */
*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
body {
  margin: 0;
  background: var(--gw-bg);
  color: var(--gw-text);
  font-family: var(--gw-font-serif);
  font-size: var(--gw-size-base);
  line-height: 1.55;
  font-kerning: normal;
  font-variant-numeric: oldstyle-nums proportional-nums;
  text-rendering: optimizeLegibility;
}
img, svg { max-width: 100%; height: auto; }

/* Type */
h1, h2, h3, h4 {
  font-family: var(--gw-font-serif);
  font-weight: 600;
  line-height: 1.15;
  letter-spacing: -0.01em;
  margin: var(--gw-space-6) 0 var(--gw-space-3);
  text-wrap: balance;
  font-variant-numeric: lining-nums;
}
h1 { font-size: var(--gw-size-2xl); margin-top: var(--gw-space-5); }
h2 { font-size: var(--gw-size-xl); }
h3 { font-size: var(--gw-size-lg); }
h4 { font-size: var(--gw-size-md); }
p, ul, ol, dl, blockquote {
  margin: 0 0 var(--gw-space-4);
  max-width: var(--gw-measure);
}
p, li { text-wrap: pretty; }
small, .gw-small { font-size: var(--gw-size-sm); }
.gw-lede {
  font-size: var(--gw-size-md);
  line-height: 1.45;
  color: var(--gw-text);
}
.gw-kicker {
  display: block;
  margin: 0 0 var(--gw-space-2);
  font-family: var(--gw-font-sans);
  font-size: var(--gw-size-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--gw-text-muted);
}
.gw-muted { color: var(--gw-text-muted); }
.gw-sans { font-family: var(--gw-font-sans); }
.gw-num, .gw-sans { font-variant-numeric: tabular-nums lining-nums; }
hr { border: 0; border-top: 1px solid var(--gw-rule); margin: var(--gw-space-6) 0; }
code { font-size: 0.9em; }

/* Links and focus */
a {
  color: var(--gw-accent);
  text-decoration-line: underline;
  text-decoration-thickness: 1px;
  text-underline-offset: 0.18em;
}
a:hover { text-decoration-thickness: 2px; }
:focus-visible {
  outline: 3px solid var(--gw-focus);
  outline-offset: 2px;
  border-radius: 2px;
}
.gw-skip-link {
  position: absolute;
  left: var(--gw-space-4);
  top: -100%;
  z-index: 10;
  padding: var(--gw-space-2) var(--gw-space-4);
  background: var(--gw-surface);
  color: var(--gw-text);
  font-family: var(--gw-font-sans);
  font-weight: 600;
}
.gw-skip-link:focus { top: var(--gw-space-2); }
.gw-visually-hidden {
  position: absolute !important;
  width: 1px; height: 1px;
  margin: -1px; padding: 0; overflow: hidden;
  clip: rect(0 0 0 0); clip-path: inset(50%);
  white-space: nowrap; border: 0;
}

/* Page frame */
.gw-wrap {
  max-width: var(--gw-page-width);
  margin: 0 auto;
  padding: 0 var(--gw-space-5);
}
.gw-header {
  border-bottom: 1px solid var(--gw-rule);
  font-family: var(--gw-font-sans);
}
.gw-header .gw-wrap {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--gw-space-2) var(--gw-space-5);
  padding-block: var(--gw-space-4);
}
.gw-site-name {
  font-family: var(--gw-font-serif);
  font-size: var(--gw-size-lg);
  font-weight: 600;
  letter-spacing: -0.015em;
  color: var(--gw-text);
  text-decoration: none;
}
.gw-site-name:hover { text-decoration: underline; }
.gw-nav ul {
  display: flex;
  gap: var(--gw-space-5);
  margin: 0;
  padding: 0;
  list-style: none;
}
.gw-nav a {
  color: var(--gw-text);
  font-size: var(--gw-size-sm);
  font-weight: 600;
  text-decoration: none;
  padding-block: var(--gw-space-1);
  border-bottom: 2px solid transparent;
}
.gw-nav a:hover, .gw-nav a[aria-current="page"] { border-bottom-color: currentColor; }
main { display: block; padding-block: var(--gw-space-5) var(--gw-space-8); }
.gw-footer {
  border-top: 1px solid var(--gw-rule);
  background: var(--gw-surface);
  color: var(--gw-text-muted);
  font-family: var(--gw-font-sans);
  font-size: var(--gw-size-sm);
  padding-block: var(--gw-space-6);
}
.gw-footer p { max-width: var(--gw-measure); }
.gw-footer a { color: var(--gw-accent); }

/* Layout: a grid that puts a short explanation beside a chart or a figure */
.gw-grid {
  display: grid;
  gap: var(--gw-space-6);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr));
  margin-block: var(--gw-space-6);
}
.gw-aside-layout {
  display: grid;
  gap: var(--gw-space-5) var(--gw-space-7);
  margin-block: var(--gw-space-6);
}
@media (min-width: 52rem) {
  .gw-aside-layout {
    grid-template-columns: minmax(14rem, 1fr) 2.2fr;
    align-items: start;
  }
}
.gw-section { margin-block: var(--gw-space-8); }

/* Headline numbers */
.gw-figures {
  display: grid;
  gap: var(--gw-space-5) var(--gw-space-7);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 13rem), 1fr));
  margin-block: var(--gw-space-6);
  padding-top: var(--gw-space-4);
  border-top: 3px solid var(--gw-text);
}
.gw-figure { margin: 0; }
.gw-figure-value {
  display: block;
  font-family: var(--gw-font-sans);
  font-size: var(--gw-size-display);
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.035em;
  font-variant-numeric: tabular-nums lining-nums;
  color: var(--gw-status, var(--gw-text));
}
.gw-figure-label {
  display: block;
  margin-top: var(--gw-space-2);
  max-width: 22rem;
  font-size: var(--gw-size-base);
  line-height: 1.4;
}
.gw-figure-note {
  display: block;
  margin-top: var(--gw-space-1);
  font-family: var(--gw-font-sans);
  font-size: var(--gw-size-xs);
  color: var(--gw-text-muted);
}

/* Callouts */
.gw-callout {
  max-width: var(--gw-measure);
  margin: var(--gw-space-5) 0;
  padding: var(--gw-space-4) var(--gw-space-5);
  background: var(--gw-surface);
  border-left: 4px solid var(--gw-accent);
}
.gw-callout > :last-child { margin-bottom: 0; }
.gw-callout-title {
  margin: 0 0 var(--gw-space-2);
  font-family: var(--gw-font-sans);
  font-size: var(--gw-size-sm);
  font-weight: 600;
  letter-spacing: 0.02em;
}

/* Badges: a health class sets the colour */
.gw-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.4em;
  font-family: var(--gw-font-sans);
  font-size: var(--gw-size-xs);
  font-weight: 600;
  letter-spacing: 0.02em;
  white-space: nowrap;
  color: var(--gw-status, var(--gw-text-muted));
}
.gw-badge::before {
  content: "";
  width: 0.7em;
  height: 0.7em;
  border-radius: 50%;
  background: currentColor;
  flex: none;
}

/* Tables */
.gw-table-wrap { overflow-x: auto; margin-block: var(--gw-space-5); }
table {
  border-collapse: collapse;
  font-family: var(--gw-font-sans);
  font-size: var(--gw-size-sm);
  line-height: 1.4;
  font-variant-numeric: lining-nums;
}
caption {
  caption-side: top;
  text-align: left;
  padding-bottom: var(--gw-space-3);
  font-family: var(--gw-font-serif);
  font-size: var(--gw-size-md);
  font-weight: 600;
  color: var(--gw-text);
}
th, td {
  padding: var(--gw-space-2) var(--gw-space-4) var(--gw-space-2) 0;
  text-align: left;
  vertical-align: baseline;
  border-bottom: 1px solid var(--gw-rule);
}
th:last-child, td:last-child { padding-right: 0; }
thead th {
  font-size: var(--gw-size-xs);
  font-weight: 600;
  color: var(--gw-text-muted);
  border-bottom: 2px solid var(--gw-text);
  vertical-align: bottom;
}
tbody th { font-weight: 600; }
th.gw-num, td.gw-num {
  text-align: right;
  font-variant-numeric: tabular-nums lining-nums;
  white-space: nowrap;
}

/* Charts (inline SVG drawn by gaugewatch.site.charts) */
.gw-chart { display: block; width: 100%; height: auto; overflow: visible; }
.gw-chart-line {
  fill: none;
  stroke: var(--gw-series);
  stroke-width: 2;
  stroke-linejoin: round;
  stroke-linecap: round;
  vector-effect: non-scaling-stroke;
}
.gw-chart-band {
  fill: var(--gw-band);
  stroke: var(--gw-band-edge);
  stroke-width: 1;
  stroke-dasharray: 4 3;
  vector-effect: non-scaling-stroke;
}
.gw-chart-latest {
  fill: var(--gw-series);
  stroke: var(--gw-bg);
  stroke-width: 2;
  vector-effect: non-scaling-stroke;
}
.gw-chart-axis {
  fill: none;
  stroke: var(--gw-axis);
  stroke-width: 1;
  shape-rendering: crispEdges;
  vector-effect: non-scaling-stroke;
}
.gw-chart-grid {
  fill: none;
  stroke: var(--gw-grid);
  stroke-width: 1;
  shape-rendering: crispEdges;
  vector-effect: non-scaling-stroke;
}
.gw-chart-label {
  fill: var(--gw-text-muted);
  stroke: none;
  font-family: var(--gw-font-sans);
  font-size: 12px;
  font-variant-numeric: tabular-nums lining-nums;
}

/* Map (inline SVG drawn by gaugewatch.site.map) */
.gw-map { display: block; width: 100%; height: auto; }
.gw-map-dot {
  fill: var(--gw-status, var(--gw-unknown));
  stroke: var(--gw-bg);
  stroke-width: 0.75;
  vector-effect: non-scaling-stroke;
}
/* Unflagged gauges: one path per health, each dot a round-capped zero-length stroke. */
.gw-map-dots {
  fill: none;
  stroke: var(--gw-status, var(--gw-unknown));
}

/* Added by assets/site.js: map tooltip, linked highlighting, table filters */
.gw-tooltip {
  position: absolute;
  max-width: 16rem;
  padding: var(--gw-space-1) var(--gw-space-2);
  background: var(--gw-surface);
  color: var(--gw-text);
  border: 1px solid var(--gw-rule);
  font-family: var(--gw-font-sans);
  font-size: 0.875rem;
  pointer-events: none;
}
.gw-map-dot.gw-is-active { stroke: var(--gw-text); stroke-width: 3; }
.gw-map-dot.gw-is-dimmed { opacity: 0.25; }
tr.gw-is-active > * { background: var(--gw-surface); }
.gw-filter {
  display: flex;
  flex-wrap: wrap;
  gap: var(--gw-space-2);
  align-items: center;
}
.gw-filter input {
  font: inherit;
  color: var(--gw-text);
  background: var(--gw-bg);
  border: 1px solid var(--gw-text-muted);
  padding: var(--gw-space-1) var(--gw-space-2);
}
.gw-filter-status { color: var(--gw-text-muted); }

/* Style guide swatches and samples */
.sg-swatches { list-style: none; padding: 0; columns: 2 12rem; max-width: none; }
.sg-swatches li { display: flex; gap: var(--gw-space-2); align-items: center; }
.sg-swatch {
  width: 1.5rem;
  height: 1.5rem;
  flex: none;
  border: 1px solid var(--gw-rule);
}
.sg-sample { display: inline-block; padding: 0 var(--gw-space-2); font-weight: 600; }

/* Print: ink on paper, no navigation, URLs after external links */
@media print {
  body { font-size: 11pt; background: none; }
  .gw-skip-link, .gw-nav { display: none; }
  .gw-header, .gw-footer { border: 0; background: none; padding-block: 0; }
  .gw-callout { background: none; }
  main { padding-block: 0; }
  a { color: inherit; }
  main a[href^="http"]::after {
    content: " (" attr(href) ")";
    font-size: 0.85em;
    word-break: break-all;
  }
  .gw-callout { border: 1px solid; }
  h1, h2, h3, h4, caption { break-after: avoid; }
  tr, .gw-figure, .gw-chart, .gw-map { break-inside: avoid; }
}

/* Motion: the site animates nothing; keep it that way for those who ask */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
"""
