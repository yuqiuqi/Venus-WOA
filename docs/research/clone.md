# V02 and P07 | Distinguishing the clone cap from the cooling state

**A maximum reported cooling state alone does not establish a zero clone cap.** In the pinned Xiaomi source, setup initializes the cap to the clone maximum but initializes the cached level to zero. Reading the cooling state subtracts the cached level from the maximum. Requesting that same state can take the unchanged-level path without sending a notification. This is a source-level possibility under a serialized model. Whether registration or another caller already changed either value on a running device remains unknown.

## Trace and provenance

The Android reference and three OS2.0.6.0.UKBCNXM merged trees all resolve the [touch reference](touch-panel.md) to the K2 command-mode node. Its parent declares two cooling cells. This does not identify the actual registration device. The node declares DCS backlight control, ordinary backlight bounds 4 and 2047, brightness maximum 2047, high-brightness bounds 1 and 2047, and clone maximum 8191. These are different fields. No conversion to nits, PWM, panel bytes or Windows brightness percentages follows.

MiCode venus-r-oss at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 supplies independent source semantics. All seven files identify GPL-2.0-only. The repository includes original observation checks and synthetic tests under its existing license. No vendor code or data files are included.

- [Ordinary fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L2394-L2448) and [extension fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_disp_parser.c#L144-L260) feed separate properties. The [header](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_dsi_panel.h#L125-L135) defines unsigned 32-bit clone fields.
- [Connector setup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde/sde_connector.c#L234-L255) distinguishes the ordinary cooling device and the clone path. [Registration and setup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_cooling_device.c#L82-L146) require a cooling property and successful registration.
- [Cooling operations](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_cooling_device.c#L20-L79) distinguish cached level, getter state and notifier cap. [Display handling](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_dsi_display.c#L330-L355) retains the raw request, bounds the reported clone and calls the event notifier. The [panel helper](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_dsi_panel.c#L1307-L1346) stores a software value. Notification here means a call attempt, with no claim of listener delivery or electrical effect.

## Synthetic record

The standalone predicate accepts a readable array of seven host uint32_t values. It returns -1 for a null pointer or incorrect word count, 0 for inconsistent or out-of-profile observations and 1 for consistency. It emits no device values. This format is local to the audit.

| Index | Observation |
| --- | --- |
| 0, 1 | Prior getter state and prior clone cap |
| 2, 3 | Cooling state presented and retained raw clone request |
| 4 | Observed cap afterwards |
| 5, 6 | Clone event call count and payload, with canonical zero payload when absent |

Assume a successful setup, stable maximum, complete callbacks, valid pointers and no concurrent changes. Allow the setup pair (8191, 8191) and synchronized pairs summing to 8191. An unchanged getter state preserves the cap and produces no call. A change implies a cap complementary to the new state and one call carrying the smaller of the raw request and new cap. A state above the maximum lies outside this successful-transition model. The raw request spans the entire unsigned field for tests. This says nothing about approved input ranges. Missing observations must stay unknown. The predicate cannot establish their authenticity.

For example, a prior pair (8191, 8191) and repeated state 8191 retain cap 8191. Starting instead at (0, 8191) and observing state 8191 implies cap zero and a call with payload zero. Treating these as equivalent would hide the initialization ambiguity.

## Reproduction

Use the [trusted offline setup](../implementation-gates.md) with Python 3.12.16, GCC 14.2.0, LLVM 19.1.7 and QEMU user 10.0.13 on Linux x64. This standalone audit is outside the frozen [18-object integration snapshot](current.md).

```sh
python3 -B -m audits.clone.replay
```

For the optional private check, append `--private SAMPLES MERGED SOURCES` using the [existing tree inputs](gamut.md) and the seven linked files under their original basenames in SOURCES. It verifies Git blob IDs from [the replay](../../audits/clone/replay.py), license markers and the pinned tree profiles before running the same synthetic matrix. The semantics above were traced manually. No download occurs.

The initial matrix failed to link without the predicate. After implementation both sanitized Linux x64 and QEMU Linux AArch64 passed 18,076 records plus pointer and length cases. The forward oracle starts with cached levels. It covers all 8192 first states and all synchronized repeated states, then injects field corruption, arithmetic wraparound and boundary cases. Twelve mutations failed at the intended return codes on both targets, zero survived, and restored sources reproduced the Linux ARM64 executable. The freestanding Windows-target object exposes only venus_clone_observation with no undefined symbols.

| Evidence | SHA-256 |
| --- | --- |
| C predicate | 6ce294b296e435e9144818bdbae3c2b4666e3a604a22257230ae014370f031a4 |
| Generated table | 518d80f6a0c75d228461572ec4a550d28212e72e9a3062a9baf48bd829b4facc |
| Linux ARM64 ELF | b939d85559355a41550c465ca0bfb28e0701f66193f0870ec908f7ccae07cf68 |
| Windows ARM64 COFF | b02971042344389c6fe8cbb476647c0ffc4b8b6c8fa5d7741bb3b215cd13dae2 |
| Public stdout | 455a74564d48d78510a7157e7782b7081407af358d9f66b490404204dded2f12 |

Binding still requires the installed panel identity, version-matched registration and callback ordering, actual policy ownership, mapping to luminance and independent protection evidence. No WDK compile or link, Windows execution, thermal safety validation or physical test occurred.
