# Venus Toolbox 0.1.0-preview.3 — offline rehearsal

Pre-release for synthetic testing only. No hardware support, installation, device transport, privileged actions, remote downloads or real recovery. The sole accepted package is a small text example. The ARM64 field in that example is the simulated target, independent of the host CPU.

| Archive target | Evidence required for this preview |
|---|---|
| Linux x64 | Native CLI walkthrough on Debian amd64 |
| Linux ARM64 | CLI walkthrough under QEMU user mode on Linux x64 only |
| Windows x64 and ARM64 | Cross-built PE console executables only. Windows execution unverified. No Authenticode signature. |
| macOS Intel and Apple Silicon | Separate cross-built Mach-O executables only. macOS execution unverified. No Developer ID signing or notarization. Go may add an ad hoc linker signature. |
| Portable source | Go standard library only. Build instructions in README.md. |

The build script alone does not attest testing. Consult the separate validation record for actual run results and checksums. No publisher signatures. A checksum from an untrusted origin cannot establish authenticity. Keep all OS security protections enabled. Use only a trusted local folder and the included synthetic files.

Known limits include a fixed approved manifest, a 15-minute observation window, no live logs and no GUI. Recovery and acceptance are disabled information screens. No native Windows driver or Windows image is bundled.

This revision requires a complete final line, blocks ambiguous checkpoint directories and displays the remaining time from the original observation. Pausing does not reset the timer. After an uncertain interruption preserve the folder and start a new simulation. No power-loss durability is guaranteed. Use Go 1.27.5 for this snapshot. All archives include GO-LICENSE, GO-PATENTS and GO-NOTICES for the runtime and selected component notices. The project license applies separately to original toolbox material. Recheck upstream security updates and verify all hashes before any public release.
