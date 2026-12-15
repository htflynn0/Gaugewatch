# T17: Precision and recall with 95% intervals

- **Milestone:** M3
- **Blocked by:** [T16](T16-blind-evaluation-pages.md)
- **Blocks:** [T19](T19-stronger-wording.md)
- **Touches:** `src/gaugewatch/evaluation/metrics.py`, `src/gaugewatch/site/pages/method.py`, `tests/test_evaluation_metrics.py`

## Goal

Measure each rule against htflynn0's labels and publish precision and recall with Wilson 95% intervals on the method page.

## Acceptance criteria

- Wilson intervals computed in our own code, tested against known values
- `unsure` labels left out and counted; the sample size is shown next to every figure
- Recall is estimated from the stratified sample with the weighting explained
- `scripts/check.sh` passes, with 100% coverage of new code

## Notes

Needs htflynn0's labels: about 80 gauges, about 40 minutes.
