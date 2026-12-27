# P02 | Separating USB observations from lookalike messages

**The message alone cannot establish whether external power is present.** In both source profiles, a voltage query for property 1 and an online reply carrying 1 can have identical bytes. The request fields after the header are battery index, property and value. The reply fields are property, value and result. Both triples can be (0, 1, 0). Likewise the all-zero triple can mean an online query or an offline reply. Accepting a header and payload without independent direction and correlation evidence could report a fictitious connection.

The numeric identifier for the USB type getter also differs. Neither profile is a verified description of the running Venus service. Do not probe a device to select a profile.

| Getter | MiCode Venus | Linux SM8350 |
| --- | --- | --- |
| Online | 0 | 0 |
| Voltage now, used only to explain the ambiguity | 1 | 1 |
| USB type | 7 (USB_ADAP_TYPE) | 6 (USB_TYPE) |

Both sources define 6 and 7. The getter maps determine which one is requested. Xiaomi's callback can cache other in-range properties. The [comparator](../../platform_checks/wired/wired.c) deliberately restricts type observations to the requested getter, independent of which other words a callback might store. No raw result is a validated adapter type or negotiated power.

## Evidence

The [battery source and board comparison](battery-response.md) identifies the declared ADSP channel and reference ACPI path. The [notification comparison](battery-events.md) treats a payload value of 0x32 separately. Here 0x32 is an outer opcode. A notification cannot complete this observation.

All four source files below have GPL-2.0-only identifiers. The replay checks Git blob IDs before reading selected declarations as text. Only original test logic and factual identifiers are distributed.

| Private filename and pinned source | Git blob | Relevant lines |
| --- | --- | --- |
| [qti_battery_charger.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c) | `ce0db5a32b882bf84f9e103d1d9ceacb3a189c25` | 28–54, 129–143, 248–260, 425–434, 530–548, 702–731, 810–831, 875–900, 1119–1122, 1348–1370, 4078–4080 |
| [mi_glink.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/soc/qcom/pmic_glink.h) | `ea0b102a484bef2ca11a9bdfae915ec563dc9673` | 43–47 |
| [qcom_battmgr.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c) | `3c2837ef3461730369b52a4edb096795a531926a` | 77–88, 115–120, 148–155, 343–375, 980–1047, 1077–1085, 1491–1531, 1580–1593 |
| [linux_glink.h](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/linux/soc/qcom/pmic_glink.h) | `7cddf10277528ef219ebd4f9f1abed4c3da97c25` | 11–22 |

The private checks compare header field order, owner, request/response type, USB status opcode, MiCode timeout and online/type maps. The request/reply layout, service and callback observations above and below come from manual source inspection. The MiCode read path can return success while the channel is down, leaving a cached value. Linux checks service state before its getter update. Neither fact proves sample freshness. The two profiles use a 1000 ms wait and HZ ticks respectively.

## Local contract

The caller supplies two readable byte spans. The 16-byte local record is test metadata and never goes on the wire.

| Offset | Meaning |
| --- | --- |
| 0 | Independently selected profile, 1 MiCode or 2 Linux SM8350 |
| 1 | Outstanding getter, 1 online or 2 USB type |
| 2 | Direction, only 1 for inbound |
| 3 | Only 1 for one independently correlated pending observation |
| 4, 8 | Little-endian 32-bit service generation at start and receipt, equal and nonzero |
| 12 | Little-endian 32-bit elapsed milliseconds, strictly below 1000 under local test policy |

The 24-byte synthetic reply contains six little-endian 32-bit words. Require owner 32778, request/response type 1, USB status opcode 50, the selected property, an observation word and zero result. Little endian is the target assumption for MiCode. The expected inbound type is a conservative test assumption. The callbacks do not authenticate it. The comparator rejects nonbinary online words as local policy and preserves the full unsigned type word without interpretation. A negative return rejects the observation.

This stateless helper cannot detect replay of a whole valid record, authenticate the labels, observe service restarts, or establish actual timing. A trusted caller would have to supply those guarantees, invalidate the transaction on interruption or conflicting evidence, and consume it at most once. No transport, cache, electrical control, thermal decision or hardware interaction exists here. P02 still requires an authorized profile, service lifecycle evidence, charger ownership and independent protection telemetry. Nothing here establishes P03 fast charging.

## Reproduce

Run `python3 -B -m platform_checks.wired.replay` in the [pinned cloud environment](aggregate.md). Add `--private SOURCE` with the four named files in a trusted directory to run four source identity and eight altered-declaration negatives before the public matrix.

The first test failed to compile without the helper. The Python oracle generates 1,764 cases (1,746 distinct), including every single-bit change to each of four trace and message pairs, wrong properties, time boundaries, service changes, high raw values and ambiguous labels. The [matrix](../../platform_checks/wired/matrix.c) adds null, length and offset-buffer checks and varies the direction and correlation labels on identical data. Sanitized Linux x64 and QEMU AArch64 user mode each caught 22 mutants and passed after restoration. The Windows-target COFF contains one external definition and no undefined symbols. No WDK build, Windows runtime or physical gate advanced.

| Evidence | SHA-256 |
| --- | --- |
| wired.c | `64eae51a547434a8265015ba0fa64d77ecfa4f2a9a0e6e813093c73a4bbb5f99` |
| matrix.c | `fa49e74585e3979805e35e27c1df9c24d726f07e486dde6a1ce76ef11eedd800` |
| Oracle include | `b5620bec1c68bb709a16353fe9e40ee9a5a5d6c86b6eb9b21e5ce48e8465ea7b` |
| Linux ARM64 ELF | `ccf42bfd2b24a1fcc6dc3551dbe3b0ec1cae6273194142bcef7b5259fd37265e` |
| Windows-target ARM64 COFF | `b1881f6d5e3de5c7840e56e735cb6992c05f24918cf19b9703de971a61021825` |
| Public stdout | `f91cc76218b42771eac2cb262cace4aa954312d79fc512d459d4e0131dbd8110` |
| Private stdout | `ba4aef6115b59871febd90108aa4b040ca8871bb639ebdeac2225c97bc915583` |
