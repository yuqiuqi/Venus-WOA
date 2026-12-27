"""Offline integration of 54 helpers. No driver loads or device operations."""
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

from integration import platforms as p
from audits.suite import read
from tools import platform_probe as probe
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

SOURCE = "ea265c45e45ea5633c7298071fb7ad76423db2d4"
BUNDLE = "cf55ceabdcfd2bd8ac1d9c8d3ffdedba6b8ba706afc9b1608dfcec9d1edeb552"
PRIOR = "56b33997a1111427396b725c9c69b3df7e6ea437d2c10780075d640fd254388b"
HOST = "3651501f2d6240cae457780bae0b70dff04c37b2f1979d9de98ac646f2c1d5f4"
GUEST = "ef2563f6928fb42f09fd824c82fcf0aec36d5d17fbb7039d090b18f6fbf1fc47"
SUBSET = "8dc69e988db238eece4f2a721a390a9dce3527bc98fdc27c996ccd24d30ddec0"
BASE = ROOT / "platform_checks"

# Requirement references, export, guest ELF, ARM64 COFF and individual stdout.
PINS = {
    "debounce": ("A11", "venus_volume_trace",
        "f3d5f3869ab8d5804b282321936da2beeed7a756a8fd0c1a3c1eb02b5ddb73b3",
        "9e66bb9e76ad03595cd53d46ce3b943b992d6c5d2196b79cb2da78edd657f6aa",
        "aee84914cae30d30d7b9441fc514683fb5ebb1494e93ba60169d4a5e89867c80"),
    "first": ("A11", "venus_first_irq",
        "ad01f16e99d03ef14eec7d3f89b0de251958adf57633d7ef27d47024c97116b1",
        "ecaa753abb2b5ad80cb717128fd3a873fc5bdc358ffd3131e1c214d9899f7dcf",
        "3e82b75a9fef843bc86868b87a3224c3c10a5d8e32b0873dca3a8dfccd2a91de"),
    "mask": ("A11", "venus_pm01_support",
        "e95b1866176e37b3b2c1d74224e0980007e41a4c6f75d25a171b35ff49ad6535",
        "ff1232e63b2a299076480a3f49db7fb02d977588bee91fbdfad0a286a67d8b10",
        "fa6d97ca29b9f68540aeef85d0d9d88f205307842f11f8b0807f8c24f5673364"),
    "parent": ("P08", "venus_idle_us",
        "5ec25e602d34b812aedc8f30589242f5dd9ef38f5d63f6e87ee0807c94b4e5de",
        "c81a5e5e1684e1513fbe695efec67cca3d9078f1cd09847ff513c6d8e035c9e2",
        "0f6b92a7cc757efd650c17edaf1501fc8f4d45040c1a65658b1a253862d33f50"),
    "residency": ("P08 P09", "venus_sleep_stat",
        "165b9078678e032db10fe3dfa892972fcc4423315537cc34330612c6aa304f03",
        "cb8ea2e236567c95ea2148d678ae70947ca65e6fe6b19e128a991a77f9c6cb13",
        "c5f72b3d6b8ee84ebbae2fbd8b565c1b3ca022086dd81637453e470e79676d86"),
    "wired": ("P02", "venus_usb_observation",
        "ccf42bfd2b24a1fcc6dc3551dbe3b0ec1cae6273194142bcef7b5259fd37265e",
        "b1881f6d5e3de5c7840e56e735cb6992c05f24918cf19b9703de971a61021825",
        "f91cc76218b42771eac2cb262cace4aa954312d79fc512d459d4e0131dbd8110"),
}


def bundle():
    digest = sha256()
    digest.update(json.dumps([SOURCE, PINS], sort_keys=True, separators=(",", ":")).encode())
    paths = [ROOT / "integration/platforms.py"]
    check(not BASE.is_symlink(), "platform root")
    for name in sorted(PINS):
        folder = BASE / name
        check(not folder.is_symlink() and folder.is_dir(), "platform directory")
        paths.extend(folder.iterdir())
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha256(read(path)).digest())
    return digest.hexdigest()


MISSING = {
    "buttons": (b"lld-link: error: undefined symbol: venus_button_diff\n"
                b">>> referenced by first.obj:(venus_first_irq)\n"),
    "polarity": (b"lld-link: error: undefined symbol: venus_active_both\n" +
                 b">>> referenced by first.obj:(venus_first_irq)\n" * 3),
}


def omission(name, result, exists):
    check(result.returncode == 1 and not exists and result.stdout == b"" and
          result.stderr == MISSING[name], "missing " + name)
    return sha256(result.stderr).hexdigest()


def symbols(name, defined, refs):
    check(defined.split() == ["00000000", "T", PINS[name][1]], "definition " + name)
    expected = ["venus_active_both", "venus_button_diff"] if name == "first" else []
    check(refs == expected, "references " + name)


def prior_inventory():
    objects = [name + ".obj" for name in p.prior.FUNCTIONS]
    objects.extend(p.module(name) + ".obj" for name in sorted(p.PINS))
    functions = " ".join(p.prior.FUNCTIONS.values()).split()
    functions.extend(row[2] for row in p.PINS.values())
    return objects, functions


def windows(work):
    # The previous builder expects the 36-helper input to its own expansion.
    earlier = p.windows(work, p.baseline()["helpers"])
    check(earlier == (p.prior.LINK, p.SUBSET, sha256(p.MISSING).hexdigest(), 48, 51, 13, 12),
          "prior link probes")
    objects, functions = prior_inventory()
    additions, group = [], []
    for name, (_, symbol, _, digest, _) in sorted(PINS.items()):
        obj = name + ".obj"
        src = BASE / name / (name + ".c")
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
    check(len(set(objects)) == len(objects) == 54 and len(set(functions)) == len(functions) == 57,
          "joint link inventory")
    base = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib"]

    def attempt(args):
        return subprocess.run(base + args, cwd=work, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60)

    full = attempt(["/out:combined.dll"] + ["/export:" + x for x in sorted(functions)] + objects)
    diagnostic = probe.blocked(full, (work / "combined.dll").exists())
    verify(diagnostic.encode(), p.prior.LINK)
    subset = ["/out:group.dll"] + ["/export:" + x for x in sorted(additions)]
    providers = group + ["buttons.obj", "polarity.obj"]
    output = work / "group.dll"
    failures = {}
    for name in MISSING:
        result = attempt(subset + [obj for obj in providers if obj != name + ".obj"])
        failures[name] = omission(name, result, output.exists())
    run(base + subset + providers, work)
    image = verify(read(output), SUBSET)
    info = run(["llvm-readobj", "--file-headers", "--coff-imports", "--coff-exports",
                "group.dll"], work)
    exports = [s.strip()[6:] for s in info.splitlines() if s.strip().startswith("Name: ")]
    check("Machine: IMAGE_FILE_MACHINE_ARM64 " in info and
          "AddressOfEntryPoint: 0x0\n" in info and "Import {" not in info and
          info.count("Export {") == 6 and exports == sorted(additions), "PE profile")
    return (sha256(diagnostic.encode()).hexdigest(), sha256(image).hexdigest(), failures,
            len(objects), len(functions), len(providers), len(exports))


def stage(work):
    sources = p.stage(work)
    entry = work / "entry.c"
    body = read(entry).decode()
    end = "return 0;}\n"
    check(body.endswith(end), "prior dispatch")
    body = body[:-len(end)]
    for i, name in enumerate(sorted(PINS), 32):
        src = BASE / name
        dest = work / src.relative_to(ROOT)
        dest.mkdir()
        replay = import_module(f"platform_checks.{name}.replay")
        vectors = "".join(replay.emit()).encode("ascii")
        replay.pinned("oracle.inc" if name == "first" else "oracle", vectors)
        (dest / "oracle.inc").write_bytes(vectors)
        if name == "first":
            (dest / "buttons.h").write_bytes(read(work / "tools/buttons.h"))
        unit = name + ".c"
        (dest / unit).write_bytes(read(src / unit))
        text = read(src / "matrix.c").decode()
        check(text.count("int main(void)") == 1, "matrix entry")
        (dest / "client.c").write_text(text.replace("int main(void)", f"int test{i}(void)"))
        sources.extend(str((dest / x).relative_to(work)) for x in (unit, "client.c"))
        body = f"int test{i}(void);\n" + body + f"if(test{i}()) return {i};\n"
    check(len(sources) == len(set(sources)) == 91, "source inventory")
    entry.write_text(body + end)
    return sources


def linux(work):
    return run_matrices(work, stage(work), HOST, GUEST, 37)


def run_matrices(work, sources, host, guest, total):
    results = []
    for cc, opts, launch, machine, pin in [
            ("gcc", ["-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"],
             ["./app"], 62, host),
            ("clang", ["--target=aarch64-linux-gnu", "-ffreestanding", "-nostdlib",
                       "-static", "-fuse-ld=lld", "-Wl,-e,_start", "tests/linux_start.S"],
             ["qemu-aarch64", "app"], 183, guest)]:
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
        for i in range(1, total+1):
            with mutant(work / "entry.c", f"if(test{i}())", f"if(!test{i}())"):
                check(execute(i) != original, "unchanged executable")
                killed += 1
        check(execute(0) == original and killed == total, "restoration")
        results.append(original)
    return (*results, killed)


def exercise():
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        work = Path(tmp).resolve()
        return windows(work), linux(work)


def baseline():
    data = p.report()
    verify((json.dumps(data, sort_keys=True, indent=2) + "\n").encode(), PRIOR)
    return data


def report(combined=False):
    check(bundle() == BUNDLE, "input drift")
    data = baseline()
    if combined:
        receipt = exercise()
        errors = {key: sha256(msg).hexdigest() for key, msg in MISSING.items()}
        expected = (p.prior.LINK, SUBSET, errors, 54, 57, 8, 6)
        check(receipt == (expected, (HOST, GUEST, 37)), "combined receipts")
        data["combined"] = dict(arm64_objects=54, requested_functions=57, pe_link="BLOCKED",
                                blockers=["__security_check_cookie", "__security_cookie"],
                                providers={"pair": ["gpio"], "capacity": ["battery"],
                                           "first": ["buttons", "polarity"]},
                                affected=["usb_irq", "haptic"], link_diagnostic_sha256=p.prior.LINK,
                                missing_provider_sha256=errors, subset_sha256=SUBSET,
                                subset_objects=8, subset_exports=6, linux_native=HOST,
                                linux_qemu_user=GUEST, dispatch_mutants_killed_per_target=37,
                                wdk="NOT_ATTEMPTED", windows="NOT_RUN", physical="NOT_TESTED")
    features = {row["ID"]: row for row in data["features"]}
    for name, (ids, _, guest, obj, stdout) in sorted(PINS.items()):
        source = read(BASE / name / (name + ".c"))
        doc = name + ".md"
        check((ROOT / "docs/research" / doc).is_file(), "report")
        keys = ids.split()
        data["helpers"].append(dict(helper=name, features=keys, report=doc,
                                    c_sha256=sha256(source).hexdigest(), linux_arm64_elf=guest,
                                    arm64_coff=obj, output_sha256=stdout, replay="NOT_RUN",
                                    command=["python3", "-B", "-m", f"platform_checks.{name}.replay"]))
        for key in keys:
            features[key]["helpers"].append(name)
    check(len(features) == 68 and sum(bool(r["helpers"]) for r in features.values()) == 49,
          "evidence references")
    data["input_commit"] = SOURCE
    data["prior_report_sha256"] = PRIOR
    data["joined_bundle"] = BUNDLE
    baseline()
    check(bundle() == BUNDLE, "changed inputs")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--combined", action="store_true")
    print(json.dumps(report(parser.parse_args().combined), sort_keys=True, indent=2))
