# N01 | MHI vector accounting

**Three allocated vectors and a generic count of four coexist in the pinned sources.** The inspected power-up check rejects fewer vectors than event rings. With three rings and three vectors that comparison is false. The generic count alone cannot establish a startup failure. Actual allocation and interrupt delivery remain unknown.

## Controller and event paths

[CNSS for QCA6490](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/pci.c#L4952-L4969) requests MSI before registering MHI. The [32-vector partition](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/pci.c#L3824-L3872) assigns indices 0–2 to MHI, 3–12 to CE, 13 to WAKE and 14–31 to DP. The [MHI assignment](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/pci.c#L4629-L4655) indexes the allocated IRQ array and records the count. [Registration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/pci.c#L4733-L4801) attaches the platform node and calls the MHI controller registration function.

The [event reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_init.c#L1160-L1295) enumerates available children in traversal order. The checker requires the three observed suffixes in order, without offload or status overrides. [Priority and type definitions](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_internal.h#L549-L564) put the special threshold at 2. The default type is data. The six channels from the [radio audit](audio-radio.md) all select ring 1.

| Traversal index | Priority | Type | MSI field | Separate ring IRQ request |
| --- | --- | --- | --- | --- |
| 0 | 0 | Control | 1 | Index 1 |
| 1 | 1 | Data | 2 | Index 2 |
| 2 | 2 | Bandwidth scaling | 0 | None in this loop |

[IRQ setup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_init.c#L416-L441) requests index zero for BHI and skips events without the request flag. The special event is queued for [separate processing](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_pm.c#L820-L857). Its zero MSI field is still present in the [event context](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_init.c#L668-L674). No inference about physical sharing follows. The [generic count](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_init.c#L1293-L1295) adds one to the ring count. The [power-up comparison](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_pm.c#L921-L961) uses the ring count directly. See the [synchronous call](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/net/wireless/cnss2/pci.c#L1367) and [wrapper](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/bus/mhi/core/mhi_pm.c#L1140-L1144).

The [PCI0](pci-intx.md) MSI parent declares 32 three-cell SPI records with flag value 1 and normalized IDs 800–831. That pool size agrees with the total request. No mapping of vector indices to specific hardware IDs is established. The audit requires distinct dedicated indices and checks even special-ring field bounds as conservative comparison rules. These rules are specific to this profile.

## Replay

Use Linux x64 and Python 3.12.16. The synthetic suite runs without external inputs. For the final command use a trusted directory with venus-android.dtb and another with the three pinned OS2.0.6.0.UKBCNXM merged m0.dtb through m2.dtb as in the [PCI comparison](pci-intx.md). In SOURCE place the original bytes of the following MiCode Xiaomi_Kernel_OpenSource files at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 under their basenames. All four carry GPL-2.0-only notices.

| File | Git blob |
| --- | --- |
| drivers/net/wireless/cnss2/pci.c | 63904cbe0495e2a6ca5575a27c03fb92fb24d430 |
| drivers/bus/mhi/core/mhi_init.c | 73d5301d0488e2e208ed9957fa63e15925308f7a |
| drivers/bus/mhi/core/mhi_internal.h | 8cebcec5a47856fc09a8d083fb42dbb8d09d6516 |
| drivers/bus/mhi/core/mhi_pm.c | 75bf575b7d7a0228515711252e90440a2b2b842d |

~~~sh
set -eu
python3 -B -m unittest discover -s tests -p check_mhi.py
python3 -B tests/mutate_mhi.py
python3 -B -m tools.mhi SAMPLES MERGED SOURCE
~~~

Only original checks and synthetic fixtures are shipped. The Python checker verifies input identities, extracts the partition, checks selected ordered markers and compares declarations. It does not compile the kernel, execute vendor code or determine the active configuration. All four trees agreed. Five tests include 1,089 count pairs and 256 vector/priority combinations. A priority mutant first raised an unclassified exception on a valid input. The test now explicitly fails on that rejection. All seven disposable changes triggered the assigned assertion failures after rerun. Zero survived. Restored tests passed.

- tools/mhi.py SHA-256 27c613ac622d296edb6a98b2140a12e7ec6485fe2a85d68e87860fd6a00d26b1
- JSON stdout SHA-256 00f238ad95929db77a9cec65bc0f45ae77bb411dc9118ac0765ed18d22eb9c6c

This is a host-side static audit. No ARM64 target code, WDK build, Windows execution or physical acceptance. A native binding still needs verified bridge and endpoint enumeration, MSI translation and delivery, DMA isolation, the actual firmware protocol, regulatory and calibration rights, and a supported signed driver stack.
