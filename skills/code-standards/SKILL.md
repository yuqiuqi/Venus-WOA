---
name: code-standards
description: Use when checking original driver support code for portability, bounds and redistribution risks.
---

# Code standards

## Inputs

Review the changed implementation, language version, target ABI and [source policy](../../THIRD_PARTY.md).

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m unittest discover -s tests -p check_link.py -v
```

Check fixed-width types and endian decoding, unaligned input, size before dereference and overflow before addition. Compare undefined symbols and calling conventions. The example exercises link diagnostics. For changed objects use the [driver checks](../venus-offline/SKILL.md) and inspect the full result.

## Output

List interface invariants, compiler diagnostics, provenance and excluded payloads. Distinguish a freestanding object from a linked WDK driver.

## Stop

Reject substituted imports, speculative register values, copied restricted material and hidden device access. Escalate to security review.
