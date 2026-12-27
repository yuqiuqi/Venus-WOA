# Windows ARM64 helper declaration checks

**A matching symbol name does not establish a compatible C declaration.** In a disposable copy of the [presence comparison](presence.md), changing the final parameter of the [tag helper](tag.md) declaration from 64-bit size_t to 32-bit uint32_t still produced an object with the expected sole undefined symbol, venus_tag_history. Compiling the same caller with the [shared header](../../integration/venus_offline.h) rejected the changed declaration. The change was synthetic. No incorrect call was executed.

## Use and scope

For C11 code in a trusted checkout, add the repository root to the include path and include `integration/venus_offline.h`. The header includes the 18 existing tool headers, including the generic struct names mode and layout. Use it in an isolated C translation unit. Each provider retains its own units, bounds, alignment, provenance and return-value rules. Function types cannot express all those requirements. No stability guarantee, WDK declarations, runtime registration or hardware integration are implied.

The [index](../../integration/signatures.py) starts from the [reviewed source tree](https://github.com/yuqiuqi/Venus-WOA/tree/43e46c21ea9b9531124ed22d2632c3f474a4a941) and the [59-helper report](portfolio.md). Six further object pins come from [capture](capture.md), [SMS](sms.md), [slot observations](slots.md), [ADC1](adc-pair.md), [battery tags](tag.md) and [presence](presence.md). All providers and declarations are original project code under the repository license. Individual reports retain source and third-party boundaries.

Run from the checkout root with LF endings and the [pinned Clang and LLVM 19.1.7 setup](arm64-layout.md). Use a trusted environment without compiler argument overrides. All generated objects stay temporary. The command never invokes a linker or loads target code.

```
python3 -B -m unittest integration.check_signatures
python3 -B -m integration.signatures
python3 -B -m integration.signatures --json
```

The last command puts the index on stdout and progress on stderr. Require a successful exit before consuming the output. Each objects entry includes paths, requirement references, C source and freestanding COFF digests and external function names. Each features entry retains the baseline evidence and driver states with links to relevant C helpers. Separate Python-only studies are outside this index. There are 65 providers with 68 external functions. The hardware ledger independently has 68 requirements, 53 with at least one helper reference. These are indexing counts. P04 remains optional. No driver state advances.

## Failure checks

The first consumer compile stopped on the missing header. After adding it, the replay checked a width fault, restored the exact caller bytes and compiled a separate consumer that takes all 68 addresses using Clang's type extension. It required the complete undefined symbol set. Each provider then compiled with the same forced header and missing-prototype diagnostics. Its external text definitions and original COFF digest had to match. Each of 68 conflicting consumer declarations separately required a named compiler error and no output object. All 69 intended type conflicts were detected.

The initial JSON run failed because the copy loop overwrote the report variable with bytes. Separating the variables fixed the original command. Three inventory tests now check links, state escalation and coverage. Repeated JSON output and both forms of the progress transcript matched byte for byte.

| Subject | SHA-256 |
| --- | --- |
| Shared header | fc13730d2800cbfe515678e1b6b4dffbbcc3bce7df9fcb0b8a4cedc85172f367 |
| Header, 18 tool headers and 65 provider sources | 4863a0d9b36a974672288943e73a1ffd3684508a07938810f9289984e6f1fc75 |
| Consumer COFF | 019e9400543751faa73069ac9f1c3ae6164587a682015e252a395bd6d7dbb112 |
| Progress | d6c1206ce32f4445a77a4cb18f01e746c9e5dfa572cfec6c6268311d11caabe9 |
| JSON | ee6000b7606843dc18dc6dc0cf4e353633201028f41bce1a7ca3d7011e74bf39 |

The previous link blockers and [native Windows prerequisites](windows-replay.md) remain. This comparison does not verify installed Windows headers, the handoff to a driver, lifecycle or protection semantics, target execution, or physical compatibility.
