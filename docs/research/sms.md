# N06 | SMS status changes

The [offline comparator](../../platform_checks/sms/sms.c) checks two detached status observations for one synthetic message store. It consumes numeric flags and indexes only. It never opens a device or reads, deletes, sends or stores messages.

## Windows contract

- Microsoft's [status definition](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/wwan/ns-wwan-_wwan_sms_status.md) distinguishes a full store from a newly arrived non-Class 0 message. A full flag persists through incomplete deletion. A new flag persists through incomplete processing of a read-new request. Setting a flag requires unsolicited notification. Clearing one does not. The [configuration](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/wwan/ns-wwan-_wwan_sms_configuration.md) supplies the store limit. Documentation is [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/LICENSE).
- Microsoft [wwan.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/km/wwan.h#L1849-L1857), Git blob `2c8f9e4501e921e57bcad40c6565989f1f9c8b7f`, assigns full to bit 0 and new to bit 1. Line 1747 defines the absent index as zero. These are status bits, distinct from the request filter enumeration. The [metadata license](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE) preserves WDK terms. The comparison and tests are original. These references were inspected manually.

The [status notification](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/network/ndis-status-wwan-sms-status.md) can also complete a query. A query completion alone cannot prove unsolicited delivery. Class 0 uses a separate receive indication. Unsupported SMS handling remains outside this profile. The [general guidance](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/network/mb-sms-operations.md) names WWAN_STATUS_SMS_UNKNOWN_ERROR while the [specific query guidance](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/network/oid-wwan-sms-status.md) names NDIS_STATUS_NOT_SUPPORTED. Establish the applicable interface version and synchronous versus completion status fields before interpreting such failures.

## Scope and outcomes

Assume successful, adjacent observations with stable configuration, one known store, no intervening reset or hidden transitions, and independent evidence about the intervening interval. A real caller would first need to verify those prerequisites, the [NDIS wrapper](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/ndiswwan/ns-ndiswwan-_ndis_wwan_sms_status.md), operation success and provenance of every completion and indication. Unknown evidence cannot be treated as a successful completion.

The local profile requires a positive maximum. Each observation with the new bit set needs an index from 1 through that maximum. Otherwise its index must be zero. Reject unknown bits or an indication value outside 0 and 1. These checks apply to both endpoints before comparing changes.

| Result | Interpretation |
| --- | --- |
| −1 | Invalid profile input |
| Bit 0 | Full disappeared without evidence of completed deletion |
| Bit 1 | New disappeared without evidence of completed read-new |
| Bit 2 | At least one rising flag lacks a matching unsolicited indication |
| Zero | No contradiction in the checked transitions |

The local completion mask assigns 1 to completed deletion and 2 to completed read-new. Completion permits a drop without requiring it. A supplied indication value of 1 means evidence covers all rising bits. The helper cannot establish whether an index change while new remains asserted signals another arrival. It cannot detect replay, correlate asynchronous operations, check payloads or validate SMS transport.

For example, going from full alone to new alone at index 1 in a 37-slot store requires both deletion evidence and notification. With neither, the result is 5. With only deletion, the result is 4. With both, it is zero. A read-new completion alone cannot explain this change.

## Failure-driven replay

Run `python3 -B -m platform_checks.sms.replay` in the [offline environment](../reverse-review.md#run). The [Python oracle](../../platform_checks/sms/replay.py) uses set differences. The [C matrix](../../platform_checks/sms/matrix.c) evaluates 13,177 cases including every valid flag and completion combination across boundary indexes, five limits and single unknown bits. It checks 11,737 invalid inputs, 882 zero results and 558 conflict results. The simultaneous absence of both completion types cannot coincide with a rising bit when both flags have fallen.

The first compile lacked the implementation. Two pilot mutations produced compiler diagnostics for an unused parameter and an integer in boolean context. Neither counted as detection. Cross-contaminating the indexes and discarding one conflict bit instead gave compilable faults. Native Linux x64 with sanitizers and QEMU AArch64 user mode each detected 16 of 16 final mutants by exit code. The restored guest hash matched. Two public commands reproduced stdout.

| Evidence | SHA-256 |
| --- | --- |
| Public stdout | `b6f5bdd801f830285b85ed376854ca6a8bcfaf8988b203e0919ae55f0da2635e` |
| Oracle | `92e03dd7f37855eaca835a169a96ea9991a9a76fa29ec5bc24d44953d95b1285` |
| Linux AArch64 ELF | `bb4c301c93f921b289c8529709ff4d142df538149ab8150d42cdb56a82139fe8` |
| Freestanding ARM64 COFF | `2ffe792ae7b7aee5938c2b5dd1c44ccb368ea1a233c1ea1dd372bf2c9c4f6ae7` |

**Venus binding remains blocked.** The [modem audit](audio-radio.md) found the reference ACPI occurrence of QCOM1AD7 on a thermal zone. The adapter requires a separate IPAB child. Signed provisioning, actual adapter enumeration, the modem service protocol, SIM and carrier behavior and independently attributable events remain unknown. No WDK link, Windows execution or physical testing occurred.
