# Watchdog evidence before diagnostic boot

Keep the [boot return](boot-return.md), [runtime map](runtime-map.md),
[watchdog route](watchdog-route.md) and [event records](pon-records.md)
gates closed. Even with the generic provider selected, a period readback
cannot certify a successful timer operation. Callback arguments here also
cannot measure elapsed time. This affects recovery evidence for Venus.

## Source and decision

Follow the protocol and call sites separately. The following paths are
relative to [Mu BaseCore 3ae80f5](https://github.com/microsoft/mu_basecore/tree/3ae80f514a7edfb6c3a2e6aa419e65f860be6112)
(BSD-2-Clause-Patent). Line ranges refer to that revision.

| Question | Source | Finding |
| --- | --- | --- |
| Which interval was requested? | MdeModulePkg/Library/UefiBootManagerLib/BmBoot.c 2142–2186 and Core/Dxe/Misc/SetWatchdogTimer.c 49–65 under MdeModulePkg | The caller ignores the results for 300 seconds before StartImage and zero after return and cleanup. The wrapper checks provider presence, converts seconds to 100 ns units and maps provider failure to EFI_DEVICE_ERROR. |
| Which interval was reported? | [WatchdogTimer.h 27–30](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/Protocol/WatchdogTimer.h#L27-L30) and [generic driver](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/WatchdogTimerDxe/WatchdogTimer.c) 55–77, 148–162, 181–195 | The header describes elapsed time greater than the period. This implementation passes its stored period directly. It assigns that field before the timer service returns and reads it back without checking service state. Preserve the discrepancy in trace interpretation. |
| Could delivery be deferred? | Same driver 219–232 and MdeModulePkg/Core/Dxe/Event/ files Timer.c 105–133, 168–175, 258–290, Event.c 167–195, 224–237, 552–569 and Tpl.c 122–134 | Expiration removes the timer list entry and signals a separate notification. The scan at priority 30 can run while the priority 16 notification stays masked at TPL_NOTIFY. Timer cancellation removes a timer link without draining queued notifications. This distinction alone establishes no reachable Boot Manager cancellation race. |
| Would the handler finish diagnostics? | Generic driver 55–77, [PI 1.8 §12.14](https://uefi.org/specs/PI/1.8/V2_DXE_Architectural_Protocols.html) and [UEFI 2.11 §7](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html) | Status reporting precedes any registered handler. If control continues, the implementation requests cold reset. Lower priority deferred work has no assured execution window before that request. Serial and block diagnostics exceed their permitted priority here. |

Check child images too. At Aloha b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e,
[Frontpage.fdf.inc line 27](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Frontpage.fdf.inc#L27)
references the [FrontPage application](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/FrontPage/FrontPage.c#L1499-L1524)
(BSD-2-Clause-Patent source). If entered, it attempts BootNext deletion
and requests watchdog cancellation. Its presence cannot establish launch,
successful cancellation or persistence. Exclude setup from passive recovery
assumptions. The [Venus ordering](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc)
names both generic and vendor modules. No opaque payload was used.

## Offline replay

Use an existing trusted, detached regular copy of the generic driver linked
above with original CRLF bytes, Git blob 98bb90577394678f0970709fbdfc44fe40323a01,
SHA-256 16de79d1c2482246e8a1e34464289431f362af2323396a55f4cce3cb5578a182.
Keep the upstream source and generated files private. The project license
applies only to original work. Use a trusted Linux x64 checkout and toolchain.

```sh
python3 -B -m unittest discover -s tests -p check_watchdog_dispatch.py
python3 -B -m validation.watch.dispatch /path/to/WatchdogTimer.c
```

The first command covers invalid inputs and rejection before compilation.
The initial test failed on the absent dispatch module. The second command
pins the whole input before selecting the three reviewed functions and
copyright header into a temporary directory. Only local recording functions
receive the service calls. No other upstream code runs.

GCC 14.2.0 with undefined behavior checks and Clang/LLD 19.1.7 with
QEMU AArch64 user mode 10.0.13 both returned zero for the original.
Five values (3,000,000,000, zero, one, 2^32 + 1 and 2^64 − 1) each
exercise success and injected failure. Even failed cancellation reads back
zero. For each nonzero success the test directly invokes expiry with and
without a returning handler. The handler receives exactly the configured
value. The recorded sequence checks status macro invocation, optional
notification and reset request arguments. Debug output is suppressed.
Each disposable mutant returned its own expected failure on both targets.

| Exit | Mutation |
| --- | --- |
| 3 | Reverse cancellation comparison |
| 5 | Force zero readback |
| 6 | Substitute wrong reset type |
| 7 | Pass zero to handler |

All four were detected. Rebuilding the restored selection reproduced
the original SHA-256 on each target in this environment.

- x64 Linux 35b84ddf3930d02fdcab2cf9b32241251f0248e76a4fb646df82addc34925d87
- ARM64 Linux 957ecbdc1679aed3d2c84b350b0ea4d22305251561538a9a9c41c6ee7bbae577

The calls are isolated function probes with artificial initial state,
integer status tokens and a returning recorder. Fault injection does
not establish an actual timer failure on the normal path. No ABI,
scheduler, elapsed time, real reset, Windows or device was tested.
For a future authorized trace require exact image and selected interface,
caller and child identity, operation statuses, independent timebase,
delivery priority, reset provenance and evidence of restored boot state.
Stall protection and non-persistence require separate evidence.
All 68 physical rows remain NOT_TESTED.
