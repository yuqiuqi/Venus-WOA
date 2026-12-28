# Venus-WOA
Independent, experimental Windows-on-ARM **driver compatibility research for Xiaomi Mi 11 (venus, Qualcomm SM8350)**. This is not a Windows distribution, flash tool, or official Xiaomi, Qualcomm or Microsoft project.

See the [simulation-first reverse review](docs/reverse-review.md) for the preview.2 incomplete-input finding, development fix and repeatable tests. The [UFS resource audit](docs/research/storage-contract.md) records the unresolved shared window and stream routing.

Use the [engineering knowledge base](docs/README.md) for the A04/A05 handoff replay, specialist roles and evidence limits.

## Try the offline toolbox

The [preview.3 candidate](docs/research/preview3.md) is for private validation. It fixes incomplete input and ambiguous checkpoint handling in source. The published preview.2 retains these limitations.

The [beginner walkthrough](toolbox/README.md) rehearses a synthetic Xiaomi Mi 11 session. **Leave phones disconnected.** It cannot install software on a phone or change hardware. See the [preview.2 security and build record](docs/research/toolbox-security.md) for package hashes, tested platforms and distribution limits.

## Find evidence by requirement

Run `python3 -B -m integration.requirements --id C07 --summary` from a trusted Linux checkout to see the camera capture dependencies and missing evidence. The [dependency guide](docs/research/requirements.md) explains how to select any of the 68 rows and optionally compile just its freestanding ARM64 helpers.

## Current state
- The [combined helper check](docs/research/platform-probe.md) tracks all 68 rows. Only P04 (50 W wireless charging) is optional. Wired charging, 10 W reverse charging and thermal protections remain in scope.
- M0 offline evidence audit completed; 68 hardware acceptance criteria tracked.
- 159 reference INF files checked against Git blob hashes; 96 contain a QCOM text identifier also seen in an existing Venus DSDT. This is **not** driver installation, enumeration or functional proof.
- 0/68 physical-device acceptance tests performed. No downloadable driver package or supported system release exists yet.
- Native ARM64 driver compatibility is the objective, not creating or distributing a Windows image. Physical-device operations remain out of scope until expressly authorized by the maintainer.

## Research
- [Offline evidence](docs/M0-offline-evidence.md)
- [GPU, display and peripheral resource comparison and host layout tests](docs/research/platform-profile.md)
- [Display reservation split and frame-size boundary](docs/research/display-reservation.md)
- [ARM64 layout helper and QEMU user-mode evidence](docs/research/arm64-layout.md) and [implementation gates](docs/implementation-gates.md)
- [68-row offline ledger](docs/offline-ledger.tsv) and [validation instructions](docs/offline-validation.md)
- [Hardware acceptance matrix](docs/hardware-acceptance.csv)
- [Reference INF audit](docs/reference-inf-audit.csv)
- [Driver development roadmap](docs/ROADMAP.md)
- [Power, thermal and charging research](docs/research/power-thermal-charging.md)
- [ACPI board-resource research](docs/research/acpi-board-resources.md)
- [UFS storage audit and offline tests](docs/research/ufs-storage.md)
- [Boot-time storage fixup, DMA and PEP evidence](docs/research/boot-trace.md)
- [CPU, GIC, timer and PSCI comparisons](docs/research/cpu-platform.md) and [timer wake declarations](docs/research/timer-contract.md)
- [USB controllers and role dependencies](docs/research/usb-roles.md)
- [Touch transport and linked display timings](docs/research/touch-panel.md)
- [Audio, radios and subsystem dependencies](docs/research/audio-radio.md)
- [Third-party material and licensing policy](THIRD_PARTY.md)

## License and participation
Original project material is offered under [PolyForm Noncommercial 1.0.0](LICENSE), subject to rights actually held by its licensors; it is source-available, **not OSI-approved open source**. Third-party material retains its own rights and terms. No proprietary firmware, driver binaries or Windows images are distributed here. See [NOTICE](NOTICE).

The public may read, star and fork within the applicable license terms and report issues. The canonical repository is maintained by the owner and authorized development tooling only; external pull requests and direct pushes are not accepted. See [CONTRIBUTING](CONTRIBUTING.md) and [SECURITY](SECURITY.md).

**Safety:** no physical flashing, bootloader or UFS writes, undocumented power changes, charging protection bypasses, or instructions to disable hardware security. The work is research, provided as-is, not a guarantee of compatibility or device safety.
