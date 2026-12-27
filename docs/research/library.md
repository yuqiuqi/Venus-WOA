# Windows ARM64 offline helper library

The [builder](../../integration/library.py) creates one private static library from the [reviewed input revision](https://github.com/yuqiuqi/Venus-WOA/tree/d3dcb3e559cefbac7a3da6d9426f923ea071afb5). The 71 [existing helpers](expanded.md) and five integration components compile together with one set of forced declarations. The build found 83 external function definitions and six indexed read-only constants across 76 objects. The resulting venus.lib is 77,120 bytes. Archiving leaves external dependencies unresolved. No PE, WDK driver, installed service or device functionality was produced.

## What changed

| Row | Additional source and test evidence | Direct references outside the object |
| --- | --- | --- |
| V04 | [contact_frame](contact-frames.md) | venus_finger and the security cookie pair |
| V04 | [touch_packet](touch-packets.md) | venus_contact_frame and the pair |
| V04 | [delivery](touch-delivery.md) | venus_touch_packet and the pair |
| V04 | [fifo](touch-fifo.md) | None |
| P01 | [drain](drain.md) | venus_battery_shape |

The report preserves the [68 ledger rows](../offline-ledger.tsv), extending helper associations and recomputing dependency order. The archive is a fixed snapshot. It does not discover future integration clients. A12, E01–E05, N03, N05, P03–P05, R04, S06, V05 and V09 have no C helpers in this snapshot. A helper association establishes no runtime coverage. P04 remains optional.

The only unresolved names across the combined set are __security_cookie and __security_check_cookie. Six objects reference both directly, namely contact_frame, delivery, haptic, history, touch_packet and usb_irq. Their dependency paths affect P01, P06, S07, U01 through U03 and V04. Keep both protections intact. A supported initialized runtime and a real WDK build remain necessary. No link was attempted in this experiment.

## Verification

Use the trusted Linux x64 [toolchain](arm64-layout.md), Python 3.12.16 and Debian LLVM 19.1.7 with llvm-lib supplied by llvm-ar. Use LF endings and a clean checkout containing this checker. The inputs are original project material under the [project license](../../LICENSE) and [rights boundaries](../../THIRD_PARTY.md). No toolchain, upstream source or compiled output is bundled.

```sh
set -eu
python3 -B -m unittest integration.check_library > library.tests
python3 -B -m integration.library > library.json
sha256sum library.tests library.json
```

The command builds in a fresh temporary directory and retains only stdout if redirected. The archive is removed when the command ends. The JSON records the input revision, archive digest, each object's source and COFF digests, symbol requirements, frame observations and the 68-row mapping. Require zero exit and the exact output digests.

* The checker verifies a combined input digest before compilation. It stages only the pinned headers and named C sources. The [frame study](frames.md) supplies the unwind and frame checks. Clang uses the freestanding flags with /Oy-, unwind tables, forced declarations and missing-prototype diagnostics. LLVM found 20 stack-referencing function spans and 18 functions with calls. The checked x29 patterns apply to those callers only. This static check cannot establish runtime unwinding.
* The first isolated probe used an absolute source name that CL mode did not accept. Staging relative source paths fixed the invocation. Using arbitrary object filenames also failed the historical listing-header check. Each object is now inspected as helper.obj before renaming. The initial unit test stopped at the missing module.
* The first combined compile failed the definition check on camera.obj. Inspecting the listings found two read-only constants each in camera, camp and nfc. The new check pins their exact names, owning object and R classification separately from T functions. It rejects other external definitions. No external symbol was hidden. The library index must contain exactly the expected name-to-member mappings as shown by llvm-nm.
* The library is built with llvm-lib /machine:arm64 /WX. The input order compensates for this version's reverse insertion. The checker pins the whole archive, checks the ordered member list and independently reads each member via llvm-ar for byte comparison. Two private builds reproduced the archive. The [tests](../../integration/check_library.py) cover reordered and malformed members, boundaries, stale output, index changes, symbol types and missing dependency. Five disposable checker mutations were caught. A passing result applies to these pinned inputs and tools only.

| Subject | SHA-256 |
| --- | --- |
| Input data | f98d22aef7d2773041cec15e5313aeed6b6554033ddc4a891c7f6689279048c4 |
| Private archive | 54191eb6da047382353811f8ad059b8a285332f8235d97ad74e7b58275dac229 |
| library.tests stdout | 3fdda7dbb0ed44a2d21c6e93e2a767dd3394e7dcbe26b53507395abb64efb1b7 |
| library.json with final LF | 026636dc71cb1a806778f043b86dc6b74c4b810de1794441315041b2d064aaa1 |

The standalone Linux x64 and QEMU AArch64 fixture tests linked above exercise the source logic. Neither executes this Windows-target archive. Native WDK compilation, linkage, Windows runtime, board identity, recovery and physical tests remain separate gates.
