# Windows ARM64 link evidence by hardware requirement

**The full link is blocked.** Nine of 91 freestanding objects directly
require both __security_cookie and __security_check_cookie. The complete
LLD diagnostic names only those two missing symbols. The VHF pump is a
separate failed compilation because the Linux toolchain lacks ntddk.h.
Keep the protection and obtain a supported [Windows kit and development
host](windows-replay.md) before attempting a native driver build.

The [replay](../../validation/links/replay.py) compiles the reviewed
[91-provider input snapshot](https://github.com/yuqiuqi/Venus-WOA/tree/f61e9565a7884444c54631f8a38557e6847c5a0d)
and checks the 99 external function definitions and undefined symbols.
It uses the [81-object inventory](registers.md) plus ten standalone
comparisons. Each row includes all of its associated providers and their
recursive dependencies. Nothing is dropped to force a successful link.

| Row(s) | Objects that directly need the security runtime |
|---|---|
| P01, P06 | history |
| S07 | haptic |
| U01, U02, U03 | usb_irq |
| V01 | display_extent |
| V03 | display_extent, pclk |
| V04 | contact_frame, touch_packet, delivery, queue |
| V07 | pclk |

These ten rows reproduced the blocked link. A further 45 rows produced
temporary ARM64 no-entry PE diagnostics with the expected exports and
no imports. Thirteen rows have no provider in this inventory and received
no link attempt. They are A12, E01–E05, N03, N05, P03–P05, S06 and V09.
P04 stays optional. No entry in this report measures driver readiness.
For example, P06 includes a battery history comparison while its real
sensor ownership and firmware contract remain unresolved. Every ledger
compile, model, Windows runtime and physical gate retains its prior value.

## Reproduce

Use a clean LF checkout in the trusted Linux x64 [offline environment](../reverse-review.md)
with Python 3.12.16, GCC 14.2.0, LLVM and LLD 19.1.7 and QEMU user
10.0.13. No installed Windows headers or compiler overrides are expected.
Use a fresh output directory and consume the report only on exit zero.

```sh
set -eu
out=$(mktemp -d)
python3 -B -m unittest validation.links.check_links > "$out/tests"
python3 -B -m validation.links.replay > "$out/report.json"
sha256sum "$out/tests" "$out/report.json"
```

Use rows[ID].diagnostic_link for the link outcome, provider order and
runtime objects. NO_HELPER records no attempt. RUNTIME_BLOCKED includes
a diagnostic digest and the missing symbols. NO_ENTRY_PE includes the
temporary image digest and verified export names. The objects map provides
source paths, direct feature references, symbol lists, requirements and
source and COFF hashes. The full link and pump are reported separately.
All binaries stay temporary and no Windows output is loaded.

## Cross-checks and limits

* The additions are [coverage](spmi-coverage.md), [DFPS](dfps-table.md),
  [display](display-console.md), [GICC](gicc-extent.md), [ports](port-copy.md),
  [routes](iort-routing.md), [status](ucsi-status.md), [UCSI](ucsi-layout.md),
  [lifecycle](touch-lifecycle.md) and [pixel clock](pixel-clock.md).
  All inputs are original project work. The diagnostic needs no firmware,
  calibration data, vendor binaries or Windows kit files.
* The C build uses the [general register profile](registers.md) with
  unwind information, frame pointers and forced declarations. The two
  extent.c providers use display_extent.obj and gicc_extent.obj.
  The replay rejects duplicate object keys ignoring case. The full link
  requests every function. Each row requests every function in its own
  dependency set. The linked diagnostics use /noentry and /nodefaultlib.
  This deliberately isolates dependency evidence from WDK library selection.
* The first unit run stopped at missing replay.py. The first full compile
  then exposed a missing expected edge from routes to venus_mask_match.
  The corrected graph includes storage before routes. Five unit tests
  exercise inventory, names, dependency ordering, malformed diagnostics
  and PE metadata. A separate negative link omits coverage from the
  display comparison and must be rejected for the extra missing symbol.
  The separate [pump](touch-pump.md) compile uses the actual header branch
  without the model define. An unexpected success requires a new review.
* Linux x64 with undefined behavior, bounds and object-size checks and
  Linux ARM64 under QEMU link all 91 inputs. The [probe](../../validation/links/probe.c)
  calls the ten additions on detached examples, including the 324-byte
  display range, absent GICC field, masked route and bank-one notification.
  It does not run every function. Both architectures killed two disposable
  mutants, changing the DFPS selection predicate and CFSA comparison.
  The probe returned 1 and 4 respectively. Both passed after restoration
  and the ARM64 ELF digest repeated. No real device or driver execution.

SHA-256 in the pinned environment

```text
717077be5d3c6464b601d6391c235e20fb1c3bf056df61c97f47cf03cc941291  staged path and digest map
7216a788aa3eebe86a73bc475115643aff263841bfaee5faedb6469800adcbb9  check_links.py
55f44c7010795fb7310ee9b060e13e9385a37f5260a6eaff8a34d8b00d937b6a  probe.c
fcadcc088aca0dc3f66b0d5dd91b368829be22fc0f5b1082d938934ec17e7a2e  replay.py
a15abdb6afd63695d736260f4946f6019790b17c9f935fa8e53ac7a07f94a3f4  Linux ARM64 ELF
f469867847708efb4e58ffd5fcca1d9e75a2834f333cff2bf6ad5e3afdfc01de  tests stdout
70972dbca61d262d8e9fae5e8a77f878dca7413022c56b77b61e605ced3a49f5  report.json
```
