# V08 | Separate HFI completion from codec agreement

An initialization callback can fire without confirming a usable codec list. The [passive comparator](../../contracts/hfi/hfi.c) asks a narrower question. Does one synthetic Host Firmware Interface response describe exactly the six [Lahaina defaults](codec.md)? It never reads a queue, communicates with firmware or grants permission to start a session.

## Two public implementations

* [Xiaomi kernel snapshot](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/video/msm/vidc), vidc_hfi_helper.h lines 12–32, 72–76, 209–228, 814–817 and 987–993. The initialization response structure includes one trailing 32-bit property word, giving a 20-byte minimum in hfi_response_handler.c lines 440–468. Dispatch at 1156–1173 selects this handler. It records mapped status without interpreting the property list there. Even the nonzero session same-state code 0x01001002 maps to no error in the shared mapper (vidc_hfi.h lines 46–47 and hfi_response_handler.c lines 16–20). This does not imply that firmware sends that code during system initialization. The callback in msm_vidc_common.c lines 1062–1082 signals completion after command, response and core checks.
* [Linux v6.12 Qualcomm Venus media driver](https://github.com/torvalds/linux/tree/adc218676eef25575469234709c2d87185ca223a/drivers/media/platform/qcom/venus), hfi_msgs.h lines 10 and 62–67 and hfi_helper.h lines 237–249, 444, 1034–1037 and 1288–1291. Here the fixed prefix is 16 bytes with a flexible tail. hfi_msgs.c lines 220–248 and 660–664 retain raw errors and require a positive property count and payload on the zero-error path. hfi_parser.c lines 246–309 can select platform capabilities before the property loop. Only its fallback path reads the supported-codec pair via lines 189–201, with further version-specific adjustments. Linux provides a separate layout reference. The driver name alone says nothing about Xiaomi board support.

The two sources agree on the numeric IDs and the selected bits. Decoder-first payload order comes from Linux. The Xiaomi handler above does not establish that order. Both trees are used as factual references only. The seven [pinned files](../../contracts/hfi/replay.py) declare GPL-2.0-only or the earlier GPL-2.0 identifier in hfi_parser.c. The common callback is pinned in the [codec replay](../../contracts/codec/replay.py). No upstream implementation or firmware is included.

## Synthetic policy

Use one complete little-endian byte span. A caller must provide readable storage for the stated length. The comparator checks these conditions in order.

| First mismatch | Return |
| --- | --- |
| Null or actual length other than 28 | −1 |
| Declared length other than 28 or message other than 0x20001 | −2 |
| Any nonzero raw error | −3 |
| Count other than one or property other than 0x1009 | −4 |
| Bits outside the selected direction-specific sets | −5 |
| Missing decoder bits from 0x6012 | −6 |
| Missing encoder bits from 0x2002 | −7 |
| All seven words agree | 0 |

The fixture uses H.264 and HEVC in both directions with MPEG-2 and VP9 for decode only. The equalities are local comparison rules. A larger response, another byte order, additional codec or smaller set can be legitimate elsewhere. Neither these fixtures nor matching numbers prove firmware identity, installed transport, capability negotiation, buffer ownership, DMA safety, Windows binding or functional video. A versioned board-specific contract and authorized independent traces remain necessary.

## Replay

Run `python3 -B -m contracts.hfi.replay`. Append `--private /path/to/hfi` for a trusted directory containing the seven exact basenames in PINS. The optional check verifies Git identities, extracts the eight selected codec constants across both headers and checks the two Linux IDs. The remaining control flow and derived Xiaomi IDs were traced manually.

The first replay verified the inputs then stopped on the absent helper. After implementation, Linux x64 GCC 14.2.0 with undefined behavior, bounds and object-size checks and QEMU user 10.0.13 with Clang/LLD 19.1.7 AArch64 agreed with the Python set oracle. The matrix checks 224 bit flips, four error-precedence cases and 256 mask pairs plus null, length and offset tests. Both targets killed 12 of 12 disposable mutants. Restoring the original reproduced the ELF digest. The freestanding Windows ARM64 COFF has one external definition venus_hfi_compare and no undefined symbols. No WDK link, Windows execution or physical testing occurred.

| File | SHA-256 |
| --- | --- |
| hfi.c | `d91aea2de0225d6922077de996e3852ceddd2f25adab82078842cca003136613` |
| Linux ARM64 test ELF | `d041ddf5dc2bb2866bb15f5405800e3867fdd90d3397fc0da0c3f01beac6872b` |
| Windows ARM64 COFF | `e0124ee63613b3177defef8d360807f549765d9a039b40570fee48be50aa04c4` |
