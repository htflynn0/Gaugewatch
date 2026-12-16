# T24: Flow rules

- **Milestone:** M4
- **Blocked by:** [T21](T21-judge-each-measure-type.md), [T15](T15-flat-line-rule.md)
- **Blocks:** [T25](T25-other-measures-on-the-site.md)
- **Touches:** `src/gaugewatch/rules.py`, `src/gaugewatch/site/model.py`, `src/gaugewatch/two_way_flow.csv` (new), `tests/test_rules.py`

## Goal

Judge river flow measures by rules for how flows fail, as proposed in the
[flow research](../../research/2026-12-16-flow-measures.md).

## Acceptance criteria

- Applies to flows in `m3/s`, `Ml/d` or `l/s`, converted to m3/s; abstraction measures and other units are unjudged
- Freshness: the existing late and stale rule
- Negative flow: below 0 at a station that isn't tidal, with a short reviewed list of known two-way gauges, each
  with a reason
- Flow frozen while level moves: flow unchanged over T15's N hourly snapshots while the same station's stage
  changed by at least 0.05 m
- Thresholds checked against the window before merging, with the counts in the pull request
- `scripts/check.sh` passes, with 100% coverage of new code

## Notes

No out-of-range rule: the API has no flow record. Getting one (Hydrology API or NRFA) is a new data source and would
need an ADR first.
