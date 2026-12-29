# P06, P07 and V06 | GPU thermal readings and cooling policy

A single reported GPU temperature cannot establish that both sensor reads succeeded. In the [MiCode KGSL reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/gpu/msm/kgsl_pwrctrl.c#L1007-L1039), failed lookups and failed reads are skipped. The maximum starts at zero. Two failures, two negative readings and two zero readings can therefore all report zero. Even a positive peak can hide a failed channel. This source observation does not establish which kernel was installed.

## The overlay changes the passive trip

Across all three [pinned stock pairs](dbi.md), the GPU lists gpuss-0-usr and gpuss-1-usr in that order. The two user_space zones and their step_wise counterparts use channels 1 and 2 respectively on the same TSENS provider at c223000. Four zone names describe two sensor inputs. Each step map names its own trip and the KGSL cooling device at 3d00000. Both cooling bound cells are 0xffffffff.

| Passive trip property | Base | With Venus overlay 27 |
| --- | ---: | ---: |
| Both step active-config0 nodes | 78000 | 73000 |
| Both user active-config0 nodes | 125000 | 125000 |
| Both user reset-mon-cfg nodes | 115000 | 115000 |

Values are raw Android declarations in millidegrees Celsius. Fragment 122 targets thermal_zones and carries both replacement step values. Even reset-mon-cfg has type passive. Its name proves no reset capability. Never apply these numbers as Windows policy.

The [Android R GPU list](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina-gpu.dtsi#L54) and [step maps](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina-thermal.dtsi#L1226-L1268) provide structural context. The [Venus config fragment](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/venus_QGKI.config#L122-L145) requests QTI thermal support. [QTI registration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/of-thermal.c#L899-L979) can retain multiple matching zones. Neither a config fragment nor public searches for gpuss-0-step, Venus KGSL and Chinese Mi 11 GPU read failures establish active bindings. Kernel sources carry GPL-2.0 terms. DTS redistribution rights were not established. Only original tests and observations are included.

## Detached comparison

[venus_gpu_coverage](../../validation/gpu_temp/coverage.c) consumes a synthetic record of signed 32-bit readings, a separately supplied success mask and the reported scalar. Bits 0 and 1 correspond to the two user zones in list order. Missing readings are ignored. The result is -1 for an invalid mask or contradictory report, otherwise the same mask. Zero means neither read succeeded. Three means both were reported successful and the scalar agrees. No result verifies timestamps, units, calibration, sensor identity or safe operation. Without independent status evidence the caller cannot construct this record from the scalar alone.

Run from the root with the [offline tools](xm-thermal.md). The private option also needs trusted fdtoverlay 1.7.2 and the two [hash-pinned files](../M0-offline-evidence.md) dtb.img and dtbo.img in a trusted directory.

    python3 -B -m validation.gpu_temp.replay
    python3 -B -m validation.gpu_temp.replay --stock PRIVATE_DIRECTORY

The [replay](../../validation/gpu_temp/replay.py) compares 2,401 combinations against a Python list maximum including zero. GCC with sanitizers and QEMU AArch64 Linux each rejected seven disposable mutants and passed the restored baseline. Initial test linkage failed at the missing helper before implementation. The private path verifies all three merged hashes and rejects duplicated zone names, a repeated channel, governor substitution, a crossed cooling trip and the original base value in a merged step. No physical operations or thermal controls exist in the comparison.

| Reproducible output | SHA-256 |
| --- | --- |
| Generated C cases | 8cdd69c098bdc4eb79c76edad23f1eca3117157781faad391295b148ee575936 |
| Linux ARM64 test ELF | 1b332234cac966c3399d3b14d46b89e074b74e51b5639bca023946d94b56b7f0 |
| Freestanding Windows ARM64 COFF | 756e0c9b2d94296665102bc8f5f26243bdf0afe31c62d24fb54d03f1ee399b8e |

The [cooling graph](cooling-graph.md) omits policy values. Require a build-specific installed [ACPI target](thermal-targets.md), event route, sample validity contract and identified throttling owner before connecting any reading to [graphics](adreno.md). No WDK driver link, Windows runtime or board validation was attempted.
