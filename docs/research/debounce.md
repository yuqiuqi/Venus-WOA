# A11 | Volume-up software debounce and suspended key reporting

The [button comparison](buttons.md) identified different volume-up delays. The PM8350 GPIO template in the pinned MiCode tree supplies a set callback but lacks set_config. For a valid GPIO descriptor, the matching GPIO library returns an unsupported error on a debounce request. This selects the software fallback in gpio-keys under the source assumptions below.

**A suspended interrupt can cause a press call even when the worker later fails to read the GPIO.** The immediate call comes from the suspended wake-enabled key branch. The delayed worker reports a logical value only on a successful read. Neither call proves delivery to an application.

## Evidence

Read these files at [MiCode 7db0abb](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69). Only factual observations and original code and tests are supplied here.

| Source | Git blob | License | Relevant lines |
| --- | --- | --- | --- |
| drivers/input/keyboard/gpio_keys.c | 1373dc5b0765506ea22a85415084beaa10d96131 | GPL-2.0-only | 359–415, 538–565, 733–750, 929–953 |
| drivers/pinctrl/qcom/pinctrl-spmi-gpio.c | 5cde6b0a7bc0feea5694a91f13d1572f15b79168 | GPL-2.0-only | 775–784, 1059, 1156 |
| drivers/gpio/gpiolib.c | 25472014024e9b685496fcf36802419abcbb0671 | GPL-2.0 | 3155–3172 |
| kernel/Kconfig.hz | 38ef6d06888ef14789ffa40be1f877b65c2d1119 | GPL-2.0-only | timer frequency choices |
| include/linux/jiffies.h | 235f94c4b83f8a65e3ab03482ad24d448c078257 | GPL-2.0 | 301–335, 363–369 |
| kernel/time/time.c | 83f403e7a15c48747846be36fa76e0983d7ab429 | GPL-2.0 | 594–603 |
| kernel/time/timeconst.bc | 7ed0e0fb583137f7137f803e4003ccd5a00ec73c | GPL-2.0 | 16–42, 68–73 |

The [replay](../../platform_checks/debounce/replay.py) reuses the PM8350 provider and wake checks, then checks the EV_KEY input type and the volume-up property set in each pinned tree. Assume the declared gpio-keys consumer, a successfully initialized wake-enabled GPIO key, the unmodified provider callbacks and one isolated interrupt followed by one worker. Multiple interrupts, scheduling latency, power-key reset behavior and userspace event filtering are outside scope.

| Source | Interval | 100 Hz | 250 Hz | 300 Hz | 1000 Hz |
| --- | ---: | ---: | ---: | ---: | ---: |
| Aloha Android | 15 ms | 2 | 4 | 5 | 15 |
| Three stock-derived trees | 32 ms | 4 | 8 | 10 | 32 |

Columns give requested work delays in ticks. The shipped configuration is unknown. At 300 Hz the oracle uses the kernel's fixed-point conversion for 3/10, with shift 33, multiplier 2576980378 and adjustment 7730941132. Other columns use integer milliseconds per tick. The [C checker](../../platform_checks/debounce/debounce.c) independently rounds the positive rational delay upward for these bounded inputs.

The seven uint32 words represent profile (1 Aloha, 2 stock-derived), frequency, suspended flag, logical worker sample (0/1 or 2 on error), requested delay ticks, immediate press call flag and worker key argument (0/1 or 2 if absent). The caller supplies the scoped evidence and a readable aligned array. Results are −1 malformed, 0 mismatch, 1 agreement. No key is injected. Windows still needs verified provider mapping, installed wake resources, input policy and separate authorized event and resume observations.

## Regression

Run `python3 -B -m platform_checks.debounce.replay` with Python 3, GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13 on Linux x64. Add `--private SAMPLES MERGED` using the button inputs for four tree comparisons and 28 altered cases.

The first test lacked its helper. The first executable matrix failed on zero-based row 6, (1,100,0,0,1,2,0). The oracle misclassified an invalid immediate flag as an ordinary mismatch. The corrected expectation of −1 passed on that input and the full matrix. The 2,160 cases (2,142 distinct) include all four frequencies, failed reads, immediate and late calls and delay neighbors. Sanitized x64 and QEMU AArch64 each rejected all 18 mutants and passed after restoration. The freestanding ARM64 COFF has one external definition with no undefined symbols. No WDK link, native Windows execution or board validation.

| Evidence | SHA-256 |
| --- | --- |
| debounce.c | `36b36a6505722407b0298f72e35207d30bc9d9703467218c44d7a301dd638996` |
| matrix.c | `dc65f6311423629cb98df651ab12ddc49f582a1c0ed9284795f470e1aeb575ed` |
| oracle | `9a4b19900f73d1fee5d8b4887e5773e95fbacd96bec3d613ffd23561e56f24db` |
| ELF | `f3d5f3869ab8d5804b282321936da2beeed7a756a8fd0c1a3c1eb02b5ddb73b3` |
| COFF | `9e66bb9e76ad03595cd53d46ce3b943b992d6c5d2196b79cb2da78edd657f6aa` |
| Public stdout | `aee84914cae30d30d7b9441fc514683fb5ebb1494e93ba60169d4a5e89867c80` |
| Private stdout | `e6269ef82993e0a2461580b610e93b49443a7517c0e237e85f7e338178643817` |
