# Executable case inventory

The test owner maintains this selected set. OFFLINE_CASE marks a runnable assertion without claiming execution. Physical acceptance remains NOT_TESTED. Use Python 3.12 at the repository root. For example run `python3 -B -m unittest discover -s tests -p test_ufs.py -v` and verify the named methods appear. Use each linked filename as the discovery pattern. Consult the [ledger](../offline-ledger.tsv) for gates and [test plans](../test-plans/README.md) for broader obligations.

| ID | Test file | Symbol | Scope | Expected observation |
| --- | --- | --- | --- | --- |
| A01 | [test_boot.py](../../tests/test_boot.py) | Boot.test_initializer | OFFLINE_CASE | Reject incomplete and duplicate STOR declarations. |
| A01 | [test_boot.py](../../tests/test_boot.py) | Boot.test_paths | OFFLINE_CASE | Reject directory, link and parent traversal fixtures. |
| A04 | [test_boot.py](../../tests/test_boot.py) | Boot.test_routes | OFFLINE_CASE | Reject missing or aliased stream tuples. |
| A04 | [test_storage.py](../../tests/test_storage.py) | Storage.test_intervals | OFFLINE_CASE | Distinguish adjacency from one byte of overlap. |
| A04 | [test_storage.py](../../tests/test_storage.py) | Storage.test_masks | OFFLINE_CASE | Compare a masked stream without assigning ownership. |
| A04 | [test_ufs.py](../../tests/test_ufs.py) | Audit.test_damaged_mapping_array | OFFLINE_CASE | Reject an IORT count exceeding the node. |
| A04 | [test_ufs.py](../../tests/test_ufs.py) | Audit.test_status_marker_is_insufficient | OFFLINE_CASE | Reject an empty status method. |
| A10 | [test_timer_contract.py](../../tests/test_timer_contract.py) | TimerContract.test_checksum_and_limits | OFFLINE_CASE | Reject corrected-checksum PPI 32 at byte 48. |
| A10 | [test_timer_contract.py](../../tests/test_timer_contract.py) | TimerContract.test_generated_tables_against_byte_oracle | OFFLINE_CASE | Compare generated tables to an independent byte oracle. |
| U02 | [test_usb.py](../../tests/test_usb.py) | Routing.test_mixed | OFFLINE_CASE | Reject malformed mixed interrupt tuples. |
| U03 | [test_usb.py](../../tests/test_usb.py) | Routing.test_missing_dependency | OFFLINE_CASE | Reject incomplete UCSI dependency evidence. |

For the A04 and A05 shared graph use the separate [handoff flow](../test-flows/README.md) and [Go cases](../../validation/handoff/chain_test.go). TestReject includes checksum-preserving FADT reordering. TestSpanLimit and TestAggregateLimit distinguish inclusive limits. TestDuplicateFADT retains IORT. Hardware and native driver cases are excluded from this inventory.
