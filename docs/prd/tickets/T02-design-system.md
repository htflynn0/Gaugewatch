# T02: Design system: type, colour, layout and base template

- **Milestone:** M1
- **Blocked by:** [T01](T01-split-cli-and-add-site-package.md)
- **Blocks:** [T06](T06-overview-page.md), [T07](T07-gauge-pages.md), [T08](T08-method-page.md), [T11](T11-accessibility-checks.md)
- **Touches:** `src/gaugewatch/site/assets/`, `src/gaugewatch/site/layout.py`, `tests/test_site_layout.py`

## Goal

Set the bespoke data-journalism look once, so every page reuses it: design tokens, two self-hosted font families, a page shell, light and dark modes.

## Acceptance criteria

- CSS custom properties for colour, type scale and spacing, with a light and a dark set (`prefers-color-scheme`)
- At most two open-licence font families committed under `site/assets/fonts/` with their licence files; no third-party requests
- `layout.page(title, body, ...)` returns a complete HTML document: skip link, landmarks, header, footer with OGL attribution and not-endorsed note
- A style-guide page in the build output showing type, colours, a sample table and a sample callout, for review
- Every text and UI colour pair is listed so T11 can test its contrast
- `scripts/check.sh` passes, with 100% coverage of new code

## Notes

Candidate fonts: a newspaper-style serif for headlines and body (such as Source Serif 4) and a sans with tabular figures for numbers and labels (such as Inter). Final choice in the PR.
