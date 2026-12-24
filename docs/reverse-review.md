# Simulation-first reverse review

Apply this gate to each subsystem before claiming readiness. The first executable scope covers the toolbox, storage comparisons and timer parser. Evidence elsewhere stays at its existing level. Leave all phones disconnected. Use only a private Linux x64 workspace and trusted, reviewed inputs.

## Review procedure

1. Write expectations before implementation. Link the specific stock and ACPI digests, interpretation and unresolved contradictions. Use an independent calculation. See [storage](research/storage-contract.md) and [timer](research/timer-contract.md). The [toolbox](../toolbox/README.md) uses synthetic policy, including its freshness and capacity limits. Those values say nothing about real hardware.
2. Express legal states and forbidden transitions. Exercise clean inputs first. For the rehearsal, validate local fixtures, pause at screen, review and risk, and finish only after three complete lines and successful rechecks. Resume repeats checks. Reject completed sessions. Disabled installation, rollback and physical acceptance must remain inaccessible even after a valid reply.
3. Inject one fault at a time. Record the smallest failing input, source hash, tool versions, exit state and failed expectation. Preserve synthetic reproducers as tests. Keep private sources and any unreviewed fuzz failures outside published material.
4. Mutate one guard in a disposable copy. Require a specific diagnostic or mismatch exit. A timeout, build error, unexpected failure, surviving change or missing case blocks the run. Restore bytes in a finally block, compare source and copy, then run clean suites. Check both architecture results against expectations independently. Repeat and compare logs.
5. Trace a failure backwards from the input and observed state to a code location and violated contract. Make the smallest repair. Run the same failing case first, then regressions. Review any changed corpus or artifact pin independently. Never update a pin just to turn a failure green.
6. Require three independent blind reviews for release-critical evidence. Give each reviewer the same frozen base and head and the requirements without other verdicts. Challenge failure containment, oracle validity and reproducibility. Collect severity, reproducer and blockers before reconciling. Require completed clean review of the exact latest PR head before merge. Changed heads invalidate earlier approvals. A passing local command cannot approve a release.

## Run

Use a clean checkout, local Go 1.27.5 linux/amd64, Python 3.12.16, GCC 14.2.0, Debian Clang and LLD 19.1.7 and QEMU 10.0.13 as in [cross tools](research/arm64-layout.md) and [Go provenance](research/toolbox-security.md). Use a fresh private temporary directory and local cache. No external modules, downloaded fixtures or network services are needed.

~~~sh
python3 -B -m tools.reverse_review > first.log &&
python3 -B -m tools.reverse_review > second.log &&
cmp first.log second.log && sha256sum first.log
~~~

A separate [Go fuzz](https://go.dev/doc/security/fuzz/) exploration from the toolbox directory in a disposable checkout uses the following command. The generated cases vary. Freeze failing inputs under testdata/fuzz/FuzzRecord after inspection and rerun by corpus name. Only the seven checked-in seeds belong to this deterministic baseline.

~~~sh
GOTOOLCHAIN=local GOPROXY=off GOWORK=off CGO_ENABLED=0 go test -tags=purego -trimpath -buildvcs=false -run '^$' -fuzz '^FuzzRecord$' -fuzztime=5000x -parallel=1
~~~

## First failure and rerun

Base 4df96c929eb2ae6fc0312235eaddecd86d4535d5 has the same main.go as preview.2 at cd8ec851a9798163be59bcd77817c5a477d92ea1. Add only [the regression test file](../toolbox/rehearsal_test.go) to a private copy of that module and run `go test -tags=purego -trimpath -buildvcs=false -run '^TestInputTimeout$/^P$'`. Two LF bytes followed by REHEARSE ONLY and a timeout returned success. At old main.go line 149, Scan could yield a token on a terminal read error. The final line lacked Enter. Development main.go lines 163–164 now require a bounded newline-terminated read and accept LF or CRLF. The exact reproducer now pauses at risk. EOF coverage and built Linux x64 and emulated ARM64 CLI demo, diagnose, resume and replay test agree. The existing published simulation remains unchanged. Hardware stayed disabled throughout.

| SHA-256 subject | Digest |
|---|---|
| Original main.go | df68c87125c3412fd501f46e09bc19a48e889ef5b6d79fa40f73fff48b9ba386 |
| Original model.go | 6f5e22eb8f3d1cc0056b0e95ec4c3fe9d5a4909b975917f0246161f6610c0a84 |
| Development main.go | 59b1138fd3814b64acb8e8ad44023f9a06f2fe2ca8fbde3a18d2947132628261 |
| Development model.go | 883dfe98e20fd2ec578a2f5987f4dc14331be743785345ac12900210424a6d9c |
| Timer before mutation | 42603fc977aba1e59795869ef1b9f5113bde3c38bbc84e28feceefaecf2ef076 |
| Storage before mutation | 88e5a2583dd9dabfeea5feada08bde2992a1b44eea73b3eaabf7e97835f9ca0c |
| Two identical stdout logs | 2830016679481fe098b441b3352685ed312144d9c30978237cda1ef8596fa610 |

Both runs killed seven mutants with zero survivors. Identity bypass and omitted content hash failed their respective guard cases. Ignoring non-EOF input errors failed timeout P. Accepting PPI 32 failed the corrected-checksum boundary at byte 48. Dropping one-byte intersections, ignoring masks and offsetting SPI by 31 failed matrix groups 1, 2 and 3 respectively. Each build must succeed before the mismatch counts.

The Go suites agreed on 68 entries including parent tests, subtests and seeds on Linux x64 and Linux ARM64 user mode. Native statement coverage was 80.2%. Go vet passed separately. A separate fuzz run completed 5,000 executions without failure. Retained tests include 40 single-bit product corruptions, malformed records, wrong board, missing and multiple mock devices, disconnect at prompt, stale or changed evidence, backup mismatch, missing dependencies, wrong architecture, unknown fields, ambiguous prior state, interrupted checkpoints and zero simulated capacity. This does not simulate filesystem exhaustion during a real write. The 68 Python tests include malformed timer lengths, flags and IRQs. This count is unrelated to hardware rows. The public C matrix runs 3,528 cases on each target. Private evidence requires the separate command in the storage report.

## Checkpoint challenge

For optional historical reproduction only, use `python3 -B -m tools.checkpoint_cases DIRECTORY` with the two previously reviewed [Linux preview.2 archives](research/toolbox-preview2.sha256) already present locally. The checker verifies the exact compressed bytes before extracting just the regular executable to a private temporary directory. A successful historical run deliberately reproduces two defects. Never treat that result as release approval.

| Linux executable | SHA-256 |
|---|---|
| Extracted preview.2 x64 | f2efa7fa6f7cfbcf01c95e25ea71a5ae31bc6551f18f3f1681f485724ce4c90f |
| Extracted preview.2 ARM64 | 1534927c22b198e3d43d25d2328067a24299413628ed6558f018f8096c712045 |
| Development x64 | b3bcbde436d98929c5db0c8b7ab02c1059a476fc7c2b2366d0ae452f399eaabd |
| Development ARM64 | 8d14b37ac28e25caa99b4e732c356211d6d5898fd48a58fcc20c9055e2da7ab3 |

All four binaries paused on EOF before each response, resumed from intact bookmarks after child termination at each observed checkpoint, and rejected lost, truncated, directory and forbidden install bookmarks. Both previews completed on an unterminated phrase and ignored a simulated orphan .pending-example beside a valid checkpoint. The old previous function checked only checkpoint.json. Development requires a single checkpoint entry and a complete line. Both corrected CLIs blocked these cases. This exercises child process termination after visible replacement and separate injected damage, without claiming a crash during Rename. A valid-looking old bookmark cannot prove that a replacement completed. Preserve any uncertain folder and begin separately.

Two Go tests on both architectures isolate conditions that are unreliable to time through a real terminal. TestReplacementFailure forces save to attempt replacement over a directory, verifies cleanup and checks resume rejection. TestClockBoundary supplies the original observation time plus 899, 900 and 901 directly to inspect. The first two pass and the third fails. There is no production time override. The prompt shows a snapshot of remaining time from the original observation. Pausing adds no time. [Rename](https://pkg.go.dev/os#Rename) has no general non-Unix atomicity guarantee. File sync does not prove directory durability. Native Windows and macOS execution remain pending.

## Boundaries

QEMU user mode executes Linux test code. Even the separate [virt board](https://www.qemu.org/docs/master/system/arm/virt.html) is generic. No Snapdragon controller, installed Windows table or Windows callback ran. Freestanding COFF compilation is separate from WDK driver compilation. All physical rows remain NOT_TESTED.

Microsoft [retired Static Driver Verifier](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/static-driver-verifier) in newer WDKs after build 26017 and recommends CodeQL. The authorized Windows host, matching SDK/WDK, MSBuild, analysis tooling and driver binding required by the [implementation gates](implementation-gates.md) are absent here. Keep analysis pending. Only with a separately authorized licensed isolated ARM64 Windows test target, known recovery snapshot and eligible test driver should [Driver Verifier](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/driver-verifier) be evaluated. It can intentionally crash the target. No such execution or hardware acceptance is claimed.
