# V01, V03, V04 | Touch transport and linked panel

**Binding decision.** Treat the shared reference DSDT touch device as an unresolved board mismatch. The four DT samples identify an ST-family SPI candidate. The DSDT device TSC5 describes an I2C endpoint. Agreement on two GPIO numbers does not reconcile those transports. No Windows touch driver is selected.

See the [linked panel timing audit](panel-budget.md) for the mode order discrepancy and DSC arithmetic.

See the [SPI resource and finger sample audit](finger.md) for shared controller resources, conflicting speed declarations and coordinate limits.

## Reproduce

Use the Linux environment and private inputs described in the [UFS audit](ufs-storage.md). This command requires the two stock DT images, the Aloha Android tree and the Venus DSDT. It uses temporary overlay copies and static iASL disassembly.

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.touch /path/to/private-samples
~~~

The [static verifier](../../tools/touch.py) checks input digests, selected iASL patterns, the three derived Lahaina tree hashes and the provider paths below against the Aloha Android reference. A successful comparison intentionally reports bus_agreement=false. No AML or upstream driver is executed.

## Board observations

| Evidence | Observation | Limit |
|---|---|---|
| Controller | Enabled Qualcomm GENI SPI parent and st,spi child at chip select zero, declared maximum 7 MHz | No observed transfers or chip identification |
| Signals | DT interrupt and reset GPIO indices 23 and 22 share a provider. TSC5 lists the same numeric pair under GIO0 | Controller identity, polarity, interrupt semantics and sequencing require separate validation |
| ACPI | TSC5 declares FTCH5452 and depends on PEP0, GIO0 and I2C5. Its serial bus resource uses address 0x38 | The DT I2C controller at the I2C5 memory base is disabled. The enabled SPI parent has a different base |
| Providers | Three clock tuples, three supply references and two pin states resolve. The default firmware name agrees with configuration zero | A reference to firmware grants no right to obtain, install or redistribute it |
| Panel | The touch panel phandle resolves to the K2 38_08_0a DSC command-mode node. Its 60 and 120 Hz timing records both match the touch maxima of 1440 by 3200 | Other panel candidates exist. No proof of boot selection, refresh switching, brightness, input scaling or coordinate orientation |
| Fingerprint | A touch property references fingerprint-on-display support | No biometric device, calibration or authentication evidence |

## Manual source corroboration

MiCode venus-r-oss was inspected at commit 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69. These references are independent of the offline CLI.

- The [touchscreen Makefile](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/Makefile#L117) and [subdirectory Makefile](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/Makefile) connect the ST FTS V521 SPI option to the FTS object. The [Kconfig prompt](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/Kconfig) mentions I2C despite the option name.
- The [driver match and registration paths](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L8563-L8619) include the st,spi compatible and a conditional choice of I2C or SPI registration. In the inspected [hardware header](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L36) the I2C selector definition is commented out. No final build configuration was established. The option name alone cannot identify an installed chip.
- The [property reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L7181-L7252) uses the interrupt, reset, firmware and fingerprint property names. The [source notice](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L1-L21) identifies GPL version 2. No code, firmware, tuning data or driver package is incorporated. See [rights policy](../../THIRD_PARTY.md).

## Blockers

An authorized board-specific installed namespace, controller identity and protocol, SPI host support, interrupt and reset contract, panel selection and power dependencies are still required. Preserve the mismatch for review. Do not transplant the I2C description, borrow a different board's firmware or infer a functional touchscreen from a matching GPIO. No physical acceptance or Windows version claim changes.
