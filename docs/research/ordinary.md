# V02 and P07 | What an ordinary brightness event can establish

**The reported brightness can differ from the connector callback argument.** For the K2 reference profile, a nonzero bounded value of 1, 2 or 3 appears unchanged in the notification while the later argument is 4. The connector applies a minimum after bounding the input. A future binding cannot use either field alone to certify thermal behavior.

This observation concerns the ordinary path. The [clone event](clone.md) has separate state and a different maximum. Neither establishes the installed panel identity, current firmware behavior, luminance, safety of any setting or whether the callback succeeded. Never derive a power policy from these tests.

## Authority and limits

The same seven MiCode blobs and four related DT profiles as the [clone audit](clone.md) are checked again. The [connector](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde/sde_connector.c#L80-L155) handles blanking, bounds, conversion, minimum level, update deferral, ownership and notification attempts. [Cooling notification](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/sde/sde_connector.c#L176-L188) stores the ordinary cap before requesting an update. The [ordinary cooling source](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/msm_cooling_device.c#L9-L76) shows why an observed cap is needed. The validator never infers one from a getter.

For this profile the numerator and denominator in [integer scaling](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/kernel.h#L170-L176) both equal 2047. Quotient and remainder therefore recombine to the original bounded value. Multiplication stays within signed 32-bit range. The in-memory model assumes integer requests and caps within 0 through 2047, valid pointers, serialized execution, fixed fields and an uninterrupted trace. It models calls at the connector boundary only.

The additional Git blobs at MiCode venus-r-oss 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 are msm_cooling_device.c (73ce8f2007370f4c75f750fab9c2342cf860dd48, GPL-2.0-only) and kernel.h (e9c86256b8c6bf7eee8957bc4776a1318a13f8ba, GPL-2.0). All are source references. Only original tests, an observation predicate and findings are included under the repository license.

The optional tree pass resolves all 98 cooling-device properties through [the map reader](../../tools/cooling_graph.py) in each pinned tree. None directly targets the touch-linked panel's parent despite its two cooling cells. This cannot exclude other registration nodes, runtime policy or userspace participation. The source registration device is not proven equivalent to that parent.

## Audit-only record

Pass a readable array of eight native uint32_t words to venus_ordinary_observation. A null pointer or incorrect count returns -1. A complete consistent record returns 1, other records return 0. This is a synthetic format with no device transport.

| Index | Meaning |
| --- | --- |
| 0, 1 | UI request and separately observed ordinary cap |
| 2 | Input bits 0 through 5 respectively mean power blanked, framebuffer blanked, suspended, update deferred, ownership denied, callback absent |
| 3 | Observation bits 0 through 3 respectively indicate deferred assignment, DRM notification attempt, Xiaomi notification attempt, callback attempt |
| 4 through 7 | Values in the same order as the observation bits. Absent fields must be zero |

Unknown bits are invalid. Input bits describe conditions, including ones that may never be evaluated. Deferral takes precedence over ownership and callback checks. Without deferral, denied ownership or an absent callback suppresses all four observations. Otherwise zero suppresses the DRM notification only. The record cannot prove order, multiplicity or completeness. Unknown trace fields must remain unknown outside the checker.

## Replay

From the trusted checkout with the [same toolchain](clone.md), run `python3 -B -m audits.ordinary.replay`. For local evidence append `--private SAMPLES MERGED SOURCES` with the clone inputs and both additional source files in SOURCES under their original basenames. No downloads or hardware access occur. The optional pass checks Git and tree identities, then injects a direct parent reference and an unaccounted property into separate in-memory copies per tree. All eight faults were rejected for their expected reasons.

The initial matrix failed to link without the predicate. After implementation, sanitized Linux x64 and QEMU user AArch64 each exercised all 64 flag combinations for 64 low-end pairs, five one-field corruptions per record, malformed sizes and out-of-range values. Each also tested all 4,194,304 ordinary request and cap pairs with flags clear. The independent count follows from the positive square of side 2047. Removing the square where both inputs are at least 4 leaves 2047² − 2044² = 12,273 unequal cases. Only three positive caps permit an argument above the numeric cap, giving 3 × 2047 = 6,141 pairs. Counts describe synthetic cases only.

The first mutation attempt stopped on a non-unique text fragment. Targeting the full minimum-level predicate fixed the harness. All 15 mutants failed at their intended checks on both targets, zero survived, and restoration reproduced the guest executable. The Windows-target object has one external definition and no undefined symbols. This standalone experiment is outside the [18-object snapshot](current.md). WDK build, Windows runtime and physical tests remain pending.

| Item | SHA-256 |
| --- | --- |
| Predicate | c29bb0e8aeabc6dfd16794ca9d4b5b40be5ed5d05f90f1914f0bb29657cc02ec |
| Matrix | d64ee03a2cb52f9594363e16d6d846535cafe20b737b276decb208fa79336290 |
| Linux ARM64 ELF | 38e56100cc7b6d95fecc555c97a3bff3e03400c1f8e101629ed6cf847aa72ff5 |
| Windows-target ARM64 COFF | 3d91f9b2e65074025fd9016fcfda62025b3caf24bb48f964548ea59164494ee0 |
| Public stdout | 751e4375a02a2d37bb498ae2fa251c8f796c76e0e2c77ec72c50590861990a0a |
