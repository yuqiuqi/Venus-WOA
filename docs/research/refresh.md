# V03 | Which refresh transitions are described?

**The touch-linked K2 node has distinct 60 Hz and 120 Hz switch records.** Each contains four packets occupying 38 bytes total, with payload lengths 3, 2, 2 and 3. Exactly one byte differs between the two properties. Their per-rate digests agree across the [Aloha Android reference and all three Lahaina trees derived with Venus overlay 27](panel-budget.md). The reference traversal starts at 120 Hz, the derived traversals at 60 Hz. Comparing by position would swap them.

| Hz | Timing child | SHA-256 of timing-switch property |
| ---: | --- | --- |
| 60 | timing@1 | 4c19f84707b85083fdd1df7e685fef51f044adc93e55d6e21ba4004cb0867020 |
| 120 | timing@0 | 45b6bf1ce3e9d42a6c5c3bec49dd077f6980efe4a76189ea511156386097081f |

The [checker](../../platform_checks/refresh.py) joins by the declared rate after verifying the [two panel references](panel-selection.md), touch path, named modes, DSC geometry and clock. Both records explicitly declare low-power transfer state. Neither 30 nor 90 Hz has a timing child here. K2 declares panel operating mode switching. The separate dynamic resolution switch enable, dynamic FPS enable, dynamic clock enable, QSync minimum and Xiaomi backlight-dependent FPS enable properties are all absent on this node. These observations do not exclude other firmware or software paths.

## Why the absent flag is insufficient

The following are manual source observations from Xiaomi's pinned kernel, GPL-2.0-only. The executable uses original comparisons and synthetic data. No command bytes, kernel code or DTBs are distributed. See [rights boundaries](../../THIRD_PARTY.md).

* [dsi_panel.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L1559-L1570) (068bdddf0eed2a446cf18717db695a37f1a9159f) treats the operating mode switch separately from the [dynamic resolution setting](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L3155-L3175). See also the [QSync, dynamic clock and FPS readers](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L1258-L1356).
* [dsi_drm.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_drm.c#L426-L470) (c18832435d6431443a31a41b617b74e54ef9254d) can add the dynamic mode switch flag (DMS) after state and validation checks. The inner condition requires unequal DRM modes, no variable refresh, panel operating mode switch or dynamic clock flags, and either unchanged active state or continuous splash. The panel capability alone does not set the operating mode switch flag. The local truth table tests only whether this branch adds DMS. False leaves any incoming flag unknown.
* [dsi_display.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L5112-L5123) (4fe911fb3f5820e084573d958a63515ad7e48a38) checks DMS plus command mode before [comparing active geometry and refresh](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L4968-L4989) for a distinct DMS_FPS flag. The two K2 profiles have identical active dimensions and different rates. The [panel switch call](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L8139-L8147) tests DMS itself. No runtime flags are available.
* [Panel dispatch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L4634-L4652) also consults a Xiaomi-specific selector. [mi_disp_parser.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_disp_parser.c#L194-L195) (9ba23b8ecb53081ce201c2a35dad04e25b4d2d01) identifies its property and [mi_dsi_panel.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_dsi_panel.c#L1523-L1547) (13579cf1d9e723f570ae36529731ee3bc745d081) shows alternate command sets. This snapshot cannot identify the software running on any phone.
* The [packet reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L1793-L1849) uses a seven-byte header and two-byte length, high byte first. The [state reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L1937-L1946) permits a missing state and the packet counter can stop with fewer than seven bytes remaining. Our local profile requires explicit state, no trailing fragments, positive lengths and a 1,024-byte input ceiling before checking structure and the rate-specific hash.

## Reproduce

Run from a trusted Linux x64 checkout with Python 3.12.16. The second command needs the private [pinned inputs](panel-budget.md#reproduction-and-reverse-review). Its output contains only metadata.

```sh
python3 -B -m unittest platform_checks.check_refresh > tests.log
python3 -B -m platform_checks.refresh "$SAMPLES" "$MERGED" > refresh.json
sha256sum tests.log refresh.json
```

The [suite](../../platform_checks/check_refresh.py) first failed on the missing module. Five tests passed after implementation. Three of 64 inner condition combinations add DMS. The tests reject non-Boolean inputs, partial records, unexpected rates, swapped identities, changed state, missing fields and capability drift. All 13 disposable mutants failed the intended tests and the original source was restored. The tree replay verified eight records. SHA-256 for tests.log is 964b7fc2222cac6c088641fed7b937dfc6cc818ff69ccc8149551da00f0ab4c8 and for refresh.json is d3f0481404d3aff563e72bee15ae4863555a6989af6038e47166ee905f63058f.

This Python audit adds no target object. The default simulator conflict, physical panel identity, installed mode, supported transition sequencing, adaptive policy and Windows display stack remain unresolved. No command transmission, panel programming, hardware model or driver acceptance.
