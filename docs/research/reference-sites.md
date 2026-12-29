# ARM64 link failures by instruction and requesting function

**Ten blocked export requests trace to six functions with direct runtime references.** Four requests select an object whose other function contains the references. This distinction matters when diagnosing the [archive replay](member-selection.md). Keep the complete link blocked and both security protections intact.

## Fixed object evidence

Hexadecimal byte offsets are relative to each object's .text section. Each row has two relocations against __security_cookie and one against __security_check_cookie. They identify instruction sites in the input objects. A pair of page-address and load references does not imply two checks.

| Member | Function containing all three sites | ADRP | LDR | BL |
| --- | --- | ---: | ---: | ---: |
| contact_frame.obj | venus_contact_frame | 0x1c | 0x28 | 0x68 |
| delivery.obj | venus_stage | 0x78 | 0x7c | 0x128 |
| haptic.obj | venus_haptic_diff | 0x14 | 0x1c | 0x118 |
| history.obj | venus_battery_history | 0x20 | 0x28 | 0x124 |
| touch_packet.obj | venus_touch_packet | 0x34 | 0x3c | 0x3e4 |
| usb_irq.obj | venus_usb_irq_diff | 0x10 | 0x18 | 0x134 |

Requests for venus_gap, venus_ready and venus_return extract delivery.obj. Its direct references fall inside venus_stage. Similarly venus_touch_max extracts touch_packet.obj with references inside venus_touch_packet. Additional selected objects contribute their own sites. This evidence describes archive selection and input locations only. It establishes no call graph, final retention or execution.

Across the ten separate links these 18 distinct sites account for **60 reference occurrences**, including repeated selection. LLD prints 46 locations and summarizes the other 14. Each of four delivery requests selects three runtime users. Six cookie references become three displayed and three omitted. Each of two touch_packet requests selects two users and omits one cookie reference. All 20 check-routine locations are displayed. Every link exits 1 with empty stdout, the cookie error first and the check routine second.

## Independent checks and reproduction

Use the [library toolchain](library.md) with Debian LLVM 19.1.7, Python 3.12.16 and LF endings in the trusted Linux x64 workspace. From the checkout root run

```sh
set -eu
out=$(mktemp -d)
python3 -B -m unittest validation.links.check_sites
python3 -B -m validation.links.sites > "$out/one"
python3 -B -m validation.links.sites > "$out/two"
cmp "$out/one" "$out/two"
sha256sum "$out/one"
```

The [checker](../../validation/links/sites.py) rebuilds the sealed archive, reproduces the complete 83-request receipt and checks its SHA-256. It then repeats only the ten blocked invocations. Each JSON case contains the actual argument list, exit, complete ASCII stdout and stderr, the stderr digest, trigger sequence, direct-reference indicator and predicted counts. These are new captures. Historical evidence retained combined text hashes only. Comparison requires byte equality by SHA-256 without line-ending normalization. The input archive, tools and private temporary files are excluded.

For each selected runtime user it verifies the object digest and matches the three specific relocation kinds and instruction mnemonics in llvm-objdump against one llvm-readobj unwind interval. The [builder](../../integration/library.py) separately checks symbols, definitions, stack spans and unwind records. Both tools share LLVM. Exact inputs assume one contiguous instruction section starting at zero with no aliases or gaps and one unwind span per inspected object. The listing reader is restricted to the six hash-bound objects. Its diagnostic prediction uses selected member order and relocation multiplicity. It does not infer hidden locations from the log alone.

The [tests](../../validation/links/check_sites.py) first failed on the absent module. The initial full run rejected a dotted branch mnemonic in history.obj. The added b.eq fixture now exercises that syntax. Other tests reject shifted sites, unrelated labels, invalid spans, instruction or relocation substitutions, misattributed references, incorrect elision counts, stream contamination and exit drift. Seven guard mutations were caught in disposable copies. No target code runs during this host-side inspection.

```text
d90443e00814be668c06e0770a534713f4be40acd569998ef71c8a386a6a9f25  validation/links/check_sites.py
b6c8a6b04f611d3693a482bfa8434cbfb04f58454308d5288a2f3f009d42013b  validation/links/sites.py
23e328a335845a670be659338d3f7c479c86d6679f6ffd50c32bff7685a696d0  one
```

## Source and remaining Windows gate

[Microsoft COFF](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#coff-relocations-object-only) and the [LLVM ARM64 writer](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/Target/AArch64/MCTargetDesc/AArch64WinCOFFObjectWriter.cpp#L119-L156) explain why BRANCH26 alone cannot distinguish B from BL. LLVM [Windows lowering](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/Target/AArch64/AArch64ISelLowering.cpp#L26774-L26807) and [subtarget selection](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/Target/AArch64/AArch64Subtarget.h#L409-L413) distinguish ARM64 from ARM64EC. LLD [counts matching relocations](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/lld/COFF/SymbolTable.cpp#L185-L225) and [caps displayed locations at three](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/lld/COFF/SymbolTable.cpp#L258-L278) per undefined symbol independently of /errorlimit:0. See [the upstream regression](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/lld/test/COFF/undefined-symbol-multi.s#L4-L31). LLVM is Apache-2.0 WITH LLVM-exception.

The [Microsoft WDK metadata](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/km/crt/process.h#L142-L156) provides declarations. Microsoft [windows-drivers-rs](https://github.com/microsoft/windows-drivers-rs/blob/66910a0378ea4cf92ba73fd9174700bf2cede0c7/crates/wdk-build/src/lib.rs#L1111-L1138) lists BufferOverflowFastFailK and arm64rt for ARM64 kernel builds. [PR 261](https://github.com/microsoft/windows-drivers-rs/pull/261) addresses library selection. Searches by both symbol names, kernel library member and Chinese ARM64 WDK unresolved symbol terms yielded no verified matching ARM64 member inventory. Header terms remain with Microsoft, Rust project MIT OR Apache-2.0. Only original code and observations are included under [project terms](../../LICENSE).

Require a supported [native kit pair](windows-replay.md), authorized build, exact library identities, selected defining members, final link map, supported entry and runtime initialization evidence. No substitute symbols, altered compiler protection, WDK build, device action or acceptance change.
