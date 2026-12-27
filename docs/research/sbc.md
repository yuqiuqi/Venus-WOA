# R04 | A passive check for Bluetooth playback evidence

[Xiaomi's global Mi 11 specifications](https://www.mi.com/global/product/mi-11/specs/) advertise Bluetooth 5.2 and AAC, LDAC and LHDC. That list cannot establish a Windows codec choice. [Microsoft's Classic audio documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/bluetooth/bluetooth-classic-audio) identifies SBC as the A2DP baseline and lists SBC and AAC from Windows 11 21H2. Its 24H2 aptX Adaptive lossless entry has a hardware qualification. None of these OS entries demonstrates Venus support. A headset microphone uses HFP in this model. A unified Windows endpoint cannot identify the active profile.

Keep [N02](h4.md) blocked on the zero-status BTH0, wake discrepancy and controller initialization. The [board evidence](audio-radio.md) cannot establish a negotiated session. Before crediting R04, require a resolved transport and separately authorized evidence identifying the exact board, OS build, drivers, peer capabilities, selected profile and codec configuration, with playback and profile switching verified separately. No pairing or capture here.

## What an observation can rule out

Use `venus_sbc` only with the four codec-specific bytes from a selected SBC configuration and a separately supplied frame bitpool from the same configuration epoch. The caller must establish that association and identify SBC independently. The helper returns the expected byte count for comparison with a complete frame or -1 for inconsistent inputs. No stream bytes, CRC, packet assembly, audio processing or capability negotiation. A singleton capability can look identical. A positive result says nothing about other values in the configured interval or endpoint conformance.

[Bluetooth SIG A2DP 1.4.1](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/a2dp_v1-4-1_1752513648/A2DP_v1.4.1/out/en/index-en.html) section 4.3.2 supplies the selection fields, interval and rate ceilings. Appendix B.5 bounds the pool by mode and subbands. B.9 accounts for padding before comparing the frame's rate to the ceiling. For example, hex 11 15 02 50 means 48 kHz joint stereo, 16 blocks, eight subbands, loudness, pool 2 through 80. Pool 78 predicts 169 bytes at 507000 bits/s. Pool 79 still fits that interval but would need 513000 bits/s, exceeding 512000.

These are factual references to publisher-controlled material. The original checks are under the repository license. No upstream code, media, specification assets, patent rights or qualification claims are supplied.

## Reproduce

Run `python3 -B -m integration.sbc` from the root with Python 3.12.16, GCC 14.2, Clang/LLD and LLVM tools 19.1.7 and QEMU linux-user 10.0.13. Test-first compilation initially lacked sbc.h. The C tests independently check two Table 4.7 examples and pointer and length failures. Python computes whole-frame bit counts and rational durations for 256 selections times 249 pools, sweeps each selection octet independently and adds eight interval and rate cases. The same 64264 generated rows run on sanitized Linux x64 and freestanding Linux ARM64 under QEMU.

An initial rounding mutant changing +7 to +6 survived. All possible bit totals are multiples of four, so both yield identical integer quotients. Changing to +3 exposes half-byte cases. The mono ceiling mutant uses 323000 because 321000 would not reach the next attainable rate above 320000. All 14 final mutations failed as expected on both targets. The harness restores sources and repeats the baseline.

SHA-256 receipts

- sbc.c `1f714c551e42ba8ad9b6b243a5076eec069356489400dcf4f363def8e650f2ac`
- Generated rows `26dcb5f7cf5ec45a25fe41127445d1042ac769997f89ed2f55594534533c5514`
- ARM64 test ELF `647a0f0df62e9518c28b1cc0aff74c5b94f3009ba83e3f6394565707eea2eca8`
- Freestanding ARM64 COFF `4ce221d018ef2a035363a83ed77953114608054ab9641c876bbdf3460db4f10b` exports one external definition and has no undefined symbols.

No WDK build, driver link, Windows execution, Bluetooth model or physical acceptance.
