# P06 and P07 | Thermal zone identity and status

**The pair QCOM1A64 and UID zero cannot distinguish TZ59 from TZ38.** Both zones in the reference DSDT declare those identifiers. The [offline comparator](../../platform_checks/zones/zones.c) checks two complete status results against a proposed platform name and subtype. It refuses to pick a zone if both conditions are true. It neither reads sensors nor controls any device.

| Zone | _DEP references | _TZD references | Condition for status 0x0F |
| --- | --- | --- | --- |
| TZ59 | MBS2, ADC1 | MBS2 | QRD08350 with subtype 2 or 4 |
| TZ38 | PEP0, ADC1 | WLTM, MSKN | All cases except QRD08350 with subtype 4 |

The other branch in each method returns zero. The [pinned reference](ufs-storage.md) has DSDT SHA-256 `e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266`. Its PSUB and PLST names start at byte offsets 46 and 227. The unmodified defaults are MTP08350 and 0xFFFFFFFF. With those inputs only TZ38 returns 0x0F.

The [SM8350 updater](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/Library/AcpiPlatformUpdateLib/AcpiPlatformUpdateLib.c#L109-L176) requests four bytes from the platform subtype for PLST. The same direct signature pattern for PSUB is absent in this file. [Boot trace and rights](boot-trace.md) cover early returns, installation uncertainty and the lack of an individual updater SPDX header. Only interface facts, original checks and an original synthetic method are included. No installed namespace, final platform string or subtype has been observed. The QRD08350 subtype 2 overlap is conditional. No actual conflict on Venus is established.

## Input contract

Supply exactly eight readable bytes without a terminator and three unsigned 32-bit inputs in order PLST, TZ59 status and TZ38 status. This comparison accepts only the two names above, case sensitive. A caller must reject missing, stale, wider or untrusted observations before conversion. The helper cannot determine their provenance or freshness.

| Name | Subtype | Expected TZ59 / TZ38 | Result on exact match |
| --- | --- | --- | --- |
| MTP08350 | Any | 0 / 15 | 38 |
| QRD08350 | 2 | 15 / 15 | -2, ambiguous |
| QRD08350 | 4 | 15 / 0 | 59 |
| QRD08350 | Other | 0 / 15 | 38 |

Every mismatch returns -1, including partial status flags and a lone active result where both were predicted. Positive labels identify matching reference declarations only. Windows would still need the actual installed namespace, paths and status, resolved dependencies, the [sensor map](thermal-routing.md), firmware ownership and verified protection behavior.

## Reproduction

On the [pinned Linux setup](aggregate.md), run `python3 -B -m platform_checks.zones.replay`. Add `--private SAMPLES SOURCES` to check venus-dsdt.aml and the 18 [boot inputs](boot-sources.tsv) in trusted directories as described in the [boot trace](boot-trace.md). The private phase disassembles the reference without executing it. It checks the defaults, updater signatures, dependencies, status comparisons and both complete normalized zone block hashes. Eighteen altered observations must fail. The checks are specific to the pinned revisions.

Only the hash-checked [synthetic method](../../platform_checks/zones/pair.asl) runs under ACPICA. Its mask uses bit 0 for TZ59 and bit 1 for TZ38. Four names and nine subtype values produce 36 masks compared with a fixed truth table. The C policy additionally rejects the two unrecognized names even when the projected method has a result. Each [Linux matrix](../../platform_checks/zones/matrix.c) covers 3,600 status combinations and 12 input guards. GCC x64 with sanitizers and QEMU AArch64 user mode each caught all ten temporary mutations. The first run lacked the helper. A later unknown-name mutant failed at guard stage 2 before stage 3. Correcting the test expectation to stage 2 reproduced the intended rejection. Both restored programs passed and the ARM64 ELF digest was reproduced.

| Artifact | SHA-256 |
| --- | --- |
| zones.c | `3eb3716a5f1928beb8229e02ae0fe9474670692e00ae34819159ff0b497ae6ad` |
| Synthetic AML | `9c79ce2055e445ce165219f6e406bab7adfe2bf5cc687137338db2a611ff9dfd` |
| Linux ARM64 ELF | `bdd90a33587ffc8b64c19a2aa0b1159dbc25ec8cc60acb10d916d09fa0cf88e3` |
| Windows-target ARM64 COFF | `ba5a91f872cf66f581a1ffa1c1a023b5f0aaf689616dafd8b19c481873cc67d8` |
| Public stdout | `83616861c3ebb432215096b58232b1554ee08660b16827b46fb0b54184b33977` |
| Private stdout | `c8207541dc72ee73590ab6be518a2bd859c68f20c9bec2beaad9fc85b20627cf` |

The standalone freestanding object has one external definition and no undefined symbols. This experiment is separate from the 36-helper report. No WDK link, Windows execution or physical test occurred.
