# Driver-focused roadmap
## M0 — completed, static research only
Official stock firmware sampling, pinned upstream UEFI/ACPI/DT metadata, reference INF inventory and 68-feature acceptance matrix. No proprietary binaries are included in the public repository.

## M1 — offline verification foundation
Implement read-only, versioned verification with tests; validate sample checksums and parser bounds, compare ACPI to stock DT/DTBO, record driver provenance and functional prerequisites. Track evidence tier separately from feasibility score. Probe availability of the WDK toolchain and QEMU ARM platform; report missing capabilities rather than substituting generic VM success for Venus.

## M2 — core board support
Review lawful UEFI/ACPI code and board resources, particularly the identical Venus/Haydn DSDT. Verify resource declarations, interrupts, dependencies, storage, power and thermal interfaces with static checks and safe mock tests. No physical hardware changes.

## M3 — native ARM64 driver development
Prioritize storage, power, thermal, CPU, display and touch, then USB, wireless, audio, sensors, GPU, GNSS, camera, modem and biometric interfaces. Document exact compatibility constraints, data provenance, kernel ABI, WDK/OS target, build status and supported test environment. Do not use Android .ko files as Windows drivers. Where proprietary documentation, firmware or permissions are unavailable, mark the feature blocked; avoid speculation and unsafe register manipulation.

## M4 — offline candidate and tests
Provide reproducible build instructions and source for authorized driver components; run Windows ARM64 VM tests only for modeled functions and mock hardware contracts. A VM may use its own lawful OS supplied separately; **no Windows image is a project deliverable**. Verify signing requirements, license compliance, unit, negative, integration and regression tests. Package only material with confirmed redistribution rights, include hashes and explicit scope.

## M5 — handoff and future physical acceptance
Independent review, evidence per feature, complete limitations, blocked dependencies and a recovery-design checklist. No physical-device operations until expressly authorized. All 68 acceptance conditions are future physical acceptance targets; they are not an assertion of availability. A capability is 100% only after version-bound actual device tests show equivalent function and safe behavior.
