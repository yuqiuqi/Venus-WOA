# A10 | Calendar validity and the relative RTC

**The proposed firmware path cannot establish retained wall time.** The counter-derived calendar can even return success with day zero. Treat copied results as untrusted calendar inputs. A valid date says nothing about accuracy, monotonicity, wake support or persistence.

## Two independent source paths

The [Venus boot trace](boot-trace.md) and [source pins](boot-sources.tsv) identify the Aloha platform. At b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e, dsc line 87 includes Andromeda, fdf line 135 selects the runtime RTC driver and the Andromeda include at lines 461–464 override its library with [VirtualRealTimeClockLib.inf](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/VirtualRealTimeClockLib/VirtualRealTimeClockLib.inf) (6d22d6aa5f235a7220bd7b079d961be305210474). The [implementation](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/VirtualRealTimeClockLib/VirtualRealTimeClockLib.c#L54-L198) (63fa69fd1dc880d0aaa38eb6a715dabef7dc7f37) and INF carry BSD notices. These are source selections only. No installed firmware or final library map was available.

With successful initialization the actual base fields are January 2019 despite a 1900 comment. For nonzero frequency the library divides counter ticks by frequency and puts whole elapsed days into an eight-bit day without adding one or advancing the month. It takes time of day from the remainder. Set and wake operations report unsupported. Synthetic seconds 0 and 86399 therefore give day 0, 86400 gives 1, 31 days gives 31, 32 gives 32 and 256 wraps to 0. Only 1 and 31 pass among those days. Counter origin at handoff is unknown.

Microsoft Mu 3ae80f514a7edfb6c3a2e6aa419e65f860be6112 (BSD-2-Clause-Patent) provides an independent calendar profile. [Runtime dispatch](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/EmbeddedPkg/RealTimeClockRuntimeDxe/RealTimeClock.c#L55-L100) (0b2e4d1fcc38aa43e96c491e2a384c6301b020e9) delegates the read. Its set-side validation does not guarantee the read result. Compare [field layout](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/Uefi/UefiBaseType.h#L58-L80) (9ebc67d557375856d1eefe027946ddefcff7f94d), [constants](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/Uefi/UefiSpec.h#L52-L58) (e0b91c242d7e28055432c9a70967f34e1207c396) and [validation](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/EmbeddedPkg/Library/TimeBaseLib/TimeBaseLib.c#L166-L291) (9341a2235c51abd5b8f09e1fcd6ec0836fb4e4a2).

Separately, the Android reference and three stock-derived [merged trees](tm7.md) agree on `/soc/qcom,spmi@c440000/qcom,pmk8350@0/rtc@6100`, compatible `qcom,pmk8350-rtc`, rtc/alarm offsets 0x6100 and 0x6200 and raw interrupt cells (0,98,1,1). [MiCode match table](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/rtc/rtc-pm8xxx.c#L455-L473) (52f94bebe43468483920db4e875d1d91a26cd954, GPL-2.0-only) supports the compatible string. These cells do not establish a Windows interrupt, access rights or a connection to the virtual implementation. Only original checks and synthetic data are shipped.

## Offline replay

[Environment and combined build](platform-probe.md). Run `python3 -B -m tools.rtc`. For separately authorized local inputs add `--private SAMPLES MERGED SOURCES` with venus-android.dtb, m0.dtb through m2.dtb from OS2.0.6.0.UKBCNXM and the 18 boot blobs respectively. Private replay checked all four pinned trees and the three component selection markers. Additional linked source files above were inspected separately.

`venus_efi_calendar` requires a readable 16-byte little-endian copy. It ignores padding at 7 and 15. It accepts Gregorian years 1900 through 9999, valid dates, hours 0–23, minutes and seconds 0–59, nanoseconds below one billion, signed zone minutes from −1440 through 1440 or 2047, and daylight 0, 1 or 3 under this Mu profile. No firmware calls or time changes.

- Python datetime and calendar generated 8,203 records including all single-byte substitutions of two seeds, plus month lengths for 1900–2299. The C tests also checked every signed 16-bit zone, 158,400 day queries, null and wrong lengths.
- Sanitized Linux x64 and QEMU AArch64 user mode agreed. All 11 disposable mutants detected on both, zero survivors. Initial expected exit codes for the sentinel and century mutants were reversed relative to the first failing inputs. The valid 2047 record fails first (5), and a mutated leap rule accepts February 29, 1900 first (4). Correcting the test expectations and rerunning both matrices reproduced the same restored ELF.
- The [platform probe](platform-probe.md) includes the extra day-zero client fault and checks the Windows ARM64 freestanding object. Full link remains blocked. WDK build, Windows execution, installed RTC ownership, retained time across power loss and alarm routing remain unverified. All physical rows stay NOT_TESTED.

| SHA-256 | Value |
| --- | --- |
| tools/rtc.c | 56ae48e436a2ee284f788a5b4077e3a12843a0089ac96e537a261c4dd565cb9f |
| Generated rtc.inc | 01ec1c3912feb0c3e065c64f53c26acb12b8d0f789bc3305994c43beef9477c6 |
| Linux ARM64 matrix | 60b82f6410396735f2947e77f58c105eb0241c90097b870b4f8eed4fc60774b6 |
| ARM64 COFF | 4316ef17de8f6a1a1601bb7ab1c8e72e881963074723547d3d770aa3631c2dd5 |
