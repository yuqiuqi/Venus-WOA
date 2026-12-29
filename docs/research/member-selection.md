# ARM64 archive extraction by requested function

Requesting only `venus_touch_max` selects touch_packet.obj, contact_frame.obj and finger.obj. LLD reports security references in venus_touch_packet and venus_contact_frame. Requesting only `venus_gap` additionally selects delivery.obj and exposes references in venus_stage. A small entry point can therefore require a supported security runtime through other code in its archive members. The log describes linking, without claiming those functions execute on any call path.

## Reproduction

Use the [library](library.md) inputs at [d3dcb3e](https://github.com/yuqiuqi/Venus-WOA/tree/d3dcb3e559cefbac7a3da6d9426f923ea071afb5) as sealed by [the builder](../../integration/library.py), Linux x64, Python 3.12.16 and the [LLVM 19.1.7 tools](arm64-layout.md) including lld-link. From a clean LF checkout with this change, use a fresh private output directory.

```sh
set -eu
out=$(mktemp -d)
python3 -B -m unittest validation.links.check_members
python3 -B -m validation.links.members > "$out/one"
python3 -B -m validation.links.members > "$out/two"
cmp "$out/one" "$out/two"
sha256sum "$out/one"
```

```text
aaabaed268bf04db672ef7e9309ec6672450fd505a6ef59bd0dc47161ed071a2  validation/links/check_members.py
104a8d90de65ff6fba436d0494d1f8deb383ca133b233856b0c6c9a9fa2c8a7f  validation/links/members.py
54191eb6da047382353811f8ad059b8a285332f8235d97ad74e7b58275dac229  venus.lib
c27c9ced6b6ad0386c478e97db791f8173471dc5d3a401f2c9c051df01a1c149  one
```

The [checker](../../validation/links/members.py) rebuilds the original project archive in temporary storage. It verifies 76 AA64 member hashes and header offsets against both index formats and the independent object inventory of 83 functions and six constants. It predicts extraction from undefined references and compares the member set and observed trigger ownership with each fresh link. The exact invocation for each function NAME is

```text
lld-link /machine:arm64 /dll /noentry /nodefaultlib /timestamp:0 /errorlimit:0 /wx /noimplib /out:row.dll /verbose /map:row.map /export:NAME venus.lib
```

* 73 requests produced an import-free no-entry PE with one export. Each map's public symbol owners matched the selected inventory. The requested public address matched the PE image base plus export RVA.
* Ten failed with both __security_cookie and __security_check_cookie and no PE or map. They were venus_battery_history, venus_contact_frame, venus_gap, venus_haptic_diff, venus_ready, venus_return, venus_stage, venus_touch_max, venus_touch_packet and venus_usb_irq_diff. LLD can abbreviate references. The report records dependency-derived runtime users, selected triggers and log hashes. It makes no attribution of omitted diagnostic lines.
* The [tests](../../validation/links/check_members.py) use a two-member fixture with opposite symbol orders and corrupt lengths, offsets, identities, names, diagnostics and map entries. All seven disposable guard mutants were killed. The first test invocation failed on the absent module before implementation. Two complete reports then agreed byte for byte.

## Why two indexes and a map

Microsoft specifies [big-endian offsets](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#first-linker-member) and [little-endian directories with one-based indexes](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#second-linker-member). LLVM [selects the second index](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/Object/Archive.cpp#L845-L909) and its [writer](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/Object/ArchiveWriter.cpp#L745-L767) can suppress duplicate names. A successful link alone cannot establish index agreement or uniqueness. The [extraction log](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/lld/COFF/Driver.cpp#L277-L306) and [map](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/lld/COFF/MapFile.cpp#L98-L194) have different scopes. The latter filters for live symbols and shortens names. Only this sealed single archive with unique member names and known objects is covered. The parser assumes trusted generated inputs and this exact LLVM layout. LLVM sources are Apache-2.0 WITH LLVM-exception, consulted only. [Project terms](../../LICENSE) and [third-party boundaries](../../THIRD_PARTY.md) apply. No compiled output is distributed.

This snapshot is distinct from the [91-object row replay](row-links.md). No target execution, Microsoft linker equivalence, WDK driver link, loading, thermal safety or hardware acceptance follows. Keep protections enabled. A supported ARM64 WDK and matching SDK, actual library selection and initialized runtime evidence remain necessary. All 68 physical rows remain NOT_TESTED.
