# Gaugewatch

Gaugewatch audits the sensors behind England's river-level data. It reads the Environment Agency's open
flood-monitoring API, flags gauges that look broken - stale, flat-lined or out of range - with the evidence for each
flag, and publishes a static health report. How well it detects real faults is measured against hand-labelled
stations, not just claimed.

**Status: early.** The project is set up; the data pipeline is being built in small pull requests.

## Run it locally

You need [uv](https://docs.astral.sh/uv/getting-started/installation/); it installs the right Python itself.

```bash
uv sync                    # create .venv from uv.lock
uv run gaugewatch --help   # the command line
scripts/check.sh           # every check, the same as CI
```

## Data and licence

Readings come from the Environment Agency's
[real-time flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference).
This uses Environment Agency flood and river level data from the real-time data API (Beta), under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
Gaugewatch is not affiliated with or endorsed by the Environment Agency, and its report is not for safety-critical
use.

The code is under the [MIT licence](LICENSE).

## How this was built

Gaugewatch is built with [Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview), an AI coding agent,
under the rules in [`AGENTS.md`](AGENTS.md) and my
[engineering handbook](https://htflynn0.github.io/engineering-handbook/). The agent writes the changes and explains
them; I review every one, and I'm the only one who merges. Agents work as a separate account with Write access only,
and rulesets on `main` require a pull request, passing checks and my approval. The
[AI-use policy](https://htflynn0.github.io/engineering-handbook/principles/ai-use-policy/) explains each layer.
