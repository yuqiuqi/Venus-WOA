# Combined ARM64 helper check

The original [68-row acceptance matrix](../hardware-acceptance.csv) remains a historical record. Under the current owner-approved scope, **only P04, 50 W wireless charging, is optional.** P03 wired charging, P05 reverse charging and all protection requirements remain in scope. The current scope overlay changes no acceptance result. Every physical row stays NOT_TESTED.

## Reproduce

Start from a trusted LF checkout in a clean private Linux x64 workspace. Use Python 3.12.16, GCC 14.2.0 with libubsan and [pinned LLVM 19.1.7 and QEMU user 10.0.13](arm64-layout.md). Keep compiler and linker overrides unset. No external inputs, device or Windows media are needed.

```sh
set -eu
umask 077
python3 -B -m unittest discover -s tests -p check_platform.py
report_dir=$(mktemp -d)
python3 -B -m tools.platform_probe > "$report_dir/report.json"
printf '%s\n' "$report_dir/report.json"
```

Run this block in a fresh shell. It stops on a failed prerequisite and prints the new private report path only on success. The five tests exercise ELF architecture checks, coverage, before/after source drift, acceptance scope and strict diagnostic handling. The command prints mutation results on stderr. Its JSON joins the [eight original experiments](helper-link.md) with [NFC](nfc-resource.md), [buttons](buttons.md), [haptics](haptics.md), [serial engines](gpi.md), [thermal identity](tm7.md), [RTC calendar](rtc.md), [PCI INTx](pci-intx.md), [Bluetooth H4](h4.md), [camera slots](camera.md) and [WRGB geometry](gamut.md). Helper associations denote partial evidence only. See each report for source provenance and limits.

## Evidence

- A single original C client calls all 20 external functions from 18 translation units. It checks framebuffer structure passing, capacity rejection, a wide interval result, IRQ and mask comparisons, two colliding thermal channels, day zero, Bluetooth frame boundaries, camera field masks, white-point containment and invalid input returns. The existing individual matrices remain necessary for detailed functional coverage.
- Review found that GCC's target had previously been assumed. The check now requires a Linux x86_64 host and checks each binary’s ELF class, byte order and machine fields before execution. Synthetic swapped architectures must fail. Sanitized Linux x64 and a static Linux AArch64 program under QEMU user mode returned zero. Ten disposable client mutants must return the assigned codes 1 through 10 respectively on both targets. The restored client must pass again. The ARM64 ELF is checked before disposal. There is no SM8350 peripheral model.
- The separate Windows-target experiment compiles all 18 helper objects, verifies their COFF hashes and checks undefined symbols per object. The no-entry, no-default-library PE diagnostic requests all 20 exports. Both usb_irq and haptic reference __security_cookie and __security_check_cookie. Exit 1 with the exact two error blocks and no image is the expected observation. Unexpected success, missing or extra errors, or an output image stop the check. In review, swapping two accepted error blocks changed the JSON digest. The report now normalizes block order and trailing line feeds after validation. No object is dropped or protection changed.
- **Full PE link blocked.** This diagnostic does not link the client for Windows. A supported MSVC and WDK pairing with the correct initialized runtime remains necessary for a native build. The [prior Windows result](windows-replay.md) remains unchanged. No Windows execution, driver loading, signing or physical validation.

| SHA-256 | Value |
| --- | --- |
| C sources, headers, client and Linux entry bundle | 472ae189c2de0905baac49bb77a4da58b47b1a9478dd014fb8a714dc87f4daf4 |
| Combined Linux ARM64 ELF | 3f790f8a0021a15c961dff935dc095321f4cc717f271cb1e6eeac309b9abf1d5 |
| JSON from two identical runs | cda781967f13a907e2e760324c41a9448f2e121ef490da5909cddc4a0d890aa5 |
