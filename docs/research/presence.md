# P01 and P10 | Comparing battery presence with a tag history

**A successful Android getter can return an old presence value during a service outage.** Never infer a Windows battery insertion or removal from that return code. The [comparator](../../platform_checks/presence/presence.c) checks one detached observation against the end of an independently supplied [tag history](tag.md). It requires the caller to exclude unsolicited events. It never generates a tag or accesses a battery.

## Source evidence

Use the four [wired profile sources and licenses](wired.md) without modification. These are GPL-2.0-only interface references as identified there. No kernel implementation, proprietary payload or driver package is included. The two battery paths share property 2 and opcode 48 for this comparison. That numerical agreement cannot identify the service or resolve [other property conflicts](battery-response.md).

- [MiCode Venus](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L525-L559), blob ce0db5a32b882bf84f9e103d1d9ceacb3a189c25. Lines 100–105, 344–349 and 399–402 associate presence with a 32-bit cache slot. The read at 702–717 goes through the function at 525–559 which can return zero before sending anything when down. The getter at 1514–1567 returns the cached field through its default case. The response path at 855–873 indexes the cache by the received property and 1001–1002 signals a shared completion. This observation cannot establish correlation.
- [Linux SM8350 path](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L519-L542), blob 3c2837ef3461730369b52a4edb096795a531926a. The service-down branch returns a retry error. See lines 47–51, 247–250, 431, 454–470 and 1390–1424 for the getter and callback. The presence field has boolean storage. For example a synthetic word 2 would become true there but remain 2 in the MiCode cache. The comparison rejects it in both profiles.

The private [source audit](../../platform_checks/presence/audit.py) checks the pinned digests, constants, field names, selected declarations and ordered text markers. Control-flow conclusions above come from reading those paths. The text checks alone do not establish reachability.

## Local evidence contract

Supply aligned readable uint32_t words and a separate readable 24-byte synthetic inbound frame. Both source profiles require trusted external evidence of the firmware, channel, direction, ordering, uninterrupted service lifetime, one correlated outstanding presence query and a common observation point with the final tag pair. The helper checks the following local labels. It cannot authenticate them, detect replay of an entire valid record or check elapsed time after receipt.

| Word index | Required value |
| --- | --- |
| 0 | 1 for MiCode, 2 for Linux SM8350 |
| 1 | 1 for inbound |
| 2 | 1 only for a separately correlated fresh reply to the pending query, never cached |
| 3 and 4 | Equal nonzero service generations at start and receipt |
| 5 | Elapsed milliseconds below 1000, conservative test cutoff |
| 6 and 7 | Initial and requested tags |
| 8 onward | One through four event and observed-tag pairs as in the tag study |

The six little-endian reply words are owner 32778, assumed response type 1, opcode 48, property 2, binary presence and zero result. The deployed inbound type is unverified. Return −1 on malformed input, terminal uncertainty or disagreement. Otherwise 0 means present with a matching tag, 1 means present with a different requested tag, and 2 means absent. Only the first outcome has a numerical tag match. Two matching presence samples can still straddle a removal and reinsertion. The caller must independently exclude that possibility for any comparison requiring continuity. No registration or Windows status can be derived from this test.

## Replay

Use the [Linux setup](arm64-layout.md) and the four private files named in [the wired audit](wired.md).

```
python3 -B -m platform_checks.presence.replay
python3 -B -m platform_checks.presence.audit SOURCES
```

The initial public run stopped at missing presence.c. The final [matrix](../../platform_checks/presence/matrix.c) checks 9,419 distinct vectors including all single-bit reply mutations on selected good histories, short and extended spans, service changes, timeout, malformed histories and nonbinary values. It separately checks null and SIZE_MAX. A fixed truth table supplies the history expectations. The C implementation calls the unchanged tag helper. The source audit rejects four truncations and ten text changes.

Sanitized Linux x64 GCC 14.2.0 and QEMU AArch64 user mode 10.0.13 with Clang 19.1.7 each killed all 18 mutants. Restoration reproduced the guest ELF. Two runs reproduced both outputs. The freestanding ARM64 COFF has one external definition, venus_presence, and one undefined symbol, venus_tag_history. A proposed Windows DLL experiment was blocked before execution. There is no Windows link, load, Windows runtime or physical result.

| Subject | SHA-256 |
| --- | --- |
| presence.c | 73469dc3e6c2c953b0930009284dc4eccf643b00d2d8ea9751a797f9dd5a358f |
| Linux ARM64 test ELF | 25c32a8d8b26e30a18b853138a88e6d98d64f4415923b3cf184e5a08b324ef7d |
| Windows-target ARM64 COFF | 4adeffe0e70c6b94fa5acd1caf9a30cd57f5701a47f74acd15108e15b07a2a4a |
| Public stdout | 789ccaba560ceea6ba34900f2843a4a12399545faa093e1ccd5cd1b60566fd86 |
| Private stdout | 97f0da32aeff37a4154cc983a18bffd4aa31e4a278ceffd6ada0cc3b63ff0755 |
