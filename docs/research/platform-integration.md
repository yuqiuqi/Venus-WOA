# Combined diagnostics for 44 offline helpers

The [integration report](../../integration/platforms.py) reproduces a **blocked full Windows-target link**. It also checks a smaller dependency chain. Eight platform objects need the battery parser to resolve `venus_battery_sample`. Adding that ninth object produces a temporary ARM64 library with eight exports, zero entry point and no imports. No PE is loaded or distributed.

The [source snapshot](https://github.com/yuqiuqi/Venus-WOA/tree/b9ac4b627094563311ea45403cc67cd09c9cf33b) extends the [36-helper inventory](aggregate.md) with [capacity](capacity.md), [DSP](dsp-reservations.md), [notifications](battery-events.md), [infrared](infrared.md), [IPCC](ipcc.md), [thermal routing](thermal-routing.md), [sensor interrupts](sensor-interrupts.md) and [thermal zones](thermal-zones.md). The 68-row join associates partial checks with 42 requirements. Six newly referenced rows cover parts of subsystem boot and sensor interrupts. These counts measure references only. Every driver row remains NOT_BUILT, NOT_MODELED, NOT_RUN and NOT_TESTED. P04 is optional.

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

Check exit status first. Static mode pins the prior JSON and the input bundle. The latter hashes sorted relative paths, each followed by a zero byte and the raw SHA-256 of the corresponding file in the eight selected platform directories or integration/aggregate.py. Both modes retain standalone replay records as NOT_RUN. Only combined mode executes the joint matrices and cross-link diagnostics. The historical [Windows receipt](windows-replay.md) remains separate.

| Output | SHA-256 |
| --- | --- |
| static.json | `c80aeea5110448735131eb86940312a40c56a26294b962d6d0962fd27122768f` |
| combined.json | `16ab793aa8d83d9a4bcfa36bb6378cd2bb1fb0f61a54c2916d69ddef635a1099` |
| replay.log | `f013f6e12c617ed698589eeb5f623210ed683aa5052b41ad8a19a600117577f7` |
| Nine-object PE | `060dd447f5f2cc3e8e2e4004e8b2897ab2b770f95eaea8a4304d54dda6622cae` |

## Failure checks

The tests initially failed to import the missing reporter. The first combined attempt passed an absolute Linux source path to Clang in CL mode and failed with no input files. Using the checkout-relative path reproduced the standalone object hashes.

Review exposed two gaps. A receipt without the missing-provider observation passed, and a changed prior report went unread after execution. Regression tests now require the observed stderr digest and inventory counts and check the prior snapshot again before returning.

* The full probe requests 47 functions from 44 objects. Only the expected missing security runtime symbols from usb_irq and haptic are accepted. The controlled subset failure requires the exact missing battery diagnostic. Extra errors, output images on failure or unexpected full success stop the check. Security protections stay enabled. A supported, licensed Windows build environment and initialized runtime are still required.
* The combined Linux x64 sanitizer and QEMU AArch64 user-mode runs each exercise 27 synthetic entry points. Each inverted dispatch condition must produce its own exit code. Both caught all 27 mutations and repeated the original executable hash after restoration. These mutations test dispatch. Individual helper logic mutations belong to the linked standalone reports.
* The [unit tests](../../integration/check_platforms.py) cover evidence membership, symbol and dependency changes, missing receipts, source drift and altered linker results. Neither Linux execution nor the freestanding PE establishes Windows kernel or SM8350 behavior.
