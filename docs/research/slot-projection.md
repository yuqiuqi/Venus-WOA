# A12 and A04 | Which vendor names can the stock templates explain?

**Neither hypothetical slot resolves all five names.** Keep recovery blocked. The [template inventory](template-inventory.md) contains boot, dtbo and vbmeta with each suffix in group 4. No group supplies a used label for system or vendor with either suffix. In particular vendor_boot is a different label. Logical partitions inside super could explain the gap. This comparison cannot establish their presence or diagnose a damaged device.

## What differs between the trees

[Replay](../../validation/catalog/firststage.py) pins the [reference and three stock-derived trees](finger.md) independently of the [stock prefix](template-inventory.md). Each has one Android DT fstab child named vendor. Its path ends in 1d84000.ufshc/by-name/vendor. The flags are wait,slotselect,avb without logical. The vbmeta parts list is vbmeta,boot,system,vendor,dtbo. No slot_suffix property is present under /firmware/android.

| Input | Vendor status | Literal slot suffix in static chosen bootargs |
| --- | --- | --- |
| Aloha reference | disabled | _a |
| Three OS2.0.6.0.UKBCNXM overlay 27 products | ok | absent |

The reference suffix belongs to a different input. All three products share the overlay. Bootloader edits, bootconfig and the selected ramdisk are unknown. An absent static argument cannot identify a running slot.

## Conditional Android 14 interpretation

These source links pin AOSP android-14.0.0_r1, Apache-2.0. They explain the hypothetical comparison. No upstream implementation or firmware is bundled.

1. [DT selection and child status](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/fs_mgr_fstab.cpp#L337-L430) allow an alternate Android DT root and skip disabled entries. [Slot expansion](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/fs_mgr_slotselect.cpp#L48-L76) requires a nonempty suffix for slotselect. [Source lookup](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/fs_mgr_boot_config.cpp#L142-L172) checks compatible DT, property, bootconfig and kernel command line in order. The offline comparison deliberately rejects disagreement and values outside _a and _b. Empty represents known absence only. Do not call the comparison with unreadable evidence encoded as empty.
2. [First-stage selection](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/init/first_stage_mount.cpp#L153-L166) tries DT first. An [empty or failed DT parse](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/fs_mgr_fstab.cpp#L741-L759) leads to the [default path](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/fs_mgr_fstab.cpp#L819-L841) and a first-stage flag filter. This filter does not guard the successful DT branch. No assertion about the actual selected path follows.
3. Suppose the stock-derived DT remains unchanged, this one entry survives parsing and filtering, the VBootV2 path runs, and a stable suffix is supplied. [Device collection](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/init/first_stage_mount.cpp#L662-L726) includes the nonlogical basename and suffixed vbmeta names with logical exclusions. Here vendor appears twice before set deduplication and no logical entry excludes system or vendor. The [Go comparison](../../validation/catalog/resolve.go) checks these five fixed stems under each hypothesis. Bit j records a used name in file group j even for an unresolved extent. A true result means comparison only. Group numbers do not identify installed logical units.

## Why a status summary cannot clear recovery

[Snapshot state projection](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libsnapshot/snapshot.cpp#L2989-L3029) can report HAL NONE for Initiated, MergeNeedsReboot and MergeCompleted as well as None. [Userspace fastbootd](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fastboot/device/variables.cpp#L435-L458) emits none for every returned status except SNAPSHOTTED and MERGING. A [diagnostic dump](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libsnapshot/snapshot.cpp#L3768-L3802) during merge can reach [connection setup](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libsnapshot/snapshot.cpp#L3095-L3110) and a [service start request](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libsnapshot/snapuserd/snapuserd_client.cpp#L46-L58). Never assume observation is passive from a method name.

[Community SM8350 settings](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/50306ca2f44c8bce1f1632c8fa10c34a8463d902/common.mk#L109-L112) select QTI boot services. Neither those settings nor AOSP prove the shipping implementation. Require the effective first-stage configuration, actual logical metadata and mappings, authenticated same-generation slot and health evidence, acquisition status and independent OTA and snapshot state before considering the [other recovery gates](diagnostic-boot.md). No invocation of Android interfaces is part of this check.

## Reproduction

Use the [catalog toolchain](template-inventory.md) and run `python3 -B -m validation.catalog.firststage`. Add `--private SAMPLES MERGED` for the pinned prefix and trees. Without those inputs the package and tree observations remain untested locally. The Python profile assertions and Go comparison are separate checks. The latter uses synthetic suffixes and one array per group after byte agreement across copies.

The initial tests failed to build for missing suffix and Project. The final native Go package tests reached 100% statement coverage. Linux x64 and QEMU Linux ARM64 exercised 256 suffix combinations, all 64 group masks per stem and eight of eight detected mutations with restored builds. Private replay checked four trees, rejected six tree alterations per tree and tested fragment truncation and header corruption on both architectures. The Windows ARM64 test PE was cross-built only. No device, Android runtime, WDK or Windows execution.

### SHA-256 and private output summary

```
Stock scenarios A/B: group 4 vbmeta boot dtbo, no system or vendor label. Four trees, 24 faults.
Linux amd64 and arm64 7df36800f9b1a2c00455f293ec7d69422e69c37b286706c4b6e27ba2606859b7 2ac174a4f4c8b4c9a5d2c3d61fe40a0b36ba2ab2fd87d6f6559ac42da1a7033e
Windows arm64 test PE, compile only 6f721f9f97a99ba4aad21d409bd065ccf70fc436f6d10fb4db8cf388dd630fea
9e6a11a859375781a356152f99f72aae9dc3eea2c691216e6b4e16148f2091ae  ../fstab171.public
1c1c19d2b3b382f730eefdc882e6db65d4a65a1f37cc457cbbf0aecf00c12dd7  ../fstab171.private
a1c57b107722b81ab1f253fc05cbf59bc23bca7f0ec202917d82c70b58b359f5  validation/catalog/catalog.go
0ead1393d53c673ed67941409aa780662295c9641591fa6545caa46786b3dd27  validation/catalog/catalog_test.go
1529276e6d9206e860f2074fe0e72fe279c03137bf51bf683675c86cd2e95f42  validation/catalog/firststage.py
21b9141c15bd49633f3bf5329fdac98c72add19d966bb357aee76c13372c5ceb  validation/catalog/go.mod
8dfa207cccd13ab9a71a3ac873b44a368eb6bda0b675bebce752064d6d1f46da  validation/catalog/replay.py
4a36b26df5fa63ef11127ccd287daf859dfe6ba9553dbcc0a0e9ba35923fd60d  validation/catalog/resolve.go
7038f61c6aae8022f5c4a6d45d9a8b3fabb82d0f9a77c60e35fcb2e4610f10df  validation/catalog/resolve_test.go
```
