# S08 | Infrared SPI transfer clock evidence

**The child limit is ten times the driver request.** The Android reference and three merged Venus trees give the SPI controller at 0x984000 a 50 MHz ceiling and its ir-spi child at chip select zero a 19.2 MHz ceiling. The Xiaomi source requests 1.92 MHz transfers with 32 bits per word. None of these values specifies the optical carrier. The [passive comparator](../../platform_checks/infrared/infrared.c) checks a hypothetical clock observation. It does not transmit, program a clock or generate a waveform.

## Source chain

The [shared-engine check](gpi.md) distinguishes the disabled I2C alias. The active controller declares qcom,spi-geni, matching spi-msm-geni.c line 2106. The similarly named spi-geni-qcom.o is a separate Makefile target. The controller accepts 4 through 32 bits per word at line 1932. The endpoint driver matches ir-spi at line 278 and requests its default transfer rate at lines 148 and 253.

All three clock references resolve to the Lahaina GCC node at 0x100000. IDs 84, 126 and 127 correspond to wrapper 0 serial engine 1, master AHB and slave AHB. The GCC lookup at line 4107 resolves to the branch at line 2740. Its source uses the shared engine 0 frequency table at line 851.

The controller initializes oversampling to one and uses two for hardware version 1.0 (lines 1070 and 1148–1155). The GENI library obtains a runtime table via clock rounding. It evaluates each rate with an upward-rounded divisor for the scaled request, retaining the first candidate with the least integer shortfall. An exact match ends that search. The comparator models an ordered subset of the static table. Neither the actual rounded table nor the hardware revision is known.

| Factor | Nominal source MHz and divisor combinations yielding exactly 1.92 MHz after scaling |
| --- | --- |
| 1 | 19.2 / 10, 48 / 25, 96 / 50 |
| 2 | 19.2 / 5, 96 / 25, each followed by division by two |

The 19.2 MHz source comes first among exact matches in the complete list. Several slower rates tie. Under factor one the first two sources both yield 1,843,200 Hz after division. A later tied candidate must not displace the earlier one. The 48 MHz source is exact only under factor one.

## Comparison contract and tests

Bits 0 through 10 of a nonzero availability mask select nominal rates in ascending order, as listed in the [replay](../../platform_checks/infrared/replay.py). Supply a factor of 1 or 2, a zero-based source index in that same full list and an observed divisor in 1–53. These are simulation bounds. A compact runtime index would need translation using independently verified rate evidence.

| Result | Meaning |
| --- | --- |
| -1 | Outside input bounds |
| -2 | Inconsistent source or divisor, including a later tied candidate |
| 0 | Consistent but below the requested rate |
| 1 | Consistent and exactly equal by multiplication |

The first replay failed on the missing helper. An independent Python oracle exhausts divisors with rational arithmetic, then ranks integer scores in table order. For every nonempty subset and both factors, the [C matrix](../../platform_checks/infrared/matrix.c) checks all eleven source indices with their calculated divisors and again with wrong divisors. Each target ran 90,068 comparisons and ten malformed inputs. Linux x64 GCC with sanitizers and QEMU AArch64 user mode each rejected 12 temporary code mutations at the expected failure stages. Both restored programs passed and the restored ARM64 ELF hash matched. The standalone freestanding ARM64 COFF has one external definition and no undefined symbols. No WDK link, Windows execution or physical test occurred.

## Reproduction

Use the [pinned Linux environment](aggregate.md). Run `python3 -B -m platform_checks.infrared.replay` from a clean checkout. For private validation append `--private SAMPLES MERGED SOURCE` with the [trusted board inputs](gpi.md) and the following exact Git blob contents in SOURCE under the short names shown. The private replay verifies all eight inputs, cross-checks declarations and rejects eight changed source observations and eight altered properties per tree. Source matching is revision specific. The code and header are GPL version 2 sources, and the Makefiles declare GPL-2.0 or GPL-2.0-only. Only original checks, numeric facts and interface identifiers are included.

| File | MiCode revision 7db0abb | Git blob |
| --- | --- | --- |
| ir | [drivers/media/rc/ir-spi.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/rc/ir-spi.c#L44-L46) | `ee7831e1e81a30add5f5230fca3be259d06fc908` |
| spi | [drivers/spi/spi-msm-geni.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spi/spi-msm-geni.c#L184-L211) | `9478561a04575c6245033a4c3cb32bd12da6053e` |
| geni | [drivers/platform/msm/msm-geni-se.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/platform/msm/msm-geni-se.c#L1123-L1221) | `b5d5aa995cbe955d1c941abea630782706507d8b` |
| gcc | [drivers/clk/qcom/gcc-lahaina.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/clk/qcom/gcc-lahaina.c#L797-L854) | `d2a88a522b7403ec89d0c395ccdd8e900d926b78` |
| ids | [include/dt-bindings/clock/qcom,gcc-lahaina.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/dt-bindings/clock/qcom,gcc-lahaina.h#L96-L139) | `3d8c5c853afbead61aa95fc9dbdd34910c6f3bab` |
| rcmake | [drivers/media/rc/Makefile](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/rc/Makefile#L34) | `48d23433b3c0698b6b7e535f8f65af46b84042f6` |
| genimake | [drivers/platform/msm/Makefile](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/platform/msm/Makefile#L9) | `09c2048fe5c2a85e5b20214554b26c6e61896a24` |
| spimake | [drivers/spi/Makefile](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spi/Makefile#L84-L85) | `b30efcaad5268bf9594b80e988c71428c5469480` |

| Artifact | SHA-256 |
| --- | --- |
| infrared.c | `d277ca490528c238e088c47d618593903f21931aceab940adb27e1eee89e702c` |
| Linux ARM64 ELF | `29a82466ed1a39171d352aaf96b9f4716aca0f81dc5982a0d1fcd62df54fafa1` |
| Windows-target ARM64 COFF | `64419d41ed71dc7f412b07d9368d9ff591d2dd977c1d8ed199f1c1b7faf610f4` |
| Public stdout | `d08d1e5f6056a1482a5f6db2c665d1b075f7dccd62828614ed6fdf5260e2cd0c` |
| Private stdout | `97ef1279deb1a4cbded8ea1216c8d828c26a422df7b41ce23dc820d973a6e1e9` |

The Makefile rules establish conditional inclusion only. A native binding still needs a verified installed Windows SPI resource and controller contract, actual clock inventory, carrier encoding, duty and timing limits, and independent emitter validation. This experiment is separate from the 36-helper snapshot.
