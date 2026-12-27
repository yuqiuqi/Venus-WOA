# R01 and R03 | CS35L41 endpoint identity

The receiver-labelled amplifier and the [USB-C analog switch](accessory.md) each use address 0x42 on separate buses. The reference ACPI switch descriptor cannot establish a Windows amplifier binding.

## Board and reference paths

The [four pinned trees](video.md) declare two CS35L41 children of the GENI controller at 0x00A80000. Its range spans 0x4000 bytes and its GIC SPI tuple is (0, 353, 4). Both GPIO and interrupt references on each child resolve to the Lahaina pin controller. These cells are compared as data only.

| Address | Reset line, flags | Interrupt line, flags | DT label | Status property |
| --- | --- | --- | --- | --- |
| 0x40 | 15, 0 | 44, 8 | Right-channel marker | ok |
| 0x42 | 42, 0 | 116, 8 | RCV prefix | Absent |

The switch controller at 0x00A94000 has SPI 358. The generic SM8350 source labels the two controllers i2c8 and i2c13 respectively, with matching ranges and SPI values. Its compatible spelling differs from the vendor tree. In the [reference DSDT](ufs-storage.md) the three QCOM1A10 declarations checked are I2C5, IC14 and IC18. Their bases are 0x00990000, 0x00A94000 and 0x00884000. Only the second matches either bus here. CFSA (FSA04480) requests 0x42 through IC14. This finding is limited to those declarations and the disassembled I2cSerialBusV2 template. No AML ran.

## Machine source trace

The [earlier audio inventory](audio-radio.md) excludes these devices from the nine direct codec handles. The machine driver also has named backend links.

1. MiCode lahaina.c lines 7489–7494 and 7561–7569 select the codec path for qcom,lahaina-asoc-snd. Lines 6507–6517 include tertiary TDM playback link 0. [Lines 6518–6531](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/lahaina.c#L6518-L6531) include link 1 only when `CONFIG_SND_SOC_TFA9874` is undefined. Lines 7556 and 7608–7619 condition replacement on a nonzero qcom,msm-is-mars property. This property is absent from the sampled sound nodes. Its absence does not establish the build configuration or the presence of link 1.
2. In msm_dailink.h both ordinary link definitions name both cs35l41.1-0040 and cs35l41.1-0042. The alternate definitions also contain both names. The amplifier source names them SPK and RCV, respectively. This establishes naming expectations only. It does not assign one playback link per speaker.
3. The I²C endpoint driver names itself cs35l41. The amplifier source lines 2080–2103 and 2593–2594 declare a single DAI with ID zero and register the component. The legacy ASoC naming path (lines 2505–2543, 2602–2608, 2652 and 2718) can derive the component and DAI names from the driver and bus-address string. I²C core lines 679–697 describe the default client naming path.
4. The vendor GENI driver matches qcom,i2c-geni and uses i2c_add_adapter. The core can allocate an adapter number dynamically when there is no I²C alias. None of these four trees declares such an alias. Neither a generic DTS label nor an ACPI UID proves Linux adapter 1. Runtime registration, channel wiring, Windows bus and audio graph ownership, telephony routing and authorized protection and calibration data remain missing.

These sources were read manually for interface facts. No upstream code, calibration, firmware or binary is included.

| Source | License | Git blob |
| --- | --- | --- |
| [Machine](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/lahaina.c#L7489-L7494) | GPL-2.0-only | `e9e60172d10e0ab98d1fb1b8311b670d38d8bd15` |
| [Amplifier](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/cs35l41/cs35l41.c#L1342-L1361) | GPL v2 header | `458315d9323a2d7eb67e1adf42f219098674a8cf` |
| [I²C endpoint](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/cs35l41/cs35l41-i2c.c#L121-L130) | GPL v2 header | `ed20a4dfde6f5c66f5d2625ed8b1bb45e8c8a6db` |
| [DAI links](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/msm_dailink.h#L452-L474) | GPL-2.0-only | `213a48138ba78b1bdaf2a11ec0fe6ac597bac353` |
| [GENI adapter](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/i2c/busses/i2c-msm-geni.c#L1335-L1339) | GPL-2.0-only | `ad91cbc45e3eb69e4e2866a5643b89669c275cfd` |
| [I²C core](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/i2c/i2c-core-base.c#L1446-L1465) | GPL-2.0-or-later | `cc193f2ba5d3794258df0e5d54693449b58d12b5` |
| [ASoC core](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/sound/soc/soc-core.c#L2505-L2543) | GPL-2.0+ | `8f639f0a92006f2ad262f94bdc0df49dedd22839` |
| [SM8350 tree](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L1273-L1284) | BSD-3-Clause | `fc4ce9d4977e811c993291a3b5c8ed477b69c75e` |

## Offline test contract

The [comparator](../../platform_checks/amps/amps.c) takes a readable synthetic 96-byte buffer and a separately resolved TLMM handle. Each 48-byte record concatenates big-endian cells for bus reg (2), bus interrupts (3), child address (1), reset-gpios (3), interrupt-parent (1) and child interrupts (2). The caller verifies compatible strings, parent identities and cell counts. Both records must match distinct endpoints. The return is the zero-based index of the 0x40 record, or -1 on rejection. No configuration, I²C transfer or reset is performed.

Run `python3 -B -m platform_checks.amps.replay` in the [pinned environment](aggregate.md). Add `--private SAMPLES MERGED SOURCE` as in the [IPCC replay](ipcc.md) for the separate Python comparison. It rejects 18 altered inputs per tree, five DSDT changes and four generic DTS changes, 81 total.

After an initial missing-helper compile failure the [matrix](../../platform_checks/amps/matrix.c) exercised both orders, duplicate records, crossed GPIO pairs, switch bus substitution, length and provider boundaries and 1,536 single-bit changes. Linux x64 GCC with sanitizers and QEMU AArch64 user mode each caught 22 mutations and passed after restoration. The freestanding ARM64 COFF has one external definition and no undefined symbols. No WDK, Windows execution or physical gate advanced.

| Artifact | SHA-256 |
| --- | --- |
| amps.c | `dd649fa54ec028a2dad4f1110251602ee15c15feba8c4566c5db08044db6471a` |
| Linux ARM64 ELF | `71c326c636a4eee447d2760f19832372d59094e7698f084c1ffb02ad78a17443` |
| Windows-target ARM64 COFF | `35040f19ebb8aaeb56caf7348649ed3ff59b3c381bddd002b0a64190f767311b` |
| Public stdout | `8d47e56bcac6ee42d945c8a2d2dd6a61afe63366d258b1a23104926e70229805` |
| Private stdout | `d59413609cbce01483e74409701363e100150b2f2c2dcca7e291c78d01237e2a` |
