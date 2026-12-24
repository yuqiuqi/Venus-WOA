# U01–U03 | USB child interrupt templates

**Decision.** The two-entry UFN lists agree numerically with the first two slots of their corresponding USB lists. The secondary controller's five-entry USB list still disagrees with DT at slot 2 (zero-based). The secondary path remains disabled. No routing fix or wake support follows from these data.

## Results

The [earlier role audit](usb-roles.md) compared five-entry lists as sets of number and trigger pairs. The new check preserves ordering, distinguishes children and checks sharing and wake bits independently against iASL. All four device trees agree on the selected DT numbers and triggers.

| Child | _ADR | First descriptor offset in pinned DSDT | ACPI GSIs | DT comparison | Mismatch mask |
|---|---:|---|---|---|---|
| USB0 | 0 | 0x13ecf | 165, 162, 529, 527, 526 | Same | 0 |
| UFN0 | 1 | 0x140a2 | 165, 162 | Same first two | 0 |
| USB1 | 0 | 0x142ac | 170, 167, 563, 525, 524 | 170, 167, 528, 525, 524 | 4 |
| UFN1 | 1 | 0x144cc | 170, 167 | Same first two | 0 |

Each child declares _S0W = 3. Every descriptor is an active-high shared consumer. The first is level-triggered without a wake flag. The next level-triggered slots carry the wake flag. The last two slots in the five-entry lists are edge-triggered with the wake flag. Wake bits are declarations only. DT pairing is a comparison hypothesis by position using core, power event, SS, DM and DP. The UFN comparison uses just core and power. The OS assignment and actual wake behavior remain unknown.

For both wrappers the property order is DP, power event, SS, DM. PDC pins for DP, SS and DM are 14, 17, 15 on primary and 12, 16, 13 on secondary. The PDC range beginning at pin 0 has parent base 480. Pin 16 gives SPI 496 and GSI 528. The number 563 has a unique inverse in these PDC ranges at pin 81 (range start 70, parent base 520). Neither wrapper declares pin 81. Inversion does not prove a wire, caller or intended replacement. Require a board routing contract and installed resource evidence before inferring an interrupt assignment.

## Pinned interpretation

These MiCode links point to the same Venus kernel revision. Only original code and numeric observations are included here.

- [ACPICA extended IRQ fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/acpi/acpica/rsirq.c#L157-L200), blob b0d970efa072229133ee31e8617ecea50687bb50. Flag positions 0 through 4 describe consumer, trigger, polarity, sharing and wake.
- [PDC translation](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/irqchip/qcom-pdc.c#L290-L355), blob 1666b7c1c090d5fe42cc1ffe7444eb28e01b24be, and [GIC SPI conversion](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/irqchip/irq-gic-v3.c#L1363), b3056dd1b3ae3c02bc1655b4a0b5a0938d2f9fe1. The checker expands each PDC range into individual entries and compares against the earlier arithmetic lookup.
- [Wrapper interrupt names and initial triggers](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/dwc3/dwc3-msm.c#L336-L359), blob b21b3bc254dacde01faee818e59c6f35f59b8387. The same source at lines 2689–2705 includes trigger changes. Static edges do not capture runtime policy.

## Verification

Use the [Linux tools](../reverse-review.md#run), ACPICA iASL 20250404 and the trusted input directories defined in [storage reproduction](storage-contract.md). The first two commands use only project sources. The last command needs private inputs and fails if a digest differs.

~~~sh
set -eu
python3 -B -m tools.reverse_review
python3 -B -m tools.usb_irq
python3 -B -m tools.usb_irq --private SAMPLES MERGED
~~~

The initial private comparison failed its buffer-header test because the first offsets pointed to GSI data five bytes into each descriptor. Correcting the offsets to the descriptor tags made the four fixed headers and templates agree with disassembly. The checker now flips a length, flag and GSI byte in separate disposable copies of each template and requires all twelve discrepancies to fail. No AML executes. The parser is limited to these pinned offsets and this disassembler layout.

The C helper takes readable spans with explicit lengths. It accepts only two or five nine-byte extended interrupt descriptors, one GSI apiece, the observed flags and a zero-checksum EndTag. The comparison profile restricts both lists to distinct GSIs 32 through 1019 within each list. Invalid input returns -1. Valid mismatches set one bit per position. A zero result establishes numeric agreement only.

Python rebuilds canonical records with struct packing and an independent flag calculation. Public cases include all bit flips of two synthetic templates, truncations, trailing data, duplicates, invalid counts, range boundaries and every positional mask. The 689 public cases (678 distinct input pairs, including repeated boundary tests) plus two null-pointer checks run on sanitized Linux x64 and QEMU Linux ARM64. The private run adds 16 child/tree comparisons for 705 rows total. Review of a0602cc found that the old null tests also had invalid lengths, and all unsupported counts had mismatched lengths. The matrix now requires an otherwise valid first row and tests correctly sized records with counts 0, 1, 3 and 4. The new first row includes GSI 1019, so the upper-bound mutation fails the mandatory valid-row precheck (5) before reaching the general agreement check (3). The harness initially expected 3 and stopped until the failure location was verified. Each architecture killed six mutations with specific failure codes. Returning success for either null pointer failed the pointer check (1). Accepting count 3 or ignoring wake failed invalid-input rejection (2). Shifting mask bits failed disagreement (4). Restored builds passed. Both suites repeated byte-for-byte on stdout.

| SHA-256 subject | Digest |
|---|---|
| C source | b6d3ac169e65d09ba3b39e22358502ee8095350d46ab2cce36f5396d69b1084f |
| Public stdout | a525e51fc095ccbae39b2b91c20a4047d75f59db28464383cf6285908328ba48 |
| Private stdout | fb18c77f3f78b85f68ba320bb3ea9fda31944fc93fab1525fa13591613ec2cf5 |
| Freestanding Windows ARM64 COFF | 5ad79da4171a8f630e7cadb6dff4ad65e7211edcaee9b90a2fa5edb970690b94 |

LLVM reports venus_usb_irq_diff defined and __security_cookie and __security_check_cookie unresolved in the object. Keep those protections intact. A supported Windows build and runtime must supply the references. There is no linked WDK driver, Windows execution or hardware test.
