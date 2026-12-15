# T08: Method page: rules, data, licence and limits

- **Milestone:** M1
- **Blocked by:** [T02](T02-design-system.md)
- **Blocks:** [T19](T19-stronger-wording.md)
- **Touches:** `src/gaugewatch/site/pages/method.py`, `tests/test_site_method.py`

## Goal

Explain plainly how Gaugewatch works: where the data comes from, each rule and its threshold, what it can't tell, and that accuracy isn't measured yet.

## Acceptance criteria

- Thresholds are read from the code's constants, never repeated by hand
- Links to the ADRs, the PRD and the repository
- States the non-goals that matter to readers (no alerts, England only, not for safety-critical use)
- `scripts/check.sh` passes, with 100% coverage of new code
