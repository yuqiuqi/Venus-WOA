# Venus audio, radio and subsystem interfaces

**Decision.** QCA6490 has a traceable PCI model candidate. Bluetooth and packet acceleration have explicit zero-status methods in the reference DSDT. The audio card names a codec family and two separate amplifiers are declared, but the Windows speaker graph and calibration are missing. No native binding or Windows build is verified.

## Reproduce

Use the [UFS audit](ufs-storage.md) Linux environment with iASL 20250404, fdtoverlay 1.7.2 and Python 3.12. The private samples directory requires the two stock DT images, Venus Android DTB and DSDT. In a separate private directory place the 13 authorized **text** INF files from the [pinned reference](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/tree/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8) using the basename of each [inventory path](interface-sources.tsv). Preserve exact Git bytes including BOM and line endings. No payloads, catalogs or calibration files are needed.

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.interfaces /path/to/private-samples /path/to/private-inf
~~~

The [audit](../../tools/interfaces.py) verifies the inventory SHA-256 and each Git blob and size. It selects literal first model IDs from simple ARM64-decorated sections on these pinned files. This limited reader does not evaluate Manufacturer selection, OS ranking, Include/Needs, signatures or loadability. A transport that normalized text to UTF-8 required restoring the UTF-16LE BOM representation before hash checking. All 13 original identities were reproduced. No input is executed. The four compared trees are the three stock Lahaina bases with overlay 27 applied to temporary copies and the Aloha Android DTB. Reported status methods are literal declarations from the shared Venus/Haydn DSDT. Their installed equivalents are unknown. Empty dependency lists mean no selected literal package was extracted.

## Audio and DSP

The [SoundWire endpoint audit](swr.md) checks codec and master channel maps and identifies a shared TX selector.

- All four trees expose a Qualcomm APR/Q6 path, a lahaina-mtp-snd-card model, a Bolero codec and WCD938x with distinct TX and RX SoundWire references. Its four supply properties resolve to two provider paths. Four listed digital microphone endpoints are disabled. No microphone count or routing is inferred. A referenced FSA4480 analog switch and the USB accessory path need separate role testing.
- The enabled GENI I2C bus has Cirrus CS35L41 declarations at 0x40 and 0x42. The first carries the right-channel property and the latter has the RCV prefix. Neither is among the nine direct codec phandles. No assertion about the channel wiring follows from those labels. Linux [CS35L41 I2C](https://github.com/torvalds/linux/blob/v6.12/sound/soc/codecs/cs35l41-i2c.c#L66) and [WCD938x SoundWire](https://github.com/torvalds/linux/blob/v6.12/sound/soc/codecs/wcd938x-sdw.c#L1308) are family references only.
- ADSP (QCOM1A1B) lists PEP0, PILC, GLNK, IPC0, RPEN, SSDD, ARPC, TFTP and PDSR. ARPC (QCOM1A5C) lists MMU0, GLNK, SCM0 and IMM0. The ADCM child lists MMU0 and IMM0. The reference subsystem and RPC INF files have ACPI models, while qcadcm and qcslimbus require child IDs ADSP\QCOM1A22 and ADSP\QCOM1A0F. The ADCM and AUCD child strings ADCM\QCOM1AC1 and AUCD\QCOM1A29 agree with the audio device and miniport models. These strings cannot establish actual child enumeration.
- Blocked on authorized ADSP service and restart contracts, bus ownership, board endpoint and microphone maps, amplifier protection and calibration provenance, and signed ARM64 audio packages. Do not substitute MTP or Surface Duo audio data.

## Wi-Fi and Bluetooth

The CNSS QCA6490 root index is zero and matches the first DT PCI controller index. Six MHI channels refer to ring 1 of three declared events. The [MHI vector comparison](mhi.md) checks the separate MSI request path. The DSDT PCI0 declaration depends on PEP0 and QPPX. Its presence cannot prove a working bridge. The [legacy interrupt comparison](pci-intx.md) traces the conditional status and the requested firmware updates. The [earlier manifest comparison](acpi-board-resources.md) records the Venus/Haydn PCI difference.

At MiCode venus-r-oss commit 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69, [CNSS matching](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/main.c#L2768), [device identifiers](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/bus.h#L18) and the [PCI ID table](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/pci.c#L5046) connect the compatible to 17CB:1103. The reference qcwlan ARM64 6.3 section includes PCI\VEN_17CB&DEV_1103. The other twelve selected files contain relevant NTARM64.10.0...16299 sections. WLDS (QCOM1AD0) corresponds to a sleep manager only. Require an actual authorized PCI identity and subsystem inventory, resource mapping, MHI lifecycle, board calibration rights, regulatory data and OS-specific signed package evidence. Wi-Fi Direct and wireless display remain open.

The [Bluetooth power table](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bluetooth/btpower.c#L124) recognizes qcom,qca6490. DT Bluetooth and WLAN share GPIO references 65 and 64 and four distinct supply providers. A BT/FM SLIMbus child is present. The enabled high-speed UART matches UR21 memory base and extent, normalized interrupt 618 and GPIO 71. BTH0 (QCOM1A6B) depends on PEP0, PMIC and UR21. Its resource references that UART and GPIO 65. The reference UART INF contains a subsystem-qualified MTP08350 model consistent with the raw PSUB alias. **BTH0 returns zero from _STA.** See the [wake and H4 comparison](h4.md) for a trigger discrepancy and a possible transport boundary. A qualified model is insufficient without the installed namespace, transport, firmware lifecycle, power coordination and actual Windows child IDs.

## Cellular and GNSS

AMSS (QCOM1A1C) shares eight of ADSP's nine listed dependencies, replacing ARPC with RFS0. QSM (QCOM1A1E) lists GLNK, IPC0, PILC and RPEN. qcmpss contains both ACPI IDs. The bridge MBRG (QCOM1A07) and GPS (QCOM1A6C) have corresponding ACPI models. GPS lists GLNK. No authenticated modem service or location fix was tested.

**Do not count QCOM1AD7 as modem binding evidence.** The sole raw DSDT occurrence is on thermal zone TZ20. The mobile broadband adapter model requires IPAB\QCOM1AD7. IPA (QCOM1A6A) has an NTAD child but its scoped status method returns zero. This refines the historical substring inventory without changing its counts. Require legitimate signed subsystem provisioning, a documented IP accelerator and modem transport, actual IPAB child enumeration, SIM and carrier service contracts and GNSS interfaces. Calls, IMS, SMS and dual-SIM switching remain separate gates.

## Other independent observations

- DT secure-loader declarations name modem, adsp and slpi. SCSS (QCOM1A1F) lists seven dependencies. An SSC sensor node does not provide individual sensor IDs, axes, calibration, timestamps or wake behavior.
- Four enabled generic camera slots have EEPROM references. The [camera capability check](camera.md) compares their projected fields and missing accessory IDs. Slot 0 has an OIS link, slots 0 and 3 have actuators, and 0, 2 and 3 link flash nodes. CAMP (QCOM1A32) lists PEP0, PMIC, PML0, ARPC, NSP0 and GIO0. Do not map slots to retail lenses without authorized identities and sensor, ISP, calibration and image pipeline contracts. No EEPROM contents were read.
- AW8697 haptic, IR SPI and Goodix fingerprint candidates are present. Driver protocols, protected biometric integration, enrolled data and Windows Hello support are outside this evidence. No biometric data was accessed.

The MiCode and Linux links are GPL source references. No upstream code is incorporated. Reference INF files remain subject to their own terms. Only original analysis, tests, identifiers and hashes are published under the [project policy](../../THIRD_PARTY.md).
