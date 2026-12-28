# A01 and A05 | Venus watchdog route and conflicting trigger evidence

**Keep independent stall recovery blocked.** All four [pinned trees](finger.md) describe a level-high watchdog interrupt. The matching published Android R driver requests rising-edge. The Aloha Android reference explicitly disables this node. The three OS2.0.6.0.UKBCNXM overlay 27 products omit its status. [Linux availability](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/base.c#L627-L644) accepts absent status. That cannot establish driver loading, ownership or successful registration.

## Two pairs of zero cells

| Consumer | Resolved controller | Big-endian cells as integers | Interpretation |
| --- | --- | --- | --- |
| APSS watchdog at 0x17c10000 | GICv3, inherited from root | 0, 0, 4 | SPI 0, INTID 32, level high |
| AOP mailbox at 0xc300000 | Explicit IPCC | 0, 0, 1 | Client 0, signal 0, local ID 0, rising edge |
| IPCC at 0x408000 | GICv3, inherited from root | 0, 229, 4 | SPI 229, INTID 261, level high |

The mailbox's parent path does not claim INTID 32. None of these numbers identifies a Linux virtual IRQ or an installed Windows resource. The [MiCode DT declaration](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina.dtsi#L3997-L4002) agrees on the 4096-byte watchdog range and tuple. No explicit DTSI license established. The window fits within the [Venus APSS_HM declaration](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c#L83) beginning at 0x17800000 with length 0xd99000. The Aloha repository has two-clause terms. Containment in a proposed MMIO region gives no authority to access it.

## Probe and firmware limits

The following six MiCode files are the private kernel input list, stored by basename. The [checker](../../validation/watch/replay.py) verifies Git blob identities, selected text anchors and numeric trigger constants. The source interpretation is manual. No kernel code is included or run.

- [drivers/soc/qcom/qcom_soc_wdt.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/qcom_soc_wdt.c#L85-L128) matches the compatible string and looks up wdt-base. [drivers/soc/qcom/qcom_wdt_core.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/qcom_wdt_core.c#L905-L948) uses interrupt index zero for bark. The [request](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/qcom_wdt_core.c#L841-L848) specifies rising-edge with IRQF_NO_SUSPEND. Compare [include/linux/interrupt.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/interrupt.h#L30) and [include/dt-bindings/interrupt-controller/irq.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/dt-bindings/interrupt-controller/irq.h#L14-L17). The [nonshared setup path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/kernel/irq/manage.c#L1539-L1549) can attempt the requested trigger and encounter an error. The mismatch alone proves neither a failed probe nor the final mode.
- [drivers/irqchip/irq-gic-v3.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/irqchip/irq-gic-v3.c#L1358-L1366) adds 32 to the SPI index. [drivers/soc/qcom/qcom_ipcc.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/qcom_ipcc.c#L162-L174) instead packs two [16-bit fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/qcom_ipcc.c#L25-L94). MiCode C sources are GPL v2, interrupt.h GPL v2 and the binding header GPL v2 or MIT. The [GICv3 binding](https://github.com/torvalds/linux/blob/a79543c10b2022bbe6bc557a4c2f945f3b959e9e/Documentation/devicetree/bindings/interrupt-controller/arm,gic-v3.yaml#L46-L52) bounds the SPI index. An [SM8250 change](https://github.com/torvalds/linux/commit/735d80e2e8e5d073ae8b1fff8b1589ea284aa5af) concerns another chip and supplies no Venus fix.

[DXE.inc](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/DXE.inc#L5) names a patched vendor module. [APRIORI](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc#L66-L82) also names the generic timer watchdog. See [handoff hazards](runtime-map.md). The [GTDT profile](timer-contract.md) has one timer block, separate from the optional [type 1 watchdog](https://uefi.org/specs/ACPI/6.5/05_ACPI_Software_Programming_Model.html#arm-generic-watchdog-structure). No WDAT appears in the [ACPI include](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Include/ACPI.inc). Neither this list nor the [UEFI watchdog lifetime](https://uefi.org/specs/UEFI/2.10/07_Services_Boot_Services.html#efi-boot-services-setwatchdogtimer) proves Windows runtime coverage. Require actual installed tables, controller ownership, servicing context, effective trigger, independent expiry and reset evidence, and a persistent-effects audit before considering [diagnostic entry](diagnostic-boot.md).

## Reproduce

Run `python3 -B -m validation.watch.replay` with the [baseline toolchain](../reverse-review.md). Append `--private SAMPLES MERGED PREBOOT KERNEL` for venus-android.dtb, m0.dtb through m2.dtb, [mem](preboot-sources.tsv) and the six files above in their respective directories. Public replay uses synthetic data. The private check compares the three resolved declarations to the exact input triples in the synthetic corpus and rejects twelve altered tree cases per tree. It checks the memory declaration separately.

The original C helper requires a previously resolved domain. It packs domain, sense and local ID separately, rejecting invalid lengths, unknown domains, out-of-profile senses, oversized fields and the all-ones IPCC sentinel. The profile accepts only sense 1 or 4 and ordinary GIC SPI indices 0–987. The caller owns buffer validity. No writes or hardware settings are produced.

The initial replay stopped at the missing C source. The completed run checked 1,718 distinct domain and property cases against Python packing, plus null and padded wrong-length tests. GCC sanitized Linux x64 and QEMU Linux ARM64 killed all eleven disposable changes with the expected test exits and reran restored source. Windows ARM64 COFF compilation had no undefined symbols. No WDK link, Windows execution, firmware run or physical testing.

### Output summary and SHA-256

```
Private: four static trees, 48 rejected faults, APSS_HM declaration, DT 4 vs driver 1
cases 1718 header 6e1d7f0ca2b42bf5aff9e1ab04c1772cd3148cde844e0dc661d5124fa4c962ee
ARM64 ELF 4c37faa4828854fb700b68e4ce2cce261c79da40a9a2cee938576f1e21480843
ARM64 COFF ff493c6d5760c2d70eca4f619f16c8c9042dfcd12bf40abe1b52fb4842ada9f2
7b219da47a6e95d159ab552cabdd76cb57e38de16dcea2c3355e70f2acfaa18c  ../watch173.public
1e41c53e629e8b559ad5a957d2808e66986d3c3996daa09a3b1d48e1f6ee6297  ../watch173.private
fe06926014e32866ebb98f1575d16fc606116530c5fab5acdd274daf3309b09e  validation/watch/replay.py
a7a35c75c8b8568618c42be41601bef68518d77baefffe2eed9e6cca13df2f3f  validation/watch/route.c
43d7651beff40cdebcc10a86ac5f7998c7affe4d197bdcd607f82753bd056be6  validation/watch/test_route.c
```
