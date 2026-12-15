# ADR-0002: Use the standard library for HTTP

- **Status:** Accepted
- **Date:** 2026-12-15
- **Deciders:** htflynn0

## Context

Gaugewatch makes two kinds of request, both unauthenticated GETs that return JSON (see
[ADR-0001](0001-collect-hourly-and-keep-a-rolling-window.md)). The plan proposed `httpx` as the one runtime
dependency, for timeouts and easy faking in tests. The handbook treats every dependency as a significant decision, and
the red team noted that each one adds Dependabot pull requests that only htflynn0 can merge.

## Decision

Use `urllib.request` from the standard library, behind a small `Transport` protocol in Gaugewatch's own code. Tests use
a fake transport that serves the recorded fixtures, so no test touches the network.

## Options considered

1. **`urllib.request` behind a protocol** - no dependency; timeouts are built in; retries and errors take about 50
   lines of our own code, with tests. Chosen.
2. **`httpx`** - a nicer API and a built-in mock transport, but a runtime dependency (and its own dependencies) to keep
   updated, for two GET requests.
3. **`requests`** - widely known, but synchronous-only and also a dependency, with no advantage over `httpx` here.

## Consequences

- No runtime dependencies at all, so Dependabot only updates dev tools and actions.
- Gaugewatch owns its retry and backoff logic and must test it: timeouts, HTTP errors, malformed JSON.
- If the HTTP needs grow (concurrency, HTTP/2, streaming), revisit with a new ADR that supersedes this one.
