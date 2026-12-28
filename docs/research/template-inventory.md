# A12 and A04 | Stock template inventory and unresolved capacity

**The package cannot establish a recoverable layout.** In the OS2.0.6.0.UKBCNXM group 0 backup template the nonzero-type userdata entry has an inclusive end one block below its start. Both CRCs match. Treat that extent as unusable. This is a package observation only. It gives no indication of damage on any phone.

## What the sample establishes

Use only the [existing 32 MiB prefix](../M0-offline-evidence.md) with SHA-256 c88c82bdb3c53b4b52f024c3addb49222717bcc0abfcaa7e111c7ba61c364881. The replay examines nine complete GPT members among the first 35 tar records. The group is the numeric filename suffix. Keep that context when interpreting names. No claim of an installed logical unit number follows.

| Group | Available template files | Header and array pairs | Nonzero-type records per array | Nonempty unused records per array |
| --- | --- | ---: | ---: | ---: |
| 0 | backup | 1 | 34 | 0 |
| 1 | backup | 1 | 2 | 1 |
| 2 | backup, both | 3 | 2 | 1 |
| 3 | both | 2 | 5 | 1 |
| 4 | backup | 1 | 71 | 1 |
| 5 | backup, main, both | 4 | 6 | 1 |

The arrays agree byte for byte within each group. Count each group once. The 120 nonzero-type records include the unresolved entry. There are 118 distinct labels, 28 paired A/B stems and two collisions. Both splash and logdump occur in groups 0 and 4. The five nonempty unused records have zero type GUIDs. Manual inspection found the label last_parti on each. Do not promote a name to a partition. The replay also counts four text annotations in patch0.xml describing the actual sizing of userdata entry 34. It never interprets XML operations.

[UEFI 2.11 chapter 5](https://uefi.org/specs/UEFI/2.11/05_GUID_Partition_Table_Format.html) distinguishes the declared array bytes covered by CRC from the reserved region. The samples declare 32, 64 or 96 entries of 128 bytes within 16 KiB. Requiring 128 declared entries would lose all twelve observations. A zero type marks an unused entry. Equal endpoints give one block. An inverted used extent fails an installed-layout requirement regardless of CRC.

A possible explanation comes from Qualcomm Linux [placement](https://github.com/qualcomm-linux/qcom-ptool/blob/d52708c2eda19911e63c916b1cf57f3fa25e20e3/qcom_ptool/layout.py#L105-L143) and [serialization](https://github.com/qualcomm-linux/qcom-ptool/blob/d52708c2eda19911e63c916b1cf57f3fa25e20e3/qcom_ptool/gpt.py#L140-L164). Growth can defer the final size while the generator still computes CRCs. [Growth defaults off](https://github.com/qualcomm-linux/qcom-ptool/blob/d52708c2eda19911e63c916b1cf57f3fa25e20e3/qcom_ptool/spec.py#L53), and [board handling](https://github.com/qualcomm-linux/qcom-ptool/blob/d52708c2eda19911e63c916b1cf57f3fa25e20e3/qcom_ptool/board.py#L219-L259) can use a placeholder. [Issue 53](https://github.com/qualcomm-linux/qcom-ptool/issues/53) provides background. No Xiaomi generator identity or configuration was established. This BSD-3-Clause project is an independent comparison only.

MU [entry checks](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/GptLib/Gpt.c#L384-L400) flag reversed endpoints. [Child discovery](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c#L212-L246) can skip a bad entry after setting overall success. These BSD-2-Clause-Patent sources cannot establish what the [Venus module](logger-depex.md) does. Neither a successful discovery status nor a checksum can establish that all expected partitions were exposed.

## Independent size comparison and limits

The [Venus board file](https://github.com/LineageOS/android_device_xiaomi_venus/blob/513d6ce00d14c07e219582f9199a56f72e43e96a/BoardConfig.mk#L9) inherits [SM8350 common](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/50306ca2f44c8bce1f1632c8fa10c34a8463d902/BoardConfigCommon.mk#L97-L106). Under the 4096-byte block interpretation the template sizes agree with the LineageOS declarations for super (9,126,805,504 bytes), both boot labels (201,326,592 each) and both vendor_boot labels (100,663,296 each). The [product](https://github.com/LineageOS/android_device_xiaomi_venus/blob/513d6ce00d14c07e219582f9199a56f72e43e96a/lineage_venus.mk#L12-L16) identifies M2011K2G. Agreement cannot identify the Chinese stock variant or usable capacity.

[Product settings](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/50306ca2f44c8bce1f1632c8fa10c34a8463d902/common.mk#L12-L19) include Virtual A/B. The [additive OTA list](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/50306ca2f44c8bce1f1632c8fa10c34a8463d902/BoardConfigCommon.mk#L10-L21) and [slot-select mounts](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/50306ca2f44c8bce1f1632c8fa10c34a8463d902/rootdir/etc/fstab.qcom#L38-L53) differ. For example modem, dsp and bluetooth are slot-select mounts outside that particular addition. The vendor include at line 193 prevents treating the addition as exhaustive. Makefiles carry Apache-2.0 and the fstab carries Linux Foundation redistribution terms. No third-party payload or code is included.

Keep A12 blocked pending independently verified recovery materials, region and build, actual geometry and both tables per logical unit, logical metadata generations, [snapshot state](https://source.android.com/docs/core/ota/virtual_ab/implement), bootability and retry state, and preservation of encrypted data dependencies. A pair of labels cannot establish any of these. Keep the [preboot isolation requirement](diagnostic-boot.md) separate.

## Offline replay

Use the trusted repository root on Linux x64 with local Go 1.27.5, Python 3.12, LLVM 19.1.7 and QEMU user 10.0.13. The first command requires no private inputs. Only use the second with the authorized stable directory already containing stock-prefix.tgz. Without it report private evidence as NOT_RUN.

```sh
python3 -B -m validation.catalog.replay
python3 -B -m validation.catalog.replay --private SAMPLES
```

[Inspect](../../validation/catalog/catalog.go) accepts detached header and entry regions. The boolean only reports whether inventory was possible. A descending difference of one is counted and assigned a zero size sentinel. Reject larger inversions, overflow, malformed names and duplicate names within one group. Only printable ASCII encoded as terminated, zero-padded UTF-16LE and zero region padding are supported. The helper does not validate actual disk positions, usable boundaries, partition overlap, identity GUIDs, protective MBR, authenticity or installation safety. It emits no placement data.

Review at eb471a6 found that shortening the loop by one entry survived the synthetic tests on both targets. The previous final slots were empty. The revised profile places a distinct descending record in the final slot of each declared count and checks membership separately from zero size. The shortened loop now fails with the expected missing final record diagnostic.

The initial Go tests failed at undefined Inspect. Synthetic tests use detached fields and a bitwise CRC oracle. They cover each short input length, overlong buffers, one-bit changes across each byte of a 92-byte header and a 4096-byte declared array, recomputed checksums and arithmetic limits. Go vet and native 100% statement coverage for the parser passed. Both Linux x64 and QEMU ARM64 detected all 14 disposable mutations. Private replay verified the prefix before parsing, compared zlib CRCs, tested the detached fields on both targets and rejected truncation and a corrupted header. Windows ARM64 test PE compiled and inspected only. No WDK build, Windows execution or physical validation.

```
Stock templates only. 12 records, 6 groups, 118 labels, 28 pairs. Unresolved userdata.
Linux amd64 and arm64 7d29b8f284dc464859f51c817b00129a81654dd4dfc7d34ceea7e47b2bcbcfe9 54e407cca916fd4f49addd8eed47592dc4f4beeadf2c33020d4bd4c4c1de056a
Windows arm64 test PE, compile only a3f80109632d44651e2fd88b5c382ae7273d7c2bd83c75a69d339751d54619d7
61a4f3480d756c720285110b6b331a1db2f39ca4d306db1d02402db565445495  ../catalog168b.public
821b43968ae5a10a77a5983b4f24563c41954391354506acf0a3cc29c75fcd4c  ../catalog168b.private
a1c57b107722b81ab1f253fc05cbf59bc23bca7f0ec202917d82c70b58b359f5  validation/catalog/catalog.go
0ead1393d53c673ed67941409aa780662295c9641591fa6545caa46786b3dd27  validation/catalog/catalog_test.go
21b9141c15bd49633f3bf5329fdac98c72add19d966bb357aee76c13372c5ceb  validation/catalog/go.mod
8dfa207cccd13ab9a71a3ac873b44a368eb6bda0b675bebce752064d6d1f46da  validation/catalog/replay.py
```

Searches included `site:github.com qualcomm partition XML ptool.py NUM_DISK_SECTORS GPT partition UFS LUN Qualcomm`, `site:source.android.com virtual A/B physical partitions bootloader merge metadata slotselect` and `%E5%B0%8F%E7%B1%B311%20%E9%AB%98%E9%80%9A%20UFS%20%E5%88%86%E5%8C%BA%E8%A1%A8%20GPT%20rawprogram%20NUM_DISK_SECTORS%20%E5%88%86%E5%8C%BA%20%E9%80%BB%E8%BE%91%E5%8D%95%E5%85%83` (UTF-8 encoded). No installed Venus layout or verified recovery demonstration was established.
