# Preview.3 private candidate validation

This snapshot prepares a simulation-only candidate. It does not authorize publication. The preview.2 tag and assets are unchanged. The [previous rehearsal findings](../reverse-review.md) and log hashes refer to the earlier development snapshot. Reproduce this candidate from the complete checkout containing this report in a new private Linux x64 directory with the [same pinned tools](../reverse-review.md#run), file(1), and no attached devices.

~~~sh
python3 -B toolbox/package.py candidate "$(go env GOROOT)/LICENSE"
python3 -B toolbox/package.py repeat "$(go env GOROOT)/LICENSE"
diff -qr candidate repeat
cmp docs/research/toolbox-preview3.sha256 candidate/SHA256SUMS
python3 -B -m tools.verify_preview3 candidate
python3 -B -m tools.reverse_review > first.log &&
python3 -B -m tools.reverse_review > second.log &&
cmp first.log second.log && sha256sum first.log
~~~

Both builds and a third build from the verified portable source archive matched byte for byte. The [manifest](toolbox-preview3.sha256) SHA-256 is 7d0803f019bce8259940ffb6584e324bb8940c7461e4326c1064d33d6ecbbbf4. The verifier checks that digest and every compressed archive before running the two reviewed Linux executables in temporary folders. Truncating each of the eight files separately in disposable copies blocked verification. All archives include an SBOM with file hashes, project license, Go license, patents and selected component notices. Only the source package carries the builder and Go test suite. The Python gate runs from the complete repository.

| Target | Bytes | Execution evidence |
|---|---:|---|
| Linux x64 | 2,529,592 | Native Linux x64 |
| Linux ARM64 | 2,319,493 | QEMU 10.0.13 Linux user mode |
| Windows x64 | 2,577,868 | PE32+ inspected only |
| Windows ARM64 | 2,346,131 | PE32+ inspected only |
| macOS Intel | 2,561,890 | Mach-O inspected only |
| macOS Apple Silicon | 2,405,690 | Mach-O inspected only |
| Portable source | 17,832 | Rebuilt all seven |

Both extracted Linux programs passed EOF, interrupted process, intact restart, prompt order, replay, malformed checkpoint and incomplete line tests. The full offline gate killed all seven mutants, passed 68 Go entries per architecture and 68 Python tests, and measured 80.3% native Go statement coverage. The gate stdout SHA-256 was cb504a3ec846ec8ba275bdb72cd0a0152270e630585ed36483d76e6469ee265f. The Go ARM64 test binary digest changed with the fixture version. Packaged binaries omit the Go build ID and are tested separately.

On 2026-12-24 the [Go feed](https://go.dev/dl/?mode=json) listed Go 1.27.5 stable. The official Linux amd64 toolchain archive and [vulnerability index](https://vuln.go.dev/index/modules.json) matched both digests in the [previous security review](toolbox-security.md). All standard library and toolchain entries in that snapshot listed fixes, with highest stable fixes 1.27.5 and 1.27.4 respectively. This is a version screen only. Recheck before any authorized publication. The same PolyForm Noncommercial and separate Go terms apply. No publisher signing or notarization was performed.

Only the Linux x64 cloud environment was available. No authorized Windows ARM64 host, SDK/WDK pair, MSBuild or macOS runner was connected. No Driver Verifier, CodeQL driver analysis, native Windows loading, Windows driver compilation or physical acceptance was performed. Keep all security protections enabled.
