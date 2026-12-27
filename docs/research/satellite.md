# N08 | Counting satellites used in positioning

The [GPS package audit](gps.md) leaves the actual provider and service protocol unknown. This separate experiment validates a detached Windows satellite summary under an explicit layout assumption. The [helper](../../platform_checks/satellite/satellite.c) reports the number of entries marked as used. A receiver can see more satellites than it uses. Neither count proves GPS, BeiDou, GLONASS or Galileo support individually.

## Independent expectations

Microsoft's [GNSS_FIXDATA_SATELLITE](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/gnssdriver.h#L550-L577) defines a fixed capacity of 64 entries. The [header license context](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE) preserves the WDK terms. The checked Git blob was 06a82c69f35371c48ace328dca57fdb6a39dcf6a.

Microsoft's [count documentation](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/gnssdriver/ns-gnssdriver-gnss_fixdata_satellite.md) and [entry documentation](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/gnssdriver/ns-gnssdriver-gnss_satelliteinfo.md) distinguish visibility and usage. The identifier can be a PRN code or another identifier. No unambiguous constellation mapping follows. Documentation is [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/LICENSE). Only original logic, tests and factual observations are included.

## Detached profile

Use a stable, readable byte span and an independently supplied nonzero expected version. Version equality is a local consistency check. The synthetic version is arbitrary and cannot establish a negotiated DDK version. Under default ARM64 Windows C layout the [type probe](../../platform_checks/satellite/layout.c) predicts four-byte size, version and count at offsets 0, 4 and 8. The array begins at 16. Each 32-byte entry has a four-byte BOOL at relative offset 4. The entire record occupies 2064 bytes. The probe checks compiler assumptions with a project-owned type and inspects COFF constants. Confirmation against installed WDK declarations remains pending.

Require a non-null buffer, exact length and embedded size, matching version and count at most 64. On rejection return -1. Otherwise count nonzero BOOLs within the active prefix and ignore the tail. The helper makes no decision on IDs, coordinates, measurement validity, fix quality, privacy policy or service availability. No live inputs, Windows requests or driver operations are supported.

## Reproduce

Run `python3 -B -m platform_checks.satellite.replay` from a trusted checkout in the [offline environment](wait.md). The initial compile failed with the implementation absent. The [matrix](../../platform_checks/satellite/matrix.c) exercises null, offset and SIZE_MAX inputs, lengths 0 through 2068, each of 64 size and version bit flips and a zero version. A Python oracle counts set bits in a masked selection independently of record layout. The 4,624 vectors combine 68 count choices and 68 selection patterns. Used flags span all 32 bit positions.

Sanitized Linux x64 and QEMU user-mode AArch64 each killed 14 mutants with zero survivors. The restored source reproduced the guest ELF. A freestanding Windows ARM64 COFF object had one external definition and no undefined symbols. No WDK link, Windows execution or Venus observation is claimed.

| Evidence | SHA-256 |
| --- | --- |
| layout.c | f84e9bf21815f073ecb4b4f214eaa25706ceda64b1b7f61a6aae0df2873ce21a |
| layout.obj | cef45839ed32a319f59e1b9a5409cc8ebf57e86daf039872ca9046f299f98b4e |
| matrix.c | 17f18868b7875926f24d6aa7368b2bf2666a086ffae171cfcd2a5e20bb27e7e5 |
| satellite.c | 1d8b2c62163f698cecb2102dfaf037cf432078d9fca61b2fd585cdf518a46f8a |
| oracle | 55bd68f4e1a924769525ae492e7a643e279985f6b1e4e3da65f8e8455816fb2a |
| ELF | 979fbcd10e2c3aadae8c445e40c849fb08035e6aa90b1015f06f2730273cb9c3 |
| COFF | c62d692dc561064cf5b33294e4d99a5de4a3b150870ace91ce7d728cc54b29d5 |
| Public stdout | 4b85ba7028aa9ab8823bc5db93538c1adeef203f793ae6b17b8d897ec5426ad0 |
