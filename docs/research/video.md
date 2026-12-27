# V08 and V01 | Video resources inside GPU0

The four device trees agree with the reference GPU0 video range and interrupt number. **Keep codec binding and panel reset blocked.** The panel reset numbers differ and the two GPIO namespaces lack a verified translation.

| Resource | Shared reference DSDT | Android reference and three merged trees |
| --- | --- | --- |
| Video window | Memory32Fixed at 0x0AA00000, length 0x00100000 | Same base and length at /soc/qcom,vidc@aa00000 |
| Video interrupt | Level, active high, exclusive GSI 206 | GICv3 SPI 174, flags 4. The standard SPI offset gives 174 + 32 = 206. |
| Panel reset | GIO0 line 38, exclusive I/O with pull-up | Linked K2 command panel, TLMM line 24, flags 0 |

The [checker](../../contracts/video/replay.py) reuses the [GPU0 HID and dependency checks](platform-profile.md) and [touch-to-panel link](touch-panel.md). In the QCOM1A36 scope the resource method returns ABUF. The disassembly shows 17 selected descriptors and 17 RESOURCE labels in the RESI method's AINF package. Positions 15–17 in one-based order pair Memory32Fixed, Interrupt and GpioIo with VIDEO_REGS, VIDC_INTERRUPT and DSI_PANEL_RESET by position. This pairing is a static inference. It does not establish how a driver consumes RESI. The corresponding 58 bytes at offset 46921 of the pinned table, including the end tag, match a separate field encoder.

The DT check requires both msm-vidc and lahaina-vidc compatible strings in order, local okay status and the root interrupt-parent phandle resolving to the three-cell GICv3 node. The linked panel reset provider resolves to the TLMM node. See the [GPIO domain limits](gpio-domain.md). No reset value is selected. Installed resource order, board pin identity, clocks, DMA ownership, firmware and the signed Windows media stack remain necessary. No codec, profile, rate or resolution capability follows from the match.

## Replay

Use the [Linux x64 setup](arm64-layout.md), [private sample preparation](platform-profile.md) and iASL 20250404. The [input policy](../../THIRD_PARTY.md), [resource layout references](nfc-resource.md) and [interrupt evidence](usb-irq.md) apply. All private files are checked against the existing pins. No firmware or vendor payload is included. No AML methods are evaluated.

Run `python3 -B -m contracts.video.replay` for generated fixtures only. Append `--private SAMPLES MERGED` for one JSON line before the synthetic output. The private comparison rejects six disassembly changes and seven changes per tree, including altered labels, a changed window, competing interrupt declarations and a reset number changed to mimic the reference ACPI pin.

The C helper accepts a complete 58-byte suffix in the observed layout and four numeric inputs for the DT base, size, ordinary SPI index and GPIO line. A non-null caller buffer must cover the supplied length. It checks all fixed bytes and requires nonempty 32-bit ranges with representable final bytes, SPI indices 0–987, GSIs 32–1019 and a 16-bit line number. It returns -1 for rejected inputs. Bits 0, 1 and 2 compare the window, interrupt and numeric line independently. No bit establishes electrical equivalence or usability. This local profile excludes extended SPI ranges. The helper is exercised on synthetic inputs only.

Before implementation the replay module was missing. The completed test covers 448 generated boundary combinations, 16 field mismatch combinations, a change at every byte, lengths 0 through 59 and extreme arguments. All 13 temporary mutants returned the expected failures on sanitized Linux x64 and QEMU AArch64 user mode. Restored originals passed. The freestanding Windows-target ARM64 object has one external definition and no undefined symbols. WDK linking, Windows runtime and hardware testing remain pending. The [26-helper snapshot](suite.md) is unchanged.

| Input or output | SHA-256 |
| --- | --- |
| video.c | 2f0ffe34131dfa0236f182a8ad9d042f5f80cfa81af964b567e3c131f6041ec4 |
| matrix.c | 6b12fdfa30f7556e7dba90fe2d4d13b9aea5ce9245388333aac95b29d631deb3 |
| replay.py | 77aab16b5f136db5dc87c0a384b44346ec9e7209ee51ed95d68582813034710f |
| Public stdout | 93ee212d6cc1fb85245aaa905212f2b907e5a09d46f063936de97f4efdaa44f4 |
| Private stdout | 19cf37668cc2a9b5158fcaba192d7b0c438a1b9cb0a71614160b24fbdff6a7e8 |
| Linux ARM64 ELF | 2bd190af8b8d30c1553670a209d9066a6ff9da6339c57d8d86be41493adeb52b |
| ARM64 COFF | fe46772536e9c503d84b05eaf93891341141e228e3c2006fdf8d9f1473da0d3c |
