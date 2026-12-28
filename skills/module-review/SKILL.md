---
name: module-review
description: Use when reviewing a parser, driver helper or dependency change against a pinned interface.
---

# Module review

## Inputs

Collect candidate and base hashes, IDs, license, source pins and an independent oracle. Read [dependency selection](../../docs/research/requirements.md).

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m integration.requirements --id C07 --summary
```

Use C07 to distinguish capture from its codec dependencies. Repeat for the affected ID. Inspect provider closure, missing symbols, integer bounds, contradictory inputs and failure outputs. Test whether an incorrect implementation survives. Read the complete diff before prior verdicts.

For A04 and A05 follow the [detached handoff flow](../../docs/test-flows/README.md) and [PR 163 source evidence](../../docs/research/handoff-chain.md). Check the ordered pointers and send the exact replay scope to [QA](../qa-handoff/SKILL.md).

## Output

Report the exact revision, dependencies, evidence limits and actionable findings by source line, reproducer and expected result.

## Stop

Escalate missing provenance, unresolved ownership or unsafe assumptions to the driver lead. Keep [implementation gates](../../docs/implementation-gates.md) separate.
