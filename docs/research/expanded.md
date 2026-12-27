# Expanded helper build by requirement

The [original inventory](requirements.md) remains reproducible without flags. Use `--expanded` to include three more detached helpers from [this input revision](https://github.com/yuqiuqi/Venus-WOA/tree/ce8f6c63240587c3e9e2d6cc49628dc1ad0d1d25). The source revision identifies the helper inputs. Use the checkout containing this report for the new checker and [declarations](../../integration/expanded.h). All code additions are original. No SDK, third-party payload or new licensing dependency is involved.

| Requirement | Additional object | Consequence for the offline build |
| --- | --- | --- |
| P01, P06 | [history](battery-history.md) | Requires the battery provider and two external security cookie symbols |
| V01, V03 | [dsi](dsi-route.md) | Checks shared display ranges without establishing ownership, panel choice or refresh support |
| U01 | [winusb](winusb.md) | Checks a detached host-facing profile without establishing phone-side service provisioning |

The initial P06 run rejected the new flag and the tests failed on the missing expansion. After implementing the index, the first full compile stopped at symbol drift. I had listed only venus_battery_sample for history. Inspecting the object with llvm-nm also found __security_check_cookie and __security_cookie, consistent with the [frame study](frames.md). The corrected dependency list now exposes the external pair for P01 and P06 as well as S07 and U01–U03. Keep the protections enabled. A supported initialized driver runtime is still needed. This uses the original freestanding flags and makes no claim about final unwind or frame-pointer compliance.

## Reproduce

Use a trusted, unchanged Linux x64 checkout with LF endings, Python 3.12.16 and [Clang and LLVM 19.1.7](arm64-layout.md) without compiler overrides. Run from the root.

```sh
set -eu
python3 -B -m unittest integration.check_expanded > tests.log
python3 -B -m integration.requirements --expanded --compile > full.json
python3 -B -m integration.requirements --expanded --id P06 --compile --summary > power.txt
python3 -B -m integration.requirements --expanded --id U01 --compile --summary > usb.txt
python3 -B -m integration.requirements --expanded --id V03 --compile --summary > dsi.txt
sha256sum tests.log full.json power.txt usb.txt dsi.txt
```

The expanded snapshot preserves all 68 baseline rows. It seals the helper associations, order, runtime references, selected studies and hashes before filtering. It also records the repository-wide list of excluded C paths within tools, audits, contracts and platform_checks, including in single-row output. The excluded_c field lists paths only. The 53 matrix files and three layout probes are excluded from this compilation. Inherited checks still hash some of those files. Adding one newline to platform_checks/thermal/matrix.c in a disposable copy reproduced input drift in the [portfolio check](../../integration/portfolio.py). Restoring the exact file allowed the expanded summary to run again. Changes to the set of lowercase .c paths within these directories require reclassification. No symlinks are allowed there.

Six tests passed. Five disposable mutations dropped a runtime or provider dependency, removed a display association, narrowed a study or reassigned WinUSB. The seal rejected each one. Tests also exercised an unregistered C path, symlink, compiler failure and empty optional selection. The full run verified 71 separate Windows-target ARM64 COFF objects against their expected hashes, external text definitions and undefined references. No linking, execution of these objects, native WDK build or device acceptance follows. For Linux synthetic execution see each linked helper report.

| Subject | SHA-256 |
| --- | --- |
| Expanded seal | 2ef249b479ba4917dd2c93036e97ccafcd9f3d58c0fa7f66bc88748b757b99d1 |
| tests.log | ec67dc481994d04e70ed6733f23515467bc0a37bcccb0f30cbdffab2ca8b1182 |
| full.json | c34f36906f35f5c0cf96799dfb1390ddfdc0efd64c5004ca0f8e1ea0be8fb63c |
| power.txt | 71b6c3e31d971dbd6fcde7f2f10e639e7a708f9681becb1b6f7c4158471cbef9 |
| usb.txt | b5f0e2c1580f5fdfb61ecf60d1536bbdc6fab14da8e688eeb1843ef6cb75ce3e |
| dsi.txt | c49278923d97312dd30af740d96d854c93255abc1edb63183fc1236bd92b0793 |
