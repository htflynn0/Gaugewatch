# Plan: PRD-0001 tickets

The tickets for [PRD-0001](0001-next-round.md). A ticket can start when everything it's blocked by is merged.
Tickets in the same row of a milestone can run in parallel.

| Ticket | Milestone | Title | Blocked by |
| --- | --- | --- | --- |
| [T01](tickets/T01-split-cli-and-add-site-package.md) | M1 | Split the CLI into command modules and add the site package | - |
| [T02](tickets/T02-design-system.md) | M1 | Design system: type, colour, layout and base template | T01 |
| [T03](tickets/T03-svg-line-chart.md) | M1 | SVG line chart with a data-table alternative | T01 |
| [T04](tickets/T04-svg-map.md) | M1 | Dots-only SVG map of England | T01 |
| [T05](tickets/T05-site-data-model.md) | M1 | One health record per gauge for every page | T01 |
| [T06](tickets/T06-overview-page.md) | M1 | Overview page: headline, map and flagged lists | T02, T04, T05 |
| [T07](tickets/T07-gauge-pages.md) | M1 | A page for each flagged gauge | T02, T03, T05 |
| [T08](tickets/T08-method-page.md) | M1 | Method page: rules, data, licence and limits | T02 |
| [T09](tickets/T09-progressive-javascript.md) | M1 | Map tooltips, highlighting and list filtering | T06, T07 |
| [T10](tickets/T10-deploy-site-hourly.md) | M1 | Build and deploy the site hourly to Pages | T01 |
| [T11](tickets/T11-accessibility-checks.md) | M1 | Automated accessibility checks for the built site | T02 |
| [T12](tickets/T12-daily-summary.md) | M2 | Daily per-gauge summary on the data branch | T05 |
| [T13](tickets/T13-change-tracking.md) | M2 | New, ongoing and resolved problems | T12 |
| [T14](tickets/T14-history-on-the-site.md) | M2 | Show history on the site | T13, T06, T07, T10 |
| [T15](tickets/T15-flat-line-rule.md) | M3 | Flat-line rule | T05 |
| [T16](tickets/T16-blind-evaluation-pages.md) | M3 | Evaluation sample and blind evidence pages | T07 |
| [T17](tickets/T17-accuracy-figures.md) | M3 | Precision and recall with 95% intervals | T16 |
| [T18](tickets/T18-research-ea-maintenance-notices.md) | M3 | Research EA maintenance and outage notices | - |
| [T19](tickets/T19-stronger-wording.md) | M3 | Stronger wording once accuracy is measured | T17, T08 |
| [T20](tickets/T20-research-other-measure-types.md) | M4 | Research how rainfall, flow and groundwater measures fail | - |
| [T21](tickets/T21-judge-each-measure-type.md) | M4 | Judge each measure type by its own rules | T20 |
| [T22](tickets/T22-groundwater-rules.md) | M4 | Groundwater rules | T21, T15 |
| [T23](tickets/T23-rainfall-rules.md) | M4 | Rainfall rules | T21 |
| [T24](tickets/T24-flow-rules.md) | M4 | Flow rules | T21, T15 |
| [T25](tickets/T25-other-measures-on-the-site.md) | M4 | Show rainfall, flow and groundwater on the site | T22, T23, T24, T14 |
| [T26](tickets/T26-browser-tests.md) | M1 | Test the site script in a headless browser | T09 |

## Dependencies

```mermaid
flowchart LR
    subgraph M1
        T01["T01"]
        T02["T02"]
        T03["T03"]
        T04["T04"]
        T05["T05"]
        T06["T06"]
        T07["T07"]
        T08["T08"]
        T09["T09"]
        T10["T10"]
        T11["T11"]
        T26["T26"]
    end
    subgraph M2
        T12["T12"]
        T13["T13"]
        T14["T14"]
    end
    subgraph M3
        T15["T15"]
        T16["T16"]
        T17["T17"]
        T18["T18"]
        T19["T19"]
    end
    subgraph M4
        T20["T20"]
        T21["T21"]
        T22["T22"]
        T23["T23"]
        T24["T24"]
        T25["T25"]
    end
    T01 --> T02
    T01 --> T03
    T01 --> T04
    T01 --> T05
    T02 --> T06
    T04 --> T06
    T05 --> T06
    T02 --> T07
    T03 --> T07
    T05 --> T07
    T02 --> T08
    T06 --> T09
    T07 --> T09
    T01 --> T10
    T02 --> T11
    T09 --> T26
    T05 --> T12
    T12 --> T13
    T13 --> T14
    T06 --> T14
    T07 --> T14
    T10 --> T14
    T05 --> T15
    T07 --> T16
    T16 --> T17
    T17 --> T19
    T08 --> T19
    T20 --> T21
    T21 --> T22
    T15 --> T22
    T21 --> T23
    T21 --> T24
    T15 --> T24
    T22 --> T25
    T23 --> T25
    T24 --> T25
    T14 --> T25
```

## Waves (as parallel as the dependencies allow)

1. **M1:** T01
2. **M1:** T02, T03, T04, T05, T10
3. **M1:** T06, T07, T08, T11
4. **M1:** T09
5. **M2:** T12
6. **M2:** T13
7. **M2:** T14
8. **M3:** T15, T16, T18
9. **M3:** T17
10. **M3:** T19
11. **M4:** T20
12. **M4:** T21
13. **M4:** T22, then T23, then T24 (all three edit `rules.py` and `site/model.py`, so they go one after another)
14. **M4:** T25

T26 (browser tests for the site script) was added after T09 shipped; it can run any time.
