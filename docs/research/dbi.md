# B03 | Why the DBI Dump overlap disappears

The 14 MiB overlap exists in all three Lahaina bases. Applying Venus entry 27 removes it in all three pinned offline results. Both sides retain no-map. Changing the filter cannot explain this difference. Installed selection and ownership remain unknown. Do not change the firmware map or treat the interval as free.

The [Aloha Venus declaration](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c#L54) is conventional system memory from 0xe1a00000 to 0xe2900000 exclusive in both serial configurations. See [DDR provenance and licensing](ddr.md). The removed_mem symbol resolves to /reserved-memory/removed_region@d8800000. Its fixup targets fragment 123, whose reg matches the merged property.

| Stage | Exclusive end | Overlap in bytes | With no-map filter |
| --- | --- | ---: | ---: |
| Base 0, 1 or 2 | 0xe2800000 | 14680064 | 14680064 |
| Each after entry 27 | 0xe0a00000 | 0 | 0 |

The independent [MiCode declaration](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina.dtsi) also has length 0x8200000. This is a separate source comparison, with no assertion of independent hardware measurement. Only observations and original code are included. The [DXE overlap](gcd.md) and other DDR conflicts remain open.

## Private replay

Use a trusted Linux directory containing only the matching [stock metadata](../M0-offline-evidence.md) named dtb.img and dtbo.img. The Xiaomi CDN returned HTTP 206 for bytes 0 through 33554431 of 6809037964. The [prefix pin](../../validation/catalog/replay.py) and both [member hashes](../../tools/ufs.py) matched. The complete archive was not verified. No firmware or private logs are included.

Run these commands from the checkout with Python 3.12 and trusted Debian fdtoverlay 1.7.2 on PATH.

    python3 -B -m unittest discover -s tests -p check_dbi.py
    python3 -B -m audits.ddr.dbi PRIVATE_DIRECTORY

The [comparison](../../audits/ddr/dbi.py) checks one named interval. Each before and after array records length, no-map presence, intersection bytes regardless of flag and intersection bytes restricted to no-map. The three output digests must match [boot.MERGED](../../tools/boot.py) in order. Temporary output files are offline DT data. No device or runtime map is accessed.

## B05 | Separate build decision

An external reconstruction reported ten successful ARM64 diagnostic links with BufferOverflowFastFailK.lib for each of 26100.6584 and 28000.3231. arm64rt.lib alone left both cookie symbols unresolved. The reconstruction used placeholder functions, LLD 18.0.1 and trimmed text comparisons. Its input report matched the anonymous diagnostic report. These results do not establish byte identity of raw stderr or a link of the [original archive](reference-sites.md).

Use the [supported pairings](https://learn.microsoft.com/en-us/windows-hardware/drivers/other-wdk-downloads) of VS 2022 with 26100.6584 or VS 2026 with 28000.3231. Require matching SDK and WDK, original archive digest, actual defining members, final map and supported entry and initialization evidence. The [native run](windows-replay.md) remains failed. No new job, kernel load or hardware acceptance follows.
