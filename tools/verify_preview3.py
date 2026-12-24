"""Verify the exact private preview.3 builds from a trusted project checkout."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import zipfile

from .checkpoint_cases import cases, require

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "7d0803f019bce8259940ffb6584e324bb8940c7461e4326c1064d33d6ecbbbf4"


def digest(data):
    return sha256(data).hexdigest()


def verify(folder):
    manifest = (folder / "SHA256SUMS").read_bytes()
    require(digest(manifest) == MANIFEST, "unapproved manifest")
    rows = [line.split() for line in manifest.decode("ascii").splitlines()]
    require({p.name for p in folder.iterdir()} == {"SHA256SUMS", *(n for _, n in rows)}, "file set")
    archives = {}
    for expected, name in rows:
        data = (folder / name).read_bytes()
        require(digest(data) == expected, name)
        archives[name] = data
    for name, data in archives.items():
        if name.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                files = {n: z.read(n) for n in z.namelist()}
                require(len(z.infolist()) == len(files), name)
        else:
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
                files = {m.name: t.extractfile(m).read() for m in t if m.isfile()}
                require(len(t.members) == len(files), name)
        sb = json.loads(files.pop("SBOM.json"))
        label = sb["target"]
        require(sb["files"] == {n: digest(b) for n, b in files.items()}, name)
        require(sb["version"] == "0.1.0-preview.3" and sb["scope"] == "synthetic-only"
                and sb["toolchain"] == "go1.27.5" and name.startswith("venus-toolbox-0.1.0-preview.3-" + label + "."), name)
        for key, pin in {"GO-LICENSE": "911f8f5782931320f5b8d1160a76365b83aea6447ee6c04fa6d5591467db9dad",
                         "GO-NOTICES": "87b59739fede69150a764d3f005e016e64b6a8245abda9449479df5f2486580e",
                         "GO-PATENTS": "96f408bfae65bf137fc2525d3ecb030271c50c1e90799f87abf8846d8dd505cc"}.items():
            require(digest(files[key]) == pin, key)
        require(files["LICENSE"] == (ROOT / "LICENSE").read_bytes(), name)
        for n in ("README.md", "RELEASE.md"):
            require(files[n] == (ROOT / "toolbox" / n).read_bytes(), n)
        if label == "source":
            for path in (ROOT / "toolbox").iterdir():
                if path.is_file() and path.suffix in (".go", ".mod", ".md", ".py"):
                    require(path.read_bytes() == files["toolbox/" + path.name], path.name)
            print(label, "source compared")
            continue
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / ("venus.exe" if label.startswith("windows") else "venus")
            binary.write_bytes(files[binary.name])
            description = subprocess.check_output(["file", "-b", binary], text=True).lower()
            system, arch = label.split("-")
            require({"macos": "mach-o", "windows": "pe32+", "linux": "elf 64-bit"}[system] in description
                    and any(word in description for word in
                            (("arm64", "aarch64") if arch == "arm64" else ("x86-64", "x86_64"))), description)
            print(label, digest(binary.read_bytes()), description.split(",")[0])
            if system == "linux":
                binary.chmod(0o700)
                cases([binary] if arch == "x64" else ["qemu-aarch64", binary], root, False)
                print(label, "checkpoint cases passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)
