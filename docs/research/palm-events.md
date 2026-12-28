# V04 and S06 | Palm status and grip filters

**The same near event can be skipped on one path and delivered on the
other.** The pinned touchscreen source keeps separate previous-event
history in its interrupt handler and sleep worker. If the last dispatched
interrupt record has prefix 53 02 18 (hex), the next interrupt record
is skipped. With clear history, two consecutive markers on that path
skip only the second marker. A following near event is dispatched.
An intervening worker batch has its own skip history. Both paths can
update the same palm value.

The status carries no contact identity in the fields used by this path.
It cannot decide which Windows contact to suppress. No independent grip
sensor, per-contact classification, transport binding or working palm
rejection follows. Keep the [SPI disagreements](finger.md) and [grip
identity blocker](sensor-location.md) open.

## Source and board trace

[MiCode Xiaomi_Kernel_OpenSource at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen)
is a source reference. The [replay](../../validation/palm/replay.py) pins
five Git blobs under drivers/input/touchscreen by basename. It checks
markers within both definitions, excluding the interrupt prototype.

* fts_spi/fts_lib/ftsHardware.h and fts_spi/fts_lib/ftsSoftware.h
  describe the event
  size, depth, status, user report and pocket identifiers. See the
  [detached FIFO contract](touch-fifo.md). In fts_spi/fts.c the
  [worker and interrupt loops](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4508-L4683)
  check their static three-byte history before testing the no-event byte.
  Skipping clears that history even when the skipped record is a stop.
* fts_spi/fts.h defines FTS_XIAOMI_TOUCHFEATURE. Dispatch indexes the
  upper nibble, then the [pocket branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4125-L4136)
  checks the entire status byte and a binary value.
* [xiaomi/xiaomi_touch.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/xiaomi/xiaomi_touch.c#L253-L287)
  compares with the stored value. A change sets a pending flag and requests
  notification. Repeats leave that flag alone. Reading via palm_sensor_show
  clears the flag. Missing platform data can prevent an update. Other
  source paths can also reset the value.
* All four [board inputs](finger.md) declare st,spi at
  /soc/spi@a8c000/fts@0. Each includes seven filter properties for dead,
  edge and corner zones. Each has four groups of eight cells with a common
  first cell per property and second cells 0 through 3. The concatenated
  values in sorted key order hash to
  0b055a492175ed886eadd28ccf6fc27b540ba306b0d2650991955ff4d2be27a4.
  These are declarations only. The source can change corner values.

fts.c and fts.h carry GPL version 2 notices and ST-specific wording.
xiaomi_touch.c declares the GPL module license. No separate redistribution
grant is assumed for the headers or board material. Only independently
authored logic, synthetic fixtures and observations are included.

## Separate pointer event path

The low nibble of pointer byte 1 has a distinct palm type (4) in
ftsSoftware.h. The [pointer handler](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3647-L3690)
groups finger, glove and palm under MT_TOOL_FINGER. A pocket status is
not a pointer event. It supplies neither the stable ID nor the position
needed for a [Windows contact frame](contact-frames.md). Do not infer
a lift, suppress a slot or expand the finger decoder from that status.

## Model boundary

[venus_palm_batch](../../validation/palm/palm.h) assumes one available
platform instance and serialized successful batches with known prior
state, no concurrent reads, resets, loss or other updates. Pass the
detached FIFO payload after dummy removal. The first record's low five
bits in byte 7 must agree with the byte length. Require 1 through 32
whole eight-byte records. Path 0 means interrupt and 1 means worker.

State masks are 1 for near, 2 for pending change, 4 for interrupt skip
and 8 for worker skip. A dispatchable 43 0A 00 means far and 43 0A 01
means near. A 53 02 18 prefix arms a single skip on the current path.
An initial byte of zero stops processing unless skipped. Other dispatched
prefixes fail this local subset. Skipped records, unused fields and
records beyond a stop are uninterpreted. No actual gesture handler runs.

Return -1 on rejection. Otherwise the low nibble holds the next state,
bits 4 through 9 count changes, bit 10 indicates a stop and bit 11
indicates at least one skip. Carry only the low nibble between successful
batches. On lost history require independent state evidence. A change
count does not measure notification delivery.

## Reproduce

```sh
python3 -B -m validation.palm.replay
python3 -B -m validation.palm.replay --private SAMPLES MERGED SOURCES
```

Use the existing board directories and the five named files directly in
SOURCES. The private run adds source and tree checks. Python 3.12.16
seed 154 generates 15,584 cases including all sequences of one through
four supported tokens over both paths and 16 states, byte sweeps, length
faults and longer random sequences. The oracle skips by advancing its
index and counts adjacent changes in the resulting sequence. It rejected
3,601 cases. Separate C checks exercise null, invalid state, invalid path,
SIZE_MAX and two single-event drains through the FIFO decoder.

The first compile failed on missing palm.h. The first mutation run stopped
on an extra filename argument. Removing that argument and tightening the
source anchors to exclude prototypes gave the following repeated results.
Linux x64 GCC 14.2.0 with undefined behavior, strict bounds and object-size
checks and LLVM 19.1.7 AArch64 under QEMU user 10.0.13 agreed. Both killed
all 13 mutants and passed after restoration. A temporary no-entry ARM64
PE exported the two helpers without imports. No Windows execution, WDK
build, hardware test or change to the [91-object snapshot](row-links.md).

SHA-256 in this environment

```text
7bbcfc1c9c5c7c2b3d58639e1513d7be0b7a542bbf21cf910a0c8df9f59d0808  palm.c
27aef0f028c9b2a95f5802e12352f753b136b3ea528587209f97ddad1263b391  palm.h
a57789153c7e50e6b8734b9d154610104f4356d7a8977e736667aa3bcb2d4b5a  replay.py
4cb9a11c49b6b74a4ab47cc8243f394064974d82598e78ee849eb92a1d8b677f  test_palm.c
3a6ea658ff4f870925f8fe16f127f34f630a38cc08851a7c4295c8202515d6ef  frames.inc
e4a7844138f10e72a8e41958e665328da748cd6e0305c0d5f469c2c1ecb7b170  ARM64 ELF
75d85b477b8c60fc78cf74e29c6c358e5dfad40b807fac495245d534fc63f171  palm.obj
3ba74b0910059e8569faa54d762a08706fd9e7493a3c548ff8505e1c3e19710a  fifo.obj
0b6f17f501422a7071e9e7f13a26862b3413b5430a8db270fbf80c8a2578d885  ARM64 PE
eea308bc51a53491f6d77412b11bc8457da34b001bd8b7a0f96360ffee851bf7  public stdout
b00cee23809192d365d9a563575341873c0d1ff24438536d36f3f61f437f9c62  private stdout
```
