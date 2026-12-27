# V04 | GetFeature completion for the synthetic contact maximum

The [adapter body](../../validation/vhf/feature.inc) answers one normalized request for the [synthetic touch descriptor](touch-schema.md). The maximum feature contains ID 2 and value 10. Its completion can fail even when both bytes were ready. Conversely a successful completion call can convey a rejected request. The helper returns the completion call's status unchanged for each valid operation token. The request result goes into the call.

## Evidence boundary

* Microsoft documents [GetFeature registration](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/ns-vhf-_vhf_config), the [asynchronous callback](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nc-vhf-evt_vhf_async_operation), [transfer packet](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/hidclass/ns-hidclass-_hid_xfer_packet) and [completion](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nf-vhf-vhfasyncoperationcomplete). Completion can occur inside the callback. We model immediate completion only. The actual event callback returns void. This helper sits below that boundary and is never registered.
* The [requester IOCTL](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/hidclass/ni-hidclass-ioctl_hid_get_feature) and [HidD_GetFeature](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/hidsdi/nf-hidsdi-hidd_getfeature) include an ID byte. Those are requester contracts. They do not establish how a particular VHF build initializes the callback buffer. The model assumes a trusted adapter has already established a writable, ID-inclusive span with the request ID supplied separately in reportId. It never reads uninitialized output to infer the request. Verify this assumption, including length and ID placement, against the target WDK and isolated Windows HID stack before any integration.
* [vhf.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/vhf.h#L27-L85) blob 0a30950998540e2913a94385253ca590d776f04d provides an opaque operation handle, callback declaration and fallback packet when [hidclass.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/hidclass.h#L180-L184) blob 291beb0459dbb7e4a0aeec320e685069f800afbb has not defined one. See the [completion declaration](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/vhf.h#L211-L218) and [ntstatus.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/ntstatus.h) blob 6c56b05c1451d1b7dc7513be28d56c3ef419b950 lines 171, 2162 and 3786. Microsoft wdkmetadata revision fbb3a13785073a707c6171bffbd5522438031732 retains [WDK terms](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE). Only interface facts and original project code are included.
* The [prior packet encoder](touch-packets.md) supplies the local capacity. The [Venus source and transport conflicts](finger.md) remain. No claim of ten working contacts, correct physical dimensions or verified SPI delivery.

## Contract and failure handling

Use one fresh, live, non-null token per invocation and disjoint stable storage. The caller must guarantee valid pointers and at least two writable bytes for accepted requests. Packet shape alone cannot establish those facts. No operation state is shared. Exactly one completion attempt occurs per invocation with a valid token. There is no token registry, duplicate invocation detection, automatic retry or deferred work. An ambiguous completion must stop that operation. Never reuse the packet after the attempt.

| Local condition, in priority order | Disposition |
| --- | --- |
| Null token | Return STATUS_INVALID_PARAMETER locally without calling completion |
| Null packet, absent buffer or length other than two | Complete with STATUS_INVALID_PARAMETER |
| Different report ID | Complete with STATUS_NOT_SUPPORTED |
| Report ID 2 and exact length | Encode the maximum and complete with STATUS_SUCCESS on two encoded bytes |

These error choices and the exact length rule are local policy. Output stays untouched on rejection before the mock takes ownership. The mock checks bytes at completion, overwrites its own storage, invalidates metadata and can service an independent nested request. Canaries detect selected late writes. This does not detect every possible read or model actual concurrent teardown.

## Reproduce

Run `python3 -B -m validation.vhf.replay > feature.log` on Linux x64 with Python 3.12.16, GCC 14.2.0, Clang and LLVM 19.1.7, LLD and QEMU user 10.0.13. The first test compile failed at the absent model header. The [test](../../validation/vhf/test_feature.c) covers all 256 IDs, seven lengths including 258 and UINT32_MAX, three packet presence cases, five completion returns and six initial byte values. That gives 161280 combinations per target plus 256 nested pairs and two null token checks. Oversized lengths are deliberately inconsistent metadata over bounded test storage and must be rejected without accessing the claimed range.

Sanitized native Linux x64 and QEMU Linux ARM64 passed. Review of b6df5f1 found two gaps. A null-token guard that only worked with a null packet and a length cleared before completion both survived on x64. The test now pairs a valid packet with a missing token and snapshots the complete packet metadata for comparison inside the mock. Seventeen disposable mutations were killed on both, including truncating length, suppressing or duplicating completion, replacing its return status and writing after completion. Zero survived. The harness checks restored source and repeated guest digest.

| Source or result | SHA-256 |
| --- | --- |
| feature.inc | 298984d53255c5143f4a430b1146eec48c5c90153dfc3ff82142d61ef749e3f9 |
| installed.c | a1af2b1467ebc006b6a42857f01f5839673601c3e9860db3ec552cbf81c39b95 |
| model.h | 4aefe471a13f295be0cb876543eda8f87aca07207c18290f1c9481210be1e98a |
| synthetic.c | 981544163bb0122a96b9b7a8a58ca3b8edc0fda30a3f3734295b6b416c9b6a57 |
| test_feature.c | de4926347879dcc854335370d69c73edb0524131696f449187d5e7cdb636ae91 |
| replay.py | 9841ddc2cc75ce34996c148f4d6ca60730254a994f6f128d958f94d5b68da63e |
| Linux ARM64 ELF | 025988387b2fe908cda84e4b890170e78bcf4c12ac7c6ac5b7312bce916af388 |
| Synthetic ARM64 COFF | a26ab2cd1e4e618a85cd4ea304fce475ba84d448008c1bdc8a844dace79b041c |
| feature.log | 2e85bb6f8553bd48266cdf84480c9e6b3f09b038ec3c5e889ccc825bc7508373 |

The synthetic COFF defines venus_get_feature and needs mock_finish and venus_touch_max. The [installed-kit translation unit](../../validation/vhf/installed.c) remains uncompiled. In a separately authorized [compatible environment](windows-replay.md), compile it only as C11 for native ARM64 with kernel headers and a matching SDK and WDK. Verify the packet offsets, types, unresolved completion and encoder references and IRQL requirements. No callback registration, device creation, WDK link, Windows execution or physical test here.
