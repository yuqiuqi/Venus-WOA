# B05 | ARM64 compiler evidence before a kernel link

The [sealed helper archive](library.md) and a second build with /guard:cf have identical first .text bytes and undefined symbol lists for each of 76 corresponding objects. The absolute @feat.00 value changes from zero to 0x800 in every member. This compares unrelocated bytes. It does not establish equivalent final images, driver safety or Control Flow Guard enforcement.

A separate compile-only callback fixture introduces __guard_check_icall_fptr and shows blr x8 before br x2 with this compiler. Only this fixture needs that symbol in the comparison. Keep it out of the helper inventory. Resolve the [original cookie dependencies](reference-sites.md) separately. Neither archive is a driver.

## Repeat on trusted Linux x64

Use the [library prerequisites](library.md) and LLVM 19.1.7 on PATH. From the checkout root run

    python3 -B -m unittest discover -s tests -p check_cfg.py
    python3 -B -m validation.cfg

The [checker](../../validation/cfg.py) rebuilds the pinned archive in a disposable directory, then recompiles the same sources with the additional compiler flag. It inspects the object symbols and a narrow first-section layout. Both archive hashes are mandatory. A change in tool output or layout requires investigation. No WDK binaries, target execution, image link or install are involved.

| Private build | SHA-256 |
| --- | --- |
| Original | 54191eb6da047382353811f8ad059b8a285332f8235d97ad74e7b58275dac229 |
| Additional /guard:cf | da1feab1b87a86ab0a32460d698069a6c85730abb1d579a811a8e48c93c2eeb1 |

## Interpretation and prerequisites

LLVM 19.1.7 [ARM64 emission](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/Target/AArch64/AArch64AsmPrinter.cpp#L254-L284) and [Clang modes](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/clang/lib/CodeGen/CodeGenModule.cpp#L1016-L1022) explain why the feature bit alone cannot distinguish tables-only compilation from instrumentation. [Guard tables](https://github.com/llvm/llvm-project/blob/cd708029e0b2869e80abe31ddb175f7c35361f90/llvm/lib/CodeGen/AsmPrinter/WinCFGuard.cpp#L42-L125) may be absent for direct uses. LLVM is Apache-2.0 WITH LLVM-exception. No upstream source is included.

[Microsoft linker guidance](https://learn.microsoft.com/en-us/cpp/build/reference/guard-enable-guard-checks) distinguishes compiler and linker options for executable images. Preserve the actual WDK target settings, final ARM64 image headers, load configuration, guard targets and runtime evidence separately. No universal driver signing requirement is inferred.

The [26100 package](https://www.nuget.org/packages/Microsoft.Windows.WDK.ARM64/10.0.26100.6584) requires Microsoft.Windows.SDK.cpp.ARM64 in [10.0.26100, 10.0.26101). Its [terms section 1a](https://www.nuget.org/packages/Microsoft.Windows.WDK.ARM64/10.0.26100.6584/License) specify use on the licensee's premises. The [28000 package](https://www.nuget.org/packages/Microsoft.Windows.WDK.ARM64/10.0.28000.3231) requires [10.0.28000, 10.0.28001). Its [WDK terms section 1b](https://www.nuget.org/packages/Microsoft.Windows.WDK.ARM64/10.0.28000.3231/License) address the licensee's devices and internal corporate deployment. Eligibility for this hosted Linux workspace is unconfirmed. Require a licensed Windows build environment with a [supported pairing](dbi.md) and specific authorization before using those kits. No package was acquired for this comparison.
