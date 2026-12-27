# Combined offline diagnostic for 26 C helpers

The [input revision](https://github.com/yuqiuqi/Venus-WOA/tree/4b08cb91ee9635f1b3cc7d8f6f25b5adbf9db439) contains the 18 [earlier helpers](current.md) and eight standalone audits. The combined report associates helper evidence with 33 distinct requirements across the 68-row ledger. A reference can describe a conflict or a reason to withhold a binding. The remaining 35 rows have no helper reference here. **No driver or hardware gate advances.** P04 remains optional.

## Repeat the diagnostic

Use an unchanged, trusted, private Linux x64 checkout with LF endings and the [pinned environment](arm64-layout.md), including Python 3.12.16, GCC 14.2 with libubsan, Clang, LLVM and LLD 19.1.7 and QEMU user mode 10.0.13. Start at repository root with a clean source tree, no Python caches and a trusted PATH. No private firmware sources or board files are needed.

```sh
set -eu
umask 077
out=$(mktemp -d)
python3 -B -m unittest audits.check_suite
python3 -B -m audits.suite > "$out/static.json"
python3 -B -m audits.suite --combined > "$out/combined.json"
sha256sum "$out/static.json" "$out/combined.json"
```

Accept output only on exit zero. The static command checks recorded inputs and emits combined status NOT_RUN. Both modes retain individual replay fields as NOT_RUN. The individual commands and hashes refer to standalone experiments with different entry points. Run those separately to reproduce their receipts. The Windows record in the report refers to the [historical hosted run](windows-replay.md).

The [reporter](../../audits/suite.py) verifies the earlier source bundle and a second digest of tools/current.py and the 24 audit inputs. The latter covers paths matching `audits/*/*` in sorted relative order, hashing the path, a zero byte and the raw SHA-256 per file. Extra files at this depth cause rejection. The reporter itself and its unit tests are outside these input sets. Use the reviewed revision for both. This is a consistency check for trusted source.

## Combined observations

The Linux executable runs the original platform client followed by the eight synthetic matrices in alphabetical order. Each has its own renamed entry point in a disposable copy. Both sanitised x64 and freestanding AArch64 under QEMU returned zero. Negating one dispatch check at a time produced exit codes 1 through 9 respectively on both architectures. All nine mutants were caught and the restored binaries matched their pins. These failures exercise dispatch. The standalone suites cover faults within individual helpers.

The first test import failed before the reporter existed. In the exploratory combined build, temporary absolute source paths gave different x64 hashes across builds. Staging inputs at fixed relative paths produced two identical builds per architecture. The tests also reject missing or extra helpers, changed requirement references and object hashes, unexpected runtime symbols and input drift before or after reporting.

Review caught an include path problem. Moving platform_client.c up one level allowed an outer tools/battery.h to take precedence. A synthetic header containing a preprocessor error reproduced the failure. The client now stays under tests in the disposable build. Every combined replay places that error header outside the build as a regression check. The original failing case then matched the expected combined digest.

A second review identified a missing execution dependency in the receipt. The new incomplete-result test initially failed when a simulated absent Linux result was accepted. The reporter now checks both observed ELF digests and the observed number of caught mutations. In a disposable copy, replacing `observed = linux(work)` with `observed = (HOST, GUEST, 9)` caused both test_dispatch and test_incomplete to fail. The six tests passed again after restoration. This separate Python mutation is excluded from the nine dispatch cases.

A third review found the analogous gap for missing Windows diagnostics. The new test_missing_link initially reproduced acceptance of a missing result. The report now requires the observed counts and a normalized diagnostic with SHA-256 194860ed1a97f9969021e7fa34e05bff426ee1262293a7a39c23ce68f0bbe39b. Replacing `link = windows(work, helpers)` with `link = None` in a private copy failed test_dispatch. All seven tests passed after restoration. Both Python mutations were detected on the final implementation.

The separate Windows-target check compiled and hash-verified 26 ARM64 COFF objects and requested 29 exports together. The no-entry, no-default-library link remains **BLOCKED** on `__security_cookie` and `__security_check_cookie` in usb_irq and haptic. The check requires the exact failure and no image. A different diagnostic or unexpected success fails review. No runtime symbols are supplied or protections changed. Native WDK build, driver loading, Windows execution of these helpers and SM8350 behavior remain unverified.

| Input or output | SHA-256 |
| --- | --- |
| suite.py | bfefc396f247a9da811cf17a68b6ed951147d31b25da2fbde8d0775fc1952420 |
| check_suite.py | 486d1ae0d74ef944073fd9a9d5e11badbd9dec491c767ae3b84602adbf117193 |
| static.json | 836ae05e7f0c3dc18b6958baa820da5211f7d6e58427605514f587d7e01505a2 |
| combined.json | 89a4b231b487d7eb915ac10fd8fda1721bc03d7f416b5fc7929e27ebccb82fe9 |
| Linux x64 ELF | 910753cc9eb7328cc3bb5e0af33580476372cf5ad484d67dffef4c7c98369772 |
| Linux ARM64 ELF | d0e1f0520bd036150de9655d311c699cfb87b5215fea92638d6808f9a54048d5 |
