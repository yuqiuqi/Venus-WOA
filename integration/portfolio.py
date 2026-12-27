"""Offline 68-row report with a 59-object diagnostic and separate source audits."""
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

from audits.suite import read
from integration import joined as j
from tools import platform_probe as probe
from tools.reverse_review import ROOT, run
from tools.ufs import check, verify

SOURCE = "5ee6fb9d5c0cd10010c4e7a3fe9a1af75633aef5"
PRIOR = "db96ecf407da9499d7b323c62eceaba20efdf8806e5e96c975c103737f0de453"
BUNDLE = "4da45d643d48736a465d0e4e1a3a3f39ed3ab2663cd5bdc12ab10b030b6b24a9"
HOST = "d7cfac8a23fe6576c0fd7be9308faf4d5a683219cb717d188512a5fe6cf4006e"
GUEST = "65cfe98bb4a2baea84eedc66272f68faeae1f1e6d7be3d5980aea24412a3fb8e"
SUBSET = "1d776d0cbc1e0e674a5546a2a7c810d25cff792424c0a99fdab3b6ab2f194185"
PINS = {
    "notify": ("P10", "venus_notify_delta",
        "478ca5280df98655b7cf116b36e891e8b599e6af803af7c83e35a73be5172a89",
        "c6ff87fdfae9adf01f4c44d1f8ce07f7c7a41380185c61331323dbc82a71439f",
        "f958d229b5850efd257c8ba7cd3f526354db6cdaeb79cbf7995aa13e32d62b6d"),
    "satellite": ("N08", "venus_satellite_used",
        "979fbcd10e2c3aadae8c445e40c849fb08035e6aa90b1015f06f2730273cb9c3",
        "c62d692dc561064cf5b33294e4d99a5de4a3b150870ace91ce7d728cc54b29d5",
        "4b85ba7028aa9ab8823bc5db93538c1adeef203f793ae6b17b8d897ec5426ad0"),
    "temperature": ("P06", "venus_temperature_conflicts",
        "9bfd994bba53ba85ffbe13c4ad3d2096be939e3c2332d92d9f4a4658093dccaf",
        "7c51a3d7848d4e1b07995e732cd0d024ad11d8f6d197a0f88720e8e0fde10c22",
        "692baa90251a3e8cf3ceaa27da79bf09ad69b6893df9b7229bc4947d3c4c7fad"),
    "thermal": ("P07", "venus_zone_snapshot",
        "e054678a40c0f0e639e584579af65b1be87d611d7ab61234a8a53ca7f270df3a",
        "edd9ee3f8f5b5bb7f2a5d2eb343f9a5152af74a9993559c6c5d876f942bca720",
        "b599466358d80364fa31a35b8f7108b1a4baa2fe9d9ceb70ec3f91b5d64e6fb8"),
    "wait": ("P06 P07", "venus_wait_mask",
        "859d7f232b8dc8f4087c54972d3511526fa563487a083cdcd250ff7dfde78022",
        "85ff986b10f7f225cad614cb6c2fe31e0f2b9a8bca4bc01b8ae19b6a121e4048",
        "f83f2565554e0e3251411eefcf8ac8ffa843baa85f4c504a96233dc0fa9bc118"),
}
AUDITS = {
    "abi": ("A11 P06 P07 N08", "validation.abi.replay",
            "1dcd04381363902dfc65d80ab02667b8b510b31f2e147c97941dbfdf12dc674d"),
    "gps": ("N08", "platform_checks.gps.mutate_gps",
            "71eb7be0352bb8c29832859d16c20ae9f7ef59b3d14818f067b1b78ac6de2ef6"),
    "hyp": ("A05 E04", "platform_checks.hyp.replay",
            "4a13d11993fd5eaabd96d56fac3c81dbfc2de2e6d3af045c0b524e1be85f742f"),
}
MISSING = (b"lld-link: error: undefined symbol: venus_zone_pair\n"
           b">>> referenced by thermal.obj:(venus_zone_snapshot)\n")


def bundle():
    digest = sha256(json.dumps([SOURCE, PINS, AUDITS], sort_keys=True).encode())
    paths = [ROOT/"integration/joined.py", ROOT/"tests/check_gps.py"]
    for name in sorted(set(PINS) | set(AUDITS)):
        folder = (ROOT/"validation" if name == "abi" else j.BASE) / name
        check(folder.is_dir() and not folder.is_symlink(), "source directory")
        paths.extend(folder.iterdir())
        paths.append(ROOT/"docs/research"/(name+".md"))
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha256(read(path)).digest())
    return digest.hexdigest()


def provider(result, exists):
    check(result.returncode == 1 and not exists and result.stdout == b"" and
          result.stderr == MISSING, "zone provider diagnostic")
    return sha256(result.stderr).hexdigest()


def windows(work):
    errors = {key: sha256(msg).hexdigest() for key, msg in j.MISSING.items()}
    check(j.windows(work) == (j.p.prior.LINK, j.SUBSET, errors, 54, 57, 8, 6), "previous link")
    objects, functions = j.prior_inventory()
    objects.extend(name+".obj" for name in sorted(j.PINS))
    functions.extend(row[1] for row in j.PINS.values())
    group, exports = [], []
    for name, (_, symbol, _, pin, _) in sorted(PINS.items()):
        obj = name+".obj"
        src = j.BASE/name/(name+".c")
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", str(src.relative_to(ROOT)), "/Fo"+str(work/obj)])
        verify(read(work/obj), pin)
        definition = run(["llvm-nm", "--extern-only", "--defined-only", obj], work).split()
        refs = run(["llvm-nm", "--undefined-only", "--just-symbol-name", obj], work).split()
        check(definition == ["00000000", "T", symbol] and
              refs == (["venus_zone_pair"] if name == "thermal" else []), "symbols "+name)
        group.append(obj)
        exports.append(symbol)
    objects.extend(group)
    functions.extend(exports)
    check(len(objects) == len(set(objects)) == 59 and
          len(functions) == len(set(functions)) == 62, "combined inventory")
    base = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib"]

    def attempt(args):
        return subprocess.run(base + args, cwd=work, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60)

    full = attempt(["/out:all.dll"] + ["/export:"+x for x in sorted(functions)] + objects)
    diagnostic = probe.blocked(full, (work/"all.dll").exists())
    verify(diagnostic.encode(), j.p.prior.LINK)
    subset = ["/out:extension.dll"] + ["/export:"+x for x in sorted(exports)] + group
    output = work/"extension.dll"
    missing = provider(attempt(subset), output.exists())
    run(base + subset + ["zones.obj"], work)
    image = read(output)
    verify(image, SUBSET)
    info = run(["llvm-readobj", "--file-headers", "--coff-imports", "--coff-exports",
                output.name], work)
    names = [s.strip()[6:] for s in info.splitlines() if s.strip().startswith("Name: ")]
    check("Machine: IMAGE_FILE_MACHINE_ARM64 " in info and
          "AddressOfEntryPoint: 0x0\n" in info and "Import {" not in info and
          info.count("Export {") == 5 and names == sorted(exports), "PE profile")
    return (sha256(diagnostic.encode()).hexdigest(), sha256(image).hexdigest(),
            len(objects), len(functions), len(group)+1, len(names), missing)


def linux(work):
    sources = j.stage(work)
    entry = work/"entry.c"
    body = read(entry).decode()
    end = "return 0;}\n"
    check(body.endswith(end), "previous dispatch")
    body = body[:-len(end)]
    for i, name in enumerate(sorted(PINS), 38):
        source = j.BASE/name
        dest = work/source.relative_to(ROOT)
        dest.mkdir()
        replay = import_module(f"platform_checks.{name}.replay")
        vectors = "".join(replay.emit()).encode("ascii")
        replay.pinned("oracle.inc" if name == "thermal" else "oracle", vectors)
        (dest/"oracle.inc").write_bytes(vectors)
        unit = name+".c"
        (dest/unit).write_bytes(read(source/unit))
        matrix = read(source/"matrix.c").decode()
        check(matrix.count("int main(void)") == 1, "entry")
        (dest/"client.c").write_text(matrix.replace("int main(void)", f"int test{i}(void)"))
        sources.extend(str((dest/x).relative_to(work)) for x in (unit, "client.c"))
        body = f"int test{i}(void);\n" + body + f"if(test{i}()) return {i};\n"
    check(len(sources) == len(set(sources)) == 101, "source count")
    entry.write_text(body + end)
    return j.run_matrices(work, sources, HOST, GUEST, 42)


def exercise():
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        work = Path(tmp).resolve()
        return windows(work), linux(work)


def baseline():
    data = j.report()
    verify((json.dumps(data, sort_keys=True, indent=2) + "\n").encode(), PRIOR)
    return data


def report(combined=False):
    check(bundle() == BUNDLE, "input drift")
    data = baseline()
    if combined:
        receipt = exercise()
        expected = (j.p.prior.LINK, SUBSET, 59, 62, 6, 5, sha256(MISSING).hexdigest())
        check(receipt == (expected, (HOST, GUEST, 42)), "combined receipts")
        data["combined"] = dict(arm64_objects=59, requested_functions=62, pe_link="BLOCKED",
                                blockers=["__security_check_cookie", "__security_cookie"],
                                providers={"pair": ["gpio"], "capacity": ["battery"],
                                           "first": ["buttons", "polarity"], "thermal": ["zones"]},
                                affected=["usb_irq", "haptic"], link_diagnostic_sha256=j.p.prior.LINK,
                                missing_provider_sha256={"zones": receipt[0][-1]},
                                subset_sha256=SUBSET, subset_objects=6, subset_exports=5,
                                linux_native=HOST, linux_qemu_user=GUEST,
                                dispatch_mutants_killed_per_target=42, wdk="NOT_ATTEMPTED",
                                windows="NOT_RUN", physical="NOT_TESTED")
    features = {row["ID"]: row for row in data["features"]}
    for name, (ids, _, guest, obj, stdout) in sorted(PINS.items()):
        source = read(j.BASE / name / (name + ".c"))
        doc = name + ".md"
        check((ROOT / "docs/research" / doc).is_file(), "report")
        keys = ids.split()
        data["helpers"].append(dict(helper=name, features=keys, report=doc,
                                    c_sha256=sha256(source).hexdigest(), linux_arm64_elf=guest,
                                    arm64_coff=obj, output_sha256=stdout, replay="NOT_RUN",
                                    command=["python3", "-B", "-m", f"platform_checks.{name}.replay"]))
        for key in keys:
            features[key]["helpers"].append(name)
    data["audits"] = {}
    for row in features.values():
        row["audits"] = []
    for name, (ids, module, pin) in sorted(AUDITS.items()):
        data["audits"][name] = dict(features=ids.split(), report=name+".md", output_sha256=pin,
                                    command=["python3", "-B", "-m", module], replay="NOT_RUN")
        for key in ids.split():
            features[key]["audits"].append(name)
    check(len(features) == 68 and sum(bool(r["helpers"]) for r in features.values()) == 50,
          "evidence references")
    data["input_commit"] = SOURCE
    data["prior_report_sha256"] = PRIOR
    data["portfolio_bundle"] = BUNDLE
    baseline()
    check(bundle() == BUNDLE, "changed inputs")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--combined", action="store_true")
    print(json.dumps(report(parser.parse_args().combined), sort_keys=True, indent=2))
