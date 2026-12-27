# Find and verify helper dependencies by requirement

Start with an ID from the [68-row ledger](../offline-ledger.tsv). The new [command](../../integration/requirements.py) finds the C helpers associated with that ID, adds providers of required symbols and lists external runtime dependencies separately. It also links selected later studies without changing historical classifications. Use a trusted Linux x64 checkout with original line endings, Python 3.12.16 and no compiler argument overrides.

```sh
python3 -B -m integration.requirements --summary
python3 -B -m integration.requirements --id C07 --summary
python3 -B -m integration.requirements --id U03 --compile --summary
```

The first two commands only read local files. For compilation use the [LLVM 19.1.7 environment](arm64-layout.md). Objects stay in a temporary directory. The command never invokes a linker, executes target code or accesses devices. The output is an engineering inventory. It cannot select, install or qualify a Windows driver.

## Interpreting the result

For C07 the direct helper checks capture limits. Its object references venus_codec_screen, so a C07-only build must also include the codec provider associated with V08. Four rows need a provider beyond their direct lists.

| Requirement | Direct caller | Additional provider |
| --- | --- | --- |
| A11 buttons | first | polarity |
| C07 video capture | capture | codec |
| U04 USB-C audio | pair | gpio |
| V01 display | pair | gpio |

There are 68 helper objects with 71 external text definitions and, independently, 68 requirements. The counts happen to coincide. There is no one-to-one mapping. Four rows (U01, U02, U03 and S07) reference objects requiring both security cookie symbols. These stay external in the report. Keep the [link failure](portfolio.md) and [unwind limitations](unwind.md) open until a supported Windows driver build supplies the proper runtime and passes its own checks.

Fifteen rows have an empty build order. These are A12, P03–P05, V05, V09, N03, N05, R04, S06 and E01–E05. Some have separate static evidence. Only P04 is optional. For example the [sensor study](sensor-models.md) addresses S06 identifier evidence without a C provider. No helper directly qualifies 55 W charging or reverse charging.

- The default JSON records the full snapshot. With `--id`, it contains one row, the objects in its build order and related file hashes. Object feature IDs retain their cross-row associations. The whole snapshot is checked before selecting an ID.
- `helpers` are direct references. `order` adds dependencies before each caller, once per selection. `runtime_symbols` lists required external names. `studies` are additional report stems under docs/research. The baseline Report field remains relative to docs. Other file paths start at the repository root.
- `helper_check` is NOT_RUN by default. With `--compile`, NO_HELPERS means nothing was compiled for this selection. VERIFIED_COFF requires every selected original object digest, ARM64 machine bytes, external text definition list and undefined symbol list to match. In a whole-inventory run it applies only to the selected objects. Consult each row's order for coverage.
- Read `test_entry` with its linked report for commands, assumptions, licensing and source provenance. Entry hashes cover the named files only. No test suite, linked image, WDK build, modeled hardware, Windows execution or physical validation is inferred from the inventory. Link and helper execution are NOT_RUN here. The driver states are inherited unchanged.

## Evidence and failure replay

The [reviewed inputs](https://github.com/yuqiuqi/Venus-WOA/tree/e0bc5cd16408cd36d342bf2126cddfb88fd2701e) provide the original 65-object [signature index](signatures.md), [battery shape](battery-shape.md), [camera bus](camp.md) and [DMA instance](gpii.md) experiments. The [additional header](../../integration/requirements.h) belongs to this check and extends the earlier declarations. The checker forces that header into every compile. The reviewed symbol edges are checked against actual LLVM output. No external runtime definitions are supplied. The existing project license, notice and third-party policy are hashed. The inventory contains original research only.

The seal covers the unfiltered snapshot before build results, including C source hashes, helper pins, the normalized acceptance and ledger hashes and 183 additional file hashes. It assumes a trusted checker. It does not authenticate the checkout. The commands below reproduce the published stdout hashes. Require successful exit before using results.

```sh
python3 -B -m unittest integration.check_requirements > tests.log
python3 -B -m integration.requirements > inventory.json
python3 -B -m integration.requirements --compile > full.json
python3 -B -m integration.requirements --id C07 --compile > camera.json
python3 -B -m integration.requirements --id P04 --compile > empty.json
python3 -B -m integration.requirements --id U03 --compile --summary > usb.txt
sha256sum tests.log inventory.json full.json camera.json empty.json usb.txt
```

The initial suite failed on the missing module. Removing the duplicate definition guard survived the first synthetic graph because the replacement also lost a required symbol. Moving the duplicate into an unrelated provider isolated that fault. All seven final mutants were caught by named assertions and the original bytes restored. Nine tests cover graph failures, scope, seal drift, empty selection and compiler failure propagation. An invalid C08 selection returned 2 with empty stdout. The initial empty seal stopped the unpinned inventory. The final full run verified all 68 COFF objects.

| Subject | SHA-256 |
| --- | --- |
| Snapshot seal | cd99a4b41110718a4a2cc248789c37f58b733d4b92fbcd5d93f5f98adbda4868 |
| tests.log | 310139baf67fcf9f7afc3163ada31ae5d344594268710bb33f0f08a1c88e5ea2 |
| inventory.json | 7d952e5f6f02643e0d66c1af5b7704b43c80f48cc699f2ba12970542deabdf5d |
| full.json | 05fd668d5d0290403c3b4da5661093b2a6ef20d92123923b69d3a7b0c15f24ed |
| camera.json | 5392d7edcd7fd5db84ab34be9bc9b56eade3a3265a409b18637e351b2476632f |
| empty.json | cbe7edd931826f79a0749b13f16d9d6100da927654e3278a10d17a6338dbaeea |
| usb.txt | 3750032c83856c68d783abd2b393941cee658e21b0c87ba58be8f73e29eb9be7 |
