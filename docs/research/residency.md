# P08 and P09 | Sleep accounting from detached records

**96 bytes cannot identify the record layout.** The pinned MiCode consumer uses three 32-byte records for RPMh. Its older RPM branch uses two records with 16 extra bytes each. Both spans are 96 bytes. A mistaken profile could interpret votes or reserved fields as timing data.

## Independent source checks

- [MiCode soc_sleep_stats.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/soc_sleep_stats.c) blob `d16b58d787206550b2cefe5171d456c6e5ef33b3`, GPL-2.0-only. Lines 45–68 and 103–134 define little-endian fields, whole-second truncation using the architecture timer rate, and conditional stride. Lines 162–176 and 201–208 distinguish the compatibles and firmware-dependent location.
- [Linux v6.12 qcom_stats.c](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/drivers/soc/qcom/qcom_stats.c) blob `c429d5154aaec2c3115ccefd1c23d712bf6817f7`, GPL-2.0-only. Lines 62–88, 149–170 and 247–270 corroborate the field widths and three-record variant. This consumer also has a two-record RPMh variant. Its generic `qcom,rpmh-stats` uses a fixed offset and adjusts accumulated ticks for ongoing sleep. Neither location nor active-interval adjustment is imported here.
- The [four pinned trees](local-idle.md) declare `qcom,rpmh-sleep-stats` under /soc at c3f0000 with size 0x400. This matches the MiCode compatible. The declared resource does not establish the runtime record location, tag words, active producer, clock rate or Windows resource ownership.

Only facts inform the original code. No upstream implementation, real samples or binaries are included.

## Contract

[venus_sleep_stat](../../platform_checks/residency/residency.c) accepts a stable detached 96-byte payload, an external profile (1 means confirmed MiCode RPMh layout), three independently verified ordered uint32 tag words, timer Hz, row 0–2, field 0–3, and separate writable uint64 output. The caller guarantees readable extents, aligned integer objects, independent provenance and clock validity. Bytes cannot authenticate their own profile. Distinct nonzero tags and verification of every row are additional conservative local requirements.

| Field | Byte offset in row | Meaning |
| --- | ---: | --- |
| Tag | 0 | 32-bit opaque identity, compared only |
| 0 | 4 | 32-bit count |
| 1 | 8 | 64-bit last entry ticks |
| 2 | 16 | 64-bit last exit ticks |
| 3 | 24 | 64-bit accumulated ticks |

Success returns 1 and stores count or whole seconds rounded down. Rejection returns 0 without modifying output. Entry later than exit causes no extrapolation. Even an accepted snapshot cannot prove coherence across separate firmware updates. Never infer energy, endurance, a completed transition or shutdown safety from this projection. Future binding requires a documented snapshot provider, coherent capture and epoch rules, actual tag and timer evidence, and independently measured workload and energy data.

## Reproduction

Run `python3 -B -m platform_checks.residency.replay` with Python 3, GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13 on Linux x64. Add `--private SAMPLES MERGED` with the local idle inputs for four resource checks and 28 negative variants. No live counters or memory mappings are used.

The initial matrix lacked its helper. Python packs synthetic records and supplies 432 expectations (348 distinct), including high bits, division boundaries and synthetic rates. The C harness adds offset buffers, all 96 tag-bit mismatches, duplicate and zero identities, wrong profile on identical bytes, invalid lengths, nulls and output preservation. A shortened validation loop missed a duplicate involving the last tag before the last tag's bit tests ran. Correcting the expected stage and isolating the comparison in a separate mutant yielded 19 kills per architecture, zero survivors and successful restored runs on sanitized x64 and QEMU AArch64. The freestanding Windows-target ARM64 object has one external definition and no undefined symbols. No WDK link, driver runtime or device acceptance.

| Evidence | SHA-256 |
| --- | --- |
| residency.c | `5d3852b542a008e45d441291b66874eef1e35ca677e29cba29d467130f66f75f` |
| matrix.c | `e4db074b8611efb17700d06661b73f2b1db70e5d636e5427f4bae94f3f87e2ec` |
| oracle | `473e1739640bd5dc1abf2220b897f4b62304e80822e70d90f4a7373cdf5f02fc` |
| ELF | `165b9078678e032db10fe3dfa892972fcc4423315537cc34330612c6aa304f03` |
| COFF | `cb8ea2e236567c95ea2148d678ae70947ca65e6fe6b19e128a991a77f9c6cb13` |
| Public stdout | `c5f72b3d6b8ee84ebbae2fbd8b565c1b3ca022086dd81637453e470e79676d86` |
| Private stdout | `71c9cef9fe704a9057e89d6869e4d709c22f1bc9349d0f2cdbbfca2e48396180` |
