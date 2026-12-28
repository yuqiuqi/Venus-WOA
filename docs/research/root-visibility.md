# A05 and N01 | PCI root visibility before endpoint matching

**Seven ACPI declarations, two Android comparison domains, zero observed firmware inventories.** A candidate Wi-Fi attachment to controller zero still requires independent evidence that the corresponding root exists. The [legacy interrupt comparison](pci-intx.md) covers only segments 0 and 1.

**Correction to the historical report.** Its phrase “has two PNP0A08 declarations” describes the two compared roots only. The complete declaration count is seven. Editing that sealed input caused integration.requirements.snapshot to reject digest 1ba9eca8d616c4add62aa5eb0ffaba075aa557994260b662b4285d580a016104. Restoring the original report preserved the 68-row snapshot and its pin.

## What transfers from RK3588

[Fix #298](https://github.com/edk2-porting/edk2-rk3588/commit/2f3f8265590f77901ac6a1af5c963f957a844158) describes missing NVMe on the CM3588 NAS kit. An alternate bifurcated PCIe 3 route could enable ports even without the expected Combo PHY selection. Compare the predicates for segments 2 and 3 in [host bridge initialization](https://github.com/edk2-porting/edk2-rk3588/blob/2f3f8265590f77901ac6a1af5c963f957a844158/edk2-rockchip/Silicon/Rockchip/RK3588/Library/Rk3588PciHostBridgeLib/PciHostBridgeInit.c), [ACPI status fixup](https://github.com/edk2-porting/edk2-rk3588/blob/2f3f8265590f77901ac6a1af5c963f957a844158/edk2-rockchip/Silicon/Rockchip/RK3588/Drivers/AcpiPlatformDxe/AcpiPlatformDxe.c) and [FDT fixup](https://github.com/edk2-porting/edk2-rk3588/blob/2f3f8265590f77901ac6a1af5c963f957a844158/edk2-rockchip/Silicon/Rockchip/RK3588/Drivers/FdtPlatformDxe/FdtPlatformDxe.c). All three source headers identify BSD-2-Clause-Patent. The [project](https://github.com/edk2-porting/edk2-rk3588/blob/2f3f8265590f77901ac6a1af5c963f957a844158/README.md) also has separate GPL-2.0 and binary licensing considerations. Only the consistency question transfers. Venus requires its own board selection, root inventory, power dependencies and installed tables. No routing constants, boot files, drivers or third-party code are included.

## Venus observations and limits

At the pinned [Aloha build](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/PlatformBuild.py), inspect [SurfaceDuo2.fdf](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/SurfaceDuo2.fdf), [ACPI.inc](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Include/ACPI.inc), [FDT.inc](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Include/FDT.inc) and the [Venus includes](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/DXE.inc). See [source pins and rights limits](boot-trace.md). Treat binary declarations as opaque.

* The FDF lists PciBusDxe. DXE.inc, DXE.dsc.inc and APRIORI.inc mention XhciPciEmulationDxe and lack a direct PciHostBridgeDxe reference. Other providers remain possible. Require a provenance-bound inventory of root bridge I/O handles with segment and bus range at the relevant handoff.
* The Linux FDT selector matters. Tree metadata distinguishes linux-venus.dtb (421376db9e8aee847e9d774891e73098a7415e94) from android-venus.dtb (df1ef22671cf51bc8c1de1cab94a5988a569120f). Obtain the exact selected tree and any fixups before judging firmware agreement. In the four Android comparisons, qcom,pci-msm domain 0 lacks a status property and domain 1 is disabled. Treat only 0 as enabled for comparison. Domains 2 through 6 have no matching candidates under that compatible.
* The shared reference DSDT has PNP0A08 roots with matching UID and segment 0 through 6, base bus zero and PEP0 and QPPX dependencies. Segment 4 also references WWAN. Each local _STA returns 15 only when the matching PRP equals one. All seven start at 0xFFFFFFFF. The updater requests PRP0 = 1 and PRP1 = 0. QPPX._HPE can change values and notify. Require installed tables, dependency state and observations from one stable boundary. Never combine pre-update and post-notification samples.

The passive C interface accepts seven trusted, distinct segment records with 32-bit fields. Reject incomplete inventories of rows, invalid firmware codes and contradictory PRP/status pairs. Missing firmware evidence must use code zero. Code one requires independently confirmed absence and two requires presence. A negative return rejects input. Bits 0–6 flag disagreement with the Android hypothesis or visibility without a counterpart. Bits 8–14 flag firmware disagreement with ACPI and 16–22 flag unknown firmware. The raw profile yields 0x7f0001 and the hypothetical requested profile yields 0x7f0000 with firmware unknown throughout. Even a zero result cannot validate an endpoint or authorize a binding.

## Other independent gates

[Microsoft's requirements](https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/uefi-requirements-that-apply-to-all-windows-platforms) ([source snapshot](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/uefi-requirements-that-apply-to-all-windows-platforms.md), CC BY 4.0) separate firmware services from OS operation.

| Firmware evidence needed | Remaining Venus gate |
| --- | --- |
| GOP and native integrated panel dimensions | [Framebuffer evidence](display-reservation.md) leaves OS modesetting and acceleration open |
| Block I/O and Device Path for ESP and OS partition | UFSDxe inclusion leaves [storage binding and DMA](ufs-storage.md) open |
| Exposed, initialized, powered and clocked supported debug interface | UsbfnDwc3Dxe and xHCI emulation do not establish debugging or [runtime role switching](usb-roles.md). Debug transport need not be USB |

The [Rockchip matrix](https://github.com/worproject/Rockchip-Windows-Drivers/blob/e00e70dabe17c3e150ea2b06b5a2b640bf0552b6/README.md) separates basic GOP display from GPU, DSI, CSI, CPU scaling and USB dual role gaps. Even reported working I2S leaves HDMI audio dependent on VOP. The [solution](https://github.com/worproject/Rockchip-Windows-Drivers/blob/e00e70dabe17c3e150ea2b06b5a2b640bf0552b6/build/RockchipDrivers.sln) and [I2C project](https://github.com/worproject/Rockchip-Windows-Drivers/blob/e00e70dabe17c3e150ea2b06b5a2b640bf0552b6/drivers/i2c/rk3xi2c/rk3xi2c.vcxproj) illustrate separate KMDF, WDK and SpbCx dependencies. Its [INX](https://github.com/worproject/Rockchip-Windows-Drivers/blob/e00e70dabe17c3e150ea2b06b5a2b640bf0552b6/drivers/i2c/rk3xi2c/rk3xi2c.inx) identifies RKCP3001 and reserves rights. No reuse assumed. For each Venus candidate require board-specific IDs and resources, matching WDK/SDK and ARM64 build and link receipts, generated INF verification, then separately authorized runtime evidence. [Windows gate](windows-replay.md) remains independent.

## SM8350 cross-checks

The [17 December 2026 U-Boot v2 series](https://lore-kernel.gnuweeb.org/u-boot/20261217-sm8350-support-v2-2-a373a674ff46%40fromdisposition.org/T/) names [this base](https://github.com/u-boot/u-boot/commit/b931b651a1f0af844c8045fb6eb35c8e34c04630). The author's Razer Edge 5G report covers UFS, USB fastboot, volume up and Linux boot. Proposed GCC clocks, resets and power domains, TLMM, RPMh, PM8350, IOMMU and QMP UFS PHY changes suggest dependencies to check against [Venus clocks](ufs-clock.md) and USB resources. They supply no Venus root inventory. New clock and pinctrl files carry GPL-2.0-only and GPL-2.0+ respectively. Review tags and a separately reported interconnect application cannot prove series inclusion. The sampled next [clock](https://github.com/u-boot/u-boot/blob/76e22b74997a8346a8b63cb51d92fb73041d01a3/drivers/clk/qcom/Makefile) and [pinctrl](https://github.com/u-boot/u-boot/blob/76e22b74997a8346a8b63cb51d92fb73041d01a3/drivers/pinctrl/qcom/Makefile) Makefiles lack the proposed entries. Treat v2 as a proposal pending an integrating revision.

[Renegade status](https://renegade-project.tech/en/state) is community context. [Duo firmware](https://github.com/WOA-Project/mu_andromeda_platforms/blob/01e26a74553f1218908daeb801ecbae7ed47c787/README.md) explicitly warns about same-SoC portability. No Venus binding follows from the [Xiaomi list](https://github.com/Project-Aloha/windows_xiaomi_platforms/blob/a435314e418acb33e28c13f98c9a68297c2e4b62/README.md), [laptop references](https://github.com/WOA-Project/Qualcomm-Reference-Drivers/blob/ad6e472836d40d6ba81855e57bbd3c7c0522735f/README.md), [Duo BSP](https://github.com/WOA-Project/SurfaceDuo-Drivers/blob/b5fc355669a4bae796ecf0266505090e3368c07b/README.md) or [reference BSP](https://github.com/WOA-Project/windows_qcom_platforms/blob/01b85b88908fe50bf01153e108858f79ab800ae1/README.md). Only descriptive material considered. The [video lead](https://www.youtube.com/watch?v=D4z0ZxIbmPQ) hit a traffic block. No frames, timestamps or transcript verified.

Across the pinned Android tree and three stock merges, only qcom,pm8350-gpio of the seven added compatible strings matched literally. Reproduce by splitting each compatible property on NUL and testing exact membership for the additions in patches 1 through 7. The other strings are qcom,gcc-sm8350, qcom,sm8350-tlmm, qcom,sm8350-rpmh-clk, qcom,sm8350-smmu-500, qcom,pm8350-rpmh-regulators and qcom,sm8350-qmp-ufs-phy. For example the Android UFS PHY declares qcom,ufs-phy-qmp-v4-lahaina. Alternate matches and the Linux FDT remain outside this comparison.

## Replay

Run `python3 -B -m validation.roots.replay`. Optional `--private SAMPLES MERGED SOURCES EXTRA` uses the [PCI inputs](pci-intx.md) plus the three Venus includes and FDT.inc by basename. Private checks disassemble the reference, reject nine changed markers or method bodies and compare 32 routes. Only original synthetic AML executes. Ordered text and digest checks apply only to pinned inputs.

ACPICA 20250404 supplied six synthetic status results crossed with nine proposed outputs per segment. Python generated all 128 visibility sets times 2,187 ternary observations. GCC 14.2.0 sanitized Linux x64 and Clang 19.1.7 Linux ARM64 under QEMU user 10.0.13 each checked 279,936 combinations, invalid records and widths, killed all ten disposable mutants and passed restoration. Freestanding ARM64 Windows COFF has the expected symbol and no undefined symbols. No WDK link, Windows execution or physical acceptance.

```
340413e03a62eb45c60bc37eb092cd4753e6b82c0a5b99326305242211067aad  ../roots160.public
3f0933d1808f4d68d29be735ede22984bf191ee7909a5dac4c4aeb2ee4f5b462  ../roots160.private
bba61d7c09a356f0523e29392d8c566d03d5ffae7feb3a11ceddbb2d5bf07efe  validation/roots/replay.py
6fb7e95f28cd0736fab2723909dd9a1b33d47dbec929ce002dafd1c3cee11372  validation/roots/roots.asl
1cc37e0ac2a3e44208bcfa6d61c9c3b4584ee2f107891340a8038b4a74a2e56a  validation/roots/roots.c
c7d5969203dec37e9c98d1e74638aa106ee02466834544f071007202ecd7f783  validation/roots/roots.h
fa4ee44d0a15ab212a73359b146c8ff1bde3141a73859f1cec6ee53e2c27fd6e  validation/roots/test_roots.c
views 279936 042af7593bafe221edbe80545ded5fe6ff1f5b89a5aed1c8a56420537e5f7a32
ARM64 ELF d1dc964084bbddf0caa510362159432b2350ae196dd23218ce04ca6d5c30fd7e
ARM64 COFF b96a449d862cb06f438f7162788175cc2df75981e268209b1702d03e30f6a0d6
```
