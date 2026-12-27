# Combined diagnostics for 54 offline helpers

The [joined report](../../integration/joined.py) checks 57 exported function requests across 54 ARM64 objects. **The full Windows-target link remains blocked.** The USB interrupt and haptic objects require the security runtime symbols `__security_cookie` and `__security_check_cookie`. The gate requires the normalized diagnostic (ignoring block order and trailing newlines), including the referring objects and no output image. A different diagnostic or an unexpected success requires investigation. No security option is disabled and no replacement runtime is provided.

The [reviewed inputs](https://github.com/yuqiuqi/Venus-WOA/tree/ea265c45e45ea5633c7298071fb7ad76423db2d4) extend the [48-helper inventory](platform-integration.md). The six additions associate evidence with the following requirements.

| Requirement | New reference | Remaining gap |
| --- | --- | --- |
| A11 | [Linux debounce](debounce.md), [Windows first interrupt](first.md), [ACPI support byte](mask.md) | Installed PM01 resources, completion provenance and actual key events |
| P02 | [Wired observations](wired.md) | Charger ownership, protection telemetry and firmware identity |
| P08 | [Parent timing](parent.md), [sleep counters](residency.md) | Firmware negotiation, coordinated idle and wake evidence |
| P09 | [Sleep counters](residency.md) | Measured power, workload and shutdown evidence |

P02, P08 and P09 gain their first helper references. The 68-row join now links 49 requirements to at least one partial check. This measures the scope of the inventory only. P04 remains optional. Every row retains NOT_BUILT, NOT_MODELED, NOT_RUN and NOT_TESTED for the driver gates. The historical Windows runner result remains separate.

## Reproduce

Use the [aggregate environment](aggregate.md) in a trusted clean LF checkout with no generated files, compiler or linker overrides. The commands require no network or private board samples.

```sh
set -eu
umask 077
out=$(mktemp -d)
python3 -B -m unittest integration.check_joined
python3 -B -m integration.joined > "$out/static.json"
python3 -B -m integration.joined --combined > "$out/combined.json" 2> "$out/replay.log"
sha256sum "$out/static.json" "$out/combined.json" "$out/replay.log"
```

Static mode verifies the previous JSON and the six new source directories, then joins helper records against the existing requirement IDs. Both modes keep individual replay entries at NOT_RUN because the individual command hashes are recorded separately. Combined mode reuses the earlier builders, regenerates the six fixture tables, and runs 37 test entry points in one Linux executable per target. The separate layout compiler probe remains part of the [mask replay](../../platform_checks/mask/replay.py), outside the combined executable.

The initial private pilot passed the expanded helper list to the older builder, which incorrectly looked for tools/amps.c. Restoring its expected baseline input allowed it to build its own extensions before adding the six new objects. The unit suite initially failed to import the new report. Five tests now check the ledger join, input drift, incomplete receipts, wrong definitions and dependencies, and altered linker failures.

The Linux x64 sanitizer run and QEMU AArch64 user-mode run each detected 37 inverted dispatch conditions at their assigned exit codes, with no survivors. Both restored binaries matched their original hashes. These checks cover dispatch to the matrices. Individual fault counts belong to their own reports.

The isolated subset includes the six additions and two previously reviewed providers. Omitting buttons.obj must leave one unresolved reference to venus_button_diff. Omitting polarity.obj must leave three references to venus_active_both. Both diagnostics must name venus_first_irq and match exactly. With both dependencies present, the temporary ARM64 DLL has six exports, no imports and a zero entry point. No image is loaded or distributed. A supported WDK toolchain, correctly initialized runtime and independent Windows and board tests remain necessary.

| Evidence | SHA-256 |
| --- | --- |
| Static JSON | `db96ecf407da9499d7b323c62eceaba20efdf8806e5e96c975c103737f0de453` |
| Combined JSON | `374c01a4b3b867c232b85a508ba057ad277fe5e1753930ee440e1a6fe316940a` |
| Combined stderr | `ebbb94dd5c6e720b7e436687ed812a2f38a4a88bd6736c876f0d8d95c3e2fe1f` |
| Linux x64 | `3651501f2d6240cae457780bae0b70dff04c37b2f1979d9de98ac646f2c1d5f4` |
| Linux AArch64 | `ef2563f6928fb42f09fd824c82fcf0aec36d5d17fbb7039d090b18f6fbf1fc47` |
| Eight-object diagnostic | `8dc69e988db238eece4f2a721a390a9dce3527bc98fdc27c996ccd24d30ddec0` |
| Normalized full link diagnostic | `194860ed1a97f9969021e7fa34e05bff426ee1262293a7a39c23ce68f0bbe39b` |
