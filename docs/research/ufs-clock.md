# A04 | UFS clock and supply dependencies

The Aloha Android tree and the three stock overlay results pinned by [the storage audit](storage-contract.md) agree on the selected paths. The host and PHY both reference the RPMh crystal clock. The host VCCQ and reference-clock supply point to the same PM8350 L9 node. These are shared dependencies that a future power implementation must account for. They do not establish safe rates, voltages or ownership.

## Evidence and interpretation

The [platform binding](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/Documentation/devicetree/bindings/ufs/ufshcd-pltfrm.txt#L41-L53) (blob aaf17d1646c2b000fd7088ea6d681c4b6b434604) and [parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/scsi/ufs/ufshcd-pltfrm.c#L62-L121) (6c9da5290a40f8c8b352026af8aad30db2d81c51) associate names and frequency pairs by position. Zero denotes a parent or fixed source in the binding. Never treat a zero pair as a request to turn a clock off. Indices come from [GCC](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/dt-bindings/clock/qcom,gcc-lahaina.h) (3d8c5c853afbead61aa95fc9dbdd34910c6f3bab) and [RPMh](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/dt-bindings/clock/qcom,rpmh.h) (61522232b9e2bcce13254578918190293e9b42d1). These are identifiers and original analysis only.

| Host clock in property order | Provider index | Declared pair in Hz |
|---|---|---|
| core_clk | GCC 160 | 75000000, 300000000 |
| bus_aggr_clk | GCC 16 | 0, 0 |
| iface_clk | GCC 159 | 0, 0 |
| core_clk_unipro | GCC 175 | 75000000, 300000000 |
| core_clk_ice | GCC 163 | 75000000, 300000000 |
| ref_clk | RPMh 0 | 0, 0 |
| tx_lane0_sync_clk | GCC 173 | 0, 0 |
| rx_lane0_sync_clk | GCC 169 | 0, 0 |
| rx_lane1_sync_clk | GCC 171 | 0, 0 |

The PHY names ref_clk_src and ref_aux_clk resolve to RPMh 0 and GCC 166. The HWKM km_clk_src resolves to RPMh 24. The named host reset rst resolves to GCC reset 25 (UFS PHY BCR). The PHY reset resolves to the host with argument zero. These references span different namespaces. The [Qualcomm host source](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/scsi/ufs/ufs-qcom.c#L2667-L2680) (712def84b6144f0830d46aca481d695bc4a2f7c4) obtains the named reset and registers a reset controller. Lines 2764 and 2784 also reference the auxiliary supply names.

Host vdd-hba points to GDSC at 0x177004. VCC points to L7, VCCQ and qcom,vddp-ref-clk to L9, and qcom,vccq-parent to S12. PHY analog and PLL supplies point to L5 and L6 respectively. This is direct DT reference evidence only. No inference about regulator enablement, clock votes, sequencing, installed ACPI or PEP follows. The shared ICE range and UFS IORT output 0x4a0 still need independent ownership and routing evidence. Nothing here changes mappings, accesses keys or programs a device.

## Reverse review

Use the [offline environment](../reverse-review.md#run) from the repository root. Run the private comparison only with the authorized SAMPLES and MERGED folders defined in the storage audit.

~~~sh
set -eu
python3 -B -m tools.reverse_review
python3 -B -m tools.ufs_clock
python3 -B -m tools.ufs_clock --private SAMPLES MERGED
~~~

The clock gate is separate from the baseline gate. Python resolves phandles, validates selected names, provider identities, paths and pairs, then serializes nine host slots as 144 bytes. The local tags 1 and 2 mean GCC and RPMh. This format is solely a test input. The C function checks the numeric profile without parsing any firmware. It receives a readable buffer and length. Its direct byte decoder and positional rate checks are independent of the Python name-based encoder. Both use the same pinned observations. Agreement cannot detect a common error in the source assumptions.

Ten synthetic DT faults exercise missing terminators, tuple swaps, incomplete cells, missing or changed rates, wrong rail, wrong reset, wrong HWKM clock, invalid provider width and unexpected identity. Each C run checks a null pointer once, then for every profile one valid span, 145 invalid lengths and all 1,152 single-bit changes. The private run adds four normalized samples to the synthetic one. GCC with undefined behavior, strict bounds and object size checking and a separate QEMU Linux ARM64 run agreed. Each architecture killed three disposable mutants. Accepting a trailing byte returned matrix code 3, truncating an index to eight bits returned 4, and changing the maximum by one Hz returned 2. Restored copies passed again.

| SHA-256 subject | Digest |
|---|---|
| Original C source | a21bd865a1e2dbee700819f7c3330865c7dea031f88f9c59561405d75c6ab5f0 |
| Public gate stdout | e534b243be68991ea7872881f60d9d87bcf441853e8a85c1e5cfd8ebb6f4932f |
| Private gate stdout | 3e9b70915c58d6d453915416ef8e46d1172a4935021abf0d7b8bc48486d1dfff |
| ARM64 Windows freestanding COFF | 1f6ac3e31cd220b89d9cca06ef91a28d6e3ba17cdccd6de25e881004d3f18065 |

The only external definition is venus_ufs_clocks. No driver was linked or loaded. The [host and WDK limitations](preview3.md) remain. All physical acceptance states stay unchanged.
