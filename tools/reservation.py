"""Compare the pinned display reservation with two distinct DT intervals."""
import argparse
import json
from pathlib import Path
import re

from . import boot, touch, ufs
from .ufs import cells, check

BLOBS = {
    "lic": "ac3d714d0faeaa6688f81059bf5b94329386c847",
    "dsc": "367a7e0b13403af46ee29c7a8b8f8729fee2ff55",
    "PcdsFixedAtBuild.dsc.inc": "5383f5ac09cebedd854e6336f7f9880e4090b8cc",
    "PlatformMemoryMapLib.inf": "0f4ce2f5c37f9d3c5c4dad68c8200091438cda6d",
    "PlatformMemoryMapLib.c": "f0bb1bb2d8d0ff242dd605fff705030f09474a8b",
}


def partition(whole, splash, tail):
    for base, size in (whole, splash, tail):
        check(base >= 0 and size > 0 and base + size <= 2**64, "invalid reservation")
    check(whole[0] == splash[0] and splash[0] + splash[1] == tail[0]
          and splash[1] + tail[1] == whole[1], "gap, overlap or extent mismatch")


def footprint(capacity, width, height, pitch_pixels):
    """Return a hypothetical 32-bit frame size and signed two-frame margin."""
    check(0 < capacity < 2**64 and 0 < width <= pitch_pixels < 2**32
          and 0 < height < 2**32, "mode bounds")
    span = 4 * pitch_pixels * height
    return span, capacity - 2 * span


def firmware(folder):
    src = {k: boot.source(boot.read(folder, k), v) for k, v in BLOBS.items()}
    prefix = "$(PACKAGE_NAME)/Device/$(TARGET_DEVICE)/"
    boot.sequence(src["dsc"], "PlatformMemoryMapLib|" + prefix +
                  "Library/PlatformMemoryMapLib/PlatformMemoryMapLib.inf",
                  "!include " + prefix + "PcdsFixedAtBuild.dsc.inc")
    boot.sequence(src["PlatformMemoryMapLib.inf"], "[Sources]", "PlatformMemoryMapLib.c")
    pcd = src["PcdsFixedAtBuild.dsc.inc"]
    for name, n in (("MipiFrameBufferWidth", 1440), ("MipiFrameBufferHeight", 3200),
                    ("VideoHorizontalResolution", 1440), ("VideoVerticalResolution", 3200)):
        check(re.findall(r"^\w+\.Pcd" + name + r"\|(\d+)$", pcd, re.M) == [str(n)], name)
    body = src["PlatformMemoryMapLib.c"]
    boot.sequence(body, "gDeviceMemoryDescriptorEx", '"Display Reserved"',
                  "GetPlatformMemoryMap()", "return gDeviceMemoryDescriptorEx")
    pair, = re.findall(r'\{"Display Reserved",\s*(0x\w+),\s*(0x\w+),\s*AddMem,\s*MEM_RES,', body)
    return tuple(int(x, 16) for x in pair)


def compare(data, whole):
    tree, = ufs.forest(data)
    phy = tree["/soc/qcom,mdss_dsi_phy0@ae94900"]
    tail = "/reserved-memory/dfps_data_region"
    check(touch.target(ufs.index(tree), phy["memory-region"]) == tail, "PHY reference")
    parent = tree["/reserved-memory"]
    check(cells(parent["#address-cells"]) == cells(parent["#size-cells"]) == (2,),
          "reserved cell counts")

    def region(path):
        hi, lo, upper, lower = cells(tree[path]["reg"])
        return (hi << 32) | lo, (upper << 32) | lower

    splash = region("/reserved-memory/splash_region")
    dfps = region(tail)
    partition(whole, splash, dfps)
    return splash, dfps


def audit(samples, merged, source):
    whole = firmware(source)
    check(whole == (0xe2a00000, 36 << 20), "firmware range")
    rows = [compare(ufs.verify(boot.read(merged, f"m{i}.dtb"), pin), whole)
            for i, pin in enumerate(boot.MERGED)]
    name = "venus-android.dtb"
    rows.append(compare(ufs.verify(boot.read(samples, name), ufs.PINS[name]), whole))
    check(rows == [((0xe2a00000, 35 << 20), (0xe4d00000, 1 << 20))] * 4, "DT split")
    splash, dfps = rows[0]
    span, margin = footprint(splash[1], 1440, 3200, 1440)
    return dict(tier="static", physical="NOT_TESTED", trees=len(rows),
                splash_bytes=splash[1], dfps_bytes=dfps[1], hypothetical_frame_bytes=span,
                hypothetical_two_frame_margin_bytes=margin, gop_capacity="UNKNOWN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("samples", "merged", "source"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.samples, args.merged, args.source), sort_keys=True))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
