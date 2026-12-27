# Combined evidence for 36 offline helpers

**The full Windows-target link is blocked.** All 36 freestanding ARM64 objects compile individually. The USB interrupt and haptic objects still require the platform security runtime. The ten newer objects can link as a separate entryless diagnostic. No PE file is loaded or distributed.

The [input commit](https://github.com/yuqiuqi/Venus-WOA/tree/a88eff51bd79e08c2eccef69def5b946783f935c) includes the [previous 26 helpers](suite.md) and ten contract comparisons. The [reporter](../../integration/aggregate.py) associates helper evidence with 36 distinct requirements across the 68-row ledger. These are references to partial checks. Every driver row remains NOT_BUILT, NOT_MODELED, NOT_RUN and NOT_TESTED. P04 remains optional. The recorded [Windows run](windows-replay.md) is historical.

## Repeat from a trusted checkout

Use the pinned [Linux x64 tools](arm64-layout.md), LF source files and an empty private output directory outside the repository. Python 3.12.16, GCC 14.2.0 with libubsan, Clang/LLVM/LLD 19.1.7, QEMU user 10.0.13 and iASL plus acpiexec 20250404 were used. Keep compiler and linker override variables unset. No network, private table, Windows media or device is needed. Use a clean stable checkout with no generated files or Python caches.

```sh
set -eu
umask 077
out=$(mktemp -d)
python3 -B -m unittest integration.check_aggregate
python3 -B -m integration.aggregate > "$out/static.json"
python3 -B -m integration.aggregate --combined > "$out/combined.json" 2> "$out/replay.log"
sha256sum "$out"/*
```

Check exit status first. Only the combined command runs the new aggregate checks. Standalone commands and their artifact hashes are recorded individually with replay NOT_RUN in both modes. The aggregate reuses the earlier static report after verifying its canonical JSON digest. It checks the sorted relative paths and raw SHA-256 digests of audits/suite.py and contract inputs at contracts/*/* with a zero byte after each path. Only the hash-pinned [synthetic ACPI probe](hrv.md) runs in ACPICA. No board AML participates.

| Output | SHA-256 |
| --- | --- |
| static.json | `ec5f83bc1abf476bbe76452b998d67f3b72671cfa43389424c03e096e1948486` |
| combined.json | `deaf4e19fd84e5aa8685ca1b14ecc94c72a69bfbd255af8ad4ec815bdf2043aa` |
| replay.log | `42047215bc59f49663c1fe67c1085ae290d9faf163e617dacc88b38f150b85b3` |
| Linux x64 executable | `44cc3df045cb0eb6f163b99a9f55fc6e406ad6ab1b286569b563080f51ab2081` |
| Linux AArch64 executable | `3855b7d14418db9c105e7da0f7f24f7b129d6f8c30eb69f77f62c4cde33a05bd` |
| Ten-object ARM64 diagnostic | `2ab64ee672926c72393cb147b79532a57c1a1effff67f4d312802185d6152a99` |

## Reverse review

The first pilot counted 43 external definitions as functions. Slicing that list at the old function count included four unrelated exports in the ten-object link. The resulting missing names led back to two NFC string constants and two camera vector constants in the earlier objects. The new check verifies code and read-only data separately for each object. All 39 distinct function names are requested for the full link. The pair helper requires venus_gpio_domain, supplied by the GPIO object. Only usb_irq and haptic may reference __security_cookie and __security_check_cookie. A different diagnostic, a successful full link or any full output image fails this experiment. No substitute symbols or protection changes are used.

The ten contract objects are then linked independently. The reporter verifies the exact DLL digest, zero entry point, empty non-export directories, no imports and all ten exports. This diagnostic cannot substitute for the full link. Native driver validation still needs an authorized Windows environment with compatible VS, SDK, WDK and supported runtime libraries.

The initial unit test failed before the reporter existed. The integrated Linux discovery build withheld its report until both executable hashes were pinned. A single executable per architecture dispatches the platform client for 18 helpers, eight audit matrices and ten contract matrices. The x64 run checks undefined behavior, bounds and object sizes. The AArch64 run uses QEMU user mode. Inverting each of the 19 calls in a disposable dispatcher must change the executable and yield exactly that index as exit status. The restored source must reproduce the initial digest and exit zero. These mutations check test dispatch only. The individual helper reports cover their internal fault tests. Two fresh runs reproduced the recorded files. No runtime graphics, power, storage or other hardware behavior follows from these results.

## Interrupted evidence collection

Review exposed a reporting gap. Returning only the expected full-link diagnostic from a test double still produced a combined report that claimed the separate link succeeded. The real run did perform both checks. The regression test failed on that shortened return before the fix. The reporter now requires the observed diagnostic digest, object and function counts, separate image digest, subset size and parsed export count. All eight tests passed, including nine incomplete or altered link results in test_missing_sublink. Two fresh corrected runs reproduced all three hashes above.
