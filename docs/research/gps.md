# N08 | GPS enumeration and reflector prerequisites

The [interface inventory](audio-radio.md) found a literal ARM64 hardware ID. This [narrower check](../../platform_checks/gps/gps.py) follows its manufacturer, install, reflector and UMDF references. It also checks a separate GPS status declaration and one additional dependency level. All observations concern reference files only.

## Binding evidence

- The [Aloha DSDT](ufs-storage.md) shared with Haydn has a GPS device with QCOM1A6C, UID zero, a PSUB alias and one dependency, GLNK. The separate GPS scope declares a status method returning 0x0F. GLNK declares QCOM1A84 and lists IPCC and RPEN. The [existing IPCC check](ipcc.md) finds only one of the four reference interrupts in the selected controller declaration. This is textual disassembly evidence. It leaves the installed namespace, live status, provider readiness, protocol and service ownership open.
- The [pinned INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/GPS/qcgnss8350.inf) lines 16–44 identify Sensor version 1.0.3454.1100 dated 2022-03-28 and an ARM64 10.0 minimum build of 16299 for the matching ACPI identifier. Lines 49–70 reference WudfRd.inf in install, hardware and services sections with respective Needs targets. There is also a co-installer registration reference. Lines 249–258 identify a UMDF 2.0 service and its DLL and request direct hardware access. These declarations need separate policy and package review. No access is granted here.
- Microsoft documents the [build decoration and client release numbers](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/inf-manufacturer-section.md#L182-L213) and [reflector dependency](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/wdf/adding-the-reflector.md#L17-L45). Windows 10 has a different reflector registration path. The system supplies this INF starting with Windows 11. This distinction concerns the INF, not the existence of the reflector driver.

| Selected ARM64 client builds with matching ID | Model filter | OS supplies reflector INF per documentation |
| --- | --- | --- |
| 15063 | No | No |
| 16299, 19045 | Yes | No |
| 22000, 22621, 22631, 26100 | Yes | Yes |

These are independent checks for named client examples only. A double yes gives no assurance of support even on 24H2. Still needed are a licensed signed package with verified catalog, applicable installation and isolation policy, an actual OS dependency inventory, the installed GPS and GLNK stack, a documented location service contract and authorized antenna and constellation tests. No position or user data is collected.

## Reproduction

Use Linux, Python 3.12 and iASL 20250404. The first two commands are public. The last two require authorized private inputs as in the [interface inventory](audio-radio.md), limited to venus-dsdt.aml and qcgnss8350.inf. The latter is the exact 19,294-byte UTF-16LE Git blob from [the inventory](interface-sources.tsv). Vendor rights remain with their owners under the [source policy](../../THIRD_PARTY.md). Only original checks, facts and hashes are included.

~~~sh
python3 -B -m unittest discover -s tests -p check_gps.py
python3 -B -m platform_checks.gps.mutate_gps
python3 -B -m platform_checks.gps.gps /path/to/private-samples /path/to/private-inf
python3 -B -m platform_checks.gps.mutate_gps --private /path/to/private-samples /path/to/private-inf
~~~

Both inputs are SHA-256 checked before their respective projections. Only simple directives in the pinned sections and exact normalized device and scope bodies are compared. No general INF parsing, section ranking, registry interpretation, AML evaluation, SetupAPI execution or driver modeling. No platform binary is produced.

The initial tests failed with the module absent. The first private run stopped on a mismatched local basename. With the inventory basename the report reproduced. The first review found that adding modules under tools changed the pinned helper inventory. The joined report failed its source check. Moving the modules to platform_checks/gps restored the exact original report without changing inventory pins. Recheck with `python3 -B -m integration.joined` and `python3 -B -m unittest integration.check_joined`.

Tests cover 28 architecture, identifier and build combinations plus uncertain builds and ambiguous text. After the original projections pass, 13 INF and seven disassembly token substitutions must fail. Each substitution changes all occurrences of one token in memory. Eight public and four private source mutants were detected in disposable copies with zero survivors. The original report repeated after restoration.

| Evidence | SHA-256 |
| --- | --- |
| Original INF | 22f79a10497132a4467a92474700159e3ed5b99ed2a39fcb21d169e41d3822e7 |
| Original DSDT | e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266 |
| gps.py | 61e91318af2e056383663e51e503b9e88475440a91f303ff64d6c2996d53fe0f |
| mutate_gps.py | 621a20130a5195f388c647a4700591c975e451f86fa6f20f29c9d525fe6d0fc3 |
| check_gps.py | 473d64e4de3c14d5bc1aa3e6e1c09c3839c6eb8b9ca18a1df1de1a7f5d531851 |
| Private JSON stdout | cfa5243ff61c5ea7f222124daeba39d98075bb7a629741723a12d193e9ace32a |
