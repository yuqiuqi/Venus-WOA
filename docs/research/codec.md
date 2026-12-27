# V08 | Screen video requests against five Lahaina table fields

A 1920 × 1080 frame occupies 8,160 padded blocks. At 31 whole frames per second it exceeds the MPEG-2 decode rate. At 60 it fits the VP9 decode projection. A generic 7680 × 4320 request for HEVC decode stays inside the selected fields at 60 but exceeds throughput at 61. **None of these results establishes playback or recording support.**

## Evidence and assumptions

The [video resource comparison](video.md) identifies qcom,lahaina-vidc. The separate [Xiaomi kernel source snapshot](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/video/msm/vidc) provides a candidate table. All three files declare GPL-2.0-only. The repository contains original arithmetic, tests and factual limits only. No kernel code is built or distributed here.

* msm_vidc_platform.c lines 91–123, 314–369, 1507–1528 and 1605–1606 define masks, six default pairs and the matching platform data. The DDR branch around 1707 concerns UBWC configuration. This check assumes no particular DDR type.
* msm_vidc_common.c lines 3038–3043 and 1008–1057 initialize pairs and iterate resource entries in order. Each match assigns the indexed fields. With these tables as inputs, later MPEG-2 and VP9 decoder entries replace the general limits. The presence of generic encoder masks alone cannot add either codec to the encoder list.
* msm_vidc_internal.h lines 70–74 give the 16-pixel alignment and frame-rate arithmetic. For this screen use ordinary nonsecure video, equal input and output dimensions, positive whole fps and the supplied dimensions for both side tests. Only the block counts use padding.

| Local direction and codec IDs | Each side | Blocks/frame | Blocks/second | fps |
| --- | --- | --- | --- | --- |
| 0 decode, 0 H.264 or 1 HEVC | 96–8192 | 36–138240 | 36–7833600 | 1–960 |
| 0 decode, 2 VP9 | 96–4096 | 36–36864 | 36–2211840 | 1–60 |
| 0 decode, 3 MPEG-2 | 96–1920 | 36–8160 | 36–244800 | 1–30 |
| 1 encode, 0 H.264 or 1 HEVC | 128–8192 | 64–138240 | 64–7833600 | 1–960 |

The [helper](../../contracts/codec/codec.c) returns −1 for unknown pairs, −2 for side or rate errors, −3 for frame overflow, −4 for throughput overflow and zero inside the projection. The dimension minima imply the block minima. After the frame check the largest product is bounded by 138240 × 960. For MPEG-2 and VP9 the throughput ceiling follows from the other two maxima.

This is deliberately narrower than session validation. Pixel format, odd sizes, scaling, secure sessions, actual firmware limits, profiles, levels, bitrate, concurrency, power and installed resources remain outside the model. See msm_vidc_common.c around 6060–6185 for additional session checks. Windows binding still needs verified firmware and buffer contracts, installed DMA and clock resources and a compatible signed media stack.

## Replay

Run `python3 -B -m contracts.codec.replay` from the root. Append `--private /path/to/vidc` for a trusted directory with the three exact files above. The [replay](../../contracts/codec/replay.py) verifies Git blob IDs and extracts 19 rows from the pinned platform syntax, compares all six projections and injects three limit changes. The call path and arithmetic source are manually traced.

The initial test build lacked the generated oracle header. After generation the replay failed on the absent helper. With both supplied, the matrix compares 340,704 synthetic combinations per intact run against a padded-pixel division oracle. Both GCC 14.2.0 Linux x64 with undefined behavior, bounds and object-size checks and Clang/LLD 19.1.7 Linux AArch64 under QEMU user 10.0.13 detected 16 of 16 disposable comparison and rounding mutants. Each mutant stops at its first mismatch. The original rerun passes and reproduces the guest digest.

| SHA-256 input or output | Digest |
| --- | --- |
| codec.c | `c788ed2bc1eea36fbbfbdabd33f0d194f5efffef3a42d77a7095211b55d11fd7` |
| Linux ARM64 test ELF | `2d8c3e50a8f9b81005dd482fbd3c8966eb5cabc0ce03060ecb3ca4d3d74b4aa6` |
| Windows ARM64 freestanding COFF | `f4287b809451b7568a0506ff9acf263a54cd8dae3c87ecd4c5f9181c063f881b` |

The COFF check requires machine AA64, one defined external venus_codec_screen and no undefined symbols. No WDK link, Windows execution, hardware model or physical validation occurred.
