# T19: Stronger wording once accuracy is measured

- **Milestone:** M3
- **Blocked by:** [T17](T17-accuracy-figures.md), [T08](T08-method-page.md)
- **Blocks:** nothing
- **Touches:** `src/gaugewatch/site/pages/`, `README.md`

## Goal

Replace the "accuracy not measured yet" note with the measured figures, and let the headline speak as strongly as the evidence allows.

## Acceptance criteria

- Headline and README wording reviewed against the published precision
- Wording stays careful for any rule whose precision interval is wide
- `scripts/check.sh` passes, with 100% coverage of new code
