# Linked panel | Full-frame DSC timing audit

**Do not identify the refresh rate by child index.** The [touch-linked panel](touch-panel.md) has the same two named timing profiles in all four pinned trees. The Aloha Android DTB serializes timing@0 before timing@1. The three stock-derived Lahaina trees with Venus overlay 27 serialize timing@1 first. These are offline overlay products. Neither their traversal order nor the active boot configuration has been verified on firmware.

The [private comparison](../../tools/panel.py) verifies the [input hashes](../../tools/ufs.py) for the Android reference and the [three derived hashes](../../tools/boot.py) for m0 through m2. It follows the SPI touch panel reference and checks selected properties of qcom,mdss_dsi_k2_38_08_0a_dsc_cmd by name. It records child order separately. The checks cover command mode, four enabled lanes with identity map and no C-PHY flag, 30 panel bits per pixel, topology 2/2/1 at index zero and DSC with 10 bits per component and **8 compressed bits per pixel**. Each 1440 × 3200 frame has two 720 × 50 slices across and 64 slice rows. With two slices per packet the full-width calculation gives one 1440-byte payload per active line.

| Child | Hz | Frame µs truncated | Payload alone per lane (bit/s) | Estimated minimum (Hz) | Declared clock (Hz) | Estimate (µs) |
|---|---:|---:|---:|---:|---:|---:|
| timing@0 | 120 | 8333 | 1105920000 | 1116672000 | 1360000000 | 6842 |
| timing@1 | 60 | 16666 | 552960000 | 558336000 | 1360000000 | 6842 |

## Source trail

MiCode/Xiaomi_Kernel_OpenSource at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69, under techpack/display/msm. These files carry GPL-2.0-only notices or an explicit GPL version 2 grant. Only observations and original arithmetic tests are included. See [rights policy](../../THIRD_PARTY.md).

- [dsi_parser.h lines 158–161](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_parser.h#L158-L161) and [dsi_panel.c lines 4068–4082](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L4068-L4082) show child traversal and selection by counter. [dsi_display.c lines 6800–6824](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L6800-L6824) takes a command-mode path to the transfer estimate. This explains why a positional join is risky.
- [Panel clock](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L790-L799), [lane count](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L968-L991), [DSC fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L2601-L2696), [fixed-point conversion](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/msm_drv.h#L638) and [packet arithmetic](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde_dsc_helper.c#L360-L380) distinguish the three bit depths and grouping.
- [Estimate](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L3908-L3957) and [nonzero clock branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L3979-L4007) use a **56-bit term per slice** even though the nearby comment accounts for only five bytes. This models the numeric expression. It establishes no actual wire overhead. The line estimate is (720 × 8 + 56) × 2 / 4 = 2908 bits per lane. Multiply by height and refresh, then scale the truncated frame duration by minimum over declared clock and truncate again. Doubling refresh doubles minimum and halves the truncated duration here. MDP overrides and [dynamic clocks](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L6688-L6717) are outside scope.

## Reproduction and reverse review

Use the [reverse-review environment](../reverse-review.md#run) and optional trusted [storage inputs](ufs-storage.md). Run from the project root.

~~~sh
set -eu
python3 -B -m tools.reverse_review
python3 -B -m tools.panel
python3 -B -m tools.panel --private SAMPLES MERGED
~~~

The [C helper](../../tools/panel.c) accepts nine host-order words. Its local arithmetic domain requires positive 16-bit dimensions, whole slices and complete groups of one or two, eight compressed bits, one, two or four lanes, 1–240 Hz, sufficient nonzero 32-bit clock and a positive whole-microsecond result. These limits bound synthetic tests only. The private gate separately requires the exact listed profiles. No binary panel commands enter tests.

Python counts frame bytes by packet group with seven extra bytes per slice and compares aggregate demand to capacity. C counts line bits per lane. [Tests](../../tests/panel_matrix.c) compare 784 generated rows (762 distinct, 652 rejected including repeats), every single-bit flip of both anchors, capacity ±1 and extreme dimensions. They also check null, short and oversized counts. Each of 14 disposable mutants failed with the required exit code on Linux x64 GCC 14.2 with undefined behavior, strict bounds and object-size checks and QEMU user 10.0.13 Linux AArch64. For example, replacing 56 with 40 fails the anchor (exit 4). Rejecting equality fails the exact-capacity case (exit 4). The restored suite passed again and reproduced the guest digest. Review of the first 779 rows exposed redundant rejection paths. With the width or height limit removed independently, the old native matrix still passed because invalid dimensions also violated geometry or capacity. The additional rows pair 65535 and 65536 with unit slices and a unit opposite dimension, plus a divisible three-slice packet with group three. The two guard deletions and the group extension now each fail with exit 3 on both architectures. All 12 profile changes per tree were rejected. Two private runs matched byte for byte and the public run reproduced the common output. The existing reverse-review log matched the previous baseline.

| SHA-256 subject | Digest |
|---|---|
| C source | 1ef29ff01595ffec79bc98a497ad9c701fbcd148e52ba3e32f7b45f3b34b5542 |
| Generated matrix | 150f9b45cc0c6a1f1604db7cfd26942bb99dcaacf05db313ca4c882472540f92 |
| Linux ARM64 ELF | a9b4a94fdd1891a163c705de905eec36486af5f508dc874e160013e689d678fb |
| Clang 19.1.7 Windows ARM64 COFF | ba595e66ebef4273dbcf8fa4fde4ca11641621b06155e23f9a6bedfd1b03a8a8 |
| Public stdout | d328ac52094d1df913928d28c2f3fd56baa39edbc3ab5c208c874b27f8eb7eab |
| Private stdout | b00eeb9073f4a34608767ec891bcc5ade1d277fd0a77b9c7686d3ef9efb8e3f8 |

The freestanding COFF has machine 0xAA64 and only venus_panel_us externally visible. [WDK and host gates](preview3.md) remain open. Native binding requires verified installed panel identity, boot mode selection, DSI host and PHY ownership, clock and power dependencies, synchronization, DSC configuration and a signed display stack for a fixed Windows build. No scanout, mode switch, partial update, touch transport, driver build or physical acceptance is established.
