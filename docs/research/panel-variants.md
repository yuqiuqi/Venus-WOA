# V01 and V03 | Three nodes share one Xiaomi panel ID

**A 90 Hz timing exists in two other nodes with the same panel ID as the touch-linked K2.** Neither the ID nor the readable panel name distinguishes the three. Their shared 1440 × 3200 geometry and 1,360,000,000 Hz clock fields also fail to distinguish them. The 90 Hz record cannot be assigned to the installed display.

The [audit](../../platform_checks/variants.py) found the same three matches for the complete eight-byte mi,panel-id value 00004a3200380800 in the Aloha Android tree and all three [stock-derived overlay products](panel-budget.md). All three declare command mode, the same panel-name bytes and no local status. These are configuration properties. They contain no evidence of an actual panel identification transaction.

| Node under the MDP | Timing rates in Hz | Supply list under /soc | Names by entry index |
| --- | --- | --- | --- |
| qcom,mdss_dsi_k2_38_08_0a_dsc_cmd | 60, 120 | dsi_panel_pwr_supply_k2 | vddio, vdd |
| qcom,mdss_dsi_k2_38_08_0a_mp_dsc_cmd | 60, 90, 120 | dsi_panel_pwr_supply_k2 | vddio, vdd |
| qcom,mdss_dsi_k2b_38_08_0a_dsc_cmd | 60, 90, 120 | dsi_panel_pwr_supply_k2b | vddio, vdd, vddd |

Only the first is referenced by the [SPI touch node](panel-selection.md). Its [switch property hashes](refresh.md) differ from the other two at both shared rates. MP and K2B have identical timing-switch hashes at all three rates, including timing@2 at 90 Hz. They reference different supply lists. A switch digest match therefore cannot justify reusing a supply mapping. No 30 Hz timing child appears in these three nodes.

The checker resolves each list independently within each tree. It rejects an inline supply child with the same base name and checks exact entry paths and names. The primary host maps vddio and vdd to pm8350c_l12 and pm8350c_l13 respectively. Its vddd reference resolves to display_panel_vddd. The host declares this reference even when a candidate list omits it. The output gives full provider paths and per-rate digests. It makes no claim about resource ownership, availability through ancestors, electrical behavior or initialization order.

## Source interpretation

Manual review of MiCode's pinned Venus kernel used the following files under techpack/display/msm, each GPL-2.0-only. The [third-party boundaries](../../THIRD_PARTY.md) apply. The checker and fixtures are original. No firmware, command data or electrical settings are included.

* [mi_disp/mi_disp_parser.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/mi_disp/mi_disp_parser.c#L93-L99) (9ba23b8ecb53081ce201c2a35dad04e25b4d2d01) reads the panel ID as a 64-bit property.
* [dsi/dsi_display.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L5848-L5866) (4fe911fb3f5820e084573d958a63515ad7e48a38) uses a node name on the enabled boot-selection path and otherwise a default phandle. It [passes the platform device](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L4119-L4124) to the panel constructor.
* [dsi/dsi_panel.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L3498-L3508) (068bdddf0eed2a446cf18717db695a37f1a9159f) stores that parent and reads the separate panel name. [Power parsing](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L2163-L2181) distinguishes primary and secondary, with an external bridge exception. [Regulator lookup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_panel.c#L76-L88) uses the parent and supply names.
* [dsi/dsi_pwr.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_pwr.c#L246-L285) (7b3f9e2c8541e155836f6f912be156720c0c83df) tries a child before a phandle and counts available entries. The [supply parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_pwr.c#L19-L37) reads their names.
* Separately, [drivers/regulator/core.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/regulator/core.c#L412-L428) (8836b5fdc41553f4076a66e33f7dfbfb8cdba5f4, GPL-2.0-or-later) checks the direct supply property before a child fallback. We verify only the direct host declarations here.

## Reproduce

Use Python 3.12.16 on the trusted Linux checkout. The first command needs no external data. The second requires the [same pinned private inputs](refresh.md#reproduce) and runs the earlier selection and refresh checks first.

```sh
python3 -B -m unittest platform_checks.check_variants > tests.log
python3 -B -m platform_checks.variants "$SAMPLES" "$MERGED" > variants.json
sha256sum tests.log variants.json
```

The [tests](../../platform_checks/check_variants.py) initially failed to import the missing module. All five tests passed after implementation. They include 64 deterministic phandle and order permutations, partial IDs, unexpected candidates, swapped providers, inline overrides, missing nodes, extra timings and mismatched switch records. All 11 disposable mutants failed the intended assertions. Restoration reproduced the baseline. SHA-256 for tests.log is b6f8d0d2f8899d7392255dec4c29c52ca3f8ccce44fcd0794c8b43ff7b0318e6 and for variants.json is eb3065d0ef607fb448f1a0822ace917037a5e33f0beef4f8147de97c3d0e690e.

This is a static Python check. Require a version-specific, authorized handoff identifying the actual selected node, panel revision and effective provider graph, including any firmware overrides. Windows mode enumeration, switching and physical acceptance remain untested.
