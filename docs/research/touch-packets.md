# V04 | Parallel touch input and contact maximum

This [offline C encoder](../../integration/touch_packet.c) takes ordinary synthetic finger changes through the [logical frame client](contact-frames.md) and produces fixed-size bytes for a local parallel profile. No device or host receives them. No hardware descriptor is supplied.

## Independent requirements

* Microsoft's [packet modes](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/selecting-packet-reporting-modes-in-multitouch-devices) (2019-01-18, Parallel Mode and contact continuity) describe one packet per frame, identical contact collections and reporting a contact until lift.
* Microsoft's [touchscreen collection](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/touchscreen-required-hid-top-level-collections) (2022-02-03, contact and report usages, X and Y, Tip, Contact Count Maximum) requires stable contact IDs, tip, coordinates, report ID and count. A feature report supplies the maximum. Over-limit reports can cost the whole frame. A released contact counts and retains its last position. Physical range and units must be accurate.
* [Pinned Xiaomi interface evidence](contact-frames.md#source-evidence) and [axis and slot audit](finger.md) constrain the upstream decoder. The [reviewed frame baseline](https://github.com/yuqiuqi/Venus-WOA/tree/8ddc8901643226bb96fd0d9b547a22d0b9ed83a8) includes the stricter local transition assumptions and source rights. All new source and tests are original. The Microsoft references supply requirements only.

## Local byte contract

The report numbers, byte offsets, ordering, padding and synthetic capacity are project choices. They are neither observed Venus bytes nor a Windows-mandated encoding. No physical extent is inferred from pixel counts.

| Offset | Input, 62 bytes |
| --- | --- |
| 0 | Report ID 1 |
| 1 through 60 | Ten identical six-byte records, populated in ascending ID order, then zero fill |
| 61 | Number of populated records, 1 through 10, including lifts |

Each record contains a tip bit in bit 0 of a zero-extended byte (Digitizers 0x42), one ID byte (0x51), then single intended-touch X and Y as little-endian unsigned 16-bit values (Generic Desktop 0x30 and 0x31). Logical limits are 1439 and 3199. Contact count (Digitizers 0x54) distinguishes unused records from a lift of ID 0 at the origin. The separate two-byte maximum feature is report ID 2 followed by 10 (Digitizers 0x55). No scan time or centroid.

Use the [API](../../integration/touch_packet.h) with a known idle zero state, disjoint buffers and exactly one complete, continuous synthetic batch per call. It rejects invalid transitions, oversize or malformed frames and wrong output lengths without modifying state or output. Resynchronize independently after any error or gap. This model has no transport or acknowledgement. Successful serialization advances local state immediately. A future driver must handle delivery failures before using this state for another report.

## Replay

Run `python3 -B -m integration.packets` in the pinned [Linux x64 environment](arm64-layout.md). The first test compile stopped at the absent header. The [oracle](../../integration/packets.py) uses the prior Python dictionary model and independent struct packing. The [C test](../../integration/test_packets.c) exercises the full decoder, transition and encoder chain. It compares 5,005 cases including 4,310 expected rejections, state preservation, every packet byte and surrounding sentinels. Additional checks cover nulls, lengths 0 through 64 and SIZE_MAX, maximum feature bytes, and two contacts across three packets. When ID 0 lifts, ID 9 remains second in that packet and becomes first in the next.

Review of 9f22e446db6e8169cf130552c1a2fddc5c7d2e34 exposed a zero-filled guard around the maximum feature. Appending a zero at index 2 inside a larger disposable test allocation survived on both architectures (exit 0). The test now initializes all 64 bytes to 0xa5 and checks the full unused tail. The same mutation now exits 4 on both architectures. No encoder change was required.

Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Linux AArch64 Clang 19.1.7 under QEMU user 10.0.13 each caught all 18 temporary mutations at expected test exits and passed after restoration. The freestanding Windows ARM64 object defines venus_touch_max and venus_touch_packet. It still requires venus_contact_frame, __security_cookie and __security_check_cookie. This integration client is outside the historical provider inventory.

| Subject | SHA-256 |
| --- | --- |
| C source | e6e096f9b77719f7608288a192d0206fe90f392181dd5a8958d57012d2847f11 |
| Header | 21308e322149b2bae89eca328ce3759b93e38881cc975586a05af66ad7e2323b |
| Generated cases | 4c3c22fe49b2b702eec151909c54e23135e8ace773ad1ef666f352e3f0726b71 |
| Linux AArch64 ELF | 92275dde706ee4d280fab44593063261f238499635795b18c824a0b1263193f2 |
| ARM64 COFF | 854707068753b3a83cbd131fd5be7f4751081cc446327c92b79adcd1107e85cc |
| Standard output | f694e83374e090dd4e7b862af0ee9f9125af8810f7c257ec92863538b88193c1 |

Still required are verified active touch dimensions and orientation, actual simultaneous capacity and continuity, FIFO framing and recovery, SPI and ACPI routing, a matching descriptor checked with the Windows HID parser, WDK build and separate runtime and board validation. No ledger gate changes.
