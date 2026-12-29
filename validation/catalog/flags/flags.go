// Package flags preserves two independent boot-entry flag observations.
// No result selects a boot slot, verifies a boot or grants recovery clearance.
package flags

import "venus.example/catalog"

// State interprets only three bits of the QTI reference attribute byte.
// The complete byte is retained even when flags disagree.
type State struct {
	Raw                            byte
	Active, Successful, Unbootable bool
}

// Pair is meaningful only when Compared is true. This says nothing about
// which slot ran or whether either slot is actually bootable.
type Pair struct {
	Compared bool
	A, B     State
	// PriorityConflict identifies one disagreement between two reference
	// scans. False includes ambiguous states and proves no agreement.
	PriorityConflict bool
}

// Compare requires the immutable observations and verified common context
// of catalog.CompareLayout. Only consider exact boot_a and boot_b names
// without the additional aliases accepted by the reference lookup.
func Compare(ticket, last uint64, primary, backup, windows catalog.Observation) Pair {
	if catalog.CompareLayout(ticket, last, primary, backup, windows) != catalog.Agreement {
		return Pair{}
	}
	var result Pair
	var a, b bool
	// Agreement guarantees distinct names, complete rows, printable ASCII
	// in zero-padded UTF-16LE and byte equality with both detached arrays.
	for rows := windows.Data[48:]; len(rows) > 0; rows = rows[144:] {
		row := rows[:144]
		var name [36]byte
		n := 0
		for i := 72; i < 144 && row[i] != 0; i += 2 {
			name[n] = row[i]
			n++
		}
		raw := row[70]
		s := State{raw, raw&4 != 0, raw&64 != 0, raw&128 != 0}
		switch string(name[:n]) {
		case "boot_a":
			result.A, a = s, true
		case "boot_b":
			result.B, b = s, true
		case "boot_abak", "boot_bbak":
			return Pair{}
		}
	}
	if !a || !b {
		return Pair{}
	}
	result.PriorityConflict = result.A.Active && result.B.Active && result.B.Raw&3 > result.A.Raw&3
	result.Compared = true
	return result
}
