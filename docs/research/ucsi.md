# U04 and U03 | Connector partner notifications

**A connection change alone does not trigger this partner notifier.** Under the pinned Linux code a pending connector-status request can survive such a read. A later partner change can reach the notification path, while a repeated audio event can still be filtered by the switch. A pending bit alone cannot establish freshness or correlate a response to a connector.

## Source boundary

The [analog switch audit](accessory.md) identifies the notifier dependency. All four pinned trees contain reciprocal endpoint references between the PMIC GLINK UCSI node and the primary USB controller at 0x0A600000. This agrees with the qcom,ucsi-glink compatible in the source. It does not identify the installed firmware or imply the [Windows UCSI path](usb-roles.md) uses the Linux callback or layout.

These ten MiCode references at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 are read as evidence only. No vendor code or build fragments are included. The [replay](../../audits/ucsi/replay.py) pins all ten Git blobs. Source interpretation is manual.

- [ucsi.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/typec/ucsi/ucsi.h#L210-L255) defines the packed nine-byte connector status. [ucsi_glink.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/typec/ucsi/ucsi_glink.c#L248-L466) bounds the 48-byte window, tracks a request, filters on offset, size and partner change, and schedules work. The [notifier header](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/usb/ucsi_glink.h#L11-L38) exposes accessory, USB and alternate-mode fields. Disabled support returns a registration error. The [FSA consumer](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/fsa4480-i2c.c#L104-L136) filters duplicates and ignores debug accessories.
- [GLINK dependencies](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/typec/ucsi/Kconfig#L50-L57) and [switch dependencies](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/Kconfig#L852-L858) constrain selection. The [GKI fragment](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/lahaina_GKI.config#L42-L73) requests modules for UCSI and PMIC GLINK. The [QGKI fragment](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/lahaina_QGKI.config#L109-L110) requests built-in audio and switch support. The [generator](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/scripts/gki/generate_defconfig.sh#L59-L88) uses a [module-to-built-in conversion](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/scripts/gki/fragment_allyesconfig.sh#L22) for the QGKI path. These fragments cannot establish the actual resolved configuration.
- ucsi.h and the UCSI Kconfig identify GPL-2.0. The GLINK header and source, the FSA source, SoC Kconfig and two scripts identify GPL-2.0-only. The two config fragments are reference-only with no file-level license assumed. Neither script is executed.

## Passive classifier

venus_ucsi_classify takes a readable little-endian status buffer, byte count, original window offset, observed request-pending flag and observed prior audio flag. Both flags must be zero or one. Prior mode is restricted to none or audio. Assume serialized successful reads, registered consumers and complete delivery when interpreting downstream eligibility. No request is issued or stored. No work is scheduled. Pending state and actual callback history must be supplied independently.

Null, wrong size, an offset above 39 or a nonbinary input flag returns -1. Otherwise the result is zero unless pending is set, offset is 16 and change bit 11 is present. The source clears the request flag inside that branch. A zero result does not consume it here. For an eligible record, the local result bits are additive.

| Bit | Meaning |
| --- | --- |
| 0 | Audio accessory |
| 1 | Debug accessory |
| 2 | Partner type 1 through 4 or explicit USB flag |
| 3 | Explicit alternate-mode flag |
| 4 | Source reaches the notification scheduling branch |
| 5 | FSA mode would change if delivered to the modeled consumer |
| 6 | Type 0 or 7 takes the source default. Treat the record as unclassified even if bit 5 is set |

The classifier projects only the fields used by these branches. It ignores other flags and the last five bytes. It may describe contradictory inputs including audio without a connected bit. No output validates a packet, proves attachment or authorizes action. Request correlation, worker cancellation, concurrency, connector identity, electrical switching and charging are out of scope.

## Replay and failures

Run `python3 -B -m audits.ucsi.replay` in the [trusted Linux setup](accessory.md). For pinned local evidence append `--private SAMPLES MERGED SOURCES`. Use the same tree inputs as the analog switch audit. In SOURCES use original basenames for the four C/header inputs and replace each slash in the repository-relative paths of the six configuration and script inputs with an underscore. No downloads occur. Sixteen in-memory tree faults test disabled GLINK, wrong UCSI identity and both endpoint self-loops.

The first matrix lacked the implementation. The initial classifier then returned zero for out-of-window offsets, failing the expanded offset gate at exit 3. Adding the nine-byte window bound fixed the reproducer. Sanitized Linux x64 and QEMU user AArch64 each checked every 16-bit change word with fixed audio flags, every 16-bit flags word with both prior modes and fixed partner change, offsets 0 through 255 under both pending values, offset 272, size boundaries, tail variation and a sequence of independently supplied snapshots. The oracle uses a class table and integer division. All 15 disposable mutations failed at their intended assertions. The restored guest hash matched.

The separate Windows-target object has one external definition and no unresolved symbols. No WDK link, native Windows test or physical acceptance occurred. This audit remains outside the [18-object snapshot](current.md).

| Item | SHA-256 |
| --- | --- |
| Classifier | 52fe5f95c2e71a1708408167051db62dd7459379edf93349b5bfa25b414f7eff |
| Matrix | a8326edc6f0a1d444556f07a50d57a703ed23b9b6d9430084dffbd1cef2c534d |
| Linux ARM64 ELF | daf9b1ad51dea91ccec24987a4102af56f07fb4fde6b57c0ed29959b5d5f9a41 |
| Windows-target ARM64 COFF | a4aad41c0c6922d6750969f0ff474fabbccd1f6a827a32c8d79b19b4a598f673 |
| Public stdout | 459a137ad290f9113e3bb46c4908a899ae26cae2ecfa0ac3b787a2ae47c3d63e |
