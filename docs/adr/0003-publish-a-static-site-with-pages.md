# ADR-0003: Publish a static site to GitHub Pages from Actions

- **Status:** Accepted
- **Date:** 2026-12-15
- **Deciders:** htflynn0

## Context

[PRD-0001](../prd/0001-next-round.md) makes Gaugewatch's results visible as a website, aimed first at portfolio
readers. The site is rebuilt from the hourly window ([ADR-0001](0001-collect-hourly-and-keep-a-rolling-window.md)), so
it changes every hour. Gaugewatch has no runtime dependencies
([ADR-0002](0002-use-the-standard-library-for-http.md)).

## Decision

1. **Build** a static site with Gaugewatch's own code: HTML from the standard library, and charts and the map as
   inline SVG. No templating library, site generator or chart library.
2. **Publish** it to GitHub Pages **from Actions**, every hour after collection, by uploading the built site as a
   Pages artifact and deploying it. Nothing generated is committed to git. The deploy job alone gets `pages: write`
   and `id-token: write`.
3. **JavaScript** is our own and only adds to complete pages (tooltips, filtering, highlighting). Every page works
   without it.
4. **Design:** bespoke, in a data-journalism style. WCAG 2.2 AA contrast, at most two self-hosted open-licence font
   families, and light and dark modes.

## Options considered

1. **Own HTML and SVG, deployed from Actions.** No dependencies, no generated files in git, fully testable output.
   Chosen.
2. **Pages from the `data` branch.** Needs no new permissions, but every hourly rebuild would be stored in git again,
   which is the repo growth ADR-0001 avoided.
3. **A site generator (MkDocs) or a templating library (Jinja2).** Familiar, but adds dependencies, and the update PRs
   that come with them, for pages that are mostly generated tables and SVG.
4. **A JavaScript app drawing charts from JSON.** Richer interaction, but the content would be invisible without
   JavaScript and untestable in Python.

## Consequences

- htflynn0 switches the repo's Pages source to "GitHub Actions" once.
- The site URL is `https://htflynn0.github.io/gaugewatch/`.
- Our own SVG chart and map code needs tests that check its geometry, not just that it runs.
- Rich interaction (zoom, panning) stays out unless a later ADR accepts a library.
- The `data` branch keeps only small durable records (Markdown reports and daily summaries).
