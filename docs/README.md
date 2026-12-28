# Venus engineering knowledge base

The engineering lead maintains this index. Work from a trusted Linux checkout. Start with the [engineering contract](../AGENTS.md), [specialist roles](../skills/README.md) and [roadmap](ROADMAP.md). Keep historical evidence at its original URL.

## First investigation • A04 storage and A05 ACPI

1. Use [PR impact](../skills/pr-impact/SKILL.md) to trace both requirements in the [ledger](offline-ledger.tsv). Inspect [the original criteria](hardware-acceptance.csv). The A04 feasibility index is a historical planning estimate. It measures neither completion nor physical acceptance.
2. Assign [module review](../skills/module-review/SKILL.md). Compare the [UFS resources](research/storage-contract.md), [ACPI resources](research/acpi-board-resources.md) and [PR 163 handoff research](research/handoff-chain.md). Follow the [exact offline replay](test-flows/README.md).
3. Use [QA handoff](../skills/qa-handoff/SKILL.md) to record what ran, what was modeled and which OS and device observations remain missing. Check [implementation gates](implementation-gates.md) separately.

## Working references

| Destination | Use |
| --- | --- |
| [Glossary](glossary.md) | Interpret scope and receipts |
| [Technical dependencies](tech/README.md) | Locate the first unresolved boot dependency |
| [Test plans](test-plans/README.md) | Select affected interfaces and oracles |
| [Case inventory](test_cases/README.md) | Find existing executable test symbols |
| [Failure tickets](tickets/README.md) | Reproduce and route an evidence gap |
| [Historical records](_archive/README.md) | Compare snapshots without changing them |
| [Specialist maintenance](superpowers/README.md) | Validate role guidance and navigation |
| [Reverse review](reverse-review.md) | Challenge guards and invalidate stale approvals |

Run `python3 -B -m validation.knowledge` from the root to check these routes and case bindings. It reads trusted source without running documented commands. Its scope is the local inline links on the navigation pages and eleven roles, selected Python symbols, and the PR 163 evidence table. Review other prose and historical references manually.
