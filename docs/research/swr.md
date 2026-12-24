# R02 | WCD938x SoundWire endpoint identity

**Keep MBHC and DMIC2 distinct even though they share a selector.** Joining by channel mask or by a port number alone loses information. The static tables provide candidate routes. They cannot establish how many microphones are wired or which input is selected.

## Source and board evidence

The [private comparison](../../tools/swr.py) follows the [sound card and slave phandles](../../tools/interfaces.py) in the pinned [Aloha Android tree](../../tools/ufs.py) and [three stock-derived Lahaina trees](../../tools/boot.py) with overlay 27. All four agree on these fields.

| Direction | Master ID | Slave reg as two hex cells | Codec rows | Master rows | Master ports |
|---|---:|---|---:|---:|---:|
| TX | 3 | 0000000d 01170223 | 13 | 12 | 3 |
| RX | 2 | 0000000d 01170224 | 8 | 9 | 6 |

The master ID, two-cell physical address, codec channel type and master channel type have different meanings. The addresses do not identify logical device numbers assigned during enumeration. The validator checks status on the codec, masters and selected slaves only. Four separately declared SoundWire microphone children remain disabled. Their status does not establish the wiring of any internal codec DMIC.

MiCode/Xiaomi_Kernel_OpenSource at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 provides the following GPL-2.0-only references. Only original tests and interface observations are included. See [rights policy](../../THIRD_PARTY.md).

1. The [bus reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/soc/soundwire.c#L165-L184) reads a 64-bit reg for available children. The [codec](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/wcd938x/wcd938x.c#L4257-L4279) distinguishes RX and TX phandles and [loads both properties](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/wcd938x/wcd938x.c#L4348-L4352).
2. The [codec reader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/wcd938x/wcd938x.c#L397-L415) groups five cells by port. They represent codec port, slave type, slave mask, rate and master type. The [master parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/soc/swr-mstr-ctrl.c#L2741-L2751) groups three cells for port, type and mask. The [master lookup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/soc/swr-mstr-ctrl.c#L790-L814) searches by type and subtracts one from the declared master port. Keep declared numbering during comparison. Our narrow profile requires complete rows, grouped ascending ports and unique type keys within each table. It permits reordering within a port. The rate cells are zero here. They provide no sample rate guarantee.
3. [Type definitions](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/dt-bindings/sound/audio-codec-port-types.h#L15-L52) distinguish MBHC (17) from DMIC2 (24). Both TX rows use codec port 2 and mask 4. Both name master type 40, SWRM_TX2_CH3, which resolves to master port 2 mask 4. Conversely ADC3 has slave mask 1 on codec port 1 and master mask 4 on master port 1. Requiring equal masks would reject that row. In RX, type 33 (PCM_OUT1) has no matching row in this codec map. That says nothing about other consumers.
4. The [TX index table](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/wcd938x/wcd938x.h#L31-L45) and [lookup](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/wcd938x/wcd938x.h#L90-L99) associate both types 17 and 24 with index 6 when the codec implementation is enabled. The [connection path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/wcd938x/wcd938x.c#L436-L456) can replace the declared type with the value stored at that index and override the rate. The [control path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/codecs/wcd938x/wcd938x.c#L2808-L2901) can change that value. No live selector value, rate, arbitration policy or simultaneous use is inferred.

## Reverse review

Use the [offline environment](../reverse-review.md#run) and optional [trusted inputs](ufs-storage.md) from the project root.

~~~sh
set -eu
python3 -B -m tools.reverse_review
python3 -B -m tools.swr
python3 -B -m tools.swr --private SAMPLES MERGED
~~~

The [C helper](../../tools/swr.c) takes one synthetic 32-byte record comprising a codec TX row followed by a master row, in big-endian cells. This local test format is neither a wire packet nor a Windows API. It returns a selector array index or −1. It checks the complete joined row by arithmetic. Python builds a dictionary from port groups and resolves the actual private tables separately. No private bytes feed the generated [test matrix](../../tests/swr_matrix.c).

The 3,500 rows include 13 valid keys, each single-bit inversion, all 13 × 12 pairings and two extreme records and a coherent out-of-range type 30. There are 3,485 distinct inputs and 3,474 rejections counting repetitions. Null and length cases run separately. Review exposed an oversized-length mutant that could scan past the fixture. The cell scan now has a fixed 32-byte bound independent of the length guard. Review also prompted a coherent type 30 rejection and an upper-bound mutant. Each of 14 disposable mutants failed as expected on Linux x64 GCC 14.2 with undefined behavior, strict bounds and object-size checks and QEMU 10.0.13 user-mode AArch64. Moving MBHC to index 5 rejects a valid row (exit 4). Ignoring a high byte admits a malformed cell (exit 3). Restored runs reproduced the guest digest. Each tree rejected 12 profile changes per direction, 96 total. The private logs matched twice and public output matched their synthetic portion. The existing reverse-review baseline was unchanged.

| SHA-256 subject | Digest |
|---|---|
| C source | a2f9ba71ad3bd052046c888a4cbaf11aae3e43b9bbfcb3f4efd11b5a27156e13 |
| Synthetic matrix | 547cf26a2bbc36da0be5acaa011683eadad51dc35d3078889b43addef9b2d919 |
| Linux ARM64 ELF | 4b4b3f77813af458735f2ce2b7e0365e62d49328041b327fab8b32954b37a25c |
| Windows ARM64 COFF | fa12624e068d4700e1244cef0f3c20c115237a2ad00222644741c255ab0aa761 |
| Public stdout | 27eef4af38ae03e48c24989bad8b49ba12c4a4be88d6160da976a9c7adc9e362 |
| Private stdout | ab1e0e1a5781985248fddafa6da3f64fc2f800a0e63a059e1b7fc7781afd808b |

Clang 19.1.7 emitted a freestanding 0xAA64 object with only venus_tx_index externally visible. The [WDK and native host gates](preview3.md) remain open. A future Windows capture binding needs verified installed controller resources, SoundWire enumeration and codec revision, signed ARM64 DSP and transport support, an authorized endpoint graph and channel selection policy, clock and power dependencies, microphone wiring and board calibration. No driver link, audio stream, electrical setting, physical test or ledger change follows from this comparison.
