# P06 and P07 | Thermal zone targets and conditional device status

**A present zone can name a device whose status is zero.** In the
[reference table](thermal-zones.md), MTP08350 and QRD08350 with PLST 1
both give TZ38 status 15 and MSKN status zero. Another path depends on
PRP6. The initial reference values give TZ38 status 15 and PCI6 status
zero. These are conditional observations only. Neither proves a failure
in Windows or identifies the active thermal configuration on Venus.

## Two different relationships

* TZ38 lists WLTM and MSKN in _TZD. Its _DEP lists PEP0 and ADC1.
  WLTM has HID QCOM1AD5, CID QCOMFFE0 and its own _DEP listing PCI6,
  SBTD and IPC0. PCI6 reports 15 only for PRP6 equal to one. SBTD has
  HID QCOM1AE5. IPC0 in turn names GLNK. No WLTM status is inferred
  from PCI6. The comparator reports the declared relationship only.
* TZ59 names MBS2 in both _TZD and _DEP. Its _DEP also lists ADC1.
  MBS2 (QCOM05BC) and MSKN (QCOM05BE) have the same status predicate.
  Both return zero for subtype one on the two modeled platforms and
  15 otherwise. The source also tests CDP08350 with subtype zero.
  The [existing zone comparator](../../platform_checks/zones/zones.c)
  excludes that platform. The new check retains that boundary.
* The shared Venus/Haydn DSDT at Project-Aloha revision
  b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e initializes PRP6 at name
  offset 411 to 0xFFFFFFFF. The [updater](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/Library/AcpiPlatformUpdateLib/AcpiPlatformUpdateLib.c#L162-L175)
  requests PLST, PRP0 and PRP1 updates. The same direct PRP6 signature
  is absent in this file. The [boot trace](boot-trace.md) cannot
  determine final values or exclude other fixups.

The [modem INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/Cellular/ThermalMDM/qcthermalmdm.inf)
at blob 4f45703c3c062382394c50bbfade0249634471bd names separate MBS2
and MSKN models. The [subsystem manager INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/Subsystems/ThermalMgr/qcSubsysThermalMgr.inf)
at blob 8f9285a0c77c2d463b1d8eb84509c026a27a2b5c names the same
install section for WLTM's compatible ID and SBTD's hardware ID.
Both reference sections specify ARM64 build floor 16299. No ranking,
authorization to deploy, sensor identity or driver operation follows.
The reference tables and vendor files remain external under the
[research rights policy](../../THIRD_PARTY.md).

## Diagnostic contract

[venus_thermal_targets](../../validation/targets/targets.c) takes a
trusted, simultaneous synthetic snapshot. Supply an eight-byte PSUB
without a terminator, 32-bit PLST and PRP6 and exactly five 32-bit
_STA results in order TZ59, TZ38, MBS2, MSKN, PCI6. Reject wider,
missing, stale or uncertain observations before conversion. Never
substitute zero for missing evidence.

Return -1 for invalid or inconsistent inputs. Otherwise combine these
bits. Zero means none of these specific observations arose.

| Bit value | Observation |
| --- | --- |
| 1 | Both zones return 15 at QRD08350 subtype 2 |
| 2 | TZ38 returns 15 while MSKN returns zero |
| 4 | TZ38 returns 15 while PCI6 on the WLTM path returns zero |

For the unmodified defaults the result is 4. For subtype one on either
modeled platform with the same PRP6 the result is 6. QRD08350 subtype
four selects TZ59 alone, so PCI6 status zero adds no flag. Every result
leaves sensor mapping, actual enumeration, mitigation delivery, thermal
limits and charging safety unresolved. No policy operations are included.

## Reproduce

```sh
python3 -B -m validation.targets.replay
python3 -B -m validation.targets.replay --private SAMPLES SOURCES MODEM_INF MANAGER_INF
```

Use the boot trace directories and exact UTF-16 files linked above.
Private replay checks the two zone blocks, six device blocks, updater
and model text. Only the pinned [synthetic method](../../validation/targets/targets.asl)
runs under acpiexec. Reference AML is disassembled only.

The initial standalone compile lacked generated cases.inc. The
[replay](../../validation/targets/replay.py) checks 72 synthetic AML
results against a table, then tries every binary status combination
and 35 single-field faults per result. That gives 4,824 rows plus ten
direct checks. Python 3.12.16, ACPICA 20250404, Linux x64 GCC 14.2.0
with undefined behavior, strict bounds and object-size checks, and
LLVM 19.1.7 under QEMU AArch64 user 10.0.13. Both targets caught 11
mutants and passed after restoration. The freestanding Windows ARM64
object linked with the zone helper into a temporary no-entry PE with
two exports and no imports. No WDK build, Windows execution or physical test.

SHA-256 in this environment

```text
767847d6155e8dc7fd7647685fbb6955f53030234ee6089dbcf277039f089334  stdout.public
9fb5c348a7c4e4f62bd465822dd4e167033b1e176effa5faffdfc16e50cfb8f7  stdout.private
dda0381c5bc0bae4fccffce6ea7d63bc4fb83c99681f971073eaa6d5d50d1102  replay.py
a6da537563be4be4b2944c9dd5e8b183f757e93e306d9a43128f88b3792aa2a8  targets.asl
adcd2b2f16957d803a415c1795ebce2b8883d49aca8bc4b578e9c00c827b263e  targets.c
2b4fa2a484466fbd48ee309df05e9741ed0d5ad4bbaa4a1e5a0baba401d5d314  test_targets.c
7ca6b867e23c45eb23d2d23dcaa37ebb6e9921d7002c3fa92daf8d18d910cb06  targets.aml
9ffb307cd0109f016dfbe458e55eaddfd902b7596f4194283e1eb9a441d317e8  cases.inc
d3cc46269ae35e6af1d5a82bcdf3ea56420f968ca7698d0a678cf643d571b078  ARM64 ELF
6af76fab68c4bf8a955fbce3241724e6d717ab970c17ccb9632f8edd52558280  ARM64 COFF
728cdb5891b7766697c701fdd4d38755259471ed209988a12198b530adeb083d  ARM64 PE
```
