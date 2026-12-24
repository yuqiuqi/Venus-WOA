# A05 and A10 | Timer flags and wake declarations

The [timer contract checker](../../tools/timer_contract.py) extends the [CPU comparison](cpu-platform.md). It compares two encodings and reports a wake declaration difference between the Android reference and all three stock overlay results. There is no change to the timer configuration, firmware or acceptance ledger.

## Evidence

| Timer in order | GTDT INTID | DT INTID | GTDT sense | DT generic sense | DT binding check |
|---|---:|---:|---|---|---|
| Secure EL1 | 29 | 29 | Level high | Level low | Outside narrow GICv3 profile |
| Non-secure EL1 | 30 | 30 | Level high | Level low | Outside profile |
| Virtual | 27 | 27 | Level high | Level low | Outside profile |
| Non-secure EL2 | 26 | 28 | Level high | Level low | Outside profile |
| Frame 0 physical | 40 | 40 | Level high | Level high | Matches profile |
| Frame 0 virtual | 38 | 38 | Level high | Level high | Matches profile |

Each architectural timer DT word is 0xff08. The [generic sense constants](https://github.com/torvalds/linux/blob/v6.12/include/dt-bindings/interrupt-controller/irq.h) assign 8 to level low. The [GICv3 binding](https://github.com/torvalds/linux/blob/v6.12/Documentation/devicetree/bindings/interrupt-controller/arm,gic-v3.yaml) lists 1 and 4. The [Linux translator](https://github.com/torvalds/linux/blob/v6.12/drivers/irqchip/irq-gic-v3.c#L1656) masks the sense bits. The checker preserves the raw word, reports generic interpretation separately and only calls whole words 1 and 4 canonical here. It does not assume how Windows, firmware or a particular GIC handles the upper byte or polarity. No IRQ setting follows.

Using the [ACPI GTDT flag definitions](https://uefi.org/specs/ACPI/6.5/05_ACPI_Software_Programming_Model.html?highlight=gsi), zero mode and polarity indicate level and active high. Architectural bit 2 is clear for all four. That gives no guarantee of wake in low power. Frame zero uses a different field. Its common flags are 2, so both memory timers carry an always-on claim. This does not extend to the architectural timers.

Only the Aloha Android reference has the /soc/timer always-on property. The [architected timer binding](https://github.com/torvalds/linux/blob/v6.12/Documentation/devicetree/bindings/timer/arm,arch_timer.yaml) describes context retention. Absence from three stock trees cannot demonstrate loss of power. Context retention alone cannot prove the ACPI wake guarantee. Keep routing, sleep and resume unresolved pending authorized installed tables, a documented interrupt and power-domain contract, and separate later runtime evidence.

## Validation boundaries

The strict decoder accepts a constrained 156-byte revision 2 profile with four distinct PPIs and two distinct frame SPIs, one frame, reserved bits clear and a valid checksum. This is a subset for structural testing. It does not validate addresses or arbitrary ACPI revisions. The raw pinned GTDT byte sum modulo 256 is 152. The strict decoder rejects it. The archival CLI verifies its exact SHA-256 and the known invalid sum before extracting declarations for comparison. It never repairs a checksum or treats this table as installed.

From the repository root with Python 3.12 use the private TABLES and SAMPLES folders from the CPU report and the three verified MERGED trees from the [profile](platform-profile.md).

~~~sh
python3 -B -m unittest discover -s tests
python3 -B -m tools.timer_contract "$TABLES" "$SAMPLES" "$MERGED"
~~~

Expected JSON stdout SHA-256 with LF is 99e415bff1223589366e7c0221e2bce9fa68f9a317cf35e773e967c99a47c7e8. The first four results are architectural, then frame physical and virtual. fdtget independently confirmed the four identical interrupt lists and the one always-on property. The [tests](../../tests/test_timer_contract.py) compare 1,024 deterministic synthetic records to a lookup-table oracle, reject every single-bit change and truncation of a synthetic record, and exercise malformed but checksum-correct records. This is separate from the six historical receipts.
