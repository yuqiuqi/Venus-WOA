# A04 and A05 • detached ACPI handoff

QA owns this flow. Begin with [impact](../../skills/pr-impact/SKILL.md), then [module review](../../skills/module-review/SKILL.md). Use the [pinned PR 163 record](../research/handoff-chain.md) at merge `5744a52133d24db993313986b6fb76f4f23beade` and the [replay source](../../validation/handoff/replay.py). That record focuses on A01 boot. Its table provenance informs A04 storage and A05 interrupts. Neither driver is exercised.

The requirement summaries identify A04 storage and UFS clock helpers with the second IORT output unresolved. A05 lists PCI interrupt routing with timer and interrupt flags unresolved. Inspect [UFS routing](../research/iort-routing.md) and the [timer contract](../research/timer-contract.md). The graph alone does not select this later cross-cutting replay. Require an actual requester map, installed tables, interrupt contract and signed driver match for the exact Windows build. A04's historical 90% feasibility index is a planning estimate only.

From a trusted Linux x64 checkout use local Go 1.27.5, QEMU user 10.0.13, LLVM 19.1.7 and Python 3.12. Keep GOPROXY off and GOTOOLCHAIN local. Use the synthetic entry point first.

```sh
python3 -B -m validation.handoff.replay
```

Only with the already authorized directory containing the exact private venus-dsdt.aml use `python3 -B -m validation.handoff.replay --private SAMPLES` with SAMPLES replaced by that directory. If absent mark this separate check NOT_RUN. Never fetch an image or collect from a phone.

| PR 163 evidence | Recorded state |
| --- | --- |
| Linux x64 synthetic tests | RAN |
| QEMU ARM64 Linux user tests | RAN |
| Private raw reference behind synthetic parents | RAN |
| Windows ARM64 test PE | CROSS_COMPILED |
| Windows ARM64 execution | NOT_RUN |
| Native WDK driver build | NOT_BUILT |
| Installed Venus ACPI chain | UNVERIFIED |
| A04 and A05 physical | NOT_TESTED |

For a fresh receipt record the exact source SHA and command, exit status, tool versions and output hashes. Compare against the linked report. The 16 deliberate changes must fail at the specified assertions on both Linux targets, then restored binaries must match. A checksum-preserving FADT reorder must be rejected. An accepted synthetic graph only establishes envelope consistency. It cannot establish AML behavior, DMA ownership, interrupt delivery or a working disk.

Stop on an unexpected result. Preserve sanitized evidence for [bug analysis](../../skills/bug-analysis/SKILL.md) and send outcomes to [QA handoff](../../skills/qa-handoff/SKILL.md). Never copy a historical RAN into a fresh result.
