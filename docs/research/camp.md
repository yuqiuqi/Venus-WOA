# C01–C06 | Camera control bus resources in CAMP

**Both camera control interface (CCI) interrupt numbers occur in CAMP. Neither CCI register interval intersects any of its six fixed memory descriptors.** Matching only the interrupt would therefore leave the driver without evidence for the corresponding register resource. This concerns the shared Venus/Haydn reference DSDT. Installed resources, alternate providers and firmware mediation remain unknown.

## Comparison

The [four slot projections](camera.md) put slots 0 and 1 under CCI0 and slots 2 and 3 under CCI1. The replay checks the inherited GICv3 parent, SPI type and rising flag, the SoC identity translation and the named registers and interrupts. Add 32 to each SPI per the [GIC source](spmi.md). The two additional rows are numerical controls. CPAS contributes its first memory region and its node's camnoc interrupt, with no assertion that the interrupt belongs to that particular region.

| DT reference | Start (hex), each 4096 bytes | SPI | Compared ID | Equal memory descriptor | Equal interrupt number |
| --- | --- | ---: | ---: | --- | --- |
| CCI0 | 0AC4F000 | 460 | 492 | No | Yes |
| CCI1 | 0AC50000 | 271 | 303 | No | Yes |
| CPAS top | 0AC40000 | 459 | 491 | Yes | Yes |
| CPAS CDM0 | 0AC4D000 | 461 | 493 | Yes | No |

The [CAMP device](audio-radio.md) has HID QCOM1A32. Its _CRS method returns a single template. Re-encoding its iASL projection gives the exact 119 bytes at unique DSDT offset 0x13721. The writable regions start at 0AC40000, 0AC22000, 0AC4A000, 0AC4B000, 0AC4C000 and 0AC4D000 hex. All lengths are 0x1000 except the second at 0xB400. The five active-high exclusive edge consumer numbers are 492, 303, 683, 682 and 491. Compare unordered membership. The descriptors give no pairing between memory and interrupts. No role is inferred for the remaining numbers.

[MiCode CCI](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/drivers/cam_sensor_module/cam_cci/cam_cci_soc.c#L370-L381) uses the first register mapping at lines 18 and 106 and requests platform resources with its interrupt handler at 370–381. The [resource utility](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/drivers/cam_utils/cam_soc_util.c#L1246-L1297) looks up memory and IRQ resources by name. See also lines 1534–1586. These Android dependencies motivate checking both resource types. They cannot specify how a Windows driver obtains them. Require an authorized Venus resource map, actual ownership and routing, Windows interface contract and sensor identities before binding.

## Detached comparator

[venus_camp_compare](../../platform_checks/camp/camp.c) accepts a readable span of exactly 119 bytes. Its narrow profile requires six writable Memory32Fixed entries with positive lengths, disjoint half-open ranges within 32 bits, five distinct single-interrupt descriptors shaped as above with IDs 32–1019 and the two-byte end tag with zero checksum byte. These constraints apply to this study only. Null, malformed or unsupported inputs return −1. For row i starting at zero, bit i denotes an exact window, bit i+4 any nonexact overlap including containment and bit i+8 interrupt membership. Two adjacent smaller descriptors do not constitute one exact descriptor. The reference result 0x70C has exact windows for rows 2 and 3 and numbers for rows 0–2. No result permits device access.

## Reproduce

Use a trusted checkout, Linux x64, Python 3.12.16, GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13. Private mode also needs iASL 20250404. Use the [button audit inputs](buttons.md) for SAMPLES and MERGED. Put exact Git blobs cam_cci_soc.c (fde91ad134599779c0aec518e834b814c8274b42) and cam_soc_util.c (db2dd9dd77f2b968e3bab8be1f784ab81d5950c8) in CAMERA and [irq-gic-v3.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/irqchip/irq-gic-v3.c#L1649-L1656) (3de351e66ee844f8ac0f9d25be6f36cbd2ac2770) in GIC. These three GPL-2.0-only files supply text evidence only. No upstream source, board tables or compiled payloads are published.

```sh
python3 -B -m platform_checks.camp.replay
python3 -B -m platform_checks.camp.replay --private SAMPLES MERGED CAMERA GIC
```

The initial compile failed without the provider. The Python oracle uses inclusive endpoints, sorted ranges and descriptor reconstruction. The C comparator uses exclusive ends and pairwise checks. The 3,272 public cases include truncations, all single bit changes to one valid template, IRQ permutations, adjacency, wrap and 512 seeded interval samples. Private mode adds the reference descriptor, rejects 84 altered tree projections and checks three truncated source inputs. Both modes matched on instrumented x64 Linux and QEMU AArch64 Linux. All 20 disposable mutations produced the expected mismatch exit on both architectures with zero survivors. Clean execution repeated after restoration.

The initial ELF pins were empty. The first COFF symbol check expected just one definition. Inspection found one text definition plus two compiler-generated read-only constants. The final replay requires all three exact names and types and zero undefined symbols. This freestanding object is outside the [65-provider snapshot](signatures.md). No WDK link, Windows runtime, SM8350 emulation, firmware execution or physical verification occurred.

| File or output | SHA-256 |
| --- | --- |
| camp.c | b6550e40458da0168849cbcb641c065e437057b5ee8d554015f1658f90e8e797 |
| matrix.c | 3ff0917dea539a282f8fb3de5c3675e4d20852dada8a8d0c6fa13f2201244dbc |
| replay.py | 693f03551c9afb021895044537bc2d5c2e34c226b5b0b6e45dd6b754f2162a26 |
| Public oracle | ff84a4d9c625ce29ddd5030ef893b4c516e80e922d657fba5b3746d369e3e588 |
| Private oracle | e3afc9253595c66be6214bda925d5dd6b54764e9f3a2cc743c9d5c7104ffcc94 |
| Public Linux ARM64 ELF | d5f467a7345584c18616deb91fa6d21a14f408d1b755f2dd60b39e56b3553adc |
| Private Linux ARM64 ELF | 8270dfa203d75debeb17404c2b41a743576e403901897dca37d7412f5944ef37 |
| Windows ARM64 COFF | 4986b8c6ef45ed47f26447aadd03f08b12e2f2bac6c4284ef4e12af43220ed39 |
| Public stdout | b7c736063567bb897e87a02c81bd1f8c51e671cd1696e3cb023460fd7a352b5c |
| Private stdout | 4129bd754e8b75aa180345dd1669f90d90ec17a8947638485140d9f9d03c974e |
