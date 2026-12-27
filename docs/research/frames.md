# Windows ARM64 frame pointers in helper objects

**Unwind records alone leave a gap for fast stack walking.** In the unwind-enabled Clang 19.1.7 build, 14 functions containing call instructions had decoded records but no x29 or w29 register tokens. Adding `/Oy-` produced a saved x29/x30 pair and matching frame setup in all 14. This includes the [battery history helper](battery-history.md). Both builds retained its two security cookie references and scalar parser dependency.

Microsoft describes the x29 convention and saved frame pair in [ARM64 Windows ABI conventions](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions?view=msvc-170#integer-registers) and unwind encoding in [ARM64 exception handling](https://learn.microsoft.com/en-us/cpp/build/arm64-exception-handling?view=msvc-170). See the [earlier unwind study](unwind.md) for documentation dates and the freestanding baseline. The flag comparison here is specific to Clang in CL mode. Check the actual supported WDK compiler and final linked output separately.

## Reproduction

Use the trusted Linux x64 [LLVM environment](arm64-layout.md), Python 3.12.16, LF endings and no compiler argument overrides. The [checker](../../integration/frames.py) reads only original repository sources and fresh tool output. Inputs at [d270cd8](https://github.com/yuqiuqi/Venus-WOA/tree/d270cd86cd6919619389fa80bc4baa2285029981) include the [sealed 68-object inventory](requirements.md) and pinned battery history C source. The 69 objects are separate from the 68 hardware requirements. No new SDK, external code, proprietary material or redistribution is involved.

```sh
set -eu
python3 -B -m unittest integration.check_frames > frames.tests
python3 -B -m integration.frames > frames.json
sha256sum frames.tests frames.json
```

Each build uses the freestanding [compiler arguments](../../integration/signatures.py) with `/clang:-funwind-tables`. Only the second adds `/Oy-`. Both must retain the expected external definitions and undefined names. The whole report digest pins the observed objects, call counts, offsets and unwind spans. The command neither links nor executes target code. Linux ARM64 emulation would not establish Windows stack-walk behavior.

## Observations

Both runs found 16 stack-referencing functions with matching decoded spans, including two without a BL or BLR instruction (venus_camp_compare and venus_dsp_map). The framed comparison covers only the other 14 functions, with 25 call instructions in total. Exactly 13 object hashes changed. The accessory object has two callers, including a local function.

| Saved pair offset from SP at setup, bytes | Functions in the framed build |
| --- | --- |
| 0 after pre-indexed save | venus_capacity_consensus |
| 8 | venus_adc_pair, venus_presence |
| 16 | gpio, venus_nfc_matches, venus_zone_snapshot |
| 24 | venus_accessory_diff, venus_amp_pair |
| 32 | venus_first_irq, venus_gpio_pair |
| 40 | venus_usb_irq_diff |
| 48 | venus_capture_pair |
| 88 | venus_haptic_diff, venus_battery_history |

Capacity uses a 16-byte pre-indexed save, MOV and two post-indexed restore sites. The other callers use SP-relative pair stores, ADD and one matching pair load. In the unwind-only JSON, null offset and zero restores indicate that the x29 pair comparison was omitted. They say nothing about other register restores.

The fixed-format test compares disassembly with LLVM's reverse-order prologue descriptions. It checks a single pair save, immediate next frame setup before the first listed call and pair load, consistent load operands and at least one matching decoded restore marker. It allows several instruction sites to share a decoded restore. Both readers use LLVM. The tests assume trusted, pinned listings and the earlier contiguous function layout. They do not validate arbitrary assembly, tail calls, every control-flow path, later register writes, epilogue coverage, raw unwind opcodes, actual stack walks or hardware support.

The [tests](../../integration/check_frames.py) first failed to import the absent implementation. The initial unsealed run rejected the report until its observations were checked. Four tests then passed, including ten disposable mutations caught at the expected assertions with zero survivors. The original bytes and passing cases were restored. No driver or ledger state changed.

| Subject | SHA-256 |
| --- | --- |
| frames.py | 400ccb6efcd5cd9841f2f6794feca7269d7177663b2fb22c0dbe66f3ac6bf4c1 |
| check_frames.py | 104f147c1684a1d8eb0ae1e84decac17f333ea5db179d659717237134fcfaf7c |
| frames.tests | b5d8a3ac81aa32302ab2d18f3abbe67783d666e45cf7a68300d357de6d12581c |
| frames.json | 11da7130be654b7d7a70c3f4c4a154ac18482f30e00062437637565cf035ea58 |
