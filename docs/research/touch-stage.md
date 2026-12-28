# V04 | Smaller touch staging frame with checked state reuse

**In the same Windows ARM64 object, the new staging function used 32 bytes of static frame space versus 96 for the original.** This is a compiler observation for a detached model. It establishes neither available kernel stack nor a working touchscreen.

## One less temporary contact state

[The alternative entry point](../../integration/checked_stage.c) works only with a standalone [delivery session](touch-delivery.md). Keep the original caller lifetime, event framing, idle initialization, disjoint storage and serialization requirements. Never call it on an embedded queue or pump. Existing clients and the [sealed library](library.md) remain unchanged.

1. At initialization accepted and candidate contacts are both zero. Ready from WAIT changes only the phase. Staging is forbidden while a call is pending, including after an early ready notification.
2. A matching successful return copies candidate to accepted before any subsequent stage. All other returns stop the session. Consequently a valid READY transition always has equal accepted and candidate contact values.
3. Check both masks and all ten coordinates before reusing the candidate as the packet encoder's input and output state. Comparison is field by field. Mismatch, missing credit, exhausted serial or encoder failure ends the session. The [packet contract](touch-packets.md) prevents a failed encode from modifying either destination.
4. Only successful encoding advances the serial and reserves a call. The existing return path retains sole responsibility for committing contacts. Failed submission can leave a distinct candidate and a retained packet in STOP. Never restart from that state.

Equality cannot attest the validity of two identically damaged copies, authenticate an event or provide synchronization. See [the existing VHF discussion](touch-delivery.md) and Microsoft's [submission contract](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nf-vhf-vhfreadreportsubmit). There are no VHF calls, Windows callbacks, device accesses or changes to SPI, ACPI, reset or interrupt assumptions here. The board transport and [panel evidence](touch-panel.md) remain separate gates.

## Frame comparison

| Windows-target compilation | Staging | Packet | Contact frame | Finger | Sum of listed static frames |
| --- | ---: | ---: | ---: | ---: | ---: |
| Four pinned objects from the library | 96 | 96 | 176 | 0 | 368 |
| Combined translation unit, original entry | 96 | 96 | 96 | 0 | 288 |
| Same combined unit, checked entry | 32 | 96 | 96 | 0 | 224 |

All values are bytes. The 80-byte difference in contact processing comes from build organization. In the combined object the separate finger function still exists but the contact function no longer calls it. Only the 64-byte staging difference isolates the new implementation. Both public entries are present in the same combined object. The build uses a disposable include file for the four original sources followed by the checked implementation. Do not link this comparison object alongside its original providers.

The [replay](../../integration/stage.py) checks fixed inputs from [the preceding main](https://github.com/yuqiuqi/Venus-WOA/tree/c4e5d3bde77028ffff1b411337e43368fec5cab8), plus this change. It uses the existing freestanding [C flags](../../integration/signatures.py) with /GS, /Oy-, unwind tables and missing-prototype diagnostics. Each Windows-target object must match its pin both with and without the stack-usage option. Each usage row must be static. Compare its size with the explicit SP subtraction in the instruction listing and the decoded unwind allocation. The existing [frame checks](frames.md) also verify caller frame setup and restore markers. For this fixed build every listed call relocation must match BL at that offset and the expected target. Both security cookie dependencies remain unresolved in the combined object. No runtime replacements were provided.

These are sums for the indicated helper paths, excluding external calls, including the cookie check in the packet and contact functions, and excluding callers above staging. They are not full stack bounds. The comparison assumes simple single-allocation prologues and the exact pinned objects. It is not a general call graph, path feasibility or stack analysis. LLVM supplies the compiler and both listing tools. No MSVC analysis ran. Microsoft's [C6262 threshold](https://learn.microsoft.com/en-us/cpp/code-quality/c6262?view=msvc-180) applies to per-function analyzer estimates. Require the supported WDK build and linked unwind records, actual callback context and [remaining stack evidence](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/using-the-kernel-stack) independently.

LLVM [driver](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/clang/lib/Driver/ToolChains/Clang.cpp#L6478-L6488), [stack reporting](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/CodeGen/AsmPrinter/AsmPrinter.cpp#L1537-L1568) and [COFF branch handling](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/Target/AArch64/MCTargetDesc/AArch64WinCOFFObjectWriter.cpp#L154-L156) are Apache-2.0 WITH LLVM-exception references. The relocation alone does not distinguish a call from a tail branch. Search terms included `emitStackUsage`, `IMAGE_REL_ARM64_BRANCH26`, `site:learn.microsoft.com C6262 /analyze:stacksize 1KB kernel driver warning` and `site:learn.microsoft.com Windows ARM64 ABI stack probing 4k __chkstk frame pointer`. No third-party code or artifacts are distributed.

## Offline reproduction

Run `python3 -B -m integration.stage` from a trusted LF checkout with the [pinned Linux tools](arm64-layout.md), Python 3.12.16, GCC 14.2.0, LLVM 19.1.7 and QEMU user 10.0.13. The initial test source passed syntax checking and the entry check stopped at the missing implementation. In a fresh directory the replay redirects only the existing test caller to the checked entry for all 882 model traces. A separate test compares results with the original for 1–10 contacts through down, move and lift. It injects all 352 single-bit disagreements in accepted contact fields, tests pending and reentrant submissions with equal contact copies and checks terminal failures. GCC with undefined, bounds-strict and object-size sanitizers on Linux x64 and Linux ARM64 under QEMU detected all 12 mutations by silent expected failure class. Both clean tests passed again after restoration. ELF hashes below are field and trace order. The Windows object was inspected only.

```
Delivery traces 882
Linux ARM64 tests d3401f2de4cb27c84bed4f18c616595952a416d5cde9695482c7ac4ff4dc4293 4d6f83153e1bd5a4d62a5c6a11987b4117bc960b529010d8fddf7db158b4fba6
venus_stage [96, 96, 176, 0] 368
venus_stage [96, 96, 96, 0] 288
venus_stage_checked [32, 96, 96, 0] 224
Combined COFF 6fd4814f4ca653b7c75193bd8c34da5eacacb3bd526a8ca17d43d3310f33a306
c79a089ac95539a0f1b8c816587992cc26fae8c56181442d1a7318490743bd7e  ../stack169.public
26e76501da288463005d01bd5a1d3efad4d1f4e747874a4b383deeff15eaff31  integration/stage.py
e5a1321ab9755013bf0d949083cdc3267e71b6104bced8fea68d63df4e2ae21f  integration/checked_stage.c
bc3a04da87609ddcb962c991d6a1fb9e1c3b38ac75439738ef78cfb2383a7541  integration/checked_stage.h
29f4091da4806a7591da55b788c9c8942d7ed0ecc602d3db1348fa6a048377d3  integration/test_checked_stage.c
```
