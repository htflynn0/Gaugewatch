# T26: Test the site script in a headless browser

- **Milestone:** M1 (follow-up)
- **Blocked by:** [T09](T09-progressive-javascript.md)
- **Blocks:** nothing
- **Touches:** `pyproject.toml`, `uv.lock`, `tests/test_site_browser.py`, `tests/conftest.py`, `scripts/check.sh`,
  `.github/workflows/ci.yml`

## Goal

Check that `site.js` actually works in a real browser, keyboard and screen-reader paths included, as
[ADR-0004](../../adr/0004-test-the-site-script-in-a-headless-browser.md) decides.

## Acceptance criteria

- Playwright for Python and its pytest plugin in the `dev` group, pinned exactly; no runtime dependency
- Tests marked `browser`, run on a site built from recorded fixtures and opened from disk, never the network
- They check: the tooltip on hover and on keyboard focus, and Esc hiding it; a row and its dot highlighted together,
  from either side; filtering hides rows, fades their dots and updates the `role="status"` count; the map's links are
  named once the script runs; with JavaScript off, every page has the same text as with it on
- A CI job runs them with Chromium installed and cached; actions pinned to full commit SHAs
- `scripts/check.sh` runs them when Chromium is installed, and otherwise says they were skipped
- `scripts/check.sh` passes, with 100% coverage of new Python code
