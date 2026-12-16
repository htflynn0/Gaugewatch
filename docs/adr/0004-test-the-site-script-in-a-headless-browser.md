# ADR-0004: Test the site script in a headless browser with Playwright

- **Status:** Accepted
- **Date:** 2026-12-16
- **Deciders:** htflynn0

## Context

[ADR-0003](0003-publish-a-static-site-with-pages.md) lets the site carry our own JavaScript, as long as it only adds
to complete pages. T09 added that script (`src/gaugewatch/site/assets/site.js`): map tooltips, a table row and its map
dot highlighted together, and table filters with a spoken count. The PRD keeps JavaScript out of pytest, so today's
tests check only the HTML the script relies on, its size and its class names. Nothing checks that it works: a typo
would ship silently, and so would a keyboard or screen-reader regression, which is the part most easily broken and
least often tried by hand.

Gaugewatch has no runtime dependencies ([ADR-0002](0002-use-the-standard-library-for-http.md)). Development tools are
a separate matter: the `dev` group already holds pytest, mypy, ruff and zizmor, and `scripts/check.sh` fetches
markdownlint through Node.

## Decision

1. **Use [Playwright for Python](https://playwright.dev/python/)** with its pytest plugin, as a **development
   dependency only**, pinned exactly like zizmor. The site and the package gain no dependencies.
2. **Run headless Chromium** against a site built from the recorded fixtures into a temporary folder and opened from
   disk, so the tests never touch the network.
3. **Mark the tests `browser`.** CI runs them in their own job, which installs Chromium (cached between runs).
   Locally, `scripts/check.sh` runs them when Chromium is installed and otherwise skips them with a message, as it does
   for lychee.
4. **Test behaviour a person would notice:** the tooltip on hover and on keyboard focus, Esc dismissing it, row and dot
   highlighting, filtering and its spoken count, the map's links being named once the script runs, and every page
   showing the same information with JavaScript turned off.

## Options considered

1. **Playwright for Python, headless Chromium.** A real browser, so focus, layout and the accessibility tree are real;
   written in pytest like every other test. Costs a large browser download in CI (cacheable) and one exact-pinned dev
   dependency. Chosen.
2. **A DOM emulator (jsdom) through Node.** Lighter, and Node is already used for markdownlint, but it does no layout
   or real focus handling, which is exactly where the script's risk lies; and the tests would be JavaScript, outside
   pytest.
3. **Selenium.** Also a real browser, but needs a matching driver and is slower and flakier to set up than Playwright.
4. **Keep testing by hand.** No new tools, but it relies on someone remembering to try the keyboard and screen-reader
   paths on every change to the script.

## Consequences

- CI gains a browser-test job, roughly a minute longer with a warm cache.
- `uv.lock` gains Playwright and its few dependencies; Dependabot proposes their updates like any other.
- Browser binaries download from Playwright's own servers, not PyPI. The version pin fixes which build is fetched.
- Contributors without Chromium installed still get a passing `scripts/check.sh`; CI is the backstop.
- Coverage figures stay Python-only; the browser tests are judged by what they check, not by a percentage.
