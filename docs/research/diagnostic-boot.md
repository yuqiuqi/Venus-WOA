# First diagnostic boot | Venus decision record

**Physical entry remains blocked.** The shortest useful target is a bounded firmware diagnostic with independently verified return and no persistent effects. Even an application that makes no writes cannot guarantee that its caller, earlier firmware or failure handlers leave storage unchanged.

## Firmware specialist findings

Use the [18 pinned source records](preboot-sources.tsv) by key. The [Aloha target](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/README.md) is xiaomi-venus. The [existing source chain](boot-trace.md) establishes package and submodule identities. Aloha's two-condition root license and file headers apply individually. The MU source files inspected here carry BSD-2-Clause-Patent identifiers. No redistribution of platform components is assumed. This project adds only original analysis, checks and identifiers.

**Fit.** cfg, fdf lines 23–25 and mem line 30 agree on containment of the declared FD. Its start is 266,240 bytes into the Venus reservation. Its end coincides with the reservation end. This leaves zero trailing margin. It proves neither payload fit after packaging nor the live memory map. The default Android header is v3. post lines 42–70 allow a device override. Its Android DTB paths at 103–105 and 134–137 concern versions 2 and below. Require the effective build arguments and the tree actually selected by the bootloader. Keep the [Linux FDT selector](root-visibility.md) separate.

**Potential writes before OS entry.**

1. pkg 87–88 selects dsc and front. dsc 443 and fdf 128 name AdvancedFileLogger. The emulated-variable declaration at dsc 70 cannot exclude filesystem operations.
2. inf 67–68 says TRUE. The counterexample is the access library at inf 36 and dsc 319. Its lib 45–46 requires gAdvancedLoggerProtocolGuid. At the pinned MU revision, autogen 559–575 can combine module and library dependencies with AND and has exceptions. Require actual generated dependencies, producer availability, dispatch order and effective library resolution. Either dispatch or non-dispatch needs proof.
3. If dispatched, logger 613–627 exits on a successfully read disabled policy. A policy lookup error proceeds to registration. Lines 371–386 register for Simple File System and immediately process existing handles. Lines 242–266 and 194 reach device setup. The readme 35–47 describes these defaults.
4. access 92–125 attempts a writable directory open. If it fails, the force flag can permit a creation attempt. defaults 95 sets the package default true. The adjacent comment mentions non-USB devices. Do not assume a media filter from prose. Even with force false, an existing accessible directory permits the later file path.
5. During setup, access 627–684 checks matching log files. Lines 172–176 can request deletion on size mismatch. Missing files can be created and initialized with writes at 213 and 323. This can precede a later ReadyToBoot flush. Volume failures or read-only enforcement could prevent the operations. Effective PCDs, writable handles, policy and actual writes are unknown. This single path does not exhaust the write audit.

**Protection.** front 80–88 selects a null thermal check, a platform power service and a null power hook. thermal 13–31 reports good and lacks mitigation. nullinf 21 and null 18–22 identify an empty hook. power 35–46 reports good on an absent ChargerEx protocol or query error. Its affirmative result cannot attest fresh protection telemetry. [Android transport](battery-history.md) can also leave cached readings and [BCL](bcl-interrupts.md) lacks interrupt translation. Neither path proves whether independent PMIC protections remain active during a firmware stall.

## Critical path and stop gates

| Boundary | Required evidence before advancement |
| --- | --- |
| Offline preparation | Exact board variant, OS and firmware identities, signed provenance, build graph, generated policy, caller and return contract, reserved memory and every possible persistent effect. Include watchdog logs, slot accounting, boot variables, firmware provisioning and opaque drivers. |
| Recovery independent of candidate | Authenticated matching full stock recovery set, verified backups and restore evidence, rollback eligibility, slot success and retry state, no pending recovery, OTA or snapshot merge. The [32 MiB prefix](../M0-offline-evidence.md) is insufficient. No assumption of vendor rescue access. |
| Earliest future diagnostic | Separate owner authorization and suitable independently recoverable test hardware. Demonstrate bounded timeout, independent reset and thermal/current protection, accessible output, no storage side effects on entry, return, stall, exception and power loss. A timeout, stale sample, ambiguous reset or changed state stops progression. No automatic retry. |
| Loader handoff | Same-generation EFI configuration pointer, both RSDP checksums, ordered XSDT, FADT to DSDT edge, installed STOR, IORT, interrupt and PEP state, memory map and handoff result. Require [DMA ownership](iort-routing.md) and verified storage isolation before enabling any storage-dependent stage. |
| Windows inventory | Separately authorized licensed environment. Verify actual board and build, signed ARM64 model eligibility, ranking, PnP problems and independent driver behavior. Preserve data minimization. No forced binding. |

The first two boundaries can be researched in parallel. Neither requires completing every peripheral. The critical path is the slower of platform side-effect review and independently verified recovery plus protection evidence, followed by separate authorization, diagnostic observation and only then OS bring-up. No defensible physical date follows from software progress alone. [Reset ownership](reset-path.md) and the actual ABL invocation and return path are still unknown.

The [LineageOS Venus configuration](https://github.com/LineageOS/android_device_xiaomi_venus/blob/513d6ce00d14c07e219582f9199a56f72e43e96a/BoardConfig.mk) and [common file](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/50306ca2f44c8bce1f1632c8fa10c34a8463d902/BoardConfigCommon.mk) (Apache-2.0) suggest A/B, header v3 and recovery resources in vendor_boot. They cannot establish the exact stock layout. [AOSP slot accounting](https://source.android.com/docs/core/architecture/bootloader/updating), [Virtual A/B](https://source.android.com/docs/core/ota/virtual_ab), [UEFI BootNext consumption](https://uefi.org/specs/UEFI/2.10/03_Boot_Manager.html) and [watchdog and return semantics](https://uefi.org/specs/UEFI/2.10/07_Services_Boot_Services.html) give concrete reasons to audit the whole path.

## Windows specialist findings

[Windows ACPI discovery](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/acpi-system-description-tables.md) starts with the EFI configuration table. If Windows ever starts, [enumeration](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-enumsystemfirmwaretables) and [retrieval](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemfirmwaretable) are user-mode APIs. Duplicate signatures limit retrieval to the first matching table. Treat that inventory as incomplete. Keep raw tables, identifiers and addresses private.

A WDK build is independent of offline analysis and firmware review. [Microsoft's toolchain matrix](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/other-wdk-downloads.md) pairs WDK 26100.6584 with VS 2022 and 28000.3231 with VS 2026. The [runner inventory](https://github.com/actions/runner-images/blob/21e90020d532b119cd1785586e036ba5e1e6f539/images/windows/Windows11-VS2026-Arm64-Readme.md) lists extension 10.0.28000.2 alongside WDK 10.1.26100.6584. The extension cannot substitute for the kit. See [runner migration](https://github.com/actions/runner-images/issues/14602) and [failed hosted validation](windows-replay.md). No further run authorized. Microsoft driver documentation is CC BY 4.0. No rights to Windows media or vendor binaries follow.

## Community and search record

[Mu-Qcom Venus](https://github.com/MoonisReal/Mu-Qcom/blob/26d51515ebba0d215b38f7012618375cbe8d11b1/Status.md#xiaomi-mi-11) reports firmware UFS visibility, Windows boot and display, one CPU core and no Windows UFS or USB support. The project describes BSD-2-Clause and GPLv2 exceptions. [Historical status](https://github.com/woa-venus/Xiaomi11-Guides/blob/3e37deed3ab18324833160c7c90baab221059110/Status.md) and the [24H2 warning](https://github.com/woa-venus/Xiaomi11-Guides/blob/3e37deed3ab18324833160c7c90baab221059110/en/3-install.md) lack our required version-bound safety evidence. No reuse rights assumed. Aloha issues [414](https://github.com/Project-Aloha/mu_aloha_platforms/issues/414) and [756](https://github.com/Project-Aloha/mu_aloha_platforms/issues/756) concern source duplication and proposed initialization changes. Neither identifies installed tables.

GitHub issue and PR searches for venus in Aloha and Mu-Qcom and boot in Xiaomi11-Guides returned no matches through the connector. The Daniel224455/Mu-Qcom-Venus-Mi11 UFS query returned HTTP 422. Search coverage is incomplete. No video frames or transcript verified. Chinese queries are UTF-8 percent encoded to preserve exact inputs in an English record.

| Search | Disposition |
| --- | --- |
| `%E5%B0%8F%E7%B1%B311%20venus%20%E9%AA%81%E9%BE%99888%20Windows%20ARM%20UEFI%20%E4%B8%B4%E6%97%B6%E5%90%AF%E5%8A%A8%20%E4%B8%8D%E5%88%B7%E5%85%A5%20%E9%BB%91%E5%B1%8F%20%E8%AE%BA%E5%9D%9B%20%E8%A7%86%E9%A2%91` | Historical guide and unrelated ROM. No proof of temporary entry. |
| `Xiaomi Mi 11 venus Windows ARM64 UEFI boot demo site:youtube.com` | [Video metadata](https://www.youtube.com/watch?v=UiLTDZ3XVl8) lacked an identified Venus handoff. |
| `site:github.com/Project-Aloha/mu_aloha_platforms/issues Xiaomi venus boot UFS ACPI` | Aloha target list. Source inclusion only. |
| `site:github.com/woa-venus/Xiaomi11-Guides/issues 24H2 boot` | The guide warns against 24H2. No validated alternative build. |
| `site:uefi.org ACPI XSDT X_DSDT byte offsets RSDP FADT 6.5` | [ACPI 6.5A](https://uefi.org/specs/ACPI/6.5_A/05_ACPI_Software_Programming_Model.html) gives pointer selection and checksum rules. |
| `site:learn.microsoft.com Windows ARM ACPI XSDT FADT RSDP boot UEFI tables` | Windows table overview links firmware to RSDP. Require the FADT edge. |
| `SM8350 Xiaomi venus mainline Linux u-boot edk2 bootloader UFS patches site:lore.kernel.org` | No search hits. See the Razer-only report in the [PCI comparison](root-visibility.md). |
| `%E5%B0%8F%E7%B1%B311%20WOA%20%E5%8F%98%E7%A0%96%20%E6%95%91%E7%A0%96%20recovery%209008%20%E6%8E%88%E6%9D%83%20%E7%B1%B311%20venus%20site%3Abilibili.com` | [Recovery video metadata](https://www.bilibili.com/video/BV1Qg4y1r7Le/) advertises a service. No independent restore evidence. |
| `"AdvancedFileLogger" "PcdAdvancedFileLoggerForceEnable" mu_plus logs USB issue` | [MU design](https://microsoft.github.io/mu/dyn/mu_plus/AdvLoggerPkg/AdvancedFileLogger/ReadMe/) explains defaults. Pin implementation separately. |
| `site:github.com/microsoft/mu_plus/issues AdvancedFileLogger FileAccess directory policy` | Release notes and hardware port work cannot establish deployed policy. |
| `"ThermalServicesLibNull" "PowerServicesLib" ChargerEx xiaomi venus` | Generic Frontpage examples. Inspect the actual selections instead. |
| `%E5%B0%8F%E7%B1%B311%20UEFI%20%E6%97%A5%E5%BF%97%20%E6%96%87%E4%BB%B6%20%E5%86%99%E5%85%A5%20AdvancedFileLogger%20%E9%AA%81%E9%BE%99888%20%E6%B8%A9%E6%8E%A7` | Different board and Android policy. Excluded. |
| `site:uefi.org EFI_FILE_PROTOCOL EFI_FILE_MODE_CREATE Delete file system protocol` | [UEFI file protocol](https://uefi.org/specs/UEFI/2.11/13_Protocols_Media_Access.html) defines possible effects. It cannot prove dispatch. |
| `site:github.com Project Aloha venus xiaomi-venus bootpack.json AdvancedFileLogger` | Project listing only. The targeted bootpack.json lookup returned 404. |
| `site:github.com SM8350 Venus battery_chg_write GLINK_STATE_DOWN stale cache` | Related kernel implementations. No independent proof of firmware protection. |
| `"Xiaomi Mi 11" "Venus" Windows UEFI charging Mu-Qcom youtube` | Mu-Qcom status, plus unrelated Android tutorials. |
| `%E5%B0%8F%E7%B1%B311%20%E6%A0%87%E5%87%86%E7%89%88%20%E9%AA%81%E9%BE%99888%20Windows%20%E7%A7%BB%E6%A4%8D%20UEFI%20%E6%BC%94%E7%A4%BA%20site%3Abilibili.com` | Repair clips only. No verifiable Windows handoff. |

## Reproduction

Run from a trusted Linux checkout with Python 3.12. For the last command use a separate stable directory with the exact unmodified text blobs in the manifest, each named by key. The audit treats upstream files only as data.

```sh
python3 -B -m unittest validation.preboot.check_audit
python3 -B -m validation.preboot.mutations
python3 -B -m validation.preboot.audit SOURCES
```

The initial test could not import the missing audit. The implemented checker passed the envelope and policy cases. It rejected removal of each of 70 line markers in memory and restored the original comparison. Review identified an untested upper bound. Removing the end check initially survived because the old oversized spans failed input validation first. Tests now accept a one-byte reservation at the last 64-bit address and reject two bytes there. The original one-byte overrun mutant also disturbed the end bound and caused an exception. Moving the fault to the compared FD end isolated the intended assertion. The public tests killed all four disposable Python mutants. Source pins, markers and a conditional model cannot establish effective builds or runtime. No firmware, Windows code or ARM executable was run by this audit.

SHA-256 below covers mutation stdout, private audit stdout and the reviewed inputs in this repository.

```
63aa6eef16b3109add23261a07c678072224c1e306c05beaf041d8cb5025c589  ../preboot162b.public
e317008231c8933a3c7178cf9bd89fcb216d89d84330dc547f84d46cb84d0dd4  ../preboot162b.private
bc11aea91038223629ede4f17a8c6490c00a24639789da8f48081a0218af97d5  validation/preboot/audit.py
abeb4ef4844763377c34e63c556c53677b3a56a1d56dc91e84f6a2245554e798  validation/preboot/check_audit.py
ae1a0a0142949a727ca13c37abb8a8a9db3e8df766e46a513229de75e0ecf57d  validation/preboot/mutations.py
38995d4330204004f10e0d449eb50e81d1bfc0052a394bc2bee7c2b12054a812  docs/research/preboot-sources.tsv
5d1458bf1c7eec4a46352c102348bdf5dafee256cba2fad3cec50c77ee3607ec  skills/venus-offline/SKILL.md
```
