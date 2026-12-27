# V06 | Graphics resource containment and duplicate coverage

The reference GPU0 memory descriptors cover the entire GPU clock interval twice. A first-match search would lose that distinction. The primary graphics window also ends 4,080 bytes before the corresponding device-tree interval ends. Neither result specifies which component owns the registers.

## What the declarations show

The [replay](../../contracts/adreno/replay.py) uses the [video evidence inputs](video.md) and the [GPU0 identity and revision checks](platform-profile.md). It compares the 102 raw AML bytes at offset 46819 against a separate field encoder. In the shared DSDT, positions 6–14 of ABUF line up with nine GRAPHICS labels in the AINF package returned by RESI. Position is a static inference. It does not establish how the installed driver interprets the package.

| Position | Label | Base or GSI | Byte count | Comparison |
| --- | --- | --- | --- | --- |
| 6 | GFX_REGS | 0x03D00000 | 0x3F010 | KGSL and upstream use 0x40000 |
| 7 | GFX_REG_CONT | 0x03D60000 | 0x3F000 | Contains GMU, clock, cx_dbgc and isense_cntl ranges |
| 8 | GFX_INTERRUPT | 332 | | SPI 300 plus 32 |
| 9 | GFX_LPAC_INTERRUPT | 333 | | Neither GMU interrupt |
| 10 | GPU_PDC_SEQ_MEM | 0x0B290000 | 0x10000 | Same interval as GMU PDC configuration |
| 11 | GPU_PDC_REGS | 0x0B490000 | 0x10000 | No equal interval among the selected KGSL, GMU and clock entries |
| 12 | GPU_CC | 0x03D90000 | 0x9000 | Same interval as clock controller, inside position 7 |
| 13 | GPU_RSCC | 0x03DE0000 | 0x10000 | Same interval as KGSL rscc |
| 14 | GPU_RPMH_CPRF | 0x0C200000 | 0xFFFF | Retain the declared length |

All four pinned device trees put the GMU at **0x03D6A000** by reg despite the unit address 3d69000. Its length 0x34000 extends to 0x03D9E000 exclusive. The clock interval lies inside this range. The primary KGSL interval extends to 0x03D40000 exclusive. Position 6 ends at 0x03D3F010 exclusive. No extension or truncation is justified.

The separate [Linux v6.18 SM8350 include](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L2033-L2178) declares BSD-3-Clause. Only numeric observations and original checks are included. This generic SoC reference places rscc under GMU and includes cx_mem at 0x03D9E000 for 0x1000 bytes, filling the remainder of position 7 after the GMU interval. Its GPU node is disabled in the include. The check reads selected lines from the pinned source without applying board overrides.

The Android reference and three merged trees use level-high GMU SPIs 304 and 305, corresponding to GSIs 336 and 337 under the usual GIC offset. The selected upstream entries agree. The four trees resolve user, LPAC, secure and GMU tuples to the SMMU at 0x03DA0000 with first cells 0, 1, 2 and 5 and second cell 0x400. Linux lists 0 and 1 for GPU and 5 for GMU with the same second cell. Matching numeric tuples do not prove context ownership or an installed Windows DMA route.

## Replay and limits

Run `python3 -B -m contracts.adreno.replay` on the [pinned Linux setup](accessory.md). Add `--private SAMPLES MERGED SOURCE` with the trusted video inputs and a directory containing sm8350.dtsi at Git blob fc4ce9d4977e811c993291a3b5c8ed477b69c75e. The private run rejected one label change, two upstream changes and nine changes per tree.

The [C comparator](../../contracts/adreno/adreno.c) accepts one to seven readable base and length pairs and a single query, all in 32-bit byte addresses and counts. Null arrays, invalid counts, empty spans and wrap return −1, including malformed later rows. Bits 0–6 indicate full containment by each individual row. Bits 8–14 indicate partial intersection. Zero indicates disjoint ranges. In memory order above the clock query returns 0x12 and the GMU query returns 0x1002. No union, owner or hardware permission is inferred.

The first replay lacked the helper. After implementation the last-row deletion mutant failed at malformed-input stage 1 before reaching the expected interval stage 2. Correcting that expectation and rerunning the full matrix killed all 12 mutants on each target. The intact matrix tests eight invalid inputs, 221 projection and endpoint cases against half-open interval arithmetic and 2,744 small-range cases against byte membership, including duplicates and the final 32-bit byte. Restoring the source reproduced the guest hash.

| SHA-256 | Digest |
| --- | --- |
| adreno.c | `982c9f047c5530b8f0bdf13a7971fed6a96d3ea9ca8e1ef80768a31cd51eb1fe` |
| Linux AArch64 test ELF | `ce02b2976f7ebf723c23a7c9ace2d24a30b8782855c6b30248aafdf0894a1389` |
| Windows ARM64 freestanding COFF | `b33623fc54609a24481ab5836d02a57552d18febcf5b5a3642eac3a2ae9b35bf` |

Linux x64 used GCC 14.2.0 with undefined behavior, bounds and object-size checks. AArch64 used Clang/LLD 19.1.7 and QEMU user 10.0.13. The COFF check requires one defined external venus_adreno_coverage and no undefined symbols. No WDK linking, Windows execution or physical tests occurred. Installed ACPI and IORT, interrupt ownership, active chip revision, authorized register boundaries, GMU lifecycle and a compatible signed WDDM stack remain unresolved.
