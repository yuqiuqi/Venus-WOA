# P08 | Local idle timing comparison

The fourth local ACPI state and the single DT idle target share a numeric value of 0x40000004 on all eight CPUs. **Neither group has identical timing declarations.** Do not transplant these values into a Windows power policy. Equal numbers in different interfaces cannot establish equivalent firmware behavior.

| CPU UID | Local C4 minimum / wake (µs) | DT minimum / entry + exit (µs) | ACPI minus DT (µs) |
| --- | --- | --- | --- |
| 0–3 | 3950 / 910 | 3934 / 360 + 531 | +16 / +19 |
| 4–7 | 4490 / 1500 | 4488 / 702 + 1061 | +2 / −263 |

## Interpretation and scope

Use the [pinned CPU and affinity evidence](cpu-platform.md) and [input rights policy](../../THIRD_PARTY.md). The tool disassembles the hash-verified raw Venus DSDT with iASL. It rechecks CPU UID, literal status and package count, checks the format and labels of all four local entries, and compares only C4 values. Its fixed hardware descriptor has width 32, offset zero and access size field 3. Flags, architecture flags, counter frequency and parent enable fields are 1, 1, 0 and 2 respectively. Names serve as format checks, never as processor classification.

Each CPU reg value is UID times 256 in two cells. Its single idle phandle resolves to one of two shared rail-pc nodes in every pinned tree. Each declares local timer stop and the same suspend parameter, without an explicit wake latency. The table uses a generic Linux comparison rule from MiCode Xiaomi_Kernel_OpenSource 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69.

- [ACPI package mapping](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/acpi/processor_idle.c#L1006-L1065), Git blob 53b6c3bb2f90b220d27931d0f7bba3fccfa2ccd5, GPL-2.0-or-later. Compare local fields before [any parent combination](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/acpi/processor_idle.c#L1090-L1101), which can change both timing and addressing.
- [DT fallback](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/cpuidle/dt_idle_states.c#L41-L71), d06d21a9525dfa80cf5e8e936dad1f3befd57389, GPL-2.0-only. Without wakeup-latency-us the generic reader adds entry and exit. The checker rejects an explicit override as outside this pinned profile.

No upstream implementation or disassembly is included. The comparison does not identify the active Android idle provider, the installed namespace, Windows parent composition, supported firmware state encoding or actual latency. P08 needs verified firmware and OS power contracts, timer continuity, authorized wake-source and resume evidence. No power calls, ARM64 driver build, sleep model, Windows execution or physical acceptance.

## Replay

Use Linux x64, Python 3.12.16 and ACPICA 20250404. The first two commands need only the checkout. For the third, use trusted stable directories with venus-dsdt.aml and venus-android.dtb in SAMPLES and OS2.0.6.0.UKBCNXM m0.dtb through m2.dtb in MERGED as pinned by [boot](../../tools/boot.py) and [UFS](../../tools/ufs.py). The textual matcher is restricted to pinned input and disassembler formatting.

~~~sh
set -eu
python3 -B -m unittest discover -s tests -p check_idle.py
python3 -B tests/mutate_idle.py
python3 -B -m tools.idle SAMPLES MERGED
~~~

Four synthetic tests exercise both timing groups, missing fields, duplicate handles, redirection to an identical but separate node, wrong UID, malformed package shape, FFH and latency drift. Five disposable mutants removed entry time, reversed the wake subtraction, or bypassed the FFH, explicit wake or grouping checks. All five caused the assigned assertion failure, zero survived and restored tests passed. A first harness run assumed a package initializer that this namespace lacks. Removing that copy dependency allowed the baseline and mutant checks to run. The four private trees agreed on all eight comparisons.

- tools/idle.py SHA-256 9eb5f5171647dabe95bb685eaad487f9ef384cebd8290c190179d38520bdef13
- JSON stdout SHA-256 bf82a8bbbb360e505692b63ad0a25357637b19ea385571146fca643d868f2299
