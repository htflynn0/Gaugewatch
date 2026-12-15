# T04: Dots-only SVG map of England

- **Milestone:** M1
- **Blocked by:** [T01](T01-split-cli-and-add-site-package.md)
- **Blocks:** [T06](T06-overview-page.md)
- **Touches:** `src/gaugewatch/models.py`, `src/gaugewatch/parse.py`, `src/gaugewatch/site/map.py`, `tests/test_site_map.py`, `tests/test_parse.py`

## Goal

Plot every level gauge as a dot coloured by health, using British National Grid coordinates, with no outline and no projection maths.

## Acceptance criteria

- The parser keeps each station's `easting` and `northing` (optional fields; missing or invalid values reported, not fatal)
- `gauge_map(gauges)` returns SVG scaled linearly from grid metres, north up, preserving aspect ratio
- Dots carry CSS classes by health (healthy, late, stale, out of range) and `data-` attributes for T09's tooltips; flagged gauges are drawn above healthy ones
- Each flagged dot links to its gauge page; the SVG has a title and a text summary
- Tests check the projection on known points and the draw order
- `scripts/check.sh` passes, with 100% coverage of new code
