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
- [Linux](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L1391-L1415) lines 20, 65–69, 148–159 and 442–446 give the corresponding declarations. Given a complete header, lines 1381–1415 reject a payload shorter than four bytes before reading the property. The property then selects the exact payload length check. Lines 1459–1473 dispatch these five properties. The replay checks pinned text markers and maps. Branch interpretation comes from reading the source.

## Detached contract

The [function](../../platform_checks/model/model.c) takes the profile, expected local field, readable byte span and exact length. The caller must independently establish firmware profile, channel, inbound direction, single pending query, session continuity, freshness and correlation. Never select a profile by trying both. The helper cannot recognize replay or authenticate these assumptions.

Require four little-endian words giving owner, type, opcode and the mapped property. Return 0 for an eight-byte scalar payload with a zero second word. The first word is opaque. Return 1 for a 128-byte model payload with a nonempty sequence of nonzero bytes followed by one or more zeros and no further nonzero bytes. This deliberately strict padding policy may reject a source-accepted reply. It imposes no character encoding. Return −1 otherwise. The function exposes no model text, measurement, trust decision or command. A match establishes shape only. Actual units, identity, gauge calibration, cache validity and Windows reporting remain unknown.

## Reverse review

Run from the trusted checkout with Python 3.12.16, GCC 14.2.0, Clang/LLVM and LLD 19.1.7, QEMU user 10.0.13 on Linux x64. The second command takes the four exact local text inputs named in the wired report. Keep these files private.

```sh
python3 -B -m platform_checks.model.replay
python3 -B -m platform_checks.model.replay --private WIRED_SOURCES
```

The initial compile failed on the missing provider. The table oracle uses explicit source IDs and a byte partition independently of C offset arithmetic and scanning. Of 5,688 rows, 3,106 reject, 288 match scalar shape and 2,294 match string shape. Rows include duplicates, every bit flip in ten baseline replies, truncations, extension, cross-profile and field substitutions, all terminator positions and 512 seeded arbitrary frames. Nonzero changes to model contents often preserve shape. Separate checks cover null and extreme lengths.

Linux x64 with undefined behavior, bounds and object-size instrumentation and QEMU AArch64 Linux both matched the oracle and killed all 18 mutants with the expected mismatch exit. Zero survived on the final corpus. Review reproduced two surviving guard deletions on the initial 5,684-row host run. Invalid selectors had also mismatched the property. Added scalar witnesses for field 0 and field 6 paired with properties 16 and 22 in profile 1 and 15 and 21 in profile 2. Each now fails specifically when its bound is deleted. The revised oracle changed the test ELF digest as expected. The provider and COFF are unchanged. Clean execution repeated after restoration. Review also found that the text audit accepted removal of the Linux minimum payload check. The revised audit requires that check and the early return before the property read. It rejected all eleven altered source inputs. Initial unpopulated artifact pins stopped at ELF and COFF respectively before recording the following reproducible digests.

| Item | SHA-256 |
| --- | --- |
| model.c | cb688a748b2d77fe7607a8414426b9171027e712a673a315217b1b2e9936587a |
| matrix.c | 710fed689d91bf66f8a81d748654bf066a4038db2f485f5d5b93c5e60ee98bdf |
| replay.py | dab76001f701a8141424b636e04552755b02bff348d8bf9ade5b7eebcd85fe18 |
| oracle.inc | 81dc87ca1843cf4e61053bf2dc712957de8566c54dc2fb72f6f1c601f81396fe |
| AArch64 Linux ELF | 1cdc2abcc030b3fcc99aea449042d3de561b582b51d63b580aa409b2bd25b454 |
| Windows ARM64 COFF | 120378d42d629938278f74699d071f04d6f5a0f6536a1313a16e2d32b0ca421f |
| Public stdout | 764b8b88aef28e79c6fd6ef34615dddd99fafd91e3523f2a1355fbd85b8e0fcd |
| With source checks | 70ad8587a8e175039d43f489b040a41ff5938232569f76246028d8f1be499874 |

The standalone freestanding COFF object defines venus_battery_shape with no undefined symbols. This separate experiment leaves the [65-provider snapshot](signatures.md) unchanged. No WDK link, Windows execution, SM8350 simulation, charging operation or physical verification occurred.
