# P01 and P06 | Detecting ambiguous battery reply histories

Two identical capacity replies carrying 17 both pass the [isolated comparison](battery-response.md) with a delay of 999 ms. The second could be a new reply or a duplicate. Even a changed word could come from an older transaction. The [history checker](../../platform_checks/history/history.c) rejects repeated properties within one supplied span. It returns a structural mask only. It cannot establish freshness or produce readings for policy.

## Source boundary

I verified the [MiCode Venus charger source](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c) as Git blob `ce0db5a32b882bf84f9e103d1d9ceacb3a189c25` and manually inspected these lines. See the [GPL-2.0-only inventory](wired.md#evidence) for the source and header pins. Only original comparisons and synthetic data are included.

- Lines 248–260 and 702–718 show no per-request sequence field in the scalar exchange. The request names a property and battery index. The scalar reply names a property, value and result.
- Lines 529–551 serialize the write and wait on a shared completion. A down channel can return success without sending. Lines 868–874 and 1001–1002 show a battery cache update and shared completion path. Lines 4187–4190 also signal that completion in probe error handling. These observations do not demonstrate a late reply on actual hardware.
- The [previous study](battery-response.md#board-and-acpi-paths) describes the declared Venus channel, ACPI dependencies and firmware uncertainty. Property 13 requires independently identified semantics. Never infer a profile by trying this comparison.

## Contract

Supply one complete, uninterrupted synthetic history beginning at an independently established clean boundary. The caller must verify the MiCode source profile, channel, session, direction, absence of earlier outstanding traffic and complete event order. A reconnect alone cannot prove a clean boundary. If provenance or completeness is uncertain, discard the history. Never trim an invalid span, resubmit its suffix or use this check to authorize retries.

The three spans must be readable and stable, with aligned unsigned 64-bit timestamps in milliseconds on a single monotonic clock. Events start with one router-up label followed by one or two pending/inbound pairs from [battery.h](../../tools/battery.h). Supply one timestamp for each label after router-up and one 24-byte inbound frame per pair in order. Equal timestamps require independently known ordering. Each pending-to-reply interval must be under 1,000 ms. The gap between pairs has no upper bound. For example, timestamps [0, 999, 10000, 10999] pass with two otherwise valid distinct pairs. There is no whole-history age check or inference of a simultaneous snapshot.

The original [scalar parser](../../tools/battery.c) checks each pair. A property can occur at most once, a conservative test restriction. Any failure rejects the entire span with -1. Mask 0x01 means capacity only, 0x02 means temperature only and 0x03 means both structures passed. Neither the raw word nor the time between pairs is qualified. A late matching reply from outside the span could still pass. Require authoritative delivery, timeout, cancellation and queue-drain guarantees before considering live correlation.

## Reproduction

Run `python3 -B -m platform_checks.history.replay` from a trusted Linux x64 checkout in the [offline environment](../reverse-review.md#run). The [matrix](../../platform_checks/history/matrix.c) preceded implementation and initially failed to link the missing helper on Linux. It checks all 131,072 combinations of five defined-alphabet labels and four property orders, 384 individual frame bit flips, malformed lengths, null inputs, duplicates and timeouts. The [Python oracle](../../platform_checks/history/replay.py) separately uses sorting and unbounded deadline arithmetic on 4,096 timestamp tuples including unsigned rollover.

One timestamp-count mutant survived because the frame size independently rejected a shortened span. The new five-label, two-stamp, one-frame case now kills it at assertion 7. The first COFF check also failed because it expected only the scalar dependency. LLVM showed both security cookie references. The check now requires all three and retains compiler protections.

GCC 14.2.0 with undefined behavior, strict bounds and object size sanitizers and Clang 19.1.7 with QEMU 10.0.13 Linux AArch64 user mode each caught all 15 disposable mutants at their expected assertions. Restoration reproduced the guest ELF. The Windows ARM64 object defines venus_battery_history and references venus_battery_sample, __security_cookie and __security_check_cookie. It is a separate experiment outside the [frozen 68-object inventory](requirements.md). Windows linking, WDK, runtime and physical acceptance remain open.

| Subject | SHA-256 |
| --- | --- |
| history.c | aec09c89a557db40cc6fc4b0dc8344a6ffe88cdd21dbbf01152c0d916b388d8f |
| matrix.c | 1b92a10164ae6f7779f238ac8ad3651dc326d46184b1b4dc364cb685e0ea1a84 |
| replay.py | c4b5f6ecabb78e56ca0852c9a83ec6d894d014242e8bac4fb45b7fdf92c53e43 |
| Timing cases | a5be9a4be9b76b029fb29ec1707464a474c46b89fa884f9a9053b81b6e0127fe |
| ELF | fb5bd180bb739e609b001535251b958045df7d4ce7573f06158b8cc4cd8b42c0 |
| COFF | 476a742ace0161087fef23f3ff22974d40d751ebc840a9c054a376149df67d64 |
| Standard output | b74404d0169019ac85437b45019c9bd444027f93bf95066ed9933278dc9382ac |
