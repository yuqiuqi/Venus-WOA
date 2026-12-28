# Boot dependency trace

The firmware owner starts with [diagnostic boundaries](../research/diagnostic-boot.md). A RAM payload alone cannot exclude earlier writes. Require recovery independent of the candidate and protection across stalls before any separately authorized physical work.

| Question | Evidence and unresolved input |
| --- | --- |
| Which loader and tables? | [Handoff research](../research/handoff-chain.md) shows different historical UFS executables. Obtain the exact build report, dispatch evidence and same-generation installed tables. |
| Which memory rule? | [Runtime map](../research/runtime-map.md) separates compiler macros, image alignment and ARM attributes. Require final descriptors and effective mappings. |
| Which controller owns DMA? | [UFS routing](../research/iort-routing.md) and [resource overlap](../research/storage-contract.md) require authoritative stream and ownership evidence. |
| Can a driver link? | [Link results](../research/helper-link.md) and [Windows replay](../research/windows-replay.md) separate helper objects from installed native tools and runtime. |

Carry uncertainty into the [handoff flow](../test-flows/README.md). Never infer one board's clocks or thermal settings from another.
