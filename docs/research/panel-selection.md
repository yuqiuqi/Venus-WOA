# V01 and V03 | Two incompatible display references

**Do not select a Windows display mode from the primary default or from touch alone.** In all four pinned trees the primary default points to a simulator. It differs from the [K2 panel linked by touch](touch-panel.md) even at 60 Hz. The [firmware framebuffer dimensions](display-reservation.md) match K2, but geometry cannot identify an installed panel.

| Reference | Node under the MDP | Mode | Width × height | Timing by name |
| --- | --- | --- | --- | --- |
| Primary display, qcom,dsi-default-panel | qcom,mdss_dsi_prim_sim_video | Video | 1080 × 1920 | timing@0 at 60 Hz |
| SPI touchscreen, panel | qcom,mdss_dsi_k2_38_08_0a_dsc_cmd | Command | 1440 × 3200 | timing@0 at 120 Hz and timing@1 at 60 Hz |

The [static comparison](../../platform_checks/selection.py) follows the primary display's qcom,mdp, its default and the touch reference through each tree's own phandle index. It checks exact paths, primary identity, absence of local status on the host and both panels, panel types and direct timing children. It rejects repeated panel leaf names after stripping unit addresses, a conservative case-sensitive fixture rule. It keeps [K2 timing traversal order](panel-budget.md) separate. Only the private run also checks the bus, touch resources and detailed K2 timing profile. Successful replay means the conflict was reproduced. The installed panel remains UNKNOWN.

## Why selection remains open

Manual review of MiCode Xiaomi_Kernel_OpenSource, Venus revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69, techpack/display/msm/dsi/dsi_display.c, Git blob `4fe911fb3f5820e084573d958a63515ad7e48a38`, GPL-2.0-only, found three relevant decisions.

- [Registration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L8516-L8525) calls the [boot selection parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L2539-L2565) before platform driver registration. The parser takes the prefix preceding a colon in a bounded copy and sets a selection flag. The flag alone cannot establish a valid name.
- In the [probe path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L5825-L5869) an enabled boot selection uses a name lookup. An unsuccessful lookup issues a warning with no immediate retry via the default in this branch. The other branch follows the default phandle. This comparison does not emulate kernel name lookup.
- The [following code](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_display.c#L5873-L5886) can request asynchronous firmware configuration when boot selection is off, the DSI parser is built in or enabled as a module and the trusted VM flag is clear. Neither configuration nor outcome is known for the installed build.

These are possible Android source paths. They establish no installed firmware choice or Windows initialization path. Require an authorized, version-specific panel identity and handoff record, effective selector and parser configuration, selected timing, host and PHY ownership, and a resolution of the [reset discrepancy](video.md) before proposing a binding. No boot parameter, mode change, hardware operation or vendor code is supplied.

## Reproduce

Use a trusted Linux x64 checkout and Python 3.12.16. The first command uses only synthetic fixtures. The second requires the [private sample setup](platform-profile.md) with venus-android.dtb in SAMPLES and m0.dtb through m2.dtb in MERGED. These are the three OS2.0.6.0.UKBCNXM Lahaina overlay 27 products and the Aloha Android reference. Input digests are enforced using [ufs.py](../../tools/ufs.py) and [boot.py](../../tools/boot.py). No vendor material is distributed.

```sh
set -eu
python3 -B -m unittest platform_checks.check_selection > selection.tests
python3 -B -m platform_checks.selection "$SAMPLES" "$MERGED" > selection.json
sha256sum selection.tests selection.json
```

The [tests](../../platform_checks/check_selection.py) first failed on the absent module. A default-identity mutant survived because redirecting to K2 also violated the expected video mode. Separate decoys with matching type and timing now isolate both identity checks. All eleven mutations failed at the intended assertions and the restored original passed. Five tests include 128 seeded phandle and order variations and 288 single-bit timing changes. The private replay rejected five additional field changes per tree. This is a Python data audit. No ARM64 binary, driver, emulator run or hardware acceptance is inferred.

| Subject | SHA-256 |
| --- | --- |
| selection.py | b0cbc0b9cd57dc335bf11fd59d4c49e214012437b486e0a20b041f0f9f1b1806 |
| check_selection.py | 8069ce64345e3d401f204f19b6a4243fd1685bf83d8ae3bf27a1768b3106acb7 |
| selection.tests | 5458e4e5a16e77d2451010b6d71513eb3e2d4b1589ae3a38ff71a8b73588fe38 |
| selection.json | 12a761065f7ed2b8166420f5749f90cbdb404a1a11fced1da87d8d73e020b8c6 |
