# V03 | Which part of the refresh reservation does the DSI path copy?

**The projected console cursor misses the Xiaomi table copy. The conditional
whole-region clear covers it.** All four [board inputs](display-reservation.md)
place the start of dfps_data_region at 0xE4D00000. Under the ordinary
little-endian ARM64 layout the kernel source copies 324 bytes from its start,
ending just before 0xE4D00144. The [Silicium projections](display-console.md)
give the following intersections.

| Detached span | Bytes shared with that copy |
|---|---:|
| Single advertised frame | 0 |
| Whole display reservation including the conditional SEC clear | 324 |
| Console cursor at the end of the reservation | 0 |

Sharing the same 1 MiB reservation does not imply sharing the same record.
The whole-region cache maintenance extent also overlaps. That alone says
nothing about changes to contents. We have no evidence these implementations
ran together, that any data was live or that the exact stock kernel used
this code.

## Trace and conditions

The optional replay checks exact Git blobs in [MiCode venus-r-oss at
7db0abb6726f611eedbbe92bbf8a4291c0dcdb69](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm).
Use the following basenames in KERNEL. The Makefile carries GPL-2.0 and the
four DSI files GPL-2.0-only. They are private source references only. No
upstream source, calibration records or firmware are included.

* Makefile under techpack/display/msm lists the PHY and PLL objects under
  CONFIG_DRM_MSM_DSI. The actual build configuration is unknown.
* dsi/dsi_phy.c matches qcom,dsi-phy-v4.2 and calls dsi_pll_init.
  Each board input has cell-index zero, dsi_pll_5nm and no
  qcom,dsi-pll-in-trusted-vm property at PHY0.
* [dsi/dsi_pll.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_pll.c#L68-L115)
  follows memory-region index zero. The index-zero parse call follows
  the trusted-VM branch and successful clock registration. Copying also
  depends on address resolution, mapping and allocation. The source later
  calls a boot-memory release helper. No persistent ownership follows.
* [dsi/dsi_pll.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_pll.h#L61-L76)
  describes one 32-bit count and sixteen slots of five 32-bit words each.
  Each slot has a flag and clock rate followed by three opaque words.
  Our independent layout probe checks sizes and offsets without casting
  input bytes. No producer ABI or actual values were observed.
* The [5 nm consumer](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dsi/dsi_pll_5nm.c#L938-L979)
  skips a slot only for a different rate with a nonzero flag. The first
  equal rate **or** zero flag therefore ends that search. No assumption
  about the producer's intended flag semantics is needed for this result.
  A VCO clock query is distinct from the [panel refresh rate](refresh.md).

## Passive comparison

[venus_dfps_diff](../../validation/dfps/dfps.h) takes a stable detached
324-byte copy and a 64-bit numeric query. It reads only the count and the
declared flag and rate fields. It returns -1 on null, inexact length or
count above 16. This bound is local policy. For accepted shapes the result
combines the following diagnostics.

| Value | Meaning |
|---:|---|
| 1 | No slot has the requested rate |
| 2 | Multiple slots have that rate |
| 4 | A declared slot has a zero flag |
| 8 | A declared flag exceeds one |
| 16 | The first source candidate differs in rate |
| 32 | The first source candidate has a zero flag |

For example, with synthetic (flag, rate) pairs (0, 8) and (1, 7), query 7
gives 52. Reversing the order gives 4. Both have a unique equal rate.
The comparator scans all declared metadata even after identifying the first
candidate. It never returns settings. A zero mask cannot certify the table,
a refresh transition or safe operation. Require an authorized matching
producer contract, build and lifetime evidence before native integration.

## Reproduce

```sh
python3 -B -m validation.dfps.replay
python3 -B -m validation.dfps.replay --private SAMPLES MERGED SEC FB KERNEL
```

Use the [prior four directories](display-console.md) plus KERNEL above.
The private path adds source and board checks before the same synthetic
suite. No live memory, upstream execution or actual trim values are required.

The initial compile failed on missing dfps.h. After implementation Python
3.12.16 seed 152 generated 2,089 records, including every sequence of zero
through three slots over six flag/rate pairs, count boundaries, every slot
position, 64-bit queries, randomized opaque bytes and reversed orders.
The independent oracle uses lists of matching indices and the earliest
candidate. Of these records 243 exceeded the count limit. The C runner
adds null and length checks. GCC 14.2.0 Linux x64 with undefined behavior,
strict bounds and object size checks and LLVM 19.1.7 Linux ARM64 under
QEMU user 10.0.13 agreed and each killed 12 of 12 disposable mutants.
Both passed after restoration.

One freestanding ARM64 COFF object linked with LLD 19.1.7 as a temporary
no-entry PE with one export and no imports. The replay verifies its digest
and headers without loading it. The [combined display link](display-console.md)
still lacks the protected runtime. No WDK build, Windows execution,
Snapdragon model, physical acceptance or ledger change.

SHA-256 in this environment

```text
407edf514fbde6bccd1d779b2b3a28b45074ac7a16d4a980f10c5c9b4796100c  dfps.c
94818305a40f154a48ab91b87681538af8cdf9574596b18b0cb7d2f7af7e3fa2  dfps.h
ec0ceda66076c6cb4cc673c44e2b4597763e60434c16a9f83f60dbca39b412f6  replay.py
6d51d9f74869e8badaf9cd2a791f96f278b1fd818afa1810a8dcd64b8f1e10a9  test_dfps.c
b75bf9aaa0cb0b1d94ad5e2a1a5191b2d2dd2438dd6d697737abe22870292637  frames.inc
83d0e88a4e8bdafe15413711dcf7480511595defa81c0e22745e22860e3f31d6  ARM64 ELF
db0d1b995d075249f47019cbb3ab39c7857b76be7e26f48111692e5ef3013b12  ARM64 COFF
2968828f40e885a8ee7c04dd596995e922e60b9b08af729a5a7305c3b4f638a3  ARM64 PE
70f45fed3799212d28ae294a0a964d4c5e69f1be50805594b4598464353660d1  public stdout
70e1f312868c2681964f4cef91fec033772edba6269c0fb5367e5e5c085b27b8  private stdout
```
