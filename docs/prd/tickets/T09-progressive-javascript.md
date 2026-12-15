# T09: Map tooltips, highlighting and list filtering

- **Milestone:** M1
- **Blocked by:** [T06](T06-overview-page.md), [T07](T07-gauge-pages.md)
- **Blocks:** nothing
- **Touches:** `src/gaugewatch/site/assets/site.js`, `src/gaugewatch/site/layout.py`

## Goal

Add interaction without making anything depend on it: tooltips and keyboard focus on map dots, highlighting a gauge on the map when its list row is hovered, and filtering the lists.

## Acceptance criteria

- Plain JavaScript in one file, no libraries, loaded with `defer`
- Every interaction is reachable from the keyboard and announced sensibly to screen readers
- With JavaScript off, every page shows the same information
- Under 15 KB unminified
- `scripts/check.sh` passes, with 100% coverage of new code
