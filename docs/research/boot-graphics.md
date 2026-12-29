# A01 and V01 | Distinguishing a logo from a working display

**The logo-displayed event can fire even when BootLogo2 registration
fails.** A screenshot, an event and an installed ACPI Boot Graphics
Resource Table (BGRT) answer different questions. None establishes a
native Windows display driver, uninterrupted scanout or safe recovery.

## Source chain

Aloha b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e (BSD two-clause root,
file-specific notices apply) selects the [BMP library and publisher](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Andromeda.dsc.inc#L124)
at lines 124 and 498 and [includes the publisher](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/SurfaceDuo2.fdf#L144).
Follow the [library mappings](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Frontpage.dsc.inc#L62-L98)
and [system-logo request](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/DeviceBootManagerLib/DeviceBootManagerLib.c#L787-L805).
The referenced Mu C implementations are BSD-2-Clause-Patent. No upstream
bitmap, firmware, source or private capture is included in this check.

1. [Mu Plus BootGraphicsLib](https://github.com/microsoft/mu_plus/blob/49625b8f6cabe7e4d9797d192c354b14af0490d1/MsGraphicsPkg/Library/BootGraphicsLib/BootGraphicsLib.c#L145-L212)
   uses the selected GOP. Lines 25–26 set 40 percent per dimension.
   For the [Venus SimpleFb profile](display-console.md) this bounds a
   system logo to 576 by 1280. Both offsets are half the unused space,
   rounded down. After a successful blit the event can be signaled even
   with no BootLogo2 or a failed registration.
2. [Mu BaseCore publisher](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Acpi/BootGraphicsResourceTableDxe/BootGraphicsResourceTableDxe.c#L417-L543)
   registers for ReadyToBoot at lines 596–604. Initial publication
   needs a logo buffer and ACPI services. Status-only changes may reuse
   the image. Replacement involves uninstall and install, so require the
   actual final table. See also [upstream repeated notification handling](https://github.com/tianocore/edk2/commit/cbafa15e29200af525acbdb5929c8d55b774a8a3).
   [EDK II](https://github.com/tianocore/edk2/blob/1a728ad4174f8991226408e650b01080d2f56757/MdeModulePkg/Universal/Acpi/BootGraphicsResourceTableDxe/BootGraphicsResourceTableDxe.c)
   shares blob 57f15d49ea852d1cc691327cc91065d0e84f2f33 with Mu.
   Count that lineage once.
3. The [BMP encoder](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/BaseBmpSupportLib/BmpSupportLib.c#L478-L584)
   uses a [54-byte header](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/IndustryStandard/Bmp.h#L12-L40),
   positive height, BGR24 and four-byte row padding. Its allocation
   can be [boot services data](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Library/UefiMemoryAllocationLib/MemoryAllocationLib.c#L478-L496).
   The bitmap address cannot identify the framebuffer or attest that the
   image persists after memory reclamation.

## Passive contract

[ACPI 6.6 §5.2.23](https://uefi.org/specs/ACPI/6.6/05_ACPI_Software_Programming_Model.html#boot-graphics-resource-table-bgrt)
defines the optional table and upper-left offsets. Bit 0 reports Displayed.
Bits 2:1 can indicate rotation under modern rules. For example 2 means
90 degrees with Displayed clear. The [original checker](../../validation/display/bgrt.h)
accepts only the selected publisher's 0 and 1. Rotated tables and
[other Windows bitmap formats](https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/boot-screen-components)
are outside this profile. Use source centering for this particular path
only. Check [Windows GOP requirements](https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/uefi-requirements-that-apply-to-all-windows-platforms)
independently.

Supply exactly 56 copied ACPI bytes, 54 copied BMP header bytes and
an independently established numeric image base and full file length.
Require stable, contemporaneous inputs. The helper checks metadata
consistency only. It never follows addresses, reads pixels or obtains
firmware data. Missing or mismatched input returns -1. For matches,
bit 4 (mask 0x10) indicates Displayed.
Lower mask values 1, 2, 4 and 8 report intersections of the BMP storage
with frame, remaining splash, refresh and outside regions respectively,
using the existing [extent helper](../../validation/display/extent.h).
Treat any overlap with the combined reservation as an ownership question.
Even mask 24 only describes a displayed claim and outside storage.
Require effective GOP handle, active mode, memory type and lifetime,
final table identity, continuous scanout and independent Windows takeover
evidence. The [pre-exit stop](exit-retry.md) remains in force.

## Offline replay

Run `python3 -B -m validation.display.bgrt` from the trusted repository
root. The initial C test lacked its header. During development an
oversize-length mutant allowed SIZE_MAX to control a checksum loop and
the disposable process exited by signal 11. Both scans now have constant
profile bounds. Review found a smaller invalid length could end the test
before SIZE_MAX. Requiring exit 11 reproduced the gap (got 1). The two
extreme checks now run first with distinct required exits 11 and 12,
separate from a sanitizer exit of 1. Both targets returned the expected
test failure without a crash. Fixtures include extra padding.

The Python oracle uses packed little-endian fields, width modulo four
for row padding, integer intervals, all 256 status bytes, repaired
checksums, malformed lengths, 64-bit edges and seed 195. GCC 14.2.0
with undefined behavior, bounds and object-size checks and Clang/LLD
19.1.7 on QEMU AArch64 user mode 10.0.13 agreed on 744 records plus
pointer and length checks. Eleven mutants killed on both, zero survived.
Restoration reproduced the ARM ELF. The freestanding Windows ARM64 COFF
has one undefined symbol, venus_display_extent. Its [dependency chain](display-console.md)
still requires security runtime linkage. No WDK link, Windows execution,
device observation or acceptance change.

| Data | SHA-256 |
| --- | --- |
| Generated initializer | 189e05cbcb05349edb0ec3adcdf9caca536ab303329eebdb9a38d4e47671f305 |
| Linux ARM64 ELF | 20149cc3e535e53ee31ceb5238c10316bcf7c7814a0395c131a772afa6e6b7d7 |
| Windows ARM64 COFF | e409ac2e15b49fcab6b9ae6642c65be9624ae025b91cbff547098e6ea4e5c903 |

## Search record

- `site:uefi.org ACPI BGRT 6.6 image orientation status offset` and
  `site:learn.microsoft.com Windows BGRT boot screen logo 24 bit BMP portrait`
  supplied the independent field and format references above.
- `site:github.com tianocore BootGraphicsResourceTableDxe rotation BGRT issue`
  led to the shared publisher. `site:github.com torvalds linux efi-bgrt.c boot services data image_address`
  did not establish Windows behavior.
- `site:youtube.com Xiaomi Mi 11 Windows 11 arm venus boot graphics logo BGRT`
  and `%E5%B0%8F%E7%B1%B311%20venus%20SM8350%20Windows%20%E5%90%AF%E5%8A%A8%E7%94%BB%E9%9D%A2%20BGRT%20GOP%20%E8%A7%86%E9%A2%91%20github`
  yielded no verified Venus Windows handoff footage. The UniXNU result
  addresses a different OS. No video observation is claimed.
