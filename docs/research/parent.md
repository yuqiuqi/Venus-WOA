# P08 | Conditional idle hierarchy timing

The [local comparison](local-idle.md) stops at CPU states. The Aloha reference DSDT also declares a cluster and a system container. Under the pinned MiCode ACPI consumer rules, **only C4 can compose with the enabled cluster entry**. Renumbering after filtering would incorrectly admit C3.

## How to reproduce the comparison

Read the following files at [MiCode 7db0abb](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69). The original helper and synthetic fixtures use facts from these sources. No upstream implementation or board file is bundled.

| File and lines | Git blob | License | Evidence |
| --- | --- | --- | --- |
| drivers/acpi/processor_idle.c 968–1044, 1090–1216 | 53b6c3bb2f90b220d27931d0f7bba3fccfa2ccd5 | GPL-2.0-or-later | One-based indices before filtering, composition and traversal |
| include/acpi/processor.h 15–19, 74–80 | 683e124ad517d0ede959931935ad4ffee85b51fb | GPL-2.0 | Container identity, capacity and timing fields |
| drivers/cpuidle/lpm-levels-of.c 385–443, 642–650 | 28cf6c6a3791f18f97fb4d3e29b857f7bcb041e3 | GPL-2.0-only | Separate DT level parsing |
| drivers/cpuidle/lpm-levels.c 1291–1324 | 689cd0760257c5e7302f109788d2b0982a15c733 | GPL-2.0-only | Cluster synchronization and conditional selection |

Assume confirmed LPI support via _OSC, successful evaluation and traversal of both ACPI0010 ancestors, and nonzero integer parent entries. No such runtime conditions have been verified. The disabled D2 still occupies ordinal 1. D4 occupies ordinal 2 and permits ordinal 1 of SYSM. C1, C2, C3 and C4 have limits 0, 1, 1 and 2 respectively, with C2 disabled. This gives three enabled leaves plus one cluster and one system composition per CPU, within the eight-state bound.

Take the maximum minimum residency and add the wake latencies at each eligible level. D4 contributes 6000 / 3300 µs and the system contributes 9500 / 6000 µs.

| CPU UID | C4 + D4 minimum / wake (µs) | With system minimum / wake (µs) |
| --- | --- | --- |
| 0–3 | 6000 / 4210 | 9500 / 10210 |
| 4–7 | 6000 / 4800 | 9500 / 10800 |

A projected wake latency above minimum residency alone establishes no policy fault. The Aloha Android tree and three stock overlay results independently declare these ordered cluster levels.

| Level | Minimum (µs) | Entry (µs) | Exit (µs) |
| --- | ---: | ---: | ---: |
| l3-wfi | 99 | 48 | 51 |
| l3-pc | 6118 | 2752 | 3048 |
| llcc-off | 9987 | 3263 | 6562 |

There is no established one-to-one mapping between these tables. Windows binding still needs the actually installed tables, negotiated capabilities, Windows power framework and firmware contracts, coordinated CPU behavior, and separately authorized residency, wake-source and latency measurements.

## Offline gate

[venus_idle_us](../../platform_checks/parent/parent.c) takes a readable aligned array of 8 or 12 uint32_t cells. Each normalized row contains minimum, wake, enabled (0 or 1) and parent limit. The caller supplies the cluster's original ordinal (1 or 2) and verifies hierarchy and entry types separately. Metric 0 returns minimum and 1 returns wake. Invalid shape or fields return −1. Disabled or ineligible paths return −2 before arithmetic. Eligible sums beyond UINT32_MAX return −1 for either metric as a conservative local rule. The API cannot select or enter a power state.

Run `python3 -B -m platform_checks.parent.replay` on Linux x64 with Python 3, GCC 14.2.0, LLVM/Clang and LLD 19.1.7, QEMU user 10.0.13. Add `--private SAMPLES MERGED` with the [local idle inputs](local-idle.md) and iASL 20250404 to check the pinned disassembly and four DTs, including 6 disassembly and 76 tree alterations. This is a fixed-format check without AML execution.

The initial test lacked the helper. An exploratory length mutant admitted SIZE_MAX and crashed its disposable host process. A second changed length failed earlier than predicted. The retained length mutants only narrow valid lengths and must exit at the reference timing check. The [matrix](../../platform_checks/parent/matrix.c) retains SIZE_MAX rejection, the ordinal counterexample and 1,856 Python-generated cases (1,272 distinct) covering limits, flags and overflow. Sanitized x64 and Linux AArch64 user mode each caught all 22 mutants and passed after restoration. The freestanding ARM64 COFF has one external definition and no undefined symbols. No WDK link, Windows runtime or physical acceptance is implied.

| Evidence | SHA-256 |
| --- | --- |
| parent.c | `80373cc50d726eaeeb25dd41b37a73057226eea57870395044837f576b11dc09` |
| matrix.c | `4c5001cfceafccf01000e6413dd1d65538d6d4471fbbe58d59e37f1c8f2a2b99` |
| oracle | `ec7522ed3993fe7cd71afba0dffddeb74ba8d1fdb4fd8d6d220cbd2eba270b52` |
| ELF | `5ec25e602d34b812aedc8f30589242f5dd9ef38f5d63f6e87ee0807c94b4e5de` |
| COFF | `c81a5e5e1684e1513fbe695efec67cca3d9078f1cd09847ff513c6d8e035c9e2` |
| Public stdout | `0f6b92a7cc757efd650c17edaf1501fc8f4d45040c1a65658b1a253862d33f50` |
| Private stdout | `43c95e478eec2497be9104df61620dc6004e60fcb85010afa6291ecfb9ae2857` |
