# S01–S05 and R02 | Sensor and SoundWire interrupt comparison

**Interrupt number 198 alone would give a misleading match.** In the reference DSDT the SCSS resource is edge-triggered. In all four Venus trees the TX SoundWire master has a level-high SPI that projects to 198. This is a discrepancy between descriptions of different functions. It does not prove that both are installed, that SCSS uses the sensor watchdog, or that Windows assigns either function this line. Do not change routing or trigger polarity based on the comparison.

## Identity and dependency chain

The [reference DSDT](ufs-storage.md) SHA-256 is `e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266`. The private replay pins the normalized SCSS and SEN2 declarations after disassembly and verifies the unique 11-byte interrupt template at byte offset 43537. The reference table is never executed.

- SEN2 declares primary ID QCOM1A93 and compatible ID QCOM1A67. Its dependencies are IPC0, SCSS and ARPC. The [reference INF inventory](../reference-inf-audit.csv) lists QCOM1A67 for qcSensors.inf. This is a text match on the compatible ID.
- SCSS declares QCOM1A1F and depends on PEP0, PILC, GLNK, IPC0, RPEN, SSDD and ARPC. Its reference status method returns 15. The declared interrupt is an exclusive active-high consumer.
- The board SSC sensor node and the loader at 0x05C00000 name slpi. The watchdog points to the PDC. Four other loader entries use the DSPS SMP2P provider, with indices 0, 2, 1 and 3 in declaration order. They are outside the GIC comparison.

## Conditional projection

| Declaration | Route | Projected number | Trigger |
| --- | --- | --- | --- |
| Reference SCSS | ACPI GSI 198 | 198 | Rising edge |
| Board TX SoundWire master | GIC SPI 166 | 198 | Level high |
| Board TX SoundWire wake | PDC 130 to SPI 615 | 647 | Level high |
| Board SSC watchdog | PDC 9 to SPI 489 | 521 | Level high |
| Generic Linux SLPI watchdog | PDC 9 to SPI 489 | 521 | Rising edge |

The [Linux GICv3 translator](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/irqchip/irq-gic-v3.c#L1649-L1704) adds 32 to a conventional DT SPI and uses the GSI directly in its irqchip path (GPL-2.0-only, blob `3de351e66ee844f8ac0f9d25be6f36cbd2ac2770`). The [sense constants](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/dt-bindings/interrupt-controller/irq.h#L14-L17) give 1 for rising edge and 4 for level high (GPL-2.0 OR MIT). The [PDC comparison](thermal-routing.md) supplies the pinned translation ranges and source provenance. The [generic SM8350 declaration](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L2261-L2271) differs from the board at the watchdog trigger itself. No upstream source, proprietary table, firmware or driver is included.

## Reproduction and limits

Run `python3 -B -m platform_checks.scss.replay` on the [pinned Linux setup](aggregate.md). For the private phase add `--private SAMPLES MERGED SOURCE` using the [PDC inputs](thermal-routing.md) plus venus-dsdt.aml in SAMPLES. The private phase checks the declarations and rejects five altered ACPI observations, one altered generic watchdog trigger and ten changes per tree. Only fixed source revisions are supported.

The [C helper](../../platform_checks/scss/scss.c) consumes exactly one 11-byte ACPI template with a zero checksum byte and one 12-byte big-endian GIC specifier after provider resolution. Both buffers must be readable for the stated lengths. The caller must verify controller identity first. A three-cell tuple from another provider cannot be distinguished by shape alone. Only exclusive, non-wake, active-high consumers and conventional SPI numbers 0–987 are covered.

Return -1 for unsupported encodings. Bit 0 indicates number disagreement and bit 1 indicates trigger disagreement. A zero result cannot establish ownership. The [matrix](../../platform_checks/scss/matrix.c) separately calls the previously reviewed PDC helper for pins 9 and 130 and checks both parent cells before comparison. The direct TX result is 2. The two board PDC projections each return 3 against SCSS.

Review found that the original 9,817 cases never expected a number-only mismatch. A temporary change returning zero for result 1 survived on x64. The expanded oracle now requires all five outcomes. Both targets rejected that same change at stage 3. The expanded set includes GSI 198 versus SPI 167 with matching triggers.

The first replay failed with the comparator absent. iASL independently compiled two synthetic trigger templates. A Python oracle generated 7,904 paired cases across all supported numbers and trigger combinations using both the same number and its cyclic successor plus 5,865 single-byte changes to the reference-shaped pair and eight explicit out-of-range inputs. A second review showed that single-byte changes from this pair cannot reach GSI 1020 or SPI 988. Both permissive boundary mutations survived on both targets before adding these inputs. The explicit cases cover GSIs 31 and 1020 and SPIs 988 and 0xFFFFFFFF with both DT trigger types across the SPI cases. Both boundary mutations now fail at stage 3. Linux x64 GCC with sanitizers and QEMU AArch64 user mode each passed these 13,777 cases, the route comparisons and input guards. Each caught 16 temporary code mutations at the expected failure stage. Both restored runs passed and the restored ARM64 ELF digest matched. The standalone Windows-target object excludes the test client and PDC helper. It has one external definition and no undefined symbols.

| Artifact | SHA-256 |
| --- | --- |
| scss.c | `79721444b2a7813bbea76c89d17f91b412963f6c7c9f733fd90976e3a8678c5d` |
| Linux ARM64 ELF | `37e7161b967bbd0f65545f4cce97e6a57dc7f9b0558226d6a6878e40f742889c` |
| Windows-target ARM64 COFF | `738427cf536e64e28ffac3036565bb4d768bec5b929698b80764aca21bb29c41` |
| Public stdout | `3938b69bf1c40c022f19fa65a3f0f69560632ea05bca1ad42d79e71252f04809` |
| Private stdout | `1acc937861ae6792d5e11113924e9361c77160b8162492702de7f30b47b2e0ba` |

The installed ACPI namespace, interrupt ownership and trigger contract, authorized subsystem services, individual sensor identities, calibration and microphone routing remain missing. No WDK build, Windows execution or device test occurred.
