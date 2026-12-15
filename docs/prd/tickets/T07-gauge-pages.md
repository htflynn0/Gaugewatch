# T07: A page for each flagged gauge

- **Milestone:** M1
- **Blocked by:** [T02](T02-design-system.md), [T03](T03-svg-line-chart.md), [T05](T05-site-data-model.md)
- **Blocks:** [T09](T09-progressive-javascript.md), [T14](T14-history-on-the-site.md), [T16](T16-blind-evaluation-pages.md)
- **Touches:** `src/gaugewatch/site/pages/gauge.py`, `tests/test_site_gauge.py`

## Goal

Each flagged gauge gets a page: what the rule found, in a sentence; the 14-day chart with the range on record; the evidence; station details; a link to the EA's own page for the station.

## Acceptance criteria

- One page per flagged measure, at a stable URL derived from the measure ID
- The chart has its data table; the evidence lists last reading time, value, range on record and the rule thresholds
- Station names and rivers from the API are escaped
- A gauge with no usable history shows "insufficient history" instead of an empty chart
- `scripts/check.sh` passes, with 100% coverage of new code
