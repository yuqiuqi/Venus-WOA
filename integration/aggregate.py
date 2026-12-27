"""Offline evidence for 36 helpers. No Windows binary is ever loaded."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import platform
from struct import unpack_from
import subprocess
import sys
from tempfile import TemporaryDirectory

from audits import suite
from audits.suite import read
from tools import platform_probe as probe
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

SOURCE = "a88eff51bd79e08c2eccef69def5b946783f935c"
PRIOR = "836ae05e7f0c3dc18b6958baa820da5211f7d6e58427605514f587d7e01505a2"
BUNDLE = "0254272f0f27dfb983320e1edd7de57d4e91f135341ebbfb7f5d35a924f2738f"
SUBLINK = "2ab64ee672926c72393cb147b79532a57c1a1effff67f4d312802185d6152a99"
LINK = suite.LINK
EXPECTED_LINK = (LINK, 36, 39, SUBLINK, 10, 10)
HOST = "44cc3df045cb0eb6f163b99a9f55fc6e406ad6ab1b286569b563080f51ab2081"
GUEST = "3855b7d14418db9c105e7da0f7f24f7b129d6f8c30eb69f77f62c4cde33a05bd"

# Feature references, report, standalone stdout, guest ELF and ARM64 COFF.
PINS = {
    "adreno": ("V06", "adreno.md",
        "c743c785f2c6814efbbf615d2d7b08a50c72e8788e0af967da5a4fdad843e68c",
        "ce02b2976f7ebf723c23a7c9ace2d24a30b8782855c6b30248aafdf0894a1389",
        "b33623fc54609a24481ab5836d02a57552d18febcf5b5a3642eac3a2ae9b35bf"),
    "banks": ("A06", "gpio-banks.md",
        "da6cf66569fe8a816a57084f82a1d443d5c11ebb6cb2a15595d1116f504ffd0d",
        "bdab437396df58c45aa552d38158dc4cc2ef7f681212d36138a6714ae0abc285",
        "3c14a37c65f89706f8b1ddd90124195d13f682933010a38f88c9bd9c33baa99b"),
    "codec": ("V08", "codec.md",
        "7199b1ab1fb1e0bddf47ab63e3eb01d1291f76030b92599b38b0df6568d1fdbb",
        "2d8c3e50a8f9b81005dd482fbd3c8966eb5cabc0ce03060ecb3ca4d3d74b4aa6",
        "f4287b809451b7568a0506ff9acf263a54cd8dae3c87ecd4c5f9181c063f881b"),
    "gpio": ("A06", "gpio-domain.md",
        "d6d9d47c17a82b0de26934a01289af57fa9be541da1a906c0a660dbb935a21c5",
        "721150d12badf6581d2888fe509d78417b5f96926620463ed96a0abc7a2d05a9",
        "d646a1989f73dd53fb76042a5b83f34f3530fc5aa3e0cc4721a3d9ab65654152"),
    "hfi": ("V08", "hfi.md",
        "7fa383accb4381c958caea2beb7a734e2c04f46537048c73d206247441970ed9",
        "d041ddf5dc2bb2866bb15f5405800e3867fdd90d3397fc0da0c3f01beac6872b",
        "e0124ee63613b3177defef8d360807f549765d9a039b40570fee48be50aa04c4"),
    "hrv": ("V06", "hrv.md",
        "6d672c96848b6ca1e2cb7ece04c53b5266b709e3acd52340657df1b27b212666",
        "2f0c02e78cb221a95b4931bac57ade4840190fb6cb03e4939e7a2b518e7cf48b",
        "6a8ede89c5ec1a60624453e661fec56edbf02a7f663c94f74edf8a77786f50bb"),
    "pair": ("A06 V01 U04", "pair.md",
        "68b06805aac7704beeab60e3ec250973c05e5308cc3a4b75c9c985afe8fcf6d5",
        "2f77d34e232db6cdcad45491bdbb10410aba392de26800ce10d38456265c8b1b",
        "f8aeb16e658f186eeb51cc52eadfe26798fbc328ec1cc7c4787b246729861d30"),
    "polarity": ("A06", "audio-wake.md",
        "51ac3e3ba2d62342ebe45d7deabdbb8b5f36ee0d9fc620c42a95e40586ed6876",
        "843a729582ca1baa0c02fbbfa89dc8ef06c74652af97f409e2f9aeee15b3aca6",
        "17284e9a52503b927dcd42e739e61dba57c74a01bc1bad20079295c01ef7957d"),
    "revision": ("V06", "revision.md",
        "8120c0aaf635def20adab20da8ebbc6b86ff6ba079773f9a6a2aa7995b683a57",
        "90427617e36c34512842db607a8db547089eb4e0125f5205ac76733ca0e46f16",
        "41daf2ddd425fa428f8cbe43aeabe214fb223e9b1a948e391f79481c4b5a0ffa"),
    "video": ("V01 V08", "video.md",
        "93ee212d6cc1fb85245aaa905212f2b907e5a09d46f063936de97f4efdaa44f4",
        "2bd190af8b8d30c1553670a209d9066a6ff9da6339c57d8d86be41493adeb52b",
        "fe46772536e9c503d84b05eaf93891341141e228e3c2006fdf8d9f1473da0d3c"),
}
FUNCTIONS = {
    "storage": "venus_mask_match venus_overlap venus_spi_match",
    "ufs_clock": "venus_ufs_clocks",
    "usb_irq": "venus_usb_irq_diff",
    "battery": "venus_battery_sample",
    "layout": "venus_check",
    "panel": "venus_panel_us",
    "finger": "venus_finger",
    "swr": "venus_tx_index",
    "nfc": "venus_nfc_matches",
    "buttons": "venus_button_diff",
    "haptic": "venus_haptic_diff",
    "gpi": "venus_gpi_pair",
    "tm7": "venus_tm7_slot",
    "rtc": "venus_efi_calendar",
    "pci_intx": "venus_pci_intx",
    "h4": "venus_h4_prefix",
    "camera": "venus_camera_diff",
    "gamut": "venus_white_inside",
    "clone": "venus_clone_observation",
    "ordinary": "venus_ordinary_observation",
    "accessory": "venus_accessory_diff",
    "ucsi": "venus_ucsi_classify",
    "iso": "venus_iso_evidence",
    "ddr": "venus_interval_relation",
    "handoff": "venus_handoff_paths venus_stack_evidence",
    "gcd": "venus_gcd_pair",
    "adreno": "venus_adreno_coverage",
    "banks": "venus_bank_index",
    "codec": "venus_codec_screen",
    "gpio": "venus_gpio_domain",
    "hfi": "venus_hfi_compare",
    "hrv": "venus_hrv_compare",
    "pair": "venus_gpio_pair",
    "polarity": "venus_active_both",
    "revision": "venus_revision_compare",
    "video": "venus_video_compare",
}
CONSTANTS = {
    "nfc": ["??_C@_09IPGCOEDL@?2_SB?4GIO0?$AA@", "??_C@_09MJFJHFGM@?2_SB?4IC18?$AA@"],
    "camera": ["__xmm@00000010000000080000000400000002", "__xmm@00000100000000800000004000000020"],
}


def bundle():
    digest = sha256()
    base = ROOT / "contracts"
    check(not base.is_symlink() and {d.name for d in base.iterdir()} == set(PINS) and
          all(d.is_dir() and not d.is_symlink() for d in base.iterdir()), "contract directories")
    for path in sorted([ROOT / "audits/suite.py", *base.glob("*/*")]):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha256(read(path)).digest())
    return digest.hexdigest()


def inputs():
    prior = suite.report()
    verify((json.dumps(prior, sort_keys=True, indent=2) + "\n").encode(), PRIOR)
    for name, (ids, doc, stdout, guest, obj) in PINS.items():
        check((ROOT / "docs/research" / doc).is_file(), "missing report")
        src = read(ROOT / "contracts" / name / (name + ".c"))
        prior["helpers"].append(dict(helper=name, features=ids.split(), report=doc,
                                     c_sha256=sha256(src).hexdigest(), linux_arm64_elf=guest,
                                     arm64_coff=obj, output_sha256=stdout, replay="NOT_RUN",
                                     command=["python3", "-B", "-m", f"contracts.{name}.replay"]))
    return prior


def validate(rows):
    check([r["helper"] for r in rows] == list(FUNCTIONS) and len(rows) == 36 and
          rows == inputs()["helpers"], "helper receipts")


def dependencies(name, symbols):
    wanted = []
    if name == "pair":
        wanted = ["venus_gpio_domain"]
    if name in ("usb_irq", "haptic"):
        wanted = ["__security_check_cookie", "__security_cookie"]
    check(sorted(symbols) == wanted, "dependencies " + name)


def definitions(name, text):
    code, constants = [], []
    for line in text.splitlines():
        _, kind, symbol = line.split()
        check(kind in ("T", "R"), "unexpected symbol type")
        (code if kind == "T" else constants).append(symbol)
    check(sorted(code) == FUNCTIONS[name].split() and
          sorted(constants) == CONSTANTS.get(name, []), "definitions " + name)
    return code


def windows(work, rows):
    objects, exports, group, group_objects = [], [], [], []
    for row in rows:
        name = row["helper"]
        src = f"tools/{name}.c"
        if name in suite.PINS or name in PINS:
            folder = "contracts" if name in PINS else "audits"
            src = f"{folder}/{name}/{name}.c"
        obj = name + ".obj"
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", src, "/Fo" + str(work / obj)])
        verify(read(work / obj), row["arm64_coff"])
        dependencies(name, run(["llvm-nm", "--undefined-only", "--just-symbol-name", obj], work).split())
        names = definitions(name, run(["llvm-nm", "--extern-only", "--defined-only", obj], work))
        exports.extend(names)
        objects.append(obj)
        if name in PINS:
            group.extend(names)
            group_objects.append(obj)
    check(len(set(objects)) == len(objects) == 36 and len(set(exports)) == len(exports) == 39
          and len(group) == 10 and set(group_objects) == {name + ".obj" for name in PINS}, "link inventory")
    args = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib"]
    result = subprocess.run(args + ["/out:full.dll"] + ["/export:" + x for x in sorted(exports)]
                            + objects, cwd=work, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    diagnostic = probe.blocked(result, (work / "full.dll").exists())
    verify(diagnostic.encode(), LINK)

    run(args + ["/out:contracts.dll"] + ["/export:" + x for x in sorted(group)]
        + group_objects, work)
    data = verify(read(work / "contracts.dll"), SUBLINK)
    opt = unpack_from("<I", data, 60)[0] + 24
    check(data[opt-24:opt-18] == b"PE\0\0\x64\xaa" and
          unpack_from("<H", data, opt) == (0x20b,) and unpack_from("<I", data, opt+16) == (0,)
          and unpack_from("<I", data, opt+108) == (16,) and data[opt+120:opt+240] == bytes(120),
          "PE shape")
    info = run(["llvm-readobj", "--coff-imports", "--coff-exports", "contracts.dll"], work)
    observed = [s.strip()[6:] for s in info.splitlines() if s.strip().startswith("Name: ")]
    check("Import {" not in info and info.count("Export {") == 10 and observed == sorted(group),
          "contract exports")
    return (sha256(diagnostic.encode()).hexdigest(), len(objects), len(exports),
            sha256(data).hexdigest(), len(group_objects), len(observed))


def stage(work):
    # Recreate the existing public clone and accessory matrices without
    # reading board samples. Keep per-contract includes in separate folders.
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
    for path in [*ROOT.glob("tools/*.[ch]"), ROOT / "tests/linux_start.S"]:
        dest = work / path.relative_to(ROOT)
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(read(path))
    sources = [f"tools/{name}.c" for name in probe.inventory()]
    clients = [(ROOT / "tests/platform_client.c", "tests/client.c")]
    for directory, names in (("audits", sorted(suite.PINS)), ("contracts", sorted(PINS))):
        for name in names:
            src = ROOT / directory / name
            dest = work / directory / name
            dest.mkdir(parents=True)
            if directory == "contracts" and name not in ("banks", "gpio", "polarity"):
                import_module(f"contracts.{name}.replay").generate(dest)
            module = name + ".c"
            (dest / module).write_bytes(read(src / module))
            sources.append(f"{directory}/{name}/{module}")
            clients.append((src / "matrix.c", f"{directory}/{name}/client.c"))
    check(len(sources) == 36 and len(clients) == 19, "dispatch count")
    driver = ["int main(void) {"]
    for index, (path, target) in enumerate(clients, 1):
        text = read(path).decode()
        check(text.count("int main(void)") == 1, "matrix entry")
        (work / target).write_text(text.replace("int main(void)", f"int test{index}(void)"))
        driver.insert(0, f"int test{index}(void);")
        driver.append(f"if(test{index}()) return {index};")
        sources.append(target)
    (work / "entry.c").write_text("\n".join(driver + ["return 0;}"]) + "\n")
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
        for i in range(1, 20):
            with mutant(work / "entry.c", f"if(test{i}())", f"if(!test{i}())"):
                check(execute(i) != original, "unchanged executable")
                killed += 1
        check(execute(0) == original and killed == 19, "restoration")
        results.append(original)
    return (*results, killed)


def exercise(rows):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        work = Path(tmp).resolve()
        links = windows(work, rows)
        check(links == EXPECTED_LINK, "link receipt")
        observed = linux(work)
        check(observed == (HOST, GUEST, 19), "Linux receipts")
    return links, observed


def report(combined=False):
    check(bundle() == BUNDLE, "source drift")
    data = inputs()
    helpers, rows = data["helpers"], data["features"]
    validate(helpers)
    features = {r["ID"]: r for r in rows}
    for helper in helpers[26:]:
        for key in helper["features"]:
            features[key]["helpers"].append(helper["helper"])
    check(len(features) == len(rows) == 68 and sum(bool(r["helpers"]) for r in rows) == 36,
          "coverage")
    data["scope"] = ("Offline evidence only. Standalone receipts are recorded. Combined mode "
                     "runs synthetic Linux matrices and cross-link diagnostics without loading PE files.")
    data["input_commit"] = SOURCE
    data["contracts_bundle"] = BUNDLE
    data["prior_report_sha256"] = PRIOR
    if combined:
        receipt = exercise(helpers)
        check(receipt == (EXPECTED_LINK, (HOST, GUEST, 19)), "missing aggregate receipt")
        (full, objects, functions, subset, linked, exports), (host, guest, killed) = receipt
        data["combined"] = dict(arm64_objects=objects, requested_functions=functions, pe_link="BLOCKED",
                                blockers=["__security_check_cookie", "__security_cookie"],
                                providers={"pair": "gpio"}, affected=["usb_irq", "haptic"],
                                link_diagnostic_sha256=full, contract_only_pe_sha256=subset,
                                contract_only_objects=linked, contract_only_exports=exports,
                                linux_native=host, linux_qemu_user=guest,
                                dispatch_mutants_killed_per_target=killed, wdk="NOT_ATTEMPTED",
                                windows="NOT_RUN", physical="NOT_TESTED")
    check(bundle() == BUNDLE, "changed inputs")
    validate(helpers)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--combined", action="store_true")
    print(json.dumps(report(parser.parse_args().combined), sort_keys=True, indent=2))
