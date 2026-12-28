# A05 and N01 | PCI legacy pin comparison

**The two bridge declarations agree numerically on eight legacy interrupt routes.** The [QCA6490 declaration](audio-radio.md) references controller zero. This check cannot establish whether a bridge or endpoint enumerates, whether the endpoint uses legacy interrupts, or whether message-signaled interrupts work.

| Segment / DT domain | Raw PRP | Requested PRP | DT status property | ACPI pins 0–3 and normalized DT IDs |
| --- | --- | --- | --- | --- |
| 0 | 0xFFFFFFFF | 1 | absent | 181, 182, 183, 184 |
| 1 | 0xFFFFFFFF | 0 | disabled | 466, 467, 470, 471 |

## Bridge status remains unknown

The raw Venus DSDT has [seven PNP0A08 declarations](root-visibility.md). This comparison covers segments 0 and 1 with base bus zero and PEP0 and QPPX dependencies. Each checked _STA tests the corresponding PRP value for equality with one, returning 15 on equality and zero otherwise. The [SM8350 updater](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/Library/AcpiPlatformUpdateLib/AcpiPlatformUpdateLib.c#L48-L175) initializes the two locals at lines 48–49 and requests four-byte updates at lines 174–175. See [boot trace and license limits](boot-trace.md) and [lib blob](boot-sources.tsv) 1c35cb5f33b599592a1e23e788e0735bdcc96192. Early returns and unchecked update results prevent a conclusion about installation. Manual inspection also found assignments to one and the sentinel with PCI notifications under _HPE. The replay checks ordered text markers only. It never evaluates AML or calls the updater.

## Numeric contract

The pinned input is a five-row, big-endian DT interrupt-map. Each row has three zero address cells, a selector, a verified GIC phandle and three GIC cells. The caller checks the self-referential interrupt parent, the mask ignoring address cells, selector names and order, controller type and widths. The GIC advertises no address-cell count. Selector zero is the global interrupt. Selectors 1–4 are A–D. Only those four map to zero-based ACPI pins with zero link source and address 0xFFFF. The comparison uses the hardware interrupt number, never a Linux virtual IRQ.

The original C function accepts exactly 160 readable bytes, a validated parent and a zero-based pin. It requires all rows to carry SPI type zero, number 0–987 and flags 4. It returns the selected number plus 32, or −1 for a shape or range error. A different in-range number can be structurally valid. Equality to the pinned ACPI source index is checked separately. This narrowly scoped comparison makes no polarity or hardware-routing guarantee.

Independent interpretation from MiCode Xiaomi_Kernel_OpenSource revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69.

- [Interrupt map parsing](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/irq.c#L141-L229), ebde78cab6df914dcc92632bed7e89190f835f5a, GPL-2.0+. See the parent width fallback and mask.
- [ACPI pin indexing and source index](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/acpi/pci_irq.c#L145-L185), dea8a60e18a4c00929cb6f7c759615f075bcfe12, GPL-2.0-or-later.
- [GICv3 SPI translation](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/irqchip/irq-gic-v3.c#L1360-L1365), b3056dd1b3ae3c02bc1655b4a0b5a0938d2f9fe1, GPL-2.0-only. The 988 bound is the project's [standard SPI profile](../../tools/cpu.py).

Only original code and synthetic fixtures are distributed. Follow [input rights](../../THIRD_PARTY.md). Require an authorized installed namespace and PCI resource inventory, actual endpoint and subsystem IDs, verified DMA and MSI mapping, firmware and calibration rights, MHI lifecycle and signed Windows package evidence before attributing a Wi-Fi binding.

## Reproduction

Use the [combined probe environment](platform-probe.md). For the final optional private command add iASL 20250404 and trusted, stable inputs. Use the [CPU samples](cpu-platform.md) venus-dsdt.aml and venus-android.dtb, the three hash-pinned OS2.0.6.0.UKBCNXM merged trees m0.dtb through m2.dtb and the 18 boot source blobs. Disassembly matching is specific to the pinned format.

~~~sh
set -eu
python3 -B -m unittest discover -s tests -p check_intx.py
python3 -B -m tools.pci_intx
python3 -B -m tools.pci_intx --private SAMPLES MERGED SOURCES
~~~

Two Python tests include swapped pin, link, segment, dependency, parent and mask failures. The independent Python cell oracle and C decoder agreed on 1,293 synthetic cases including all 1,280 single-bit changes to one map, invalid handles and SPI boundaries. The C client additionally checks null and incorrect lengths. The private suite added 32 comparisons across two bridges and four trees. Sanitized Linux x64 and QEMU AArch64 user mode each killed all 12 assigned mutants including a premature return. Zero survived. Restored guest hashes matched. The combined probe checks a separate client mutant and the freestanding Windows-target object.

| SHA-256 | Value |
| --- | --- |
| tools/pci_intx.c | 012413f61870d311801bf61660ae61f21481d7e12c9299fa4d3302251e318a07 |
| Synthetic include | 4916b11b7193ad1314161028d9d73fe1b3d453863c01e425402e932341aaf9a7 |
| Synthetic Linux ARM64 ELF | 46102a12e4b42cd08f8e57571f848d3958906be6c30bcfb1f5f683c991cc8ec2 |
| Private include | b995802b56530099623ad15995cd52f660a4021e32da99a77585703b707e8a85 |
| Private Linux ARM64 ELF | 0509fc4af55504599c0d379c7e865b8df414daa64292fc56213f45132cf5af13 |
| Windows ARM64 COFF | ea16d067dd58ff15118b717d63ba6f07ed695a64ad51900cf4e50b246d6aeb94 |

Full Windows link blocked. No WDK build, Windows execution, PCI access, driver installation or physical test.
