# Windows ARM64 validation and Linux argument replay

The [only hosted run](https://github.com/yuqiuqi/Venus-WOA/actions/runs/51596889477/job/159475751160) at [1ac0583](https://github.com/yuqiuqi/Venus-WOA/tree/1ac0583f5eafd4a554c4aa54eecd015d2d5f551f) **failed**. Its authorization is exhausted. The historical workflow and script remain pinned and unchanged. No new dispatch, driver install or physical acceptance follows from replay.

| Gate | Observed result |
|---|---|
| Host | Image 20261213.244.1, Windows 10.0.26200.0 build number, native ARM64 process and runner |
| Inputs | Nine file hashes verified, native Go 1.27.5 windows/arm64 |
| Toolbox test compilation | ARM64 PE SHA-256 85b6a8c58279243f45dbcf1f325d1ee0de2d307ae96bbd2461e47267e7f218ab matched the Linux cross-build |
| Native toolbox tests | Usage output, failed count or exit gate, no passing case receipt |
| WDK | VS 18.13.12503.80, WDK 10.1.26100.6584, SDK 10.0.26100.0 headers and ARM64 kernel library present. No matching VS 2022 ARM64 tools. Compilation and linking never started |
| Driver load, hardware | Not attempted. Zero uploaded artifacts |

[Microsoft's version table](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/other-wdk-downloads.md) pairs this WDK with VS 2022. Future validation requires separate authorization, a supported installed toolset with matching kit build numbers and registered kernel targets, independent review and a fresh test receipt. The smoke source always returns unsupported. A linked smoke target would prove only toolchain operation.

## Failure and correction

[Line 59](https://github.com/yuqiuqi/Venus-WOA/blob/1ac0583f5eafd4a554c4aa54eecd015d2d5f551f/validation/check.ps1#L59) passes unquoted dotted flags to PowerShell. Only the last 30 usage lines survived on Windows. Linux PowerShell 7.6.11 reproduced an undefined `-test` option with exit 2. With four workers the retained lines matched after the same whitespace normalization. This supports the explanation without recovering the missing Windows error line.

[The offline replacement](../../validation/receipt.ps1) passes an explicit argument array. Its checker accepts the pinned verbose Go inventory only. It checks process exit, the single final summary, the start and pass name sets including repetitions, and their ordinally sorted UTF-8 SHA-256. It rejects extra formats and skips. The checker does not attest log origin or prove Windows execution. For any future authorized run retain the exit code and bounded, redacted leading and trailing diagnostics.

## Reproduce without Windows

Use the [Linux reverse-review environment](../reverse-review.md#run) and trusted [PowerShell 7.6.11](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.11) on PATH. The official Linux x64 tar archive had SHA-256 8c0150127a24e1d2058b725d205fde9c64217934f9ff7bb1b5e14ccc68a2d798. See its [MIT license](https://github.com/PowerShell/PowerShell/blob/v7.6.11/LICENSE.txt). No tool, executable or external dependency is bundled.

~~~sh
set -eu
python3 -B -m tools.reverse_review
python3 -B -m tools.arguments
~~~

The [entry point](../../tools/arguments.py) verifies the six toolbox inputs and builds three test binaries in a private temporary directory. [The replay](../../tests/arguments.ps1) checks both Linux hashes before execution. Only Linux x64 and Linux AArch64 under QEMU user mode run. Each must pass 68 entries including parent tests and reject fourteen receipt faults including embedded NULs. Those 68 entries have no correspondence to the 68 hardware requirements.

An early test for a misplaced summary also inserted malformed text. The format guard rejected the mutant even after the ordering guard was removed. Moving a valid summary to the beginning instead isolated the order fault. Review also identified that the original environment copy could omit PowerShell opt-outs. The replay supplies them directly to each child, checks them there and compares names ordinally. All six final disposable mutations were detected on both paths, none survived, and restoration reproduced the original result.

| SHA-256 subject | Digest |
|---|---|
| Linux x64 test binary | 03a82e1800811b6fdd21357f2a1766268dc6cec97a5756a8d6c74d852bb7a2d1 |
| Linux ARM64 test binary | 1878b6a5cd847767a2d15cf6638772b8963bdabfcd4a482a06a7cd9b5d425d62 |
| Expected test names | 2d58d87bd39482baf1abd3a7dfbc8a8b7f30b3a0079c2f1e0d65456789730edf |
| Replay stdout | 1eaa1fac5f5886c596dc08d875ff6934b9ba79f8e5cfdfad2e103a04a76ccb3c |
