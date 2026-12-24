# Power, thermal and charging driver research — M1 evidence
**Date:** 2026-12-24. **Target:** Xiaomi Mi 11 standard (venus, SM8350). **Evidence tier:** static inspection only. No Windows driver was compiled, loaded or exercised; no device connection, flash or charging experiment occurred.

The [passive response follow-up](battery-response.md) compares battery property numbering, traces the router and ACPI dependencies and tests a synthetic decoder. The original M1 findings below remain historical.

## Decision
Power support is not one driver. First establish the lawful PMIC communication path and trustworthy telemetry; then map Windows battery/power events and thermal-policy integration, and only later establish vendor-supported charging capabilities. The goal includes original advertised 55 W wired, 50 W wireless and 10 W reverse wireless charging. Those are target capabilities, not safe setpoints, achieved wattages, or proof that Windows can negotiate them. All physical validation is explicitly deferred.

## Newly inspected primary sources
The exact MiCode branch tip was resolved to `7db0abb6726f611eedbbe92bbf8a4291c0dcdb69`. The following files were read via their pinned revision; identifiers below are Git blob SHAs reported by GitHub (not signatures or redistribution permissions).

| Source | Git blob SHA | Observation |
|---|---|---|
| [MiCode battery charger](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c) | ce0db5a32b882bf84f9e103d1d9ceacb3a189c25 | GPL-2.0-only; separate battery, USB and wireless power-supply property maps, telemetry and notifications through the PMIC communication client. |
| [MiCode PMIC GLINK](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/pmic_glink.c) | a0a184b39bd23421582289fc81a267f6e033d37e | GPL-2.0-only; client registration, RPMsg transport and subsystem-state notifications. |
| [Community Venus battery charger](https://github.com/AOSP-for-venus/platform_kernel_xiaomi_venus/blob/965fd384c0ee0c0d11ec778e79b11935f9e180d7/drivers/power/supply/qti_battery_charger.c) | 20f2c59e7988810c2b5a3dcb5d1339c02674fb80 | GPL-2.0-only; independently inspected community variant exposes analogous property maps, not the exact MiCode blob. |

The MiCode charger maps status, health, capacity, voltage, current and temperature for battery telemetry, online/voltage/current/temperature for USB and online/voltage/current for wireless telemetry. It registers a PMIC GLINK client. Both charger sources contain handling for transport-down state and cached readings; the MiCode GLINK implementation notifies clients about up/down state and uses RPMsg. These establish architectural dependencies, not a complete interface contract for the current HyperOS firmware. An Android kernel module cannot serve as a Windows kernel driver.

The source also contains vendor-specific charging and wireless functionality. That is a reason to seek authorized platform documentation and hardware identities, not to transplant vendor commands or infer a safe charging policy. No protocol opcodes, register values, thresholds, authentication steps, or source code are reproduced here. GPL source and its derivative works cannot simply be relicensed under the project's Noncommercial license; follow [third-party gate](../../THIRD_PARTY.md).

## Actual stock and reference device-tree cross-check

From the previously verified official stock archive sample `OS2.0.6.0.UKBCNXM` (only the first 32 MiB; no full archive hash claim), the DTB/DTBO hashes are recorded in [M0](../M0-offline-evidence.md). Static FDT traversal on the stock DTB found ten parseable entries. The three base descriptions named Lahaina V2.1, V2 and v1 each declare `qcom,pmic-glink` and `qcom,battery-charger`. They also declare a battery-debug interface; this is not a proposed production dependency. The model names in the same image also include other SoCs; do not select a base or overlay merely because compatible strings match.

The stock DTBO entry 27 is the previously identified Venus overlay: its 1,663 nodes include the descriptive names `battery_cdev` (two), `wireless_therm` (two), and `thermal-message` (one). The Aloha Android Venus DTB (4,033 nodes) declares the same types of thermal names plus PMIC GLINK, charger and RPMsg endpoint names. An absent status field is not proof of enablement at runtime. No overlay was applied, no board revision was selected, and no register values were interpreted as hardware configuration.

## Candidate Windows reference stack

At [pinned Lahaina reference commit](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/tree/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8), the following six INF texts were read individually. All six declare NTARM64 model sections with the Windows 10 build 16299 minimum decoration; this shows an intended architecture/INF condition only, not compatibility with any Windows 11 release. Their associated driver and catalog files were **not** downloaded, inspected for signatures, or deployed.

| Reference INF | Declared class | ACPI text IDs in INF and Venus DSDT | Reference DriverVer | Git blob SHA |
|---|---|---|---|---|
| qcbattminiclass8350.inf | Battery | QCOM1A2A | 1.0.3451.3300 | c83982bc6f29527092d056165d544f8d1877bdaf |
| qcfgbcl8350.inf | System | QCOM1A77 | 1.0.3933.9300 | f6e2fd82aa0b34a73935155887ed778aa6fce237 |
| QcPmicGlink8350.inf | System | QCOM1A8E | 1.0.3959.8900 | b4744e369f141533b29407b81fa3e4424696fae7 |
| qcadc8350.inf | System | QCOM1A11 | 1.0.3933.9300 | 4e22b564bf4517dff859a01617d114004e251cda |
| qcSubsysThermalMgr.inf | System | QCOM1AE5, QCOMFFE0 | 1.0.3933.9300 | 8f9285a0c77c2d463b1d8eb84509c026a27a2b5c |
| qcusbcucsi8350.inf | USBDevice | QCOM1AA4 | 1.0.4035.6900 | 0e765c9c3746e8631424f537fa148cf6ce983193 |

All seven distinct listed strings also occur in the Aloha Venus AML bytes, so this is stronger than guessing reference package names, but it remains textual evidence. INF sections refer to .sys and .cat files; neither architecture decoration nor identifiers establish valid PnP bindings, matching board resources, firmware ABI, interoperable drivers, licensing, catalog enrollment or safe operation. The [reference license](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/LICENSE.md) prohibits using Surface Duo-only firmware outside that device; this project publishes reference metadata only and will not distribute or transplant restricted components.

### ACPI counterevidence
A byte scan of the previously pinned 96,824-byte Aloha DSDT found zero ASCII occurrences of `_BIX`, `_BST`, `_BTP`, `_PSR`, and `_TMP`. The same scan found `_CRT` (19), `_PSV` (47) and `_DSM` (32). These counts are **not** a namespace parse or proof of absence/presence of executable methods. IDs may be encoded, and other ACPI tables or runtime mechanisms may provide relevant functionality. The DSDT is identical to the Haydn blob; a board-specific namespace and all companion tables must be recovered through lawful source review before selecting a driver architecture. A compiler/decompiler was not available in this environment, and no AML execution was attempted.

Microsoft documents two relevant approaches: a control-method battery through ACPI, with dynamic firmware-sourced status and notifications, or a battery port/miniclass implementation. See [power and charging subsystem](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/power-and-charging-subsystem-implementation), [ACPI firmware requirements](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/acpi-firmware-implementation-requirements), and [battery and charging](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/battery-and-charging). A reference Battery-class INF suggests investigation of the miniclass route, not proof of a working native port. [ACPI-defined devices](https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/acpi-defined-devices) and [thermal management](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/passive-and-active-cooling-modes) describe the OS framework; neither authorizes guessing board controls or disabling autonomous protections.

## Driver development dependency graph

| Order | Capability and matrix IDs | Requirements for proceeding | Current gate |
|---|---|---|---|
| 1 | PMIC GLINK transport and lifecycle (A09) | Lawfully sourced platform interface documentation; correct board resources, driver ABI, subsystem lifecycle and static ACPI namespace | STATIC_ONLY; no authorized native binary or original interface implementation verified |
| 2 | Battery telemetry and events (P01, P10) | Choose one legitimate Windows battery interface; accurate units, validity, notification semantics, power-source distinction | STATIC_ONLY; choose architecture only after namespace and dependency evidence |
| 3 | Temperature sensor reporting and policy (P06, P07) | Board-specific sensor identity, event semantics, independent protection and failure handling | STATIC_ONLY; no thresholds inferred |
| 4 | Basic wired charging and USB role reporting (P02, U03) | Verified safe vendor-supported negotiation and available-status path, thermal protection | STATIC_ONLY; UCSI reference does not establish charging capability |
| 5 | Fast wired charging (P03) | Authorized vendor charger/electrical-interface documentation and safe hardware-managed protection | BLOCKED; vendor-specific contract and device validation unavailable |
| 6 | Wireless and reverse charging (P04, P05) | Authorized controller, firmware, role and status interfaces, safe autonomous protection | BLOCKED; exact board interface and rights unavailable |
| 7 | Sleep, resume and power usage (P08, P09) | Verified lifecycle, clock/power resources and policy; correct behavior across subsystem restarts | STATIC_ONLY; dependent on steps 1–3 |

No feasibility index has been increased from M0. Source findings establish plausible dependencies and expose uncertainty, not new functional support. Physical acceptance remains 0/68.

## Offline test-first deliverables (not implemented yet)
Use an independently written mock interface with synthetic, explicitly non-hardware data. Never send physical commands or infer charging limits. Required tests: valid/unknown status; stale versus fresh telemetry after transport loss; notification ordering, duplicate events and coalescing without incorrect state; detach during pending read; malformed/missing responses; timeout and restart lifecycle; unit/range validation; unmodeled wireless states stay unknown; unsupported mode remains unavailable rather than advertised; missing safety evidence blocks activation. The mock must not claim power-control functionality. Use official Windows WDK and driver validation tooling under their licenses only after lawful interface design is available. A generic Windows ARM64 VM can validate software behavior but not Xiaomi PMIC hardware, current, power or thermal protection.

## Acceptance and publication
1. Pin source, board and OS versions; produce a complete ACPI table inventory and semantic comparison; no physical operations.
2. Establish rights and dependencies before any binary or derived source use. Document an independently authored interface contract; do not copy GPL or proprietary code into the Noncommercial project.
3. Implement and test the mock telemetry/lifecycle layer before platform integration; use explicit evidence/status transitions.
4. Build lawful native driver candidate components, validate imports, package structure and signing requirements. Publish only confirmed redistributable original artifacts. No Windows image.
5. Keep actual charger power, thermal and physical-device acceptance deferred until expressly authorized. Never label a mock or byte scan as 100% hardware support.
