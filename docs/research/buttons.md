# A11 | Power and volume button associations

**Binding remains blocked.** The shared Venus/Haydn reference DSDT and four Android device trees agree on the three logical button names. They describe different providers and wake policies. Keep A11 at its existing [acceptance gates](../offline-ledger.tsv). Do not infer Windows input events, GPIO ownership, physical polarity, reset safety or wake behavior.

## Selected declarations

The reference BTNS device identifies ACPI0011. Its _DSD collection has UID 1, usage page 1 and usage 13. Button records reference _CRS resource indices. PM01 identifies QCOM1A2D, UID 1, with a PMIC dependency. Each selected GpioInt is edge-triggered, active on both edges, and has a zero debounce field.

| Role | HID page and usage | Resource index | PM01 pin | ACPI wake flag | Android evidence |
| --- | --- | --- | --- | --- | --- |
| Power | 0x01 / 0x81 | 0 | 7 | Yes | PMK8350 PON type 0, key 116, kpdpwr tuple (0, 19, 7, 3) |
| Volume up | 0x0C / 0xE9 | 1 | 198 | No | PM8350 GPIO specifier 6, flags 1, key 115, gpio-key,wakeup present |
| Volume down | 0x0C / 0xEA | 2 | 6 | No | PMK8350 PON type 1, key 114, resin tuple (0, 19, 6, 3) |

PM01 pin 6 and PM8350 physical GPIO 6 belong to different descriptions. The [SPMI binding](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/Documentation/devicetree/bindings/spmi/qcom,spmi-pmic-arb.txt#L40-L44) identifies the third cell as a peripheral interrupt. Matching numbers do not establish PM01 translation. The [PM8350 provider](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-spmi-gpio.c#L1156) [subtracts a physical offset](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-spmi-gpio.c#L750-L763) of [one](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-spmi-gpio.c#L106) for its Linux GPIO index.

A first comparison assuming a common 15 ms volume-up debounce failed on the first stock-derived tree. The Aloha Android DTB declares **15 ms**. All three stock-derived trees declare **32 ms**. A [separate Linux ACPI consumer](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/soc_button_array.c#L90-L118) sets 50 ms. None establishes a Windows setting. The ACPI volume-up resource also lacks the explicit wake marking seen in the DT.

## Evidence and limits

Use the [pinned DSDT and Android DTB](ufs-storage.md), the three OS2.0.6.0.UKBCNXM overlay 27 outputs in [boot.py](../../tools/boot.py) and iASL 20250404. The private gate checks selected markers in disassembled text and the referenced DT declarations. It never evaluates AML. It cannot identify the installed namespace or shipping kernel configuration. The Linux interpretation is an independent reference for the [descriptor fields and usage mapping](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/soc_button_array.c#L156-L221), [collection](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/soc_button_array.c#L227-L302), [PON selectors](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/dt-bindings/input/qcom,qpnp-power-on.h#L10-L11), [PON input parsing](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/qpnp-power-on.c#L1734-L1791), [GPIO wake and debounce properties](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/keyboard/gpio_keys.c#L735-L752) and [key codes](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/uapi/linux/input-event-codes.h#L189-L191).

MiCode revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 identifies the cited drivers and PON header as GPL-2.0-only, and the input codes as GPL-2.0 WITH Linux-syscall-note. Binding text was consulted for field meanings only. The original implementation and synthetic fixtures include no third-party source, firmware, AML or device data files.

## Reproduce

From a trusted LF checkout use the [offline environment](../reverse-review.md) and [cross tools](arm64-layout.md). Only the last command needs the private inputs.

```sh
set -eu
python3 -B -m tools.buttons
python3 -B -m tools.buttons --private "$SAMPLES" "$MERGED"
```

The [C helper](../../tools/buttons.c) consumes 26 normalized unsigned integers from an already scoped collection, three controls and three PM01 pin/wake pairs. It requires one occurrence of each role and index and distinct pins. It rejects malformed inputs with -1. For structurally valid inputs, bits 0, 1 and 2 report differences in the power, volume-up and volume-down associations respectively. Zero indicates agreement with this reference only. UUID, provider, resource type, pull configuration and package boundaries remain caller responsibilities.

The [Python oracle](../../tools/buttons.py) joins rows by usage and resource index. The test matrix covers all 1,728 combinations of record order, index assignment, pin order and wake bits plus boundary, duplicate and single-bit faults for 3,583 rows including repeats. Both native Linux x64 under GCC sanitizers and Linux AArch64 under QEMU user mode exercise the same rows and reject 13 deliberate mutants. The private gate adds five disassembly changes and six DT faults per input, including swapped debounce values. An early generator put duplicate-pin cases in the oracle and failed before compilation. They now run only in fixture generation.

The checker pins the generated corpus, restored ELF and freestanding ARM64 COFF and checks the external symbol. No WDK linking or Windows execution was attempted. Require installed BTNS and PM01 resources, authorized provider translation, verified key event and debounce semantics, and separate safe wake and reset acceptance before considering an input binding.
