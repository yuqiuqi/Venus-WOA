# A01 | ACPI handoff evidence and the historical Venus boot report

**A historical boot report exists for the correct board. Its firmware inputs differ from the current reference.** Preserve the loader identity and ordered table chain together. A standalone DSDT or a visible firmware storage device cannot establish what Windows received.

## What changed after the reported boot

The author of [Aloha PR 406](https://github.com/Project-Aloha/mu_aloha_platforms/pull/406) reported Windows boot, KDNET, UFS in UEFI and a bootloader connection. The report does not document Windows UFS, a matching modern Windows build, write isolation or a verified return to stock. The earlier [keyword search](diagnostic-boot.md) missed this PR. Searching by maintainer and device name and tracing the file history found it.

| Revision and Venus APRIORI | UFSDxe selection under the device directory | Selected EFI Git blob |
| --- | --- | --- |
| [Initial merge](https://github.com/Project-Aloha/mu_aloha_platforms/blob/deee73cb54dbbca16cb61ee62405f763df48362e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc) | PatchedBinaries | 6e23ba99ae880ec27732cbcdb905b7bce4ddba19 |
| [2412.74 reference](https://github.com/Project-Aloha/mu_aloha_platforms/blob/994c2a064372aa56213f8ad79bda02d8b8e81c75/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc) | PatchedBinaries | 6e23ba99ae880ec27732cbcdb905b7bce4ddba19 |
| [Project pin](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc) | Binaries/QcomPkg/Drivers/UFSDxe | 867f88f0e85e514364c017b8f3edefa9fb88aa27 |

[Commit 0103fae](https://github.com/Project-Aloha/mu_aloha_platforms/commit/0103fae4b2fa4d978709b8570d415b037a13c62a) removes patched UFSDxe use. It does not establish the behavioral effect. To reproduce the manual comparison, inspect APRIORI.inc, DXE.inc and DXE.dsc.inc in each linked directory. All three select the indicated INF at each revision. Compare its FILE_GUID and the repository tree metadata for the selected relative filenames. Use complete Git trees at the three revisions. Both directories existed at the initial merge, so searching by basename alone gives ambiguous results.

* The INF blobs b3e239483d00abb741a515495fe2a647540d2a10 and 4630a2dcffdf03f13fe98ff71bb5a3b2613106db share GUID 0D35CD8E-97EA-4F9A-96AF-0F0D89F76567.
* The selected DEPEX blob 098cfdc1c3cdcb302015de99c074d4b6c21240aa and ACPI/DSDT.aml blob e7c630f0f708d5905a49ab98d46fd7ce0f438fc0 agree across all three. The selected EFI blobs differ. These are repository identities only. Require the actual generated firmware inventory and dispatch evidence. No binary was fetched for this comparison. The [source rights](boot-trace.md) do not grant assumed binary rights.

**Where to look for build evidence.** At the project pin the [platform builder](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/PlatformBuild.py#L253-L257) and [alternate configuration](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/PlatformBuildNoSb.py#L253-L257) request PCD, DEPEX, FLASH, BUILD_FLAGS, LIBRARY, FIXED_ADDRESS and HASH reports by default. The [device workflow](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/.github/workflows/build_device.yml#L28-L36) selects the CI artifacts directory. The [packaging function](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/build_uefi.py#L206-L232) moves FD and image files there. It does not move the report. Request an authorized redacted text report from the exact Venus build workspace, including library resolution, generated dependencies, FV inventory and selected module identities. Confirm constructor lists separately. Neither an archive name nor a predicted dispatch order proves runtime execution. No upstream build was invoked.

**DMA state before handoff.** The [parent change](https://github.com/Project-Aloha/mu_aloha_platforms/commit/1863837003b3641389bca26d76f1fe8cbca50cc7) is a separate lead. At the project pin the SM8350 [PrePi source](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/Library/PlatformPrePiLib/PlatformUtils.c#L41) calls MmuDetach. See [boot inventory](boot-sources.tsv) qc line 57 and [preboot inventory](preboot-sources.tsv) mem line 81 for the library selection and Venus SMMU declaration. The [shared helper](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/QcomMmuDetachHelperLib/QcomMmuDetachHelperLib.c) has bounded polls at lines 97–104 and 125–132 without returning timeout status from those routines. Its cleanup includes exceptions for tracked contexts. Both C headers identify MIT. Blob IDs are cca3c370ac696d5133957d81f2a462ff001dacb0 and 2cbd37f2009ea600f79a8de545f5cff34ff100bc. This raises a separate return-state question even for RAM-only code. Require evidence of effective dispatch, quiescence, ownership and restoration. The source cannot establish which streams were changed or whether any operation succeeded.

A separate [Venus XNU report](https://github.com/Sulee7z/UniXNU-venus/blob/9b1402a99d9ee37d8aa4a980eceff18a4c993e02/XNU-ENTRY.md) identifies candidate 22be06db… and reports transfer acknowledgement with native entry pending. [Another record](https://github.com/Sulee7z/UniXNU-venus/blob/9b1402a99d9ee37d8aa4a980eceff18a4c993e02/PRELINKED-RUNTIME.md) describes a kernel panic. No code rights assumed. Different payloads, transfer acknowledgements and screen reports cannot validate this Windows path. No footage was verified.

## Detached envelope check

[Inspect](../../validation/handoff/chain.go) consumes a trusted caller's immutable, preselected byte slices and address labels. It has no collection, device or firmware API. The caller must establish the board, exact firmware revision, selected EFI ACPI configuration pointer and one stable snapshot generation. A shared label cannot attest provenance or freshness. Keep any future raw captures and digests private. Exclude licensing tables such as MSDM before collection. A missing entry blocks this complete-list profile. Do not remove entries and relabel the result complete.

The [ACPI specification](https://uefi.org/specs/ACPI/6.5_A/05_ACPI_Software_Programming_Model.html) sections 5.2.5–5.2.11, [UEFI table protocol](https://uefi.org/specs/UEFI/2.11/20_Protocols_ACPI_Protocols.html) and [pinned MU implementation](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Acpi/AcpiTableDxe/AcpiTableProtocol.c#L921-L997) inform the following restricted profile. Consult MU lines 145–175, 734–795 and 963–995 for publication and both installation orders. MU file blob 73425f038dde34cf694776723a2b1f2fb137749b, BSD-2-Clause-Patent. No implementation copied.

1. Require 5–512 disjoint nonzero-address spans up to 16 MiB combined. These are local limits. Check the final occupied byte without forming an overflowing exclusive end. A missing, repeated or unrelated span fails.
2. Require a 36-byte revision 2 RSDP, reserved zeros, and separate zero byte sums over 20 and 36 bytes. Follow the 64-bit XSDT address at byte 24. Resolve addresses only in the detached map. Check ordinary SDT lengths and checksums. Require the full ordered list of eight-byte entries starting at byte 36.
3. Require a unique first FACP of at least 148 bytes, matching XSDT OEM Table ID and a unique IORT of at least 48 bytes. Preserve distinct SSDTs even when their signatures match. Do not follow FACS or RSDT. Unknown ordinary entries remain opaque. Only the envelope is checked. A synthetic header alone cannot establish valid AML, IORT nodes or a valid FADT revision.
4. The specification prefers usable nonzero X_DSDT. This MU comparison additionally requires the 32-bit pointer at byte 40 to mirror the extended pointer at 140 below 4 GiB and be zero otherwise. A disagreement blocks the profile. Do not fall back to an unrelated captured copy when the extended address is missing. Successful checks return DSDT and IORT hashes plus an ordered digest over each little-endian 64-bit address and its exact bytes, starting with RSDP and XSDT, then the listed tables, then DSDT. The generation label is external to the digest.
5. Require independent payload lineage and parsed contents before attributing any storage behavior. A checksum-correct replacement at the same address changes the digest. This helper neither repairs nor evaluates AML. The [raw IORT checksum discrepancy](ufs-storage.md), [STOR request](boot-trace.md), DMA ownership, final memory map and successful handoff remain separate evidence requirements.

[Windows discovery](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/acpi-system-description-tables.md) (CC BY 4.0) and [Win32 retrieval](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemfirmwaretable) cannot supply a complete address map from a list of DWORD signatures. Repeating a first-match read cannot resolve duplicate signatures. [Linux sysfs](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/drivers/acpi/sysfs.c#L278-L367) instance ordering likewise cannot substitute for EFI pointer order. Preserve inventory observations separately and treat unresolved instances as unknown.

## Search notes

The specialist query `"Xiaomi Mi 11" "venus" Windows UEFI RAM transient chainload boot log firmware build SHA256` and maintainer history led to the reports above. Git history for Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/PatchedBinaries/UFSDxe.inf at the project pin identified the removal commit. No installer or payload is required.

| Query | Decision |
| --- | --- |
| `site:github.com/Project-Aloha/mu_aloha_platforms "BuildReport" "xiaomi-venus"` and `%E5%B0%8F%E7%B1%B311%20%E9%AA%81%E9%BE%99888%20Aloha%20UEFI%20%E7%BC%96%E8%AF%91%E6%8A%A5%E5%91%8A%20BuildReport%20%E4%BE%9D%E8%B5%96%20%E6%97%A5%E5%BF%97%20Windows` | No verified report. Inspected pinned build and upload paths directly. |
| `site:uefi.org/specs/ACPI/6.6 X_DSDT DSDT different OSPM nonzero RSDP checksum` | ACPI pointer and checksum rules. |
| `site:github.com/microsoft/mu_basecore AcpiTableProtocol.c Fadt3 Dsdt3 BASE_4GB` | Search surfaced related EDK2. Used pinned MU directly. |
| `site:github.com/tianocore/edk2/issues X_DSDT FADT duplicate checksum` | No board-specific issue verified. |
| `Windows ARM64 GetSystemFirmwareTable DSDT XSDT missing duplicate table ACPI Microsoft` | Duplicate retrieval limit. |
| `%E5%B0%8F%E7%B1%B311%20%E9%AA%81%E9%BE%99888%20Windows%20ARM%20ACPI%20XSDT%20DSDT%20%E5%90%AF%E5%8A%A8%20%E8%A1%A8%20%E6%A0%A1%E9%AA%8C` | UTF-8 encoded Chinese query. General guidance only. |
| `site:uefi.org UEFI 2.11 ConfigurationTable GUID RSDP ExitBootServices` | Configuration table timing. |
| `site:github.com/acpica/acpica tbxfroot RSDP checksum ACPI XSDT` | Unrelated implementation. Excluded. |

## Offline reproduction

Use the pinned Go 1.27.5 Linux amd64 environment, QEMU user 10.0.13 and LLVM 19.1.7 with Python 3.12. The only Go dependencies are standard library packages. From a trusted checkout run

```sh
python3 -B -m validation.handoff.replay
python3 -B -m validation.handoff.replay --private SAMPLES
```

Only the second command needs the authorized [reference DSDT](../M0-offline-evidence.md) named venus-dsdt.aml. That run verifies the exact SHA-256 and raw STOR marker before piping unchanged bytes into the two Linux tests. Each accepts the raw table behind synthetic parents and rejects a truncated input. The tests never claim an installed capture.

Initial test compilation lacked the implementation. TestBoundary then exposed an overflow check rejecting the last representable byte. Checking the inclusive final byte and subtracting sorted starts fixed the reproducer. The client exercises all single-bit changes and truncations of the five synthetic spans, dual pointers, replacement, ordering, generation and resource limits. Independent review found three surviving mutations despite full statement coverage. The original 513 zero spans failed unrelated checks, the exact aggregate boundary was missing, and duplicate FACP fixtures were short. The corrected cases use otherwise valid 512 and 513 span graphs, 16 MiB and one byte over, and two full FADTs alongside IORT. A later blind review found that removing the first-entry FACP rule also survived. Swapping the two XSDT entries preserves the checksum and isolates this rule. The final suite includes checksum-preserving identity, revision and length changes. All sixteen disposable mutants failed at the expected assertions on both Linux targets. Native Go statement coverage was 100% for this package only. The Windows ARM64 PE is a cross-compiled test executable, never run. No WDK build, image, hardware test or permission to boot.

```
Linux amd64 and arm64 efd45e17baf455b53839e9f47a4b6dd76a2976dbaa76ca2a6ea9ff772e6072fa 69f390b64ae97eea2bac0e83c66b56e4d4f4f399c64f468bdcfcaaf1ea7beec0
Windows arm64 test PE, compile only 044f9e5afc9be8dda42a79533214d7e58675e075252e74a614080258eacaa222
a4b76f7ed0d76b14aba2a91d7a16cd187083f9f7166c2d107361c10b3bc7f59d  ../handoff163c.public
ea4f16477e3564d01f8a242f114b5b16333e8d9f9810b77095f13295133b9f8e  ../handoff163c.private
25e17f3816ebed52690cd6b5758d8e338a1783c6b469f1be85e8b1638686c5d0  validation/handoff/chain.go
946689d76a30a7a73b9da74ecfca61b20c6eeb28735374e1ce23d2d4f352d079  validation/handoff/chain_test.go
db869c67f22f3cec2d90c4dfb620a87dd2ca7eba1cad4d259e5a6ca11b6d66da  validation/handoff/go.mod
9d70a7b5f373a9d7d44c0c76949b220ccedd51c1630e0c8a180a86b027f9104e  validation/handoff/replay.py
```
