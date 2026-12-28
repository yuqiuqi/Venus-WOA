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
  It does not run every function. Review found that the initial route fixture
  used mask zero. Stream 7 with mask 4 now matches only output 3 among
  outputs 1 through 4. The first mutant run lacked its expected exit code
  and stopped before testing that change. After correcting the fixture,
  both architectures killed three disposable mutants. Changing the DFPS
  predicate, ignoring the mask and changing the CFSA comparison returned
  1, 3 and 4 respectively. Both passed after restoration
  and the ARM64 ELF digest repeated. No real device or driver execution.

SHA-256 in the pinned environment

```text
d0d3ea3b5db0b85a9238ce32fb2a27b38cd323da67a9e5877687432bc7209907  staged path and digest map
7216a788aa3eebe86a73bc475115643aff263841bfaee5faedb6469800adcbb9  check_links.py
a8d75561db9b6c36b35ef622e1ae6d9867804c4333be46188dce006c12119a1f  probe.c
f2e5cafc84f1126432eda9d0c4c8968c974d49d9fae78683c63a51d97e6d0573  replay.py
c14c47fe11270953ad5ce91e34aa73512f257fc42696ef6de22ef417e4460419  Linux ARM64 ELF
f469867847708efb4e58ffd5fcca1d9e75a2834f333cff2bf6ad5e3afdfc01de  tests stdout
9276ecc93236cbbfc34ec0826cc1984eca448bac287c60081a4534228207e08c  report.json
```
