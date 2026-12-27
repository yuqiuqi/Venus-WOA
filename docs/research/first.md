# A11 | Windows first-interrupt assertion comparison

The [reference button map](buttons.md) uses PM01. Its GPIO controller method lists pins 7 and 6 as high overrides. Under Microsoft's ActiveBoth convention the first interrupt after connection corresponds to assertion. For a synthetic observation at the interrupt instant, this yields the following comparison.

| Role | Resource index | PM01 pin | First asserted level | Mismatch bit |
| --- | ---: | ---: | --- | ---: |
| Power | 0 | 7 | High | 1 |
| Volume up | 1 | 198 | Low by default | 2 |
| Volume down | 2 | 6 | High | 4 |

A later sample can differ from the assertion level. There need not be any interrupt during a particular observation window. A line already asserted when connected can produce an immediate interrupt. Neither a missing observation nor a delayed GPIO read is a valid level input to this comparison.

## Windows contract and source identities

Microsoft's [ACPI button device](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/hid/acpi-button-device.md) identifies Hidinterrupt.sys for ACPI0011. The reference collection and first three control associations match the Windows 10 desktop example at lines 123–162. That example also includes Home and rotation lock. It does not establish Windows 11 ARM64 enumeration, driver selection or required controls for Venus.

[GPIO controller method](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/gpio-controller-device-specific-method---dsm-.md#L34-L58) defines the controller UUID, revision 0 and function 1 high list. [GPIO requirements](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/general-purpose-i-o--gpio-.md#L22-L36) explain initial assertion and the default low convention. The specific memory-mapped requirement for PNP0C40 cannot be transferred to ACPI0011 on this evidence. Source blobs in link order are 722354d1380b64a84a4a30fb5e70f30ed0ba2ed3, 87f63713b74c3d1ff6a46122590e4785172190bd and 6f9bcbf4e1ae750864d988cef04f46879d41fbeb. MicrosoftDocs/windows-driver-docs uses [CC BY 4.0 for documentation](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE). This is original analysis. No examples, firmware or third-party code are included.

The [private check](../../platform_checks/first/replay.py) reuses the pinned DSDT and BTNS projection, checks the PM01 method selector, support byte 3 and high list, and pins both normalized device bodies. The revision is a caller assumption from the specification. No method execution is inferred from the disassembly. The [GIO0 high list](audio-wake.md) belongs to a separate controller. The [Linux software fallback](debounce.md) does not supply Windows observations.

## Offline comparison

[venus_first_irq](../../platform_checks/first/first.c) joins the existing association and polarity helpers. Supply 34 readable aligned uint64 words. The first 26 use [buttons.h](../../tools/buttons.h), then PM01 encoded as 0x504D3031, revision 0, mask 3, two override pins in either order and three binary levels in resource order. Provider and descriptor provenance, edge mode, UUIDs, signal capture and the first-interrupt qualification must be established separately. A matching integer label alone cannot prove identity. This local profile rejects nonmatching associations and malformed evidence with −1. The remaining results combine mismatch bits by role, independent of order. Zero only means agreement with this convention.

Run `python3 -B -m platform_checks.first.replay` on Linux x64 with Python 3, GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13. Add `--private SAMPLES` for the pinned venus-dsdt.aml with iASL 20250404. Eight disassembly alterations failed as expected.

The matrix initially lacked its helper. A local constant array then caused an unresolved memcpy in the freestanding guest. Giving the immutable fixture static storage removed the implicit copy. A stale oracle key in the reordered-input test was corrected to oracle.inc. Both entry points then passed. The 656 distinct cases cover 576 order and level combinations and 80 malformed or conflicting observations. Sanitized x64 and QEMU AArch64 each killed 19 mutants and passed after restoration. Review reproduced a false pass for a suffixed symbol in the original substring check. Each dependency omission now requires the complete LLD 19.1.7 output, including three references to the missing polarity function or one to the missing association function from venus_first_irq. Both omissions failed as expected. Eight altered diagnostics covering extra suffixes, additional errors, wrong callers and missing references were rejected. Together the three objects linked into a temporary ARM64 diagnostic DLL with one export, no imports and zero entry point. The image was never loaded. The full helper link and WDK build remain separate blockers.

Require the actual installed namespace, working PM01 provider and PMIC dependency, verified controller capabilities and initial polarity, independent interrupt observations, wake and input tests on an authorized platform before claiming support.

| Evidence | SHA-256 |
| --- | --- |
| first.c | `a2571d27eb477fddbfcc29bad2805a38bc7c61f7883960b7775cfb1c53fdd28b` |
| matrix.c | `f70e25aee4b7000c997d157b8ba38543350c54a6c16e80e6e03749f1e00ebf09` |
| oracle.inc | `0115ee7ffc5d6eddf44453f48cda0af08b3777080a9d4b79548a2aafbb173a73` |
| guest | `ad01f16e99d03ef14eec7d3f89b0de251958adf57633d7ef27d47024c97116b1` |
| buttons.obj | `3d35cde9b32e80c25e2642ff8ff154553f0c1bcdeacef495b783add38f22ffe8` |
| first.obj | `ecaa753abb2b5ad80cb717128fd3a873fc5bdc358ffd3131e1c214d9899f7dcf` |
| polarity.obj | `17284e9a52503b927dcd42e739e61dba57c74a01bc1bad20079295c01ef7957d` |
| trio.dll | `5215d8a07ba08ba0f654ac462465e43ad8ce80e28ae702e6ad1043a4c4c70b43` |
| Public stdout | `3e82b75a9fef843bc86868b87a3224c3c10a5d8e32b0873dca3a8dfccd2a91de` |
| Private stdout | `6154c8501b4c8f136fbd722bd4db4aee559807469a5dfc4e6a5c0d76e42ef687` |
