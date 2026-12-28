---
name: e2e-test
description: Use when rehearsing the complete synthetic toolbox wizard and interrupted checkpoints.
---

# End-to-end simulation

## Inputs

Use the trusted Linux x64 toolchain in [reverse review](../../docs/reverse-review.md), a frozen head and [the walkthrough](../../toolbox/README.md).

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m tools.reverse_review
```

Compare native and emulated ARM64 receipts. Verify wrong identity, prompt interruption, checkpoint replacement, replay and expiry measured from the original observation. Acknowledgement must trigger independent rechecks. Require the intended mutant failures and exact source restoration. Installation and recovery stay disabled.

## Output

Report executable digests, architectures, reproduced failures, mutation outcomes and untested platforms. Keep physical status NOT_TESTED.

## Stop

Block on surviving mutants, missing receipts or changed originals. Escalate via [bug analysis](../bug-analysis/SKILL.md). Never connect a device.
