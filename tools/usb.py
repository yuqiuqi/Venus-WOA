"""Static dual-role USB evidence on fixed Venus inputs."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from . import boot, cpu, ufs
from .ufs import check, cells, string


def pdc(ranges, pin):
    check(ranges and len(ranges) % 3 == 0, "bad PDC triples")
    matches = []
    for start, base, count in zip(ranges[::3], ranges[1::3], ranges[2::3]):
        check(0 <= base < base + count <= 988, "PDC SPI interval")
        if start <= pin < start + count:
            matches.append(32 + base + pin - start)
    check(len(matches) == 1, "ambiguous or absent pin")
    return matches[0]


def extended(providers, gic, values):
    result = []
    pos = 0
    while pos < len(values):
        handle = values[pos]
        check(handle in providers, "unknown interrupt provider")
        props = providers[handle]
        width, = cells(props["#interrupt-cells"])
        end = pos + 1 + width
        check(end <= len(values), "short interrupt tuple")
        args = values[pos+1:end]
        if handle == gic:
            result.append(cpu.irq(args, 0))
        else:
            check(width == 2 and cells(props["interrupt-parent"]) == (gic,), "PDC parent")
            result.append((pdc(cells(props["qcom,pdc-ranges"]), args[0]), args[1]))
        pos = end
    check(result, "no interrupts")
    return result


def asl(text):
    text = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    boot.sequence(text, "Device (PMGK)", "QCOM1A8E", r"\_SB.GLNK", r"\_SB.ABD",
                  "Name (LKUP, Zero)", "Method (LKST, 1,", "LKUP = Arg0",
                  r"Notify (\_SB.UCSI, Zero)")
    boot.sequence(text, "Device (UCSI)", "USBC000", r"\_SB.ABD", r"\_SB.PMGK",
                  r"\_SB.UCS0", r"If ((\_SB.PMGK.LKUP > Zero))", "Return (0x0F)",
                  "Return (Zero)", "Device (UCS0)", "QCOM1AA4", r"\_SB.PEP0")
    result = []
    for i, hid in enumerate(("QCOM1A8B", "QCOM1A8C")):
        marker = f"Device (URS{i})"
        check(text.count(marker) == 1, "ambiguous controller")
        body = text.split(marker)[1].split("Device (RHUB)", 1)[0]
        boot.sequence(body, hid, "Name (_CCA, Zero)", r"\_SB.PEP0", r"\_SB.UCS0",
                      "Memory32Fixed", "Method (_STA", "Return (Zero)" if i else "Return (0x0F)",
                      f"Device (USB{i})")
        memory, = re.findall(r"Memory32Fixed \(ReadWrite, (0x\w+), (0x\w+),", body)
        ints = re.findall(r"Interrupt \(ResourceConsumer, (Level|Edge), ActiveHigh, "
                          r"Shared(?:AndWake)?, ,, \) \{ (0x\w+),", body)
        check(len(ints) == 5, "USB resource count")
        result.append((tuple(int(x, 16) for x in memory),
                       [(int(value, 16), 4 if mode == "Level" else 1) for mode, value in ints]))
    return result


def iort(data):
    ufs.iort(data)
    pos, targets = 48, {}
    while pos < len(data):
        kind, size, _, _, count, offset = struct.unpack_from("<BHBIII", data, pos)
        if kind == 1:
            name = data[pos+29:pos+size].split(b"\0", 1)[0].decode("ascii")
            if name in (r"\_SB.URS0", r"\_SB.URS1"):
                check(name not in targets and count == 1 and offset >= 39, "URS mapping")
                src, n, dst, ref, flags = struct.unpack_from("<5I", data, pos + offset)
                check((n, ref, flags) == (0, 48, 0), "URS target")
                targets[name] = (src, dst)
        pos += size
    check(targets == {r"\_SB.URS0": (0x80030000, 0x820),
                      r"\_SB.URS1": (0x80030001, 0x860)}, "URS routes")
    return targets


def compare(data, declarations):
    tree, = ufs.forest(data)
    refs = ufs.index(tree)
    providers = {k: tree[p] for k, p in refs.items()}
    gic, = cells(tree["/"]["interrupt-parent"])
    check(string(providers[gic]["compatible"]) == "arm,gic-v3", "interrupt root")
    result = []
    for i, address in enumerate(("a600000", "a800000")):
        path = "/soc/ssusb@" + address
        parent, child = tree[path], tree[path + "/dwc3@" + address]
        (start, length), ints = declarations[i]
        check(parent.get("status") == (b"disabled\0" if i else None), "USB status")
        check(cells(parent["reg"]) == (start, length + 1) and
              cells(child["reg"])[0] == start, "wrapper resource delta")
        check("dma-coherent" in parent and string(child["dr_mode"]) == "otg", "USB profile")
        speed = string(child["maximum-speed"])
        check(speed == ("super-speed" if i else "high-speed"), "speed profile")
        phy = [refs[x] for x in cells(child["usb-phy"])]
        check(len(phy) == 2 and all(tree[p].get("status") == parent.get("status") for p in phy),
              "PHY state")
        check(i or string(tree[phy[1]]["compatible"]) == "usb-nop-xceiv", "PHY placeholder")
        deps = {key: ufs.resolve(tree, refs, key, parent[key])
                for key in ("clocks", "resets", "iommus", "interconnects")}
        check([len(group) for group in deps.values()] == [5+i, 1, 1, 6], "dependency counts")
        check(deps["iommus"] == [("/soc/apps-smmu@15000000", (32*i, 0))], "DT stream")
        names = parent["interrupt-names"].rstrip(b"\0").split(b"\0")
        check(names == [b"dp_hs_phy_irq", b"pwr_event_irq", b"ss_phy_irq", b"dm_hs_phy_irq"],
              "interrupt roles")
        check("interrupt-parent" not in child and "interrupt-parent" not in parent
              and "interrupt-parent" not in tree["/soc"], "interrupt inheritance")
        dp, power, ss, dm = extended(providers, gic, cells(parent["interrupts-extended"]))
        dt = [cpu.irq(cells(child["interrupts"]), 0), power, ss, dm, dp]
        check(len(set(dt)) == 5 and len(set(ints)) == 5, "duplicate IRQ")
        check(set(dt) - set(ints) == ({(528, 4)} if i else set()) and
              set(ints) - set(dt) == ({(563, 4)} if i else set()), "IRQ comparison")
        result.append(dict(speed=speed, phy=phy, dependencies=deps, dt_irq=dt, acpi_irq=ints))
    return result


def audit(samples):
    dsdt, android, iomap = [ufs.verify(boot.read(samples, name), ufs.PINS[name])
                            for name in ("venus-dsdt.aml", "venus-android.dtb", "IORT.aml")]
    routes = iort(iomap)
    stock = samples / "stock-selective"
    check(stock.is_dir() and not stock.is_symlink(), "stock directory")
    bases, entries = [ufs.verify(boot.read(stock, name), ufs.PINS["stock-selective/" + name])
                      for name in ("dtb.img", "dtbo.img")]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "table.aml").write_bytes(dsdt)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=tmp, timeout=30,
                       check=True, stdout=subprocess.DEVNULL)
        declarations = asl(boot.read(folder, "table.dsl").decode())
        expected = compare(android, declarations)
        (folder / "entry.dtbo").write_bytes(ufs.overlay(entries))
        bases = list(ufs.split(bases))
        for i, digest in enumerate(boot.MERGED):
            (folder / "base.dtb").write_bytes(bases[i])
            name = f"merged{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=tmp, check=True, timeout=300)
            data = ufs.verify(boot.read(folder, name), digest)
            check(compare(data, declarations) == expected, "variant difference")
    return dict(controllers=expected, routes=routes, tier="static", physical="NOT_TESTED",
                dma_agreement=False, secondary_irq_agreement=False, ucsi_runtime="UNKNOWN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    try:
        print(json.dumps(audit(parser.parse_args().samples), sort_keys=True, indent=2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))
