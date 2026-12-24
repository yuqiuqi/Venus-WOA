# U01–U03 | USB controller and role dependencies

**Static result.** The primary dual-role DT child declares high-speed as its maximum. Only the disabled secondary path declares super-speed. No Windows function mode, host mode, wake, role switch, charging or data transfer has been tested. All physical acceptance rows remain unchanged.

The [child interrupt comparison](usb-irq.md) checks the separate USB and UFN templates, wake flags and mismatch position.

## Reproduce

Use the same trusted Linux environment and five private inputs as the [UFS audit](ufs-storage.md). From the repository root run

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.usb /path/to/private-samples
~~~

The [verifier](../../tools/usb.py) checks pinned DSDT, IORT, Android and stock image digests and all three derived Lahaina tree hashes. It uses static iASL disassembly and temporary fdtoverlay outputs. It checks selected disassembly patterns and compares the two USB paths across all four trees. A zero exit reproduces known differences. It does not authorize hardware changes. Reference stdout SHA-256 on Python 3.12.16 with ACPICA 20250404 and libfdt 1.7.2 is ed1e068fbd11f57048b64f8d4716cf81bd68cf962c3310e83e1f7568fccea590.

## Controllers and routing

| Field | Primary | Secondary |
|---|---|---|
| DSDT device, HID, status return | URS0, QCOM1A8B, 15 | URS1, QCOM1A8C, 0 |
| DT wrapper status | Property absent | Disabled |
| DT OTG child speed ceiling | high-speed | super-speed |
| DT PHY references | HS PHY and no-op transceiver | Two disabled PHY nodes |
| Clock, reset, interconnect endpoint counts | 5, 1, 6 | 6, 1, 6 |
| Normalized DT interrupt numbers | 165, 162, 529, 527, 526 | 170, 167, 528, 525, 524 |
| ACPI USB child interrupt numbers | 165, 162, 529, 527, 526 | 170, 167, 563, 525, 524 |
| Direct DT IOMMU arguments | 0, 0 | 32, 0 |
| IORT input → output | 0x80030000 → 0x820 | 0x80030001 → 0x860 |

The comparison uses the child core interrupt, then wrapper power event, SS PHY, DM and DP. DT extended tuples have different widths for the GIC and PDC. For a PDC pin, identify one containing range and add the relative offset to its parent SPI base, then add 32 for the GIC interrupt number. See the [Linux PDC reference](https://github.com/torvalds/linux/blob/v6.12/drivers/irqchip/qcom-pdc.c) and [GIC reference](https://github.com/torvalds/linux/blob/v6.12/drivers/irqchip/irq-gic-v3.c). The verifier compares number and normalized trigger sets. It does not establish ACPI wake behavior or prove which named signal the OS assigns to each descriptor. The unmatched secondary numbers require board-specific routing evidence.

The wrapper and DWC3 DT bases agree with the ACPI bases. Each DT wrapper length exceeds the ACPI length by one byte. Both DT wrappers carry dma-coherent while the ACPI role switches declare zero for _CCA. Both IORT mappings reference the type-3 node at offset 48. Their numeric outputs differ from the direct DT first arguments. Resolve resource ownership, coherency scope and requester translation before any binding. Never infer a replacement mapping from these numbers.

## Type-C visibility

Both role devices declare PEP0 and UCS0 dependencies. UCS0 has QCOM1AA4 and depends on PEP0. The separate UCSI object declares USBC000 and depends on ABD, PMGK and UCS0. The reference PMGK object depends on GLNK and ABD. Its LKUP value starts at zero. The LKST method assigns its argument to LKUP and requests a UCSI bus check. The UCSI status method returns 15 only when that value is positive, otherwise zero. There is no observed caller or live value in this audit. This leaves the PMIC communication and notification path open independently of controller resources.

## Manual INF provenance check

The metadata below comes from the pinned Lahaina reference only. All four selected model sections carry the NTARM64.10.0...16299 decoration. The connector returned UTF-8 text with a BOM. Direct Git hash checks failed on that representation. Re-encoding the unchanged text as UTF-16LE with a BOM reproduced all four original Git blob identities and sizes. No package was installed, signed, executed or redistributed. This manual comparison is separate from the CLI.

| INF | Version | Relevant model identifier or dependency |
|---|---|---|
| [qcusbcucsi8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USB/UCSI/qcusbcucsi8350.inf) | 1.0.4035.6900 | ACPI\QCOM1AA4 |
| [qcusbfn8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USBFn/SuperSpeedController/qcusbfn8350.inf) | 1.0.1680.0000 | URS\QCOM1A8B&FUNCTION |
| [QcUsbFnSsFilter8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USBFn/SuperSpeedFilter/QcUsbFnSsFilter8350.inf) | 1.0.3533.0400 | Both role IDs with FUNCTION suffix, includes ufxsynopsys.inf |
| [QcXhciFilter8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USBHost/QcXhciFilter8350.inf) | 1.0.3504.6000 | Both role IDs with HOST suffix, includes usbxhci.inf |

An ACPI parent ID alone cannot establish the child IDs, driver ranking, signed catalog coverage or the inbox dependencies on any Windows 11 ARM64 build. Require an authorized target-build inventory and a USB role model before testing transitions. No conclusions about PD negotiation, charging power or accessory safety follow. Keep all third-party material private under the [publication policy](../../THIRD_PARTY.md).
