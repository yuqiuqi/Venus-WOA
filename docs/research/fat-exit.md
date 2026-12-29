# A01 and A04 | FAT cache state at the first exit attempt

**Cleared dirty flags cannot certify a successful flush.** In the pinned
callback, a failed second FAT copy and a failed final block flush both
leave caching disabled. Only the first of those cases leaves the two
modeled cache groups dirty. Record each request and its result separately.
Keep the [diagnostic stop](diagnostic-boot.md) before the first exit attempt.
A [retry](exit-retry.md) cannot rely on another BEFORE notification.

## Scope and source

The Venus [APRIORI and FV references](exit-retry.md#source-only-storage-consequence)
name EnhancedFatDxe. The following functions come from
[Mu BaseCore 3ae80f514a7edfb6c3a2e6aa419e65f860be6112](https://github.com/microsoft/mu_basecore/tree/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/FatPkg/EnhancedFatDxe)
under BSD-2-Clause-Patent. Use exact Git bytes with CRLF. The
[selector](../../validation/fat_exit/replay.py) checks whole-file SHA-256
before extracting these ranges with their original file notices into a
temporary directory. No third-party files or executables are distributed.

| File and Git blob | Lines | Role |
| --- | --- | --- |
| Misc.c ea625cf123a78cdd480f12587be14ddfbc040c72 | 469–520 | Guard, lock, dispatch, diagnostic branch, cache disable and release |
| Flush.c a6958af0bb619bd604494108bb65c111d5ea016b | 377–415 | Free-space hint, saved marker and cache stages |
| DiskCache.c 9ecb2ea5836ae1ef7de3e971e5fe5feb79f98a71 | 296–353 and 594–636 | Page copies and cache traversal through FlushBlocks |

The [EDK II change](https://github.com/tianocore/edk2/commit/12c5ded287fc142380b0f9efab3b6ac47c2d1067)
explains the callback. These files share ancestry with
[EDK II](https://github.com/tianocore/edk2/tree/1a728ad4174f8991226408e650b01080d2f56757/FatPkg/EnhancedFatDxe).
[UEFI media protocols](https://uefi.org/specs/UEFI/2.11/13_Protocols_Media_Access.html)
distinguish file and block flushes. Even the upstream
[SCSI example](https://github.com/tianocore/edk2/blob/1a728ad4174f8991226408e650b01080d2f56757/MdeModulePkg/Bus/Scsi/ScsiDiskDxe/ScsiDisk.c#L989-L997)
can return success immediately. No Venus lower-layer selection follows.

A read-only file handle cannot establish the volume ReadOnly field.
Init.c 123–147 attempts event registration per volume. ReadWrite.c
496–510 marks files dirty for data writes. DiskCache.c 380–402 can evict
an already dirty page on a cache miss. Flush.c 149–160 can return success
from close after cleanup regardless of its result. Init.c 405–416 preserves
the original marker, which may itself indicate a dirty volume. These are
source observations outside the executed functions.

## Recording contract

The [original client](../../validation/fat_exit/probe.c) provides synthetic
C fields, one tag per group and a FAT32 token. Each digit is one call in
order. 1 attempts the lock, 2 requests the free-space hint update, 3 requests
the saved marker, 4 and 5 represent distinct FAT page copies, 6 represents
the data page, 7 requests a block flush and 8 releases the lock. Event
numbers and offsets are local tokens. Every service ends in memory.
The marker stub does not itself dirty a page. The dirty fixture seeds both
cache groups independently of that service. Page requests stop at
CacheFatDiskIo, before dirty-block selection or lower-layer I/O. The
recorders return injected statuses without modeling other side effects
such as latching DiskError. The error column records entry into the callback
debug branch, independent of whether firmware emits logs.

| Input or injected error | Trace | Remaining dirty flags | Error branch |
| --- | --- | --- | --- |
| Clean, writable | 178 | None | No |
| Dirty, two copies | 12345678 | None | No |
| Hint request | 128 | Metadata, FAT, data | Yes |
| Marker request | 1238 | FAT, data | Yes |
| First copy | 12348 | FAT, data | Yes |
| Second copy | 123458 | FAT, data | Yes |
| Data | 1234568 | Data | Yes |
| Block flush | 12345678 | None | Yes |

All eight rows disable caching before unlock. Extra controls omit the hint
for either an invalid hint or zero position, and omit the second copy for
one FAT. Null context, wrong signature, invalid volume, read-only media
and prior disk error make no requests. Lock contention only attempts the
lock and takes a warning branch. None of those six guards disables caching.

## Offline replay

Use a trusted Linux x64 checkout with Python 3.12.16, GCC 14.2.0 with
undefined-behavior checks, Clang and LLD 19.1.7 and QEMU user 10.0.13.
Place the three reviewed files in a private directory. Missing inputs
leave this replay unrun.

    python3 -B -m validation.fat_exit.replay PRIVATE_DIRECTORY

The initial client lacked selected.inc. Adding diagnostic counters exposed
a missing DEBUG_INFO token in the compiled read branch. The adapter now
rejects that unexpected level. Review found an exit-code collision. A disposable signed overflow returned
1 under UBSan, the original guard mismatch code. The revised harness
accepts only silent expected outcomes with mismatch codes 41 through 52.
It rejects code 1 and a diagnostic paired with an otherwise expected 41.
Seventeen scenarios passed on both targets.
Three one-byte truncations were rejected. Eight disposable mutants were
killed on each target, zero survived. They change the media guard, cache
disable, copy count, copy spacing, two hint predicates, copy-error handling
and final status propagation. Clean hashes repeated after restoration.

| SHA-256 | Evidence |
| --- | --- |
| 37b631d55d0ecc688b65acb1f9823d9bc331781c226182810281837edd48d5f7 | Client |
| a6bcee2130a6f06d6d052098d7cc73acad559e7a3a44ae4f51f2b7fdf2f07ea8 | Linux x64 |
| 582d0f8429fba305b01e65f8b3bdfe73239345c16f6c25f6f2e539525dd3fe29 | Linux ARM64 user mode |

Searches included site:github.com/microsoft/mu_basecore FatOnBeforeExitBootServices
CachingDisabled issue, site:uefi.org EFI_BLOCK_IO_PROTOCOL FlushBlocks 2.11,
site:youtube.com venus sm8350 UEFI FAT cache flush and
%E5%B0%8F%E7%B1%B311%20venus%20UEFI%20FAT%20%E5%88%B7%E6%96%B0%20%E7%BC%93%E5%AD%98%20ExitBootServices.
No exact-board demonstration or separate issue could establish deployed
behavior. Require the exact firmware build and dispatch evidence, a
per-volume provider map, initial cache state, lower-layer request and
completion records and independent storage isolation before reconsidering
entry. No firmware image, WDK driver, Windows runtime or physical device
was exercised.
