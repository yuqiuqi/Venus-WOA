# V04 | Check the entire touch drain before staging its first report

A single [FIFO observation](touch-fifo.md) can contain several updates for one contact. A single [logical frame](contact-frames.md) in our model cannot. Treating the two as interchangeable loses information. The new [queue](../../integration/queue.h) connects the detached FIFO, finger, frame, parallel packet and [delivery](touch-delivery.md) checks while keeping frame boundaries external.

## What the board source establishes

MiCode Xiaomi_Kernel_OpenSource revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69, fts_spi/fts.c blob 7c663641656452300a3d153f7a502536c3038754, GPL v2 notice. The ordinary [enter and motion path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3629-L3747) and [leave path and motion alias](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3769-L3890) can call input_sync inside individual handlers. The [outer dispatch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4658-L4683) also calls input_sync. Special history can skip an event, a marker can end dispatch and handlers can exit early. Counting those calls cannot establish controller scan boundaries or actual Windows reports. The code and fixtures here are original. No kernel source is included.

## Simulation contract

Supply only independently delimited complete synthetic frames and trusted continuous observations from idle. Bit i of cuts closes a frame after zero-based event i. For example, enter, move and lift of slot zero require three separate frames (mask 7) under the local rule. Mask 4 groups all three together and fails. No automatic splitting, filtering, timing inference or mode selection.

1. Start with one zeroed, caller-owned queue. Serialize calls. Enqueue only when no submission is outstanding and all preceding frames have been staged and returned successfully. The highest set bit implies a total length which the FIFO count and receive spans must independently match.
2. Preflight all frames on private contact state, including enough serial numbers for every submission. End offsets fit 256 bytes, hence the 16-bit entries. The queue owns the copied events. Success changes neither accepted contacts nor the delivery packet. Failure ends the session even if only the final event was invalid.
3. Use venus_ready on the embedded delivery object when simulating readiness. Call venus_next once per ready credit with a queued frame. Only after success use its packet and serial per the delivery contract. Simulate the result with venus_return. An early ready callback does not authorize a new submission before that return. The cursor counts staged frames. The delivery phase tracks the outstanding call.
4. On any gap call venus_gap. On any error stop and preserve packet lifetime through teardown. Never retry a partial drain. Earlier accepted reports cannot be undone if a later submission fails. No new session without independently established idle and continuity.

This deliberately bounded model cannot verify boundary authenticity, detect same-length replay, buffer concurrent drains or establish a safe live recovery sequence. Actual SPI identity and resources, framing, physical scale, HID descriptor, VHF integration, synchronization and device acceptance remain open. No Windows API call, input injection, phone interaction or ledger promotion.

## Reproduce

Run `python3 -B -m integration.queue` using the [pinned environment](arm64-layout.md). Test-first compilation stopped at the missing header. The independent fixture checks all 512 partitions of ten distinct enters by expecting a growing prefix of IDs and coordinates at each cut. It changes source buffers after enqueue. A separate 32-event same-slot sequence expects the last motion coordinates on lift. Faults cover every invalid-marker position in that sequence, conflicting counts and boundaries, duplicate slots, queue replacement, missing readiness, early readiness, submission failure and serial exhaustion.

The initial mutant ignoring a failed FIFO decode survived on x64. Empty scratch storage happened to fail the next check. The retained exit-21 case first accepts an enter and a move in separate drains, then supplies an inconsistent count without a tail. The old move in scratch would still be legal. The baseline stops at the FIFO error. This mutant now exits 21 on both targets.

Review of 635606bec2712ca9b499f98cddeb46ac6932e513 identified an untested lifetime window. Clearing packet byte zero on successful enqueue survived on both targets (exit 0). The fixture now saves all 62 bytes after successful return, enqueues while waiting and compares the entire packet before signaling readiness. The same mutation exits 22 on both. The implementation did not change.

Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Linux AArch64 Clang 19.1.7 under QEMU user 10.0.13 detected all 16 final mutations at expected exits and passed after restoration. The separate ARM64 Windows COFF defines venus_enqueue and venus_next. It requires venus_contact_frame, venus_fifo, venus_gap, venus_stage and the two security cookie symbols. No WDK link or Windows execution.

| Subject | SHA-256 |
| --- | --- |
| queue.c | 1ca6f39f120257c975630731845bac5bcc17de3efd92608b76906613265df655 |
| test_queue.c | a552b1214098beca75613cf7d71d0acc17ab66ce71b5a143486d214cca93ad86 |
| Linux AArch64 ELF | 1e2b47f33eccf3d5992d8093f3b25b7918320893a6f89bac9d4e8a8c6b676fc6 |
| ARM64 COFF | ba081f6882100827ae1104a4bcbf5c1ceedf299a9c16e89a829025c854605a8a |
| Standard output | 1cba9325f20221d261588bd6b1953f131ce8134d1035aa17cc564c9775074204 |
