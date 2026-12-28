---
name: unit-test
description: Use when running a focused local regression for a single changed interface.
---

# Unit test

## Inputs

Obtain the package, exact failing fixture and [test inventory](../../docs/test_cases/README.md). Use a disposable trusted checkout.

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m unittest discover -s tests -p test_ufs.py -v
```

Start with the affected test and inspect its name in verbose output. In the UFS example verify that an empty status method and a damaged mapping array fail for different reasons. Rerun the whole module with its unchanged control before expanding by [impact](../pr-impact/SKILL.md).

## Output

Capture test identity, exit status, count, skips, environment and input digest. Report errors separately from failed assertions.

## Stop

Block an empty selection, skipped required test or changed fixture. Escalate to [bug analysis](../bug-analysis/SKILL.md).
