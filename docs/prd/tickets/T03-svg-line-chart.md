# T03: SVG line chart with a data-table alternative

- **Milestone:** M1
- **Blocked by:** [T01](T01-split-cli-and-add-site-package.md)
- **Blocks:** [T07](T07-gauge-pages.md)
- **Touches:** `src/gaugewatch/site/charts.py`, `tests/test_site_charts.py`

## Goal

Draw a gauge's hourly series as an inline SVG line chart, with its range on record as a band, and the same data as an accessible table.

## Acceptance criteria

- `line_chart(points, ...)` returns SVG with a `<title>`, `<desc>`, axes with readable time and value ticks, and CSS classes for colour (no hard-coded colours)
- Optional shaded band for the range on record, and a marker for the latest reading
- Gaps (missing hours) break the line rather than joining across them
- `data_table(points)` returns the matching `<table>` for screen readers and no-JavaScript use
- Tests check geometry: scales, tick values, gap handling, empty and single-point series
- `scripts/check.sh` passes, with 100% coverage of new code
