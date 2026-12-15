# T11: Automated accessibility checks for the built site

- **Milestone:** M1
- **Blocked by:** [T02](T02-design-system.md)
- **Blocks:** nothing
- **Touches:** `tests/test_site_accessibility.py`, `src/gaugewatch/site/checks.py`

## Goal

Turn the accessibility rules into tests that run on the built site, so every later page is held to them.

## Acceptance criteria

- WCAG 2.2 contrast ratios computed from the design tokens, for every listed pair, in light and dark: 4.5:1 for text, 3:1 for large text and UI
- HTML checks over every built page (standard-library parser): one `h1`, no skipped heading levels, `lang` set, every SVG has a title, every chart has a table, links have text
- Runs in `scripts/check.sh` through pytest, with no new tools
- `scripts/check.sh` passes, with 100% coverage of new code
