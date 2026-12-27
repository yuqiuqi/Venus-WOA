# What /kernel changes in the ARM64 helper objects

**For these 81 C translation units, the only byte changed by Clang's /kernel was in the COFF feature marker.** A separate preprocessor probe confirmed that /kernel also defines _KERNEL_MODE as 1. Neither the marker nor the macro proves driver compatibility. The [touch queue](touch-queue.md) still has nine instructions naming SIMD registers in venus_enqueue, including structure copies through Q registers. Integer-only source does not imply general-register-only output.

## Scope

The [checker](../../integration/registers.py) starts with the [76-object library inputs](library.md) and adds five reviewed components from [b962365](https://github.com/yuqiuqi/Venus-WOA/tree/b962365b5672663539f6895c29e73642cd0aa3d3). It produces three independent sets of objects, without changing the archived snapshot. These associations in the report identify relevant investigations for the 68-row ledger. They do not change any acceptance state.

| Component | Rows | Limit |
| --- | --- | --- |
| [location](sensor-location.md) | S01 S02 V05 | Reference placement cannot determine motion axes |
| [queue](touch-queue.md) | V04 | Requires supplied boundaries |
| [ratio](charge-ratio.md) | P01 | No conversion to energy |
| [sbc](sbc.md) | R04 | No playback or negotiation |
| [wake](wake-slots.md) | A06 P08 | Numeric intersection only |

Microsoft's [ARM64 Windows ABI](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions?view=msvc-170) reserves x18 and describes floating-point and SIMD register conventions. Its [/kernel documentation](https://learn.microsoft.com/en-us/cpp/build/reference/kernel-create-kernel-mode-binary?view=msvc-170) describes the MSVC macro and compiler and linker behavior. We tested Clang CL mode only. LLVM [COFF.h lines 792–806](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/include/llvm/BinaryFormat/COFF.h#L792-L806), blob c8642864af63bc305de868f760e49b7511e2f4a7, identifies bit 0x40000000 in @feat.00. The [LLVM license](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/LICENSE.TXT) is Apache 2.0 with LLVM exceptions. Only interface facts and original checks are included.

## Results

All profiles use the [freestanding flags](../../integration/signatures.py), forced combined headers, missing-prototype errors, unwind tables and /Oy-. In each profile the comparison found 89 external functions, 24 stack-referencing spans and 22 callers under the [frame study](frames.md) rules.

| Additional options | Instructions | Functions naming selected registers | Instructions naming them |
| --- | ---: | ---: | ---: |
| None | 7260 | 13 | 128 |
| /kernel | 7260 | 13 | 128 |
| /kernel /clang:-mgeneral-regs-only | 7289 | 0 | 0 |

The checker requires llvm-nm to identify the feature symbol and compares the complete pair of byte strings for each baseline and /kernel object. It expects a single marker occurrence and a change from zero to 0x40000000 with every other byte unchanged. The comparison is specific to trusted compiler outputs. No object is patched.

The general-register control changed precisely the objects with observed SIMD register operands in the /kernel build. These were camera, camp, contact_frame, delivery, gpii, haptic, iso, ordinary, queue, satellite, sbc and touch_packet. The indexed read-only constants in camera and camp disappeared. Undefined names remained the same per object, including the security cookie pair where present. No x18 or w18 register tokens were observed.

The observation counts instructions once if the operand text names a numbered B, H, S, D, Q or V register. It uses lowercase LLVM 19.1.7 syntax, excluding comments and symbolic targets. This is a listing comparison with pinned output hashes. It cannot classify arbitrary opcodes, implicit register effects, live processor state, IRQL constraints or final link transformations. The third profile is an experiment. The results establish no requirement to disable SIMD and no permission to use it in a particular driver path.

## Reproduce

Use the [trusted Linux environment](arm64-layout.md) with Python 3.12.16, Debian Clang and LLVM tools 19.1.7, LF endings and no compiler argument overrides. Run from the repository root.

```sh
set -eu
python3 -B -m unittest integration.check_registers > registers.tests
python3 -B -m integration.registers > registers.json
sha256sum registers.tests registers.json
```

The initial tests failed on the missing module and then the missing marker check. The [tests](../../integration/check_registers.py) exercise malformed listings, reserved register aliases, annotated targets, marker truncation and collateral changes. They detected seven mutations of disposable checker copies. The report pins the staged source and header set, individual COFF hashes, register counts, symbol observations and dependency order. Temporary objects are discarded. Both runs of the final comparison must agree byte for byte.

| Output | SHA-256 |
| --- | --- |
| Tests stdout | 6a3aabdcdeaa085ab40ad29b31587baf04bcbacc7fcd7772a320e25313c7d8ec |
| JSON stdout | a42b9bb84cfdd5fd49ea07ff9151eaaccfe32471681e05e0f19b382d209ec93e |

No linker, WDK, target execution or physical validation is involved in this compiler comparison. Linux ARM64 functional replays are separate. A supported Windows host and SDK/WDK pairing, full protected link and inspection of the resulting driver remain outstanding.
