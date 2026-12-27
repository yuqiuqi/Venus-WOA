"""Offline integration of 44 helpers. No driver loads or device operations."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

from integration import aggregate as prior
from audits.suite import read
from tools import platform_probe as probe
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

SOURCE = "b9ac4b627094563311ea45403cc67cd09c9cf33b"
BUNDLE = "b720621f1752595672c005bf34ed63ecc2a38644d579bb936f24962dbccfbd2e"
PRIOR = "ec5f83bc1abf476bbe76452b998d67f3b72671cfa43389424c03e096e1948486"
HOST = "082957e481433d55df0489205b2392f2912d01c68e4b3317d373bd5d7ccc4702"
GUEST = "dfe373e8aa12b6ca4ff28adbb9d58623a22389be3cf9bae147a1ca78b4e1f04e"
SUBSET = "060dd447f5f2cc3e8e2e4004e8b2897ab2b770f95eaea8a4304d54dda6622cae"
MISSING = (b"lld-link: error: undefined symbol: venus_battery_sample\n"
           b">>> referenced by capacity.obj:(venus_capacity_consensus)\n")
BASE = ROOT / "platform_checks"

# Features, report, public symbol, standalone guest, object and stdout digests.
PINS = {
    "capacity": ("P01", "capacity.md", "venus_capacity_consensus",
        "06dc21c936c3ad1f44f6ce9721d50d3b2332b5170d57857b3fe2534ab270faf9",
        "206ef4befdd2a0eebaf68555e8ede4605f0e0b62d9d9e333db7d80d092530bc2",
        "3a54ec2fb3c28aa0c3306dc75ab5bcdea1a57d3cf333f15f63457614d57d6069"),
    "dsp": ("A09", "dsp-reservations.md", "venus_dsp_map",
        "4c33385eeb44dad37005e7de83a77e580dfd603711bda5bd0637fb0c5a6723c2",
        "8b46a1a2f1bbb4f5b3eaafcd875589ece8e52cd6af06f9bb896a987434ec96d6",
        "10558fb079d4de2354c65d1bfa72fc9afe0d4e318f96a5db7e0c986b8aec5c15"),
    "events": ("P10", "battery-events.md", "venus_event_compare",
        "a01e3b5a14328a1a030d4e2aff5aee15dfa10d07085d209c902c8d306388f317",
        "767f547ed107deb566feabc8142bbd774ff8d8e187f05b11c1fa6e6f0b28680c",
        "073a193ae86a45ad617f5aab6b49e85180b8ea0652eededd7d7a0da0fea620e0"),
    "infrared": ("S08", "infrared.md", "venus_ir_observation",
        "29a82466ed1a39171d352aaf96b9f4716aca0f81dc5982a0d1fcd62df54fafa1",
        "64419d41ed71dc7f412b07d9368d9ff591d2dd977c1d8ed199f1c1b7faf610f4",
        "d08d1e5f6056a1482a5f6db2c665d1b075f7dccd62828614ed6fdf5260e2cd0c"),
    "ipcc": ("A09", "ipcc.md", "venus_ipcc_key",
        "2bd0bed1ff57fb4661d3cf5347d228fc6e687fb83ed685db255ddfff28281250",
        "b274599d4b47d0c6fe76e8c2be154adb0693c99cd21b321cc930794fa92d256a",
        "d2232cdc18d335c17d09c32749c1a17e46573b6a7918a11ea7c20a897872896e"),
    "pdc": ("P06,P07", "thermal-routing.md", "venus_pdc_spi",
        "19320bc5af988a7f095038297e87df78d9df0d02c96f443b88fe2d03e13889d9",
        "9b4f9ee33bb27afeacbc7c7814d1b7b4f824926eb4f6d0e3ab2796513e37ac07",
        "70837b1c52f963bcce42fca2e87bf87e75cc3b2bbbbf5ed320d4538c80e53860"),
    "scss": ("S01,S02,S03,S04,S05,R02", "sensor-interrupts.md", "venus_scss_diff",
        "37e7161b967bbd0f65545f4cce97e6a57dc7f9b0558226d6a6878e40f742889c",
        "738427cf536e64e28ffac3036565bb4d768bec5b929698b80764aca21bb29c41",
        "3938b69bf1c40c022f19fa65a3f0f69560632ea05bca1ad42d79e71252f04809"),
    "zones": ("P06,P07", "thermal-zones.md", "venus_zone_pair",
        "bdd90a33587ffc8b64c19a2aa0b1159dbc25ec8cc60acb10d916d09fa0cf88e3",
        "ba5a91f872cf66f581a1ffa1c1a023b5f0aaf689616dafd8b19c481873cc67d8",
        "83616861c3ebb432215096b58232b1554ee08660b16827b46fb0b54184b33977"),
}


def module(name):
    return "event" if name == "events" else name


def bundle():
    digest = sha256()
    paths = [ROOT / "integration/aggregate.py"]
    check(not BASE.is_symlink(), "platform root")
    for name in PINS:
        folder = BASE / name
        check(not folder.is_symlink() and folder.is_dir(), "platform directory")
        paths.extend(folder.iterdir())
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha256(read(path)).digest())
    return digest.hexdigest()


def missing(result, exists):
    check(result.returncode == 1 and not exists and result.stdout == b"" and
          result.stderr == MISSING, "missing battery diagnostic")
    return sha256(result.stderr).hexdigest()


def symbols(name, defined, refs):
    check(defined.split() == ["00000000", "T", PINS[name][2]], "definition " + name)
    check(refs == (["venus_battery_sample"] if name == "capacity" else []), "refs " + name)


def windows(work, helpers):
    check(prior.windows(work, helpers) == prior.EXPECTED_LINK, "prior links")
    objects = [name + ".obj" for name in prior.FUNCTIONS]
    functions = " ".join(prior.FUNCTIONS.values()).split()
    additions, group = [], []
    for name, (_, _, symbol, _, digest, _) in PINS.items():
        obj = module(name) + ".obj"
        src = BASE / name / (module(name) + ".c")
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/Itools",
             "/clang:-ffreestanding", "/c", str(src.relative_to(ROOT)), "/Fo" + str(work / obj)])
        verify(read(work / obj), digest)
        symbols(name, run(["llvm-nm", "--extern-only", "--defined-only", obj], work),
                run(["llvm-nm", "--undefined-only", "--just-symbol-name", obj], work).split())
        additions.append(symbol)
        group.append(obj)
    functions.extend(additions)
    objects.extend(group)
    check(len(set(objects)) == len(objects) == 44 and len(set(functions)) == len(functions) == 47,
          "joint link inventory")
    base = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib"]

    def attempt(args):
        return subprocess.run(base + args, cwd=work, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60)

    full = attempt(["/out:full.dll"] + ["/export:" + x for x in sorted(functions)] + objects)
    diagnostic = probe.blocked(full, (work / "full.dll").exists())
    verify(diagnostic.encode(), prior.LINK)
    subset = ["/out:platform.dll"] + ["/export:" + x for x in sorted(additions)]
    failure = attempt(subset + group)
    observed = missing(failure, (work / "platform.dll").exists())
    providers = group + ["battery.obj"]
    run(base + subset + providers, work)
    image = verify(read(work / "platform.dll"), SUBSET)
    info = run(["llvm-readobj", "--file-headers", "--coff-imports", "--coff-exports",
                "platform.dll"], work)
    exports = [s.strip()[6:] for s in info.splitlines() if s.strip().startswith("Name: ")]
    check("Machine: IMAGE_FILE_MACHINE_ARM64 " in info and
          "AddressOfEntryPoint: 0x0\n" in info and "Import {" not in info and
          info.count("Export {") == 8 and exports == sorted(additions), "PE profile")
    return (sha256(diagnostic.encode()).hexdigest(), sha256(image).hexdigest(), observed,
            len(objects), len(functions), len(providers), len(exports))


def stage(work):
    sources = prior.stage(work)
    entry = work / "entry.c"
    body = read(entry).decode()
    end = "return 0;}\n"
    check(body.endswith(end), "prior dispatch")
    body = body[:-len(end)]
    for i, name in enumerate(PINS, 20):
        src = BASE / name
        dest = work / src.relative_to(ROOT)
        dest.mkdir(parents=True)
        replay = import_module(f"platform_checks.{name}.replay")
        if name == "capacity":
            replay.oracle(dest)
            (dest / "battery.h").write_bytes(read(work / "tools/battery.h"))
        elif name != "events":
            replay.generate(dest)
        unit = module(name) + ".c"
        (dest / unit).write_bytes(read(src / unit))
        text = read(src / "matrix.c").decode()
        check(text.count("int main(void)") == 1, "matrix entry")
        (dest / "client.c").write_text(text.replace("int main(void)", f"int test{i}(void)"))
        sources.extend(str((dest / x).relative_to(work)) for x in (unit, "client.c"))
        body = f"int test{i}(void);\n" + body + f"if(test{i}()) return {i};\n"
    check(len(sources) == len(set(sources)) == 71, "source inventory")
    entry.write_text(body + end)
    return sources


def linux(work):
    sources = stage(work)
    results = []
    for cc, opts, launch, machine, pin in [
            ("gcc", ["-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"],
             ["./app"], 62, HOST),
            ("clang", ["--target=aarch64-linux-gnu", "-ffreestanding", "-nostdlib",
                       "-static", "-fuse-ld=lld", "-Wl,-e,_start", "tests/linux_start.S"],
             ["qemu-aarch64", "app"], 183, GUEST)]:
        flags = [cc, "-O2", "-Wall", "-Wextra", "-Werror", "-std=c11", "-I."]
        objects = []
        for index, src in enumerate(sources):
            obj = f"unit{index}.o"
            compile_opts = opts if cc == "gcc" else opts[:2]
            run(flags + compile_opts + ["-c", src, "-o", obj], work)
            objects.append(obj)

        def execute(expected):
            run(flags + opts + objects + ["entry.c", "-o", "app"], work)
            data = read(work / "app")
            probe.architecture(data, machine)
            if not expected:
                verify(data, pin)
            check(run(launch, work, rc=expected) == "", "matrix output")
            return sha256(data).hexdigest()

        original = execute(0)
        killed = 0
        for i in range(1, 28):
            with mutant(work / "entry.c", f"if(test{i}())", f"if(!test{i}())"):
                check(execute(i) != original, "unchanged executable")
                killed += 1
        check(execute(0) == original and killed == 27, "restoration")
        results.append(original)
    return (*results, killed)


def exercise(helpers):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        work = Path(tmp).resolve()
        return windows(work, helpers), linux(work)


def baseline():
    data = prior.report()
    verify((json.dumps(data, sort_keys=True, indent=2) + "\n").encode(), PRIOR)
    return data


def report(combined=False):
    check(bundle() == BUNDLE, "input drift")
    data = baseline()
    receipt = exercise(data["helpers"]) if combined else None
    if combined:
        expected = (prior.LINK, SUBSET, sha256(MISSING).hexdigest(), 44, 47, 9, 8)
        check(receipt == (expected, (HOST, GUEST, 27)), "combined receipts")
        (full, subset, negative, count, functions, providers, exports), (host, guest, kills) = receipt
        data["combined"] = dict(arm64_objects=count, requested_functions=functions, pe_link="BLOCKED",
                                blockers=["__security_check_cookie", "__security_cookie"],
                                providers={"pair": "gpio", "capacity": "battery"},
                                affected=["usb_irq", "haptic"], link_diagnostic_sha256=full,
                                missing_battery_sha256=negative,
                                subset_sha256=subset, subset_objects=providers, subset_exports=exports,
                                linux_native=host, linux_qemu_user=guest,
                                dispatch_mutants_killed_per_target=kills, wdk="NOT_ATTEMPTED",
                                windows="NOT_RUN", physical="NOT_TESTED")
    features = {row["ID"]: row for row in data["features"]}
    for name, (ids, doc, _, guest, obj, stdout) in PINS.items():
        source = read(BASE / name / (module(name) + ".c"))
        check((ROOT / "docs/research" / doc).is_file(), "report")
        keys = ids.split(",")
        data["helpers"].append(dict(helper=name, features=keys, report=doc,
                                    c_sha256=sha256(source).hexdigest(), linux_arm64_elf=guest,
                                    arm64_coff=obj, output_sha256=stdout, replay="NOT_RUN",
                                    command=["python3", "-B", "-m", f"platform_checks.{name}.replay"]))
        for key in keys:
            features[key]["helpers"].append(name)
    check(len(features) == 68 and sum(bool(r["helpers"]) for r in features.values()) == 42,
          "evidence references")
    data["input_commit"] = SOURCE
    data["prior_report_sha256"] = PRIOR
    data["platform_bundle"] = BUNDLE
    baseline()
    check(bundle() == BUNDLE, "changed inputs")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--combined", action="store_true")
    print(json.dumps(report(parser.parse_args().combined), sort_keys=True, indent=2))
