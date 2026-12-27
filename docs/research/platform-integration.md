# Combined diagnostics for 48 offline helpers

The [integration report](../../integration/platforms.py) reproduces a **blocked full Windows-target link**. It also checks a smaller dependency chain. The 12-object platform subset needs the battery parser for its capacity helper to resolve `venus_battery_sample`. Adding that thirteenth object produces a temporary ARM64 library with 12 exports, zero entry point and no imports. No PE is loaded or distributed.

The [source snapshot](https://github.com/yuqiuqi/Venus-WOA/tree/05f90d8568b315da8505ca06201f2b189e0a49cc) extends the [36-helper inventory](aggregate.md) with [capacity](capacity.md), [DSP](dsp-reservations.md), [notifications](battery-events.md), [infrared](infrared.md), [IPCC](ipcc.md), [thermal routing](thermal-routing.md), [sensor interrupts](sensor-interrupts.md), [thermal zones](thermal-zones.md), [CPU domains](epss.md), [amplifiers](amplifiers.md), [mobile data](ipa.md) and [SMMU interrupts](smmu.md). The 68-row join associates partial checks with 46 requirements. Compared with the [previous report](https://github.com/yuqiuqi/Venus-WOA/blob/8983d8801bc04a60f6fa9884ec16327d6969cb15/docs/research/platform-integration.md), A02, R01, R03 and N04 gain their first helper references. A09 and V06 gain a comparison of interrupt positions. These counts measure references only. Every driver row remains NOT_BUILT, NOT_MODELED, NOT_RUN and NOT_TESTED. P04 is optional.

## Reproduction

Use the [aggregate tool versions and environment](aggregate.md) in a trusted, clean LF checkout. Run from the root with no overrides, generated files or caches. No network or private board samples are required.

```sh
set -eu
umask 077
out=$(mktemp -d)
python3 -B -m unittest integration.check_platforms
python3 -B -m integration.platforms > "$out/static.json"
python3 -B -m integration.platforms --combined > "$out/combined.json" 2> "$out/replay.log"
sha256sum "$out"/*
```

Check exit status first. Static mode pins the prior JSON and the input bundle. The bundle starts with compact, sorted-key JSON encoding of the input commit and platform metadata as a two-element array. It then hashes sorted relative paths, each followed by a zero byte and the raw SHA-256 of the corresponding file in the 12 selected platform directories or integration/aggregate.py. Both modes retain standalone replay records as NOT_RUN. Only combined mode executes the joint matrices and cross-link diagnostics. The historical [Windows receipt](windows-replay.md) remains separate.

| Output | SHA-256 |
| --- | --- |
| static.json | `56b33997a1111427396b725c9c69b3df7e6ea437d2c10780075d640fd254388b` |
| combined.json | `22adcb5f8f3cce6819494605362ed58d2d0b91ae49e7994ccb84b56ff00e5cd8` |
| replay.log | `255153c7255e7dd0e0a21d63b54bf738d9f72792aca6a4355c88aefc5b5f76ad` |
| 13-object PE | `7a87c663594e677c5c48095466381e695bdba221bb56046a627262eb29c99db2` |

## Failure checks

The new tests first failed against the earlier 44-object inventory. The updated reporter checks all six metadata fields per platform helper through the bundle digest. It validates both target receipts, including inventory counts and the missing-provider observation, then checks the prior snapshot and inputs again. In disposable copies, bypassing both bundle checks failed test_pin_drift. Comparing only the first three Windows fields or ignoring the Linux receipt each failed test_stale_receipts. The restored suite passed all eight tests.

* The full probe requests 51 functions from 48 objects. Only the expected missing security runtime symbols from usb_irq and haptic are accepted. The controlled subset failure requires the exact missing battery diagnostic. Extra errors, output images on failure or unexpected full success stop the check. Security protections stay enabled. A supported, licensed Windows build environment and initialized runtime are still required.
* The combined Linux x64 sanitizer and QEMU AArch64 user-mode runs each exercise 31 synthetic entry points. Each inverted dispatch condition must produce its own exit code. Both caught all 31 mutations and repeated the original executable hash after restoration. These mutations test dispatch. Individual helper logic mutations belong to the linked standalone reports.
* The [unit tests](../../integration/check_platforms.py) cover evidence membership, symbol and dependency changes, missing receipts, source drift and altered linker results. Neither Linux execution nor the freestanding PE establishes Windows kernel or SM8350 behavior.
