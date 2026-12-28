---
name: daily-ut
description: Use when manually checking a trusted checkout for unit regressions and evidence drift.
---

# Daily unit tests

## Inputs

Use Python 3.12, a frozen revision and the preceding comparable [offline validation](../../docs/offline-validation.md) record.

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.ledger
```

Compare discovered names, counts, skips and failures with the previous run. Inspect all 68 rows. Default discovery omits check_ modules, Go and C replays. Select those by impact. This manual checklist creates no schedule, CI job or release.

## Output

Report tools, revision, commands, counts, first failure, ledger status and omitted checks.

## Stop

Investigate unexplained disappearance or promotion through [bug analysis](../bug-analysis/SKILL.md). Never adjust a pin to clear a failure.
