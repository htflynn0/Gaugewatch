# T22: Groundwater rules

- **Milestone:** M4
- **Blocked by:** [T21](T21-judge-each-measure-type.md), [T15](T15-flat-line-rule.md)
- **Blocks:** [T25](T25-other-measures-on-the-site.md)
- **Touches:** `src/gaugewatch/rules.py`, `src/gaugewatch/site/model.py`, `tests/test_rules.py`

## Goal

Judge groundwater boreholes by rules that fit daily uploads and slow, seasonal levels, as proposed in the
[groundwater research](../../research/2026-12-16-groundwater-measures.md).

## Acceptance criteria

- Freshness: late from 36 hours, stale from 7 days
- Range on record: the existing rule, using the station's `stageScale`, for `mAOD` measures at stations that have one
- Sudden step: a change of more than 2 m between consecutive readings, except at abstraction boreholes (`ABH`)
- Long flat line: unchanged over 7 days of new readings, worded "unchanged for 7 days", not as a fault
- Each threshold checked against the window before merging, with the counts it would flag in the pull request
- `scripts/check.sh` passes, with 100% coverage of new code
