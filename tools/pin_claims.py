"""Compare two named DT declarations. No probe, pin writes or ownership inference."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import boot, ufs
from .ufs import cells, check

TLMM = "/soc/pinctrl@f000000"
STATE = TLMM + "/qupv3_se11_spi_pins/qupv3_se11_spi_active"
SPI = "/soc/spi@a8c000"
FTS = SPI + "/fts@0"
I2C = "/soc/i2c@a94000"
FM = I2C + "/nq@64"


def intersection(tree):
    refs = ufs.index(tree)
    for path in ("/", "/soc", TLMM, STATE.rsplit("/", 1)[0], STATE, STATE + "/mux",
                 SPI, FTS, I2C, FM):
        check(tree[path].get("status", b"okay\0") in (b"ok\0", b"okay\0"), "unavailable")
    for path, compat, reg in (
        (SPI, b"qcom,spi-geni\0", (0xa8c000, 0x4000)), (FTS, b"st,spi\0", (0,)),
        (I2C, b"qcom,i2c-geni\0", (0xa94000, 0x4000)), (FM, b"rtc6226\0", (0x64,)),
    ):
        check(tree[path]["compatible"] == compat and cells(tree[path]["reg"]) == reg, "endpoint")
    for path in (SPI, I2C):
        check(cells(tree[path]["#address-cells"]) == (1,)
              and cells(tree[path]["#size-cells"]) == (0,), "bus cells")
    tlmm = tree[TLMM]
    check(tlmm["compatible"] == b"qcom,lahaina-pinctrl\0" and tlmm["gpio-controller"] == b""
          and cells(tlmm["#gpio-cells"]) == (2,), "GPIO provider")
    provider, line, flags = cells(tree[FM]["fmint-gpio"])
    check(refs.get(provider) == TLMM and flags == 0, "GPIO reference")
    active, = cells(tree[SPI]["pinctrl-0"])
    check(tree[SPI]["pinctrl-names"] == b"default\0sleep\0"
          and refs.get(active) == STATE, "SPI state")
    mux = tree[STATE + "/mux"]
    check(mux["function"] == b"qup11\0"
          and mux["pins"] == b"gpio48\0gpio49\0gpio50\0gpio51\0", "SPI group")
    names = mux["pins"][:-1].split(b"\0")
    return {line} if f"gpio{line}".encode() in names else set()


def compare(data):
    tree, = ufs.forest(data)
    overlap = intersection(tree)
    check(overlap == {50}, "unexpected declaration overlap")
    # Independent libfdt decoding of the two references and their targets.
    with TemporaryDirectory() as tmp:
        blob = Path(tmp) / "input.dtb"
        blob.write_bytes(data)

        def get(path, key, kind="u"):
            return subprocess.check_output(
                ["fdtget", "-t", kind, str(blob), path, key], timeout=10).split()

        controller, line, flags = get(FM, "fmint-gpio")
        check([controller] == get(TLMM, "phandle") and flags == b"0"
              and get(SPI, "pinctrl-0") == get(STATE, "phandle")
              and get(STATE + "/mux", "function", "s") == [b"qup11"]
              and b"gpio" + line in get(STATE + "/mux", "pins", "s")
              and {int(line)} == overlap, "libfdt disagreement")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    name = "venus-android.dtb"
    compare(ufs.verify(boot.read(args.samples, name), ufs.PINS[name]))
    for i, digest in enumerate(boot.MERGED):
        compare(ufs.verify(boot.read(args.merged, f"m{i}.dtb"), digest))
    print("Four pinned DT comparisons agree. TLMM 50 overlaps. V04 ownership BLOCKED.")
