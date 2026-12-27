# U04 | Digital USB audio timing evidence

**The Xiaomi service interval check alone overstates the full-speed candidates.** It accepts a 2,000 microsecond full-speed request, but the inspected endpoint parser assigns exponent zero at full speed. The subsequent format comparison therefore cannot match exponent one through this path. The common full-speed timing in this model is 1,000 microseconds.

## Independent evidence

The four pinned trees declare the primary OTG core's high-speed ceiling and a separate USB audio QMI node. Its audio stream ID is 15. Its IOMMU arguments are (0x180f, 0) on the apps SMMU, with qcom,iommu-dma set to the string disabled. That property is distinct from node status. The [source](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/usb/usb_audio_qmi_svc.c#L655-L684) uses the audio interrupt property (2) as an xHCI interrupter number. Never substitute a controller GSI for this field. No mapping between these identifiers or operational offload is established. The [USB role and IORT conflicts](usb-roles.md) remain open.

MiCode venus-r-oss at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 supplies four primary references.

- [USB audio QMI](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/usb/usb_audio_qmi_svc.c#L1051-L1075), GPL-2.0-only, tests exact powers of two in units of 1,000 or 125 microseconds. The [caller](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/usb/usb_audio_qmi_svc.c#L1163-L1204) uses the exponent when the service interval field is marked valid.
- [Stream parsing](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/usb/stream.c#L691), [endpoint conversion](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/usb/helper.c#L120-L136) and [format selection](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/usb/pcm.c#L146-L173) are GPL-2.0-or-later. On this path, high speed uses the endpoint interval minus one. Full speed uses zero. [Selection](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/usb/pcm.c#L690-L700) still requires format, channel and sample-rate agreement. The audit does not test those fields.

Microsoft's [isochronous guide](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/usbcon/transfer-data-to-isochronous-endpoints.md#L55-L77) and [example](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/usbcon/transfer-data-to-isochronous-endpoints.md#L270-L355) at c779498a4d68206f49527dabb499ebb5b8e429f2 are independent references. The [text license](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE) is CC BY 4.0 and the [code license](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE-CODE) is MIT. This report summarizes the timing facts and documents discrepancies. All implementation and fixtures here are original. No upstream code or binary is bundled.

| Speed | Windows pipe interval | Period in microseconds | Positive packet counts in this comparison |
| --- | ---: | ---: | --- |
| Full | 1 | 1000 | 1 through 255 |
| High | 1 | 125 | Multiples of 8 through 1024 |
| High | 2 | 250 | Multiples of 4 through 1024 |
| High | 3 | 500 | Multiples of 2 through 1024 |
| High | 4 | 1000 | 1 through 1024 |

The second guide table labels 1 through 4 as polling periods even though the preceding table gives 1, 2, 4 and 8 microframes. We interpret the second table's keys as interval indices, consistent with a millisecond divided by the service period and the example's case descriptions. The example misspells the case 3 variable. Its comment says 1021 while prose and the defined maximum agree on 1024. We use 1024 and test a 1021 mutant. No conclusions about undocumented intervals or build-specific behavior follow.

## Passive contract

`venus_iso_evidence(high, raw, us, pipe, packets)` compares independently supplied observations. The speed selector is 0 for full and 1 for high. Raw endpoint and Windows pipe interval are each restricted to 1 through 16. Other values return -1. The remaining inputs are an explicitly present unsigned service period in microseconds and an unsigned packet count. Zero packets are excluded by this nonempty comparison. Result bits are cumulative.

| Bit | Evidence |
| --- | --- |
| 0 | The period is representable by the QMI conversion |
| 1 | Its exponent matches the inspected endpoint parser |
| 2 | The Windows pipe interval and period appear together in the table |
| 3 | Bit 2 is set and the packet count fits the corresponding row |

A full result of 15 describes timing agreement only. For example a full-speed raw interval of 2 can agree with pipe interval 1 at 1,000 microseconds because the source normalizes the full-speed case. At high speed, interval 5 and 2,000 microseconds yield 3 when both interval inputs are 5. That result leaves Windows evidence unknown. No requests are built, and no real endpoints, buffers or clocks are accessed.

## Reproduction and failures

Use the [trusted Linux x64 environment](accessory.md) and run `python3 -B -m audits.iso.replay`. For optional evidence append `--private SAMPLES MERGED SOURCES` with the same sample directories as the analog audit. Place the four linked MiCode files, Microsoft's transfer-data-to-isochronous-endpoints.md, LICENSE and LICENSE-CODE in SOURCES under their original basenames. The [replay](../../audits/iso/replay.py) verifies seven Git blob identities. Source interpretation is manual. Six in-memory faults per tree check availability, speed, DMA property, stream, interrupter and IOMMU arguments.

The initial matrix failed to link without the predicate. A mutation deleting the divisibility guard exposed a zero divisor in the altered copy. We rejected that run and derived packet grouping from the bounded pipe interval instead. Both targets then rejected all 14 mutations at the intended assertions. Restoration reproduced the guest executable.

Sanitized Linux x64 and QEMU user AArch64 each exercised 26,112 timing boundary combinations, 8,192 deterministic samples, invalid fields and five packet count sweeps from 0 through 1025 plus the unsigned maximum. A table-based oracle counts 255 full-speed and 1,920 high-speed matches across those five sweeps with raw equal to pipe. Counts do not represent hardware features. The freestanding Windows-target object has one external definition and no unresolved symbols. There was no WDK build, Windows execution or physical test.

| Item | SHA-256 |
| --- | --- |
| Predicate | ae7c1fb25d81c00784ec96f5b3db1189270af959433cbf4507f4f94c627078e4 |
| Matrix | ad897c215f4179684c08218b762ae9b4d0137e6d67813514679ce0f71964cafd |
| Linux ARM64 ELF | 81a14e0ad5acd2760fb046d3b7ed4d4e5b81c48429b64e9c9a1d137ce3a85f3e |
| Windows-target ARM64 COFF | 5c9d94d6e224073f8a0a3ffd7d3650a2889c315c4e8aa9235ebb0a69818d5cbe |
| Public stdout | 6281adc3059fcda334ecedfcf8a49233dea8bb1f70b5fdd2831970729b59302e |
