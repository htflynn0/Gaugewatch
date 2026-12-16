# T25: Show rainfall, flow and groundwater on the site

- **Milestone:** M4
- **Blocked by:** [T22](T22-groundwater-rules.md), [T23](T23-rainfall-rules.md), [T24](T24-flow-rules.md), [T14](T14-history-on-the-site.md)
- **Blocks:** nothing
- **Touches:** `src/gaugewatch/site/pages/`, `src/gaugewatch/site/model.py`, `src/gaugewatch/site/charts.py`, `src/gaugewatch/site/map.py`

## Goal

Show flagged rain gauges, flow measures and boreholes on the site with the same evidence as river gauges, each
under its own heading and its own rules.

## Acceptance criteria

- The overview gives counts per measure type, and the map can show each type (without JavaScript, as separate
  lists or maps)
- Gauge pages chart each type appropriately: rainfall as bars of totals, flow and groundwater as lines, with units
- The method page describes each type's rules, thresholds and limits, with links to the research notes
- The site stays within its size budget, and the accessibility checks pass
- `scripts/check.sh` passes, with 100% coverage of new code
