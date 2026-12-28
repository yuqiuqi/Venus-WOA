---
name: qa-handoff
description: Use when preparing an offline QA receipt for one immutable candidate.
---

# QA handoff

## Inputs

Collect base, head, IDs, tool versions, hashes, failed comparisons and review decisions. Consult [implementation gates](../../docs/implementation-gates.md).

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m tools.evidence
python3 -B -m tools.ledger
```

Match stored receipts to sources. The default evidence command can report NOT_RUN on success. Separate compile, full link, interface simulation, Windows execution and physical observation. Remove private captures, identifiers and vendor payloads from shared reports.

For A04 and A05 follow the [detached handoff flow](../../docs/test-flows/README.md) and [PR 163 source evidence](../../docs/research/handoff-chain.md). Keep the A04 feasibility index separate from observed results. Require native and physical evidence independently.

## Output

Provide verified digests, commands, exit states, unexecuted gates and next evidence by owner. Label candidate and published tags separately.

## Stop

Withhold readiness on stale review, missing safety evidence or mismatches. Escalate to release QA. This handoff cannot authorize publication.
