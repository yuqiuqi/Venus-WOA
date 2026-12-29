# A01 and A05 | One serial base, two interrupt numbers

**Do not select the serial interrupt from the archived SPCR.** Its global
interrupt is 386. The shared Venus DSDT and three stock projections give
636 at the same address. This is a source conflict. Neither number is
authorized for programming. An absent console cannot diagnose boot failure.

| Evidence | Base | Length field | Interrupt evidence |
| --- | --- | --- | --- |
| SPCR revision 2 | 0x98c000 | No region length | GIC bit set, GSIV 386 at byte 54 |
| DBG2 entry 0, UARD | 0x98c000 | 0x1000 | No interrupt inferred |
| DSDT UARD, QCOM1A16, PEP0 dependency | 0x98c000 | 0x4000 | Level, active high, exclusive 636 plus a separate GPIO interrupt |
| Each merged stock serial0 | 0x98c000 | 0x4000 | Level high GIC SPI 604, INTID 636 |
| Disabled stock SPI and I2C nodes | 0xa84000 | 0x4000 | Level high GIC SPI 354, INTID 386 |

The last row is a numerical coincidence at a different engine. It
establishes neither an active collision nor an alternative serial route.
The [GIC binding](https://github.com/torvalds/linux/blob/ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7/Documentation/devicetree/bindings/interrupt-controller/arm%2Cgic-v3.yaml)
uses a relative SPI number. Add 32 only to the DT SPI, never to the
[SPCR global field](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/serial-port-console-redirection-table.md).
[MiCode SE3](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina-qupv3.dtsi#L72-L86)
corroborates the SoC declaration. Do not count shared DT ancestry as
another observed board. The [Aloha UART PCD](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/QcomPkg.dsc.inc#L35)
alone cannot establish the [selected serial library](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Andromeda.dsc.inc#L193-L210).

## Why the debugger descriptions are ambiguous

Microsoft's [DBG2 tables 1–3](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/acpi-debug-port-table.md)
describe revision zero for both table and entry. **The archive has
revision one in both places.** The following comparisons use only the
observed fixed shape with the published offsets as a hypothesis.
They cannot certify format compliance or Windows acceptance.

- The first record and SPCR have equal generic address structures.
  Both encode width 32, offset zero and raw access-size byte 32.
  Preserve that unusual value without translating it into an access
  instruction. Serial subtype 0x13 is labeled SDM845 at 7.372 MHz.
  It does not establish an SM8350 clock.
- The remaining four entries reference URS0, URS1, URS0, URS1. Their
  numeric type is 0x8003 (Net in the published layout), distinct from
  0x8002 (USB). Preserve subtype 0x5143 without assigning a vendor.
  Each pair shares a controller base (0xa600000 or 0xa800000), with
  sizes 0xfffff and 0x1000. Repeated entries for each name differ at
  relative bytes 102, 106, 107 and 115, all within the opaque OEM field.
  Deduplicating by address would discard evidence.
- The [USB role audit](usb-roles.md) identifies the secondary path as
  disabled. Its presence here cannot prove a second usable port. Keep
  [USB child interrupts](usb-irq.md) separate from the serial conflict.

The [input chain and Git identities](acpi-board-resources.md) bind the
[RAW order](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Include/ACPI.inc)
to [Qualcomm references](https://github.com/WOA-Project/acpi_oem_qcom_common/tree/2e6dfa48ab8a9ead363f46a8988611193403eeaa/8350/builtin).
DBG2 precedes SPCR. The [installer](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Acpi/AcpiPlatformDxe/AcpiPlatform.c#L197-L245)
can stop between them and recalculates checksums. Archived sums 126
and 241 therefore cannot attest installed validity. Require same-build
final tables, device status, interrupt ownership, clock and board routing
evidence before binding. No diagnostic transport or device access is enabled.

## Reproduction

The [checker](../../validation/console_tables.py) verifies full input
digests before disassembly or overlay processing. Use a trusted Linux
checkout with Python 3.12, iASL 20250404 and fdtoverlay 1.7.2. The ACPI
directory contains DBG2.aml, SPCR.aml and the pinned Venus DSDT.aml.
The [stock directory](dbi.md) holds dtb.img and dtbo.img from
OS2.0.6.0.UKBCNXM. Only overlay 27 on the three pinned Lahaina bases is
compared. No installed firmware selection is inferred.

    python3 -B -m unittest discover -s tests -p check_console_tables.py
    PYTHONPATH=. python3 -B tests/check_console_tables.py
    python3 -B -m validation.console_tables ACPI_DIRECTORY STOCK_DIRECTORY

| Private input | SHA-256 |
| --- | --- |
| DBG2.aml | dc4492d38f5c9148f30001eb8a4c690ee39db457a4ef4caf9a284c6b5318a264 |
| SPCR.aml | a696ec29770b7e3c2fd8dd2e9a75443cae6e62e40af0e1561339d65b5b0fd9ec |
| DSDT.aml | e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266 |

Five tests cover synthetic records, every shorter length, selected
field changes, source rejection and mocked interrupt routing. The initial
test lacked its module. A first mutation shortened only one side of a
comparison and errored on the valid fixture. The runner rejected that
result. Shortening both sides instead lost the last byte check and the
negative test caught it. Six disposable mutants killed, zero survived.
The independent private replay checked all three merged hashes and
reproduced the conflict. This is host-side static inspection. No AML
execution, ARM64 model, WDK build, Windows or physical test applies.

Searches included `98c000`, `qupv3_se3_2uart`, `PcdAcpiTableStorageFile`,
`site:github.com Qualcomm 0x5143 DBG2 URS0 0x8003` and
`%E5%B0%8F%E7%B1%B311%20SM8350%20Venus%20UARD%20SPCR%20DBG2%20QCOM1A16%20%E4%B8%B2%E5%8F%A3%E4%B8%AD%E6%96%AD`.
No verified installed mapping emerged. Teardown results cannot settle
interrupt routing. [ACPICA definitions](https://github.com/open-acpica/acpica/blob/d7a70376ac5de36dfbc62502c65ecb0630a904b0/source/include/actbl1.h#L847-L930)
are BSD-3-Clause OR GPL-2.0-only. Aloha root uses two-clause BSD terms
and Mu installer source uses BSD-2-Clause-Patent. The Microsoft references
carry specification notices. No rights are assumed for redistribution
of the Qualcomm tables, stock data or MiCode inputs. Only original
analysis, synthetic tests and source are included.
