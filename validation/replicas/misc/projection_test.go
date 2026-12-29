package misc

import (
	"bytes"
	"testing"

	"venus.example/replicas"
)

func fixture() (Observation, replicas.Snapshot) {
	b := make([]byte, 64)
	copy(b, []byte{2, 0xb0, 0x0a, 0x74, 0x56})
	return Observation{42, true, "_a", b}, replicas.Snapshot{Ticket: 42, Slot: 1, UpdateObserved: true, HALObserved: true, HAL: "NONE"}
}

func check(t *testing.T, ticket uint64, slot uint32, o Observation, s replicas.Snapshot, want Result) {
	t.Helper()
	original := bytes.Clone(o.Record)
	if got := Compare(ticket, slot, o, s); got != want || !bytes.Equal(original, o.Record) {
		t.Fatalf("projection got %+v want %+v for %x current=%q snapshot=%+v", got, want, original, o.Current, s)
	}
}

func TestProjection(t *testing.T) {
	// Independent table by (current, writer) = AA, AB, BA, BB.
	projected := [5][4]string{
		0: {"NONE", "NONE", "NONE", "NONE"},
		2: {"NONE", "SNAPSHOTTED", "SNAPSHOTTED", "NONE"},
		3: {"MERGING", "MERGING", "MERGING", "MERGING"},
	}
	names := []string{"NONE", "", "SNAPSHOTTED", "MERGING", ""}
	for code := range 256 {
		for pair := range 4 {
			for _, hal := range []string{"NONE", "UNKNOWN", "SNAPSHOTTED", "MERGING", "CANCELLED", "none", ""} {
				for update, expected := range []string{"NONE", "NONE", "SNAPSHOTTED", "MERGING", "NONE", "NONE", "MERGING", ""} {
					o, s := fixture()
					o.Current = []string{"_a", "_b"}[pair/2]
					o.Record[5], o.Record[6] = byte(code), byte(pair%2)
					s.Update, s.HAL = int32(update), hal
					var want Result
					if code < len(names) && names[code] != "" && expected != "" && (hal == "NONE" || hal == "SNAPSHOTTED" || hal == "MERGING") {
						want.Stored = names[code]
						want.Projected = projected[code][pair]
						want.HALMatches = want.Projected == hal
						want.UpdateMatches = want.Stored == expected
					}
					check(t, 42, 1, o, s, want)
				}
			}
		}
	}
}

func TestEnvelope(t *testing.T) {
	o, s := fixture()
	var zero Result
	for n := 0; n <= 65; n++ {
		if n != 64 {
			bad := o
			bad.Record = make([]byte, n)
			copy(bad.Record, o.Record)
			check(t, 42, 1, bad, s, zero)
		}
	}
	for i := range o.Record {
		if i == 5 || i == 6 {
			continue
		}
		for bit := range 8 {
			o.Record[i] ^= 1 << bit
			check(t, 42, 1, o, s, zero)
			o.Record[i] ^= 1 << bit
		}
	}
	for n := 2; n < 256; n++ {
		o.Record[6] = byte(n)
		check(t, 42, 1, o, s, zero)
	}
}

func TestContext(t *testing.T) {
	o, s := fixture()
	o.Record[5] = 2
	s.Update = 2
	check(t, 42, 1, o, s, Result{"SNAPSHOTTED", "NONE", true, true})
	s.Update = 0
	check(t, 42, 1, o, s, Result{"SNAPSHOTTED", "NONE", true, false})
	s.Slot = 0
	check(t, 42, 0, o, s, Result{"SNAPSHOTTED", "NONE", true, false})
	for _, bad := range []Observation{
		{42 + (1 << 32), true, "_a", o.Record},
		{41, true, "_a", o.Record}, {42, false, "_a", o.Record}, {42, true, "", o.Record},
		{42, true, "_a-extra", o.Record}, {42, true, "_b\x00", o.Record}, {42, true, "_c", o.Record}, {42, true, "_a", nil},
	} {
		check(t, 42, 0, bad, s, Result{})
	}
	check(t, 42, 1, o, s, Result{})
	s.Slot = 2
	check(t, 42, 2, o, s, Result{})
	s.Slot = 0
	s.UpdateObserved = false
	check(t, 42, 0, o, s, Result{})
	s.UpdateObserved, s.HALObserved = true, false
	check(t, 42, 0, o, s, Result{})
	s.HALObserved = true
	check(t, 41, 0, Observation{41, true, "_a", o.Record}, s, Result{})
	o.Ticket, s.Ticket = 0, 0
	check(t, 0, 0, o, s, Result{})
}
