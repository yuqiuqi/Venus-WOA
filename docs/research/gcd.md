# A01 and A03 | DXE resource conflict scope

**An overlap can block an entire later add request.** Under the assumptions below, a 26 MiB intersection affects a request that also covers 5,094 MiB beyond the intersection. This is a reason to require an installed map before relying on the source ranges. It is not evidence of lost RAM on a phone.

## Pinned source path

Use the [pre-PI source set and licensing](handoff.md) plus [Microsoft Mu BaseCore 3ae80f514a7edfb6c3a2e6aa419e65f860be6112](https://github.com/microsoft/mu_basecore/tree/3ae80f514a7edfb6c3a2e6aa419e65f860be6112), the revision used in the [boot manifest](boot-sources.tsv). The six additional text inputs below carry BSD-2-Clause-Patent notices. Keep them in a private CORE directory by basename. The [checker](../../audits/gcd/replay.py) pins their Git blob IDs. No upstream files are bundled.

- EmbeddedPkg/Library/PrePiLib/PrePiLib.inf
- EmbeddedPkg/Library/PrePiLib/PrePiLib.c
- MdeModulePkg/Core/Dxe/DxeMain.inf
- MdeModulePkg/Core/Dxe/DxeMain/DxeMain.c
- MdeModulePkg/Core/Dxe/Gcd/Gcd.c
- MdePkg/Include/Pi/PiHob.h

The Andromeda declarations select PrePiLib and list DxeMain.inf, also listed in the FDF. PrePi.c line 244 supplies zero to LoadDxeCoreFromFv. PrePiLib.c lines 153–181 and 194–216 forward that size and directly call the DXE entry point with the HOB list for zero. The alternative branch updates the stack HOB and switches stacks. This path gives no evidence that the library reconciles the two [stack ranges](handoff.md). No conclusion about the actual stack pointer or later relocation follows.

DxeMain.c lines 276–298 initialize memory services before Global Coherency Domain (GCD) services. The system memory capabilities in PlatformMemoryMapLib.h evaluate to 0x703C07 using PiHob.h. Applying the mask from Gcd.c lines 19–34 leaves 7, the tested-memory combination. Protection capability flags differ from enabled protection flags.

In [Gcd.c](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Gcd/Gcd.c#L2646-L2736), the resource loop classifies tested system memory and passes the entire start and length to CoreInternalAddMemorySpace. Lines 1415–1433 dispatch the add operation. Lines 785–811 check every intersected entry before insertion at lines 957–967. An existing memory type other than NonExistent or a non-null image handle causes EFI_ACCESS_DENIED. The loop contains no retry of a non-overlapping remainder and does not branch on that add status before moving on.

## Conditional result

Assume the pinned source order survives into the HOB list, the first request in each pair succeeded, both ranges fit the CPU address space and the add reaches this conflict check. Consider each pair separately in an otherwise vacant map. Both serial configurations yield the same half-open ranges.

| First request | Later request | Portion outside first still excluded from this add |
| --- | --- | --- |
| [0x80600000, 0x80700000) | [0x80600000, 0x80760000) | [0x80700000, 0x80760000), 384 KiB |
| [0xE4E00000, 0x141A00000) | [0x140000000, 0x280000000) | [0x141A00000, 0x280000000), 5,094 MiB |

The second pair requires at least 34 address bits. PrePi.c line 166 queries the processor for this width. The actual value, effective library selection, runtime descriptor order, other producers, allocation results and final map remain unknown. Require version-matched evidence of these before any binding decision. Do not trim, merge or otherwise edit firmware descriptors from this model.

## Reproduction

Run `python3 -B -m audits.gcd.replay` with the [Linux setup](accessory.md). Append `--private BOOT BOARD EXTRA CORE` for the [first three directories](handoff.md#replay-and-limits) and CORE above. The private audit uses ordered source markers and restricted macro evaluation on pinned text. It rejects reversed order and duplicated input in both configurations and emits two conditional JSON lines before the public output.

The synthetic C comparison takes an existing base and length, Boolean flags for a non-vacant type and an owner, a requested base and length and a model width of 1–63 bits. Zero means no conflict with this entry. Bit 0 marks a rejected request, bits 1 and 2 mark a prefix and suffix outside that entry on rejection. Invalid flags, width, empty or out-of-range spans return -1. These are local diagnostics. The helper has no EFI API or memory-map side effects.

A byte oracle covers 10,368 cases including shifts above 4 GiB. Additional cases exercise invalid flags, wrap, exact limits and address width. The first test link lacked venus_gcd_pair. During mutation testing an exact-size boundary fault first reached exit 3 instead of 2. Adding the full two-byte existing span at width one isolated it at exit 2. All 12 mutants then failed as expected on sanitized Linux x64 and QEMU AArch64 Linux user mode. Restored originals passed again. Freestanding Windows-target ARM64 COFF has one expected external definition and no undefined symbols. No firmware, WDK driver or Windows runtime was executed. All physical states stay unchanged.

| SHA-256 input or result | Digest |
| --- | --- |
| gcd.c | 7e7c0bf1673be366105d1b498baa96cec29dbb68ec2125de0d88d9c71ddd172a |
| matrix.c | a85d0dd11424c72f925112c2c6b49b7ba9e79d604da7b2637d73b8793c311bfa |
| replay.py | 842315390f1544ccf106af035037cefa1c1029bf9fb43a1f26f52b39c297150a |
| Public stdout | fcd2c25cc53d3ce8d723afd5b2d480232093297c8c257c4eb0750b5055d7311a |
| Private stdout | e8262a36883a22ea71fc329e1c573e60ab4e044517aca7ef73769625b43f811e |
| Linux ARM64 ELF | d32f03023a1ac61f3d936fef42b83a92658b41a00097065d083bd74ba77b6659 |
| ARM64 COFF | d758af1e87348f4bdff5f23957198b9fbecbd1f89badea2855ec05c9f3472a35 |
