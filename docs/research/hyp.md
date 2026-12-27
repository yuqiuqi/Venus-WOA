# E04 and A05 | Which timer declaration differs at EL2?

The four Venus trees and upstream SM8350 both declare four unnamed timer interrupts. Under the two Linux source profiles, position four is the hypervisor physical slot. Neither profile treats a value of 28 there as a fifth, virtual hypervisor slot. The [earlier GTDT comparison](timer-contract.md) gives 26 for the physical hypervisor timer. **The board declaration still conflicts.** Do not change interrupt assignments on this evidence.

## Static comparison

The [private replay](../../platform_checks/hyp/replay.py) checks the Android reference and three stock overlay results against prior hashes. It resolves the root interrupt parent to the GICv3 node and checks for local overrides. It compares the resulting INTIDs with [upstream declarations](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi). Reference ACPI values in this table are from the prior [CPU audit](cpu-platform.md) and [MADT checks](../../tools/cpu.py). No ACPI file is reread in this replay.

| Resource | Venus DT | Upstream | Reference ACPI |
| --- | --- | --- | --- |
| [VGIC maintenance](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/Documentation/devicetree/bindings/interrupt-controller/arm,gic-v3.yaml) | 25, high | 25, high | 25 |
| PMU | 23, high | 23, low for A55, A78 and X1 | 23 |
| First three architectural timers | 29, 30, 27 | 29, 30, 27 | 29, 30, 27 |
| Fourth architectural timer | 28 | 26 | 26 |

High and low refer to declared generic level senses. Matching numbers cannot settle PMU polarity, the existing timer flag disagreement, interrupt delivery or firmware ownership. The archived MADT and GTDT failed their raw checksum checks. Neither is an installed-table receipt.

The [timer binding](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/Documentation/devicetree/bindings/timer/arm,arch_timer.yaml) distinguishes hyp-phys and hyp-virt. The [MiCode enumeration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/clocksource/arm_arch_timer.h#L30-L36) ends after the physical hypervisor slot. The [upstream enumeration](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/clocksource/arm_arch_timer.h#L34-L41) adds a fifth slot. The [MiCode selector and lookup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/clocksource/arm_arch_timer.c#L1261-L1318) and [upstream equivalents](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/clocksource/arm_arch_timer.c#L1108-L1175) agree on the following ARM64 branches for the unnamed snapshots.

| Hypothetical Linux condition, all four mappings present | Venus INTID | Upstream INTID |
| --- | ---: | ---: |
| Kernel in hypervisor mode | 28 | 26 |
| Outside hypervisor mode, hypervisor mode available | 30 | 30 |
| Outside hypervisor mode, hypervisor mode unavailable | 27 | 27 |

The [projection](../../platform_checks/hyp/selectors.py) returns the selected declaration's INTID, not a Linux IRQ number. A missing virtual mapping in the last case selects the nonsecure physical slot instead. A missing selected physical mapping yields None. The model rejects a kernel in hypervisor mode with that mode unavailable. It cannot determine which branch ran, whether EL2 is accessible, or what Windows or Hyper-V would select.

## CPU reservation dependency

All four trees also declare qcom,hyp-core-ctl with local status ok. The Venus QGKI fragment requests QCOM_HYP_CORE_CTL and its two direct Kconfig prerequisites QCOM_GUESTVM and SCHED_WALT. The GKI fragment requests HH_RM_DRV as a module before any [configuration transformations](capacity.md). The [vendor controller](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/hyp_core_ctl.c#L686-L705) gates reservation initialization on a running VM status notification and a population flag. Its [probe](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/hyp_core_ctl.c#L1004-L1066) registers for resource manager notifications. These are source conditions. They do not identify any reserved CPU, occupied exception level or active VM. Eight enabled MADT entries cannot settle availability. Further evidence requires firmware ownership and handoff documentation, the actual build configuration and separately authorized runtime observations.

## Reproduction and provenance

Use Python 3.12 in a clean Linux checkout. The first two commands need only the repository. The third requires the [four board samples](video.md), the nine authorized text files below in SOURCE under their local names, and the [previously pinned sm8350.dtsi](thermal-routing.md) in LINUX. Preserve raw Git bytes. No upstream code is executed or included. Driver and timer sources carry GPL-2.0-only notices. The Makefile uses GPL-2.0. The fragments have no separate license assertion here and are referenced only for configuration facts under the [kernel repository terms](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/COPYING). The upstream DTS include is BSD-3-Clause.

~~~sh
python3 -B -m unittest platform_checks.hyp.check_hyp
python3 -B -m platform_checks.hyp.replay
python3 -B -m platform_checks.hyp.replay --private SAMPLES MERGED SOURCE LINUX
~~~

| Local name | Source | Git blob |
| --- | --- | --- |
| core.c | [drivers/soc/qcom/hyp_core_ctl.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/hyp_core_ctl.c) | b3886fce44a5db5b41d01242b5795a4b6640df6a |
| core.mk | [drivers/soc/qcom/Makefile](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/Makefile) | 14361e3627a1bfb514f6a3a8b7b756d36632859a |
| Kconfig | [drivers/soc/qcom/Kconfig](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/Kconfig) | 5697641d9bc4fc7316dfe098fb768cbedcd79f88 |
| gki.config | [arch/arm64/configs/vendor/venus_GKI.config](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/venus_GKI.config) | b9e6b1d3ac3d336d102b53c9df70df44efd29e45 |
| qgki.config | [arch/arm64/configs/vendor/venus_QGKI.config](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/venus_QGKI.config) | 6062e1ccc49add40ecef0c4b6f4f942df5376792 |
| mi_timer.c | [drivers/clocksource/arm_arch_timer.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/clocksource/arm_arch_timer.c) | 41d692a768e7363048774b0f4c5ae7600e2197e2 |
| mi_timer.h | [include/clocksource/arm_arch_timer.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/clocksource/arm_arch_timer.h) | c248890fa131e2fd2daeaff45f3f57082e7c74be |
| timer.c | [drivers/clocksource/arm_arch_timer.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/clocksource/arm_arch_timer.c) | 90aeff44a2764c1534d8ad3ebd11ff8f2d8f87c0 |
| timer.h | [include/clocksource/arm_arch_timer.h](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/clocksource/arm_arch_timer.h) | 2eda895f19f54cf7c354d978fdd05bd2559b1c60 |

Initial tests lacked the implementation. The first negative matrix wrongly rejected PPI zero, a legal relative number mapping to INTID 16. The corrected test accepts it in that field only. The initial mutation harness also matched its own mutation strings. Isolating the selector source fixed the ambiguity. The final public truth table covers 128 combinations of route profile, mode and slot presence. All eight source mutations were rejected. Private replay checks 12 altered texts and eight altered properties per tree after verifying the originals. These are pinned text and tree projections, without a general C parser or Kconfig evaluation.

Public stdout SHA-256 is `4a13d11993fd5eaabd96d56fac3c81dbfc2de2e6d3af045c0b524e1be85f742f`. Private stdout SHA-256 is `75cf676368d4e166b7eda393c9e4f830598042d59b623d73da45fe174a0c232a`. This is a Python source audit. It produces no driver object or guest runtime evidence.
