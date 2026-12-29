package replicas

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"testing"
)

var le = binary.LittleEndian

func stamp(b []byte, i int) {
	clear(b[i : i+32])
	sum := sha256.Sum256(b)
	copy(b[i:], sum[:])
}

func seal(m []byte) {
	le.PutUint32(m[44:], uint32(len(m)-256))
	sum := sha256.Sum256(m[256:])
	copy(m[48:], sum[:])
	stamp(m[:256], 12)
}

func sample() [4]Record {
	g := make([]byte, 52)
	le.PutUint32(g, 0x616c4467)
	le.PutUint32(g[4:], 52)
	le.PutUint32(g[40:], 512)
	le.PutUint32(g[44:], 2)
	le.PutUint32(g[48:], 4096)
	stamp(g, 8)
	m := make([]byte, 444)
	le.PutUint32(m, 0x414c5030)
	m[4], m[6], m[9] = 10, 2, 1
	for i, v := range []byte{0, 1, 52, 52, 1, 24, 76, 1, 48, 124, 1, 64} {
		m[80+4*i] = v
	}
	copy(m[256:], "example")
	m[292], m[300] = 1, 1
	m[308], m[321] = 8, 8
	copy(m[332:], "group")
	m[381], m[389], m[399] = 8, 16, 1
	copy(m[404:], "super")
	seal(m)
	return [4]Record{{7, 4096, true, g}, {7, 8192, true, bytes.Clone(g)}, {7, 12800, true, m}, {7, 13824, true, bytes.Clone(m)}}
}

func expect(t *testing.T, v [4]Record, want Outcome) {
	t.Helper()
	if got := Compare(7, 1, v); got != want {
		t.Fatalf("pair got %d want %d", got, want)
	}
}

func TestBinding(t *testing.T) {
	for _, count := range []byte{1, 4} {
		x := sample()
		for i := range 2 {
			x[i].Data[44] = count
			stamp(x[i].Data, 8)
		}
		x[2].Offset, x[3].Offset = 12288, 12288+uint64(count)*512
		if Compare(7, 0, x) != Unresolved {
			t.Fatal("unsupported slots")
		}
	}
	v := sample()
	expect(t, v, SameEnvelope)
	for i := range v {
		x := v
		x[i].Ticket += 1 << 32
		expect(t, x, Unresolved)
		x = v
		x[i].Complete = false
		expect(t, x, Unresolved)
		x = v
		x[i].Offset += 1 << 32
		expect(t, x, Unresolved)
		x = v
		x[i].Data = nil
		expect(t, x, Unresolved)
	}
	for i := range v {
		v[i].Ticket = 0
	}
	if Compare(0, 1, v) != Unresolved {
		t.Fatal("zero ticket")
	}
	v = sample()
	v[2].Offset, v[3].Offset = 12288, 13312
	if Compare(7, 0, v) != SameEnvelope {
		t.Fatal("slot zero")
	}
	expect(t, v, Unresolved)
	v[2].Offset, v[3].Offset = 13312, 14336
	if Compare(7, 2, v) != Unresolved {
		t.Fatal("invalid slot")
	}
	v = sample()
	for i := range 2 {
		le.PutUint32(v[i].Data[44:], 3)
		stamp(v[i].Data, 8)
	}
	v[2].Offset, v[3].Offset = 13312, 14848
	if Compare(7, 2, v) != SameEnvelope {
		t.Fatal("third slot")
	}
}

func TestEnvelopes(t *testing.T) {
	flags := sample()
	for i := 2; i < 4; i++ {
		flags[i].Data[128] = 2
		seal(flags[i].Data)
	}
	expect(t, flags, Unresolved)
	// The first three tables still fill the declared span exactly.
	empty := sample()
	for _, i := range []int{2, 3} {
		empty[i].Data = empty[i].Data[:380]
		empty[i].Data[120] = 0
		seal(empty[i].Data)
	}
	expect(t, empty, Unresolved)
	v := sample()
	for i, r := range v {
		for n := 0; n < len(r.Data); n++ {
			x := v
			x[i].Data = r.Data[:n]
			expect(t, x, Unresolved)
		}
		for bit := 0; bit < len(r.Data)*8; bit++ {
			r.Data[bit/8] ^= 1 << (bit % 8)
			expect(t, v, Unresolved)
			r.Data[bit/8] ^= 1 << (bit % 8)
		}
		x := v
		x[i].Data = append(bytes.Clone(r.Data), 0)
		expect(t, x, Unresolved)
	}
	for _, off := range []int{0, 4, 40, 44, 48} {
		x := sample()
		for i := range 2 {
			g := x[i].Data
			g[off] ^= 4
			stamp(g, 8)
		}
		expect(t, x, Unresolved)
	}
	for _, off := range []int{0, 4, 6, 8, 80, 84, 88, 92, 96, 100, 104, 108, 112, 116, 120, 124, 129, 132, 255} {
		x := sample()
		for _, i := range []int{2, 3} {
			m := x[i].Data
			m[off] ^= 128
			seal(m)
		}
		expect(t, x, Unresolved)
	}
	x := sample()
	for _, i := range []int{2, 3} {
		m := x[i].Data
		le.PutUint32(m[84:], 0xffffffff)
		seal(m)
	}
	expect(t, x, Unresolved)
	// Five extents instead of one. The packed tables fit alone but exceed
	// the slot once the header is included.
	x = sample()
	for _, i := range []int{2, 3} {
		m := append(x[i].Data, make([]byte, 96)...)
		m[96], m[104], m[116] = 5, 172, 220
		seal(m)
		x[i].Data = m
	}
	expect(t, x, Unresolved)
}

func TestCopies(t *testing.T) {
	x := sample()
	x[1].Data[44] = 3
	stamp(x[1].Data, 8)
	expect(t, x, Unresolved)
	for _, i := range []int{128, 320} {
		x = sample()
		m := x[3].Data
		if i == 128 {
			m[i] = 1
		} else {
			m[i] = 8
		}
		seal(m)
		expect(t, x, DifferentEnvelope)
	}
	x = sample()
	for i := 2; i < 4; i++ {
		m := x[i].Data
		m[320] = 8
		stamp(m[:256], 12)
	}
	expect(t, x, Unresolved)
	x = sample()
	for i := 2; i < 4; i++ {
		x[i].Data[128] = 1
	}
	expect(t, x, Unresolved)
}

func TestSnapshot(t *testing.T) {
	if Classify(0, 1, Snapshot{0, 1, true, true, 0, "NONE"}) != Unknown || Classify(7, 3, Snapshot{7, 3, true, true, 0, "NONE"}) != Unknown {
		t.Fatal("invalid context")
	}
	// Columns follow the local labels, not HAL numeric constants.
	for state, want := range []SnapshotResult{ReportedNone, Pending, Pending, Pending, Pending, Pending, Failed} {
		for _, label := range []string{"NONE", "SNAPSHOTTED", "MERGING", "UNKNOWN", "CANCELLED", "none", ""} {
			s := Snapshot{7, 1, true, true, int32(state), label}
			expected := Conflict
			if label == "" || label == "UNKNOWN" || label == "CANCELLED" || label == "none" {
				expected = Unknown
			} else if label == ([]string{"NONE", "NONE", "SNAPSHOTTED", "MERGING", "NONE", "NONE", "MERGING"})[state] {
				expected = want
			}
			if Classify(7, 1, s) != expected {
				t.Fatalf("state %d %q", state, label)
			}
		}
	}
	for _, s := range []Snapshot{
		{}, {7, 1, false, true, 0, "NONE"}, {7, 1, true, false, 0, "NONE"},
		{7, 0, true, true, 0, "NONE"}, {7 + 1<<32, 1, true, true, 0, "NONE"},
		{7, 1, true, true, -1, "NONE"}, {7, 1, true, true, 7, "NONE"}, {7, 1, true, true, 256, "NONE"},
	} {
		if Classify(7, 1, s) != Unknown {
			t.Fatal("unbound state")
		}
	}
}

func TestBounds(t *testing.T) {
	for _, lim := range []uint32{0, 511, 512, 513, 1 << 20, 1<<20 + 512} {
		x := sample()
		for i := range 2 {
			le.PutUint32(x[i].Data[40:], lim)
			stamp(x[i].Data, 8)
		}
		x[2].Offset = 12288 + uint64(lim)
		x[3].Offset = 12288 + 3*uint64(lim)
		want := Unresolved
		if lim == 512 || lim == 1<<20 {
			want = SameEnvelope
		}
		expect(t, x, want)
	}
	x := sample()
	for i := range 2 {
		x[i].Data[8] ^= 1
	}
	expect(t, x, Unresolved)
	x = sample()
	for _, i := range []int{2, 3} {
		m := x[i].Data
		le.PutUint32(m[84:], 1+1<<30)
		seal(m)
	}
	expect(t, x, Unresolved)
}

func TestVectors(t *testing.T) {
	x := sample()
	m := x[2].Data
	t.Logf("oracle %x", x[0].Data[8:40])
	t.Logf("oracle %x", m[12:44])
	m[320] = 8
	seal(m)
	t.Logf("oracle %x", m[12:44])
	m[320], m[128] = 0, 1
	seal(m)
	t.Logf("oracle %x", m[12:44])
}
