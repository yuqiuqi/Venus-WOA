// Package misc compares a detached Android 14 Virtual A/B message with
// independent observations. There is no storage or recovery operation.
package misc

import (
	"encoding/binary"

	"venus.example/replicas"
)

// Observation binds an exact record and a separately observed current
// boot slot to a verified capture. A debug dump alone cannot set Coherent.
type Observation struct {
	Ticket   uint64
	Coherent bool
	Current  string
	Record   []byte
}

// Result is zero for missing or unsupported evidence. HALMatches compares
// the read projection with the observed HAL. UpdateMatches compares the
// persisted update's expected write label with the stored status. Neither
// comparison establishes snapshot absence, rollback or recovery readiness.
type Result struct {
	Stored, Projected         string
	HALMatches, UpdateMatches bool
}

// Compare requires the two-slot reference profile, immutable inputs and
// externally verified capture identity. Metadata index is not boot slot.
func Compare(ticket uint64, index uint32, o Observation, s replicas.Snapshot) Result {
	b := o.Record
	if !o.Coherent || o.Ticket != ticket || (o.Current != "_a" && o.Current != "_b") || index > 1 ||
		replicas.Classify(ticket, index, s) == replicas.Unknown ||
		len(b) != 64 || b[0] != 2 || binary.LittleEndian.Uint32(b[1:5]) != 0x56740ab0 || b[6] > 1 {
		return Result{}
	}
	for _, v := range b[7:] {
		if v != 0 {
			return Result{}
		}
	}
	var stored string
	switch b[5] {
	case 0:
		stored = "NONE"
	case 2:
		stored = "SNAPSHOTTED"
	case 3:
		stored = "MERGING"
	default:
		return Result{}
	}
	projected := stored
	if stored == "SNAPSHOTTED" && o.Current == [2]string{"_a", "_b"}[b[6]] {
		projected = "NONE"
	}
	expected := "NONE"
	switch s.Update {
	case 2:
		expected = "SNAPSHOTTED"
	case 3, 6:
		expected = "MERGING"
	}
	return Result{stored, projected, projected == s.HAL, stored == expected}
}
