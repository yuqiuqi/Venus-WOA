# Venus implementation gates before hardware work

The [68-row evidence snapshot](https://github.com/yuqiuqi/Venus-WOA/blob/0e7d6c95cdd5d891f149b23f46a87c7779fd5d84/docs/offline-ledger.tsv) and its linked reports are the baseline. Use each row's NextEvidence for the feature-specific input. The [ARM64 helper experiment](research/arm64-layout.md) exercises arithmetic only. All driver stages remain NOT_BUILT, NOT_MODELED, NOT_RUN and NOT_TESTED.

The [59-helper integration report](research/portfolio.md) maps offline checks to these rows and reproduces the full Windows-target link failure. The [shared C declaration check](research/signatures.md) covers 65 providers at object level and emits an updated feature index.

The [ARM64 unwind comparison](research/unwind.md) found 15 stack-using functions without decoded unwind records in the original freestanding objects. Verify the final driver build separately.

The [A01/P09 reset trace](research/reset-path.md) distinguishes the Venus volume entries from the common PSCI component.

## Temperature wait semantics

The [P06/P07 wait comparison](research/wait.md) checks detached intervals, including the timeout arithmetic boundary in Microsoft's simulated sensor sample. Actual Windows temperature reporting remains unverified.

## Thermal observation consistency

The [P07 zone comparison](research/thermal.md) checks five detached fields against a single reference identity. Neither equality nor a difference establishes safe thermal operation.

## ACPI support response

The [A11 V1 output parser](research/mask.md) checks a detached support byte against PM01. The [layout object inspector](research/layout-record.md) checks symbol binding. [Installed WDK type checks](research/abi.md), completion provenance and Windows runtime remain unverified.

## First button interrupt

The [A11 Windows comparison](research/first.md) joins PM01 polarity with three ACPI0011 button associations. The [SPMI route](research/spmi.md) compares the controller interrupt separately. Installed resources, interrupt capture and driver selection remain unverified.

## Volume-up debounce

The [A11 fallback comparison](research/debounce.md) checks synthetic requested work delays and key reporting. The installed input provider, wake policy and actual timing remain unverified.

## Sleep accounting

The [P08/P09 detached record decoder](research/residency.md) separates identical-length layouts with external profile evidence. Timing counters cannot establish actual power consumption.

## Idle hierarchy

The [P08 timing projection](research/parent.md) preserves disabled parent ordinals and checks residency and wake arithmetic. Firmware negotiation, Windows policy and actual wake behavior remain unverified.

## USB status observations

The [P02 comparison](research/wired.md) checks source-specific getter mappings and rejects uncorrelated labels. Status bytes alone cannot establish direction, freshness or safe charging.

## SMMU interrupt positions

The [A09 and V06 comparison](research/smmu.md) finds different interrupt triggers and a shifted sequence on the graphics controller. Installed routing and context-bank ownership remain unknown.

## Mobile data interrupt and memory resources

The [IPA comparison](research/ipa.md) records N04 interrupt trigger and range conflicts. Windows modem enumeration remains unverified.

## Audio endpoint identity

The [amplifier comparison](research/amplifiers.md) distinguishes two amplifier declarations from the USB-C switch. Windows routing and speaker protection remain unverified.

## CPU frequency domains

The [EPSS comparison](research/epss.md) checks domain resources and the vendor boost predicate. Actual frequency scaling and Windows power policy remain unknown.

## Messaging controller

The [capacity comparison](research/capacity.md) links the scalar parser with a rounding check. The shipped gauge configuration remains unknown.

The [battery notification comparison](research/battery-events.md) detects disagreements over upper bytes and event identifiers. Transport and cache freshness remain unverified.

The [IPCC comparison](research/ipcc.md) checks nine selected routes. Three additional ACPI interrupt assignments and the Windows transport contract remain unknown.

## DSP reservations

The [A09 comparison](research/dsp-reservations.md) checks ADSP, SLPI and CDSP ownership. The outer reservation contains incompatible layouts. Installed assignments remain unknown.

## Sensor and audio interrupts

The [SCSS and SoundWire comparison](research/sensor-interrupts.md) finds the same projected number with different triggers. Installed ownership and the watchdog trigger remain unresolved.

## Infrared SPI clock

The [S08 comparison](research/infrared.md) tests nominal clock observations. The Windows endpoint and emitted waveform remain unverified.

## Thermal interrupts

The [P06/P07 comparison](research/thermal-routing.md) checks the PDC path and 29 controller and sensor pairs separately. The [zone comparison](research/thermal-zones.md) rejects conflicting TZ59 and TZ38 status observations. The [ADC1 comparison](research/adc-pair.md) checks the detached vendor descriptor pair. Firmware ownership and the Windows zone map remain unknown.

## Combined helper diagnostics

The [54-helper report](research/joined.md) runs 37 synthetic test entry points and maps partial evidence to 49 of 68 ledger rows. The full link remains blocked on security runtime dependencies. An eight-object subset checks the two providers for the first-interrupt comparison separately.

The [48-helper report](research/platform-integration.md) runs 31 joint synthetic test entry points. The 48-object ARM64 link remains blocked on security runtime symbols. The 13-object diagnostic resolves the battery parser dependency separately.

The [36-helper report](research/aggregate.md) joins all 68 requirements, checks 39 external functions and exercises all 19 synthetic test entry points together. The full Windows-target link remains blocked on the security runtime. Only the ten newer objects link in a separate freestanding comparison.

## Earlier diagnostic for 26 helpers

The [combined diagnostic](research/suite.md) joins all 68 rows and compiles the 18 earlier helpers together with the eight standalone audits. The Windows-target link remains blocked.

The standalone [A06 GPIO comparison](research/gpio-domain.md) checks GIO0 pin numbering against the Linux controller domain.

The [audio wake comparison](research/audio-wake.md) checks GIO0 ActiveBoth polarity declarations and camera and PCIe pin references.

The [GPIO bank check](research/gpio-banks.md) preserves repeated interrupt entries and tests conditional audio wake routing.

The [video resource comparison](research/video.md) checks GPU0 video and panel reset descriptors against the four device trees.
The [codec screen](research/codec.md) checks five static Lahaina video limits for six codec and direction pairs. The [two-stream comparison](research/capture.md) adds shared frame and rate limits for synthetic HEVC encoding.
The [HFI comparator](research/hfi.md) separates initialization completion from exact agreement with those defaults.
The [graphics interval checker](research/adreno.md) retains partial and duplicate coverage across the GPU0 descriptors.
The [A660 revision comparison](research/revision.md) tracks both observed patch levels and the PDC role mismatch.
The [GPU0 revision check](research/hrv.md) separates the ACPI result from the updater field limits. Compare [display model revisions](research/gpu-models.md) and [graphics stream pairs](research/gfx-streams.md) before proposing a binding.
The [GPIO pair comparison](research/pair.md) preserves differences between repeated declarations and tests a two-object ARM64 link.

## Replay the earlier 18 public C helper matrices

Use the [consolidated replay](research/current.md) for the earlier 68-row join and combined link diagnostic. The earlier eight-helper snapshot remains independently reproducible below.

The standalone V02 and P07 audits for [clone observations](research/clone.md) and [ordinary connector notifications](research/ordinary.md) use separate synthetic matrices and leave that snapshot unchanged.

The standalone [U04 analog switch audit](research/accessory.md) compares IC14 and CFSA with the pinned device trees.

The [U04 and U03 partner notification audit](research/ucsi.md) checks the associated Linux source path separately.

The standalone [U04 digital audio audit](research/iso.md) compares service intervals, endpoint timing and documented packet counts.

The [A03 and A01 memory audit](research/ddr.md) checks both DDR source branches against fixed reservations and leaves RAM capacity unknown.

The [A01 and A03 pre-PI audit](research/handoff.md) traces stack calculations and memory descriptor selection before DXE.

The [DXE conflict audit](research/gcd.md) follows these descriptors to the add-space check and distinguishes whole-request rejection from overlap size.

## Replay helper evidence

Run these commands from a trusted Linux x64 checkout with LF line endings. Use the [pinned compiler and emulator environment](research/arm64-layout.md) and trusted PATH from the individual reports. Replay executes local code and compilers. It assumes an isolated, unchanged checkout and toolchain throughout.

```sh
set -eu
python3 -B -m tools.evidence > recorded.json
python3 -B -m unittest discover -s tests -p check_evidence.py
python3 -B tests/mutate_evidence.py
python3 -B -m tools.evidence --replay > matched.json
```

Accept output only after exit zero. The first command checks the matrix, ledger, [receipt table](research/helper-evidence.tsv) and 41 helper inputs. The source_commit field pins those inputs at 1ac0583f5eafd4a554c4aa54eecd015d2d5f551f. It excludes the later reporter, historical Windows notes and host environment. Report paths are reading aids checked for existence. The eight experiments relate to 11 distinct requirements. For example, A04 links the storage resource and clock checks, while R02 links a SoundWire endpoint constraint. A link identifies relevant evidence only. Every driver gate stays unchanged.

Default replay status is NOT_RUN. The last command rebuilds all eight matrices and checks the complete stdout digest and both artifact hashes for each Python suite. For layout, which prints volatile paths and process details, it hashes the COFF and Linux ELF files in a fresh temporary directory and checks the digest of their lowercase hexadecimal hashes separated by one space and terminated by LF, in that order. MATCHED requires successful execution and comparison. Tool drift can cause rejection. No partial JSON is emitted on a helper failure.

The recorded and replayed JSON differed only in the eight replay labels. Their respective SHA-256 values were `cd8c74014e766313a21ac65e479843e8c7dbffd3b6d96508d326af28e700bb0e` and `d952d3da010f0826749830876ddce0261155081ec67f644b448381c4d6cd862d`. Nine tests passed before and after eight disposable mutants, all killed by their intended tests. These include removal of either artifact check, premature promotion, and a missing source recheck.

The [Windows record](research/windows-replay.md) remains historical. ARM64 user-mode test compilation succeeded, execution failed and the supported VS 2022 pairing was unavailable. No WDK build, link, driver load or device test follows from Linux execution, QEMU user mode or a freestanding COFF object.

## Decision order

Each row below describes the next useful implementation **after** the missing authorized inputs arrive. A contradiction keeps the dependent path closed. Independent rows may proceed separately.

| Rows and pinned evidence | Required input | First isolated implementation and rejection criterion |
|---|---|---|
| A01, A03–A05, A09, A12 [boot](research/boot-trace.md), [storage](research/ufs-storage.md) | Installed ACPI set with provenance, STOR fixup trace, memory ownership, IORT requester and PEP contracts, signed StorUFS match | Compare installed resources and DMA translations against the traced contract. Reject unresolved streams, status, reserved overlaps or unproven recovery. |
| A02, A05, A10, P08, E04 [CPU](research/cpu-platform.md), [EL2](research/hyp.md) | Authoritative fourth timer route and flags, PSCI states and wake topology | Check each CPU affinity and interrupt tuple against the installed set. Keep suspend and scaling blocked on discrepancies. |
| A06–A08, A11, V04 [touch](research/touch-panel.md) | GENI ownership, TLMM map, button wiring, SPI report format and signed host support | Compare [DMA instance and interrupt membership](research/gpii.md). Parse synthetic reports with documented units and bounds. Reject the reference I2C substitution and ambiguous pins. |
| P01–P07, P09–P10 [power](research/power-thermal-charging.md), [GLINK](research/platform-profile.md) | Versioned telemetry, channel ownership, sensor units, expiry, fault states and certified limits | Decode read-only fixtures and compare [reply shapes](research/battery-shape.md), [presence evidence](research/presence.md), [tag histories](research/tag.md), [battery changes](research/notify.md) and [temperature arithmetic](research/temperature.md). Treat missing, stale or inconsistent samples as unknown. Keep charging commands and thermal controls out of scope. |
| U01–U04 [USB](research/usb-roles.md) | URS children, authorized UCSI events, DMA, wake and connector ownership | Replay synthetic event order and reject impossible roles or missing acknowledgments. Require a separate accessory path. |
| V01–V03, V06–V08 [GPU](research/platform-profile.md), [memory](research/display-reservation.md) | Selected GOP mode and lifetime, panel ID, chip revision, register boundaries, SMMU, GMU, signed WDDM and codec stack | Check copied handoff metadata against the actual owned interval. Reject overlap with DFPS and unresolved revision or aperture differences. |
| N01–N03, R04 [radio](research/audio-radio.md) | PCI subsystem ID, MHI lifecycle, regulatory calibration rights, installed BTH0 and UART transport | Check model ranking and synthetic channel transitions. Reject disabled children or calibration for a different board. |
| N04–N08, R03 [modem](research/audio-radio.md) | Signed provisioning, IPA and IPAB enumeration, carrier, SIM, IMS and GNSS service contracts | Check [GPS reflector dependencies](research/gps.md), [satellite summaries](research/satellite.md), [SMS status changes](research/sms.md) and [slot mappings](research/slots.md). Validate sanitized service inventories. Reject thermal-zone ID matches and unverified secure services. |
| R01–R03 [audio](research/audio-radio.md) | ADSP restart and routing, SoundWire endpoints, amplifier protection and microphone map | Validate graph connectivity without driving speakers. Reject uncalibrated or borrowed amplifier profiles. |
| S01–S08, V05 [sensors](research/audio-radio.md) | SLPI inventory, axis and timestamp definitions, wake, actuator and IR protocols | Check [SEN2 identifiers](research/sensor-models.md), synthetic transformations and units. Reject unknown sensors and undocumented actuator behavior. |
| C01–C07 [camera](research/platform-profile.md) | Actual module IDs, CSI wiring, ISP modes, calibration rights, focus and flash protections | Check [CCI memory and interrupt resources](research/camp.md), slot-to-mode coverage and privacy requirements. Reject retail lens assignments inferred solely from slots. |
| N09, E01–E02 [protected interfaces](research/platform-profile.md) | NCI version, secure element boundary, biometric identity and Windows Hello service contract | Check allowed capabilities using synthetic metadata. Reject pin-only matching or any need for personal biometric data. |
| V09, E03–E05 [release](offline-validation.md) | Licensed OS build and update baseline, signing policy, TPM and virtualization evidence | Validate package inventory and regression scope. Reject unsupported versions or weakened protections. |

## Windows build input and output contract

1. Record the specific Windows 11 ARM64 edition, build and servicing level, authorized development host, compiler and license approvals. A possible evaluation pairing is Visual Studio 2022 with WDK 10.0.26100.6584 and SDK build 26100. Select ARM64 C++ tools and corresponding Spectre libraries per [Microsoft's WDK instructions](https://learn.microsoft.com/en-us/windows-hardware/drivers/download-the-wdk). Pin exact component versions and hashes. The SDK and WDK build numbers must match. This pairing does not establish Venus support for Windows 11 24H2.
2. Review the exact distribution terms. The inspected [26100.6584](https://www.nuget.org/packages/Microsoft.Windows.WDK.ARM64/10.0.26100.6584/License) and [28000.2526](https://www.nuget.org/packages/Microsoft.Windows.WDK.ARM64/10.0.28000.2526/License) NuGet licenses specify pre-release terms, on-premises use and live-use restrictions. Permission for this cloud host is unresolved. No acceptance or installation occurred. An EWDK has its own distribution and terms to check.
3. Require licensed implementation sources, actual hardware and compatible IDs, OS decorations, resources and a documented driver model before creating the project. For inbox bindings retain versioned INF selection, catalog provenance and signature evidence separately. A reference INF substring is insufficient.
4. For a real candidate retain source and dependency hashes, clean ARM64 build logs, exact configuration, binary identity and PE import audit, applicable INF verification, catalog and signing results. Separate compile success from signing, enumeration and operation. Keep a failed or missing stage explicit. Do not promote a driver row from a helper object.

## Future physical gate

No device action is authorized here. Before any later session require separate explicit scope, exact board and OS identity, independently reviewed recovery and data preservation evidence, intact boot and electrical protections, and feature-specific stop criteria. Begin only within the authorized scope. Stop on unstable power, missing telemetry, thermal anomalies, storage discrepancies, failed recovery readiness or unexpected device identity. Require reproducible logs, negative cases and independent review for each row. Charging claims require qualified equipment, approved profiles and protection evidence for each direction and rate. No forced power or altered safeguards are acceptable.
