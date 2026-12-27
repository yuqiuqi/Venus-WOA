# P07 | Detect mixed thermal-zone observations

**The same hardware ID, UID and initial passive threshold can describe two different policies.** In the [reference DSDT](thermal-zones.md), TZ59 and TZ38 both use QCOM1A64, UID zero. Their initial critical thresholds, both responsiveness constants and sampling intervals differ. A report keyed only by ID and UID could silently combine the two sets of fields.

The table gives initial namespace integers solely for reproducing a static comparison. They are unvalidated on Venus and must never be applied as settings.

| Field | TZ38 | TZ59 | Difference bit |
| --- | ---: | ---: | ---: |
| _PSV | 3680 | 3680 | 1 |
| _CRT | 3880 | 3930 | 2 |
| _TC1 | 0 | 1 | 4 |
| _TC2 | 20 | 2 | 8 |
| _TSP | 50 | 10 | 16 |

Microsoft describes these methods in [ACPI-defined devices](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/acpi-defined-devices.md#L51-L75), blob de1a254412f8e5ebeb4226c470f53a7999ae7027, [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE). They describe passive cooling, critical shutdown, responsiveness and sampling. Neither zone body declares _TMP or _CRS locally. No source of actual readings is established here.

The [private projection](../../platform_checks/thermal/replay.py) checks both normalized zone bodies and each method's reference to its own backing name. The wider disassembly contains an assignment from Arg1 to each zone's passive threshold, sampling interval and responsiveness fields. The same text pattern is absent for the critical field. This pattern check establishes neither reachability nor immutability. A difference from the initial table cannot establish a fault or a safe operating point.

## Detached observation contract

The [comparator](../../platform_checks/thermal/thermal.c) reuses the [zone pair check](thermal-zones.md). The caller supplies its board and status inputs, one nonzero capture identifier and exactly five 44-byte records. This is a local fixture format. Each record encloses an independent V1 integer completion. The [V1 provenance and licensing](mask.md) apply. The [integer argument declaration](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/acpiioct.h#L253-L256) supports a four-byte ULONG projection. No Microsoft header is compiled or included.

| Offset | Width | Local requirement |
| ---: | ---: | --- |
| 0 | 4 | ASCII zone name matching the uniquely selected reference zone |
| 4 | 4 | ASCII method name from the table, each once in any order |
| 8 | 4 | Matching capture identifier |
| 12 | 4 | Success status zero |
| 16 | 8 | Information exactly 20 |
| 24 | 20 | V1 output, signature AeoB, length 20, one type-zero argument with length 4 |

Integers are little-endian. Malformed inputs and conflicting statuses give −1. With valid pointer, extent and nonzero identifier, the ambiguous QRD08350 subtype 2 status pair gives −2 before parsing any records. Other results combine difference bits. Zero means equality with initial declarations only. The caller must establish device, method, completion provenance, readable extents, coherence and freshness independently. Matching identifiers cannot exclude replay or a configuration change during capture.

## Reproduction and limits

Use Python 3, GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13 on Linux x64. Run `python3 -B -m platform_checks.thermal.replay`. Add `--private SAMPLES` for the pinned DSDT with iASL 20250404 and 28 disassembly alterations.

The initial build lacked the helper. The [matrix](../../platform_checks/thermal/matrix.c) covers 344 generated inputs (342 distinct), all record permutations and difference masks for both zones, duplicate methods, offset buffers, correlation and status faults, and 3,520 additional single-bit flips. A shortened lookup still mapped a valid fifth method to index four. The mutated code failed at the method-name bit test instead of the initial valid sample. Correcting this stage expectation and rerunning the matrix caught all 22 mutants on both sanitized x64 and emulated AArch64, with successful restoration.

The ARM64 diagnostic link without the zone helper failed with the expected unresolved symbol. Together the two objects produced an unloaded temporary DLL with one export, zero entry point and no imports. No firmware methods are run. Windows binding still needs the installed namespace, working temperature provider, verified runtime policy ownership and independent calibration, protection and failure evidence. No WDK driver link, runtime or physical gate advanced.

| Evidence | SHA-256 |
| --- | --- |
| thermal.c | `8c861cd9c04d296a07aca4279091d87e7952fe0b88ac356b2c761497d2e064ee` |
| matrix.c | `30daebc86992209ab9fa1c53a75621e7830606d772ece6b291cebe8d071b612a` |
| oracle.inc | `f411180c412afc708405c40eaeecdaa2a8b585658f628ecea9c0cc7912482da5` |
| guest | `e054678a40c0f0e639e584579af65b1be87d611d7ab61234a8a53ca7f270df3a` |
| thermal.obj | `edd9ee3f8f5b5bb7f2a5d2eb343f9a5152af74a9993559c6c5d876f942bca720` |
| zones.obj | `ba5a91f872cf66f581a1ffa1c1a023b5f0aaf689616dafd8b19c481873cc67d8` |
| zones.dll | `3a964a0a7ef807fdba0a99eb6f3dba5bb8e6f9c969942fa37aeea25ba559d160` |
| Public stdout | `b599466358d80364fa31a35b8f7108b1a4baa2fe9d9ceb70ec3f91b5d64e6fb8` |
| Private stdout | `a82a364eca3bb28b1902ae7726fa2bc2a6b02799f3c9910c18d146cff9c2c961` |
