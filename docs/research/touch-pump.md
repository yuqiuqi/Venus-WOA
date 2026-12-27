# V04 | Schedule one synthetic touch report when both inputs are ready

The [scheduler](../../validation/vhf/pump.c) joins a complete preflighted FIFO drain and one driver-managed readiness credit in either order. Calling the underlying queue's next operation too early would end the session. This layer waits until both prerequisites exist. It prepares a transfer record only. It never calls VHF, registers a descriptor or injects input.

## Evidence

- [Microsoft's VHF guide](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/hid/virtual-hid-framework--vhf-.md) (blob 6d1b6656717ca26c6821a4c23254fdc341da8418, documentation CC BY 4.0, paraphrased) describes tracking a prior ready callback and waiting for another before a further submission. The [submission](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nf-vhf-vhfreadreportsubmit) and [ready](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/vhf/nc-vhf-evt_vhf_ready_for_next_read_report) contracts distinguish this from default buffering. The model retains the stricter [delivery policy](touch-delivery.md) including waiting for the result even with early readiness.
- [vhf.h](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/vhf.h#L201-L209), blob 0a30950998540e2913a94385253ca590d776f04d, declares a transfer packet pointer and NTSTATUS result. See [packet metadata and WDK terms](touch-feature.md). The [synthetic descriptor](touch-schema.md) motivates the **local** ID-inclusive 62 bytes with reportId 1. Neither the model nor static member offsets establish the correct packet representation for an installed VHF stack.
- The [queue audit](touch-queue.md) traces MiCode 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 fts_spi/fts.c blob 7c663641656452300a3d153f7a502536c3038754 (GPL v2 notice). It leaves scan boundaries external. The [ACPI presence and supply conflicts](touch-presence.md), SPI transport, coordinate scale and orientation remain unresolved. No upstream code or kit headers are included.

## Independent search for a working touch binding

The [Mu-Silicium status page](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Status.md#xiaomi-mi-11) (blob 65094db8b504831fdb4a5bc2bd2aa36ff1339965) lists Venus as inactive. Its Windows table marks display positive and touch negative. These are upstream claims only. The [DSC](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Platforms/Xiaomi/venusPkg/venus.dsc) (b5d25f131bd556a6fbdb9accb91b05e19440a376) names M2011K2G. The [FDF](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Platforms/Xiaomi/venusPkg/venus.fdf) (d1ed98d0aee35853767ca408761cc72ca31fdbd8) and DSC reference venus/AcpiTables.inf. Both files mark BSD-2-Clause-Patent.

To repeat the manual metadata check follow the [submodule pointer](https://api.github.com/repos/Project-Silicium/Mu-Silicium/contents/Silicium-ACPI?ref=afbb34fc538b63ded6b767e644f800c55313e854) to [the pinned tree](https://api.github.com/repos/Project-Silicium/Silicium-ACPI/git/trees/5c65aab91a82952b5556adc38733096f120ac35e?recursive=1). Under Platforms/Xiaomi/venus the [INF](https://github.com/Project-Silicium/Silicium-ACPI/blob/5c65aab91a82952b5556adc38733096f120ac35e/Platforms/Xiaomi/venus/AcpiTables.inf) (466aa50ec48f3de3c3a4c11a47aa5d6a12862e09) lists DSDT.aml. The tree gives exactly the Aloha blob e7c630f0f708d5905a49ab98d46fd7ce0f438fc0. This supplies no independent fix for TSC5. No build selection, installed namespace or regional hardware equivalence is inferred. Status and ACPI material are reference-only with no redistribution assumed.

## Local contract

Start a [session](../../validation/vhf/pump.h) at a fixed address, zeroed, with independently established idle and continuous observations. Serialize calls, use stable disjoint spans per the queue contract and never mutate, copy, import or reuse state. Only these four operations may change it.

| Operation | Observed event |
|---|---|
| venus_pump_load | One complete detached drain with externally supplied frame-end mask. No overlapping drains, queued backlog from another drain or outstanding submission allowed. |
| venus_pump_ready | One callback credit, possibly before data or during an outstanding call. Never supply a duplicate. |
| venus_pump_result | Return of the simulated call with its captured nonzero serial and raw 32-bit status. Only exact zero commits. |
| venus_pump_gap | Timeout, interrupted stream or other ambiguity ends the session. |

A return of **1** reserves exactly one simulated call. Capture queue.d.serial and read transfer only on that return. It points into owned queue storage. Zero means wait, even if a previous record is still visible. A result call can itself return 1, committing the old report and reserving another with a new serial before it returns. For example, load two frames, observe ready, then early ready, then success for serial 1. The returns are 0, 1, 0, 1 and the last record now describes serial 2. Never reread the old serial from this record.

Any -1 ends the session. Preserve storage through independent teardown even on error. No automatic retry, synthetic lift or contact recovery. Earlier committed reports may still be down. This model cannot detect a silently dropped callback, a reused session's matching serial, lost observations, or races. No locks, thread model or [lifecycle](touch-lifecycle.md) enforcement are supplied. Validate lifetime and callbacks separately.

## Reproduction and failure review

Run `python3 -B -m validation.vhf.pump` from the trusted root with Python 3.12.16, GCC 14.2.0, LLVM/LLD 19.1.7 and QEMU user 10.0.13. The harness pins its fourteen dependency files by a SHA-256 manifest in replay order. The Linux binaries link the existing FIFO, decoder, frame, encoder, delivery and queue logic. The oracle uses separate credit, pending, busy and commit counters and checks transfer identity and bytes.

- All 46,656 six-event words over ready, single-frame load, success, nonzero result, wrong serial and gap ran on sanitized Linux x64 and QEMU ARM64. This finite domain includes terminal suffixes. It excludes concurrent execution.
- Separate 32-frame drains exercise early readiness, final lift with last coordinates, failure at each position and attempted replay. A malformed final event prevents the first reservation.
- Initial syntax checking failed before pump.h existed. The first test (SHA-256 93c66a314685ddb4d5f842ec0ff4b3700ba60322cffdd10c1ef86510e081d9c7) missed the result mutant that retained only the low 16 bits. Status 0xc0000001 still yielded nonzero. The revised drain test alternates that value with 0x80000000, which would become success after truncation. Both architectures now reject that mutant at exit 7. Review of 0658ca18303949dacdbbbe7940ab02d33ef990b2 identified a second gap. Dropping late readiness with frames still queued survived the single-frame traces and early-ready drains. Added a two-frame load, ready, success, ready, success case expecting 0, 1, 0, 1, 0 and serials 1 and 2. This kills the new mutant at exit 11. Review of eba963975a9214060f721eae9c3cba770c5e0a26 found that committing a failed final lift preserved the same coordinates and escaped detection. The test now checks accepted tip, reported mask, position, terminal state and transfer both immediately after the failed return and after attempted replay. The failed-lift mutant now exits 7. All 14 mutants were killed with expected codes and clean replay after restoration.

SHA-256 in this environment

```text
c1691312be95895ca22cbbb830d7e8d03216171aed365b33c1786fc400506f08  pump.c
e8edfd7edbd55deb157659d99197824166712fda898d4c44ab01432370532434  pump.h
3d39a8bbf6e22d32ff4af05da90756519a4e1b300dd55ed26b9bc18e86625600  pump.py
29bae1a708e637b282b4b8fd4c5f25d92b9483a99143ef6add900c000087eafa  test_pump.c
83841f5147a4fcf542d2f11b8c77e6e44d0b5224b10e767c3985fceafd481113  dependency manifest
de5435c91450646274200783cfb9d05d1e079c6fbf20f8b5e69c616d11244650  replay stdout
d7aab783af66ce7be2c708dab3cd0976ff990e7fcb51b78055211efdb3c14c56  Linux ARM64 test ELF
52c654491f8ba2a76bf4355d33b061e222c1d017c5aa92ddaaa998f764fd36e6  ARM64 model COFF
```

The freestanding Windows-target object uses VENUS_PUMP_MODEL and exposes four functions. It still requires five queue and delivery symbols plus __security_cookie and __security_check_cookie. Keep protections intact. The alternative header path without that define requires separately authorized ARM64 WDK compilation against ntddk.h and vhf.h. That path, WDK linking, Windows execution and hardware acceptance are all pending.
