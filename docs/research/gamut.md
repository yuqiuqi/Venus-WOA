# V07 | Panel white point and repeated HDR declarations

**The touch-linked K2 white point is strictly inside the declared RGB triangle.** The same four HDR fields occur on 24 sibling-level nodes including the linked node in each of the four trees. Four names contain the token `_sim_`. The geometry cannot identify a panel, establish calibration or justify advertising HDR to Windows.

## Evidence

Starting from the [touch phandle](touch-panel.md), the audit verifies the K2 38_08_0a command-mode path and compares the HDR enable property, eight primary coordinates, peak brightness and blackness level. It compares the matching node-name sets across the Android reference and all three OS2.0.6.0.UKBCNXM merged trees. These related trees provide no independent measurements. The four names with `_sim_` are the sim_cmd, sim_video, prim_sim_video and sec_sim_video variants under the qcom,mdss_dsi_ prefix.

| Pair | Raw X | Raw Y |
| --- | ---: | ---: |
| White | 14500 | 15500 |
| Red | 32000 | 17000 |
| Green | 15500 | 30000 |
| Blue | 8000 | 3000 |

The HDR flag is present and the raw peak and blackness fields are 4200000 and 3230. Unit conversion remains open. The absolute doubled RGB area in raw coordinates is 543000000. Replacing red, green or blue respectively with white gives 81750000, 209000000 and 252250000. All three are positive and sum to the original. Containment is invariant under a shared positive scale.

MiCode Xiaomi_Kernel_OpenSource revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 supplies the Android interpretation.

- [DSI parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L2900-L2943), blob 068bdddf0eed2a446cf18717db695a37f1a9159f, GPL-2.0-only. It checks the enable flag and clears it on field read errors.
- [Panel property layout](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/include/uapi/display/drm/sde_drm.h#L564-L586), 67fc98b4152c1139f00140b17e7f6e7fb8a836d5, GPL-2.0-only WITH Linux-syscall-note. White precedes the three primaries.
- [DSI connector path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde/sde_connector.c#L2826-L2840), 670939553aad48e93c17e76c86bc04d5c20c815c, GPL-2.0-only. The property installation is conditional. The checker does not assume that it ran.

MicrosoftDocs/sdk-api 656e9656bfaef34dd29cd7ee9e1146aec17e924c ([CC BY 4.0](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/LICENSE)) distinguishes the [DXGI output description](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/dxgi1_6/ns-dxgi1_6-dxgi_output_desc1.md#L95-L144), blob 2d26b53e628dd3af1f780ec95f3201c59e629f9e, from [HDR10 mastering and content metadata](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/dxgi1_5/ns-dxgi1_5-dxgi_hdr_metadata_hdr10.md#L53-L87), 3d4971e6e95a4d9e31df12b46ca926b08e77728e. Output capabilities include separate peak and full-frame luminance. The cited panel fields do not supply both. Require actual panel selection, documented units, measured primaries and luminance, active color space and a verified Windows graphics path. No brightness control or output metadata is generated. Source citations were reviewed manually. Only original analysis and checks are included.

## Contract and replay

The C helper reads exactly 32 bytes of big-endian DT cells at any byte alignment. It returns −1 for null or wrong size, 1 for strict interior, otherwise zero including boundary and degenerate cases. It compares signed products by sign and magnitude without subtracting potentially overflowing products. Each magnitude is bounded by (2³² − 1)². Both vertex orders are accepted. This test cannot verify primary labels, coordinate units or the physical range of individual coordinates.

Use the [combined environment](platform-probe.md). The last command additionally needs the private venus-android.dtb and m0.dtb through m2.dtb [pinned inputs](tm7.md).

~~~sh
set -eu
python3 -B -m unittest discover -s tests -p check_gamut.py
python3 -B -m tools.gamut
python3 -B -m tools.gamut --private SAMPLES MERGED
~~~

The Python oracle uses arbitrary-precision area sums. It checks the board tuple, all 6561 coordinate tuples over 0–2, 144 permutations and boundary cases at full width, and 2048 deterministic hash-derived records. The C client checks the 8754 results, invalid lengths and null. Linux x64 with sanitizers and QEMU AArch64 user mode each detected all ten disposable mutants. Zero survived. Restored guest hashes matched. Two additional tests exercise the oracle, missing fields, wrong panel selection and a changed simulation name with unchanged count.

| SHA-256 | Value |
| --- | --- |
| tools/gamut.c | 297e4ab210c0ad077c27c6d067d0d3361780d29adc1fc74cf7dcfccc16af33b0 |
| Generated gamut.inc | 6ff84727f424cf9e5e87c97945700cac60e5a6d7ea2c2d6cb0f0671f509d092a |
| Linux ARM64 matrix ELF | fa9a81ed4212f4da19e5887ac8bfe9f640b77c44fbc5f6a4afbb42af1f1eac16 |
| Freestanding Windows ARM64 COFF | 08b9a6552678c182ef167edf85e5eddbf6de8800dee2a1b4f47b67c2c13895d5 |

Combined Windows link blocked. No WDK build, Windows runtime, display hardware model or physical validation.
