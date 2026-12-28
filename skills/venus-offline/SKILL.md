---
name: venus-offline
description: Evaluate Venus-WOA driver evidence, security boundaries and toolbox QA in a trusted offline Linux checkout. Use for ARM64 link diagnostics and reverse review. Excludes driver loading, device operations, external writes and releases.
---

# Venus offline review

Read docs/reverse-review.md and docs/implementation-gates.md from the checkout root. Select the roles below for the requested evidence. Preserve the exact input digest, tool versions, exit status and limitations. Reject unknown inputs and stop on drift. Never import a candidate PE or execute device commands.

## Driver engineer

Check the 68 requirements with `python3 -B -m tools.evidence`. Match helper source and object hashes before attributing a result. Run `python3 -B -m tools.link_check` from the trusted checkout with LLVM 19.1.7 as in docs/research/arm64-layout.md. Read every result line even on exit zero. Report the eight-object link, seven-object comparison, WDK, Windows execution and physical acceptance separately. A successful diagnostic can reproduce a failed link. Never omit a failed object from the full result.

## Security reviewer

Inspect exact undefined symbols, architecture, export set, input pins and entry point. Compare the observed failure with the expected diagnostic. Extra errors, a missing dependency, a changed binary, an unexpected successful full link or a changed checkout require investigation. Never substitute runtime symbols or change protection flags. Keep temporary build outputs private. No signing changes or uploads.

## QA engineer

With unchanged sources and the pinned toolchain, run these commands from the root and stop at the first nonzero status.

```sh
set -eu
python3 -B -m unittest discover -s tests -p check_link.py
python3 -B tests/mutate_link.py
python3 -B -m tools.reverse_review
python3 -B -m tools.evidence --replay
```

Require the intended assertion failure for each mutant. Exceptions and timeouts do not count. Run original failures first, then all applicable commands. For toolbox work verify EOF, wrong mode, stale backup, conflicting device count and resume using synthetic prompts. Separate Linux x64, QEMU user mode and any prior Windows evidence. Read docs/research/windows-replay.md before attributing results to Windows.

## Independent reviewer

Compare the exact candidate against pinned main. Freeze the candidate before review. Report specific reproducer, violated contract, safety impact and minimal fix. Three consecutive independent clean reviews of unchanged bytes and completed exact-head GitHub review are required for a PR. Local checks grant no authority to publish, dispatch a workflow or merge. Keep all 68 physical rows NOT_TESTED until separate authorization and evidence.

## Research an uncertain binding

Before proposing a resource or behavior, trace the exact board, hardware revision and firmware build through manufacturer specifications, pinned kernel and UEFI sources, the Windows API contract and maintained community implementations where available. Check upstream maintenance and license at the revision used. If device expertise or evidence is missing, investigate and name the unresolved dependency. Never fill it with another board's ACPI, panel, voltage, charging or thermal settings.

Record paths, links, revision and blob IDs or digests, license limits, contrary evidence, a reproducible check and which conclusion each source can support. Distinguish product specifications, generic SoC declarations, board declarations, installed tables, builds and runtime observations. A repository target or an upstream status table cannot qualify a driver.

For public video leads record URL, channel, publication date, access level, board and OS identity, timestamps and exactly what was observable. Label descriptions and thumbnails separately from watched footage. A different board or an unidentified OS supplies no Venus runtime evidence. Even exact-board footage is a lead pending matching provenance and independently authorized acceptance. Never run posted installers or import settings from a demonstration.

See the [display comparison](../../docs/research/display-crosscheck.md) for an example. Measure progress by a reproduced finding, resolved dependency or narrowed blocker. Never infer compatibility from the number of pull requests or passing simulations.

## Investigate the first diagnostic boot

Start with the [diagnostic boundary](../../docs/research/diagnostic-boot.md). Prioritize evidence that can stop a boot or reveal unintended persistent changes before peripheral breadth. Never infer that a RAM payload prevents firmware, boot metadata or OS writes.

For each open technical question search from independent angles. Include the exact board and variant, chipset, subsystem, error text or identifier, alternate implementations, related hardware, issue and PR history, official UEFI, Linux and Microsoft contracts, community discussions and accessible demonstrations. Try English and relevant Chinese formulations. Keep a query log with exact terms (URL encoding is acceptable for non-English text), source revision, access limits, contrary evidence and a reason to accept or reject each lead. Trace shared code ancestry before counting independent evidence. Stop a line only after meaningful coverage or a concrete blocker and record the next evidence that could change the decision.

Use available parallel specialists on independent questions. Assign a bounded interface to each, with an input revision, expected evidence, rejection criteria and read-only scope or a separate worktree. Separate firmware and storage, native Windows binding, and recovery and power safety where applicable. Reserve independent review of the integrated change. Reconcile disagreements before advancing. Keep one feature PR in flight and require three consecutive clean blind reviews and completed exact-head review on the final revision. Do not substitute activity counts for a boot prerequisite.
