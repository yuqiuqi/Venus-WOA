# S07 | Controller identity and child order

**Keep haptic binding blocked.** Six IDs occur under two different providers. The pinned trees agree on the contents of every selected child when keyed by provider and ID. They disagree on enumeration order. Neither an ID alone nor a row number identifies an actuator.

| Selected parent | Raw overlay 27 and Aloha Android DTB | Each of three offline merges |
| --- | --- | --- |
| PM8350B HV haptics, register bases 0xf000, 0xf100, 0xf200 | 0 through 5 | 5 through 0 |
| AW8697, I2C controller at 0x998000, address 0x5a | 0 through 9 | 9 through 0 |

Both nodes declare status ok. Only the selected direct effect children are compared. The PMIC SoundWire register child is excluded. The [overlay and reference pins](../../tools/ufs.py) and [OS2.0.6.0.UKBCNXM merged hashes](../../tools/boot.py) identify five views, three derived from the same overlay. No installed tree or Android probe was observed.

## Why order matters

At MiCode revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69, the PMIC consumer [reads an explicit ID](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/qcom-hv-haptics.c#L3110) and [searches by ID](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/qcom-hv-haptics.c#L1920-L1926). The AW consumer [collects records in child order](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/aw8697_haptic/aw8697.c#L2879-L2892) and [uses an index for one timing lookup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/misc/aw8697_haptic/aw8697.c#L3084-L3089). All ten AW child positions change in these offline merges. Matching property maps cannot establish which ordering reaches that consumer or whether any runtime timing differs.

The PMIC source (Git blob 9b2b042a0f95644d2693ecc37fe2388a084e8c4a, GPL-2.0-only) and AW source (f2e184156c76532a409b3be31876e9eb52a4731d, GPL-2.0-or-later header, GPL v2 module declaration) inform interpretation only. This original comparison ships no driver code from those sources, device trees, waveforms or tuning values.

## Reproduce

Run `python3 -B -m tools.haptic` with Python 3.12.16, GCC 14.2.0, Clang/LLD/LLVM 19.1.7 and QEMU user 10.0.13 on Linux x64. Authorized local inputs add `--private SAMPLES MERGED` with SAMPLES containing stock-selective/dtbo.img and venus-android.dtb and MERGED containing m0.dtb through m2.dtb. The Python reader checks order separately and interns full child property dictionaries in one namespace. Only provider, ID and opaque equality labels enter the C matrix. The C result compares unordered inventories, with -1 for malformed keys or size and a difference bit per key. It deliberately cannot establish order equivalence.

The dictionary oracle covers 3,845 synthetic pairs including seed 8697 permutations, duplicates, field bit flips and two invalid slot aliases on each side. Private replay adds four comparisons. Nine malformed tree cases and a changed child test cover the extractor. A relaxed provider mutant initially survived because bit flips missed provider 2 at AW slot zero. Replacing that row with (2, 0) or (0, 6) exercises aliases. The new invalid case also masked a length mutant until length tests used the known valid reversed pair. Both suites now kill nine of nine mutants on sanitized x64 and Linux ARM64 user emulation and rerun the restored source.

| SHA-256 | Value |
| --- | --- |
| C source | 87089c10451b17ee7ae60bba96a5248d6d7994fdb38346b7642735334c354534 |
| Public generated corpus | b4c4885135965c86f8b1fa3bbeca39bce4018a0f4bb2e7ce1812c7cdcb2811e6 |
| Private generated corpus | 4c4d0910d3805fe0aa7749d467a901dfbc0f445deb907eff994096d68ac9e824 |
| ARM64 COFF helper | 0d8edd59c023ba7f2a4ce8b9a6b86cc758ba5450d7424fda33396319cc6c2116 |

The object requires __security_cookie and __security_check_cookie. Preserve compiler protections and require a supported WDK link environment. S07 still needs verified effective child order, controller ownership, ACPI transport and interrupts, authorized actuator calibration, profile and safety limits. No actuator commands, Windows driver build, Windows execution or physical testing. [Ledger](../offline-ledger.tsv) unchanged.
