# P06 and P07 | Thermal interrupt routing

A controller interrupt number in the four [Venus trees](video.md) identifies a **PDC input**, not a GIC interrupt. For example, input 26 selects parent SPI cell 506. Neither value establishes a Windows resource assignment. This is a passive comparison for SoC temperature sensing and protection. It does not cover battery or port sensors, charging, threshold selection or safe throttling.

## Evidence

The [MiCode PDC mapping](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/irqchip/qcom-pdc.c#L291-L355) (GPL-2.0-only, blob `1666b7c1c090d5fe42cc1ffe7444eb28e01b24be`) and [upstream implementation](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/irqchip/qcom-pdc.c#L252-L300) (GPL-2.0, blob `52d77546aacb9526a8856c9338965bd4ee7e63b7`) pass the translated cell to the parent with type cell zero. The [binding](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/Documentation/devicetree/bindings/interrupt-controller/qcom,pdc.yaml#L68-L80) (GPL-2.0-only OR BSD-2-Clause) defines each triple as first input, first parent number and count. We use public interface facts and original checks only.

The [SM8350 include](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L3173-L3206) (BSD-3-Clause) agrees on all 13 ranges. Each board tree points through the Lahaina PDC at 0x0B220000 to GICv3 at 0x17A00000. Board register names place SROT first (8 bytes) and TM second (511 bytes). Upstream reverses that order. Only the first two level-high inputs per controller appear in the upstream nodes. Preserve the extra board declaration without assigning it a Windows policy.

| Controller | SROT / TM | Board inputs in upper-lower, critical, 0C order | Parent SPI cells |
| --- | --- | --- | --- |
| 0 | 0x0C222000 / 0x0C263000 | 26, 28, 20 | 506, 508, 500 |
| 1 | 0x0C223000 / 0x0C265000 | 27, 29, 21 | 507, 509, 501 |

The 49 single TSENS references in each tree cover the same 29 distinct controller and index pairs as the [Linux thermal zones](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L3719-L4513). Controller 0 uses indices 0–14 and controller 1 uses 0–13. Both ddr-usr and pop-mem-step point to controller 1 index 7. The check compares pair inventory and this alias, without equating other labels or proving sensor placement. Windows binding still needs installed ACPI resources, firmware ownership of the six routes, zone identities, calibration, units, stale-data behavior and independently verified protection policy. No live reading or control is implemented.

## Replay

From a clean checkout on the [pinned Linux setup](aggregate.md), run `python3 -B -m platform_checks.pdc.replay`. For the private comparison add `--private SAMPLES MERGED SOURCE` with the trusted [board inputs](video.md) and [SM8350 source](adreno.md) at Git blob `fc4ce9d4977e811c993291a3b5c8ed477b69c75e`. Only the private mode checks real declarations. It rejects four altered source observations and 14 changes per tree including wrong parent, missing third interrupt, direct SPI substitution and alias drift. Its source matching is specific to this revision.

The [C helper](../../platform_checks/pdc/pdc.c) accepts 1–13 readable triples. Both input and parent intervals must be nonempty, disjoint within each domain and contained in 0–167 and 0–727 respectively. These are snapshot bounds. Return -1 for a malformed table and -2 for an unmatched input. The check rejects ambiguity even after a match. The [matrix](../../platform_checks/pdc/matrix.c) compares all 168 pins against independently expanded Python sequences and checks gaps, reversed row order, invalid counts, overlaps and integer limits. The first replay stopped on the missing helper. After implementation, nine disposable mutations each returned the expected failure stage under Linux x64 GCC with sanitizers and QEMU AArch64 user mode. Both restored runs returned zero. Source and ARM64 ELF restoration are checked. The standalone Windows-target object has one external definition and no undefined symbols. It is outside the 36-helper snapshot. No WDK build, Windows execution or hardware validation occurred.

| Artifact | SHA-256 |
| --- | --- |
| pdc.c | `35addffd45121b0ba16c8782f0a119d4400873d604ac9687461129ccef1a2ff5` |
| Linux ARM64 ELF | `19320bc5af988a7f095038297e87df78d9df0d02c96f443b88fe2d03e13889d9` |
| Windows ARM64 COFF | `9b4f9ee33bb27afeacbc7c7814d1b7b4f824926eb4f6d0e3ab2796513e37ac07` |
| Public stdout | `70837b1c52f963bcce42fca2e87bf87e75cc3b2bbbbf5ed320d4538c80e53860` |
| Private stdout | `6a5111d7fccdfeea6e94f49f164a6dd30555479c6a34cf6593f067a6bda22c0c` |
