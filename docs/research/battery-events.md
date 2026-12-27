# P10 | Battery notification dispatch

A synthetic payload of `30 01 00 00` exposes a binding conflict. Xiaomi's Venus handler has no case for 0x130. Linux masks the value to 0x30 and selects the battery. A shared parser that unconditionally discards the upper bytes could therefore invent a battery event under the Venus source profile.

## Evidence and limits

The [board and ACPI audit](battery-response.md) ties the battery client to the ADSP charger domain and traces PMBM through PMGK. The [IPCC routes](ipcc.md) do not establish a Windows event delivery path. Both source files below are GPL-2.0-only interface references. The comparator and test are original and include no kernel code.

* [MiCode Venus](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1058-L1122), blob `ce0db5a32b882bf84f9e103d1d9ceacb3a189c25`. Lines 28–50 and 243–246 define the constants and message shape. The initialized handler selects opcode 7 and compares the complete 32-bit notification after a size check. We assume little endian for this target.
* [Linux battery manager](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L1200-L1231), blob `3c2837ef3461730369b52a4edb096795a531926a`. See also lines 31–39 and 1580–1619. The notification handler checks payload size and masks to eight bits. The info case invalidates cached information before falling through.

| Unextended word | MiCode branch | Linux branch |
| --- | --- | --- |
| 0x30, 0x80 | Battery | Battery |
| 0x32 | USB with additional work | USB |
| 0x34 | Wireless | Wireless |
| 0x50 | Xiaomi work | No case |
| 0x81 | No case | Battery info |
| 0x83 | No case | Battery charging state |

The [helper](../../platform_checks/events/event.c) compares only a four-byte payload isolated by the test. It returns 1, 2 or 3 for common battery, USB or wireless destinations, respectively. Matching destinations imply no agreement on side effects. It returns -2 for divergent dispatch and -1 for invalid input or no case in either source. Reject both negative outcomes. There is no transport, subscription, cache, charging or Windows operation.

Before binding, independently verify firmware identity, channel, owner, inbound type, opcode, length and service generation. Neither callback establishes the incoming type by checking it. MiCode lines 740–758 and 1734 describe enabling notifications and service-up work. An outgoing subscription type cannot authenticate an incoming indication. Invalidate cached data across service loss and require a separately correlated fresh response before displaying values. A notification cannot establish freshness, resolve the [property 13 conflict](battery-response.md) or establish Windows battery-class behavior.

## Reproduction

In the [pinned environment](aggregate.md) run `python3 -B -m platform_checks.events.replay`. The [matrix](../../platform_checks/events/matrix.c) indexes two independent expected tables. It crosses all 256 low bytes with zero upper bytes, every single nonzero upper byte in each position and three repeated-byte patterns (FF, 01, AA). Of 196,864 words, four share a destination, 4,611 diverge and 192,249 have no case. These are deterministic fixture counts, with no claim about actual traffic. Guards cover null, short, oversized and maximum-size inputs.

The Linux x64 GCC sanitizer run and QEMU AArch64 user-mode run each rejected all 14 disposable mutants at the expected stages. Both restored runs passed. The standalone freestanding COFF has one external definition and no undefined symbols. No WDK link, Windows execution or device test occurred.

| Artifact | SHA-256 |
| --- | --- |
| event.c | `0606c164d4651fa705475c7c65f4b12f6188b8476ea3db38bda0a06a0af172f3` |
| Linux ARM64 ELF | `a01e3b5a14328a1a030d4e2aff5aee15dfa10d07085d209c902c8d306388f317` |
| Windows-target ARM64 COFF | `767f547ed107deb566feabc8142bbd774ff8d8e187f05b11c1fa6e6f0b28680c` |
| Public stdout | `073a193ae86a45ad617f5aab6b49e85180b8ea0652eededd7d7a0da0fea620e0` |
