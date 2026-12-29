# A01 and A04 | Why a rejected exit still matters

**Keep the diagnostic stop before the first ExitBootServices attempt.**
A failed handoff can already have signaled listeners capable of persistent
effects. A new map key can correct a stale-key failure while leaving a
runtime alignment conflict intact. The same status covers both causes.

## Two independent questions

[UEFI 2.11 §7.4.6](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html#efi-boot-services-exitbootservices)
allows partial shutdown at first exit. After an invalid key the loader
should obtain the latest map and retry, limiting intervening boot service
use to memory allocation services. [Upstream EDK II](https://github.com/tianocore/edk2/commit/e8668d2dee2f001a053d9e50f431e2f1f8165b8b)
documents the one-time pre-exit change. The pinned Mu source already
contains that guard. This controls signaling, without proving dispatch.

The [Venus runtime map](runtime-map.md) identifies a log buffer starting
at 0x9fff7000 for eight pages and an info block at 0x9ffff000 for one.
In separate single-entry simulations as type 6, each satisfies the 4 KiB
check and fails the 64 KiB check. Combining them still leaves an unaligned
start. Neither effective build granularity nor internal map is known.

| Simulated map | First result | Second result using current key |
| --- | --- | --- |
| Compliant, stale key | EFI_INVALID_PARAMETER | EFI_SUCCESS |
| Misaligned runtime, stale or current key | EFI_INVALID_PARAMETER | EFI_INVALID_PARAMETER |
| Compliant, current key | EFI_SUCCESS | No further call |

In the first row the exact bodies request BEFORE, timer period zero,
map lock and unlock, FAILURE, then timer period zero, map lock and
unlock, EXIT. The second row ends in another FAILURE instead of EXIT.
An injected timer error leaves these decisions unchanged. The replay
observes requests only. See [watchdog evidence](watchdog-dispatch.md)
for why an armed, independent recovery mechanism remains unproven.

## Source-only storage consequence

Aloha [Venus APRIORI 56](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc#L56)
and [FV declaration 137](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/SurfaceDuo2.fdf#L137)
select EnhancedFatDxe. Inspect the [pinned Mu FAT sources](https://github.com/microsoft/mu_basecore/tree/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/FatPkg/EnhancedFatDxe)
separately from the executable probe.

- Init.c 120–147 registers a per-volume BEFORE callback. Registration
  failure can leave volume installation successful.
- Misc.c 480–519 skips invalid, read-only, disk-error or lock-busy
  volumes. After attempting a flush it disables caching even on error.
- Flush.c 389–414 permits conditional free-space metadata and dirty
  marker updates. DiskCache.c 607–635 handles dirty pages and can
  request FlushBlocks even if no dirty pages were found.

Consequently disabling application logging alone cannot establish
absence of storage effects. A retry cannot rely on a second BEFORE
signal to complete skipped work. No FAT code runs here. Actual listener
installation, volume identity, lock and cache state, downstream media
operations and any effects on Venus remain unknown. Require independently
obtained, authorized evidence of these states and recovery, alongside
attempt-specific key freshness, internal boundaries, effective compiler
flags, timer results and an independent post-handoff marker. A failure
notification alone cannot prove timer restart or restoration.

## Private differential replay

Use detached regular files from Microsoft Mu BaseCore
3ae80f514a7edfb6c3a2e6aa419e65f860be6112, original CRLF bytes,
in one trusted private folder. Mu sources here are BSD-2-Clause-Patent.
The repository contains only original test code and references.

| Input and selected lines | SHA-256 |
| --- | --- |
| [Page.c 2301–2357](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Mem/Page.c#L2301-L2357) | 544c621cff7263653f1eced8be3dc7f71185a93ece08f241f557a73f3c005275 |
| [DxeMain.c 788–878](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/DxeMain/DxeMain.c#L788-L878) | bf96c08f7baae086b4cde0dc7d596b61e541f3c5f305f587358bbfa1ad62698d |

```sh
python3 -B -m unittest discover -s tests -p check_exit_retry.py
python3 -B -m validation.runtime_map.retry /path/to/private-folder
```

The negative suite first failed on the absent module. GCC then rejected a
fixture retaining a local entry address. Static fixture storage fixed its
lifetime. Both checks passed after correction. The probe pins both files
before compiling selected bodies and copyright headers privately. It
reuses the Linux matrix from validation/watch/dispatch.py. Every service
is simulated with local state, integer status tokens or a no-op.

The independent record.c oracle checks page residues against the Mu byte
checks. Each little-endian target covers 16 types, 16 start positions
from 0x9fff0000, lengths 1–16 pages, two granularities, two first-key
states and two timer outcomes. The synthetic map has one internal entry,
with type statistics modeled from Page.c 36–54. Each of 32,768 scenarios
allows one retry only after rejection. No map regeneration, listener,
real firmware ABI, Windows loader or physical operation is modeled.

GCC 14.2.0 with undefined behavior checks on Linux x64 and Clang/LLD
19.1.7 under QEMU AArch64 user mode 10.0.13 agreed. Both detected
reversed key equality and incorrect exclusive end (exit 2), repeated
BEFORE and wrong timer period (3), and missing runtime transition (4).
Five killed, zero survived on each. Restored binaries reproduced locally.

- x64 SHA-256 600809b529fcbb46f26fbafd935d14e0d7cfb76f88c39c3e64a45ff11ebc8260
- ARM64 SHA-256 ef013b71185dd973fc7617ffd9f5e21d415262217558e1968f3782763213911a

Windows build and runtime remain outside this replay. All physical
rows remain NOT_TESTED.
