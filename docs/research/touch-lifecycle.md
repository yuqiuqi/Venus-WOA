# V04 | Early callbacks and synchronous teardown

**Do not wait for the start call to return before preparing callback state.** The [offline checker](../../validation/vhf/life.c) accepts a ready callback, one report submission and a feature operation entirely inside the start interval. It rejects a cleanup observed during an outstanding operation. It never starts, deletes or submits anything to Windows.

## Evidence and contrary guidance

* Microsoft [VhfCreate](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nf-vhf-vhfcreate) and [VhfStart](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nf-vhf-vhfstart) distinguish creation from starting callbacks. Callbacks can occur before start returns, including calls to complete an operation or submit a report. The [driver-managed ready contract](touch-delivery.md) limits each ready credit to one submission.
* [VhfDelete](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nf-vhf-vhfdelete) explicitly reserves FALSE and requires synchronous deletion with Wait TRUE at PASSIVE_LEVEL. Deletion can occur without a prior start. Cleanup can run on the deleting thread. A future adapter must avoid waiting under a lock required by cleanup.
* [EvtVhfCleanup](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nc-vhf-evt_vhf_cleanup) mentions a FALSE path and the [header annotations](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/vhf.h#L183-L198) also distinguish FALSE. Neither establishes permission to use that path against the explicit deletion restriction. The callback documentation rules out pending asynchronous operations at cleanup and handle use after cleanup returns. Header blob 0a30950998540e2913a94385253ca590d776f04d retains [WDK terms](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE). Only interface observations and original tests are included.

## Local observation format

Supply a fresh trace of 1 through 64 readable host-order 16-bit words after assumed successful creation with cleanup registered. The low byte is the [event number](../../validation/vhf/life.h). High bytes are zero except on the two numbered pairs. These local sequence numbers are independent, start at one and never stand for OS handles.

| Event | Local interpretation |
| --- | --- |
| 1, 2 | Start entry and successful return |
| 3 | One driver-managed ready credit, including early readiness during a submission |
| 4, 5 | Submission and successful return with matching report number |
| 6, 7 | GetFeature dispatch and successful completion observation with matching feature number |
| 8 | Synchronous passive delete entry after all modeled work has drained |
| 9, 10 | Cleanup returned, then synchronous delete returned |

The model allows one operation of each kind at once. Feature processing and input can overlap. It conservatively requires both to finish before deletion begins and excludes new callbacks during deletion. This is a restricted success path. It does not establish that Windows requires this exact ordering. An unused ready credit may lapse. The model omits failed starts, errors, asynchronous deletion, cancellation and lost observations. Never relabel those as successful events. An adapter must independently establish continuity, token identity, status, thread context and quiescence.

Result 1 means an ordered closed trace, 0 an unfinished prefix even at the observation limit, and -1 a rejection. None authorizes freeing resources. A valid order does not establish a safe contact release or recovery policy.

## Exhaustive one-cycle test

Run `python3 -B -m validation.vhf.life > life.log` in the trusted checkout on Linux x64 with Python 3.12.16, GCC 14.2.0, Clang and LLVM 19.1.7, LLD and QEMU user 10.0.13.

The [independent oracle](../../validation/vhf/life.py) fixes start entry first and delete entry, cleanup return and delete return last. Of the middle six positions, ready precedes submit precedes return, and feature dispatch precedes completion. Start return can occupy any position. This gives 6! / (3! × 2!) = 60 linear extensions. Their permutation ranks are computed in Python. The [C test](../../validation/vhf/test_life.c) enumerates every ordering of the ten distinct events and checks membership against these ranks.

Both sanitized Linux x64 and QEMU Linux ARM64 accepted exactly 60 of 3628800 permutations. Each accepted order exercised a fresh [synthetic queue](touch-queue.md) and [mock feature handler](touch-feature.md). The test models dispatch by delaying the handler until event 7, then immediately completing the mock operation. It stops the queue at cleanup with one synthetic finger still down. This tests ordering only. The 1961 additional traces cover prefixes, invalid tags, duplicate and overlapping requests, repeated reports and deletion without start. Separate checks exercise null, zero, 64, 65 and SIZE_MAX. No exhaustiveness claim for longer traces or real concurrency.

The first test lacked the header. The initial mutant blocking early callbacks failed at the 64-word prefix before reaching the expected table check. The harness now expects that first failure and uses unique source contexts for two ambiguous guard mutations. Twenty-one disposable mutants were killed on both targets, zero survived. Restored source and repeated guest digest were checked.

| Input or result | SHA-256 |
| --- | --- |
| life.c | f45d44e13eac4a8616d844540d550a28accf8081784efa1e0378e167835db95c |
| life.h | d703fadf546781bf37f4f912871b71779c0d39ed4c861d1333908f97ab2657d1 |
| life.py | d749cac9b8bb59c830d1a147dd88dcd02bf9d47f0cd0e82ae7dfc736f956163d |
| test_life.c | e648c7db1c76db92cb2834d23335985389d982ecce25cd1dfb49e914c0ec8cd0 |
| Accepted ranks | 958c30c82df73dc57fe0e0b15b4c1baa40d4da7594ccd648b1a77ac80ec275dc |
| Additional traces | 43c8f28c572d4609d75a714df093d31d62656994f181f85e3f898d7469068f2b |
| Linux ARM64 ELF | 60ff2b82a09aae350638d75e5aae94931b12484facb638b736bc53df1b22ceec |
| Freestanding ARM64 COFF | 9ca0f178c1c14f4446d32ca2dedd9da499292d3285fd9bb0d0742b6a6e597045 |
| life.log | 77e5f604cc7dcaf92519941463d631f1f4adb9b594fdd935b92b22083cddb4bc |

Only the checker was cross-compiled for Windows. It defines venus_life and has no unresolved external symbols. No WDK build, Windows execution, device creation or physical test. [Board transport and coordinate conflicts](finger.md) and [fixture geometry](touch-schema.md) remain unresolved.
