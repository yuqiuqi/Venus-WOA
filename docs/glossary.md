# Evidence glossary

QA maintains these distinctions for [the ledger](offline-ledger.tsv).

* **Feasibility index** is a historical estimate in the acceptance CSV. Never convert it into progress, probability or acceptance.
* **Static** means the cited revision declares a property. A raw DSDT can differ from installed AML after fixups.
* **Cross-compiled** identifies a target format. COFF objects, a linked PE test and a signed Windows driver have different requirements.
* **Modeled** names the simulated interface and inputs. Linux ARM64 user mode does not model a Snapdragon controller.
* **NOT_RUN** records absent execution. A diagnostic process can exit successfully while reproducing an expected failure.
* **NOT_TESTED** is the physical state of every row. P04 is optional. P05 reverse charging remains required.

RSDP selects the XSDT in the restricted [handoff profile](research/handoff-chain.md). Its FADT identifies the DSDT. IORT describes routing. Matching hashes cannot prove device ownership.
