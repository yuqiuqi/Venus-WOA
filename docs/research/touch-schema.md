# V04 | Does the declared touch layout match the packet encoder?

The [test-only C fixture](../../integration/test_synthetic_hid.c) and [offline reader](../../integration/hid_schema.py) reproduce the exact input matrix from the [parallel packet audit](touch-packets.md). The 647-byte descriptor describes 62-byte input and two-byte maximum feature reports. **The fictional 10 × 20 cm surface is deliberately larger than the phone. Never register this fixture.** The [physical scale conflict](touch-fifo.md#physical-scale-remains-unresolved) remains unresolved. A production descriptor requires measured active dimensions and validated orientation and bounds.

## Independent requirements

* [USB-IF HID 1.11](https://www.usb.org/sites/default/files/hid1_11.pdf) sections 6.2.2 and 6.2.2.7 cover short items, global state, units and Push/Pop. [Usage Tables 1.5](https://usb.org/sites/default/files/hut1_5.pdf) chapter 16, especially 16.2, places a Pointer physical collection within Finger for its axes. The first draft put the axes directly inside Finger. Adding the ten nested collections increased the descriptor from 597 to 647 bytes without changing a packet.
* [Microsoft touchscreen requirements](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/touchscreen-required-hid-top-level-collections) describe the Digitizers Touch Screen application, contact and report usages, and mandatory accurate physical ranges. [Parallel reporting](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/selecting-packet-reporting-modes-in-multitouch-devices) describes repeated contact collections. [VHF_CONFIG](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/ns-vhf-_vhf_config) requires the descriptor buffer and length. No VHF calls, HID registration or input injection occur.
* [MiCode source and limitations](contact-frames.md#source-evidence) and the [SPI and bounds audit](finger.md) constrain the prior decoder. Only independently authored code and synthetic data are included. The specifications provide interface facts. No upstream sample code, vendor descriptor or payload is included.

## How the test works

One application contains ten Finger logical collections. Each uses one tip bit, seven constant bits, an eight-bit ID and two 16-bit axes. Global Push and Pop isolate the axes on Generic Desktop from the digitizer fields. X and Y have logical maxima 1439 and 3199, physical minima zero, SI linear centimetres and exponent zero. The packet ends with an eight-bit count including lifts. Report ID 1 contributes the first byte. Report ID 2 carries the eight-bit maximum value 10.

Clang builds the C fixture for Linux x64, Linux ARM64 and Windows ARM64. LLVM extracts each read-only section. The Python reader checks the collection hierarchy, usage pages, item flags, limits, scale, report IDs and widths before checking the section hash. It handles only this fixture's unsigned short item subset and a bounded fault corpus. It is neither a general HID parser nor a Windows acceptance test. The semantic check alone does not enforce canonical bytes. For example, a redundant global assignment could leave all fields unchanged.

The reader supplies input widths and limits to a bit packer. Positions and changes come from the prior Python contact model. Its report order is fixed by the checked field sequence. The resulting 5005-case matrix matches the prior independently packed SHA-256. The existing C test checks packet contents, preservation on failure and the maximum feature. A real adapter still needs a verified descriptor, feature request handling, synchronized teardown, a validated transport and [independent frame boundaries](touch-queue.md).

## Replay

Run `python3 -B -m integration.hid_schema > schema.log` from the trusted checkout on Linux x64 with Python 3.12.16, GCC 14.2.0, Clang and LLVM 19.1.7, LLD and qemu-aarch64 10.0.13. The first run stopped at the missing fixture. After the nesting correction the semantic reader rejected every proper prefix (647), every single-bit flip (5176), five suffixes and eight recompiled Windows ARM64 fixture mutants before any hash comparison on those faults. The packet suite killed eight further encoder mutants on both sanitized Linux x64 and QEMU Linux ARM64. No survivors. Temporary copies were restored and the guest digest repeated.

| Input or result | SHA-256 |
| --- | --- |
| integration/test_synthetic_hid.c | bf105f767cbb3e0471915176541b5400835cdb865a6b0361b8a0a70dabddca77 |
| integration/hid_schema.py | 0d54094d872c4efd6aaa9393f628f249bb57ee2cbc52aed221f7ac1efc63fc9c |
| Descriptor section on all three targets | e69e85b8eb05d255527b88875dea781e8735a1a968b5443d50eb999a90176c9e |
| Packet test matrix | 4c3c22fe49b2b702eec151909c54e23135e8ace773ad1ef666f352e3f0726b71 |
| Packet Linux ARM64 ELF | 92275dde706ee4d280fab44593063261f238499635795b18c824a0b1263193f2 |
| Packet Windows ARM64 freestanding COFF | 854707068753b3a83cbd131fd5be7f4751081cc446327c92b79adcd1107e85cc |
| schema.log | bfdb25e3504ed5aba7fe47c77388e0b84710a2678e87ec6b6508e29d1f0c21b1 |

Initial regression at 7ce0c8c failed the tools.current source inventory because tests/*.c belongs to a pinned earlier suite. Moving the fixture alongside the other integration tests restored the original inventory without changing a pin. The 24 checks across audits.check_suite, integration.check_platforms and tests/check_current.py passed on replay. The changed log names the relocated fixture.

The packet object still requires venus_contact_frame and the two security cookie symbols. No WDK link, Windows execution, SM8350 emulation or physical validation.
