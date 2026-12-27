# U03 and U04 | Which UCSI layout can Windows use?

**The reference table does not opt into the reported 2.x layout.** If a platform policy manager reports version 2.0 or later, the Windows default described below is 1.2. The actual reported version and effective installed tables are unknown. This is a conditional binding risk. A 48-byte range alone cannot establish the version.

## Static evidence

- [Microsoft Learn](https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/ucsi) describes support for 2.0 and 2.1 starting with Windows 11 22H2 September Update. See the [pinned documentation](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/usbcon/ucsi.md) (blob b7a76cf7b4165377befd9575c9059eddb91ec837, CC BY 4.0, paraphrased). For VERSION >= 2.0, revision zero of UUID 6f8398c2-7ca4-11e4-ad36-631042b5008f needs function 5 returning nonzero to use the reported version. Below 2.0 the documented default uses the reported version.
- The [pinned Aloha table](ufs-storage.md) at b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e shares blob e7c630f0f708d5905a49ab98d46fd7ce0f438fc0 with Haydn. Treat it as reference-only with no redistribution assumed. In UCSI (USBC000) the matching _DSM dispatch ignores Arg1. Function zero returns 0x0F, indicating further functions and advertising 1 through 3. Branches 1 and 2 reach OPMW and OPMR, 3 returns zero and unadvertised 4 returns one. There is no branch 5. Function 4 cannot stand in for 5. [Status and dependencies](usb-roles.md) include PMGK.LKUP initially zero. UCS0 (QCOM1AA4) is a separate device.
- The independent [MiCode offsets](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/typec/ucsi/ucsi.h#L16-L21) (GPL-2.0, blob b391496072e40f428e22242dff91170a3db6b02c) and [48-byte GLINK window](ucsi.md) agree on geometry. This does not establish interchangeability of their transports, installed firmware or callback behavior.

## Detached snapshot contract

UCSI declares 48 bytes at 0x808A0000. PMGK exposes a 384-bit GenericSerialBus field with AttribRawBytes (0x30). The 50-byte BUFF and UBUF layouts include two header bytes consistent with the [ACPI 6.5 GenericSerialBus buffer](https://uefi.org/specs/ACPI/6.5/05_ACPI_Software_Programming_Model.html). For a single isolated completed read the projected final fields are as follows.

| Bit | Field | Window offset | Bytes | Expected source and offset |
|---|---|---:|---:|---|
| 0 | VERS | 0 | 2 | reply 2 |
| 1 | RESV | 2 | 2 | before 2 |
| 2 | CCI | 4 | 4 | reply 6 |
| 3 | CTRL | 8 | 8 | before 8 |
| 4 | MSGI | 16 | 16 | reply 18 |
| 5 | MSGO | 32 | 16 | before 32 |

OPMR copies VERS, CCI, MSGI. PMGK.USBN copies VERS, MSGI, CCI before notifying UCSI. Neither sequence checks BSTA and BSIZ locally before those copies. This says nothing about lower-layer checks or atomicity. The [helper](../../validation/ucopy/diff.c) requires stable, readable copies and no concurrent changes. It returns -1 on null or inexact sizes or outside the synthetic success profile (status zero, count 48). This profile is local test policy. Otherwise it returns the OR of mismatch bits. Zero only indicates matching bytes. Even a stale snapshot or unsupported version can match. Never pass live memory.

## Reproduce

From the trusted root with Python 3.12.16, GCC 14.2.0, LLVM/LLD 19.1.7 and QEMU user 10.0.13 run the first command. The second additionally requires iASL 20250404 and the private inputs from the [partner audit](ucsi.md). It pins normalized device bodies and checks selected sequences and field offsets. The dispatch meaning and Microsoft rule were reviewed manually. No AML is executed.

```sh
python3 -B -m validation.ucopy.replay
python3 -B -m validation.ucopy.replay --private "$samples" "$merged" "$sources"
```

The initial C test failed syntax checking without diff.h. Adding the contract and implementation allowed the harness to compare a Python struct oracle with sanitized Linux x64 and static Linux ARM64 under QEMU. Both passed 2,001 cases with seed 144 including every single-bit flip across three snapshots, all 64 masks, both header sweeps and random triples. Separate guards exercise null, lengths 0 through 51 and SIZE_MAX. Both killed 12 of 12 temporary mutants with expected failure codes and passed after restoration. Private checks also reproduced four reciprocal endpoint pairs and rejected 16 topology faults.

Regression at b427c06d0d884ee359df67080629e763d6034c86 failed in integration/requirements.py expand with inventory digest dc675ad0b4c7073c23d242aa0961c27a080d5b02a8231d773ca8c4cf0250041f. That snapshot includes even excluded C paths in platform_checks. Moving this standalone experiment to validation restored the original inventory without changing any pins. Repeating python3 -B -m integration.registers succeeded. Both replay outputs stayed byte-identical.

SHA-256 receipts in this environment

```text
ca237cc867be566f875aa733bd8647890f259ce4d53e7a728886267bd9986b94  diff.c
d72578f2eafd86970913a607ec57c46037a8d6b3314c8b0c421046dfe2c839c8  diff.h
671dd79cabc2ce9b44befc8f51ba0479e2e0a1730e66e007a8c9df53ff1e8254  replay.py
0349dfbdd0429a652d79d0af4133e1c643099cb1e36ecf7f26cd6fdb5f66c9c9  test_diff.c
0d4f7995e364d50bcbdabadfad9509cce71bf839f28d3bbbcfcf8f10ec905040  frames.inc
779a64f9a15f874c2e2ecc25e89b8a382151842d850754b430bc6464573ea808  Linux ARM64 test ELF
b60c05e16eece2dfdf2f4e094510ae7bf36f517e358a6f33906a45e60cd4e592  ARM64 COFF
1d0ac0d172afc4a35a1ae23888ee6837f967ae63bdcba38c27e295115aec5e9c  public stdout
526f9924f82f5478a507e50237da423897b3167860b4d7eca4c437bc8f040ff2  private stdout
```

The freestanding COFF exposes venus_ucsi_diff with no undefined external symbols. No WDK link or Windows execution. Before inferring a binding require authorized final ACPI, independently identified PPM firmware with version and buffer semantics, and Windows enumeration and transport evidence on a named build. No USB, accessory, role, charging or physical gate advances.
