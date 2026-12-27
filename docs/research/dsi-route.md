# V01 and V03 | Primary display routing and shared ranges

**Both candidate panels select the same controller and PHY in the inspected device trees.** The primary host lists two controllers and two PHYs. Each [candidate](panel-selection.md) declares a single controller index and a single PHY index, both zero. Counting the host entries as two active links would be incorrect for these declarations. The simulator default and touch-linked K2 remain distinct.

The [private replay](../../platform_checks/dsi/replay.py) checks the Aloha Android reference and all three OS2.0.6.0.UKBCNXM Lahaina overlay 27 products. It verifies the primary references, both ordered host arrays and their selected endpoints. Controller 0 declares v2.5 and PHY 0 declares v4.2. The SoC bus has a zero-to-zero translation covering these ranges. The unit address on the PHY node corresponds to pll_base. Using it as dsi_phy would start 0x500 bytes too far into that window.

| Slot | Named resource | Base | Length | Inside first SDE range |
| --- | --- | --- | --- | --- |
| 0 | dsi_ctrl | 0x0ae94000 | 0x400 | No |
| 1 | disp_cc_base | 0x0af08000 | 0x4 | No |
| 2 | mdp_intf_base | 0x0ae36000 | 0x300 | Yes |
| 3 | dsi_phy | 0x0ae94400 | 0x800 | No |
| 4 | pll_base | 0x0ae94900 | 0x27c | No |
| 5 | gdsc_base | 0x0af03000 | 0x8 | No |
| 6 | dyn_refresh_base | 0x0ae94200 | 0x100 | No |

All seven fit numerically inside the [shared GPU0 display window](platform-profile.md) at 0x0ae00000 with length 0x200000. The first SDE range starts there but has length 0x84000. Slots 0 and 6 overlap, as do 3 and 4. These are geometric comparisons only. Do not infer independent mappings or expand the SDE range.

## Interrupt boundary

Controller 0 names the MDP as interrupt parent. Its two words (4, 0) are separate one-cell entries. Index zero selects local source 4. The second word is not a trigger field for that first entry. The MDP itself inherits the root GICv3 parent and declares (0, 83, 4). The SPI offset gives 83 + 32 = 115, matching the GPU0 interrupt marker in the pinned DSDT. Adding 32 to local source 4 would use the wrong domain. No Windows interrupt delivery, demultiplexing contract or dynamic AML evaluation is established.

## Source and scope

Manual source checks use MiCode Venus revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69. Display files carry GPL-2.0-only identifiers. The last two rows give separate kernel identifiers. Only original checks and observations are included under the [project policy](../../THIRD_PARTY.md).

| Evidence | Git blob | Observation |
| --- | --- | --- |
| [Display](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L3980-L4077) | 4fe911fb3f5820e084573d958a63515ad7e48a38 | Primary panel index arrays address host phandle arrays. Firmware parsing can replace the node source. |
| [Controller](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_ctrl.c#L613) and [IRQ](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_ctrl.c#L2820-L2828) | 8caa7fc78bfe61662b45a16abbc3be9694671486 | Named controller resource and IRQ index zero |
| [PHY](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_phy.c#L147-L162) | 254a4bb978f97b4c8b6bfd141f6cd904431f66e7 | Named PHY and dynamic refresh resources |
| [Domain](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde/sde_core_irq.c#L593-L617) | ecb9d5db29f1c2da8da4b77ecb6d5ffcffa79bfd | One-cell translation and 32-entry linear domain |
| [Dispatch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde/sde_irq.c#L45-L69) | e8574156512e449813a5ba32bf4bb76a50f757ae | External interrupt lookup by local bit position |
| [Platform](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/base/platform.c#L84-L104) | 0b67d41bab8ff182b633ed14724b82cbd638b1ca | GPL-2.0, conditional OF path with resource fallback |
| [OF parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/irq.c#L286-L339) | ebde78cab6df914dcc92632bed7e89190f835f5a | GPL-2.0+, parent cell count determines the index stride |

This trace assumes the DT path for the two specified nodes. It cannot select the installed panel or exclude another boot name. Require installed resources, firmware handoff, ownership of the overlapping ranges, clock and reset dependencies, an authorized WDDM stack and an independently verified interrupt path before binding.

## Reproduce

Use the [Linux environment](arm64-layout.md) and iASL 20250404. The optional second command uses the [private inputs](platform-profile.md) with venus-android.dtb and venus-dsdt.aml in SAMPLES and m0.dtb through m2.dtb in MERGED. The existing pins are mandatory. Static disassembly checks reuse the [GPU0 resource comparison](video.md).

```sh
set -eu
python3 -B -m platform_checks.dsi.replay > public.log
python3 -B -m platform_checks.dsi.replay --private "$SAMPLES" "$MERGED" > private.log
sha256sum public.log private.log
```

The [portable helper](../../platform_checks/dsi/dsi.c) accepts a readable array of 16 host-order 32-bit words. Supply the enclosing base and length followed by the seven base and length pairs in slot order. Null, wrong count, zero length or address-space overflow returns -1. Bits 0–6 indicate full containment. Bits 7–27 indicate nonempty intersections in lexicographic pair order from (0,1) through (5,6). Adjacent intervals are disjoint. The synthetic anchors yield 0x40107f for ACPI and 0x401004 for SDE. The private check requires exact equality with the anchor fields and evaluates the Python oracle. Only generated vectors reach C.

The [matrix](../../platform_checks/dsi/matrix.c) initially failed to link the absent Linux helper. Python uses inclusive endpoints and combinations. C uses widened exclusive ends. Four anchors, 2,048 single-bit changes and 2,048 seeded rows gave 4,100 cases including repeats. GCC 14.2.0 with undefined behavior, strict bounds and object size checks and QEMU 10.0.13 Linux AArch64 with Clang 19.1.7 each killed all 15 mutants at the expected assertions. Restoration reproduced the guest ELF. Each tree rejected 16 changes. The freestanding Windows ARM64 object defines only venus_dsi_ranges externally with no undefined names. No Windows link, WDK build, driver execution or physical test occurred.

| Subject | SHA-256 |
| --- | --- |
| dsi.c | 832ce31a53833bfec70421e4fdb5277a9294b5e7ef0f52a0b8eca063d4f165a0 |
| matrix.c | 20ff5a6bb045be845f738f445b7d38ed30b06a14e36345395eafcc297ba26a8f |
| replay.py | 820badd073eefcb44ebdefd66bd56ba22860b1f6103374d9c35fbabcdffa1f7e |
| Oracle | 087ed60a55919254fd730200970a2195e1a069ff062a772fe4f14b306011832f |
| ELF | 6ec131a5f40f32e0617621cb68dc1c5e0383ad7a4922eeb89cab8bbc1283562b |
| COFF | b89e41a03aa6f14569cb2143135de6aa18202b003ca05103280d7ea6a23e4307 |
| public.log | f4007410012b8a2b5723cd71d3c228c9d8eb365ec7ae948501d8525730a4996e |
| private.log | 2c46ed203e123bbc1ac0075f62e109d7f07b8bc3c85be6e65400925b7c0042f9 |
