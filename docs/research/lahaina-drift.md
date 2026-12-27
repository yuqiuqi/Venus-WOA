# A07, N09 and audio | A model ID survives an I2C resource rollback

The [Lahaina reference](https://github.com/WOA-Project/windows_silicon_qcom_lahaina) moved four commits beyond the [original audit](../reference-inf-audit.csv). The final commit reports a clock resource voting problem. The author does not establish a Venus failure or fix. Treat the four I2C file identities together in future comparisons. Neither an unchanged ACPI ID nor a return to a previous resource identifies the complete package.

## Five source observations

The [checker](../../integration/drift.py) compares GitHub recursive tree metadata at the following commits. Short values below are Git blob prefixes for qci2c8350.inf, qci2c8350.sys, BSRC_I2CR.bin and qci2c8350.cat under Drivers/SOC/I2C. It prints all four full IDs for each observation. Only the selected final INF texts were opened for the private replay. SYS, CAT, DLL and resource observations use metadata alone.

| Bit | Revision | INF | SYS | Resource | Catalog |
| --- | --- | --- | --- | --- | --- |
| 0 | [Baseline](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/commit/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8) | da980f2b | 836c6b08 | 53d0ebee | 2270f45c |
| 1 | [Pass 1](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/commit/395096b33dd58958b3d01fa7c7aa0b01b3c77dc9) | a39a24fc | a11e7999 | 53d0ebee | e4d78fd2 |
| 2 | [Pass 2](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/commit/79e90d1a3836fe2477b51089e5c4f2743c7171a2) | a39a24fc | a11e7999 | 0fa8b05c | 8ee27d85 |
| 3 | [Graphics update](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/commit/f880b920328e50490b070b89284256c44f0d5dfb) | a39a24fc | a11e7999 | 0fa8b05c | 8ee27d85 |
| 4 | [I2C revert](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/commit/b15ff64d04a3b7ba3bc11d554f899c751ccf6435) | a39a24fc | a11e7999 | 53d0ebee | 19ca6473 |

Only four of the 32 combinations occur. The third tuple has mask 12 because bits 2 and 3 are both set. Ignoring the catalog would conflate pass 1 and the revert. A recorded tuple establishes provenance only. No catalog signature, file contents beyond selected text, clock behavior or installation eligibility were verified.

The [final INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/b15ff64d04a3b7ba3bc11d554f899c751ccf6435/Drivers/SOC/I2C/qci2c8350.inf#L41-L84) retains ACPI QCOM1A10 under the ARM64 decoration. Its two resource lists and PepBinary path name the same resource. This manual reading cannot resolve the [NFC status and speed discrepancy](nfc-resource.md) or [touch SPI versus I2C conflict](touch-panel.md). The selected SPI INF still names QCOM1A0E. Do not transplant resources or use this comparison to enable a controller.

## Audio dependency

The older [interface audit](audio-radio.md) remains pinned. In the final tree the [miniport](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/b15ff64d04a3b7ba3bc11d554f899c751ccf6435/Drivers/Audio/AudMiniport/qcaudminiport_Base8350.inf#L332-L345) declares a component under its AUCD child model. Following Microsoft's [AddComponent hardware ID rule](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/inf-addcomponent-directive) yields SWC\VEN_QCOM&DEV_APO_8350. That matches the [new AudioProcessingObject INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/b15ff64d04a3b7ba3bc11d554f899c751ccf6435/Extensions/Audio/APO/qcaudminiport_apo8350.inf#L10-L30). Its file list names ProxyAPO.dll. The old miniport-directory DLL path is absent and the new APO-directory DLL has a different blob ID. This is a software component dependency. It establishes no speaker, microphone or DSP operation.

The baseline and final trees have 159 and 160 INF paths respectively. Of the original paths, 108 have changed blob identities. Across all blob paths 333 changed, three appeared and one disappeared. The initial bulk comparison returned only 300 files. The full tree comparison avoids that limit. The private test verifies only 18 final INF texts, retaining the selected IDs for all 13 [original interface files](interface-sources.tsv) and checking five additional models. Fourteen declare version 1.0.4498.4500, three declare 1.0.3454.1100 and one declares 2.0.3905.8700. The historical 96 text matches cannot be carried forward as a new total.

## Reproduction and rights

Use Python 3.12.16 from a clean checkout. Only original checks, facts and synthetic inputs are distributed. [Upstream license](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/b15ff64d04a3b7ba3bc11d554f899c751ccf6435/LICENSE.md) blob 59fcd528c2156c01d71482eb1d5a0ca086d2fbc2 remains unchanged across these trees. The authors' MIT terms do not grant blanket vendor rights. Surface Duo firmware remains restricted. No driver payload, installation or redistribution is authorized here.

Run `python3 -B -m unittest integration.check_drift` for synthetic cases. For private replay use `python3 -B -m integration.drift FOLDER` with a trusted flat folder containing:

* Five unchanged recursive tree JSON responses named by full commit ID followed by .json from the public GitHub git/trees endpoint with recursive=1. The checker pins SHA-256 over sorted mode, blob or tree ID, size or dash and path records with tab separators and LF endings. Use the commit ID or its corresponding root tree ID from PINS in the endpoint. The checker requires the matching response identifier, a false truncation flag and the same pinned inventory digest for either form.
* Final-revision INF text files by basename for the 13 TSV paths and five BUS paths in the checker. Preserve the UTF-16LE BOM and line endings. Each file must match size and Git blob before parsing. The section walk is restricted to literal fields in these exact inputs. It cannot expand tokens, rank drivers or validate arbitrary INF files.

The initial tests stopped at the missing module and later at the missing tuple comparator. Review of 3bb98c96a704a7aaa02b22d2767f91543b462599 exposed a response identity assumption. Requests by commit echoed commit IDs, but the original replay rejected all five equivalent root tree identifiers. I obtained the separate root IDs from the [Git commit API](https://docs.github.com/en/rest/git/commits#get-a-commit) and repeated the [tree requests](https://docs.github.com/en/rest/git/trees#get-a-tree) by those IDs. The corrected replay produced identical output with both sets of five responses. A different identifier still fails.

Five tests now cover malformed metadata, ambiguous component references and all 32 synthetic tuples. They detected eight disposable mutations. Require successful exit and these SHA-256 values for stdout.

| Replay | SHA-256 |
| --- | --- |
| Tests | 438bc6d5658f9c5c90cf796201fe6d88a37bbd50e0ad27eefaa9d188054d3684 |
| Private | ea2b7e3ea935a1a147a7bbafcd0a96160f47cd7d14c29cd7b56709a6ee337cce |

No target executable is generated. WDK build, runtime enumeration, clock voting and physical gates remain open.
