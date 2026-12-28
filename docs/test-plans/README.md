# Risk-based test selection

The test designer records the exact revision, affected IDs, independent expectation, smallest successful case, nearest failure and expected diagnostic before implementation. See [case inventory](../test_cases/README.md).

| Change | Challenge | Required follow-up |
| --- | --- | --- |
| A04 or A05 | Alter one pointer while preserving the checksum. Alter one mapping count independently. | Run [handoff](../test-flows/README.md) and UFS tests. Preserve installed-state gaps. |
| A10 | Compare PPI boundaries with independently repaired checksums. | Inspect [timer oracle](../research/timer-contract.md) and recorded checksum conflict. |
| P07 | Change one interrupt tuple field and retain the others. | Use [BCL evidence](../research/bcl-interrupts.md). Do not infer protection. |
| Toolbox | Interrupt each prompt, replay old evidence and vary the original observation time. | Run [E2E rehearsal](../../skills/e2e-test/SKILL.md) with all physical gates closed. |

A module test alone cannot clear a PR. Expand by [impact](../../skills/pr-impact/SKILL.md), repeat the original failure, run applicable regression and verify exact-head reviews.
