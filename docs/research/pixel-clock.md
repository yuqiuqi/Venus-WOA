# V03 and V07 | Two pixel clock calculations on K2

**A 30-bit host declaration can coexist with a 24-bit divisor in the controller calculation.** Comparing the panel mode clock with the controller clock as though they were the same field would reject the source model even after converting units. Neither value proves output precision, display quality or a running mode.

The [passive checker](../../integration/pclk.c) compares synthetic observations for the [three K2 candidates](panel-variants.md) on the Aloha Android reference and all three stock OS2.0.6.0.UKBCNXM overlay 27 products. The private replay checks eight tuples in each tree. Profile numbers are local labels. Only profiles 2 and 3 have a 90 Hz child. A 60 or 120 Hz match cannot distinguish the panels.

| Profile | Refresh Hz | Estimated transfer µs | Reconstructed lane rate Hz | Panel mode kHz | Controller calculation Hz |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 K2, 2 MP, 3 K2B | 60 | 6842 | 1360015752 | 181335 | 226666666 |
| 2 MP, 3 K2B | 90 | 6842 | 1360056554 | 181340 | 226666666 |
| 1 K2, 2 MP, 3 K2B | 120 | 6842 | 1360015752 | 181335 | 226666666 |

## Source and independent arithmetic

MiCode/Xiaomi_Kernel_OpenSource at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69, GPL-2.0-only. Only factual observations and original comparisons are distributed. The model assumes successful parsing, unchanged fields, four D-PHY lanes, command mode, no split link, no dynamic clock and ordinary host update. It compares intermediate calculations before later scaling. No source execution or register access.

* [dsi_panel.c 906–955](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L906-L955) (068bdddf0eed2a446cf18717db695a37f1a9159f) preserves 30 in the numeric bpp field and takes the default RGB888 format. [dsi_defs.h 524–538](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_defs.h#L524-L538) (e71ca8fdd62e92b3fb7644e878f1f0a826599ea8) separates these fields. DSC declares 10 bits per component and 8 compressed bits per pixel.
* [dsi_panel.c 3908–4017](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L3908-L4017) and [dsi_display.c 6800–6848](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L6800-L6848) (4fe911fb3f5820e084573d958a63515ad7e48a38) give the panel path. Use the [full-frame estimate](panel-budget.md). Multiply the per-lane minimum by the whole microseconds per frame, divide by the truncated transfer duration and discard the remainder. Multiply that reconstructed lane rate by four, divide by 30 and truncate to whole kHz. The small excess over the declared rate comes from integer arithmetic.
* [dsi_panel.c 790–799](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L790-L799) stores the clock in private mode data. Without dynamic clocks, [dsi_panel.c 4160–4185](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L4160-L4185) takes that value as the override. See [dsi_display.c 5014–5106](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L5014-L5106) and [dsi_ctrl.c 3226–3236](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_ctrl.c#L3226-L3236) (8caa7fc78bfe61662b45a16abbc3be9694671486) for the conditional host update. [dsi_ctrl.c 913–1028](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_ctrl.c#L913-L1028) maps RGB888 to 24. The nonzero override takes precedence over transfer reconstruction. Integer division of 1360000000 × 4 by 24 yields the controller column.
* Seamless, VRR and dynamic flags can skip this controller calculation. A [cached clock](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L7220) can change the input. The values are unsuitable as Windows settings or measured clocks. Actual panel choice, mapping to Windows display timing, precision and physical acceptance remain open.

## Replay

Run `python3 -B -m integration.pclk > public.log` with Python 3.12.16, GCC 14.2.0, Clang and LLVM 19.1.7, LLD and QEMU user 10.0.13. Run `python3 -B -m integration.pclk --trees SAMPLES MERGED > private.log` with the pinned inputs from the panel audit. The private calculation uses Python and compares against frozen tuples. The independent C path uses [venus_panel_us](../../tools/panel.c) with the same frozen test expectations. The fixture includes valid rows, single-bit changes, adjacent values, wrong units and seeded mixtures. All 2000 rows plus pointer and length checks passed on sanitized Linux x64 and Linux ARM64 under QEMU. Thirteen disposable mutants were killed on both, zero survived. Original bytes and the rebuilt guest digest were checked.

The test initially stopped at the absent C source. A first override mutant left an unused local and stopped before the runtime check. Moving that mutation to the initializer tested the same wrong rate on both targets. The first COFF symbol check expected only the function. LLVM also emitted two read-only constants. The corrected check pins all three definitions and all three unresolved references, venus_panel_us, __security_cookie and __security_check_cookie. Review caught a garbled restoration diagnostic. Injecting a mismatched final guest digest confirmed the corrected failure message. No protection changes, WDK link, Windows execution, SM8350 simulation or hardware test.

| Input or result | SHA-256 |
| --- | --- |
| integration/pclk.c | 577491793ade2b6b382fe6cc6160258ccc6ab8800e87156c81e98d0e951d6b41 |
| integration/pclk.h | 53e3818809e64771826f0aade990d23a31188f46a9beb2f5dda81a4b639fe390 |
| integration/pclk.py | b7b3c322d9b09cfba4a06b050ca3f55ac2eba0ceee7e171e62c8bbfd5373742e |
| integration/test_pclk.c | 01739171d6ee3e42cec24bd94744d7e3075b99bb52775b9e46d58c864f75f622 |
| tools/panel.c | 1ef29ff01595ffec79bc98a497ad9c701fbcd148e52ba3e32f7b45f3b34b5542 |
| Fixture | 86fee1ef94b043c113d9b20ae776b734a431a447f372075e3863ceda289ac804 |
| Linux ARM64 ELF | 296004d81e4245ff701c84ea7228e4360955e902b3ffcd5089fd746149aeb2c1 |
| Windows ARM64 freestanding COFF | 46d14035321df8d4933c77a6a5fc72a302b501a184d75bde23424bcaf5a2d208 |
| public.log | e9e5e078f6b14e86a7672337361857de00be6db292f87182a256f9c290e57c39 |
| private.log | df8625b70a401b49cb441f87855bf71c78217d291c159e57a51aac19dec56e1b |
