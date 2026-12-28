# A12 and A04 | Component builds in the Venus package

**Use a component-specific build baseline.** The same OS2.0.6.0.UKBCNXM package declares Android 13 for boot and vendor and 14 for system. Do not choose vendor interfaces or a recovery set from a single displayed OS number. These declarations cannot identify the running kernel, firmware, active slot or installed component versions.

## Two independently pinned members

The [existing stock prefix](template-inventory.md) contains both files in full. The [replay](../../validation/buildmeta/replay.py) checks zero-based tar positions 12 and 24, paths, sizes and digests before examining the two arrays. No extraction to disk. File hashes identify these samples only. Neither package authenticity nor chain validation is established.

| Member | File bytes | Descriptor bytes | SHA-256 |
| --- | ---: | ---: | --- |
| vbmeta.img | 8192 | 3648 | bc68dc1d522fc4070f0e51307a8bb6dbb3b513b9a0d24147ad8988bb5d9e7520 |
| vbmeta_system.img | 4096 | 1896 | bc259474f73cf8f8b83559ef0e86348b33f3ce28770f238fe6606d2e7aab78d3 |

| File | Chain names | Hash names | Hashtree names | Component os_version properties |
| --- | --- | --- | --- | --- |
| vbmeta | vbmeta_system | boot, dtbo, vendor_boot | mi_ext, odm, vendor | boot, vendor and odm 13. mi_ext 14 |
| vbmeta_system | none | none | product, system, system_ext | all three 14 |

The [slot comparison](slot-projection.md) found no matching used system or vendor labels for either suffix. Both names appear here under different parents. [Android 14 name derivation](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libfs_avb/avb_util.cpp#L225-L251) (Apache-2.0) gives the same AVB name for physical and logical system_a with slot selection. [Community SM8350 fstab](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/50306ca2f44c8bce1f1632c8fa10c34a8463d902/rootdir/etc/fstab.qcom#L38-L43) marks both logical with these respective parents (Linux Foundation three-clause terms). This is a comparison only. Require the effective Venus fstab, both logical metadata copies per relevant slot, actual extents, snapshot state and [independent recovery evidence](diagnostic-boot.md).

## Bounded inventory

The original Go reader accepts a detached array of 1 to 4096 bytes subject to complete aligned records. It inventories names and properties only. AOSP Android 14 r50 libavb headers (MIT) define the [outer layout](https://android.googlesource.com/platform/external/avb/+/c024b44b17db0d5dfeaf064aba8a46dbcf3f214d/libavb/avb_vbmeta_image.h#93), [record framing](https://android.googlesource.com/platform/external/avb/+/c024b44b17db0d5dfeaf064aba8a46dbcf3f214d/libavb/avb_descriptor.h#40), [properties](https://android.googlesource.com/platform/external/avb/+/c024b44b17db0d5dfeaf064aba8a46dbcf3f214d/libavb/avb_property_descriptor.h#38), [hashtree](https://android.googlesource.com/platform/external/avb/+/c024b44b17db0d5dfeaf064aba8a46dbcf3f214d/libavb/avb_hashtree_descriptor.h#40), [hash](https://android.googlesource.com/platform/external/avb/+/c024b44b17db0d5dfeaf064aba8a46dbcf3f214d/libavb/avb_hash_descriptor.h#40) and [chain](https://android.googlesource.com/platform/external/avb/+/c024b44b17db0d5dfeaf064aba8a46dbcf3f214d/libavb/avb_chain_partition_descriptor.h#39). The earlier [r1 chain layout](https://android.googlesource.com/platform/external/avb/+/386fb90492db3bd6bc484a579bcde5b43a2a0292/libavb/avb_chain_partition_descriptor.h#38) reserves the word at offset 28. The local profile requires zero there under either interpretation.

The reader limits partition names to 1–64 lowercase ASCII letters, digits or underscores. It accepts printable ASCII keys and values of 1–64 and 1–128 bytes respectively, zero descriptor flags for the three image kinds, minimal zero padding and exact consumption. Repeated names within an array fail. Identical repeated properties are counted and conflicting values fail. An unsupported record discards the whole result. No inference about ignored fields, opaque data, signatures, rollback, protection status, storage or bootability is possible from success.

## Reproduce

Use the [catalog toolchain](template-inventory.md). Run `python3 -B -m validation.buildmeta.replay` from root, adding `--private SAMPLES` for stock-prefix.tgz. Public replay is entirely synthetic. Private mode adds both detached arrays and rejects a truncated input and unknown first tag. Outputs contain no raw member data.

- Tests initially failed for the missing reader. The first padding mutant survived because the three-character key left one padding byte before eight more were appended. A four-character key makes the surplus exactly eight. The changed comparison now fails its intended assertion.
- The first private oracle wrongly expected three repeats per file. A separate Python count of NUL-delimited keys within framed properties gave 16 occurrences for 13 keys and 11 for 9 respectively. Repeated security patch keys were boot, vendor and mi_ext in the first, system and product in the second. The Go replay checks aggregate counts, value agreement, image names and tags, and the seven listed OS versions.
- Review exposed a surviving image-name mutant at d072d27c382bbeef4293f9817b3d5d697502b69d. Both synthetic runs returned success after weakening the upper bound to 65. The fixture now isolates names of 1, 64 and 65 bytes with an eight-byte opaque field. The same mutant now triggers the expected negative test on both architectures.
- The corrected targeted and full runs passed. Native Go statement coverage reached 100%. Linux x64 and QEMU Linux ARM64 rejected all 12 disposable mutants and reproduced the original binaries after restoration. The Windows ARM64 Go test executable was cross-built only. No WDK, Android runtime, physical test or release.

### Output summary and SHA-256

```
Stock metadata: boot vendor odm 13, mi_ext system system_ext product 14.
Linux amd64 and arm64 750eca67a6ae1eef6fe40ea732e566c669dd9a18179bc979e66e20ecd4482a57 da0fe66b19c8174db7ffa895f54c0b03d25aa56172b02b37f49bfd7dec77f1a5
Windows arm64 test PE, compile only 7a52f1bc3412fb61cfb489f9588cc00753df1697b506ba1087ee8c8c8cca2522
b8704303ae738d0f59013e3c59b584a81d235292e20feec0f9ddea73584e1177  ../build172b.public
e2b5f6bc786e350cefd41fd81bcd1b8bc98ca413575682b66192f432c5dc7ae9  ../build172b.private
625ac2cdc43b89fd18f2ec8e5b657b071e9e358e1861752efccd94d506a19800  validation/buildmeta/go.mod
10d4af340f7bfdaa0e1754af5ce632e9f0b26be7a815567f6e20d42fbfc4c72d  validation/buildmeta/inventory.go
a65d3f9db63708976316102d0a10ddf85b36543d1f024f489e202bbc78df19d3  validation/buildmeta/inventory_test.go
862c91fbfbd419b58cdbecc606ac596ee41a77db86965f16f73a0e066ee9dcff  validation/buildmeta/replay.py
```
