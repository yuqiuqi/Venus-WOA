# C07 and V08 | Shared encoder capacity

**Two individually plausible video requests can exceed a shared limit.** The [detached comparison](../../platform_checks/capture/capture.c) first applies the [existing codec screen](codec.md) to each HEVC encoder request. It then compares their summed padded block counts against two additional source fields. The result describes a table projection only. No real encoder requests are made.

| Synthetic pair, width × height at whole fps | Blocks per frame, combined | Blocks per second, combined | Excess |
| --- | ---: | ---: | --- |
| 8192 × 4320 at 1 and 4096 × 2176 at 1 | 173056 | 173056 | Neither |
| 8192 × 4320 at 1 and 4097 × 2176 at 1 | 173192 | 173192 | Frame |
| Two 3840 × 2176 at 120 | 65280 | 7833600 | Neither |
| 3840 × 2176 at 120 and 3840 × 2176 at 121 | 65280 | 7866240 | Rate |
| Two 7680 × 4320 at 31 | 259200 | 8035200 | Both |

A negative result (−1) means at least one single-stream screen failed. Otherwise bit 0 indicates frame excess and bit 1 indicates rate excess. Zero only describes those comparisons. Either sum can equal the limit. Session state, scaling, images, memory, thermal permission, firmware policy and ISP throughput can independently affect actual behavior.

## Source contract

The [pinned Xiaomi video sources](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/video/msm/vidc) declare GPL-2.0-only. The replay uses facts and original code. It does not distribute or execute kernel files. The [four-tree video comparison](video.md) supplies the Lahaina compatible string. Its resource matches do not establish a Windows capture pipeline.

- msm_vidc_platform.c lines 799–835, 1507–1513 and 1605–1606 associate the common data with Lahaina. The [resource reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/video/msm/vidc/msm_vidc_res_parse.c#L700-L751), Git blob `1aa93ac5bb754a350d2c53decd31b181f52ffa31`, takes the first matching key. It assigns max_load from qcom,max-hw-load and max_mbpf from qcom,max-mbpf.
- msm_vidc_internal.h lines 70–74 align both dimensions to 16. msm_vidc_common.c lines 715–822 compute admission load from the larger input or output block count and the integer part of the frame rate with a lower bound of one. Admission ignores operating rate. Assume exactly two active realtime ordinary video encoders at OPEN_DONE, equal input and output dimensions within each stream, positive whole fps, no thumbnails, grids, images or other sessions.
- msm_vidc_common.c lines 5737–5778 and 5900–5938 compare summed input blocks and summed video rate respectively. Lines 6043–6058 check rate before frame count, then thermal permission. The helper exposes both independent comparisons even when the source would return on the first failure. No thermal decision is modeled.

## Replay and failure review

Use the [Linux toolchain](arm64-layout.md) with LF sources. For private verification put the three files listed in the [codec study](codec.md) in VIDC and the additional resource reader in EXTRA. The private gate checks four whole-file hashes, rejects four truncations and extracts the two numeric keys. Source interpretation outside those keys was manual.

```sh
python3 -B -m platform_checks.capture.replay
python3 -B -m platform_checks.capture.replay --private "$VIDC" "$EXTRA"
```

The Python oracle subtracts ceiling-divided loads from remaining budgets. The C implementation adds aligned block counts. The first 5,945 cases missed a deliberate change from width + 15 to width + 14. Pairing the first table row's large frame with a 4097-wide companion exposes the missing column of 136 blocks. Both orderings now run. The final 6,032 cases include 1,518 single-stream rejections, 3,444 with neither excess, 278 frame only, 512 rate only and 280 with both. Native sanitized Linux x64 and QEMU AArch64 user mode each detected all 12 mutants and passed again after restoration. Reversing the oracle order also fails its digest check.

| Evidence | SHA-256 |
| --- | --- |
| Public stdout | `df4921a062529d18d4354f373a06c80ba22d9d1d987278772ef196112edcd5d8` |
| Private stdout | `dedea54df88e4f47871adc0345dc1681d37fea05cbdc5886912a0fa9f0fd0fe4` |
| Oracle | `9adad55e4894f16de337b3257ab8a94d1c84fd77616adf90105809cf96dd2525` |
| Linux AArch64 ELF | `83504da66a003bd15ab69a75e946e5cd68bff4987d936da727392ad3d6b66f9f` |
| Windows-target ARM64 COFF | `d212117396cd512d354b2a41ce3e32a257aff48399e6ff690d0274fab8d42210` |

The freestanding object defines venus_capture_pair and requires venus_codec_screen. There is no WDK build, Windows execution or board validation. A verified module-to-ISP path, actual mode enumeration, memory and bandwidth data, supported signed encoder stack and authorized physical evidence remain necessary.
