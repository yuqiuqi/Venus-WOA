# A06 | GPIO controller numbering

**Keep direct pin translation blocked.** Among 63 GIO0 references in the shared Venus/Haydn DSDT, 33 have pin numbers outside the 204-line Linux GPIO domain. The other 30 still lack a verified Windows mapping. Counts refer to occurrences, including duplicates and declarations whose runtime selection is unknown.

| Reference evidence | Count | Constraint |
| --- | ---: | --- |
| GpioIo pin 255 | 27 | Each has vendor byte 1. Resource source indices 0, 1, 2 and 3 occur 23, 1, 1 and 2 times. |
| GpioInt pins 320, 384, 448, 512, 576 and 640 | 6 | One occurrence each, index zero and no vendor bytes. |
| Pins below 204 | 30 | Three have vendor byte 1, on pins 38, 94 and 97. No occurrence uses lines 52–59 or 203. |

The repeated 255 does not identify a physical line or establish a sentinel convention. The interrupt spacing does not establish a bank stride. Preserve the full 16-bit number, source index and vendor data. A future binding needs an authorized QCOM1A0C numbering and interrupt contract, the installed tables and confirmation of the active resources and pin ownership for the exact board revision.

## Independent inputs

The [private replay](../../contracts/gpio/replay.py) checks the pinned reference AML and the [four device trees](platform-profile.md). All four identify qcom,lahaina-pinctrl at /soc/pinctrl@f000000 with a 16 MiB window at 0x0F000000, GPIO controller marker, two GPIO cells and interrupt cells (0, 208, 4). GIO0 lists QCOM1A0C and a 3 MiB window at 0x0F100000. A contained window cannot resolve the pin namespace.

Use these unmodified texts from [MiCode 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69) in SOURCES by basename. The replay checks Git blob IDs and ordered source markers. No upstream code or firmware is bundled.

| Path | Git blob | Evidence |
| --- | --- | --- |
| drivers/pinctrl/qcom/pinctrl-lahaina.c | ca7b3e63c14532014977068913cb2765218f311d | Lines 1934–1990 select the special UFS reset group at 203, reserve 52–59 and declare 204 GPIOs. GPL-2.0-only |
| drivers/pinctrl/qcom/pinctrl-msm.c | 788e3781a93667ec4704502c6e80e19f52329003 | Lines 612–631 and 1084–1112 apply the reserved mask. GPL-2.0-only |
| drivers/acpi/acpica/amlresrc.h | 7c3bd4ab60fce749bd0f86441e24cb421fd2bf54 | Lines 274–292 describe GPIO fields and payload order. BSD-3-Clause OR GPL-2.0 |

The Python check compares the ordered connection type, source index, single pin and presence of a one-byte vendor field between fixed-layout raw matches and ACPICA iASL 20250404 disassembly. It separately checks vendor byte values on the raw side. The scanner applies only to this hash-verified DSDT. It never evaluates AML methods. For each of 63 matches it flips one bit at each of offsets 0–6 and 14–34 separately and truncates before the source terminator. It also zeroes each of the 30 vendor bytes separately. All 1,857 changes failed the layout or tuple comparison. Only the original is disassembled.

## Synthetic comparison

The independent C helper accepts one bounded descriptor with the fixed GIO0 path. A negative result rejects the selected layout. Low two bits classify the pin as ordinary numeric range (0), reserved (1), special reset (2) or outside (3). Upper bits distinguish interrupt (0), I/O (1) and I/O with vendor byte 1 (2 plus source index 0–3). Both forms without vendor data require source index zero. Bytes 7–13 are intentionally ignored. No electrical properties, signal configuration, interrupt routing or runtime validity are inferred.

Use the [trusted Linux x64 environment](arm64-layout.md). Run `python3 -B -m contracts.gpio.replay`. Append `--private SAMPLES MERGED SOURCES` using the [sample preparation](platform-profile.md) and sources above for one additional JSON line before the synthetic tests. This standalone experiment leaves the [26-helper snapshot](suite.md) unchanged.

The first test link failed on missing venus_gpio_domain. An initial replay failed on a missing architecture-check import. After correcting it, the six profiles covered all 65,536 pin numbers each, plus invalid lengths, structural mutations, cross-field contradictions and ignored fields. All 15 disposable mutants returned the expected failures on sanitized Linux x64 and QEMU AArch64 Linux user mode. Restored originals passed. The Windows-target freestanding object defines only venus_gpio_domain externally and has no undefined symbols. No WDK link, Windows execution or physical testing occurred.

| SHA-256 input or result | Digest |
| --- | --- |
| gpio.c | 13843859dba2644dda2e4d8a9e8b7d28ec5ee48ddf2201d6acdec9dfc12dd5d6 |
| matrix.c | fec49ba28b73d0b3c0b3bb4a5d218833af8b891e78523ac0670fe80c73173344 |
| replay.py | 923284dc8d7a15abcfed58c12beaec88c0b92a37af5f617585dc95b80d9faac8 |
| Public stdout | d6d9d47c17a82b0de26934a01289af57fa9be541da1a906c0a660dbb935a21c5 |
| Private stdout | 7134fe7ca8baaa67e60de1922aff98502646164bd9dbff9868b845181980329f |
| Linux AArch64 ELF | 721150d12badf6581d2888fe509d78417b5f96926620463ed96a0abc7a2d05a9 |
| ARM64 COFF | d646a1989f73dd53fb76042a5b83f34f3530fc5aa3e0cc4721a3d9ab65654152 |
