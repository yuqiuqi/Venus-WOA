"""Join recorded helper evidence and optionally run one combined diagnostic."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

from tools import boot, current, link_check, platform_probe as probe
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

SOURCE = "4b08cb91ee9635f1b3cc7d8f6f25b5adbf9db439"
BUNDLE = "c18fcbec59c8561fc006cec18fd0a68e0ed5277a9bb2c663f7642969446d5562"
# Requirement references, individual stdout, guest ELF and ARM64 COFF.
PINS = {
    "clone": ("V02 P07",
        "455a74564d48d78510a7157e7782b7081407af358d9f66b490404204dded2f12",
        "b939d85559355a41550c465ca0bfb28e0701f66193f0870ec908f7ccae07cf68",
        "b02971042344389c6fe8cbb476647c0ffc4b8b6c8fa5d7741bb3b215cd13dae2"),
    "ordinary": ("V02 P07",
        "751e4375a02a2d37bb498ae2fa251c8f796c76e0e2c77ec72c50590861990a0a",
        "38e56100cc7b6d95fecc555c97a3bff3e03400c1f8e101629ed6cf847aa72ff5",
        "3d91f9b2e65074025fd9016fcfda62025b3caf24bb48f964548ea59164494ee0"),
    "accessory": ("U04",
        "5796ea41d61c64b358928b1536356e04fc1c56da4d8fb660ef6421b0f046aee4",
        "3559f5d809c155604c1c61caaf6850a7db469b2600aade90ea38a43cf617279a",
        "a3af2a5b1e0871c7a71eb64dcc7fe3c0355fb4f0d4043c24257629ec58994b78"),
    "ucsi": ("U04 U03",
        "459a137ad290f9113e3bb46c4908a899ae26cae2ecfa0ac3b787a2ae47c3d63e",
        "daf9b1ad51dea91ccec24987a4102af56f07fb4fde6b57c0ed29959b5d5f9a41",
        "a4aad41c0c6922d6750969f0ff474fabbccd1f6a827a32c8d79b19b4a598f673"),
    "iso": ("U04",
        "6281adc3059fcda334ecedfcf8a49233dea8bb1f70b5fdd2831970729b59302e",
        "81a14e0ad5acd2760fb046d3b7ed4d4e5b81c48429b64e9c9a1d137ce3a85f3e",
        "5c9d94d6e224073f8a0a3ffd7d3650a2889c315c4e8aa9235ebb0a69818d5cbe"),
    "ddr": ("A03 A01",
        "39d201628f2d82e3cdd324bf5c4806b9e65cd9047dccebc30c72b3692db72ca1",
        "d686dabe3e2ae293f0be7c683370fa0f669491d177cc6e54e938e8abcc35f5a2",
        "77578df4631d59d7c8397e13ef72e2d0cd57185eb9977d3ebf46073f29cf2adb"),
    "handoff": ("A01 A03",
        "6b5ed4ebfb9a4e019f794bf124b10c6e484ecace1d87ba9bd13611ac11252e6e",
        "28abedc3b5ce75a4fd594c34ae96ac48e29926a7d2db53a66e9c6dd74e0ec7bf",
        "cae505f3d8ed6854d31a0cebc9a2daa63cd29c5748a1694acdbca10f79b716f8"),
    "gcd": ("A01 A03",
        "fcd2c25cc53d3ce8d723afd5b2d480232093297c8c257c4eb0750b5055d7311a",
        "d32f03023a1ac61f3d936fef42b83a92658b41a00097065d083bd74ba77b6659",
        "d758af1e87348f4bdff5f23957198b9fbecbd1f89badea2855ec05c9f3472a35"),
}
HOST = "910753cc9eb7328cc3bb5e0af33580476372cf5ad484d67dffef4c7c98369772"
GUEST = "d0e1f0520bd036150de9655d311c699cfb87b5215fea92638d6808f9a54048d5"


LINK = "194860ed1a97f9969021e7fa34e05bff426ee1262293a7a39c23ce68f0bbe39b"


def read(path):
    return boot.read(path.parent, path.name)


def bundle():
    digest = sha256()
    paths = [ROOT / "tools/current.py", *(ROOT / "audits").glob("*/*")]
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha256(read(path)).digest())
    return digest.hexdigest()


def validate(helpers):
    original = current.report()["helpers"]
    check(helpers[:18] == original and len(helpers) == 26, "helper inventory")
    for row, (name, (ids, output, guest, obj)) in zip(helpers[18:], PINS.items(), strict=True):
        check(row["helper"] == name and row["features"] == ids.split()
              and row["output_sha256"] == output and row["linux_arm64_elf"] == guest
              and row["arm64_coff"] == obj, "audit receipt")


def undefined(name, symbols):
    expected = link_check.COOKIES if name in ("usb_irq", "haptic") else set()
    check(symbols == expected, "runtime dependencies")


def windows(work, helpers):
    objects = []
    exports = link_check.EXPORTS + [v[0] for v in probe.EXTRA.values()]
    for row in helpers:
        name = row["helper"]
        src = f"audits/{name}/{name}.c" if name in PINS else f"tools/{name}.c"
        obj = name + ".obj"
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", src, "/Fo" + str(work / obj)])
        verify((work / obj).read_bytes(), row["arm64_coff"])
        symbols = link_check.run(work, "llvm-nm", "--undefined-only", "--just-symbol-name", obj)
        undefined(name, set(symbols.split()))
        if name in PINS:
            exports.extend(link_check.run(work, "llvm-nm", "--extern-only", "--defined-only",
                                          "--just-symbol-name", obj).decode("ascii").split())
        objects.append(obj)
    check(len(set(objects)) == len(objects) == 26 and len(set(exports)) == len(exports) == 29,
          "link inventory")
    args = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib", "/timestamp:0",
            "/wx", "/noimplib", "/out:full.dll"]
    result = subprocess.run(args + ["/export:" + symbol for symbol in sorted(exports)] + objects,
                            cwd=work, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    diagnostic = probe.blocked(result, (work / "full.dll").exists())
    return diagnostic, len(objects), len(exports)


def linux(work):
    from audits.clone.replay import cases
    from audits.accessory.replay import templates

    lines = ["static const struct { uint32_t v[7]; int expected; } rows[] = {"]
    for row, expected in cases():
        lines.append("{{%s},%d}," % (",".join(map(str, row)), expected))
    table = ("\n".join(lines) + "\n};\n").encode()
    verify(table, "518d80f6a0c75d228461572ec4a550d28212e72e9a3062a9baf48bd829b4facc")
    (work / "clone.inc").write_bytes(table)
    sample = b"\0" + b"".join(templates())
    (work / "sample.inc").write_text("static uint8_t sample[] = {" + ",".join(map(str, sample)) + "};\n")
    sources = [f"tools/{name}.c" for name in probe.inventory()]
    driver = ["int main(void) {"]
    clients = [ROOT / "tests/platform_client.c"]
    for name in sorted(PINS):
        clients.append(ROOT / "audits" / name / "matrix.c")
    for index, src in enumerate(clients, 1):
        if index > 1:
            name = src.parent.name
            sources.append(f"audits/{name}/{name}.c")
        text = read(src).decode()
        check(text.count("int main(void)") == 1, "matrix entry")
        folder = work / "tests" if index == 1 else work
        folder.mkdir(exist_ok=True)
        module = folder / f"run{index}.c"
        module.write_text(text.replace("int main(void)", f"int test{index}(void)"))
        driver.insert(0, f"int test{index}(void);")
        driver.append(f"if(test{index}()) return {index};")
        sources.append(module.relative_to(work).as_posix())
    entry = work / "entry.c"
    entry.write_text("\n".join(driver + ["return 0;}"]) + "\n")
    for path in [*ROOT.glob("tools/*.[ch]"), ROOT / "tests/linux_start.S", *ROOT.glob("audits/*/*.c")]:
        target = work / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(read(path))
    flags = ["-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", *sources, "entry.c"]

    def execute(code):
        observed = []
        for compiler, extra, command, machine, pin in [
            ("gcc", ["-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"],
             ["./app"], 62, HOST),
            ("clang", ["--target=aarch64-linux-gnu", "-ffreestanding", "-nostdlib", "-static",
                       "-fuse-ld=lld", "-Wl,-e,_start", "tests/linux_start.S"],
             ["qemu-aarch64", "app"], 183, GUEST),
        ]:
            run([compiler, *extra, *flags, "-o", "app"], work)
            data = (work / "app").read_bytes()
            probe.architecture(data, machine)
            if not code:
                verify(data, pin)
            output = run(command, work, rc=code)
            check(output == "", "unexpected matrix output")
            observed.append(sha256(data).hexdigest())
        check(len(observed) == 2, "incomplete architectures")
        return tuple(observed)

    baseline = execute(0)
    failures = []
    for index in range(1, 10):
        with mutant(entry, f"if(test{index}())", f"if(!test{index}())"):
            observed = execute(index)
            check(all(a != b for a, b in zip(observed, baseline, strict=True)), "unchanged mutant")
            failures.append(index)
    check(execute(0) == baseline and failures == list(range(1, 10)), "incomplete replay")
    return (*baseline, len(failures))


def combined(helpers):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        parent = Path(tmp).resolve()
        # Catch a misplaced client resolving ../tools before the staged headers.
        (parent / "tools").mkdir()
        (parent / "tools/battery.h").write_text("#error unexpected_outer_header\n")
        work = parent / "build"
        work.mkdir()
        link = windows(work, helpers)
        check(isinstance(link, tuple) and len(link) == 3 and isinstance(link[0], str)
              and link[1:] == (26, 29), "missing link receipt")
        diagnostic, objects, _ = link
        verify(diagnostic.encode(), LINK)
        observed = linux(work)
    check(observed == (HOST, GUEST, 9), "missing Linux receipts")
    host, guest, killed = observed
    return dict(linux_x64=host, linux_arm64=guest, qemu_user="PASS", linux_native="PASS",
                killed=killed, arm64_objects=objects, pe_link="BLOCKED", diagnostic=diagnostic,
                wdk="NOT_ATTEMPTED", windows="NOT_RUN")


def report(replay=False):
    check(bundle() == BUNDLE, "input drift")
    data = current.report()
    rows = {row["ID"]: row for row in data["features"]}
    helpers = data["helpers"]
    for name, (ids, output, guest, obj) in PINS.items():
        doc = name + ".md"
        check((ROOT / "docs/research" / doc).is_file(), "missing report")
        for feature in ids.split():
            rows[feature]["helpers"].append(name)
        src = ROOT / "audits" / name / (name + ".c")
        helpers.append(dict(helper=name, features=ids.split(), report=doc,
                            c_sha256=sha256(read(src)).hexdigest(), linux_arm64_elf=guest,
                            arm64_coff=obj, output_sha256=output, replay="NOT_RUN",
                            command=["python3", "-B", "-m", f"audits.{name}.replay"]))
    validate(helpers)
    result = combined(helpers) if replay else dict(status="NOT_RUN")
    check(bundle() == BUNDLE and current.bundle() == current.BUNDLE, "changed inputs")
    return dict(input_commit=SOURCE, extra_bundle=BUNDLE, original_bundle=current.BUNDLE,
                helpers=helpers, features=data["features"], combined=result,
                driver_states=data["driver_states"], windows=data["windows"],
                source_license=data["source_license"], scope=data["scope"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--combined", action="store_true", help="run the aggregate diagnostic")
    print(json.dumps(report(parser.parse_args().combined), sort_keys=True, indent=2))
