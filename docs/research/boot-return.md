# A01 and P09 | Boot manager side effects before load and after return

**A failed load can still reach variable update requests.** BootCurrent alone cannot demonstrate execution. An EFI application returning to its caller cannot establish that the caller returns to the previous OS. Require separate evidence for requests, results, backing store, reset and subsequent boot selection.

## Selected source path

Use the [preboot pins](preboot-sources.tsv) and [additional source index](../../validation/bootreturn/sources.tsv). The 13 additional source files carry BSD-2-Clause-Patent. No external implementation is bundled. The trace assumes the Venus build selects these declarations unchanged. The private replay checks blob identities and text anchors. Branch interpretation is manual.

1. pkg 87–88 includes dsc and front. dsc 269 and 282 select the boot and platform libraries. front 98 and 127 select the device and OEM reason libraries. fdf 146 and 161 name BDS and VariableRuntimeDxe. See [boot selection](boot-trace.md).
2. [BDS](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/BdsDxe/BdsEntry.c#L1095-L1121) can attempt BootNext deletion before resolving the option. For an ordinary non-menu EFI boot reaching [BootCurrent](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/UefiBootManagerLib/BmBoot.c#L1946-L1990), the boot manager requests a volatile variable update before ReadyToBoot. Controller repair and memory accounting can run before [LoadImage](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/UefiBootManagerLib/BmBoot.c#L2028-L2089). The load error return at 2088 skips the later [StartImage and BootCurrent cleanup](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/UefiBootManagerLib/BmBoot.c#L2160-L2213). A prior value can therefore be misleading even if the update succeeded. Other callbacks and later attempts are unmodeled.
3. [Ordinary boot options](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/BdsDxe/BdsEntry.c#L396-L425) and the resolved BootNext branch invoke [platform completion](https://github.com/microsoft/mu_plus/blob/49625b8f6cabe7e4d9797d192c354b14af0490d1/MsCorePkg/Library/PlatformBootManagerLib/MsPlatform.c#L105-L119) after the call returns. This also covers a load failure. The [device hook](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/DeviceBootManagerLib/DeviceBootManagerLib.c#L853-L897) reads MsBootNext, a distinct variable from BootNext. The normal branch calls [SetRebootReason](https://github.com/microsoft/mu_oem_sample/blob/15c43745132537ef047d0fac6403ed78e520f3f8/OemPkg/Library/MsNVBootReasonLib/MsNVBootReasonLib.c#L63-L96), which requests a nonvolatile variable update even for an ordinary successful return. A true MsBootNext can instead reach [a firmware UI indication and warm reset request](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/DeviceBootManagerLib/DeviceBootManagerLib.c#L823-L846). The [priority caller](https://github.com/microsoft/mu_plus/blob/49625b8f6cabe7e4d9797d192c354b14af0490d1/MsCorePkg/Library/PlatformBootManagerLib/MsPlatform.c#L126-L176) does not show that same direct completion hook after its first boot call. No universal return path is assumed.
4. dsc 70 requests emulation. [Store initialization](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Variable/RuntimeDxe/VariableNonVolatile.c#L54-L104) allocates a fresh runtime pool for a zero reserved base. A reserved region can reuse a recognized header. The [driver](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Variable/RuntimeDxe/VariableDxe.c#L586-L602) can initialize emulated writes independently of FVB and FTW. A nonvolatile attribute cannot establish persistence. Require effective library and PCD reports, runtime owner, restore and save providers, handoff blocks, callback behavior and independent [reset](reset-path.md) and [storage isolation](diagnostic-boot.md) evidence.

## A concrete pre-load comparison

[Memory accounting](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/UefiBootManagerLib/BmMisc.c#L211-L377) exits in recovery mode. In the ordinary case only EFI_BUFFER_TOO_SMALL on the zero-size probe sets the existing-variable flag. Defaults mode skips the probe. Given successful table and HOB access, allocation and one matched type with all others unchanged, a changed count **or** a clear existing-variable flag can lead to an update request. The reset condition is separate and dsc 65 requests FALSE. dsc 27 requests production of the memory information HOB. Neither line proves the effective configuration.

The [pure helper](../../validation/bootreturn/pages.c) models this one-type decision. Inputs are synthetic 4 KiB page counts bounded to 2^24 each to keep intermediate arithmetic in range. The minimum is an already resolved value. No HOB parsing, firmware calls, writes or reset behavior is implemented. Mode 0 denotes the recognized probe result, 1 missing, 2 another probe error, 3 default settings and 4 recovery. Zero output rejects the input. Bits 32 through 36 mean calculated, changed, potential request, other probe error and skipped respectively. The low word is meaningful only when calculated.

| Previous, current, minimum | Scenario | Projection |
| --- | --- | --- |
| 12, 8, 0 | Ordinary, recognized | 12, unchanged, no request in the model |
| 12, 8, 0 | Other probe error | 12, unchanged, possible request, error retained |
| 12, 8, 0 | Defaults | 12, unchanged, possible request |
| 13, 8, 0 | Defaults | 10, changed, possible request |
| 0, 0, 1 | Ordinary, recognized | 1, minimum applied after the small nonzero adjustment |

## Reproduce

Use the [baseline toolchain](../reverse-review.md). Run `python3 -B -m validation.bootreturn.replay` from root. Append `--private SOURCES PREBOOT` for exact files named by key from the additional index and the four preboot keys pkg, dsc, front and fdf. Preserve original line endings. No remote fetch is performed.

The initial replay stopped at missing pages.c. The private run checked 17 blobs and 64 anchors and rejected a one-byte truncation per file. Public and private runs used Python integer ratios as an independent arithmetic oracle for 9,484 input tuples. Sanitized Linux x64 and QEMU Linux ARM64 detected all 12 disposable mutations with expected exit codes and reran restored sources. The freestanding Windows ARM64 COFF had no undefined symbols. No WDK build, boot, Windows execution, or hardware acceptance.

### Output summary and SHA-256

```
Private source blobs 17 anchors 64
cases 9484 header 718dce4e338eac068662af80be6b47d6d237c298538f7c88ec63678d8fe56b32
ARM64 ELF fb583e2314b7bd80bec75ce9bacac6d9d1ba1950f441a376f800ef38c7a1ffc5
ARM64 COFF f9cece0d88df35823004a7dc3a67362694be35345e4b02689ab8ae8047c15e0d
1d82cd8bc540d8d9d407cc41f9863d3cc66c074a09306ed0bc37fc392dfec907  ../return174.public
d6faf90c7e78b1ab9b1b69cbf4e7d338602b2e918e7a44e4217885b7043f6003  ../return174.private
5a19c1b027d420805a060ace28b4ba5737dd1a8f6c61fff7a14044e52910f9b8  validation/bootreturn/pages.c
799714a56aa9c112e012aaa57b918e09c5dac8b91d6ede9b929d83dc707ef8da  validation/bootreturn/replay.py
60cf5a92a37454f072419da8947a98845d98894266f15e97a5b8570f641ab425  validation/bootreturn/sources.tsv
dfb67ea77284122f1cbef3d7ede76c35dca8f43bf677736c3da924c33cff45a0  validation/bootreturn/test_pages.c
```
