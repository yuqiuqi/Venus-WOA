# P10 | Detached battery notification evidence

A charger message cannot serve directly as Windows battery status. The [Venus event analysis](battery-events.md) establishes only selected dispatch destinations. The [capacity comparison](capacity.md) cannot establish a common energy scale. Even after decoding, Windows distinguishes changes that require notification independently from a request to watch for specified conditions.

## Source boundary

- Microsoft's [battery class interaction](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/battery/interaction-of-battery-status-and-notification-routines.md) and [BatteryClassStatusNotify](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nf-batclass-batteryclassstatusnotify.md) describe the independent changes and the separate query for details. A notification carries context, without the actual reading.
- [Registration](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_set_status_notify_callback.md) describes permitted state flags and capacity outside a range. [Disabling](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_disable_status_notify_callback.md) ends the previous request. [Status queries](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_query_status_callback.md) explain why critical discharge needs independent confirmation. No diagnosis or reporting of critical state is implemented here.
- Microsoft metadata [batclass.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/batclass.h#L129-L146), blob 29675bdd5d18d5dc728965e7e52e28bb7b6b2c7d, separates the tag from the three notification fields. [poclass.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/poclass.h#L307-L365), blob 05459111f4eab94a441b8e11de77b42683c1b1e7, identifies the flags and invalid tag. [Line 111](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/poclass.h#L111) specifies unknown capacity. The [status documentation](https://github.com/MicrosoftDocs/win32/blob/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583/desktop-src/Power/battery-status-str.md#L48-L64) distinguishes AC power from discharge and allows relative units.
- Microsoft documentation licenses are CC BY 4.0 for the [driver guide](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE), [SDK reference](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/LICENSE) and [Win32 reference](https://github.com/MicrosoftDocs/win32/blob/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583/LICENSE). The [metadata license](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE) preserves the header terms. All code and fixtures here are original.

## Local comparison contract

The [helper](../../platform_checks/notify/notify.c) accepts an aligned, readable array of six or eleven uint32_t values. These are synthetic observations, not a serialized Windows structure. Callers must establish freshness, order, uninterrupted battery identity and an unchanged registration for the compared interval. No epochs, callbacks or queues are managed here.

1. Supply previous and current battery tags, previous and current battery online indicators and previous and current power flags. Indicators are separate booleans. Do not infer battery presence from the AC power flag.
2. Only for an active watch, append its tag, allowed flag mask, lower bound, upper bound and current capacity. All three capacity values must already share units and scale. No percentages are converted.
3. Missing input, wrong length, invalid or changed tag, nonboolean indicator, unknown state bits or simultaneous discharge with charge or AC return -1. This narrow profile leaves replacement and ambiguous states unresolved. It cannot decide removal handling.

| Result bit | Observation |
| ---: | --- |
| 1 | Battery online indicator changed |
| 2 | Charging or discharging started or stopped |
| 4 | Critical flag rose, used only as a synthetic proxy for newly critical capacity |
| 8 | AC power flag changed, recorded separately |
| 16 | Current flags include a bit outside the registered mask |
| 32 | Capacity is strictly below the lower bound or above the upper bound |
| 64 | Optional comparison unavailable due to a stale registration tag, empty or unknown mask, inverted bounds or unknown capacity or bound |

Bits 1, 2 and 4 are checked with or without a watch. Bit 64 preserves those observations and bit 8, and suppresses only the two optional comparisons. For example, changing from discharge to charge with a stale watch returns 66. A permitted combination of flag bits in a watch is a set of alternatives. It need not describe a simultaneous physical state. Bits 16 and 32 describe current deviations, without deduplication or timing. Neither zero nor an error is permission to suppress a real notification.

## Reproduce

Use the [pinned Linux toolchain](../reverse-review.md#run) and run `python3 -B -m platform_checks.notify.replay`. The initial corpus preceded the implementation. The [matrix](../../platform_checks/notify/matrix.c) covers null and SIZE_MAX inputs, lengths 0 through 13 and 4,912 distinct vectors generated by a set-based Python oracle. These include all pairs of four-bit states and both online indicators, with absent, valid and stale watches. Equal bounds and unknown values are included. A deliberate change that discarded independent transitions on an invalid watch was caught. The first review found that zero tags were paired only with different tags. Removing the zero-tag guard survived on both targets. The matrix now checks two equal zero tags with and without the optional fields. Repeating that deletion produced the required exit 3 on both targets. The final mutants also remove each unknown-capacity guard independently. The fixture change updated the guest ELF and replay output while leaving the helper object and generated vectors unchanged. Sanitized x64 and QEMU AArch64 each rejected all 25 mutants. The restored source reproduced the guest ELF. The separate Windows ARM64 COFF has a single external definition and no undefined symbols.

Still required are verified tag lifetime, telemetry provenance, units, granularity, event delivery, a safe critical-state policy, registration and removal synchronization, and authorized WDK and hardware tests. No Windows requests, charging actions or firmware operations occur.

| Subject | SHA-256 |
| --- | --- |
| matrix.c | 00ff1ab0eb6835b629b1a9d2931bf7cfca372c9d716b685c9ad4bff6b09fad66 |
| notify.c | 815663a91bb0e1103dd430760d5d5413ab48f95b620dfa32b02318db37aea97d |
| oracle | b33d148b241d9bad2001bc2a7ddb702ae1068249ed3b79247a9f8c59e55c2dfb |
| ELF | 478ca5280df98655b7cf116b36e891e8b599e6af803af7c83e35a73be5172a89 |
| COFF | c6ff87fdfae9adf01f4c44d1f8ce07f7c7a41380185c61331323dbc82a71439f |
| Public stdout | f958d229b5850efd257c8ba7cd3f526354db6cdaeb79cbf7995aa13e32d62b6d |
