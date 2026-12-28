# Local failure records

The subsystem owner keeps a sanitized working record. This directory creates no external issue and grants no contact authority.

**Open evidence gap • A04 and A05.** The selected UFSDxe modules share an INF `FILE_GUID` and the references share a raw DSDT, yet the EFI executables differ. The module GUID does not identify a hardware controller. Reproduce the source comparison in [PR 163 research](../research/handoff-chain.md). A matching synthetic [replay](../test-flows/README.md) cannot close it. Firmware engineering needs an exact generated inventory, installed graph and verified DMA ownership. QA retains NOT_TESTED.

**Record format.** Include ID, owner, revision, independent contract, minimal input, command, expected and observed result, first failing line, scope of correction, targeted rerun, regressions, unresolved gates and review hashes. Exclude original captures and identifiers. For an ambiguous interruption preserve the evidence and stop. Follow [bug analysis](../../skills/bug-analysis/SKILL.md).
