# PRD-0001: From a daily snapshot to a trustworthy health record

- **Status:** Proposed. Merging the pull request that adds it accepts it.
- **Date:** 2026-12-15
- **Owner:** htflynn0
- **Tickets:** [`tickets/`](tickets/), with their order in the [plan index](README.md)

## Problem

Gaugewatch collects every gauge's latest reading each hour, and once a day it publishes a Markdown report. The report
flags stale gauges (late after 6 hours, stale after 48 hours) and readings more than 50% beyond their range on record.
It also lists broken EA records.

The report has three gaps:

1. **It's hard to see.** It's a Markdown file on a branch, and nobody skimming a portfolio will find it or read it.
2. **It has no memory.** It can't say how long a gauge has been unhealthy, or whether a problem is new or resolved.
3. **Its flags are unmeasured.** The README promises accuracy "measured against hand-labelled stations, not just
   claimed". So far it's only claimed.

## Readers

- **Portfolio readers (first):** hiring managers and engineers who spend two minutes. They should see a polished live
  site, and the engineering judgement behind it.
- **Domain readers (the proof):** journalists, flood groups and the EA itself. They need current lists of gauges that
  look broken, with evidence, and an honest statement of how often the flags are right.

## Goals

- A live, bespoke, data-journalism site, updated hourly, that makes the gauge network's health visible at a glance.
- A per-gauge history: when each problem started, whether it's new, ongoing or resolved, and for how many days.
- Published precision and recall for each rule, with 95% intervals, from a blind-labelled sample.
- Rules for rainfall, flow and groundwater measures, based on research into how each one fails.

## Non-goals

- Alerting the EA, or anyone outside this repo, about individual gauges.
- Wales, Scotland and Northern Ireland, which use other agencies' APIs.
- Machine-learning anomaly detection. Every rule stays simple and explainable.
- A database, or any paid service.
- A page for every gauge (about 4,000). Pages are for flagged gauges and the evaluation sample.
- A backfill from the EA's daily archives.

## User stories

### M1 Visible

- As a **portfolio reader**, I open one link and see straight away how many of England's river gauges are flagged
  right now, on a map, with one headline sentence that tells me what that means.
- As a **portfolio reader**, I can tell from the design and the method page that this was built with care: accessible,
  fast, consistent, and honest about its limits.
- As a **domain reader**, I can open any flagged gauge and see its last 14 days as a chart, the rule that flagged it,
  and the evidence (last reading time, value, range on record).
- As a **domain reader**, I can filter the flagged lists and hover the map to identify gauges, and everything still
  works with JavaScript turned off.
- As a **screen-reader or keyboard user**, I get the same information: every chart has a data table, every control
  works from the keyboard, and contrast meets WCAG 2.2 AA in both light and dark modes.

### M2 History

- As a **domain reader**, I can see which problems are **new today**, which are **ongoing** (and for how many days),
  and which **resolved** since yesterday.
- As a **portfolio reader**, I see that the site has memory: "unhealthy for 9 days" reads very differently from
  "flagged".
- As the **maintainer**, I have a durable daily record of every gauge's state on the `data` branch, kept forever, so
  seasonal patterns can be measured later.

### M3 Trust

- As the **maintainer**, I can label a sample of gauges **blind**: each evidence page shows the data but not the
  rules' verdict, and I record fault, healthy or unsure in a CSV.
- As a **portfolio reader**, I see each rule's precision and recall, with 95% intervals, and how they were measured.
- As a **domain reader**, I can see gauges whose value hasn't changed for a day or more (flat-lined) flagged with the
  same evidence as the other rules.

### M4 Breadth

- As a **domain reader**, I can see rainfall, flow and groundwater measures judged by rules designed for how each of
  them fails, not by the river-level rules.

## Milestones and stopping points

Each milestone ends with a stop: everything merged, then htflynn0 decides whether to continue as planned or change
course.

| Milestone | Done when |
| --- | --- |
| **M1 Visible** | The site is live on Pages, rebuilt hourly, with an overview, a map, flagged-gauge pages and a method page. |
| **M2 History** | Daily summaries are committed to `data`, and the site shows new, ongoing and resolved problems with days unhealthy. |
| **M3 Trust** | Precision and recall are published for each rule from about 80 blind labels, and the flat-line rule is live. |
| **M4 Breadth** | Rules for rainfall, flow and groundwater are researched, built and shown on the site. |

## Implementation notes

### Constraints that hold for every ticket

- **Zero runtime dependencies** ([ADR-0002](../adr/0002-use-the-standard-library-for-http.md)). HTML is built with the
  standard library (`html.escape`, string building) and charts and the map are SVG drawn by our own code.
- **The site is static and complete without JavaScript** ([ADR-0003](../adr/0003-publish-a-static-site-with-pages.md)).
  JavaScript is our own, adds behaviour only (tooltips, filtering, highlighting), and is not tested by pytest. The
  generated HTML is.
- **Accessibility:** WCAG 2.2 AA contrast (tested from the design tokens), keyboard access, a data table for every
  chart, and light and dark modes from `prefers-color-scheme`.
- **Fonts:** at most two families, open-licence files committed to the repo with their licences, never loaded from a
  third party.
- **Wording:** careful until M3 measures accuracy: "flagged as silent", "far outside its record", and a visible note
  that accuracy isn't measured yet. Never "broken" as a fact about a named gauge.
- **No network in tests.** Site tests build from recorded fixtures into a temporary folder and inspect the HTML.
- **Licence:** every page carries the OGL attribution and the not-endorsed note.

### Building M1 Visible

- **Enabling refactor first ([T01](tickets/T01-split-cli-and-add-site-package.md)):** `cli.py` becomes one module per
  command, and a `gaugewatch.site` package appears with a `build-site` command. This lets later tickets run in
  parallel without editing the same files.
- **One shared model ([T05](tickets/T05-site-data-model.md)):** a `GaugeHealth` record per level measure (station,
  freshness, range result, the 14-day hourly series). Every page reads from it, and no page talks to the rules
  directly.
- **Map coordinates:** station records carry `easting` and `northing` (British National Grid metres), so the map is a
  linear scale of those, with no projection maths. The parser starts keeping them.
- **Deploy:** the Collect workflow gains a site build after each hourly collect, and a deploy job with `pages: write`
  and `id-token: write` (commented). htflynn0 switches Pages' source to "GitHub Actions" once, when
  [T10](tickets/T10-deploy-site-hourly.md) is ready.
- **Size budget:** the whole site under 2 MB, and each page under 300 KB including its inline SVG.

### Building M2 History

- **Daily summary:** one gzipped CSV per day on `data`, at `summaries/YYYY-MM-DD.csv.gz`, with one row per (measure,
  rule): state, value, last reading time. About 50 KB a day, kept forever.
- **Change tracking:** a problem is a (measure, rule) pair. _New_ means flagged today but not yesterday. _Resolved_
  means flagged yesterday but not today. _Days unhealthy_ counts consecutive flagged days. There's no delay against
  flapping until the history shows it's needed.
- **Reading history in the workflow:** the site build fetches the `data` branch read-only (a shallow clone of public
  data), so the hourly build can show history without the cache.

### Building M3 Trust

- **Sample:** about 40 flagged and 40 unflagged level measures, drawn with a fixed, recorded seed, and stratified by
  rule.
- **Blind evidence pages:** built like gauge pages but with every verdict removed. Labels go in
  `evaluation/labels.csv`: measure, label (`fault`, `healthy`, `unsure`), optional note.
- **Figures:** precision and recall for each rule, with Wilson 95% intervals. `unsure` labels are left out and
  counted.
- **Flat-line:** once the window holds several days, choose the threshold from the real data (how long a value stays
  exactly constant on healthy gauges). The rule is: unchanged across N hourly samples.
- **Outside evidence:** research whether EA maintenance or outage notices exist that could confirm labels. The
  [research note](../research/2026-12-16-ea-maintenance-notices.md) found none: only EA status fields, which can
  occasionally confirm a silent label, so blind labels stay the only measure.

### Building M4 Breadth

Deliberately open. [T20](tickets/T20-research-other-measure-types.md) researches how rainfall, flow and groundwater
measures fail, and proposes rules and tickets. Those tickets are added in a PR at the start of M4.

_Proposed, for htflynn0 to accept:_ T20's research notes on
[rainfall](../research/2026-12-16-rainfall-measures.md), [flow](../research/2026-12-16-flow-measures.md) and
[groundwater](../research/2026-12-16-groundwater-measures.md) lead to five tickets:

- [T21](tickets/T21-judge-each-measure-type.md): classify each measure's type, so each is judged only by its own
  rules. Groundwater boreholes leave the river rules, which today mark most of them "late" because they upload once
  or twice a day.
- [T22](tickets/T22-groundwater-rules.md): groundwater freshness for daily uploads, range on record where it exists,
  sudden steps and long flat lines.
- [T23](tickets/T23-rainfall-rules.md): rainfall impossible values, and gauges dry while their neighbours are wet.
- [T24](tickets/T24-flow-rules.md): negative flow, and flow frozen while the river level moves.
- [T25](tickets/T25-other-measures-on-the-site.md): the new types on the overview, map, gauge and method pages.

No out-of-range rule is proposed for rainfall or flow: the API has no range on record for them, and getting one is a
new data source that would need an ADR.

## Process

- **Tickets** live in [`tickets/`](tickets/). Each lists what blocks it, what it blocks, and the files it touches.
  Each pull request names its ticket.
- **Parallel work:** sub-agents in separate git worktrees take every unblocked ticket. Tickets that touch the same
  files go one after another.
- **Review queue:** no new ticket starts while 5 or more pull requests await review. Every pull request still runs
  the full checks, and htflynn0 alone merges.
- **Milestone stop:** at the end of each milestone, everything is merged before the next starts.

## Risks

| Risk | Mitigation |
| --- | --- |
| A public page implies a named gauge is broken when it isn't | Careful wording until M3, with evidence on every page and the non-endorsement note |
| Bespoke design work balloons | Design tokens and layout land first in one reviewed ticket ([T02](tickets/T02-design-system.md)); pages reuse them |
| Parallel pull requests conflict | The T01 refactor, a "touches" list on each ticket, and same-file tickets in sequence |
| The hourly deploy fails silently | The existing `collect-failure` issue covers the whole workflow |
| The Actions cache is lost | The site shows "insufficient history" until the window refills; summaries on `data` survive |
| Labelling takes longer than expected | About 80 gauges, about 40 minutes; the pages make each label quick |
