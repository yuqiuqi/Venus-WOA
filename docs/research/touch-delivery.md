# V04 | Hold contact state until report submission succeeds

[Delivery model](../../integration/delivery.c) for the [parallel packet encoder](touch-packets.md). This original C code runs on detached, already delimited synthetic frames. No callback is registered, no Windows function is called and no input is injected.

## Contract

Microsoft documents two policies in [VhfReadReportSubmit](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nf-vhf-vhfreadreportsubmit) (2024-02-22) and [EvtVhfReadyForNextReadReport](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nc-vhf-evt_vhf_ready_for_next_read_report) (2021-10-21). This experiment selects driver-managed buffering only. A ready callback permits one call. A further callback permits buffer reuse and another call. The default policy has different lifetime rules. The documented success result is STATUS_SUCCESS. Neither readiness nor successful submission proves that an application received a touch. The references supply interface facts only.

The [header](../../integration/delivery.h) defines a single-use, caller-owned object. Start from all zeroes with independently known idle contacts and continuous input. Only a trusted adapter could establish those prerequisites. Serialize all method calls, use disjoint input spans and never modify or deserialize the object. These are local simulation rules.

| Current phase | Event | Next phase | Effect |
| --- | --- | --- | --- |
| WAIT | Ready | READY | Permit one reservation |
| READY | Valid stage | CALL | Encode against a copy, reserve packet and increment serial |
| CALL | Ready | CALL_READY | Remember one permission without touching the buffer |
| CALL | Matching return, zero status | WAIT | Accept candidate, retain packet |
| CALL_READY | Matching return, zero status | READY | Accept candidate, allow the next reservation |
| Any | Gap or any other transition | STOP | End session, retain prior accepted state and buffer |

Only a successful stage represents a new simulated submission. Correlate its return with that same nonzero serial. The result argument uses raw 32-bit status bits. A nonzero value including 0x103, serial mismatch, serial exhaustion, missing permission or malformed frame ends this session. No automatic retry, release synthesis or reset. A caller must explicitly signal a known gap or timeout. The model cannot detect silent loss, a forged ready notification in WAIT, or reuse across sessions. No backlog is modeled. Supplying a frame without permission stops the model. The early callback ordering is a stress case, not an assertion about actual VHF scheduling.

Keep storage alive and immutable to external callers even on STOP. A real adapter would still need lifetime protection, callback synchronization, drain and teardown, status handling, a verified descriptor and a recovery contract for contacts the host may still consider down. Do not hold a lock across a future framework call on the strength of this model. [FIFO observations](touch-fifo.md) do not establish a frame boundary. SPI, ACPI and physical extent remain unresolved.

## Reproduction

Run `python3 -B -m integration.delivery` with the [pinned tools](arm64-layout.md). The first test compile stopped at the absent header. The [independent Python model](../../integration/delivery.py) tracks permission separately from an outstanding call. It enumerates all valid single-slot prefixes shorter than ten events in its alphabet and extends each by every action. R denotes ready, D/M/U enter, move and lift, S success, F failure, P pending, T previous serial, G gap and X malformed length, N future serial, I status 1, L null events and B SIZE_MAX. The [fixture](../../integration/test_delivery.c) checks 882 traces including 796 terminal outcomes, packet bytes, state transitions and selected contact fields. Separate cases cover null sessions, serial exhaustion and a failed two-contact lift with early readiness. These finite traces do not exercise real concurrency.

Review of 4ac4e5905c3c4536645032e82dd3e4967c00235d found that the original 630 traces missed a comparison accepting future serials. Changing the mismatch check from != to > survived on both targets (exit 0). RDN now stages serial 1 and rejects a successful return tagged 2. The same mutant exits 2 on both. Added cases also check the last valid serial and the following refusal to wrap. The encoder and delivery logic did not change.

GCC 14.2.0 Linux x64 with undefined, bounds-strict and object-size sanitizers and Clang 19.1.7 Linux AArch64 under QEMU user 10.0.13 each detected all 20 temporary mutations at expected exits and passed after restoration. The separate freestanding Windows ARM64 object defines venus_gap, venus_ready, venus_return and venus_stage. Undefined symbols are venus_touch_packet, __security_cookie and __security_check_cookie. No WDK link, kernel execution or hardware validation. No ledger change.

| Subject | SHA-256 |
| --- | --- |
| Source | ceb63d40b9fb88ca3f98543e59a565ddf84ea87263ecccc12d2cb8e72489af6f |
| Header | 2418fa8b0fa3ad55eedfff5977369848200aa64da59e9fb1b20992b8f3fc5218 |
| Generated traces | decec7140b16965e9f32dca31b0b76f5bb0351a754b5e897b664da9bb53b0cda |
| Linux AArch64 ELF | bf3f755d612bda2cf53d283f27c7e4b7e653758bd218c6b2fde34b5d984ad9df |
| ARM64 COFF | 5fadc07b805a0c079e4e9c5a7ce8b0f7b571102e784f3ce2c8f0dfbe6ccb8deb |
| Standard output | 7a20c42a3b632d346dc2771d5ef5ad55bc57b6a29b8049cd7fad9676a489d683 |
