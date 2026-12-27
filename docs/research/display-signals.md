# V01 and A06 | Reset, tearing effect and panel error signals

**Changing the candidate from K2 to K2 MP cannot explain the reset number discrepancy.** All three [K2 nodes](panel-variants.md) and the default simulator reference TLMM 24 in the Android Venus DTB and the three stock-derived overlay products. The [MP selector evidence](primary-selector.md) changes the refresh candidates but leaves this reset declaration unchanged.

| Source | Signal | Observed declaration |
| --- | --- | --- |
| Each K2 candidate and simulator | Primary reset | TLMM 24, final cell 0 |
| Primary host and each K2 candidate | Tearing effect (TE) | TLMM 82, final cell 0. Host TE source 0 |
| Each K2 candidate | Xiaomi panel error interrupt | TLMM 75, final cell 0x2001 |
| Goodix fingerprint node, local status ok | IRQ | TLMM 38, final cell 0 |
| Shared DSDT GPU0 | Positional DSI_PANEL_RESET pairing | GIO0 38, exclusive I/O |
| Shared DSDT CFSA | USB-C switch I/O | GIO0 38, shared with a vendor byte |

Both primary pin states, panel_active and panel_suspend, point to separate DSI and TE groups. In each state the DSI mux names GPIO 24, 74 and 75 with function gpio. The TE mux names GPIO 82 with function mdp_vsync. Their respective config lists agree with the mux lists. Group membership does not assign a K2 function to 74. This comparison does not test drive strength, bias, state transitions or actual requests.

The [checker](../../platform_checks/signals.py) reuses the [variant inputs](panel-variants.md#reproduce) and the [raw and disassembled DSDT checks](pair.md). It checks each tree's own TLMM handle, cell count, entire selected three-cell references, state order, group targets and pin lists. The [GPU0 label association](video.md) remains positional. Directly treating GIO0 38 as TLMM 38 would point at a number already declared for Goodix in these trees. The [GPIO numbering gap](gpio-domain.md) prevents concluding either a physical collision or a safe translation. No reset or IRQ assignment is proposed.

## Why the flag fields must stay separate

These manual source observations use Xiaomi's pinned Venus kernel. Display files under techpack/display/msm carry GPL-2.0-only notices. The repository includes original comparisons and synthetic tests under the [project rights policy](../../THIRD_PARTY.md).

* [dsi/dsi_panel.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L2268-L2290) (068bdddf0eed2a446cf18717db695a37f1a9159f) distinguishes the primary reset property from the secondary one. It looks up [active and suspend states](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L467-L486) on the parent and calls the [Xiaomi GPIO parser before the generic error check](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L3362-L3384).
* [dsi/dsi_display.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L665-L699) (4fe911fb3f5820e084573d958a63515ad7e48a38) reads TE GPIO from the host device node. The source number can instead come from parsed firmware. [TE registration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L492-L534) skips trusted VM operation, checks the GPIO and requests a falling edge with ONESHOT after GPIO-to-IRQ conversion. The zero final cell alone cannot predict that request.
* [mi_disp/mi_disp_parser.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_disp_parser.c#L22-L43) (9ba23b8ecb53081ce201c2a35dad04e25b4d2d01) obtains the error GPIO with flags, stores an IRQ conversion and requests the line. [sde/sde_connector.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde/sde_connector.c#L2594-L2614) (670939553aad48e93c17e76c86bc04d5c20c815c) passes that flags field to a threaded IRQ request for a DSI connector with positive GPIO number. The success branch initially disables that IRQ. Actual registration and enablement are unknown.
* [drivers/gpio/gpiolib-of.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/gpio/gpiolib-of.c#L670-L695) (3ece59185d372b7d6b67e23ecfd3f425b9a1bde2, GPL-2.0+) copies the second argument in the simple translator. The [lookup path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/gpio/gpiolib-of.c#L269-L300) also applies quirks. If the observed 0x2001 reaches the IRQ API unchanged, [include/linux/interrupt.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/interrupt.h#L29-L73) (2ccad949658b86265730c12d4df28f933983c800, GPL-2.0) decomposes it into rising edge plus ONESHOT. Bit 0 in [include/linux/of_gpio.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/of_gpio.h#L24-L34) (16967390a3fe3b12c00c1a80f1fb088089b3838e, GPL-2.0+) denotes active low in the GPIO flag namespace. Neither interpretation establishes a Windows interrupt mode or measured electrical polarity.

A binding still requires installed tables, the controller's line translation and resource ownership, the effective panel and pin states, separate TE and error interrupt routing, and validated suspend and resume behavior.

## Reproduction

Use Python 3.12.16 and iASL 20250404 on the [trusted Linux setup](platform-profile.md). Only the second command requires the pinned Android DTB and DSDT in SAMPLES and three overlay products in MERGED. iASL disassembles a temporary copy. No AML method runs.

```sh
python3 -B -m unittest platform_checks.check_signals > tests.log
python3 -B -m platform_checks.signals "$SAMPLES" "$MERGED" > signals.json
sha256sum tests.log signals.json
```

The [tests](../../platform_checks/check_signals.py) first failed to import the missing checker. The initial mutation run exposed a missing test import, which was fixed before counting results. All four tests passed, including 64 deterministic handle and order permutations. Negative cases change controller references, specifier widths, pin numbers, flags, state membership and mux or config lists. All ten disposable mutants failed the intended assertions and restoration reproduced the baseline.

| Subject | SHA-256 |
| --- | --- |
| tests.log | a6b58d819c56bfe1ebb39ddc616559f7de446ea0119a9750d2332b2ae532a445 |
| signals.json | ac30c8da5080d9d4aada3cf15a8a3cb412253e8352717ee3d60f9ea3e452a184 |

This static audit adds no target binary. No panel operation, driver runtime or physical acceptance was tested.
