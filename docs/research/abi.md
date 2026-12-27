# A11, P06, P07 and N08 | Windows ARM64 layout checks

**Installed-header verification remains pending.** The [ACPI V1 parser](mask.md), [temperature comparison](wait.md) and [satellite summary](satellite.md) consume detached records. A disagreement with the selected Windows kit would invalidate the affected layout assumption before a driver build.

## Two separate compilation paths

The [fact table](../../validation/abi/facts.inc) pairs each installed expression with a project-owned probe expression and one expected integer. Each [translation](../../validation/abi/emit.inc) selects just one column, checks it at compile time and emits 23 unsigned words in a read-only section named `.vabi`. The record covers pointer width, nine ACPI facts, four temperature facts and nine satellite facts. Offsets and sizes use bytes. The section contains constants only. Its digest cannot identify which translation produced it.

- [Synthetic](../../validation/abi/synthetic.c) uses the three previous layout probes. Its identifying symbol is `venus_synthetic_layout`. The buffer type 2 is a literal reference expectation here. It cannot independently establish the Windows constant.
- [Installed](../../validation/abi/installed.c) includes actual desktop Windows and kit headers. It selects the header expressions and uses `venus_installed_layout`. No fallback declarations are provided. A missing field, different constant or incompatible layout must stop the check. Never substitute the synthetic result.

Source facts come from Microsoft's [acpiioct.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/acpiioct.h), [poclass.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/poclass.h) and [gnssdriver.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/gnssdriver.h) at the blobs documented in the three linked studies. The spelling UsedInPositiong follows that metadata. The [metadata license](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE) preserves the WDK terms. Only original checks and factual references are included.

## Linux replay

Run `python3 -B -m validation.abi.replay` in the [trusted environment](../reverse-review.md#run). It verifies the four compilation inputs and three earlier probes, then uses Clang and LLVM 19.1.7. The first compile lacked the new source. With the source present a direct installed-path attempt stopped at missing windows.h. The replay only compiles the synthetic path and never searches for Windows headers.

The synthetic ARM64 COFF contained the expected symbol, no undefined symbols and the exact 92-byte section calculated independently using Python byte layouts. Both x64 and ARM64EC were rejected. Flipping the low bit of each expected value and substituting three incorrect fields produced 26 required compiler diagnostics with zero survivors. Every negative compile had to fail with its specific label and leave no object. Restoration reproduced the object. Two runs reproduced stdout. No target code was executed. The x64 and QEMU ARM64 parser runs are separate evidence in the linked studies.

| Subject | SHA-256 |
| --- | --- |
| Synthetic ARM64 COFF | 86dae2bc7af50546878049853fce4cf0404d962be09b9993fae049ac97d1afb0 |
| Raw record | 2527b46559d23de3eb8c941aa5ba7d1e8780ef4c186b417edbf83c7d88cc1109 |
| Public stdout | 1dcd04381363902dfc65d80ab02667b8b510b31f2e147c97941dbfdf12dc674d |

## Future installed check

Only in a separately authorized licensed environment, verify the [Windows prerequisites](windows-replay.md) first. Record source commit, exact kit and compiler versions, target architecture and include provenance. Use a clean VS 2022 ARM64 target developer prompt with matching build 26100 SDK and WDK, default packing and anonymous unions, an empty private output directory and no compiler overrides. From the checkout root the proposed compile-only command is below. It has not been validated on Windows.

~~~bat
cl /nologo /c /std:c11 /W4 /WX /GS /showIncludes /Fo"%TEMP%\venus-installed.obj" validation\abi\installed.c
~~~

Use a fresh private TEMP for this check. Stop on a nonzero exit, missing or shadowed kit headers, target mismatch or stale output. Retain local input and output hashes and sanitized compiler diagnostics. Inspect the fresh object for ordinary ARM64 machine 0xAA64, the installed symbol and a single read-only 92-byte record matching the digest above. Check header origin separately. Do not accept a matching record alone. Any mismatch needs investigation before linking. This would verify only the selected expressions for that header configuration. No driver link, signing, load, firmware call, location operation or hardware gate is part of this check.
