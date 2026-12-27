# N07 | Detached slot mapping responses

**Two slots do not establish two cellular connections.** A modem can expose two slots with only one executor. An executor is an instance of the cellular stack. The mapping identifies its slot. A separate concurrency limit describes how many executors can be active at once.

The [parser](../../platform_checks/slots/slots.c) compares a stable synthetic MBIM response body with three independently supplied system capability values. It never constructs a request, contacts a modem or changes a mapping. No device or subscriber identifiers are required.

## Evidence and limits

- Microsoft's [multi-SIM description](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/network/mb-multi-sim-operations.md#L287-L340), Git blob `86c84d604ba8adb117a7e7a4528df97403bf1dcb`, specifies the mapping count, offset and length pairs and four-byte slot indexes. Lines 56–58 and 215–225 describe zero-based numbering and concurrency. Duplicate values and out-of-range slots appear under invalid parameters. The [system capabilities](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/wwan/ns-wwan-_wwan_sys_caps_info.md) independently constrain executors, slots and concurrency.
- The [mapping OID](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/network/oid-wwan-device-slot-mappings.md) describes a current mapping even on a failed change. Parsing that mapping cannot establish success. The NDIS [list header](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/wwan/ns-wwan-_wwan_device_slot_mapping_info.md) is a different representation. Its page names WwanStructSlotIndex, while the inspected [wwan.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/km/wwan.h#L141) lists WwanStructDeviceSlotMap. No alias or conversion is assumed.
- The same header at lines 2152–2153 defines supported counts of two slots and one executor. The general MBIM model describes multiple executors. Two-executor vectors here exercise the general format only. Check the actual installed stack and protocol version before choosing a binding. The documentation is [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE) and [metadata](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE) retains WDK terms. References were inspected manually. Parser and tests are original.

## Local compact profile

Require 1 ≤ concurrency ≤ executor count ≤ slot count ≤ 2. The little-endian span contains a four-byte count equal to the executor count, one eight-byte pair per executor and one four-byte slot value per pair. Exact lengths are 16 and 28 bytes. Reject padding, aliases, gaps, incorrect lengths, duplicate or out-of-range values and unsupported capabilities. Only fixed offsets are read. Offset values select between checked orders without becoming pointers.

Return −1 on rejection. Otherwise bit i is set when executor i maps to slot 1. For example, two executors mapped to slots 1 and 0 return 1 in either data order. Slot 0 alone returns zero. The result must remain paired with the input capabilities. It reveals no SIM presence, registration, subscription, default data choice or switching success.

## Replay

Run `python3 -B -m platform_checks.slots.replay` in the [offline environment](../reverse-review.md#run). An independent Python oracle enumerates every legal compact record by permutations of assignments and payload order, then checks membership for each synthetic case. The 3,466 vectors comprise 11 legal combinations and 3,455 rejections. They cover lengths 0 through 29, individual bit flips, all-ones words and inconsistent capability triples. The C matrix also checks null pointers and SIZE_MAX with offset buffers.

The initial compile lacked the helper. A pilot expected the general mismatch exit 1 when weakening exact length to a minimum. The SIZE_MAX check on the first legal record detected it earlier with exit 3. The replay now requires that specific exit. All 17 mutations were detected on sanitized native Linux x64 and QEMU AArch64 user mode. The restored guest matched its pin and two public runs reproduced stdout.

| Evidence | SHA-256 |
| --- | --- |
| Public stdout | `43f2fe8356b36d8a9ccf8af5f9d7045e8dd074d8b58c0b98f783738687665121` |
| Oracle | `8d75095d14cb7b52587f85aa8dd58fc4e6ceb740254ef1fd811de54402b5d8ac` |
| Linux AArch64 ELF | `7640b4ee3a4274c5d2dc9427eab50e95c11b222538e1f455403499a2132b75b8` |
| Windows-target ARM64 COFF | `2d4cfe509cb50e59d70d5ecdcd0936599517b49d40cfb9c74ced5776e1f47ad9` |

The [Venus modem path](audio-radio.md) remains unresolved. There is no evidence here that the phone exposes MBIM, a particular topology or a matching signed Windows adapter. Transport framing, completion status, authenticated source, configuration lifetime, physical wiring and actual carrier behavior remain separate prerequisites. No WDK build, Windows execution or hardware test occurred.
