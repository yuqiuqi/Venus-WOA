# A03 and A01 | DDR overlaps and missing capacity evidence

**Keep RAM population and usable capacity unknown.** The three merged stock trees have a zero base and zero length in the memory node. The Android reference has two nonempty spans, but a reference DTB cannot identify installed RAM. The source map has two internal overlaps and disagrees with Android reservations. None of these declarations is an installed UEFI memory map.

## Evidence scope

The [Venus source](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c#L8-L60) at b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e is Git blob f0bb1bb2d8d0ff242dd605fff705030f09474a8b. The [upstream license](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/LICENSE) has two-clause BSD terms. The checker uses the [existing five source identities and selection checks](display-reservation.md). No vendor sources, generated maps or firmware are bundled.

The audit reads only the delimited DDR section after hash verification. It examines both alternatives of USE_MEMORY_FOR_SERIAL_OUTPUT. The equal-to-one branch has 41 descriptors including 15 conventional candidates. The other branch has 39 including 14. The candidate filter requires all three source labels AddMem, SYS_MEM and Conv. It excludes NoHob and non-system-memory rows, even if they carry Conv. This is a source comparison without preprocessing or HOB execution.

All ranges below exclude the end. The same two internal intersections occur in each branch.

| Source pair | Intersection | MiB |
| --- | --- | ---: |
| HLOS1 and RAM Partition | [0x80600000, 0x80700000) | 1 |
| Two RAM Partition entries | [0x140000000, 0x141A00000) | 26 |

The second overlap is above 4 GiB. A 32-bit truncation would lose its actual location. Summing descriptor lengths directly counts these bytes twice.

## Fixed Android reservations

The [pinned Android and three stock-derived trees](boot-trace.md) agree on the 21 nonempty, correctly sized fixed ranges and their no-map flags. Nineteen carry no-map. Within those 19, four pairwise intersections with conventional candidates collapse into three disjoint ranges.

| Android no-map region | Intersection after union | MiB |
| --- | --- | ---: |
| XBL and AOP | [0x80600000, 0x80760000) | 1.375 |
| CDSP secure heap | [0x80C00000, 0x82480000) | 24.5 |
| Modem | [0x9B800000, 0x9F000000) | 56 |

The union covers **85,852,160 bytes (81.875 MiB)**. An independent sweep of consecutive boundary segments checks the union length. The first row already includes the HLOS1 overlap. Never add the two tables to infer lost or available RAM. The declarations reflect different environments and potentially different lifetimes. They do not demonstrate simultaneous use, corruption or permission to reclaim anything.

Each tree also has 12 size-only children, five with neither reg nor size, two zero-sized demura entries and one short disp_rdump entry. Its eight-byte reg cannot encode the required two address cells and two size cells. The checker tracks these exclusions explicitly. It never fills missing addresses from node names. This result excludes dynamic allocation, other reservation mechanisms, bootloader fixups and installed policy. Resolving it requires version-matched, authorized evidence of RAM population, handoff descriptors, final UEFI allocations, and firmware and coprocessor ownership across boot and resume.

## Reproduction

Use the [trusted Linux x64 setup](accessory.md). Run `python3 -B -m audits.ddr.replay` for the synthetic checker. Append `--private SAMPLES MERGED SOURCE` with the [display reservation inputs](display-reservation.md) for the source and tree audit. The two JSON lines describe the alternative branches. Twenty-eight private negative cases perturb cell width, translation, memory tuples, malformed lengths, zero spans, wraparound and no-map encoding.

The separate C primitive accepts two pairs of unsigned 64-bit start and length values. Zero lengths and final bytes outside the address space return -1. Bit 0 means overlap, bit 1 means the first contains the second and bit 2 means the reverse. Equal spans set all bits. Adjacent spans give zero. A last byte of UINT64_MAX is valid. The Python source analysis uses arbitrary-precision half-open endpoints. The C primitive is tested on synthetic inputs only.

The first test failed to link before implementation. Removing the second zero-length guard initially survived because a nonzero start triggered the overflow guard instead. Adding the zero-start reproducer killed that mutation. Both sanitized Linux x64 and QEMU user AArch64 then passed 4,096 small pairs and their 4,096 high-address translations against explicit set membership, plus overflow, zero-length and wide-range cases. All 11 mutants failed at the intended assertions and restoration reproduced the guest executable. The freestanding Windows-target object has one external definition and no unresolved symbols. No WDK build, installed map, Windows runtime or hardware verification occurred.

| Item | SHA-256 |
| --- | --- |
| C primitive | ee9e6eb2a2860ee9ad3733d7b49efa445a12eb109f70a1fd9ea2711647ac31b5 |
| Matrix | 498b5ca8ecd50db89088e66380b81c863c7186d06f077056a1e277da23782ce6 |
| Linux ARM64 ELF | d686dabe3e2ae293f0be7c683370fa0f669491d177cc6e54e938e8abcc35f5a2 |
| Windows-target ARM64 COFF | 77578df4631d59d7c8397e13ef72e2d0cd57185eb9977d3ebf46073f29cf2adb |
| Public stdout | 39d201628f2d82e3cdd324bf5c4806b9e65cd9047dccebc30c72b3692db72ca1 |
| Private stdout | ea439641066b3d12a5c88bfea21c75ff6f0f9f5dda50b984731c27b7f3feaa6c |
