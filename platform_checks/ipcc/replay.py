"""A09. Offline IPCC resource comparison. No messaging or device access."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

IPCC = "/soc/qcom,ipcc@408000"
GIC = "/soc/interrupt-controller@17a00000"
# Board GLINK suffix, SMP2P suffix, remote PID, client ID, GLINK label.
PEERS = (("modem", "modem", 1, 2, "mpss"), ("adsp", "adsp", 2, 3, "lpass"),
         ("dsps", "dsps", 3, 4, "dsps"), ("cdsp", "nsp", 5, 6, "cdsp"),
         ("spss", None, 8, 16, "spss"))


def record(pid, provider, client, signal, trigger):
    return pack(">8I", pid, provider, client, signal, trigger, provider, client, signal)


def profiles(provider):
    return {record(pid, provider, client, sig, 1 if smp else 4):
            int.from_bytes(pack(">HH", client, sig), "big")
            for _, smp, pid, client, _ in PEERS for sig in ((0, 2) if smp else (0,))}


def generate(work):
    handle = 0x12345678
    expected = profiles(handle)
    check(len(expected) == 9 and sorted(expected.values()) ==
          [131072, 131074, 196608, 196610, 262144, 262146, 393216, 393218, 1048576],
          "route inventory")
    vectors = set(expected)
    for raw in expected:
        for bit in range(256):
            vectors.add((int.from_bytes(raw, "big") ^ (1 << bit)).to_bytes(32, "big"))
    # Matching mailbox and IRQ data can still be wrong for a peer.
    for pid, client, sig, flags in product(
            (0, 1, 2, 3, 4, 5, 6, 8, 16, 0x10001),
            (0, 1, 2, 3, 4, 5, 6, 8, 16, 0x10002),
            (0, 1, 2, 3, 0x10000, 0xffffffff), (0, 1, 2, 4, 0x101)):
        vectors.add(record(pid, handle, client, sig, flags))
    lines = ["{{" + ",".join(map(str, raw)) + "}," + str(expected.get(raw, -1)) + "},"
             for raw in sorted(vectors)]
    print(len(lines), "distinct route records")
    (work / "cases.inc").write_text(
        "static const struct { uint8_t data[32]; int expected; } rows[] = {\n"
        + "\n".join(lines) + "\n};\n")


def routes():
    for glink, smp, pid, client, _ in PEERS:
        yield "/soc/qcom,glink/" + glink, pid, client, 0, 1 if smp else 4
        if smp:
            yield "/soc/qcom,smp2p-" + smp, pid, client, 2, 1


def compare(tree):
    refs = ufs.index(tree)
    node, gic = tree[IPCC], tree[GIC]
    root, = cells(tree["/"]["interrupt-parent"])
    provider, = cells(node["phandle"])
    check(refs.get(root) == GIC and gic["compatible"] == b"arm,gic-v3\0" and
          cells(gic["#interrupt-cells"]) == (3,) and gic["interrupt-controller"] == b"" and
          not any("interrupt-parent" in tree[k] for k in ("/soc", IPCC)), "GIC parent")
    check(refs.get(provider) == IPCC and node["compatible"] == b"qcom,ipcc\0" and
          cells(node["reg"]) == (0x408000, 0x1000) and
          node["interrupt-controller"] == b"" and cells(node["interrupts"]) == (0, 229, 4) and
          cells(node["#interrupt-cells"]) == (3,) and cells(node["#mbox-cells"]) == (2,) and
          "interrupts-extended" not in node and "status" not in node, "IPCC controller")
    expected = profiles(provider)
    seen = set()
    for path, pid, client, signal, flags in routes():
        child = tree[path]
        check("interrupts-extended" not in child and "status" not in child, "child shape")
        parts = [child[k] for k in ("qcom,remote-pid", "interrupt-parent", "interrupts", "mboxes")]
        check(list(map(len, parts)) == [4, 4, 12, 12], "property sizes")
        raw = b"".join(parts)
        check(raw == record(pid, provider, client, signal, flags), "route identity")
        seen.add(raw)
    check(seen == set(expected) and len(seen) == 9, "selected routes")


def upstream(text):
    # The generic include has four peer pairs in scope. No SPSS inference.
    flat = " ".join(text.split())
    check("ipcc: mailbox@408000 {" in flat and
          "interrupts = <GIC_SPI 229 IRQ_TYPE_LEVEL_HIGH>;" in
          flat.partition("ipcc: mailbox@408000 {")[2].partition("};")[0], "generic IPCC")
    for owner, suffix, client, pid in (("mpss", "modem", "MPSS", 1), ("adsp", "adsp", "LPASS", 2),
                                       ("slpi", "slpi", "SLPI", 3), ("cdsp", "cdsp", "CDSP", 5)):
        proc = flat.partition(owner + ": remoteproc@")[2].partition("};")[0]
        edge = proc.partition("glink-edge {")[2]
        smp = flat.partition("smp2p-" + suffix + " {")[2].partition("};")[0]
        for block, name in ((edge, "GLINK_QMP"), (smp, "SMP2P")):
            pair = f"&ipcc IPCC_CLIENT_{client} IPCC_MPROC_SIGNAL_{name}"
            check(f"interrupts-extended = <{pair} IRQ_TYPE_EDGE_RISING>;" in block and
                  f"mboxes = <{pair}>;" in block and f"qcom,remote-pid = <{pid}>;" in block,
                  "generic pair")


def declarations(text):
    for key, digest in (
        ("IPCC", "28628def762585c5de0ef1f643eac9730a47424c0a5026a24a01ae69dbfdb5f5"),
        ("GLNK", "0aab1aff9a5df1de066208ef68ef2ac9e58c8974c29e0aa6b64e93d24d3dac48"),
        ("IPC0", "3c008121bf2897103744a4248fd32a7786e0e4de6f3ca1120db1b3606cc003c9"),
        ("ARPC", "8d5e37f269f32cac98968d582c05a2c673bbb86cc6083a70482b4f1c16c0dd31"),
    ):
        verify(interfaces.block(text, "Device", key).encode(), digest)


def private(samples, merged, source):
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    template = b"".join(pack("<BHBBI", 137, 6, 1, 1, n) for n in (261, 262, 263, 900)) + b"\x79\0"
    check(raw[0xed28:0xed28+len(template)] == template and raw.count(template) == 1, "IPCC resource")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    declarations(clean)
    for token in ("QCOM1AC2", "QCOM1A84", "QCOM1A0D", "QCOM1A5C", "0x00000105"):
        reject(declarations, clean.replace(token, "unknown"))
    dts = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    upstream(dts)
    for token in ("GIC_SPI 229", "IPCC_CLIENT_SLPI", "SIGNAL_GLINK_QMP", "SIGNAL_SMP2P"):
        reject(upstream, dts.replace(token, "unknown"))
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(blob, digest))
        compare(tree)
        faults = [(IPCC, "interrupt-parent", tree[GIC]["phandle"]),
                  (IPCC, "#mbox-cells", pack(">I", 3)), (IPCC, "interrupts", pack(">III", 0, 261, 4)),
                  (IPCC, "reg", pack(">II", 0x408000, 0x10000))]
        for path, pid, client, signal, flags in routes():
            faults.extend([(path, "qcom,remote-pid", pack(">I", client)),
                           (path, "interrupt-parent", tree[GIC]["phandle"]),
                           (path, "interrupts", pack(">III", client, signal, flags ^ 5)),
                           (path, "mboxes", tree[path]["mboxes"][:-4]),
                           (path, "interrupts-extended", b"")])
        for path, field, changed in faults:
            reject(compare, {**tree, path: {**tree[path], field: changed}})
    print("Four ACPI blocks, four board trees, Linux reference, 205 negatives")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("ipcc.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/ipcc", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["ipcc.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "ipcc.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("size != 32", "size < 32", 1),
        ("!provider", "provider == 17", 1),
        ("provider == UINT32_MAX", "provider == 17", 1),
        ("irq != provider", "irq == 17", 2),
        ("box != provider", "box == 17", 2),
        ("client != cell(p + 24)", "client == 17", 2),
        ("signal != cell(p + 28)", "signal == 17", 2),
        ("signal != 2", "signal == 3", 2),
        ("trigger != 1", "trigger == 3", 2),
        ("trigger != 4", "trigger == 3", 2),
        ("pid != 8", "pid == 17", 2),
        ("signal != 0 || trigger", "signal == 3 || trigger", 2),
        ("pid == 3", "pid == 4", 1),
        ("client << 16", "client << 15", 1),
        (") | signal);", ") | 0u);", 1),
    ]:
        with mutant(work / "ipcc.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "2bd0bed1ff57fb4661d3cf5347d228fc6e687fb83ed685db255ddfff28281250")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "ipcc.c", "/Foipcc.obj"], work)
    obj = (work / "ipcc.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "ipcc.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "ipcc.obj"], work)
    check(symbols.split() == ["venus_ipcc_key"], "exports")
    verify(obj, "b274599d4b47d0c6fe76e8c2be154adb0693c99cd21b321cc930794fa92d256a")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
