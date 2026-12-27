# N04 | IP accelerator resource conflicts

The [reference DSDT](ufs-storage.md) and the [four pinned board trees](video.md) agree on two interrupt numbers after SPI normalization. Both trigger descriptions disagree. The scoped IPA status method returns zero. No resource selection or change is justified.

## Static observations

| Input | First interrupt | Second interrupt | Memory ranges as base + length in hex |
| --- | --- | --- | --- |
| Venus qcom,ipa | SPI 654 level high → 686 | SPI 432 level high → 464 | ipa-base 1E00000 + 84000, gsi-base 1E04000 + 23000 |
| QCOM1A6A IPA | 686 edge high | 464 edge high | 1E40000 + 60000, 1E00000 + 30000 |
| Generic Linux qcom,sm8350-ipa | SPI 655 rising → 687 | SPI 432 level high → 464 | ipa-reg 1E40000 + 8000, ipa-shared 1E50000 + 4B20, gsi 1E04000 + 23000 |

Add 32 to a GIC SPI index to compare interrupt IDs. Here the DT name gsi refers to the transport. The ACPI comparison uses descriptor order only. The template supplies no equivalent role names. Its first range ends at 0x1EA0000 exclusive, 0x1C000 beyond the board wrapper. Its second range encloses the board transport window. The DT windows are nested. The two ACPI ranges are disjoint.

The reference IPA method returns a resource template whose 44-byte encoding occurs once at AML offset 0x11CB1. Its device declares PEP0, RPEN, TREE, MMU0, GLNK and IPC0 dependencies and an NTAD child with address one. These observations cannot prove a live namespace, successful initialization or the [required IPAB child](audio-radio.md).

The board children ap, wlan, uc and 11ad respectively reference the apps SMMU at 0x15000000 with stream IDs 0x5C0 through 0x5C3 and zero flags. Generic Linux lists 0x5C0 and 0x5C2 on the parent and two additional SMP2P interrupts. Neither representation establishes Windows DMA ownership.

## Source trace

MiCode ipa.c lines 7821–7839 read qcom,ipa-hw-ver. The board value 19 denotes v4.9 in msm_ipa.h line 813. Lines 8087–8146 in ipa.c look up ipa-base, gsi-base, gsi-irq and ipa-irq by name. Linux ipa_main.c lines 661–662 associate the generic compatible with v4.9 data. The interrupt and transport sources look up ipa and gsi respectively. Version agreement alone cannot resolve the conflicting layouts. Sources were read for interface facts. No driver or firmware is bundled.

| Pinned source | SPDX | Git blob |
| --- | --- | --- |
| [ipa.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/dataipa/drivers/platform/msm/ipa/ipa_v3/ipa.c#L7821) | GPL-2.0-only | `4ed805bf37e05fb480b96d2e29ab3df52a4ff8ea` |
| [msm_ipa.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/uapi/linux/msm_ipa.h#L813) | GPL-2.0-only WITH Linux-syscall-note | `2e401268c29935a50d3f8953b6c6a9aff956eb59` |
| [ipa_main.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/net/ipa/ipa_main.c#L661) | GPL-2.0 | `25500c5a6928e46053efceddb403848a50e7ae87` |
| [ipa_interrupt.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/net/ipa/ipa_interrupt.c#L329) | GPL-2.0 | `245a06997055699e5dc2e29b49cb96ed91d8a1c9` |
| [gsi.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/net/ipa/gsi.c#L1425) | GPL-2.0 | `4c3227e77898cf281d7e8733268776657aec7795` |
| [qcom,ipa.yaml](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/Documentation/devicetree/bindings/net/qcom,ipa.yaml#L1) | GPL-2.0 OR BSD-2-Clause | `b4a79912d4739bec33933cdd7bb5e720eb41c814` |
| [sm8350.dtsi](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L1833) | BSD-3-Clause | `fc4ce9d4977e811c993291a3b5c8ed477b69c75e` |

## Passive comparison and reproduction

[venus_ipa_resources](../../platform_checks/ipa/ipa.c) expects a readable 44-byte buffer. The narrow profile contains two consecutive pairs of writable Memory32Fixed and single consumer exclusive active-high Extended Interrupt descriptors, followed by EndTag with zero checksum byte. The replay restricts IDs to 32–1019, flags to 1 (level) or 3 (edge), and ranges to nonempty 32-bit intervals with widened exclusive ends. Wrong shape, duplicate IDs and overlapping ranges return -1. These are local profile restrictions. A different template may be legal ACPI.

For position i starting at zero, bits i, 2+i, 4+i and 6+i mark respectively a different interrupt number, edge trigger, different base or length, and a range extending outside the board wrapper. Bit 8 marks failure of the second range to contain the transport window. The reference gives 124 (both trigger and range differences plus the first wrapper overrun). The mask describes differences only. Exact equality to both nested DT windows cannot satisfy the disjoint profile.

Run `python3 -B -m platform_checks.ipa.replay` in the [pinned environment](aggregate.md). Add `--private SAMPLES MERGED SOURCE` as in [IPCC](ipcc.md) for hash-checked input replay. Python checks 40 altered tree inputs, five disassembly changes and three generic DTS changes. The C test uses a synthetic reconstruction checked against the pinned bytes in private replay. It never executes AML or accesses a modem.

The first compile lacked the helper. The first mutation pass stopped on an ambiguous trigger-bit replacement also matching the wrapper bit. Scoping the edit to the assignment and adding reverse adjacency yielded 575 Python oracle records, 144 fixed-field bit flips and length and null cases. GCC with sanitizers on Linux x64 and QEMU AArch64 user mode each caught all 25 mutants and passed after restoration. Freestanding Windows-target ARM64 COFF has one external definition and no undefined symbols. WDK linking, Windows enumeration, signed modem provisioning, carrier service and all physical checks remain pending.

Reordering oracle rows two and three initially changed the oracle and ELF digests without failing the replay. The corrected gate enforces the source, oracle, unmutated guest ELF and COFF pins below. It rejects an altered byte in each and the same oracle reorder. A different toolchain may therefore fail the gate. The stdout hashes are separate regression receipts.

| Artifact | SHA-256 |
| --- | --- |
| ipa.c | `8edab24079d1ac18891d1fe8c95bb4ca18c6264636bcda8d4342eacaa3cd6b6a` |
| Oracle include | `a8543a7d2965a915ecc9700edb098a1706a20d9d3c04dfa0d30d500706e27f7d` |
| Linux ARM64 ELF | `c963982f620603ddc9f257302c78228793c47b41fd13855d14a7de822a9c0807` |
| Windows-target ARM64 COFF | `b4aa39a9f55ec1322727e286500f5b5b93ba558795e37f241e644714eb65be3b` |
| Public stdout | `03bb9186c7d55d50549f791e99be65295a78d4c4ebd71c55ca60c678fb5115a4` |
| Private stdout | `4f2c7b42d8b4f66bcb9b15efb54755023498ca87a5498e1e2acaeb65ee66b4c9` |
