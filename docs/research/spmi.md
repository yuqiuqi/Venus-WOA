# A11 and P06 | SPMI controller and PM01 interrupt number

**The shared DSDT and the four board trees agree numerically at interrupt 513.** The DSDT attaches the descriptor to PM01. The Android trees attach the route to the SPMI arbiter. Neither establishes the translation of any individual [button](first.md) or [ADC1](adc-pair.md) pin.

## Controller route

The [reference disassembly](buttons.md) places the level-high shared interrupt 0x201 on PM01 (QCOM1A2D). PM01 depends on PMIC (QCOM1A2B), which depends on SPMI (QCOM1A0B). The [audit](../../platform_checks/spmi/audit.py) checks these pinned device blocks, including the existing PM01 projection, without evaluating AML.

The controller at c440000 in each [board input](video.md) names periph_irq and references the Lahaina PDC with input 1 and flag 4. Its parent is GICv3. The [SM8350 include](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L3222-L3238) gives the same input and level-high trigger. With the [pinned PDC ranges](thermal-routing.md), input 1 selects the first region, which maps input 0 to SPI 480. Adding the offset gives SPI 481. The OF SPI translation then adds 32 to yield 513. This is a hardware number comparison only. Sharing, resource ownership and runtime interrupt delivery remain unverified.

## Memory intervals

SPMI declares one fixed writable window from 0x0C400000 up to but excluding 0x0EC00000. All four trees and the upstream include list five named regions. The audit compares name and tuple order before sorting by address for the containment check.

| Name | Base | Length in bytes |
| --- | --- | --- |
| core | 0x0C440000 | 0x1100 |
| chnls | 0x0C600000 | 0x2000000 |
| obsrvr | 0x0E600000 | 0x100000 |
| intr | 0x0E700000 | 0xA0000 |
| cnfg | 0x0C40A000 | 0x26000 |

The complement of these five ranges within the ACPI window totals 0x638F00 bytes. In ascending order the base and length pairs are (0x0C400000, 0xA000), (0x0C430000, 0x10000), (0x0C441100, 0x1BEF00) and (0x0E7A0000, 0x460000). No availability or access rights follow from gaps. A binding requires the installed tables, authoritative PMIC pin and resource assignments, provider behavior and separate wake and delivery evidence.

## Repeat and falsify

Use the [PDC replay inputs](thermal-routing.md) and trusted Linux environment with iASL 20250404. Put the two Linux driver source texts below in DRIVERS. All Linux references use revision 7d0a66e4bb9081d75c82ec4957c50034cb0ea449. The include is BSD-3-Clause, blob fc4ce9d4977e811c993291a3b5c8ed477b69c75e. The two driver references are GPL-2.0-only. Only original checks and factual observations are distributed.

- [qcom-pdc.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/irqchip/qcom-pdc.c#L251-L303), blob 52d77546aacb9526a8856c9338965bd4ee7e63b7. See also the offset expression on line 47.
- [irq-gic-v3.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/irqchip/irq-gic-v3.c#L1649-L1656), blob 3de351e66ee844f8ac0f9d25be6f36cbd2ac2770.

```
python3 -B -m unittest platform_checks.spmi.check_audit
python3 -B -m platform_checks.spmi.audit SAMPLES MERGED SOURCE DRIVERS
```

The initial test failed to import the missing implementation. Five host tests passed twice. They include 156 ordered subsets of one to three unit intervals checked by point enumeration, invalid intervals, the 32-bit endpoint, missing and ambiguous routes and twelve killed mutants with exact restoration. Private replay rejects two truncated sources, four source changes and seven faults per tree, including substitution of the SPI number for the final interrupt ID. The Python comparison is host-only and uses selected source markers on exact blobs. The earlier PDC arithmetic replay has separate ARM64 evidence. There is no Windows or device test.

| Subject | SHA-256 |
| --- | --- |
| audit.py | 3aeed661e1f6daf92515252c37f98976de2fb07147bf3b28660b350cc8d35bd1 |
| Mutation stdout | c72d419a3c0ae8423fdadab947a52f5684b7a89c898d1498ca6190c59f56e37f |
| Private stdout | da899974b2f0d869487fcc047d26b8c445c5e6f4beaa5308a09472a0733765f7 |
