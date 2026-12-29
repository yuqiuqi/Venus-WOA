# A12 | A stored snapshot can read back as NONE

The Android 14 reference HAL can return NONE while the detached Virtual A/B message still says SNAPSHOTTED. The determining comparison is between the slot at status write and the boot slot supplied to the getter. Neither is a logical partition metadata index.

| Persistent update | Stored status | Writer / current | Observed HAL | HALMatches | UpdateMatches |
|---|---|---|---|---|---|
| Unverified | SNAPSHOTTED | A / A | NONE | true | true |
| Unverified | SNAPSHOTTED | A / B | NONE | false | true |
| None | SNAPSHOTTED | A / A | NONE | true | false |
| Unverified | SNAPSHOTTED | A / A | SNAPSHOTTED | false | true |

The [two-report check](lp-replicas.md) returns Conflict for the first row because it compares against the write label. The new [detached comparison](../../validation/replicas/misc/projection.go) retains the stored and projected labels separately. Row three is a counterexample to treating ReportedNone as clearance. In row four a vendor may return the stored value directly. A mismatch with this particular getter cannot diagnose corruption or HAL nonconformance. Even two true comparisons grant no permission or recovery assurance.

## Source trace

AOSP android-14.0.0_r1, Apache-2.0, reference facts only.

- The [packed declaration and constants](https://github.com/aosp-mirror-neo/platform_bootable_recovery/blob/2e6ff7bc40063d38fc5478389a47c0fafba20bfd/bootloader_message/include/bootloader_message/bootloader_message.h#L86-L116) disagree with a version-1 comment. The [magic change](https://github.com/aosp-mirror-neo/platform_bootable_recovery/commit/682d2a5db2a61a6f97c09d7c143e023fe2bd4e14) and [initializer](https://github.com/aosp-mirror-neo/platform_hardware_interfaces/blob/40e9f1537e308ed49e3b561ce333e3f2bb64f31e/boot/1.1/default/boot_control/libboot_control.cpp#L379-L401) establish version 2. Initialization can write. Do not start a service for this check.
- The [write path and getter](https://github.com/aosp-mirror-neo/platform_hardware_interfaces/blob/40e9f1537e308ed49e3b561ce333e3f2bb64f31e/boot/1.1/default/boot_control/libboot_control.cpp#L403-L440) use the [HIDL enum](https://github.com/aosp-mirror-neo/platform_hardware_interfaces/blob/40e9f1537e308ed49e3b561ce333e3f2bb64f31e/boot/1.1/types.hal#L19-L42). [VTS](https://github.com/aosp-mirror-neo/platform_hardware_interfaces/blob/40e9f1537e308ed49e3b561ce333e3f2bb64f31e/boot/1.1/vts/functional/VtsHalBootV1_1TargetTest.cpp#L89-L99) explicitly accepts either immediate readback for SNAPSHOTTED. See [bug 154449745](https://github.com/aosp-mirror-neo/platform_hardware_interfaces/commit/f0fbfdd1b4e438354f0eed6f75497d2315658211). No VTS execution.
- [libsnapshot writes](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libsnapshot/snapshot.cpp#L2987-L3029) can occur on either side of persistence with HAL support enabled. A coherent observation can still catch an intermediate state. The [debug dump](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libsnapshot/snapshot.cpp#L3768-L3808) deliberately skips locking. [Rollback handling](https://github.com/aosp-mirror/platform_system_core/blob/b8e07c25c4190f4338a6ce0394497925128d2609/fs_mgr/libsnapshot/snapshot.cpp#L1660-L1694) separately considers the rollback indicator. The recorded writer alone cannot establish rollback.

[Community Venus](https://github.com/LineageOS/android_device_xiaomi_venus/blob/de881b6a9800baea0853464854ab8cd7bb6a950e/device.mk#L9-L10) inherits [SM8350 common](https://github.com/LineageOS/android_device_xiaomi_sm8350-common/blob/11bdf5c30b3b346e42f264ed245d400e12c7dca6/common.mk#L108-L112) (Apache-2.0), which requests a QTI implementation. A separate [QTI reference](https://github.com/sonyxperiadev/vendor-qcom-opensource-bootctrl/blob/c423b932f817e4657375b609321322c8d960279c/1.1/libboot_control_qti/libboot_control_qti.cpp#L718-L727) (BSD-3-Clause) calls the helper by name. Its [slot resolver](https://github.com/sonyxperiadev/vendor-qcom-opensource-bootctrl/blob/c423b932f817e4657375b609321322c8d960279c/1.1/libboot_control_qti/libboot_control_qti.cpp#L434-L493) can default to zero on enumeration or property failure and uses prefix comparisons. A fallback could mimic the first row. These source pins do not establish a linked pair or stock OS2 behavior.

## Local contract

Only use immutable detached records and independently verified two-slot context. Require coherent, successful and current observations from one backing device, build, boot and capture generation before assigning a common nonzero ticket and setting Coherent and the two observation flags. Set Current only from an independently confirmed exact boot suffix, _a or _b. Exclude inferred or fallback slot zero, partial captures and unlocked dump evidence alone. An index of 0 or 1 selects the comparison context only. Observer assertions cannot authenticate their own provenance.

Require exactly 64 bytes. Offset 0 holds version 2, bytes 1–4 hold little-endian 0x56740ab0, byte 5 holds 0 (NONE), 2 (SNAPSHOTTED) or 3 (MERGING), byte 6 holds the writer slot 0 or 1. Reject nonzero reserved bytes 7–63 as a conservative local rule. The reference getter alone does not enforce all these checks. Missing, unsupported, UNKNOWN or CANCELLED evidence yields the zero result with empty labels. Otherwise HALMatches compares the observed label to the reference getter projection and UpdateMatches compares the stored label to the expected write for the persistent state.

No acquisition API or upstream code is included. Still require verified installed services, coherent boot and merge indicators, per-partition snapshot and COW inventory, [base extent evidence](lp-sharing.md) and independent recovery materials. No real device, private sample, Windows execution or restore was tested.

## Public replay

Use the [isolated Linux toolchain](lp-replicas.md) with Go 1.27.5, Python 3.12.16, QEMU user mode 10.0.13 and LLVM 19.1.7. Run from the root.

```sh
set -eu
grep -E '^[a-f0-9]{64}  validation/replicas/' docs/research/misc-projection.md | sha256sum -c -
python3 -B -m validation.replicas.projection
```

The [oracle](../../validation/replicas/misc/projection_test.go) uses a four-column readback table, all 256 status bytes, seven HAL labels and eight update values. Additional cases cover short and oversized records, bit faults, invalid writers, ambiguous suffixes, missing observations and stale tickets. The replay measured 100% Go statement coverage of the new misc package. All 17 disposable mutations reached the intended failing assertion on both Linux x64 and QEMU ARM64. Zero survived. Both restored Linux test hashes matched. Windows ARM64 PE cross-build only.

```text
32c67d94182ed96566ce30494ddc98f1e2e9712d4fa279d6bcdd54da1f462f99  validation/replicas/misc/projection.go
73e8d055e58b954eed2b7caf795cae3c46217b6a994be9d24dee2088e4a7acff  validation/replicas/misc/projection_test.go
eccff08daf2ecbca65b839cdf38a8aa41dd1f25b6a06e49fec3c39ea385f6ecc  validation/replicas/projection.py
fb95f02eb74c3d5c3fbe2d662b054c451a1a1fe8f5c4e15e222aadf1536eccb5  Linux amd64
6f93a55cadcdd8d30b1c0e722a45e017ac44c1daf4724b5258913562b39749ed  Linux arm64
49b0a134f30fe7845d80032809621e584e7f1f56f53e6a57d86782bd9b92852e  Windows arm64
```
