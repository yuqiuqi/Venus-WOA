"""Offline, fixed-input preview packager. No publication or device actions."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
VERSION = "0.1.0-preview.3"
SOURCES = ("go.mod", "model.go", "main.go", "main_test.go", "negative_test.go", "rehearsal_test.go",
           "package.py", "README.md", "RELEASE.md")
TARGETS = {"windows": "windows", "darwin": "macos", "linux": "linux"}
GO_LICENSE = "911f8f5782931320f5b8d1160a76365b83aea6447ee6c04fa6d5591467db9dad"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def document(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def notices(root):
    pieces = []
    for name, start, end in (("runtime/memmove_amd64.s", 1, 24),
                             ("math/log1p.go", 13, 18), ("math/exp.go", 29, 33),
                             ("math/atan.go", 36, 45)):
        lines = (root / "src" / name).read_text(encoding="utf-8").splitlines()
        pieces.append(name + "\n" + "\n".join(lines[start-1:end]))
    return ("\n\n".join(pieces) + "\n").encode()


def archive(path, files):
    with path.open("xb") as output:
        if path.suffix == ".zip":
            with zipfile.ZipFile(output, "w") as z:
                for name, data in sorted(files.items()):
                    member = zipfile.ZipInfo(name)
                    member.create_system = 3
                    member.external_attr = 0o100644 << 16
                    z.writestr(member, data, compress_type=zipfile.ZIP_DEFLATED)
        else:
            with gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0) as gz:
                with tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar:
                    for name, data in sorted(files.items()):
                        member = tarfile.TarInfo(name)
                        member.size = len(data)
                        member.mode = 0o755 if name == "venus" else 0o644
                        tar.addfile(member, io.BytesIO(data))
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            actual = {name: z.read(name) for name in z.namelist()}
    else:
        with tarfile.open(path) as tar:
            actual = {m.name: tar.extractfile(m).read() for m in tar}
    if actual != files:
        raise ValueError("archive readback mismatch")
    return sha(path.read_bytes())


def build(output, license_file):
    if f'version = "{VERSION}"' not in (ROOT / "model.go").read_text(encoding="utf-8"):
        raise ValueError("Source version differs from the candidate version.")
    if {p.name for p in ROOT.glob("*.go")} != {p for p in SOURCES if p.endswith(".go")}:
        raise ValueError("Go file set differs from the source archive")
    license_data = license_file.read_bytes()
    if sha(license_data) != GO_LICENSE:
        raise ValueError("Go license mismatch")
    license_text = (ROOT.parent / "LICENSE").read_bytes()
    if sha(license_text) != "ffcca38841adb694b6f380647e15f17c446a4d1656fed51a1e2041d064c94cc8":
        raise ValueError("project license mismatch")
    env = dict(os.environ, GOENV="off", GOFLAGS="", GOWORK="off", CGO_ENABLED="0",
               GOTOOLCHAIN="local", GOPROXY="off", GOAMD64="v1", GOARM64="v8.0")
    for key in ("GOOS", "GOARCH", "GOEXPERIMENT", "GODEBUG"):
        env.pop(key, None)

    def go(*args):
        return subprocess.check_output(["go", *args], cwd=ROOT, env=env).decode().strip()

    if go("env", "GOVERSION") != "go1.27.5":
        raise ValueError("require Go 1.27.5")
    flags = ["-p", "3", "-trimpath", "-buildvcs=false", "-tags=purego"]
    root = Path(go("env", "GOROOT"))
    extra = notices(root)
    patents = (root / "PATENTS").read_bytes()
    if (sha(extra) != "87b59739fede69150a764d3f005e016e64b6a8245abda9449479df5f2486580e"
            or sha(patents) != "96f408bfae65bf137fc2525d3ecb030271c50c1e90799f87abf8846d8dd505cc"):
        raise ValueError("Go notice mismatch")
    print(go("test", *flags, "-count=1", "./..."))
    output.mkdir(mode=0o700)
    common = {"GO-NOTICES": extra, "GO-PATENTS": patents, "LICENSE": license_text, "GO-LICENSE": license_data,
              "README.md": (ROOT / "README.md").read_bytes(),
              "RELEASE.md": (ROOT / "RELEASE.md").read_bytes()}
    sums = {}

    def emit(label, contents, deps, suffix=".tar.gz"):
        files = {**common, **contents}
        files["SBOM.json"] = document(dict(
            product="Venus Toolbox", version=VERSION, target=label, notices=["GO-NOTICES", "GO-PATENTS"],
            scope="synthetic-only", project_license="PolyForm-Noncommercial-1.0.0",
            toolchain="go1.27.5", runtime_license="GO-LICENSE", standard_packages=deps,
            files={key: sha(data) for key, data in files.items()}))
        name = "venus-toolbox-" + VERSION + "-" + label + suffix
        sums[name] = archive(output / name, files)

    emit("source", {"toolbox/" + name: (ROOT / name).read_bytes() for name in SOURCES}, [])
    with tempfile.TemporaryDirectory() as tmp:
        for system, label in TARGETS.items():
            for arch in ("amd64", "arm64"):
                env.update(GOOS=system, GOARCH=arch)
                target = label + "-" + ("x64" if arch == "amd64" else arch)
                binary = Path(tmp) / target
                go("build", *flags, "-ldflags=-buildid=", "-o", str(binary), ".")
                deps = go("list", "-buildvcs=false", "-tags=purego", "-deps",
                          "-f", "{{if .Standard}}{{.ImportPath}}{{else}}{{if ne .ImportPath \"venus.example/toolbox\"}}EXTERNAL{{end}}{{end}}", ".")
                if "EXTERNAL" in deps:
                    raise ValueError("unexpected dependency")
                win = system == "windows"
                emit(target, {"venus.exe" if win else "venus": binary.read_bytes()},
                     sorted(deps.splitlines()), ".zip" if win else ".tar.gz")
    (output / "SHA256SUMS").write_text("".join(
        f"{sums[key]}  {key}\n" for key in sorted(sums)), encoding="ascii", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("go_license", type=Path)
    args = parser.parse_args()
    build(args.output, args.go_license)
