"""Audit P06 ADC TM7 references and declaration order. Never read a sensor."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from . import boot, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check

PMK = "/soc/qcom,spmi@c440000/qcom,pmk8350@0"
TM = PMK + "/adc_tm@3400"
ADC = PMK + "/vadc@3100"
ZONES = "/soc/thermal-zones/"
# Virtual ID -> (VADC label, zones). The TM child name differs for 68.
PROFILE = {
    324: ("pm8350_msm_therm", ("laser_therm0",)),
    839: ("pm8350_cam_flash_therm", ("conn_therm",)),
    326: ("pm8350_hot_pocket_therm", ("cam_therm1",)),
    327: ("pm8350_wide_rfc_therm", ("quiet_therm",)),
    1099: ("pm8350b_rear_tof_therm", ("pa_therm1",)),
    843: ("pm8350b_usb_conn_therm", ("wireless_therm",)),
    842: ("pm8350b_wl_chg_therm", ("wifi_therm",)),
    68: ("pmk8350_xo_therm", ("xo-therm-step", "xo_therm")),
}


def extract(tree, reverse):
    refs = ufs.index(tree)

    def provider(path, kind, width, offset):
        props = tree[path]
        handle, = cells(props["phandle"])
        check(refs[handle] == path and props["compatible"] == kind
              and cells(props[width]) == (1,) and cells(props["reg"]) == (offset,)
              and "status" not in props, "provider")
        return handle

    tm = provider(TM, b"qcom,adc-tm7\0", "#thermal-sensor-cells", 0x3400)
    adc = provider(ADC, b"qcom,spmi-adc7\0", "#io-channel-cells", 0x3100)
    io = cells(tree[TM]["io-channels"])
    check(sorted(zip(io[::2], io[1::2], strict=True)) == sorted((adc, k) for k in PROFILE),
          "ADC links")
    ids, labels, zones = [], {}, {}
    for path, props in tree.items():
        parent, _, name = path.rpartition("/")
        if parent == TM:
            key, = cells(props["reg"])
            check(key in PROFILE and name == ("pmk8350_wl_chg_therm" if key == 68 else PROFILE[key][0])
                  and "status" not in props and "qcom,kernel-client" not in props, "monitor child")
            ids.append(key)
        elif parent == ADC:
            key, = cells(props["reg"])
            if key in PROFILE:
                check(key not in labels and "status" not in props, "ADC child")
                labels[key] = ufs.string(props["label"])
        elif parent + "/" == ZONES and "thermal-sensors" in props:
            link = cells(props["thermal-sensors"])
            if link and link[0] == tm:
                check(len(link) == 2 and "status" not in props, "zone format")
                zones[name] = link[1]
    check(ids == list(PROFILE)[::-1 if reverse else 1], "monitor order")
    check(labels == {k: v[0] for k, v in PROFILE.items()}, "ADC labels")
    check(zones == {z: k for k, (_, names) in PROFILE.items() for z in names}, "zone mapping")
    return [(ids, *divmod(zones[z], 256)) for z in sorted(zones)]


def private(samples, merged):
    rows = []
    for n, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{n-1}.dtb") if n else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(ufs.verify(data, digest))
        rows.extend(extract(tree, n != 0))
        zone = ZONES + "wireless_therm"
        link = tree[zone]["thermal-sensors"]
        io = tree[TM]["io-channels"]
        for path, prop, value in [
                (TM, "#thermal-sensor-cells", bytes(4)), (ADC, "#io-channel-cells", bytes(4)),
                (TM, "io-channels", io[8:]), (TM, "io-channels", io[8:16] + io[8:]),
                (TM, "io-channels", bytes(4) + io[4:]), (zone, "thermal-sensors", link[:4]),
                (zone, "thermal-sensors", link[:4] + pack(">I", 1099)),
                (zone, "thermal-sensors", bytes(4) + link[4:]),
                (ADC + "/pm8350b_usb_conn_therm", "label", b"other\0"),
                (TM + "/pm8350b_usb_conn_therm", "reg", pack(">I", 1099)),
                (TM + "/pm8350b_usb_conn_therm", "qcom,kernel-client", b""),
                (ZONES + "xo_therm", "thermal-sensors", link)]:
            bad = {**tree, path: {**tree[path], prop: value}}
            try:
                extract(bad, n != 0)
            except ValueError:
                continue
            raise ValueError("accepted altered graph")
    check(len(rows) == 36, "zone count")
    return rows


def oracle(ids, sid, channel):
    if sorted(ids) != sorted(PROFILE):
        return -1
    return {divmod(key, 256): i for i, key in enumerate(ids)}.get((sid, channel), -1)


def cases():
    ids = list(PROFILE)
    for sid in range(6):
        for ch in range(256):
            yield ids, sid, ch
    for key in ids:
        s, c = divmod(key, 256)
        yield ids, 0, key
        for bit in range(32):
            yield ids, s ^ (1 << bit), c
            yield ids, s, c ^ (1 << bit)
    for i, key in enumerate(ids):
        for replacement in ids + [key ^ (1 << bit) for bit in range(32)] + [0, 0xffffffff]:
            altered = ids.copy()
            altered[i] = replacement
            for query in (ids[0], key, replacement):
                yield altered, *divmod(query, 256)


def generate(work, pairs):
    lines = []
    for ids, sid, ch in [*cases(), *pairs]:
        values = ",".join(f"{key}u" for key in ids)
        lines.append("{{" + values + "}," + f"{sid}u,{ch}u,{oracle(ids, sid, ch)}" + "}")
    content = ("static const struct { uint32_t ids[8], sid, channel; int slot; } rows[] = {\n"
               + ",\n".join(lines) + "\n};\n").encode()
    (work / "tm7.inc").write_bytes(content)
    print(len(lines), "cases plus 40320 permutations", sha256(content).hexdigest())



def matrix(work, pairs):
    generate(work, pairs)
    sources = ["tools/tm7.c", "tests/tm7_matrix.c"]
    for name in [*sources, "tools/tm7.h", "tests/linux_start.S"]:
        target = work / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())

    run(["gcc", "-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
         "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all",
         "-c", sources[1], "-o", "matrix.o"], work)

    def test(rc):
        flags = ["-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
        run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
             "-fno-sanitize-recover=all", sources[0], "matrix.o", "-o", "host"], work)
        run(["./host"], work, rc=rc)
        for i, source in enumerate(sources + ["tests/linux_start.S"]):
            if i and (work / f"{i}.o").exists():
                continue
            opts = flags + ["-ffreestanding"] if i < 2 else []
            run(["clang", "--target=aarch64-linux-gnu", *opts, "-c", source, "-o", f"{i}.o"], work)
        run(["ld.lld", "-static", "-e", "_start", "0.o", "1.o", "2.o", "-o", "guest"], work)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256((work / "guest").read_bytes()).hexdigest()

    restored = test(0)
    for before, after, rc in [
            ("count != 8", "count < 8", 3), ("count != 8", "count > 8", 3),
            ("sid > 4", "sid > 3", 5), ("sid > 4", "sid == 5", 4),
            ("channel > 255", "channel > 65535", 4),
            ("seen & (1u << j)", "seen & 0u", 4),
            ("profile[j] != ids[i]", "profile[j] != (ids[i] & 65535u)", 4),
            ("ids[i] == ((sid << 8) | channel)", "(ids[i] & 255u) == channel", 5),
            ("sid << 8", "sid << 7", 5), ("i < 8", "i < 7", 5),
            ("slot = (int)i", "slot = (int)j", 5),
            ("slot = (int)i", "return (int)i", 4)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fotm7.obj"], work)
    expected_hash = ("9ba6184e99f9cf77add84a9e5ed106e164dc167a19d53d77177110ebf4670974" if pairs else
                     "d239ee97d2f6c08dc8304bc543befee3be52673df12bb966fc046a341ee70894")
    check(restored == expected_hash, "guest drift")
    ufs.verify(boot.read(work, "tm7.obj"),
               "8a5daec037563d5e748eaa3c458e0e3c3381e15d7c7d9fd36a6da92e704b751e")
    check("Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)" in
          run(["llvm-readobj", "--file-headers", "tm7.obj"], work), "machine")
    check(run(["llvm-nm", "--extern-only", "tm7.obj"], work).strip() ==
          "00000000 T venus_tm7_slot", "symbols")
    print("COFF", sha256(boot.read(work, "tm7.obj")).hexdigest(), "ELF", restored)
    print("Helper only. WDK NOT_ATTEMPTED. Windows NOT_RUN. Physical NOT_TESTED.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp), private(*args.private) if args.private else [])
