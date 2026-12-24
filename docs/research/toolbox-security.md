# Venus Toolbox 0.1.0-preview.2 security and build record

**Withhold preview.1.** The [historical build](toolbox.md) used Go 1.24.4. The seven archive digests matched their inventory and both top-level licenses were present. The branch is outside the [Go support window](https://go.dev/doc/devel/release). Later security fixes include packages in the build such as os and encoding/json. Package presence alone does not establish a reachable defect. The old archives also lack separate component notices, including the MIT notice from runtime/memmove_amd64.s. Do not distribute them.

## Replacement inputs and rights

- Go 1.27.5 was released on 2026-12-08. The [official Linux amd64 archive](https://go.dev/dl/#go1.27.5) SHA-256 was verified before extraction as 174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91.
- The [Go vulnerability module index](https://vuln.go.dev/index/modules.json) snapshot SHA-256 was f642f3ab40aa590da6a2013f0e97766ae62e7d6b7fcf54db515817e91fb4cb2b. The stdlib and toolchain entries covered 188 and 45 distinct IDs. Every listed entry had a fixed version and the highest stable fixes were 1.27.5 and 1.27.4 respectively. This is a version screen, not reachability analysis, malware scanning or a security guarantee. Recheck the live index and support status before publication.
- CGO is off. The [builder](../../toolbox/package.py) uses purego, ignores workspace overrides and rejects nonstandard dependencies outside the main package. No external module or proprietary payload is needed. Use only a trusted checkout and toolchain. The wizard reads fixed local names and writes synthetic state in a private local working directory. Never run in a directory controlled by another user.
- Original project files retain [PolyForm Noncommercial 1.0.0](../../LICENSE). Distribute only within the granted scope. Go's BSD-style [license](https://github.com/golang/go/blob/go1.27.5/LICENSE) and patent grant are separate. The toolchain source inventory across six targets was checked for additional notices. GO-NOTICES includes the [AMD64 runtime](https://github.com/golang/go/blob/go1.27.5/src/runtime/memmove_amd64.s) and notices for Sun Microsystems and Cephes in the Go math package. The packager pins the notice bytes and includes them alongside GO-PATENTS and GO-LICENSE. No BoringCrypto experiment was selected. An SBOM lists archive file hashes excluding itself and standard package names for each binary.

## Reproduce

Use the historical [preview.2 checkout](https://github.com/yuqiuqi/Venus-WOA/tree/cd8ec851a9798163be59bcd77817c5a477d92ea1) for this entire recipe, including the builder, source and checksums.

Use Debian 13 amd64, Python 3.12.16 and the complete verified toolchain above in a private workspace with LF checkout. Set GOROOT to its extracted go directory, put its bin first on PATH and use a private writable temporary folder. Set GOTOOLCHAIN=local and GOPROXY=off. From the checkout root run the following with fresh output directories.

~~~sh
set -eu
python3 -B toolbox/package.py candidate "$GOROOT/LICENSE"
cmp candidate/SHA256SUMS docs/research/toolbox-preview2.sha256
(cd candidate && sha256sum -c SHA256SUMS)
mkdir unpack
tar -xzf candidate/venus-toolbox-0.1.0-preview.2-source.tar.gz -C unpack
python3 -B unpack/toolbox/package.py repeat unpack/GO-LICENSE
cmp candidate/SHA256SUMS repeat/SHA256SUMS
~~~

The two builds reproduced all seven [archive hashes](toolbox-preview2.sha256). The 792-byte SHA256SUMS file hashes to c8cc2e011aaf61de633a251f4e246ae19a2cdec501e43ecc66c5329c891e6619. Each archive was read back and its SBOM hashes, notices and member names checked. The Linux walkthroughs exercised pause, rejected confirmation, resume, disabled actions, diagnostics, replay rejection and a changed board identity.

| Archive suffix | Bytes | Runtime evidence |
|---|---:|---|
| linux-x64.tar.gz | 2502840 | Native Debian x64 |
| linux-arm64.tar.gz | 2299042 | Linux QEMU user mode 10.0.13 |
| windows-x64.zip | 2555106 | PE inspected only |
| windows-arm64.zip | 2327150 | PE inspected only |
| macos-x64.tar.gz | 2550263 | Mach-O inspected only |
| macos-arm64.tar.gz | 2390989 | Mach-O inspected only |
| source.tar.gz | 15624 | Go tests and full rebuild |

No Authenticode or Developer ID signature, notarization, Windows or macOS execution is claimed. Hashes do not authenticate a publisher. Keep OS protections enabled. This is a private simulation candidate with no device functionality or release publication implied. See the [beginner walkthrough](../../toolbox/README.md).
