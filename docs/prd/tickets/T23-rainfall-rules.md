# T23: Rainfall rules

- **Milestone:** M4
- **Blocked by:** [T21](T21-judge-each-measure-type.md)
- **Blocks:** [T25](T25-other-measures-on-the-site.md)
- **Touches:** `src/gaugewatch/rules.py`, `src/gaugewatch/site/model.py`, `tests/test_rules.py`

## Goal

Judge rain gauges by rules for how tipping-bucket gauges fail, as proposed in the
[rainfall research](../../research/2026-12-16-rainfall-measures.md).

## Acceptance criteria

- Applies to rainfall totals in `mm` with a 15-minute or 1-hour period; others are listed as unjudged
- Freshness: the existing late and stale rule
- Impossible value: negative, or above the UK 30-minute record (80 mm) in 15 minutes or the 60-minute record (92 mm)
  in an hour
- Dry while neighbours are wet: 0 mm over the last 24 hours while at least 3 gauges within 25 km reported, with a
  median of at least 5 mm
- The neighbour thresholds checked against the window before merging, with the counts in the pull request
- `scripts/check.sh` passes, with 100% coverage of new code
