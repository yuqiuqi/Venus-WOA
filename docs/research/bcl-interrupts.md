# P07 | Battery current limiter interrupt identity

**The stock interrupt tuples resolve to peripheral IDs 0x247 and 0x347.**
That is where the translation stops. The reference PM01 pin numbers
are in a different namespace. No observed arbiter assignment, Windows
interrupt mapping or electrical behavior follows from this comparison.

## Board evidence

The Aloha Android tree and all three pinned [stock overlay
results](storage-contract.md) each contain two qcom,bcl-v5 nodes under
/soc/qcom,spmi@c440000. Each bcl@4700 declares a 0x100-byte range and
three interrupts named bcl-lvl0 through bcl-lvl2, in that order.

| Parent | SID | Peripheral | Interrupt indices | Final cell | PPID |
| --- | --- | --- | --- | --- | --- |
| qcom,pm8350c@2 | 2 | 0x47 | 0, 1, 2 | 0 | 583 |
| qcom,pm8350b@3 | 3 | 0x47 | 0, 1, 2 | 0 | 839 |

The [MiCode interrupt walker](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/irq.c#L54-L74)
(GPL-2.0+, ebde78cab6df914dcc92632bed7e89190f835f5a)
supports walking to the four-cell SPMI controller in these trees.
The [arbiter](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spmi/spmi-pmic-arb.c#L747-L783)
(GPL-2.0-only, a333bab1b667f095ede16e37aa354e12e1f5099c)
combines SID and peripheral as 256 times SID plus peripheral.
It then requires a separate PPID to APID lookup before constructing
the hardware interrupt identity.

The [limiter](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/bcl_pmic5.c#L488-L503)
(GPL-2.0-only, 95f3eb20631cf84bd405233041f18716d06252a3)
looks up the interrupt by name and requests rising edge with one-shot
handling on the positive IRQ path with a handler. See the [level
initialization](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/bcl_pmic5.c#L579-L613) and
[probe](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/bcl_pmic5.c#L675). A zero final cell
does not demonstrate a physical edge or a Windows polarity setting.

## Windows reference conflict

In the [shared DSDT](ufs-storage.md), TZ13 (QCOM1A57) depends on PEP0
and BCL1. The [PEP model](thermal-gpio.md) calls that zone BCL.
BCL1 (QCOM1A77) declares a PMIC dependency. The [reference
INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/Battery/BatteryCurrentLimiter/qcfgbcl8350.inf)
lists the latter ID under Qualcomm.NTARM64.10.0...16299 with PMIC_Inst
([inventory](power-thermal-charging.md), blob f6e2fd82aa0b34a73935155887ed778aa6fce237).
All INF data are reference metadata only. No package or redistribution
rights are inferred.

* BCL1._CRS returns eight shared edge GPIO interrupts on PM01.
  Pins 264–267 and 528–531 each start active low followed by three
  active high declarations.
* BCL1.BCLQ returns eight strings grouped by PM3 and PM7. Each group
  contains LVL0, LVL1, LVL2 and BAN. The label order alone cannot
  establish a correspondence with pins or Android SIDs.
* [Microsoft's GPIO interrupt description](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/gpio/gpio-interrupts.md)
  (CC BY 4.0, 6106fbc7efc9c805024e785253e5d59de317b549) distinguishes
  the controller interrupt from the secondary interrupt mapped by
  GpioClx. Do not equate a GPIO pin, SPMI index, PPID and GSI.

Require the exact installed Venus namespace, a board-specific provider
contract tying PM01 pins and BCLQ labels to sources, independent event
and protection ownership evidence, and verified fail-safe behavior
before binding. No charging, protection policy or thermal changes.

## Offline replay

Run `python3 -B -m validation.bcl.replay` in the trusted checkout.
Append `--private SAMPLES MERGED PEP_INF` with the [DT and DSDT
inputs](pci-intx.md) and the [pinned reference PEP file](thermal-gpio.md).
The private check verifies identities before parsing, compares sixteen
property reads with fdtget 1.7.2, checks both node paths and the parent
walk, disassembles with iasl 20250404 and checks normalized TZ13 and
BCL1 bodies. It never evaluates reference AML. Other upstream code
and the limiter INF were inspected separately. No upstream code copied.

The original C checker requires stable readable spans and a caller
that has already checked parentage, compatibility, register range and
SID. It accepts only the two exact detached property profiles. Its
strict order is a snapshot constraint. Other valid DTs can differ.

The first test link failed with the missing venus_bcl_ppid before
implementation. Python packs named big-endian fixtures, with independent
decimal expectations. The client tries every alternate value of every
byte in each valid pair (38,250 changes), length boundaries, nulls,
SID aliases and coherent out-of-profile nodes. GCC 14.2.0 sanitized
Linux x64 and Clang 19.1.7 Linux ARM64 under QEMU user 10.0.13 each
killed 13 disposable mutants, zero survivors. Restoration passed.
The freestanding Windows ARM64 COFF symbol check passed without
undefined symbols. No WDK link, Windows runtime or physical test.

```
7bed8a88113db686c6f6b956da030027d418fc44688f4eabe98a4ed369411b91  ../bcl161.public
24a51133ea75e110d211ffd37a0265914c6421ccc5130edd58331b7afac01caa  ../bcl161.private
372352da93f73bd387d4c1c05cfbba1ab94bf4aed81395c4642df897783ad43b  validation/bcl/levels.c
8ddef2cef409d53b91c7208ae58eeff7def79e2cfdc9b505ae9208cbb0c3cb9f  validation/bcl/replay.py
5b94fec610c7d698f8adac9edcd914cc98a5d92e3e12df30a2b0ae3608de543f  validation/bcl/test_levels.c
vectors 1e921c4ff92b68fa33b12a8c5c5d7606e255edf4c3c5d05409165e3e9bc6134a
ARM64 ELF aed9370639a35f02c00986ad14f44a1814909d0e2729a23ffbd4c75366ac7783
ARM64 COFF 03843289fed56995e13dd0e2aa4a69a2ccd28669b28fbfce4881a40678071e21
```
