# ARM64 layout object inspection

The [record checker](../../validation/inspect_record.py) ties the identifying symbol to the 92 bytes emitted by the [layout probe](abi.md). It consumes a single ordinary ARM64 COFF object on binary standard input, reads at most 1 MiB plus one byte and emits a JSON observation only on success. It never links or loads the object.

**Header origin remains unverified.** A matching symbol and matching bytes alone cannot show which declarations produced them. The caller must retain independent compiler, source, kit, include and build receipts. The checker cannot authenticate an object or certify it safe to execute.

## Scope

Microsoft's [PE and COFF specification](https://github.com/MicrosoftDocs/win32/blob/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583/desktop-src/Debug/pe-format.md), Git blob `9d81b6b3ee7a65f171981a698984be200b9fa37a`, defines the file header, section headers, characteristics, symbols, auxiliary entries and string table. [CC BY 4.0](https://github.com/MicrosoftDocs/win32/blob/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583/LICENSE). The narrower acceptance rules below are original project policy for trusted, fresh, data-only probes.

- Require machine 0xAA64, zero file characteristics, no optional header, 1–128 sections and 1–4096 symbol slots including auxiliary records. Reject out-of-range or overlapping nonempty section payloads, nonempty code or executable sections, relocations and line tables. Require a terminal string table with bounded referenced names.
- Require one .vabi section containing only the independently pinned layout bytes. Allow initialized read-only data with explicit COFF alignment from 4 to 8192 bytes. Require the selected external marker at offset zero in that section, with no other external in the section. Synthetic expects exactly three companion names. Installed expects none.
- This is a focused structural observation. It skips auxiliary record contents and does not interpret directives, unrelated symbol values or unrelated data. BigObj, link-time optimization, debug or alternate compiler layouts can fail these checks. Investigate rejected layouts independently before extending the profile.

## Reproduce

Run from the trusted [Linux environment](arm64-layout.md). The [tests](../../validation/check_record.py) rebuild the pinned Clang synthetic object in a private temporary directory and exercise the CLI with byte input. For a separate manual reproduction, use a fresh private working directory for the output and substitute its path below.

```sh
python3 -B -m unittest validation.check_record
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /Brepro /std:c11 /W4 /WX /c /clang:-ffreestanding validation/abi/synthetic.c /Fo"$WORK/synthetic.obj"
python3 -B -m validation.inspect_record --expect synthetic < "$WORK/synthetic.obj"
```

The checker itself uses the Python standard library. A future separately authorized installed-header compile would use the [installed recipe](abi.md#future-installed-check) and binary stdin with `--expect installed`. Use ordinary binary redirection from a trusted regular file, never a text conversion. That path has no actual Windows receipt.

## Failure review

1. A disposable copy changed the marker's one-based section from 5 to 4. LLVM still listed the symbol and extracted the right .vabi bytes. The new binding check rejected it. The existing whole-object hash also distinguishes this altered copy.
2. Substituting the installed marker initially passed despite three remaining synthetic external symbols. The regression now requires their rejection. Altering the symbol classes as well can imitate the expected inventory, so even that fixture must report UNVERIFIED for headers.
3. Putting new files inside the pinned ABI directory caused the portfolio command to reject input drift. Moving the inspector and its tests outside that directory restored the previous static JSON byte for byte without changing pins.

4. Independent review found that an image flag in the COFF file header went unchecked. Both the executable-image and DLL flag fixtures reproduced the issue. The checker now requires zero file characteristics for this narrow profile. Other compiler flag combinations need independent review.

Six tests cover all 966 proper prefixes of the synthetic object, each of 92 single-byte record changes, malformed fields, CLI status and independent LLVM observations. Seven disposable checker mutations each accepted their targeted bad object. The original rejected the same input before and after every mutation. Both runs reproduced the mutation log. No ARM execution is involved in this host-only inspection.

| Evidence | SHA-256 |
| --- | --- |
| Synthetic object | `86dae2bc7af50546878049853fce4cf0404d962be09b9993fae049ac97d1afb0` |
| Record | `2527b46559d23de3eb8c941aa5ba7d1e8780ef4c186b417edbf83c7d88cc1109` |
| Inspector | `3a88240bcca6576b114e4bd85367f1d771ee965a687b98b7a510cec5f2a72357` |
| Test source | `e2a6450123ca426c7f7954cbdba258ae45f8d1ae367d5c5f4a97b091f7827d58` |
| Test stdout | `31fd632879750e8cf029950b35d7e1deed846d3a3f901fc7960c0cdc15cc3474` |

The [native toolchain blocker](windows-replay.md) and [full link failure](portfolio.md) remain open. No WDK validation, Windows execution or physical acceptance follows from this check.
