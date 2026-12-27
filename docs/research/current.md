# One receipt for the 18 public C helper experiments

The [source snapshot](https://github.com/yuqiuqi/Venus-WOA/tree/8cd16ed7e870795ff841784c729a08b6fe50d0bc) supplies the inputs. The reporter joins 18 experiments to 28 distinct requirement IDs. Even a complete match leaves all 68 driver rows unbuilt, unmodeled, unrun on Windows and physically untested. Only P04 is optional. Use Blocker and NextEvidence together with the linked reports before considering a binding. An empty helper list says nothing about other static research.

Use an isolated, trusted Linux x64 checkout with LF endings and the [compiler and QEMU environment](arm64-layout.md) used for the [individual runs](../implementation-gates.md). Use Python 3.12.16 and an unchanged trusted PATH. No board files are required. The following prints the output directory only after every command succeeds.

```sh
set -eu
umask 077
out=$(mktemp -d)
python3 -B -m tools.current > "$out/static.json"
python3 -B -m unittest discover -s tests -p check_current.py
python3 -B tests/mutate_current.py
python3 -B -m tools.current --replay > "$out/replay.json"
sha256sum "$out/static.json" "$out/replay.json"
printf '%s\n' "$out"
```

| Output | Observed SHA-256 |
| --- | --- |
| static.json | 2e9adde0b74c8d19f7d9a1af3571f0343fb2fc332410f01936c8ad083b8be1d8 |
| replay.json | b24c00f10ec60932a063b68284fde01af26ec78777bb4e9aa1c91c252634b864 |

Static mode records pins and reports NOT_RUN. The helper bundle hashes sorted relative paths, a zero byte and raw SHA-256 per file for tools Python modules except current.py, tools C and headers, tests C, linux_start.S and cross_layout.sh. It is checked before and after. The reporter, reading aids, host and compiler installations are outside that digest. Ledger and original receipt checks remain separate. Use only a trusted immutable checkout. These checks cannot authenticate local code or detect transient modifications.

Replay requires the [first eight](helper-evidence.tsv) including normalized layout artifact hashes, ten additional exact stdout and Linux AArch64 ELF hash checks, and the combined platform_probe stdout hash. Only accept JSON on exit zero. The combined result independently checks all 18 freestanding ARM64 COFF pins, Linux integration on x64 and QEMU user AArch64, and the expected blocked PE diagnostic. Missing security cookie symbols still prevent the full link. MATCHED means the recorded experiment reproduced, including that failure. The windows section describes the [historical hosted run](windows-replay.md). No WDK build, Windows driver execution, Snapdragon emulation or device access occurs here.

The initial discovery failed on the absent module. Nine unit tests now cover the join, subprocess-free default, missing matrix, input drift, changed output, missing ELF, integration corruption and interruption. A first disposable guard deletion consumed one fewer mocked digest and triggered two failures. Keeping the digest read while weakening the comparison isolated the intended failure. Review exposed a missing test for bypassing all ten added matrices. A mocked full sequence now checks execution and validation calls and injects a timeout on the last matrix before integration. All nine disposable mutants including that bypass failed at their named assertions, with clean suites before and after. No private source replay or new hardware behavior is inferred.
