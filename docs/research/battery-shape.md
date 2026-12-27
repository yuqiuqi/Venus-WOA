# P01 | Distinguishing a battery model reply from a scalar

**The same 24 bytes can mean two different charge readings.** With owner 32778, type 1, opcode 48, property 17, value 777 and result zero, MiCode's getter map indicates design charge. Linux's SM8350 map indicates last full charge. Both pass a length and status check. This makes a source-independent health calculation unsafe. Property 18 also changes shape between the profiles.

## Evidence

Use the four [wired source pins and GPL-2.0-only provenance](wired.md#evidence) and the [board and service caveats](battery-response.md). Only original logic and synthetic data are included. The column numbers are property IDs for the battery service alone.

| Local field | Getter | MiCode Venus (profile 1) | Linux SM8350 (profile 2) |
| --- | --- | --- | --- |
| 1 | Design charge | 17 | 16 |
| 2 | Full charge | 18 | 17 |
| 3 | Model name | 19 | 18 |
| 4 | Average time to full | 20 | 19 |
| 5 | Average time to empty | 21 | 20 |

- [MiCode](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L855-L874) lines 53, 100–126, 255–273 and 416–420 establish the field size, IDs, layouts and getter map. With model storage available the response path at 855–874 checks the model length before the ordinary scalar branch. That length branch does not compare the model property ID. See also 1533–1534 and 4098–4100.
- [Linux](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L1391-L1415) lines 20, 65–69, 148–159 and 442–446 give the corresponding declarations. Lines 1381–1415 branch on the property before checking the payload length. Lines 1459–1473 dispatch these five properties. The replay checks pinned text markers and maps. Branch interpretation comes from reading the source.

## Detached contract

The [function](../../platform_checks/model/model.c) takes the profile, expected local field, readable byte span and exact length. The caller must independently establish firmware profile, channel, inbound direction, single pending query, session continuity, freshness and correlation. Never select a profile by trying both. The helper cannot recognize replay or authenticate these assumptions.

Require four little-endian words giving owner, type, opcode and the mapped property. Return 0 for an eight-byte scalar payload with a zero second word. The first word is opaque. Return 1 for a 128-byte model payload with a nonempty sequence of nonzero bytes followed by one or more zeros and no further nonzero bytes. This deliberately strict padding policy may reject a source-accepted reply. It imposes no character encoding. Return −1 otherwise. The function exposes no model text, measurement, trust decision or command. A match establishes shape only. Actual units, identity, gauge calibration, cache validity and Windows reporting remain unknown.

## Reverse review

Run from the trusted checkout with Python 3.12.16, GCC 14.2.0, Clang/LLVM and LLD 19.1.7, QEMU user 10.0.13 on Linux x64. The second command takes the four exact local text inputs named in the wired report. Keep these files private.

```sh
python3 -B -m platform_checks.model.replay
python3 -B -m platform_checks.model.replay --private WIRED_SOURCES
```

The initial compile failed on the missing provider. The table oracle uses explicit source IDs and a byte partition independently of C offset arithmetic and scanning. Of 5,684 rows, 3,102 reject, 288 match scalar shape and 2,294 match string shape. Rows include duplicates, every bit flip in ten baseline replies, truncations, extension, cross-profile and field substitutions, all terminator positions and 512 seeded arbitrary frames. Nonzero changes to model contents often preserve shape. Separate checks cover null and extreme lengths.

Linux x64 with undefined behavior, bounds and object-size instrumentation and QEMU AArch64 Linux both matched the oracle and killed all 15 mutants with the expected mismatch exit. Zero survived. Clean execution repeated after restoration. Ten altered source inputs were rejected. Initial unpopulated artifact pins stopped at ELF and COFF respectively before recording the following reproducible digests.

| Item | SHA-256 |
| --- | --- |
| model.c | cb688a748b2d77fe7607a8414426b9171027e712a673a315217b1b2e9936587a |
| matrix.c | 710fed689d91bf66f8a81d748654bf066a4038db2f485f5d5b93c5e60ee98bdf |
| replay.py | 0c6de0591d1cf6b8c757269946ac9b7b129738a23a4ea5e903be51b7e33e8972 |
| oracle.inc | d39a0fab3faccfe6abc32d4c49650b3afd036c89b2856bb2c80deab6f4744185 |
| AArch64 Linux ELF | 059878a8613df05aa8ea4b7c22eabe88174fb2a92fdb27950aeb9e2be6f91a4b |
| Windows ARM64 COFF | 120378d42d629938278f74699d071f04d6f5a0f6536a1313a16e2d32b0ca421f |
| Public stdout | 194369671ce5377c1263f605fdb3d5d26326c3e738e4c7e689ab252bcec989b1 |
| With source checks | 3a2f22eae13ca79074dc62d761fe531369e799b3b81afb14d813b77cd3b0bcc7 |

The standalone freestanding COFF object defines venus_battery_shape with no undefined symbols. This separate experiment leaves the [65-provider snapshot](signatures.md) unchanged. No WDK link, Windows execution, SM8350 simulation, charging operation or physical verification occurred.
