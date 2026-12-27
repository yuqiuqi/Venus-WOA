# V01 and V03 | What the upstream display evidence establishes

The [Venus DSI audit](dsi-route.md) identified a 0x800-byte PHY window. **Two Linux SM8350 revisions describe only 0x6fc bytes in three named pieces inside that window.** They leave 260 bytes outside those pieces. Neither the gaps nor the covered bytes establish Windows ownership. Keep panel selection and driver binding open.

## Reproduced comparison

The [checker](../../platform_checks/dsi/upstream.py) verifies Git blob identities before extracting fixed source lines. It compares the generic controller with the Venus anchor, requires local interrupt 4 under MDSS and parent SPI 83, checks the disabled subsystem declaration and matches the three PHY intervals below. These are generic SoC declarations before board overrides. Both revisions share source ancestry. This tests consistency across revisions.

| Upstream range | Start | Length | Venus relationship |
| --- | --- | --- | --- |
| dsi_phy | 0x0ae94400 | 0x200 | Same start, shorter extent |
| dsi_phy_lane | 0x0ae94600 | 0x280 | Inside the Venus PHY range |
| Uncovered by these three | 0x0ae94880 | 0x80 | No inference about use |
| dsi_pll | 0x0ae94900 | 0x27c | Same extent as pll_base |
| Uncovered by these three | 0x0ae94b7c | 0x84 | Ends just before 0x0ae94c00 |

The controller is 0x400 bytes at 0x0ae94000. Linux lists one local interrupt word. Xiaomi's inspected trees have two words under a one-cell parent. The shared first value cannot explain the second entry. The [later Qualcomm Makefile](https://github.com/torvalds/linux/blob/a79543c10b2022bbe6bc557a4c2f945f3b959e9e/arch/arm64/boot/dts/qcom/Makefile) (GPL-2.0, blob 61659615615ea764d10ce2682d58c810a9cda087) lists SM8350 builds including HDK and MTP. I found no sm8350-xiaomi-venus target there. No other board configuration is used.

[Microsoft's WDF resource documentation](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/wdf/raw-and-translated-resources.md) (blob 74c06b2eae84cc1c93dd9c67d06d9b80b04d2062, [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE)) distinguishes bus-relative and translated resource lists at EvtDevicePrepareHardware. This is a framework example only. For a display binding require the actual WDDM miniport resource contract, installed assignments, firmware handoff, interrupt ownership and matching Windows build. A DT slot is no Windows resource index.

## Evidence outside the arithmetic

- [Xiaomi's Mi 11 specifications](https://www.mi.com/mi11/specs) list 3200 × 1440 and up to 120 Hz. This live manufacturer page cannot resolve the [simulator default and K2 conflict](panel-selection.md).
- [Project Aloha](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/README.md) lists xiaomi-venus with DSDT support. See the [source trace and license boundaries](boot-trace.md). Shared Venus/Haydn table identity limits attribution. [Renegade's EDK2 README](https://github.com/edk2-porting/edk2-msm/blob/e1952621f419f8db60ed28271264e1b5184c571d/README.md) describes optional Windows boot on certain SoCs and BSD two-clause code with a GPLv2 driver exception. Neither general boot capability nor the presence of a DSDT proves Venus display acceleration.
- The [historical Venus report](https://github.com/woa-venus/Xiaomi11-Guides/blob/3e37deed3ab18324833160c7c90baab221059110/Status.md) (blob 29dcaa503c5cbfee38e51c3f324e84b0ddb3af0f) marks buttons, UFS and battery positively and GPU, brightness and touch negatively. It mentions slow charging while marking charging unsupported. The positive USB summary conflicts with [the detailed rows](https://github.com/woa-venus/Xiaomi11-Guides/blob/3e37deed3ab18324833160c7c90baab221059110/Status.md#L75-L76), which mark default USB function mode unsupported and host mode partial. The [same revision's warning](https://github.com/woa-venus/Xiaomi11-Guides/blob/3e37deed3ab18324833160c7c90baab221059110/en/3-install.md) (blob 6523bdf3470d1361ef522bff039463d38db9a105) cautions against 24H2. No matching runtime receipt was established. Reuse rights were not verified. Treat the guide as historical testimony only.

### Public demonstration leads

Search metadata and indexed descriptions only. No footage or timestamp was independently observed. Direct web access to the first and third video pages was unavailable. No verified exact-board Windows demonstration resulted from this search.

| Channel and publication | Evidence limit |
| --- | --- |
| [Rozetked, 2023-03-26](https://www.youtube.com/watch?v=ZSkFX5tpZXg) | The description's 6:37 chapter names OnePlus 6T. Different device. |
| [Notro, 2025-03-02](https://www.youtube.com/watch?v=Q2XXkxAKZP4) | The description identifies Xiaomi Mi 9T Pro. Different device. |
| [XIAOME TECHNOLOGY, 2021-01-14](https://www.youtube.com/watch?v=-DboenjW180) | The Mi 11 review describes MIUI 12 on Android 11. Different OS. |

Only original analysis and tests are distributed. No media, upstream code or guide steps are included. The reports and videos supply no acceptance credit.

## Reproduction

Use Python 3.12.16 on a trusted Linux checkout. For the second command place each unmodified BSD-3-Clause sm8350.dtsi text in a separate private directory.

- OLD uses [Linux v6.18](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L2770), blob fc4ce9d4977e811c993291a3b5c8ed477b69c75e. Lines 2770–2776, 2950–2956 and 3030–3037.
- NEW uses [the later revision](https://github.com/torvalds/linux/blob/a79543c10b2022bbe6bc557a4c2f945f3b959e9e/arch/arm64/boot/dts/qcom/sm8350.dtsi#L3325), blob a4ef0cd7f66417865a4f16e76534d7e5d230a701. Add 555 to each endpoint.

```sh
set -eu
python3 -B -m unittest platform_checks.dsi.check_upstream > tests.log
python3 -B -m platform_checks.dsi.upstream "$OLD" "$NEW" > private.log
sha256sum tests.log private.log
```

The [tests](../../platform_checks/dsi/check_upstream.py) first failed on the absent module. Four tests passed with 510 small interval partitions, 192 single-bit changes and nine killed mutants. The private comparison rejected two altered source files and found identical selected text. It uses the frozen Venus constants from the preceding audit. Rerun that audit separately for the underlying board samples. No ARM execution, driver build or device test occurred here.

| Subject | SHA-256 |
| --- | --- |
| Selected text | b7b5254777e396b1436cf7f886031d73cf605f0dc11af2bf7a72640ca0c3d0ce |
| tests.log | c99516e9772710c898a8f470415797a242d8e795a1c13bd381a9ce4690f7a29f |
| private.log | 72962fead88c95a4bf81653a1ca80cd8da9182670e570c62707de69c5371cc48 |
