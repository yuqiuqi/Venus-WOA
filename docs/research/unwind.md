# Windows ARM64 helper unwind evidence

**Keep the earlier freestanding objects confined to offline checks.** Across 67 objects, LLVM decoded no runtime function entries in the baseline. Disassembly showed explicit stack references in 15 functions across 14 of those objects. Adding only `/clang:-funwind-tables` produced decoded entries for exactly those functions, including a local helper. The change also altered generated code. Any future WDK build needs its own checks on its actual output.

## Why check this

Microsoft's [ARM64 exception handling](https://learn.microsoft.com/en-us/cpp/build/arm64-exception-handling?view=msvc-170) (page dated 2026-10-15, sections on .pdata and packed unwind data) describes stack-manipulating functions in a PE binary and the exception for simple leaves. A function without a stack frame may legitimately have no record. Microsoft's [ARM64 ABI conventions](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions?view=msvc-170) (page dated 2025-11-05) also describe frame pointers for fast stack walks. That separate x29 convention is outside this comparison. Both links are live documentation, used for interpretation only. No third-party code, tables or documentation are bundled.

The [checker](../../integration/unwind.py) starts from the [reviewed input tree](https://github.com/yuqiuqi/Venus-WOA/tree/5d39d142e76f0c1a15f1406a5820c858177deb47). The [65-object inventory](signatures.md), [battery model](battery-shape.md) and [camera](camp.md) provide original C inputs and independent baseline digests. The pinned source bundle covers the 67 C files and 18 tool headers. The shared declaration experiment remains separate.

## Reproduce

Run from a trusted Linux x64 checkout with LF endings, Python 3.12.16, Clang and LLVM 19.1.7 as in [the object build](arm64-layout.md), with no compiler argument overrides. The replay disassembles only freshly compiled project objects. No linker, loader, device, firmware, Windows SDK or WDK is involved.

```sh
python3 -B -m unittest integration.check_unwind > mutants.log
python3 -B -m integration.unwind > unwind.json
sha256sum mutants.log unwind.json
```

Require a successful exit. The JSON contains source paths, object and disassembly digests, undefined names and stack spans for both builds. A span is a function name, section offset in bytes and full instruction length in bytes. It describes code size, never stack consumption. Baseline spans identify the gap. The variant must have one decoded record per span in order, matching all three values. The complete report digest guards all observed results.

The narrow oracle counts contiguous four-byte instructions in one .text section using llvm-objdump and selects functions with explicit sp or wsp tokens. It compares those boundaries to llvm-readobj's decoded function names, offsets and lengths. The two tools share LLVM. This fixed-input comparison assumes contiguous functions without intervening padding, aliases, fragments or inline data. It cannot prove unwind bytecode correctness, register restoration, frame chaining, control flow or final PE coverage. The listing readers are scoped to these trusted tool outputs.

| Object | Baseline → variant function bytes |
| --- | --- |
| accessory | venus_accessory_diff 420 → 420 and local gpio 324 → 304 at offset 592 |
| adc | 76 → 80 |
| amps | 100 → 100 |
| camp | 1568 → 1520 |
| capacity | 128 → 128 |
| capture | 256 → 216 |
| dsp | 552 → 528 |
| first | 456 → 424 |
| haptic | 312 → 300 |
| nfc | 560 → 532 |
| pair | 512 → 488 |
| presence | 264 → 248 |
| thermal | 556 → 540 |
| usb_irq | 344 → 328 |

All 67 baseline hashes matched. Fourteen object and disassembly hashes changed, with span changes in twelve objects. The two equal-length cases still have changed listings. No undefined symbol set changed. In particular usb_irq and haptic still require both Windows security cookie symbols in the [link diagnostic](portfolio.md). No replacement symbols or protection changes are used.

## Failure review

The initial absolute path pilot failed because CL mode treated a leading slash as an option. Relative inputs in isolated temporary directories avoid that ambiguity. Tests first failed on the missing module. The mutation harness initially reported an unexpected exception for a changed instruction stride. It now records rejection of valid fixtures as an assertion failure while unexpected exceptions still block the suite. A second fault site matched two expressions and was narrowed to the record comparison. Empty bundle and report pins stopped the first builds before the measured digests were fixed.

Four tests cover synthetic valid and empty record lists, missing or malformed fields, broken instruction continuity, spurious or absent entries, and wrong names, offsets and lengths. Seven disposable code mutations were killed with zero survivors and the original bytes were restored. The baseline build supplies a separate missing-record control for each affected object. These are static checks. No ARM64 target was executed, and no hardware or driver acceptance state changes.

| Input or output | SHA-256 |
| --- | --- |
| Source bundle | d2d51db027e220d74464700b4e1ae00850c8a47f394a15daa1684c464f98bf90 |
| unwind.py | 8d39d28acdd919a1e74bdcc165482b10a1bf12fd6fe66a786cfdb283cb528f47 |
| check_unwind.py | f7251067310b9d50afd8d41e797a837f2730cc03df9ba301e94bf633b84b31bf |
| mutants.log (stdout) | a8793b6ba4709a557478b4c90bd552b62cfd129d371f5a22b5797dc58604a191 |
| unwind.json | 13133a109f9312f714b7bbaf718b8b2b9cfb365f5c9c7db8d432942493594887 |
