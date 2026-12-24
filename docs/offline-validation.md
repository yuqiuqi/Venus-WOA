# How to read the 68-row offline ledger

The [ledger](offline-ledger.tsv) records the strongest relevant static observation or a blocking discrepancy for each [acceptance criterion](hardware-acceptance.csv). Each entry points to a report relative to docs and names the missing evidence. The historical feasibility indexes remain unchanged. These classifications describe evidence quality and do not measure functionality.

| Static classification | Rows | Interpretation |
|---|---:|---|
| BASELINE | 19 | Requirement or historical context only for this capability |
| REFERENCE | 15 | Related reference device, interface or identifier without an established feature path |
| PARTIAL | 23 | Board description or source path supports a specific part of the feature |
| CONFLICT | 11 | A relevant declaration differs, a status method blocks visibility or a binding assumption is contradicted |

Shared dependencies can block multiple rows. A conflict is a review priority, not a diagnosis of broken hardware. For example, a timer discrepancy affects both A02 and A10. Generic camera slots provide partial evidence for C01–C04 without assigning a specific module.

Every row independently records native ARM64 candidate compilation (NOT_BUILT), target device simulation or virtual coverage (NOT_MODELED), Windows execution (NOT_RUN) and physical acceptance (NOT_TESTED). Unit tests exercise verification code only. None of the six static audits supplies a Windows driver, board model or hardware result.

## Public checkout check

From a Linux checkout with Python 3.12 run

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.ledger
~~~

The default check validates the two pinned tables, unique ordered IDs, capabilities, per-stage labels, report file presence and nonempty blockers and next steps. It reports receipt_comparison as NOT_RUN. It does not parse report prose, revalidate source claims or rerun private analyses. Snapshot hashes normalize CRLF to LF. Changing a reviewed table requires an explicit evidence review and a new digest. Never update a digest just to silence a failed check.

## Optional verification with authorized private material

Use trusted private folders outside the checkout. Follow the individual input and tool requirements in the [UFS](research/ufs-storage.md), [boot](research/boot-trace.md), [CPU](research/cpu-platform.md), [USB](research/usb-roles.md), [touch](research/touch-panel.md) and [audio and radio](research/audio-radio.md) reports. Use a fresh empty output directory for each reproduction. The following example assumes the current shell variables identify those private folders. Only ordinary files in an isolated research workspace are supported.

~~~sh
set -eu
: "${SAMPLES:?}" "${SOURCES:?}" "${TABLES:?}" "${INF_DIR:?}" "${OUT:?}"
mkdir "$OUT"
python3 -B -m tools.ufs "$SAMPLES" > "$OUT/ufs.json"
python3 -B -m tools.boot "$SAMPLES" "$SOURCES" > "$OUT/boot.json"
python3 -B -m tools.cpu "$SAMPLES" "$TABLES" "$SOURCES" > "$OUT/cpu.json"
python3 -B -m tools.usb "$SAMPLES" > "$OUT/usb.json"
python3 -B -m tools.touch "$SAMPLES" > "$OUT/touch.json"
python3 -B -m tools.interfaces "$SAMPLES" "$INF_DIR" > "$OUT/interfaces.json"
python3 -B -m tools.ledger --receipts "$OUT"
~~~

The last command compares the six JSON files byte-for-byte by SHA-256 against [recorded digests](../tools/ledger.py), then checks their evidence tiers. It fails on any missing or changed required output. Matching hashes alone cannot prove when or where they were generated. Review differences in inputs, code or tools before accepting a new snapshot. Keep receipts and inputs private. No workflows, external uploads or physical operations are needed.

## Open release gates

There is no authorized Windows build-specific binding inventory, reproducible candidate driver build, board-faithful runtime model or installed Venus namespace in this evidence set. No Windows release, including 24H2, is validated. The highest-priority blockers are the boot storage and DMA contract, interrupt topology and safe power ownership. The ledger records the remaining independent subsystem requirements. Physical work is outside the present scope.
