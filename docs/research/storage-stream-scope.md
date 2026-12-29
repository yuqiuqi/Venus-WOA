# A04 and A09 | Storage IDs in the Venus SMMU ranges

**Neither stock PCI requester map produces any of the four candidate storage IDs.** This narrows one [unresolved indirect routing question](iort-routing.md). The second UFS requester remains unidentified. Do not edit IORT, enable a client or infer which component owns a stream.

## What the six trees say

The [comparison](../../validation/stream_scope.py) checks Lahaina bases 0 through 2 and their three hash-pinned overlay 27 results for OS2.0.6.0.UKBCNXM. The two PCI nodes each declare unmasked singleton mappings for requester IDs 0 and 0x100, in that order in the stock data. Each output references the apps SMMU. PCI0 has no status property. PCI1 changes from absent status to disabled. Retaining disabled declarations avoids silently discarding possible conflicts.

| Apps SMMU translation buffer unit | Half-open stream range | Relevant IDs | Declaration evidence |
| --- | --- | --- | --- |
| anoc_1 | [0, 0x400) | 0xE0, 0xC0 | UFS at 1d84000 declares 0xE0. Status changes from disabled to ok. |
| anoc_2 | [0x400, 0x800) | 0x4A0, 0x4E0 | SD at 8804000 declares 0x4A0 and remains disabled. |
| anoc_1_pcie | [0x1C00, 0x2000) | 0x1C00, 0x1C01, 0x1C80, 0x1C81 | PCI0 and PCI1 output pairs respectively. |

The graphics SMMU repeats the first two numeric ranges under different providers. Matching a range without the parent is ambiguous. The [MiCode lookup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iommu/arm-smmu-qcom.c#L1376-L1388) uses a start and count within one controller. A range containing a number cannot identify a requester. The [direct mask comparison](storage-contract.md) remains separate.

The [PCI caller](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iommu/of_iommu.c#L127-L140) and [RID translation](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/base.c#L2298-L2345) explain the four-cell form. Only a single requester per tuple is accepted here. The [newer Linux layout](https://github.com/torvalds/linux/blob/ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7/arch/arm64/boot/dts/qcom/sm8350.dtsi#L1934-L1935) with another output cell is outside this pinned profile.

## Why another board cannot fill the gap

Linux v6.12 [SM8350 SD](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/arch/arm64/boot/dts/qcom/sm8350.dtsi#L2189-L2205) has 0x4A0. On SC8280XP, [a distinct UFS card controller at 1da4000](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/arch/arm64/boot/dts/qcom/sc8280xp.dtsi#L2363-L2378) has 0x4A0 and [SD](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/arch/arm64/boot/dts/qcom/sc8280xp.dtsi#L3151-L3168) has 0x4E0. Numeric resemblance cannot establish table ancestry or a second stream for the Venus controller.

The apps SMMU declares qcom,skip-init. MiCode's [reset path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iommu/arm-smmu.c#L4199-L4261) skips bulk stream mapping and context bank reset. Other state changes remain possible. The [handoff scan](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iommu/arm-smmu.c#L4336-L4370) is separate. Never classify driver probe as read-only. Require build-matched installed IORT, requester-specific translation evidence and ownership across firmware handoff.

## Reproduction and provenance

    python3 -B -m unittest discover -s tests -p check_stream_scope.py
    python3 -B -m validation.stream_scope PRIVATE_DIRECTORY

Use the [private stock prerequisites](dbi.md) and trusted fdtoverlay 1.7.2. Public tests cover the 2048-ID boundary oracle, malformed ranges and PCI tuples, and input drift. Private replay rejects an introduced RID mask, swapped port mapping, malformed skip-init, substituted SD tuple and duplicate TBU range on each merged tree. Initial discovery failed on the missing module. These are host parser tests. No target execution or actual DMA is involved.

English searches for Lahaina stream-id-range and Chinese Mi 11 SMMU routing searches yielded no board-specific requester contract. Compare [MiCode ranges](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/msm-arm-smmu-lahaina.dtsi#L229-L339) and [PCI declarations](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina-pcie.dtsi#L99-L100). MiCode DTS rights are unconfirmed. MiCode driver references are GPL-2.0, OF base GPL-2.0 or later, and the Linux v6.12 SoC trees BSD-3-Clause. Only original code and observations are included.
