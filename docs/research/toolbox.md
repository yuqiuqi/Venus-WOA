# Toolbox design and preview validation

## Primary references

Dates are UTC commit and publication dates from the linked GitHub repositories. Release examples are separate evidence from source revisions. A tag is not proof that a binary was built from the inspected commit.

| Pinned source and date | Release example | Scope, rights and design observation |
|---|---|---|
| [WOA-Project/WOA-Deployer-Lumia](https://github.com/WOA-Project/WOA-Deployer-Lumia/tree/eaa75905bb85337874a646a221bfc37be534352e), 2023-05-14 | [v2.7.1](https://github.com/WOA-Project/WOA-Deployer-Lumia/releases/tag/v2.7.1), 2020-10-26 | Windows 10 ARM64 for Lumia 950 and 950 XL. MIT root license. Deployment and dual-boot view models plus progress controls separate decisions from progress. |
| [SuperJMN/Deployer](https://github.com/SuperJMN/Deployer/tree/907be8e0998ad932b848ab7d8858f25e9baf5128), 2023-11-22 | [v3.2.5](https://github.com/SuperJMN/Deployer/releases/tag/v3.2.5), 2023-11-22 | General orchestration with Lumia and Raspberry Pi use cases. Shared operation progress, a console updater and a GUI progress view. No general root license found. The MCCI component notice cannot grant rights over the entire project. |
| [MindowsToolBox/MindowsToolBox_GUI_old](https://github.com/MindowsToolBox/MindowsToolBox_GUI_old/tree/610959a55896dbc09e2731dde886469c89e7d72b), 2023-02-19 | No releases listed for this old GUI repository | The [organization](https://github.com/MindowsToolBox) includes separate Android, utility and binary projects. The old C# GUI has multiple forms launched from a common window. Its minimal README gives no verified hardware list. A noncommercial UI notice is insufficient for reuse. No standard root license found and no assumption about the current distribution. |
| [0xSelenicDove/woa-installer](https://github.com/0xSelenicDove/woa-installer/tree/0e27e66132d3de3abac681d6c5f2fa84426c7d8d), 2026-11-19 | [v0.1.17](https://github.com/0xSelenicDove/woa-installer/releases/tag/v0.1.17), 2026-11-19 | Rooted Android with edk2-msm. README reports end-to-end use on munch (Redmi K40S / POCO F4). The GUI and CLI separate device, files, storage, setup, review and precheck. No root license found. The warning override is deliberately excluded here. |
| [WOAFlasher/WinInstaller](https://github.com/WOAFlasher/WinInstaller/tree/778de5acbfed186932dbde0e5f2ae0f1ac5ef749), 2026-11-30 | [VAYU_WinInstaller](https://github.com/WOAFlasher/WinInstaller/releases/tag/VAYU_WinInstaller), 2026-11-29 | Recovery-based ARM64 installer for supported devices with pre-existing storage prerequisites. Device-specific releases include VAYU, Polaris and Dipper. GPL-3.0 license text. Design reference only. |

No upstream installer was run. No upstream application source, scripts, artwork or binaries are incorporated. These examples provide no evidence of Venus compatibility.

## Original preview design

The [walkthrough](../../toolbox/README.md) uses a single Go core and local filesystem and terminal APIs. Run the executable with contracts for machine-readable steps and diagnose for a fixed-field JSON report. Future UI clients must keep validation in the core. There is no network client, shell command, phone adapter, executable package input, driver install path or elevated operation in the wizard. Installation, rollback and post-install checks are disabled even after exact confirmation.

The fixed manifest binds ordered dependencies to version, architecture and SHA-256. Exact canonical observation and recovery records make duplicate or unknown fields invalid. Each pause stores only a synthetic digest, step and version. Resume never trusts that step to skip validation. Unknown prior actions stop processing. Editable files and a host clock cannot authenticate a real observation. This preview assumes one user in a trusted private folder and excludes concurrent filesystem changes by an attacker. No recovery assurance or storage sizing for real devices follows.

## Build inputs

Use Debian 13 amd64 with Python 3.12.16 and the signed Debian trixie main snapshot [20261221T000000Z](https://snapshot.debian.org/archive/debian/20261221T000000Z/) verified as described in the [cross-build record](arm64-layout.md). The two Debian packages used here were downloaded through authenticated APT and checked before extraction in a private SDK folder.

| Package | SHA-256 |
|---|---|
| golang-1.24-go 1.24.4-1 amd64 | 93c6c109bbc0f1d55523282a16739d10634499c04f6d066a6aa58b67b687a44f |
| golang-1.24-src 1.24.4-1 all | c396bc2c2e94606e0a060cff52b9bbbf1d7cefacb040eb3c40a55604111e66e1 |

The Go toolchain must report go1.24.4. This historical pin is for reproduction only. Reassess security updates before public distribution. Use an isolated workspace, LF checkout and a writable temporary directory. Set GO_LICENSE to an authorized local copy of the [Go 1.24.4 license](https://github.com/golang/go/blob/go1.24.4/LICENSE), Git blob 2a7cf70da6e498df9c11ab6a5eaa2ddd7af34da4. The packager verifies the license digests, uses no third-party modules and includes both license notices, an SBOM with standard package names and file hashes, and [release notes](../../toolbox/RELEASE.md). No Go toolchain is bundled.

~~~sh
set -eu
: "${GO_LICENSE:?}"
python3 -B toolbox/package.py preview "$GO_LICENSE"
cmp preview/SHA256SUMS docs/research/toolbox-preview.sha256
(cd preview && sha256sum -c SHA256SUMS)
~~~

Use a new output path for each build. Only use archives from a complete successful run. The [packager](../../toolbox/package.py) fixes timestamps and member order and verifies members by reading each archive back. Differences in toolchain, compression, source bytes or license text require investigation. The build does not publish anything.

## Evidence for 0.1.0-preview.1

The private build produced [seven archives with checked digests](toolbox-preview.sha256). A second build from the extracted source fallback reproduced all seven. Checks covered archive inventory, file hashes and executable format. Linux x64 ran natively on Debian. Linux ARM64 ran under QEMU user mode 10.0.13. Both packaged executables passed contract output, interrupted demo, rejected confirmation, resume, completion, diagnostic export, replay rejection, unknown install command and wrong-board detection. Windows x64 and ARM64 PE executables and macOS Intel and Apple Silicon Mach-O executables were cross-built and inspected only. They have no verified native execution, publisher signature or notarization.

This record describes private build candidates. It does not establish publication. A public preview requires a reviewed source revision, matching rebuilt hashes, applicable license and security review, and an authorized GitHub Releases upload path. No account or permission change is part of the build. All [driver gates](../implementation-gates.md) remain separate.
