# A01 / A11 / P06 | SPMI coverage changes at the observer boundary

**A USB descriptor label cannot establish ownership.** The Silicium Venus
source assigns 64 MiB each to USB and AOSS starting at 0x0A600000 and
0x0B000000 respectively. Both declare AddDev, MMAP_IO, UNCACHEABLE, MmIO
and NS_DEVICE. Their intersection [0x0B000000, 0x0E600000) is 54 MiB.
The same attributes provide no basis to infer a cache mismatch.

## Consequence for future driver binding

Compare these addresses with the separately pinned [SPMI evidence](spmi.md).
The shared Aloha DSDT window [0x0C400000, 0x0EC00000) crosses the boundary.
Its first 34 MiB have two covering descriptors and its last 6 MiB have one.
The five named Android ranges agree across the reference DTB and three
stock overlay results. These are numeric comparisons between profiles.
No combined image or installed table set is assumed.

| Query | Covering rows in each projection |
|---|---|
| core, chnls, cnfg | USB and AOSS throughout |
| obsrvr, intr | AOSS throughout |
| [UCSI and UCS0 envelope](port-copy.md) including gap | None |

The channel range ends exactly where the observer starts. Using an inclusive
upper endpoint for base plus length would misclassify that byte. Require
resolved build libraries, final resource HOBs, effective mappings, installed
ACPI resources and the platform ownership contract before assigning a driver
any range. Duplicate coverage alone does not demonstrate a fault. An absent
range is no evidence of available memory.

## Source trace

Use [Mu-Silicium afbb34fc538b63ded6b767e644f800c55313e854](https://github.com/Project-Silicium/Mu-Silicium/tree/afbb34fc538b63ded6b767e644f800c55313e854).
The [replay](../../validation/coverage/replay.py) pins 12 Git blobs by basename
and checks selected markers in those exact texts. The source paths follow.

* Platforms/Xiaomi/venusPkg contains venus.dsc and venus.fdf and the pair
  Library/MemoryMapLib/MemoryMapLib.{inf,c}. The board sets system memory
  base 0x80000000, selects the board map library and references SEC.
* Silicon/Qualcomm contains LahainaPkg/LahainaPkg.dsc.inc and
  QcomPkg/QcomPkg.dsc.inc in the include chain.
* Silicon/Silicium/SiliciumPkg contains SiliciumPkg.dsc.inc,
  Sec/Sec.{inf,c}, Include/Library/MemoryMapLib.h and
  Library/MemoryInitPeiLib/{MemoryInitPeiLib.inf,MemoryInitPei.c}.
  The header has a 128-entry ARM descriptor limit. SEC calls MemoryPeim.
  [Memory initialization](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Silicon/Silicium/SiliciumPkg/Library/MemoryInitPeiLib/MemoryInitPei.c#L43-L146)
  sorts the map, skips the adjacent overlap test below system memory base
  and processes each descriptor. Both overlapping rows are below that base.

Among the 52 literal rows the resource descriptor HOB path selects 50,
excluding the two NoHob rows. MMU input selects 50, excluding the two
HobOnlyNoCacheSetting rows. USB and AOSS intersect in both projections.
The only additional intersection is IMEM Base with IMEM Cookie Base at
[0x146BF000, 0x146C0000) in MMU input alone. These are projections before
downstream changes. Counts exclude allocation HOBs, stack HOBs and terminators.
This is a source trace with no firmware build, execution or hardware access.

The DSC, FDF, DSC includes, SEC and memory initialization files carry
BSD-2-Clause-Patent identifiers. Treat the board map pair, header and private
board inputs as reference-only with no redistribution assumed. No upstream
source or binary is bundled.

## Reproduction and limits

From a trusted checkout with Python 3.12.16, GCC 14.2.0, LLVM/LLD 19.1.7,
QEMU user 10.0.13 and for the private trace iASL 20250404, run

```sh
python3 -B -m validation.coverage.replay
python3 -B -m validation.coverage.replay --private SAMPLES MERGED SOURCES
```

Use the [existing board inputs](spmi.md) and put the twelve files above
directly in SOURCES. The private run adds 16 complete 50-row comparisons.
The [C API](../../validation/coverage/coverage.h) takes stable numeric spans,
with a local cap of 64 rows. It validates every final byte before scanning
constant-depth segments. Each step consumes at least one byte and ends
at a row boundary or query end, so at most 129 segments are examined.
The result combines 1 for any uncovered bytes, 2 for any singly covered bytes
and 4 for any multiply covered bytes. For example the SPMI window yields 6.
Invalid spans or argument shapes return -1.

The first test compile failed on missing coverage.h. With the helper present,
Linux x64 with undefined behavior, bounds and object-size checks and Linux
ARM64 under QEMU matched the Python boundary-delta oracle on 4,430 public
cases and 4,446 including private inputs. These include 3,375 exhaustive
small triples cross-checked byte by byte, 25 edge pairs, 512 seeded random
cases and their reversals, and six two-descriptor queries. Seed 150.
The C runner also tests null, cap, empty and late-invalid inputs.
Both runs killed all 11 disposable mutants on both architectures and repeated
the baseline after restoration. The Windows ARM64 object has one external
definition venus_coverage and no undefined symbols. No WDK link, native
Windows execution, physical acceptance or ledger change.

SHA-256 in this environment

```text
689edf16dc427bf37ec9f6270a98f2f8494766fdfdb83ce913f899e8c9083852  coverage.c
129bf9758de243007d891e4d28f7e818da80d04daf2c8b974106bbcd13520009  coverage.h
548c3ad90ec912687fe7305ffb609ae8899d04ead780db4acc9f5810d3f5a103  replay.py
4eb4b1a8097c7d796661a35d92e5e493d52c128643279ffad584197c45d1598a  test_coverage.c
e0f2b13992a53ecdd3fd67265c705c163beea0b650d012a96f288a4ac39c4b3a  public frames
ea0a37238e210823537fcb4e9437304558798b2e166b0ac9f41ae902eeadc631  private frames
6345284fad0dab7f6dd16d7f7e1e9a1e857656858dfa7d9abdf57437faa577ea  public ARM64 ELF
664818f15ae598a638d4df2acf2415fa8e43c4faa168b125b19d85c2df7b0aed  private ARM64 ELF
92fe0574ab94df19b2643ea7b0236f152ab866afb985a0587ebeaf9c09e72a82  ARM64 COFF
99c7cdbecdf4ba1c5bc393caed5e7c8d442f7caab8f9a1840cb8e0aeb7a021a5  public stdout
8edc5c42fbc4cebf62bf4833323d296def6c1c261e8ddcfb55ca84f4e46bc66c  private stdout
```
