---
name: pr-review
description: Use when deciding whether independent review and regression cover the exact proposed merge.
---

# PR review

## Inputs

Obtain the actual base and head, full diff, [review contract](../../docs/reverse-review.md), test receipts and artifact hashes. Keep prior verdicts hidden during independent inspection.

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m unittest discover -s tests -p test_ledger.py -v
```

Check for unsupported status changes. Reproduce findings and require their targeted retests and full applicable regression. Require three consecutive clean blind reviews and a completed clean GitHub receipt for the identical head. Verify base and unresolved threads immediately before any authorized merge.

## Output

Give a merge or hold recommendation with exact hashes and links. After authorized integration verify main, changed files and both ledgers separately.

## Stop

Hold on a running receipt, changed head, stale base or unresolved finding. Restart review after changes and escalate denied operations. Never publish a release from review.
