# A06 | GPIO bank ordering and the audio wake interrupt

**Preserve repeated interrupt resources.** The shared Venus/Haydn reference GIO0 resource template has 13 interrupt descriptors and only ten distinct interrupt numbers. Under Microsoft's documented GpioClx convention a shared interrupt appears once per connected bank. Removing repetitions loses bank positions.

## Conditional analysis

The [checker](../../contracts/banks/replay.py) compares the pinned raw 131-byte template at DSDT offset 60297 with the iASL disassembly. It checks the fixed memory descriptor, ordered extended interrupts, their flags and the end tag. The first four entries each name shared level interrupt 240. The remaining numbers in order are 764, 552, 273, 274, 301, 409, 732, 679 and 685. No AML methods are executed.

Assume all 13 slots describe banks in order, standard GpioClx partitioning applies and the controller must cover all [63 reference occurrences](gpio-domain.md), including pin 640. The largest reference requires at least 641 positions. Ten banks could contain at most 640 positions, indexed 0 through 639. Deduplicating the list therefore rules out every layout under these assumptions.

With 13 banks, the first 12 have equal width and the last contains one through that width. The width is at most 64. Enumerating widths and final bank lengths gives the same 767 layouts as independently checking total counts from 641 through 832 by ceiling division. The [audio ActiveBoth pin](audio-wake.md) still has two possible resource positions.

| Conditional width | Zero-based bank of pin 320 | Reference interrupt | Layout count |
| --- | ---: | ---: | ---: |
| 50–53 | 6 | 273 | 118 |
| 54–64 | 5 | 552 | 649 |

These counts are mathematical possibilities without probabilities. Neither route can be selected from this evidence. The shared DSDT may differ from installed resources, some descriptions may be inactive and vendor-specific handling may change the applicable model. Obtain the authorized Windows GPIO driver's actual CLIENT_QueryControllerBasicInformation values for TotalPins and NumberOfPinsPerBank, installed ordered resources and the pin translation contract before considering a binding. A bank index alone cannot identify a TLMM line or demonstrate wake behavior.

## Sources and replay

Microsoft [GPIO namespace rules](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/general-purpose-i-o--gpio-.md) and [bank partitioning](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/gpio/partitioning-a-gpio-controller-into-banks-of-pins.md), [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE). This analysis summarizes both documents. Use their unchanged text by basename in DOCS. The checker verifies Git blobs 6f9bcbf4e1ae750864d988cef04f46879d41fbeb and e3f55e330be64fb573629da02b83ed48efa96f4c respectively. No vendor files are included.

Use the [trusted Linux environment](arm64-layout.md) and run `python3 -B -m contracts.banks.replay`. Append `--private SAMPLES DOCS` for the [pinned venus-dsdt.aml](ufs-storage.md) and iASL 20250404 comparison. The private mode adds one JSON line. All 265 changed templates were rejected, covering every strict prefix, a one-bit change at each byte, an appended byte, removal of three repeated descriptors and a swap of two distinct descriptors.

The standalone C helper takes total positions, bank width, ordered slot count, highest required pin and a separate query pin. It returns a zero-based bank or -1 for inconsistent bounds. The **64-bank cap** is a local test limit. The documented 64-pin cap applies per bank. Neither count is a proposed hardware setting.

The test-only link initially lacked venus_bank_index. A separate bank walk checked 7,571,200 valid pin lookups across 27,040 layouts with 1–13 banks. Additional cases test invalid counts, partial tails, extreme values, the local cap and the two possible audio indices. All 11 mutants were caught on sanitized Linux x64 and QEMU AArch64 user mode. Restored originals passed. The freestanding Windows ARM64 COFF object defines one external helper and has no undefined symbols. No driver linking, Windows execution, hardware access or acceptance change occurred.

| Input or output | SHA-256 |
| --- | --- |
| banks.c | fc9cc47ca7be4253ce95ff95b8e1204aea3fac863117f7adc876535c608ed7ce |
| matrix.c | 25cc48383a7776b12e68953b7d9e06693f6c992fab20423b3ef7a0670964237e |
| replay.py | d57f0fe7be1da2caf8dea89740e5e2885ccb839ab902552b2b63ae61a4e26d00 |
| Public stdout | da6cf66569fe8a816a57084f82a1d443d5c11ebb6cb2a15595d1116f504ffd0d |
| Private stdout | 01eeaad832471e66688590391085c786afc74cfd8907160754d8c05400bc447c |
| Linux ARM64 ELF | bdab437396df58c45aa552d38158dc4cc2ef7f681212d36138a6714ae0abc285 |
| ARM64 COFF | 3c14a37c65f89706f8b1ddd90124195d13f682933010a38f88c9bd9c33baa99b |
