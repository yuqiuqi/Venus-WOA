# V01 / V03 | The debug console reaches beyond the advertised frame

**The projected cursor lies entirely in the stock refresh-data interval.**
The Venus SimpleFb mode describes one 1440 × 3200 frame. The debug console
uses the length of the entire display reservation to locate its cursor.
This comparison identifies a handoff question. It does not establish that
the console ran or that Android refresh data was present or needed then.

## Detached extents

The three stock overlay results and reference Android DTB all have the
[pinned split and PHY0 reference](display-reservation.md). All ends below
are exclusive. The masks describe intersection, never permission.

| Projection | Start | End | Mask |
|---|---|---|---:|
| SimpleFb frame and nominal console frame clear at 32 bits | 0xE2A00000 | 0xE3B94000 | 1 |
| Remaining splash interval | 0xE3B94000 | 0xE4D00000 | 2 |
| dfps_data_region | 0xE4D00000 | 0xE4E00000 | 4 |
| Combined reservation, conditional SEC clear and console cache extent | 0xE2A00000 | 0xE4E00000 | 7 |
| Projected console cursor | 0xE4DFFFF8 | 0xE4E00000 | 4 |

The [C checker](../../validation/display/extent.c) composes the existing
[GOP arithmetic](../../tools/layout.h) with [span coverage](spmi-coverage.md).
Supply stable copied fields and a numeric query. It requires the exact
projected base, dimensions, pitch of 1440 pixels, BGR reserved format
and 18,432,000 bytes of capacity. It returns -1 on a missing mode, profile
mismatch, empty query or a last byte beyond UINT64_MAX. Otherwise it
combines the first three bits above and 8 for any bytes outside the
reservation. A matching mask establishes neither an active mode nor a
safe mapping. The checker never accesses display memory.

## Conditional source paths

Use [Project-Silicium/Mu-Silicium afbb34fc538b63ded6b767e644f800c55313e854](https://github.com/Project-Silicium/Mu-Silicium/tree/afbb34fc538b63ded6b767e644f800c55313e854).
The [replay](../../validation/display/replay.py) pins the additional nine
Git blobs and checks selected source markers. The facts below assume the
declared libraries and PCDs survive build resolution.

* The board DSC sets USE_CUSTOM_DISPLAY_DRIVER to zero. Its DXE.inc and
  the common DSC select SimpleFb on this branch. [SimpleFb.c](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Silicon/Silicium/SiliciumPkg/Drivers/SimpleFbDxe/SimpleFb.c#L153-L184)
  advertises MaxMode 1, scanline equal to width and BGR reserved for depth
  32. The DEC declares depth UINT8. SimpleFb uses FixedPcdGet32 while the
  serial header uses FixedPcdGet8. The literal 32 fits both. Macro expansion
  and toolchain acceptance require an actual build report.
* The lookup helper copies on case-insensitive match and leaves the output
  unchanged on a miss. The board map contains one spaced Display Reserved
  name and no underscored spelling. The second lookup therefore leaves the
  first result intact in this source profile.
* Without MDEPKG_NDEBUG, [SEC](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Silicon/Silicium/SiliciumPkg/Sec/Sec.c#L21-L51)
  calls PrintFirmwareVersion after serial initialization succeeds and before
  InitializeMemory. Its clear uses the named region length. The common DSC
  has a RELEASE_CLANGPDB flag defining MDEPKG_NDEBUG. Verify the actual
  preprocessing separately from the DEBUG target's serial library selection.
* The [framebuffer console](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Silicon/Silicium/SiliciumPkg/Library/FrameBufferSerialPortLib/FrameBufferSerialPortLib.c#L136-L276)
  uses the reservation end minus the size of two UINT32 coordinates for
  position storage. The projection assumes the ordinary eight-byte layout.
  Character handling can update those coordinates. The console's cache
  maintenance range spans the reservation. Cache maintenance alone says
  nothing about which bytes changed.

Require a matching build report, final map, resolved console and graphics
libraries, actual GOP fields and a documented lifetime for the PHY data.
No refresh rate, panel selection, Windows driver, observed corruption or
physical support follows from the interval comparison.

## Reproduction

```sh
python3 -B -m validation.display.replay
python3 -B -m validation.display.replay --private SAMPLES MERGED SEC FB
```

Use the [board inputs](display-reservation.md) and the twelve [SEC inputs](spmi-coverage.md).
Place these additional files by basename in FB. All are private references.
No license grant for redistribution is assumed. Only original project code
and findings are included.

* Platforms/Xiaomi/venusPkg/Include/DXE.inc
* Under Silicon/Silicium/SiliciumPkg, SiliciumPkg.dec,
  Drivers/SimpleFbDxe/{SimpleFbDxe.inf,SimpleFb.c},
  Library/MemoryMapHelperLib/{MemoryMapHelperLib.inf,MemoryMapHelper.c}
  and Library/FrameBufferSerialPortLib/{FrameBufferSerialPortLib.inf,FrameBufferSerialPortLib.c,FrameBuffer.h}.

The initial compile failed on missing extent.h. Python 3.12.16 seed 151
then generated 1,619 public cases covering field bit flips, coherent pitch
drift, boundary pairs, zero length, overflow and random ranges. The private
run adds the frame, reservation and cursor. GCC 14.2.0 Linux x64 with
undefined behavior, strict bounds and object size checks and LLVM 19.1.7
Linux ARM64 under QEMU user 10.0.13 matched the independent half-open
interval oracle. Both detected 10 of 10 disposable mutants and passed after
restoration. Neither mode executes firmware.

**Windows ARM64 link blocked.** The two freestanding COFF objects compile.
The isolated LLD 19.1.7 no-entry diagnostic lacks the protected runtime.
The first replay expected two references per symbol. Rechecking the failure
showed two references to __security_cookie and one to __security_check_cookie.
Both suites now require exactly that failure. A zero replay exit confirms
reproduction only. No substitute symbols, changed protection, WDK build,
Windows execution, release or ledger change.

SHA-256 in this environment

```text
d22f8367e560dbc725242882ac17d3424176842c018c27333ad5e29958b61a1b  extent.c
ffc6eef0fcdd99af0b75caa14447721600b395749029514d062973f9a5d851a2  extent.h
1cff43bebd3692629c8678f2d89f9c0b6844d3d9445a5d1015cefd2f6c98e932  replay.py
d3a85b650e41bead90a5b0f800e874d567f69d2676d4db7c48d8aa7d0895af8a  test_extent.c
f1ed4d027bb9eb9a25ff0840c87c6d1d2877e48ae5fb519d7de808fc78d71c9d  public frames
51173db62a517704046a04300d077751c082cf2be5e98344b15fcd7394b96fba  private frames
92fbb569a2d8bdfed5b3b4139bd563ab67bbf145a272c4102822f859d3b0b1a2  public ARM64 ELF
73e22d374cca3f95835adcf34fbfec2946b04bed76e10b8325296930d9dd84d0  private ARM64 ELF
49cce4f8c4e1c395336fc2a6d8a60ae8e700cd66987d7f138053ba49e69642bb  extent.obj
92fe0574ab94df19b2643ea7b0236f152ab866afb985a0587ebeaf9c09e72a82  coverage.obj
91be949ad47727576c7811365c722e309f8cd63e0c62c56f6c7870664871d6ea  public stdout
7045fb69f488f229a4fccfac7a2e85683c40adca0e5bd1dd7c529149ebaa2369  private stdout
```
