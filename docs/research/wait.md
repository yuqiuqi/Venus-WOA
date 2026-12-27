# P06 and P07 | Detached temperature wait comparisons

The [reference thermal zones](thermal.md) leave the temperature provider unresolved. Microsoft describes a sensor-driver path in [ACPI-defined devices](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/acpi-defined-devices.md#L71-L75). This experiment checks one Windows sample's wait semantics against synthetic temperatures. It does not associate a wait with a Venus sensor, determine safe temperatures, change a policy or submit an IOCTL.

## Source and arithmetic boundary

- [poclass.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/poclass.h#L394-L398), Git blob 05459111f4eab94a441b8e11de77b42683c1b1e7, defines the three ULONG fields of THERMAL_WAIT_READ. The [metadata license](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE) preserves the original WDK header terms.
- Microsoft's [SimSensor](https://github.com/microsoft/Windows-driver-samples/blob/bc620750290b6bd463a8168ade5e54255ab9cac7/thermal/simsensor/simsensor.c), Git blob 3add8e473404feb6e399784e9169232f4c7841b9, checks the input length and computes expiration at lines 699–742. Lines 624–650 compare the reading with both bounds and check a finite deadline. Lines 1051–1125 examine queued requests. The sample repository uses the [Microsoft Public License](https://github.com/microsoft/Windows-driver-samples/blob/bc620750290b6bd463a8168ade5e54255ab9cac7/LICENSE). The implementation and fixtures here are original. No Microsoft headers, sample source or binaries are imported or bundled.

The pinned sample scales a finite ULONG timeout in milliseconds by 10,000 before adding the product to a wider time value. Under Windows ARM64 C arithmetic, that product has 32-bit unsigned width. The [compiler probe](../../platform_checks/wait/layout.c) checks the offsets and size of a synthetic three-field record and emits two boundary products. The replay extracts the COFF data and compares it to independent Python integer arithmetic.

| Milliseconds | Mathematical product in 100 ns units | 32-bit product |
| ---: | ---: | ---: |
| 429496 | 4294960000 | 4294960000 |
| 429497 | 4294970000 | 2704 |

This demonstrates a difference in the arithmetic of a particular sample expression. It establishes no behavior of a shipped driver. The local comparison rejects larger finite timeouts and handles the all-ones sentinel separately. This conservative restriction is specific to the experiment.

## Contract

[venus_wait_mask](../../platform_checks/wait/wait.c) takes a readable array of 1–32 detached records, its exact byte length, and one common unsigned sample. Each 20-byte record starts with a 12-byte Windows-style input (timeout, lower bound, upper bound) followed by a local 64-bit elapsed interval in 100 ns units. All fields are little-endian. The caller must independently establish common sensor identity, unit agreement, complete records, validity, consistent time origin, freshness and no clock discontinuity. The helper cannot establish those facts from bytes.

A reversed window, elapsed value above INT64_MAX, unsupported timeout or malformed extent rejects the entire batch with −1. Otherwise each set bit identifies a sample strictly outside its corresponding closed interval or a finite wait whose interval has elapsed, including equality. Zero milliseconds expires immediately. The all-ones timeout never expires from time alone. Neither endpoint alone causes an out-of-window result. The nonnegative 64-bit return keeps bit 31 distinct from rejection.

This projection does not handle pending requests, cancellation, timer scheduling, concurrent updates or device removal. It never reports to Windows or changes hardware. A future binding requires the actual temperature provider, validated capture and clock behavior, installed WDK definitions, independent sensor calibration and fault handling, and separate approval before any live tests. See the [TM7 identity conflict](tm7.md).

## Reproduction

Run `python3 -B -m platform_checks.wait.replay` on Linux x64 with Python 3, GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13. No device files, private inputs or Windows kit are required.

The matrix initially lacked its helper. An automatic zeroed fixture caused an implicit memset dependency in the freestanding guest. Moving only the fixture to static storage resolved the link. The [matrix](../../platform_checks/wait/matrix.c) includes all lengths from 0 through 660, SIZE_MAX, null and offset buffers, a single high result bit and a malformed last element. Python generates 1,336 distinct cases with a division-based time oracle, including all 256 four-record combinations of four representative observations. Sanitized Linux x64 and QEMU AArch64 each caught all 19 deliberate mutants with zero survivors and successful restoration. The Windows-target object has one external definition and no undefined symbols. No WDK link, Windows execution or hardware acceptance is implied.

| Evidence | SHA-256 |
| --- | --- |
| layout.c | `d65af7948425f33da15bc71398a927e7d800b61e2c6c7f9fd70675b74004a197` |
| layout.obj | `dd4a57ed9029a0848ee81fe833e61ee8ba580d0c457781459604183c6fa1df3c` |
| wait.c | `8704aa14bb5f1cc100f018b657c480aaf30457cf6329af17f43e2788a078d942` |
| matrix.c | `3a7715bb6a7011d49e59e9538dafa9b08b9c7b0e53d739ab14460901b91c2c65` |
| oracle | `ad716c4b92fe8b024d56c37ccabcedd75e81cc679010d06da5c8ab91b405fd3a` |
| ELF | `859d7f232b8dc8f4087c54972d3511526fa563487a083cdcd250ff7dfde78022` |
| COFF | `85ff986b10f7f225cad614cb6c2fe31e0f2b9a8bca4bc01b8ae19b6a121e4048` |
| Public stdout | `f83f2565554e0e3251411eefcf8ac8ffa843baa85f4c504a96233dc0fa9bc118` |
