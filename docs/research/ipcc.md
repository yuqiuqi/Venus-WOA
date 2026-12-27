# A09 | IPCC interrupt and mailbox identity

**The reference IPCC device lists four interrupts. Only one matches the selected board controller declaration.** The controller at 0x00408000 has a 0x1000-byte register span and an inherited GICv3 level-high SPI 229. The [GIC offset](sensor-interrupts.md) projects it to 261. The reference ACPI resource template at DSDT offset 0xED28 declares 261, 262, 263 and 900 as level-high exclusive consumers. The template contains no memory descriptor. No assignment for the three other interrupts follows from this comparison.

## Dependency path

The private [replay](../../platform_checks/ipcc/replay.py) checks the raw template and normalized iASL device blocks from the [pinned DSDT](sensor-interrupts.md). It never executes board AML. The [reference INF inventory](../reference-inf-audit.csv) lists the four primary IDs below as text matches only.

| Device | Primary ID | Declared dependencies |
| --- | --- | --- |
| IPCC | QCOM1AC2 | No _DEP in this block. Compatible ID QCOMFFE2 |
| GLNK | QCOM1A84 | IPCC, RPEN |
| IPC0 | QCOM1A0D | GLNK |
| ARPC | QCOM1A5C | MMU0, GLNK, SCM0, IMM0 |

All four pinned device trees agree on the following selected routes. The mailbox and interrupt properties both resolve to the same provider and carry the same client and signal. The final row has a different trigger. The remote processor ID and IPCC client identify different fields.

| Board GLINK suffix | Board SMP2P suffix | Remote PID | Client | Signals | Child trigger |
| --- | --- | ---: | ---: | --- | --- |
| modem | modem | 1 | 2 | 0 and 2 | Rising edge |
| adsp | adsp | 2 | 3 | 0 and 2 | Rising edge |
| dsps | dsps | 3 | 4 | 0 and 2 | Rising edge |
| cdsp | nsp | 5 | 6 | 0 and 2 | Rising edge |
| spss | Outside selection | 8 | 16 | 0 | Level high |

The [Linux SM8350 include](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L701-L708) declares the same parent interrupt. Its SMP2P nodes at lines 555–648 and GLINK edges at lines 1911, 2250, 2289 and 2533 agree on the first four peer pairs. These are structural observations even when a parent is disabled. SPSS is checked against the board trees only for its route.

## Encoding and scope

The [MiCode IDs](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/dt-bindings/soc/qcom,ipcc.h#L10-L36) and [Linux IDs](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/dt-bindings/mailbox/qcom-ipcc.h#L10-L36) distinguish GLINK QMP signal 0 from SMP2P signal 2. The [MiCode implementation](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/qcom_ipcc.c#L25-L80) and [Linux implementation](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/mailbox/qcom-ipcc.c#L26-L71) place the client in the high 16 bits and signal in the low 16 bits. These manually inspected sources declare GPL-2.0-only except the Linux ID header, which declares GPL-2.0 OR BSD-2-Clause. The SM8350 include declares BSD-3-Clause. Only interface facts and original checks are included.

The [C helper](../../platform_checks/ipcc/ipcc.c) requires a caller-verified IPCC phandle and exactly 32 readable bytes. Concatenate these four big-endian properties after verifying the path and property widths.

| Property | Cells |
| --- | --- |
| qcom,remote-pid | Remote processor ID |
| interrupt-parent | Provider phandle |
| interrupts | Client, signal, trigger |
| mboxes | Provider phandle, client, signal |

The return is the packed identifier for an exact member of this nine-record profile or -1 for any mismatch. Zero and all-ones provider handles are invalid. The helper cannot identify a swapped path, detect duplicate records across calls or establish that the provider exists. The private tree check separately verifies each path, provider and route inventory. A valid key proves no transport availability. No message is sent or received. The installed Windows resources, extra interrupt roles, service ownership, lifecycle and signed driver binding remain unknown.

## Reproduction

Use the [pinned Linux environment](aggregate.md). Run `python3 -B -m platform_checks.ipcc.replay` from a clean checkout. Add `--private SAMPLES MERGED SOURCE` with the [sensor interrupt inputs](sensor-interrupts.md) for the private phase. It rejects five altered ACPI observations, four generic source changes and 49 changes per tree, 205 total.

The first replay failed on the missing helper. The [matrix](../../platform_checks/ipcc/matrix.c) uses a Python byte-record lookup and separately checked expected identifiers. It covers 5,256 distinct records, including every single-bit change to each selected record for one synthetic provider, plus length and provider guards. Linux x64 GCC with sanitizers and QEMU AArch64 user mode each caught all 15 disposable code mutations at the expected stages. Both restored runs passed and the ARM64 ELF digest matched. The standalone Windows-target object has one external definition and no undefined symbols. No WDK build, Windows execution or physical check occurred.

| Artifact | SHA-256 |
| --- | --- |
| ipcc.c | `3078fd3925c9dd13a57f7e72538e624cf5a0bf30ff3f296d84a3a854fe66d260` |
| Linux ARM64 ELF | `2bd0bed1ff57fb4661d3cf5347d228fc6e687fb83ed685db255ddfff28281250` |
| Windows-target ARM64 COFF | `b274599d4b47d0c6fe76e8c2be154adb0693c99cd21b321cc930794fa92d256a` |
| Public stdout | `d2232cdc18d335c17d09c32749c1a17e46573b6a7918a11ea7c20a897872896e` |
| Private stdout | `55a1adf3f5ecebe957ddf0b3197cd5e1a2e6ee1b8211959e106c704d66714386` |
