# V01 and V03 | An explicit reference to K2 MP

**The Aloha Android Venus DTB names K2 MP in the primary DSI boot argument.** This is a third distinct reference alongside the default simulator phandle and the SPI touch link to base K2. The [shared panel ID](panel-variants.md) cannot distinguish K2 MP from base K2 or K2B. The three OS2.0.6.0.UKBCNXM overlay products have no corresponding primary selector in their chosen boot arguments. They are offline reconstructions before any additional boot-time changes.

| Evidence | Exact scope | Consequence |
| --- | --- | --- |
| [Aloha Android sample](../M0-offline-evidence.md#reproducibility) | One primary key, MP node name, colon and empty suffix | No timing or topology index specified by this value |
| [Three stock-derived trees](panel-budget.md) | Primary key absent from the inspected property | Effective selector unknown |
| All four trees | MP timing children at 60, 90 and 120 Hz | A 90 Hz declaration exists for this candidate. Active mode unknown |

The [reader](../../platform_checks/selector.py) rechecks the prior [three-node comparison](panel-variants.md) and input hashes. It classifies only a narrow plain ASCII profile with one chosen node, a single terminal NUL, no quoting, escapes, standalone double dash or duplicate primary key. The local limit is 4,096 bytes including the terminator. The exact primary spelling and value are required when present. A dash alias is rejected even if the kernel might accept it. The MP leaf must be unique across the tree after removing unit addresses. The output omits command lines and unrelated properties. Do not use this as a general boot argument parser.

## Source trace

These are static readings of MiCode's Venus kernel. Only original checks and synthetic fixtures are distributed under the project license. See [third-party boundaries](../../THIRD_PARTY.md).

* [drivers/of/fdt.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/fdt.c#L1046-L1103) (650c028de779b33b200da24d37d13d0591a08ccd, GPL-2.0) shows how configuration can force, extend or read the chosen text. [kernel/params.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/kernel/params.c#L77-L97) (8e56f8b12d8f7e87db7388287facf6c978b2d2b3, GPL-2.0-or-later) normalizes dashes during comparisons and [bounds copied strings](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/kernel/params.c#L491-L502).
* [dsi_display.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L8535-L8539) (4fe911fb3f5820e084573d958a63515ad7e48a38, GPL-2.0-only) declares the primary parameter. [dsi_display.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.h#L26) (940fa04d810fdc504ed884592f6aeba3412ce3cd, GPL-2.0-only) defines a 512-byte bound. The [name parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L2539-L2565) accepts the prefix before a colon. The [index parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L2476-L2533) looks separately for explicit overrides.
* [Probe](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L5825-L5866) uses a name lookup on the enabled path. [drivers/of/base.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/base.c#L1009-L1023) (db7fbc0c0893cdb609034486b0d9f300ad029d49, GPL-2.0+) searches from a node using [case-sensitive basename comparison before @](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/base.c#L58-L71). The audit checks uniqueness, without emulating traversal or assuming this path ran. Actual kernel build options, module parameter delivery, firmware overrides and panel handoff are unavailable.

## Separate transfer times

MP has the same four-lane, 30-bit host, 10-bit component and 8-bit compressed profile used for the [earlier arithmetic](panel-budget.md). The checker verifies the lane properties, compression fields and named MP timings. The estimates below assume the pinned nonzero clock and command-mode calculation. They exclude dynamic clock changes.

| Hz | Estimated minimum per lane in Hz | DSI estimate in µs | MDP declaration in µs |
| ---: | ---: | ---: | ---: |
| 60 | 558336000 | 6842 | 14000 |
| 90 | 837504000 | 6842 | 9500 |
| 120 | 1116672000 | 6842 | 6800 |

[dsi_panel.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L805-L815) (068bdddf0eed2a446cf18717db695a37f1a9159f, GPL-2.0-only) reads the MDP field. The [calculation](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L3979-L4007) retains a nonzero MDP declaration separately when the clock is supplied. [Mode enumeration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L6810-L6829) copies both fields. An identical truncated DSI estimate therefore does not imply equal MDP transfer times. These are numerical checks only. No scheduling recommendation, panel programming or electrical validation follows.

## Replay

Use the trusted Linux x64 [toolchain](arm64-layout.md) with Python 3.12.16, GCC 14.2.0, Clang and LLD 19.1.7 and QEMU user 10.0.13. Only the final command requires the [private inputs](panel-variants.md#reproduce).

```sh
set -eu
python3 -B -m unittest platform_checks.check_selector > tests.log
python3 -B -m platform_checks.selector > public.log
python3 -B -m platform_checks.selector --private "$SAMPLES" "$MERGED" > selector.json
sha256sum tests.log public.log selector.json
```

The [tests](../../platform_checks/check_selector.py) first failed on the absent reader. An initial terminator mutation changed Boolean precedence and caused an unrelated exception. The corrected deletion survived because removing the terminator also removed the colon during slicing. A non-NUL replacement after the colon now isolates the guard. Review also reproduced an early ABSENT return with a duplicate MP leaf. The uniqueness check now precedes both outcomes. Six tests passed and all 12 Python mutants were caught.

The public replay exercises the existing C helper with three nominal inputs and 33 clocks per rate around the independently calculated minimum. Native Linux x64 with undefined, bounds-strict and object-size sanitizers and Linux AArch64 under QEMU agreed on all 102 rows. All four disposable C mutants produced the required failures on both targets. Restoration reproduced the ELF. This adds no new Windows object, WDK link or physical evidence.

| Subject | SHA-256 |
| --- | --- |
| tests.log | 9ae61febe9c270872960b7fd5ab14c230877e3bf9a1596eb3722b4f80f04c697 |
| public.log | be0caa3c4ca23f08885c1b05204b981dfe8c36c1f5358f8983bf48498116fde5 |
| selector.json | 5863462b5c39e4f3b8a8f119eb4745cdb483ccc4a65bbfeb01cd8c499944e242 |
| Synthetic matrix | f65bef79a0b53d8fbe984879bfdc87c6c2060a29daf885e81934c54100fd0e28 |
| Linux AArch64 ELF | dcbfea6b08fa7c225b8b15322f0bb0f042c7ed713d00164f66e89d83d085813e |
