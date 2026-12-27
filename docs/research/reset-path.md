# Venus shutdown and reset provider evidence

For A01 and P09 the effective runtime owner remains **UNKNOWN**. A build component declaration alone cannot justify relying on the open reset service. The Venus volume text points to a separate binary-backed module. This distinction matters before attributing a failed Windows shutdown to a driver or proposing any fallback.

## Trace

Read the [boot pins](boot-sources.tsv) and [additional pins](reset-sources.tsv) together. The [boot trace](boot-trace.md) records the Aloha submodule relationship and licensing context. Assume TARGET_DEVICE is xiaomi-venus. No configuration was executed.

* build 16–17 and 246 select the SurfaceDuo2 package DSC. dsc 12–13 requires a target and 21–31 names the flash definition. Lines 84–88 bring in both the board components and common declarations.
* and 292–293 maps HwResetSystemLib and ResetSystemLib to the same PSCI library. Line 539 lists ResetSystemRuntimeDxe. The runtime INF declares GUID 4B28E4C7-FF36-4E10-93CF-A82159E777C5, DXE_RUNTIME_DRIVER and HwResetSystemLib. rtc 171–187 contains the service assignment and 310–320 routes warm, cold and shutdown cases. arm declares ResetSystemLib. armc 48–115 contains distinct PSCI markers. The class spelling difference warrants checking effective library resolution in a build report. No build failure or successful binding follows from it.
* fdf 23–47 and 188–219 connect the compact volume to FVMAIN. In FvMain, lines 81–82 include the board APRIORI and DXE lists. DXEd 36, DXE 36 and APRIORI 68 name the same ResetRuntimeDxe INF. The last entry is directly inside APRIORI DXE. This establishes a declaration only. Dispatch, order in a built image and initialization remain unobserved.
* meta 9–20 gives GUID 3AE17DB7-3CC5-4B89-9304-9549211057EF and DXE_DRIVER, with AARCH64 binary and dependency filenames. The generated INF's TRUE declaration cannot verify the dependency binary, executable type, registered services or availability after ExitBootServices.
* The case-insensitive search for the common module basename and both literal GUIDs covers fdf, APRIORI, DXE, inc, fdt, frontf and andf after removing hash comments. None occur there. This excludes neither aliases nor indirect providers. Nested includes such as the key and crypto includes in frontf are outside scope. The check matches pinned text shapes and ordered C markers only. It performs no macro expansion, general parsing, control-flow analysis or firmware execution.

The Aloha root license has two redistribution conditions. The four added MU files carry BSD-2-Clause-Patent identifiers. The generated metadata confers no assumed rights to binary payloads. Only original checks, identifiers and analysis are included. No referenced EFI or dependency binary is needed or fetched.

## Reproduce

Run from the repository root on Linux. The first command uses synthetic data. For the second, use two trusted, stable directories with the exact unmodified Git blobs in each TSV named by key. Preserve line endings. The checker seals both inventories and verifies each blob before replaying faults in memory.

```sh
python3 -B -m unittest platform_checks.reset_path.check_audit > public.log
python3 -B -m platform_checks.reset_path.audit BOOT_TEXT RESET_TEXT > trace.json
sha256sum public.log trace.json
```

Linux x64, Python 3.12.16. Seven tests including ten nesting depths. The initial missing implementation failed import. Two mutants then survived in successive runs because the fixtures lacked an unmatched inner block and a whole commented switch fragment. Adding those exact cases to test_order and test_calls killed both. Final result 9/9 killed, zero survivors, disposable source restored. All 16 private-input changes were rejected, including each board reference, GUID, type, architecture, library alias, service registration, shutdown marker and one added common reference per scanned file.

| File | SHA-256 |
| --- | --- |
| audit.py | 6992a54a413084b181a359bf1b4513f16e2b1f227092b423f6f47de260fccda7 |
| check_audit.py | c26c31ca14ce07bcb3f238db2e361d819eaf9feaff4024780fde2eefaaf60b25 |
| public.log (stdout) | 81134150c5de60a66c278bbbfa95f1668e364743634f02bc422fa65dfb299ff1 |
| trace.json | c4cedad6868660b6de9de2e1b05cadeb71eb12a8ae12a5e91bc0affddaadb0a7 |

Next evidence needed is an authorized build report and FV map for the exact Venus configuration, followed by separately authorized service ownership and lifetime evidence across ExitBootServices with verified recovery. PSCI availability in the [CPU tables](cpu-platform.md) cannot answer those questions. This host text audit produces no ARM64 target or executable firmware. No driver compile, link, virtual execution, Windows runtime or physical status changes.
