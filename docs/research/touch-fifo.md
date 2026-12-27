# V04 | Decode a detached FIFO observation

The [decoder](../../integration/fifo.c) checks the shape of two synthetic receive buffers and removes their leading dummy bytes. It has no transport and makes no requests. It returns raw bytes before event filtering. It cannot decide when to emit a [touch packet](touch-packets.md).

## Read boundaries

The [Venus SPI audit](finger.md) establishes why we study the non-I2C branch. The following references pin MiCode Xiaomi_Kernel_OpenSource to 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69. All new code and fixtures are original. No redistribution rights are assumed for the library files.

* [fts.c interrupt path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4598-L4683) and [work path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4507-L4579), blob 7c663641656452300a3d153f7a502536c3038754, GPL version 2 notice. The first event's last byte gives the remaining count in its low five bits. A successful first read and positive count lead to a second read. Both handlers gate event dispatch on read success. Special reports, prior event history, a no-event marker and dispatch rules can affect what reaches the input layer.
* [ftsHardware.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L109-L110), blob 2df10f7190d01cd948932b002ac2d673f450612c. Events are eight bytes, depth 32. The [non-I2C branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L136-L146) selects a dummy byte. The largest subsequent payload is 248 bytes, below the [1024-byte chunk](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L31).
* [ftsIO.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsIO.c#L694-L742), blob 1af5e0abff88e3a2de8c754bb8f89a5a03035bf2. With the dummy flag each chunk receives one extra byte and skips the first. The synthetic spans model only these returned buffers, before stripping. Command bytes are excluded.

[Local API](../../integration/fifo.h) status 1 means complete. Status 0 is reserved for an absent tail with null pointer and zero size. Reject inconsistent statuses, errors, missing data, extra bytes and a wrong output length before writing anything. Given a nine-byte head, let r be the lower five bits at zero-based offset 8. For r > 0 require 1 + 8r bytes in the tail. Return exactly 8 + 8r bytes, retaining all event bits. The caller provides stable readable spans and a disjoint writable output. No status can establish freshness or provenance. The decoder cannot detect substitution of a same-sized tail.

A drain can include 32 events, repeated IDs or non-finger events. A successful decode proves no event class, frame boundary, completeness across interrupts or safe continuity. Never automatically split, truncate or promote drains to frames. The [integration fixture](../../integration/test_fifo.c) gives two synthetic entries a known frame boundary externally and only then compares packet output. Real framing, transport selection, error recovery and timing remain blocked.

## Physical scale remains unresolved

All three [K2 candidates](panel-variants.md) in each of three stock-derived trees have raw width 710 and height 1578. Replay in the private environment with the merged tree directory as described in [the board audit](finger.md).

```sh
python3 -B - <<'PY'
from tools import ufs,boot,finger
from platform_checks.variants import PATHS
from pathlib import Path
for i,pin in enumerate(boot.MERGED):
    tree,=ufs.forest(ufs.verify(boot.read(Path("../merged"), f"m{i}.dtb"),pin))
    finger.resources(tree)
    for path in PATHS:
        a,b=(ufs.cells(tree[path]["qcom,mdss-pan-physical-"+k+"-dimension"]) for k in ("width","height"))
        ufs.check((a,b)==((710,),(1578,)), "unexpected panel dimensions")
        ufs.check(a[0]*10>746 and b[0]*10>1643, "recheck body reference")
        print(pin,path,a,b,"reject literal mm for touch")
PY
```

The following MiCode files in the same revision carry GPL-2.0-only notices. [dsi_panel.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L1608-L1626) (068bdddf0eed2a446cf18717db695a37f1a9159f) assigns the integers to millimetre fields. [dsi_display.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L6521-L6522) (4fe911fb3f5820e084573d958a63515ad7e48a38) and [dsi_drm.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_drm.c#L788-L789) (c18832435d6431443a31a41b617b74e54ef9254d) propagate millimetre values. [EDID conversion](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_drm.c#L970-L985) divides by ten for centimetres and restores connector millimetres. That conversion does not resolve the input scale. [Xiaomi](https://www.mi.com/global/product/mi-11/specs/) lists the entire global Mi 11 body at 74.6 by 164.3 mm. Literal millimetres are implausible. The [touch input registration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L8093-L8096) uses logical axis limits. Neither the body nor the panel declarations establish the digitizer active extent. No scale correction or physical descriptor is proposed.

## Public test

Run `python3 -B -m integration.fifo` in the [pinned environment](arm64-layout.md). The initial test compile failed at the missing header. The independent fixture starts with payload bytes, constructs two prefixed spans and compares the recovered payload and guard bytes. It covers all 256 count-byte values, head lengths 0 through 10, tail lengths 0 through 250, SIZE_MAX, missing spans, failed and unknown status, and 992 mismatched count pairs. Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Linux AArch64 Clang 19.1.7 under QEMU user 10.0.13 each detected all 16 disposable mutants at expected exits and passed after restoration. The separate Windows ARM64 freestanding object defines venus_fifo with no undefined symbols. No WDK link, Windows execution, physical validation or ledger change.

| Subject | SHA-256 |
| --- | --- |
| C | 56e42e10bbe5f4876dbb0e0889cf8dbb655b54f169e77b4ed3d5b7b76552d11f |
| Fixture | ff08508ded92cfdc6d7c5c41025b5cb09f2e12b787d0210b716e486b8fab158e |
| Linux AArch64 ELF | da5539488317540a0c98aa333fd7bc3c3501de4f18a69ccd62aee2915aa8755b |
| ARM64 COFF | 3ba74b0910059e8569faa54d762a08706fd9e7493a3c548ff8505e1c3e19710a |
| Standard output | 6937bb572e63a7341f06ac00b5504054b859af13db191059bb8fc339f2a5f139 |
