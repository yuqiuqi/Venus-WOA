# V06 | A shared graphics component changes before the base configuration

For the four [masked revision candidates](gpu-models.md), comparing the selected base file alone misses an earlier change to a software child. Future package comparisons need both identities and a lawful, version-specific account of how the consumer locates the child library. The inventory supplies no Venus-specific color calibration.

## Independent observations

Use the [five Lahaina trees and license scope](lahaina-drift.md) in chronological order. All three graphics model INF identities remain fixed. In [qcdx8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/b15ff64d04a3b7ba3bc11d554f899c751ccf6435/Drivers/Graphics/DXKM/qcdx8350.inf#L261-L271), each standard base has a Components section. Following [Microsoft AddComponent](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/inf-addcomponent-directive) gives the same child hardware ID, `SWC\VEN_QCOM&DEV_1A36&SWC_QDCM8350`. Neither the separate FFU INF nor the MTP extension declares that directive. The FFU generic model remains an alternative and MTP applicability is unresolved.

| Hypothetical revision in hex | Standard base suffix | Base resource identity | Child INF, catalog and four library identities |
| --- | --- | --- | --- |
| 1800, 1807 | none | changed at graphics update | changed at Pass 1 |
| 1804 | _54 | unchanged | changed at Pass 1 |
| 1805 | _71 | unchanged | changed at Pass 1 |

The extension resource also changed at the graphics update. These are Git blob comparisons, with no inference about contents, signatures, driver ranking, runtime loading or compatibility. The [baseline child](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/Graphics/QDCM/qdcmlib8350.inf) declares 11/23/2021 version 1.0.3360.7700 and NTARM64.10.0...16299. The [final child](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/b15ff64d04a3b7ba3bc11d554f899c751ccf6435/Drivers/Graphics/QDCM/qdcmlib8350.inf#L25-L68) declares 12/15/2025 version 1.0.4498.4500 and NTARM64. Both still match the same child ID. This does not broaden the parent model decoration.

## Placement constraint

Both child declarations map architecture-labelled sources to qdcmlib.dll. The [CopyFiles](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/inf-copyfiles-directive) destination name comes first. The declared destination tuples are distinct.

| Source folder | DIRID | Destination subdirectory |
| --- | --- | --- |
| ARM64 | 11 | empty |
| arm | 10 | SysARM32 |
| Win32 | 10 | SysWoW64 |
| x64 | 10 | empty |

None of these four mappings uses [run from Driver Store](https://learn.microsoft.com/en-us/windows-hardware/drivers/develop/run-from-driver-store). Changing the directory ID alone would still leave both a rename and a subdirectory mismatch in every row. These are conditional placement checks only. No filesystem redirection model, installation verdict, repackaging or INF edits. Require authorized component discovery and ABI documentation, catalog and OS-specific validation, and an independent Venus panel and runtime binding before attributing any graphics capability.

## Reproduction on Linux with Python 3.12.16

Run `python3 -B -m unittest integration.check_qdcm > tests.log` for six synthetic tests including all eight combinations of three placement conditions, case collisions, broken links, misplaced sources and incorrect histories. The first test run lacked the module. The first mutation run stopped on an ambiguous destination expression. Qualifying the destination tuple fixed the harness. Eight disposable mutations were killed, zero survived and original bytes were checked after restoration.

Run `python3 -B -m integration.qdcm TREES GRAPHICS CHILDREN > private.log` with trusted private directories. Supply the five tree responses as in the linked audit, the three raw graphics texts by basename from Drivers/Graphics/DXKM and Extensions/Graphics/DXKM/MTP, and the two raw Drivers/Graphics/QDCM/qdcmlib8350.inf texts named by full baseline and final commit IDs followed by .inf. Preserve UTF-16LE BOMs. The checker pins SHA-256 and joins each text to the corresponding tree by Git blob ID and size. It handles only these pinned declarations. No DLL, CAT or BIN bytes are needed or distributed.

| File | SHA-256 |
| --- | --- |
| integration/qdcm.py | a5211be12629fda6831040a975e016e4b1d0dad60b5819819d637bdf4b17f6ec |
| integration/check_qdcm.py | 09b43926d046606f6fdcbf8b71dd39d2b68221914cf94c52ff88b34a06a48490 |
| tests.log | 9910609fd7711de3f5bbe579f160e4abb14b5655548b9506185406fb5bbbb90b |
| private.log | 0b8eb13dda66beb785a3996ed39032a3c24a09a4e3e47325c220063c6b6f9165 |

Host metadata analysis only. No new ARM64 model, WDK compile or link, Windows execution or physical acceptance.
