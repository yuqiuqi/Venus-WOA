"""Check an ordinary ARM64 layout probe object on binary stdin. Never load it."""
import argparse
from hashlib import sha256
import json
from struct import unpack_from
import sys

MAX_BYTES = 1024 * 1024
RECORD = "2527b46559d23de3eb8c941aa5ba7d1e8780ef4c186b417edbf83c7d88cc1109"
MARKERS = {"synthetic": b"venus_synthetic_layout", "installed": b"venus_installed_layout"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def inspect(data, profile):
    require(profile in MARKERS, "profile")
    require(20 <= len(data) <= MAX_BYTES, "extent")
    machine, sections, _, table, count, optional, characteristics = unpack_from("<HHIIIHH", data)
    require(machine == 0xaa64 and optional == 0, "ordinary ARM64 COFF")
    require(characteristics == 0, "file characteristics")
    require(1 <= sections <= 128 and 1 <= count <= 4096, "inventory")
    start = 20 + 40*sections
    strings = table + 18*count
    require(start <= table and strings+4 <= len(data), "tables")
    require(unpack_from("<I", data, strings)[0] == len(data)-strings, "string size")

    def long_name(offset):
        require(4 <= offset < len(data)-strings, "string offset")
        at = strings + offset
        end = data.find(b"\0", at, at+257)
        require(end > at, "string terminator")
        return data[at:end]

    def short_name(field):
        name = field.rstrip(b"\0")
        require(name and b"\0" not in name, "inline name")
        return name

    spans = []
    target = None
    for index in range(1, sections+1):
        field, virtual, address, size, raw, reloc, lines, nr, nl, flags = unpack_from(
            "<8sIIIIIIHHI", data, 20+40*(index-1))
        name = short_name(field)
        if name.startswith(b"/"):
            require(name[1:].isdigit(), "section name")
            name = long_name(int(name[1:]))
        require(not (virtual or address or reloc or lines or nr or nl), "non-data section")
        if size:
            require(start <= raw and raw+size <= table, "raw range")
            require(not flags & 0x20000020, "executable payload")
            spans.append((raw, raw+size))
        if name == b".vabi":
            require(target is None and size == 92, "record section")
            require(flags in {0x40000040 | (a << 20) for a in range(3, 15)}, "record flags")
            target = index
            digest = sha256(data[raw:raw+size]).hexdigest()
            require(digest == RECORD, "record digest")
    require(target is not None, "absent record")
    spans.sort()
    require(all(x[1] <= y[0] for x, y in zip(spans, spans[1:])), "overlap")

    companions = set()
    found = False
    i = 0
    while i < count:
        pos = table + i*18
        field, value, section, kind, storage, aux = unpack_from("<8sIhHBB", data, pos)
        require(i + aux < count, "aux extent")
        if field[:4] == bytes(4):
            name = long_name(unpack_from("<I", field, 4)[0])
        else:
            name = short_name(field)
        require(section == -1 or section == -2 or 1 <= section <= sections, "section number")
        if name in MARKERS.values():
            require(name == MARKERS[profile] and not found, "marker identity")
            require((value, section, kind, storage, aux) == (0, target, 0, 2, 0),
                    "marker binding")
            found = True
        elif storage == 2:
            require(section > 0 and section != target and not aux, "external alias")
            require(name not in companions, "duplicate external")
            companions.add(name)
        elif storage == 3:
            require(aux <= 1 and (section != target or
                    (name == b".vabi" and not value and not kind and aux == 1)),
                    "static symbol")
        else:
            require(storage == 103 and name == b".file" and section == -2 and aux, "symbol class")
        i += 1 + aux
    require(found, "missing marker")
    expected = {b"venus_layout", b"venus_wait_layout", b"offsets"} if profile == "synthetic" else set()
    require(companions == expected, "external inventory")
    return dict(marker=MARKERS[profile].decode(), section=target, headers="UNVERIFIED",
                object_sha256=sha256(data).hexdigest(), record_sha256=digest,
                wdk_link="NOT_RUN", windows_execution="NOT_RUN", physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--expect", required=True, choices=MARKERS)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(sys.stdin.buffer.read(MAX_BYTES+1), args.expect), sort_keys=True))
    except ValueError as error:
        parser.error(str(error))
