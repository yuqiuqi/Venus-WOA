# U01–U03 | USB connector subsystem and serial resource consistency

**UCS0 has two linked decisions.** The [reference DSDT](ufs-storage.md)
changes both its subsystem ID and its list of serial resources on the
same branch. A generic QCOM1AA4 text hit misses this distinction.

| PSUB | PLST | UCS0 _SUB | UCS0 _CRS | I2C descriptors |
| --- | --- | --- | --- | --- |
| MTP08350 | Any | MTP08350 | CRS1 | None |
| QRD08350 | 3 | QRDR8350 | CRS0 | IC22, 0x08 then 0x0C, 400 kHz |
| QRD08350 | Any other | QRD08350 | CRS1 | None |

Only the two input strings above are modeled. The initial MTP08350 and
0xFFFFFFFF select CRS1. Even changing only the subtype to 3 leaves that
result unchanged. The [SM8350 updater](thermal-zones.md) requests a
four-byte PLST update from the platform subtype. The same direct PSUB
signature is absent in that file. The [installation trace](boot-trace.md)
cannot establish final values. The shared Venus/Haydn table at Project-Aloha
revision b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e cannot establish the
installed Venus namespace.

The [private check](../../validation/ucs/replay.py) pins the normalized
UCS0 prefix through _CRS, including QCOMFFE5 compatible ID and PEP0
dependency. The synthetic compiler reproduces the two consecutive
28-byte descriptors at DSDT file offsets 0x14AF5 and 0x14B11. Each
names the same seven-bit controller-initiated connection profile with
a different address. IC22 appears twice in the normalized disassembly,
both times in those descriptors. No provider is established. Both
templates retain the [memory window](port-copy.md) at 0x808A0040,
length 32, and GPIO resources. An empty serial list does not mean
an empty resource template.

## Reference package distinction

The [Lahaina INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USB/UCSI/qcusbcucsi8350.inf)
at Git blob 0e765c9c3746e8631424f537fa148cf6ce983193 version
1.0.4035.6900 lists a generic QCOM1AA4 model and a subsystem-qualified
VEN_QCOM, DEV_1AA4, SUBSYS_QRDR8350 model in the ARM64 section with
build floor 16299. Their resource paths name UCS0.bin and UCS0QRDR.bin
respectively. This supplements the [USB inventory](usb-roles.md).
A separate text comparison with the [newer INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/b15ff64d04a3b7ba3bc11d554f899c751ccf6435/Drivers/USB/UCSI/qcusbcucsi8350.inf)
at blob e5dc1871b3031f6511007d94652aa8748e5d49df found only the
DriverVer change to 12/15/2025, 1.0.4498.4500. The replay pins the
earlier file. Neither Windows ranking nor an authorized usable resource for Venus
follows from those strings. No payload was obtained. The Qualcomm
copyrighted INF and upstream ACPI materials remain external. See
[boot source rights](boot-trace.md) and [rights policy](../../THIRD_PARTY.md).

## Reproduce

```sh
python3 -B -m validation.ucs.replay
python3 -B -m validation.ucs.replay --private SAMPLES SOURCES INF
```

Use the boot trace sample and source directories plus the exact original
UTF-16 INF file as INF. Only the [original synthetic probe](../../validation/ucs/probe.asl)
is executed by acpiexec. Reference AML is disassembled only.

The [comparator](../../validation/ucs/branch.c) requires a trusted,
complete snapshot, eight readable bytes per name without terminators,
a 32-bit subtype and an ordered, already separated serial list without
the end tag. Use NULL and zero only for verified absence. Missing
evidence must stop the caller. It checks exact descriptor layout, flags,
speed, addresses and terminated source strings. A result of 0 or 1 names
the matching branch, -1 rejects. This cannot validate the other resource
types, choose a driver, issue a request or establish any power policy.

The standalone test first lacked generated cases.inc. A relaxed size
mutant failed the SIZE_MAX guard before reaching the matrix. Correcting
the expected test exit from 2 to 1 preserved the guard. During review, dropping the CRS1
zero-length check survived the old matrix. A null list with positive
length now rejects explicitly. Both label sizes have short and long
tests. All three added mutants fail the direct guards. With Python
3.12.16 and ACPICA 20250404 the replay checks 35 synthetic selections,
10,325 combinations, ten direct guards and 14,336 single-byte trials
including unchanged bytes. Linux x64 GCC 14.2.0 with undefined behavior,
strict bounds and object-size checks and LLVM 19.1.7 under QEMU AArch64
user 10.0.13 agreed. Each killed 14 mutants and passed after restoration.
Freestanding Windows ARM64 COFF had the expected function and no
undefined symbols. No WDK link, Windows execution or physical test.

SHA-256 in this environment

```text
3a2afd6da02e4d9996530c4f1646923905e0da2809036a78bc2f4ab4edd645ad  stdout.public
de864a5720c1d5ff3e83fd1ed6b619d7e9ed5b78d63e4b13f707438f02675a34  stdout.private
d6b15d1666bbe528ece888160e9b9ca1e0eca956d5071007a4776e8a63c34937  branch.c
b7ef56dacee8b9e6f90efc6f49549e6d8fdd311580447600d8d92682dc12fa55  probe.asl
8e2646d744ee375001d26969aed82fb0517c7ea00713f97b355c3823ca4e4f65  replay.py
52de7a222bf1d891688c66f3b4ef13329c0e22843f07aa2a95ae383d7e2896f8  test_branch.c
d5cd308a082dbff22b2559fece4ec24982da47171906dbb631076df49fb7bd56  probe.aml
1f48e6c2da0aa9161bdd421192b06bf7828454c1eb64b8ee9a0b49742781995b  cases.inc
53355a6a0f87969c10972866d40380379a03c8d02586bb860ae5b9616ec5f731  ARM64 ELF
73278598340cdac3f4f4a42be35d23c1b94b4c6cde5910468da62fbb5af551b9  ARM64 COFF
```
