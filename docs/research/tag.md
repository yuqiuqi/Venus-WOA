# P01 and P10 | Battery identity across a status request

**A previous status request can become stale even if the same battery returns.** Starting at tag 17, removal followed by insertion gives observations 0 and 18 in this profile. Comparing a request for 17 against the final reading returns 1. A request for 18 returns 0, which establishes only numerical consistency at the end of the trace. Neither permits comparing a reading from before removal with one after it.

## Evidence and limits

Microsoft's [tag query](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_query_tag_callback.md#L100-L104) requires an increment on insertion and an invalid tag with STATUS_NO_SUCH_DEVICE when absent or uncertain. [Status](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_query_status_callback.md#L61-L96) and [registration](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_set_status_notify_callback.md#L61-L96) use the previously obtained tag. Documentation is [CC BY 4.0](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/LICENSE). The [notification study](notify.md) pins the Windows metadata for the zero invalid tag and header terms. The code and fixtures are original.

The [C helper](../../platform_checks/tag/tag.c) checks detached evidence. A caller must supply a complete, ordered interval from one uninterrupted source starting with a known present battery and nonzero initial tag. Supply the requested tag and a readable aligned array of one to four event and query-result pairs, with length in uint32_t words. These are local test codes. The input contains only the tag output of a query, without its NTSTATUS.

| Event | Required observation |
| --- | --- |
| 0, repeat | Unchanged tag if present, zero if absent |
| 1, removal | Previously present, then zero |
| 2, insertion | Previously absent, then the previous nonzero tag plus one |
| 3, uncertain | Zero, final pair only |

Return −1 on malformed or inconsistent evidence, including an insertion that would wrap the counter. Return 3 for terminal uncertainty, 2 for final absence, 1 for a different requested tag including zero while present, and 0 for a current match. The bounded length, alternating edges, refusal of wrap and terminal uncertainty are conservative test choices. A new trusted baseline is required after a gap. There is no history storage, tag allocation, request completion or synchronization. A guessed tag and a legitimately obtained equal tag cannot be distinguished.

The [Venus event sources](battery-events.md) do not establish an uninterrupted presence history. A charging event cannot stand in for insertion. Binding still requires verified presence evidence, generation ownership, removal synchronization, stale registration handling, and authorized Windows and physical validation. No charge control is implemented.

## Repeat the failure tests

Run `python3 -B -m platform_checks.tag.replay` on the [pinned Linux setup](arm64-layout.md). The independent Python oracle enumerates event strings, filters their alternating edges and counts prefix insertions. It perturbs individual words and adds boundary cases. The [C matrix](../../platform_checks/tag/matrix.c) checks the 4,673 generated vectors plus null and SIZE_MAX.

The initial replay stopped on missing tag.c. The first host mutation run accepted deletion of the odd-length check. A lone repeat had a zero in the unused array slot, which already failed the present-tag comparison. A lone removal makes that padding look valid and exposes the missing length guard. The next surviving mutant allowed insertion while present. The retained case starts at 1 and supplies an insertion with tag 2, isolating the missing transition guard from arithmetic. Both changed programs now return the expected failure code 1.

GCC 14.2.0 on Linux x64 with undefined behavior, strict bounds and object-size checks and Clang 19.1.7 under QEMU AArch64 user mode 10.0.13 each killed 14 of 14 mutants. Restoration reproduced the guest ELF. Two runs reproduced stdout. The freestanding ARM64 object has one external definition and no undefined symbols. No WDK link, Windows execution, firmware or battery operation occurred.

| Subject | SHA-256 |
| --- | --- |
| tag.c | f93bce2645d2a394f5caf72c61348615f5626c10a6c9eb1cb9bee1ecc526f109 |
| Vector text | 20bb54c3f58c54167089e3ce338c603c82c4a642807e299a99484583bad9e4a7 |
| Linux ARM64 ELF | ba5e30b201500463ce54782e64e696edd24d944ce474449fae15876f3cdad932 |
| Windows-target COFF | b9c39a4654adda78379193dad6031352c16cebf2209169ad1d1c15922390b9e6 |
| Replay stdout | 062aaca66564836cf22ac82af72217b959983fbd86427de1e53e8717a957e5a3 |
