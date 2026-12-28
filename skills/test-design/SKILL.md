---
name: test-design
description: Use when turning a hardware contract into independent offline fixtures and fault cases.
---

# Test design

## Inputs

Select a source revision, acceptance ID, legal interface and independent calculation. Read [test plans](../../docs/test-plans/README.md).

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m unittest discover -s tests -p test_timer_contract.py -v
```

Use the timer boundary example. Repair a synthetic checksum after changing an interrupt so the range guard alone must reject it. Include exact, one-under and one-over values. Use different arithmetic for the oracle. Mutate one condition per disposable copy.

## Output

Write the input, expected diagnostic, test symbol, intended mutant and restoration proof. Preserve failing cases separately from the baseline.

## Stop

Escalate ambiguous source semantics. A crash, timeout or compiler error cannot count as an assertion killing a mutant.
