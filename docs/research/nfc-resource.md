# N09 | Static NFC resource boundary

This supplements the [offline ledger](../offline-ledger.tsv) with a focused check of the NFC child and its providers. Keep the driver and physical gates unchanged.

## Decision

Keep N09 blocked. The shared Venus/Haydn reference DSDT has a literal NFCD status return of zero, clearing present, enabled and functioning bits. All four DT samples enable the qcom,sn-nci endpoint. An installed namespace and hardware identity have not been demonstrated. Do not patch status, invoke AML or use the device-specific query for discovery. In the static disassembly a conditional query branch can call POOF, which assigns a GPIO field attached to NFCP. The query name does not establish a read-only operation. Power methods also reference PEP0. No method was executed.

| Buffer | Declaration | DT comparison |
| --- | --- | --- |
| _CRS | IC18 address 0x28 at 400 kHz and GIO0 interrupt 87, level active high | Controller DT rate 1 MHz and endpoint pin 87 with raw flags zero. Electrical behavior unknown |
| NFCS | Separate GPIO I/O 63 | CLKREQ candidate. No second NFCS name occurrence in the reviewed NFCD scope |
| NFCP | Separate GPIO I/O 62, field connection NFPO | VEN candidate |
| NFCF | Separate GPIO I/O 86, field connection NFFO | FIRM candidate |

Do not expose the three separate templates as client _CRS resources. The six DT default and sleep mux references resolve to the expected three numeric GPIOs in both states in each tree. This establishes neither firmware ownership nor a secure element or transport contract.

## A06 and A07 supplemental checks

IC18 has range base 0x884000 and span 0x4000 and a GSI of 615, matching SPI 583 plus 32. GIO0 declares a 3 MiB subrange starting 1 MiB inside the 16 MiB DT TLMM window. The pinctrl source's register group base displacement is also 1 MiB. The four selected groups are inside this subrange under that formula. GIO0 has 13 interrupt descriptors with four occurrences of shared GSI 240, numerically consistent with DT SPI 208 plus 32. No one-to-one interrupt or bank mapping follows from this. These are supplemental observations from the GIO0 _CRS disassembly and the four TLMM nodes. The executable gate checks IC18 and the NFC child.

The [I2C reference](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/I2C/qci2c8350.inf#L41-L45) lists ACPI QCOM1A10. The [GPIO reference](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/GPIO/qcgpio8350.inf#L40-L43) lists QCOM1A0C. Both have NTARM64.10.0...16299 decorations. Their Git blobs are da980f2be778b2dc169f7bbf49bf3f60253c9c7c and 9b7717bc6ed58be1ef8355f36e81232dd5f9cf76 respectively. No endpoint INF, signature validity or Windows OS selection was established. Do not infer absence from a filtered inventory.

## Provenance and reproducibility

Use a trusted LF checkout, trusted Linux environment in docs/reverse-review.md and docs/research/arm64-layout.md, ACPICA iASL 20250404, and the private input preparation in docs/research/ufs-storage.md and docs/research/boot-trace.md. Pin the shared [Aloha table](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/ACPI/DSDT.aml) to tools/ufs.py and the three stock OS2.0.6.0.UKBCNXM overlay 27 outputs to tools/boot.py. Raw buffer offsets 77320, 77394, 77440 and 77567 and status method offset 78354 apply only to that hash. The 18-source boot trace cannot prove an installed value. This check does not evaluate AML or model a live bus.

Consulted MiCode 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 for [descriptor fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/acpi/acpica/amlresrc.h#L274-L338) and [status flags](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/acpi/actypes.h#L1187-L1192), BSD-3-Clause OR GPL-2.0. [Pin group offsets](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-lahaina.c#L20-L44) are GPL-2.0-only source facts. The new code uses original logic and typed synthetic encoding under PolyForm Noncommercial 1.0.0. No reference drivers, firmware tables, upstream source or compiled binaries are included.

```sh
set -eu
python3 -B -m tools.nfc
python3 -B -m tools.nfc --private "$SAMPLES" "$MERGED" "$BOOT_SOURCES"
python3 -B -m tools.reverse_review
python3 -B -m tools.evidence
```

The C helper compares one caller-identified buffer to one exact profile. It has no authority to discover or assign resources. The Python oracle independently encodes the four profiles and checks each against the corresponding private AML buffer and disassembly. Synthetic tests exercise nulls, sizes 0 through 66 and SIZE_MAX, wrong slots, and 176 times 255 single-byte substitutions per architecture. Native Linux x64 with GCC sanitizers and QEMU Linux AArch64 both killed 14 mutants with no survivors. Initial length mutant expected exit 4 but SIZE_MAX triggered exit 3 first. Corrected the expected exit and tested the opposite inequality independently. Eight raw and three ASL negative checks plus 24 mux changes rejected privately. Public and private logs agree after the private summary line. The pinned ELF and COFF digests are in [the checker](../../tools/nfc.py). No WDK compile, link, Windows execution or physical tests. Keep the existing 68-row ledger unchanged.

Next evidence required includes a lawful version-bound installed namespace and method ownership contract, precise NFC controller identity and signed endpoint binding, independently verified GIO0 pin translation and IRQ semantics, and authorized NCI and secure-element policies. Keep this audit offline.
