# P01, P06 and P10 | Passive battery response evidence

**Binding decision.** Do not infer battery temperature from property 13 without independent firmware identification. Two SM8350 source families assign different meanings to the same number. A message can pass length, owner, operation and result checks and still carry the wrong quantity. This prevents automatic detection from the response alone.

| Property | MiCode Venus | Linux v6.12 SM8350 path |
|---|---|---|
| 4 | Capacity | Capacity |
| 12 | Constant current | Temperature |
| 13 | Temperature | Technology |

The [MiCode enumeration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L99-L116) includes an additional entry before temperature. The [community Venus revision](https://github.com/AOSP-for-venus/platform_kernel_xiaomi_venus/blob/965fd384c0ee0c0d11ec778e79b11935f9e180d7/drivers/power/supply/qti_battery_charger.c) agrees on this ordering. Compare [upstream identifiers](https://github.com/torvalds/linux/blob/v6.12/drivers/power/supply/qcom_battmgr.c#L41-L57) and its [SM8350 callback](https://github.com/torvalds/linux/blob/v6.12/drivers/power/supply/qcom_battmgr.c#L1080-L1157), blob f0a64c00ddaae0481a001726585cd13ee450dbde. This establishes source divergence only. Neither revision identifies the running remote service on a particular handset.

## Board and ACPI paths

The [pinned Aloha Android and three stock overlay trees](storage-contract.md) each contain two nodes with the same PMIC GLINK compatible string. Selecting by that string alone is ambiguous.

- The battery client is below /soc/qcom,pmic_glink on PMIC_RTR_ADSP_APPS. Its parent names adsp, service tms/servreg and path msm/adsp/charger_pd. These identify the declared channel and protection domain. The separate PMIC_LOGS_ADSP_APPS channel is excluded. Missing status properties are recorded as such.
- In the pinned Aloha DSDT, PMBM (QCOM1A2A) depends on PMGK (QCOM1A8E). Its status method returns 0x0F and its resource buffer contains only an EndTag. PMGK returns 0x0B and depends on GLNK (QCOM1A84) and ABD (QCOM0527). GLNK lists IPCC and RPEN. ABD lists PEP0. These are static declarations, with no AML invocation or inference of a Windows message format.
- [MiCode transport](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/pmic_glink.c#L647-L697) reads the channel and domain. Lines 447–468 dispatch by owner. [Header fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/soc/qcom/pmic_glink.h#L38-L47) come from blob ea0b102a484bef2ca11a9bdfae915ec563dc9673. The charger, transport and community blob IDs and Windows INF provenance are in the [power audit](power-thermal-charging.md). All implementation here is original. No upstream kernel files, device captures or firmware are included.

## Narrow comparison contract

The [C helper](../../tools/battery.c) accepts two readable spans and elapsed milliseconds. It decodes an isolated synthetic inbound observation. It has no channel, requests, setters, cache, hardware access or power policy.

1. Three local labels must indicate a MiCode-profile router up, one pending capacity or battery-temperature observation, and inbound delivery. The caller must supply trustworthy direction, profile, uninterrupted session and timing evidence. These labels are test metadata outside the message. Unknown ABI, log channel, disconnect, cached value, missing steps, duplicate delivery and concurrent pending events invalidate this window. Repeating a whole trace in a separate call cannot be detected. The scalar response has no transaction identifier. Do not use this comparison to certify freshness.
2. The delay is an unsigned monotonic interval. The test profile rejects 1000 ms and later. That conservative boundary derives from the source wait constant at line 54. It is independent of scheduler tick rounding. The [source wait path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L529-L550) serializes requests and can return success on a down link while retaining prior values. A successful API return alone cannot establish a new observation.
3. The [scalar layout](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L248-L260) is three header words followed by property, value and result. Compare [owner and operation](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L28-L38), [read path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L702-L717) and [response handling](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L810-L875). This local profile assumes six little-endian 32-bit words and requires request/response type 1, the battery status read operation, the matching MiCode property and zero result. MiCode uses native u32 fields. The type check is stricter than its opcode dispatch. No claim is made about every production response. Model strings, vendor extensions, other clients and notifications are outside scope.
4. The result is -1 on rejection or the unmodified unsigned word widened to 64 bits. Even an extreme raw value is retained as data. It is never approved as a measurement. [MiCode conversion branches](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1536-L1555) differ in truncation and rounding. Unit conversion, plausible bounds, sign, calibration and alarm handling require separate evidence.

## Reproduction

Use the [reverse-review environment](../reverse-review.md#run) with ACPICA iASL 20250404 for the optional private comparison. SAMPLES and MERGED are the trusted directories defined in the storage audit. No device or captured packet is required.

~~~sh
set -eu
python3 -B -m tools.reverse_review
python3 -B -m tools.battery
python3 -B -m tools.battery --private SAMPLES MERGED
~~~

Both commands for the battery run the same synthetic matrix. The private command also checks the pinned DT and ACPI paths and rejects 12 changed DT declarations and four modified disassembly inputs. Private content never enters the generated C cases. The disassembly checks depend on the pinned iASL layout and selected text markers.

Python uses an exact trace lookup, byte-prefix and suffix comparisons and unsigned little-endian conversion. C uses individual predicates, word shifts and a property switch. Of 1,954 rows (1,945 distinct), 94 retain a raw value and 1,860 reject. Each property gets all 729 triples over labels 0–8, 192 one-bit changes, truncations, extra bytes, cross-profile identifiers, time boundaries and signedness probes. Two null-pointer checks and 27 short-span checks use an otherwise valid row. Review of 3485dfe found that zero padding could hide a missing lower bound on the trace count. A disposable change from count != 3 to count > 3 survived the original host and ARM64 matrices. The regression now holds all underlying bytes valid while shortening just the declared span for counts 0–2 and byte lengths 0–23. The oracle and C implementation share source assumptions. They cannot prove an undocumented ABI.

GCC with undefined behavior, strict bounds and object-size checks and a QEMU Linux ARM64 executable both caught twelve disposable mutants. The previously surviving count mutation now fails group 5, and the corresponding frame lower-bound mutation fails group 6. Two null acceptance changes fail group 2. Trace length, frame length, timeout, profile, direction and result checks fail group 3. Substituting upstream property 12 or dropping the raw high bit fails group 4. Each build must succeed and produce its designated result. The restored executable must match its original digest.

| SHA-256 subject | Digest |
|---|---|
| Original C | 859448620d1564ec3eca79bbe9a909efe63b7ee8c922803be160ddfb37a13253 |
| Public stdout | 23006fb73d880088b73febe4e88e2c56ded949bf99b7f566e27450d914d6b7ab |
| Private stdout | c4085932051ab07a9aeb497c62e02c72f9811339b0fe4aeeb433065e3807927c |
| Freestanding ARM64 Windows COFF | ed12f811b952037a31294bf775c4345fde2a7911b82b0dbb91ea88b93e882438 |

## Native prerequisites still open

- **P01** requires an authorized firmware-specific property map and gauge scaling contract, signed ARM64 transport and battery binding for a fixed Windows build, and independently validated sample provenance.
- **P06** additionally requires signedness, sensor identity, unit and zone mapping, calibration and invalid-reading behavior. This helper covers no connector or SoC sensor. It cannot inform throttling, protection or charging decisions.
- **P10** requires a verified event source, service restart and stale-cache invalidation behavior, response correlation and Windows battery-class notification semantics. No notification is emulated here.

Only a freestanding helper was compiled for Windows. The [Windows host and WDK prerequisites](preview3.md) remain unresolved. All driver and physical acceptance gates are unchanged.
