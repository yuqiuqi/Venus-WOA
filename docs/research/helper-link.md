# Offline ARM64 helper integration

This diagnostic uses the helper set on 201e2c0843266f145de228ecf48709cb2c7c601f. Keep binary output private and temporary.

The unresolved symbols in docs/research/usb-irq.md now have an executable joint-link reproducer. Every object must match docs/research/helper-evidence.tsv after a fresh compile. llvm-nm must report only the two expected undefined names for usb_irq.obj and none for the other seven. The full eight-object LLD probe must fail with the exact expected diagnostic lines, exit 1 and no image. Unexpected success also blocks this characterization. No stub or protection change is acceptable.

As an independent comparison, seven objects excluding usb_irq link into a temporary ARM64 DLL with zero entry point. Check both the fixed PE layout and LLVM output, then repeat from scratch. This proves only that these objects can coexist under these linker options. The PE has no runtime test. It is unsigned and has no driver entry point. Never load it. Full integration still needs a licensed supported Windows toolchain and correctly initialized security runtime for the chosen user or kernel target. The one historical hosted Windows test failed. No WDK link has been attempted.

Use the trusted LF checkout and tool versions in docs/research/arm64-layout.md and docs/reverse-review.md. Use a clean environment without compiler or linker argument overrides. From the root run the commands in the [offline review skill](../../skills/venus-offline/SKILL.md). Any failure or unexpected output stops the experiment. Link profile is specific to Debian clang and LLD 19.1.7. A changed layout or diagnostic needs fresh review. The parser is for pinned outputs only.

## Skills and sources

- Local Skill Creator built-in SKILL.md SHA-256 6656e54755638e8efcf275a472b9672eaa8a9a1b9e59dc210e275b03b59e1e66. Reviewed its local quick_validate.py (ee6dba90f44d37171c5a6edb8095979c54919ff6822c1a907afca2e78c48738c) before isolated use with Python -IB and PyYAML 6.0.3. Only read local skill text. No redistribution of platform resources.
- [Superpowers](https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195/skills), MIT. Installed test-driven-development, requesting-code-review and verification-before-completion instruction texts matched this revision. Applied failing tests first, independent source review and fresh command evidence. No upstream code executed.
- [OpenAI security-best-practices](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills/.curated/security-best-practices), Apache 2.0. Reviewed its Python and Go scope and Go backend guidance as text. Applied explicit subprocess argument lists, bounded timeouts, private work directories and fail-closed input checks. Its web guidance cannot establish WDK safety.
- [GitHub catalog](https://github.com/github/awesome-copilot/blob/72b50b3a8e3730d0d4f715cb8202740894414f74/docs/README.skills.md), MIT. Checked for driver and end-to-end coverage. playwright-generate-test requires browser tooling, outside this offline CLI scope. No compatible WDK skill identified there or in the [Windows driver samples overview](https://github.com/microsoft/Windows-driver-samples/blob/bc620750290b6bd463a8168ade5e54255ab9cac7/README.md). No third-party samples, scripts, or binaries imported.
- The original repository-local skill covers driver evidence, security, QA and review. No installs, added permissions, remote dispatch, persistent settings or network operations by the skill. GitHub source inspection used read-only access separately.

## Reproduce the diagnostic

```sh
set -eu
python3 -B -m tools.link_check
python3 -B -m unittest discover -s tests -p check_link.py
python3 -B tests/mutate_link.py
python3 -B -m tools.reverse_review
python3 -B -m tools.evidence --replay
```

The first command returns zero when both the expected failure and the separate comparison reproduce. The full link remains **blocked** by __security_cookie and __security_check_cookie. The comparison has nine exports and SHA-256 `9e1720709323630624ea70958f470036c9538a4a407c4d21ae5a6199aead9716`. The object and experiment pins are in [the helper ledger](helper-evidence.tsv) and [the checker](../../tools/link_check.py).

A first version sorted diagnostic lines and could misattribute references between the two symbols. The regression moves a reference between blocks and requires rejection. Each symbol must have exactly two references to the USB function. A wrong final image digest must also fail. The eight tests passed before and after seven targeted mutant kills. The [Windows execution record](windows-replay.md) remains unchanged.
