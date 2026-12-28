# V04 | Preserve the serial descriptor revision during ACPI review

The [absent TSC5](touch-presence.md) has a revision **1** I2C descriptor. ACPICA iASL 20250404 prints I2cSerialBusV2. Reconstructing that connection with the V2 macro changes byte 3 from 1 to 2. The original macro without V2 reproduces all 28 bytes. Preserve the input revision when comparing tables. This is a single-resource experiment, with no full-table round trip or inferred change to Windows behavior.

## Evidence and limits

Use the [pinned Aloha DSDT](touch-presence.md) only. The [private check](../../validation/serial/replay.py) verifies the digest and TSC5 package bounds, disassembles without executing AML, checks the existing touch expectations and compares the first descriptor at file offset 95338 immediately after the RBUF buffer header. Separate original SSDT examples use the same address, speed and absolute controller path. The SPI example is a deliberately unrelated lab fixture. The [ACPI resource tables](https://uefi.org/specs/ACPI/6.6/06_Device_Configuration.html#genericserialbus-connection-descriptors) distinguish the type revision from the descriptor revision. The generic and SPI tables differ on revision. The oracle checks actual compiler output against little-endian packing, including SPI phase before polarity, a zero source index and a separate select field. No hardware parameters follow from these fixtures.

The [Lahaina SPI reference INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/SPI/qcspi8350.inf#L30-L69) (blob a769a7f97178b34d1a22a1c5522acf7e845c1f4d, Qualcomm copyright, text inspection only) names QCOM1A0E and SpbCx. This exact ASCII string is absent in the pinned DSDT. This search excludes neither constructed IDs nor other tables or fixups. The [shared-engine conflict](finger.md), [disabled TSC5 and distinct controller windows](touch-presence.md) persist. Require installed controller identity and resources, pin ownership, matching firmware mode, legal signed stack and [translated SPI connection](https://learn.microsoft.com/en-us/windows-hardware/drivers/spb/hardware-resources-for-kernel-mode-spb-peripheral-drivers) for the actual Windows build. No vendor payload or ASL dump is included.

## Replay

Run `python3 -B -m validation.serial.replay` from root. Append `--private SAMPLES` for the authorized venus-dsdt.aml directory. Use the [finger toolchain](finger.md) with ACPICA 20250404. The public replay reconstructs three synthetic examples and compares their isolated resource bytes with the packing oracle. Only the private mode checks the original table. The C classifier recognizes exactly these three profiles, with zero for everything else. It cannot resolve a namespace or parse arbitrary AML.

Each clean architecture run checks three positives, 22,185 single-byte substitutions including both legitimate revision transitions, 117 incorrect lengths with readable padding and two null cases. A first length mutant survived because comparing the header with caller length independently rejected the padded frame. Comparing header length with the profile size now isolates the caller-length guard. The same mutant accepts a 28-byte I2C frame presented as 31 bytes and triggers exit 43. Seven of seven final changes trigger the expected failure on both GCC sanitized Linux x64 and QEMU Linux ARM64 before restoration and rerun. The Windows ARM64 freestanding COFF has no undefined symbols. No WDK build, Windows execution, device observation or acceptance update.

### Receipts

Output summary and SHA-256 digests. Public and private refer to complete stdout including mutation diagnostics.

```
TSC5 offset 95338 revision 1, V2 spelling, literal QCOM1A0E absent
frames SHA256 337d453a6e2a09118e6cb2cae1b5c80833762a8bd867b87daf96236cf1cd8548
ARM64 ELF 2a84ee805f18686a943063cdf69d9d82747cd38d81bd919287f3eaa298ce504e
ARM64 COFF c2ef02a2b4a4953e3e13e0b8b2b88f79225d089327cbb8ae49d161800a12d9b8
4bc25dc34f99f62fb8ad273939cc7beb76df706c90c70d6ab79ecd49f38e1c95  ../serial170.public
0e521e215c9973686519e821a92830fafb2fd7831fb3611fc72e68787d9b4709  ../serial170.private
a089c46d4acd98566a801487f60a4da966fac4e8dd2d686381df28e9f73c575b  validation/serial/profile.c
ce6c67e40af41107c89b951953ce69a15e15fb1b8f47e1efc4c0b9c2a9027b27  validation/serial/replay.py
c9acb9b2de0739039d0fdfb54f9766d4dfe1f3073b1df019a38a98ac07f86570  validation/serial/test_profile.c
```
