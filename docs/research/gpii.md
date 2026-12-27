# A07–A09, V04, S07 and S08 | Serial engine and DMA instance identity

**The touchscreen's serial engine ID 3 does not identify a DMA instance.** On the reference controller, the only ACPI interrupt number corresponds to DT interrupt index 5. In the pinned Android source the choice depends on existing clients. A model match for the controller cannot identify a touch transport or establish that the Windows driver uses Android's selection policy.

## Static observations

The [serial engine audit](gpi.md) identifies infrared on SE1 and haptics on SE6 under the first provider, and touch on SE3 under the second. All three declarations have zero in the last DMA argument. The replay checks both directions and the disabled aliases. The [reference DSDT](ufs-storage.md) declares QGP0–2 with HID QCOM1A88 and UIDs 0–2. The [reference INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/Buses/GPI/qcgpi8350.inf#L37-L38) lists the ID under QC.NTARM64.10.0...16299. This is a text observation only.

| Device | DT base (hex) | Dynamic / static mask (hex) | ACPI interrupt numbers | DT indices | Template offset (hex) |
| --- | --- | --- | --- | --- | --- |
| QGP0 | 900000 | 7E / 01 | 279, 280 | 3, 4 | 12C48 |
| QGP1 | A00000 | FF / absent | 316 | 5 | 12CAF |
| QGP2 | 800000 | FF / absent | 621, 624 | 1, 4 | 12D0E |

Pair by interval containment as a comparison hypothesis. Each DT window spans 0x60000 bytes. The corresponding ACPI writable descriptor starts 0x4000 bytes inside and spans 0x50000 bytes. This leaves a 0x4000 prefix and 0xC000 suffix outside. The four related trees use the same SoC identity translation and inherited GICv3 controller. DT SPI lists are 244–255, 279–284 followed by 293–298, and 588–599 respectively. Add 32 per the [GIC source](spmi.md). All listed ACPI numbers occur in the corresponding DT lists with level-high declarations. ACPI descriptors are exclusive consumers. Indices refer to positions in each 12-entry DT list. No ACPI descriptor order is interpreted as a DMA channel or instance index. QGP2 provides a static comparison only.

## Source contract and limitations

- MiCode [gpi.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/dma/qcom/gpi.c#L2785-L2878) lines 2785–2826 search the selected mask first for an existing client with the same serial engine ID and then for the first unoccupied instance. Lines 2845–2878 select the mask and refuse an already busy direction. The [flag definitions](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/msm_gpi.h#L182-L184) put the static selector in bit 1. Zero selects the dynamic pool.
- [Initialization](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/dma/qcom/gpi.c#L2978-L3061) reads the masks. The enabled instance loop passes the instance index to the platform interrupt lookup. The comparison uses the associated DT specifier and its GIC number. The Linux virtual interrupt returned by the lookup is outside this study.
- These source paths motivate an independent set-based oracle and an original bitmask comparison. The text audit checks selected ordered markers. No statement about a live allocator, virtual machine ownership, actual DMA use, memory mapping or completion follows. Require the installed Venus resources, controller and engine ownership, Windows allocation and interrupt contract and the still unresolved [touch protocol](finger.md).

## Detached input

[venus_gpi_observation](../../platform_checks/gpii/gpii.c) accepts five unsigned inputs. Local profiles 1, 2 and 3 mean infrared, haptics and touch respectively. Direction 0 means TX and 1 means RX. Two bitsets describe instances with existing TX and RX clients. A final bitset marks which occupied instance already serves the requested engine. Supply only dynamic pool clients from one complete, stable snapshot. Assume one engine per occupied instance, no duplicate instance for the requested engine and no concurrent changes. The masks cannot verify those assumptions or authenticate client identities.

Return −1 for unsupported selectors, bits outside the dynamic pool, an unoccupied match or multiple matches. Return 3 for a busy direction on the same engine and 2 for exhaustion without an existing match. Otherwise return 1 for numerical membership in the corresponding ACPI list and 0 for absence. No return value authorizes a transfer or predicts allocation success.

For touch TX with no clients, the first candidate is index 0 (311), absent from QGP1. With only other engines occupying indices 0–4, the first free index is 5 (316), present. With an existing matching RX at index 5 and all lower indices free, membership is still 1. Repeating RX instead returns 3. These are synthetic snapshots, with no request sent.

## Reproduction

Use Python 3.12.16 on Linux x64 with GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13. Private mode requires iASL 20250404, [SAMPLES and MERGED](buttons.md), and trusted directories containing exact blobs. Put the first three files in INPUTS and the fourth in GIC.

| Filename | Git blob | Source and terms |
| --- | --- | --- |
| gpi.c | 4d931b63c20ddabbc0136d41cbb3bb2ded6db189 | MiCode links above, GPL-2.0-only |
| msm_gpi.h | d254c0355ebf8999b7b28013913cf8bb745d5c85 | MiCode, GPL-2.0-only |
| qcgpi8350.inf | d688b2ba7c2274560ba34f98bddd854f71433072 | Lahaina reference above, private UTF-16 text only, no redistribution rights assumed |
| irq-gic-v3.c | 3de351e66ee844f8ac0f9d25be6f36cbd2ac2770 | [Linux](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/irqchip/irq-gic-v3.c#L1649-L1656), GPL-2.0-only |

```sh
python3 -B -m platform_checks.gpii.replay
python3 -B -m platform_checks.gpii.replay --private SAMPLES MERGED INPUTS GIC
```

The initial compile failed without a provider. The first unpopulated artifact pins stopped ELF and COFF checks. A mutant that made a local variable unused failed compilation and was discarded. Inverting the membership comparison instead produced the required mismatch. The final 20 mutations all failed by the expected test exit on instrumented Linux x64 and QEMU AArch64 Linux. No survivors. Original bytes and clean execution were checked after restoration.

The 12,406 distinct cases include every occupancy subset with TX-only, RX-only and paired clients, mixed seeded masks and invalid fields. The oracle gives 1,328 invalid, 4,601 absent, 707 present, 41 exhausted and 5,729 busy results. The optional source pass checks three unique encoded templates against the disassembly and rejects 72 altered board projections. Only original project code and interface facts are published.

| Subject | SHA-256 |
| --- | --- |
| gpii.c | c3008284762ac11e7f89692f90072469a19135482544058b30a1fb24c55eaa78 |
| matrix.c | dde72b55213c6f021d4e575233c3676edcb7c5b3d91826fa4f3508fd4e65b429 |
| replay.py | 52b47699940f4653641f855b29533f712b95dcbad4c75fc85e9e2abe6c6b349e |
| Oracle | 8dead3aefd519734a6c4fda094a556a2c6f9d184256807545b292d3d7f3a067d |
| Linux AArch64 ELF | 9798726c27f07153f417dc1bbf2ead3ae309e14469a80c80bf0a32de81828309 |
| Windows ARM64 COFF | fa9444315eec95541e104299c55b40f56d9b25bcb22d213c63fc94e1be18f5b5 |
| Public stdout | dbbda657ffb00c07dab5c20deec79e77ce58c09cc23d26105f3d12da5188c938 |
| Private stdout | ba8213371ffbe1b4b58f1434a104a671244f761482e9d3264fffce13a832ea07 |

The separate freestanding COFF check requires one external function and no undefined symbols. It leaves the earlier [unwind inventory](unwind.md) unchanged. No WDK link, Windows runtime or physical acceptance.
