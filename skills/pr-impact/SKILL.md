---
name: pr-impact
description: Use when estimating affected acceptance rows and regression scope before a PR.
---

# PR impact

## Inputs

Start with the complete path delta, baseline revision and [requirement graph](../../docs/research/requirements.md).

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m integration.requirements --id A04 --summary
python3 -B -m integration.requirements --id A05 --summary
```

Follow both producers and consumers. For A04 include storage masks, interrupt and ACPI dependencies. Check whether shared code changes helper receipts, historical reports or packaging inputs. Explicitly classify files outside the graph such as toolbox commands.

For A04 and A05 follow the [detached handoff flow](../../docs/test-flows/README.md) and [PR 163 source evidence](../../docs/research/handoff-chain.md). Include the [module reviewer](../module-review/SKILL.md) when ACPI changes affect storage.

## Output

Map each path to its affected requirements and regression commands. Record why each unaffected gate is excluded and which proofs expire on a new head.

## Stop

Ask the owner of an unmapped provider for evidence. Missing helpers never establish support. Escalate changes to licensing or frozen inputs.
