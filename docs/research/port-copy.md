# U03 / U04 | A second connector bank can repeat the first notification value

In the reference DSDT, a bank-one event updates the second bank but the CFSA
notification still takes its argument from bank zero. For example, if ECC0
was 3 and the new bank-one BORI is 7, the detached projection gives CCX1
equal to 7 and a CFSA argument of 3. A listener cannot reconstruct the changed
bank from that argument alone. This need not be a defect. Physical connector
count, event producer and intended accessory policy are unknown.

## Independent inputs and scope

* [Aloha table identity and separate UCSI path](ucsi-layout.md). Project-Aloha/mu_aloha_platforms
  b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e,
  Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/ACPI/DSDT.aml,
  SHA-256 e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266.
  Shared with Haydn. The normalized iASL 20250404 disassembly contains
  UPAN only at its definition. External dispatch and installed AML are unverified.
  See [dependencies](usb-roles.md) and [ACPI field and Notify semantics](https://uefi.org/specs/ACPI/6.5/19_ASL_Reference.html).
* UCSI (USBC000) at 0x808A0000 spans 48 bytes. UCS0 (QCOM1AA4)
  at 0x808A0040 spans 32. Both SystemMemory regions named USBC sit
  on one 4 KiB page with a 16-byte gap. The [Aloha map](display-reservation.md)
  (blob f0bb1bb2d8d0ff242dd605fff705030f09474a8b) declares 64 KiB of
  USB HLOS Shared from 0x808A0000 with Reserv and UNCACHED_UNBUFFERED_XN.
* In contrast, none of 52 literal descriptors in the [Silicium Venus map](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Platforms/Xiaomi/venusPkg/Library/MemoryMapLib/MemoryMapLib.c)
  (blob ee626b81deaa659cecdc8f919554cea594e5fccb) intersects
  [0x808A0000, 0x808A0060). This says nothing about dynamic reservations.
  Require the final matching UEFI map, ACPI resources and ownership/cache
  contract before native binding. Never treat an omitted range as available.
  These are separate source profiles. Upstream licenses and notices remain
  with their respective owners. Use the maps and AML as private references
  only, with no redistribution grant presumed. All new code is original.

## Detached comparison

[API](../../validation/ports/ports.h) inputs are the prior internal PORT buffer
(32 bytes), synthetic PBUF after argument assignment (16), final UCS0 USBC
copy (32) and numeric UCS0 and CFSA arguments. Assume a single completed
PMGK.UPAN to UCS0.USBR sequence with ordinary little-endian field copies,
no intervening changes and stable readable data. Both methods are
NotSerialized and USBW can independently change EUPD. No ordering, delivery,
atomicity, validity or freshness check is possible from these values.

Null pointers, inexact sizes and BPID outside 0 or 1 return -1 by local
policy. Invalid selectors can still affect EINF in AML. For accepted shapes
the result combines these mismatch bits.

| Bit value | Compared expectation |
|---:|---|
| 1 | INFO at 0 equals 2 |
| 2 | UPDT at 1 retains prior EUPD bits and sets bit BPID |
| 4, 8 | Seven bytes starting at 2 and 17 respectively |
| 16 | UCS0 argument equals 0xA0 |
| 32 | CFSA argument equals projected ECC0 via CCS2, even for BPID 1 |

The selected group takes BORI and BMUX from offsets 1 and 2 and BVID
and BSID from offsets 4 through 7. The other group retains the corresponding
PORT fields. Both reserved bytes at 4 and 19 in USBC become zero. BSSD
is only eight bits at offset 8 while ESV and SVS span 64 bits each. The
comparison deliberately leaves both SVS ranges unchecked pending a verified
conversion and payload contract. Event byte 3 and bytes 8 through 15 are
ignored. A zero mask cannot authorize a role, charge, mux or audio action.

## Replay from repository root

```sh
python3 -B -m validation.ports.replay
python3 -B -m validation.ports.replay --private SAMPLES ALOHA SILICIUM
```

The second command independently checks source pins and structural markers.
Supply venus-dsdt.aml, PlatformMemoryMapLib.c and MemoryMapLib.c respectively
in those directories. No AML execution. The public oracle uses packed fields
independently of the C byte loop. Both derive from one table, without a
second board observation. The initial test build failed on missing ports.h.
After implementation Python 3.12.16 seed 149 generated 3,072 cases spanning
both banks, all selectors and update masks, random data, single-bit changes
and all mismatch combinations. The C runner adds null and length negatives
and checks both notification choices over all 65,536 bank-one byte pairs.
GCC 14.2.0 with undefined behavior, strict bounds and object size checks
on Linux x64 and LLVM 19.1.7 Linux ARM64 under QEMU user 10.0.13 matched.
Each killed 14 of 14 disposable mutants and passed after restoration.

SHA-256 receipts in this environment

```text
87a322c7120c3a4e1f372decb53f5b5eeed5c3e3e5233a4d913d4bf95e6a1b4b  ports.c
ddbe96e130c589c0fe1f2ca13e299538cad1ffb87252054aeff92effe9f33e14  ports.h
cba2af3b595c104f2fe1fec7f90b608276aa0ee6fd7bab01bce888d54bf94e7c  replay.py
abac83f121193a8cba9cab26ea9dfa37abbdc112a94bc4d43774e28c2c147067  test_ports.c
a7145bb339d79e62670eb40bc31118eaa7626ae077a6d8ef227bd8d7711c6689  frames.inc
2ff14e71bfb68f2f2ab7ff145748624c480b83fc54683deeaf067c171b1a4ab6  ARM64 ELF
b908128607ffe0e314f8ca392c273a7d957ee8fedc892a9d0d39656103ee8a56  ARM64 COFF
197a5405b6f90690dc5108d38a7fd8a3296d591686a09d52df3b5acce3c97895  public stdout
cd451e1b5a1f074d742b74b480df3d753a8dc0a965f1654337cd84d9ca90c6e5  private stdout
```

Freestanding Windows ARM64 COFF defines only venus_port_diff externally
and has no undefined symbols. No WDK link, Windows execution, Snapdragon
model, USB interaction or physical acceptance.
