# A07, A08 | Distinguishing shared serial engines

The infrared, haptic and touchscreen declarations each have a disabled alternate bus at the same base with the same register span (0x4000) and interrupt cells. Matching only an address and interrupt can therefore identify the wrong protocol. The following choices describe four pinned Android trees. They do not authorize a Windows binding.

| Base | Interrupt tuple | GPI provider base | Engine ID | Selected child | Disabled alias |
| --- | --- | --- | --- | --- | --- |
| 0x984000 | 0,602,4 | 0x900000 | 1 | SPI ir-spi at CS 0 (S08) | I2C |
| 0x998000 | 0,607,4 | 0x900000 | 6 | I2C AW8697 at 0x5a (S07) | SPI |
| 0xa8c000 | 0,356,4 | 0xa00000 | 3 | SPI st,spi at CS 0 (V04) | I2C |

## Independent interpretation

MiCode revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 [GPI source](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/dma/qcom/gpi.c#L3187) (GPL-2.0-only, Git blob 4d931b63c20ddabbc0136d41cbb3bb2ded6db189) defines [TX 0, RX 1 and five required arguments](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/dma/qcom/gpi.c#L132-L135) and [SPI 1 and I2C 3](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/dma/qcom/gpi.c#L295-L300). The [argument guard and field assignments](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/dma/qcom/gpi.c#L2839-L2874) use five arguments despite a diagnostic mentioning six. In these trees each specifier occupies six big-endian cells including its provider phandle. The last two arguments are exactly 64 and 0 in these selected profiles. Treat these as pinned observations only. The [infrared match](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/rc/ir-spi.c#L278) (GPL v2, blob ee7831e1e81a30add5f5230fca3be259d06fc908) establishes a compatible string only. No upstream source or binary data is distributed here.

The Python reader resolves provider identity and checks endpoint, status, aliases and TX/RX names. The original C helper checks only a 48-byte property against independently supplied metadata. It accepts matching disabled declarations as data too. It cannot decide ownership, establish active DMA use or translate these arguments to Windows resources.

## Reproduce

Run `python3 -B -m tools.gpi` on Linux x64 with Python 3.12.16, GCC 14.2.0, LLVM/Clang/LLD 19.1.7 and QEMU user 10.0.13. Add `--private SAMPLES MERGED` for authorized [venus-android.dtb](../../tools/ufs.py) and [m0.dtb through m2.dtb](../../tools/boot.py) from OS2.0.6.0.UKBCNXM overlay 27. The three merges share one overlay.

The independent Python packing oracle covers 5,562 synthetic cases including every single-bit change to 12 valid pairs, swapped records and invalid identities. C also checks null and wrong lengths on an offset buffer. Private replay adds 24 declarations and rejects seven tree alterations per tree. A review mutant accepting every engine from 1 through 6 survived the original 4,680 cases. Single-bit flips left the expected engine unchanged. Adding coherent pairs and metadata for 2, 4 and 5 reproduced the false acceptance and now forces exit 4 for that mutant. A second mutant rejecting only protocol 2 survived 4,716 cases. Every byte value, each higher single bit and both upper uint32 boundaries now appear in coherent metadata and frames for each of provider, engine and protocol. Both suites kill 16 of 16 disposable mutants on sanitized x64 and emulated Linux ARM64 and rerun restored code.

| SHA-256 | Value |
| --- | --- |
| C source | f92e752b5d6021e565e64ed3d340eb6d2a03e5d0ce062921c2d69be211bf8f25 |
| Synthetic corpus | b673ca9059282da57bd1c1bfc554a6f0e81ce9f1e27fc39ddba5dc65f67657b4 |
| Extended corpus | 6c5729312c89b6a7e5ddd17b737473753c590fb866ff414a82ef5e85770c3647 |
| Freestanding ARM64 COFF | 02a49bb9e2c6a29795d524c6d14b52dafa5d3891c2eb0f9e26f5c6f5f5cdcb1e |

Only venus_gpi_pair is externally visible. No WDK build, linking, Windows execution, transfers or physical tests. Require an authorized installed ACPI namespace, verified serial engine and pin ownership, interrupt routing, DMA translation and power dependencies. Optical safety limits, [haptic order and calibration](haptics.md) and the [touch transport disagreement](touch-panel.md) remain open. Keep the [ledger](../offline-ledger.tsv) unchanged.
