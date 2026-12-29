"""Compare sealed helper code with a guarded ARM64 COFF rebuild. No link or load."""
import json
from pathlib import Path
import re
from struct import unpack_from
from tempfile import TemporaryDirectory

from integration import library as lib
from tools.reverse_review import run
from tools.ufs import check, verify

GUARDED = "da1feab1b87a86ab0a32460d698069a6c85730abb1d579a811a8e48c93c2eeb1"
SOURCE = ("typedef unsigned (*callback)(unsigned); "
          "unsigned sample(callback fn,unsigned value){return fn(value);}")


def feature(symbols, guarded):
    markers = [line for line in symbols.splitlines() if "@feat.00" in line]
    expected = "00000800" if guarded else "00000000"
    check(markers == [expected + " a @feat.00"], "feature marker")


def text_bytes(blob):
    # Only the first section of the two pinned object inventories.
    check(len(blob) >= 60 and blob[:2] == b"\x64\xaa" and
          blob[20:28] == b".text\0\0\0", "first section")
    count, = unpack_from("<H", blob, 2)
    size, offset = unpack_from("<II", blob, 36)
    check(count > 0 and blob[16:18] == bytes(2) and size > 0 and
          20 + 40 * count <= offset <= len(blob) - size, "text bounds")
    return blob[offset:offset + size]


def control(symbols, assembly):
    feature(symbols, True)
    check(re.findall(r"^\s*U (\S+)$", symbols, re.M) == ["__guard_check_icall_fptr"],
          "indirect call dependency")
    check(re.findall(r"\b(bl?r\s+x\d+)\b", assembly) == ["blr\tx8", "br\tx2"],
          "control branches")


def compare(work):
    baseline = lib.build(work)
    flags = [*lib.api.CL, "/guard:cf", lib.unwind.FLAG, "/Oy-",
             "/clang:-Wmissing-prototypes", "/FI" + lib.req.EXPANDED_HEADER]
    flags.extend("/FIintegration/" + key + ".h" for key in lib.ADDED)
    names = []
    for key, item in sorted(baseline["objects"].items()):
        name = key + ".obj"
        names.append(name)
        original = verify(lib.api.read(work / name), item["coff"])
        feature(run(["llvm-nm", name], work), False)
        run([*flags, item["source"], "/Fohelper.obj"], work)
        feature(run(["llvm-nm", "helper.obj"], work), True)
        check(lib.api.undefined(work, "helper.obj") == item["needs"], "dependency drift")
        check(text_bytes(original) == text_bytes(lib.api.read(work / "helper.obj")), "code drift")
        (work / "helper.obj").replace(work / name)
    run(["llvm-lib", "/WX", "/machine:arm64", "/out:guard.lib", *reversed(names)], work)
    verify(lib.api.read(work / "guard.lib"), GUARDED)
    (work / "control.c").write_text(SOURCE, encoding="ascii")
    run([*lib.api.CL, "/guard:cf", "control.c", "/Focontrol.obj"], work)
    control(run(["llvm-nm", "control.obj"], work), run(["llvm-objdump", "-d", "control.obj"], work))
    return dict(original=baseline["archive"], guarded=GUARDED, equal_text_sections=len(names),
                indirect_control="__guard_check_icall_fptr", windows_link="NOT_RUN")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        print(json.dumps(compare(Path(folder)), sort_keys=True))
