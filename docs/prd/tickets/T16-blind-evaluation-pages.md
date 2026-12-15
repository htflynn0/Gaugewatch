# T16: Evaluation sample and blind evidence pages

- **Milestone:** M3
- **Blocked by:** [T07](T07-gauge-pages.md)
- **Blocks:** [T17](T17-accuracy-figures.md)
- **Touches:** `src/gaugewatch/evaluation/`, `evaluation/`, `tests/test_evaluation_sample.py`

## Goal

Draw a stratified sample (about 40 flagged, 40 unflagged) with a recorded seed, and build an evidence page per gauge that hides every verdict, plus a labels CSV to fill in.

## Acceptance criteria

- The sample, its seed and the date are committed in `evaluation/`
- Evidence pages show the chart, data table and station details, with no rule names, flags or colours that reveal a verdict
- `evaluation/labels.csv` lists the sampled measures with empty `label` and `note` columns (`fault`, `healthy`, `unsure`)
- `scripts/check.sh` passes, with 100% coverage of new code
