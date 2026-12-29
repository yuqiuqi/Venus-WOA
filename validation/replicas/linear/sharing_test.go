package linear

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"testing"

	"venus.example/replicas"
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

// All offsets are synthetic. A span is a start and length in 512-byte sectors.
type span struct{ start, n uint64 }

func fixture(slot uint32, spans ...span) Slot {
	var r [4]replicas.Record
	g := make([]byte, 52)
	le.PutUint32(g, 0x616c4467)
	le.PutUint32(g[4:], 52)
	le.PutUint32(g[40:], 1<<20)
	le.PutUint32(g[44:], 2)
	le.PutUint32(g[48:], 4096)
	stamp(g, 8)
	r[0] = replicas.Record{Ticket: 7, Offset: 4096, Complete: true, Data: g}
	r[1] = replicas.Record{Ticket: 7, Offset: 8192, Complete: true, Data: bytes.Clone(g)}
	m := make([]byte, 308)
	le.PutUint32(m, 0x414c5030)
	m[4], m[6], m[9] = 10, 2, 1
	m[84], m[88], m[92], m[100], m[108], m[112], m[120], m[124] = 1, 52, 52, 24, 1, 48, 1, 64
	m[292] = 1
	m[256] = byte('a' + slot)
	le.PutUint32(m[96:], uint32(len(spans)))
	le.PutUint32(m[300:], uint32(len(spans)))
	for _, s := range spans {
		var e [24]byte
		le.PutUint64(e[:], s.n)
		le.PutUint64(e[12:], s.start)
		m = append(m, e[:]...)
	}
	le.PutUint32(m[104:], uint32(len(m)-256))
	var group [48]byte
	copy(group[:], "group")
	m = append(m, group[:]...)
	le.PutUint32(m[116:], uint32(len(m)-256))
	var device [64]byte
	le.PutUint32(device[8:], 4096)
	le.PutUint64(device[16:], 16<<20)
	copy(device[24:], "super")
	m = append(m, device[:]...)
	le.PutUint64(m[len(m)-64:], 10240)
	seal(m)
	r[2] = replicas.Record{Ticket: 7, Offset: 12288 + uint64(slot)*1048576, Complete: true, Data: m}
	r[3] = replicas.Record{Ticket: 7, Offset: r[2].Offset + 2097152, Complete: true, Data: bytes.Clone(m)}
	return Slot{slot, r}
}

func alter(s Slot, f func([]byte)) Slot {
	m := bytes.Clone(s.Records[2].Data)
	f(m)
	seal(m)
	s.Records[2].Data = m
	s.Records[3].Data = bytes.Clone(m)
	return s
}

func checkShare(t *testing.T, a, b Slot, bytes uint64, want Sharing) {
	t.Helper()
	if got := Intersect(7, bytes, a, b); got != want {
		t.Fatalf("sharing got %+v want %+v", got, want)
	}
}

func TestSharing(t *testing.T) {
	a := fixture(0, span{10304, 16}, span{10240, 32})
	for _, v := range []struct {
		s    Slot
		want uint64
	}{
		{fixture(1, span{10240, 48}), 32},
		{fixture(1, span{10240, 32}, span{10304, 16}), 48},
		{fixture(1, span{10272, 32}), 0},
		{fixture(1, span{10256, 56}), 24},
		{fixture(1, span{10248, 8}, span{10264, 8}, span{10312, 8}), 24},
		{fixture(1, span{32760, 8}), 0},
	} {
		checkShare(t, a, v.s, 16<<20, Sharing{true, v.want})
		checkShare(t, v.s, a, 16<<20, Sharing{true, v.want})
	}
	// Two partitions share the group but not an extent index.
	b := fixture(1, span{10240, 8}, span{10304, 8})
	m := b.Records[2].Data
	m = append(bytes.Clone(m[:308]), m[256:]...)
	m[308] = 'z'
	m[300], m[348], m[352] = 1, 1, 1
	m[84], m[92], m[104], m[116] = 2, 104, 152, 200
	seal(m)
	b.Records[2].Data = m
	b.Records[3].Data = bytes.Clone(m)
	checkShare(t, a, b, 16<<20, Sharing{true, 16})
	for _, i := range []int{308, 348} {
		bad := alter(b, func(m []byte) {
			if i == 308 {
				m[i] = m[256]
			} else {
				m[i] = 0
			}
		})
		checkShare(t, a, bad, 16<<20, Sharing{})
	}
	checkShare(t, a, alter(b, func(m []byte) { le.PutUint64(m[len(m)-72:], 4096) }), 16<<20, Sharing{})
}

func TestMapFaults(t *testing.T) {
	a := fixture(0, span{10240, 8})
	b := fixture(1, span{10240, 8})
	checkShare(t, a, a, 16<<20, Sharing{})
	checkShare(t, a, b, 32<<20, Sharing{})
	stale := b
	stale.Records[3].Ticket++
	checkShare(t, a, stale, 16<<20, Sharing{})
	checkShare(t, stale, a, 16<<20, Sharing{})
	divergent := b
	divergent.Records[3].Data = alter(b, func(m []byte) { m[320] = 8 }).Records[3].Data
	checkShare(t, a, divergent, 16<<20, Sharing{})
	checkShare(t, divergent, a, 16<<20, Sharing{})
	for attr := byte(0); attr < 16; attr++ {
		want := Sharing{}
		switch attr {
		case 0, 1, 4, 5:
			want = Sharing{true, 8}
		}
		checkShare(t, a, alter(b, func(m []byte) { m[292] = attr }), 16<<20, want)
	}
	for _, s := range []span{{10232, 8}, {10241, 8}, {10240, 0}, {10240, 9}, {32760, 16}, {32768, 8}, {^uint64(7), 8}, {10240, ^uint64(7)}} {
		checkShare(t, a, fixture(1, s), 16<<20, Sharing{})
	}
	checkShare(t, a, fixture(1, span{10240, 16}, span{10248, 8}), 16<<20, Sharing{})
	for _, off := range []int{256, 281, 292, 296, 300, 304, 316, 328, 332, 368, 372, 380, 388, 392, 396, 404, 440} {
		x := alter(b, func(m []byte) { m[off] = 0xff })
		checkShare(t, a, x, 16<<20, Sharing{})
	}
	// Identical bad declarations cannot hide behind cross-copy agreement.
	for _, change := range []func([]byte){
		func(m []byte) { le.PutUint64(m[380:], 8192) },
		func(m []byte) { le.PutUint64(m[380:], 10239) },
		func(m []byte) { le.PutUint64(m[380:], ^uint64(7)) },
		func(m []byte) { le.PutUint32(m[388:], 3000) },
		func(m []byte) { m[392] = 1 },
		func(m []byte) { m[440] = 1 },
		func(m []byte) { m[404] = 'x' },
		func(m []byte) { le.PutUint32(m[296:], ^uint32(0)) },
		func(m []byte) { le.PutUint32(m[300:], ^uint32(0)) },
	} {
		checkShare(t, alter(a, change), alter(b, change), 16<<20, Sharing{})
	}
}

// A set of eight-sector blocks provides an oracle independent of the sweep.
func TestSetOracle(t *testing.T) {
	for mask := 1; mask < 64; mask++ {
		var left []span
		for bit := 5; bit >= 0; bit-- {
			if mask&(1<<bit) != 0 {
				left = append(left, span{10240 + 8*uint64(bit), 8})
			}
		}
		a := fixture(0, left...)
		for i := 0; i < 6; i++ {
			for j := i + 1; j <= 6; j++ {
				var n uint64
				for k := i; k < j; k++ {
					if mask&(1<<k) != 0 {
						n += 8
					}
				}
				b := fixture(1, span{10240 + uint64(i)*8, uint64(j-i) * 8})
				checkShare(t, a, b, 16<<20, Sharing{true, n})
			}
		}
	}
}

func TestMapLimits(t *testing.T) {
	a := fixture(0, span{10240, 8})
	b := fixture(1, span{10240, 8})
	// Both geometry pairs are valid in isolation but their slot counts differ.
	x := fixture(1, span{10240, 8})
	for i := range 2 {
		x.Records[i].Data[44] = 3
		stamp(x.Records[i].Data, 8)
	}
	x.Records[3].Offset += 1 << 20
	if replicas.Compare(7, 1, x.Records) != replicas.SameEnvelope {
		t.Fatal("geometry setup")
	}
	checkShare(t, a, x, 16<<20, Sharing{})
	checkShare(t, a, alter(b, func(m []byte) { m[389] = 32 }), 16<<20, Sharing{})
	x = fixture(1, span{10240, 8}, span{10256, 8})
	checkShare(t, a, alter(x, func(m []byte) { m[300] = 1 }), 16<<20, Sharing{})
	// An independently valid second block-device descriptor is outside this profile.
	x = fixture(1, span{10240, 8})
	m := append(bytes.Clone(x.Records[2].Data), x.Records[2].Data[380:]...)
	m[120] = 2
	m[404] = 'x'
	seal(m)
	x.Records[2].Data = m
	x.Records[3].Data = bytes.Clone(m)
	if replicas.Compare(7, 1, x.Records) != replicas.SameEnvelope {
		t.Fatal("backing setup")
	}
	checkShare(t, a, x, 16<<20, Sharing{})
	for _, count := range []int{4096, 4097} {
		spans := make([]span, count)
		for i := range spans {
			spans[i] = span{10240 + 8*uint64(i), 8}
		}
		resize := func(m []byte) { le.PutUint64(m[len(m)-48:], 32<<20) }
		want := Sharing{}
		if count == 4096 {
			want = Sharing{true, 8}
		}
		checkShare(t, alter(a, resize), alter(fixture(1, spans...), resize), 32<<20, want)
	}
	// Aligned last sector boundary and oversized lengths with unsigned wrap risk.
	const max = uint64(1<<63 - 4096)
	resize := func(m []byte) { le.PutUint64(m[396:], max) }
	edge := span{max/512 - 8, 8}
	checkShare(t, alter(fixture(0, edge), resize), alter(fixture(1, edge), resize), max, Sharing{true, 8})
	checkShare(t, alter(a, resize), alter(fixture(1, span{edge.start, 16}), resize), max, Sharing{})
	for _, size := range []uint64{16<<20 + 1, 1 << 63} {
		change := func(m []byte) { le.PutUint64(m[396:], size) }
		checkShare(t, alter(a, change), alter(b, change), size, Sharing{})
	}
}

func TestGroupLimits(t *testing.T) {
	a := fixture(0, span{10240, 8})
	for _, n := range []int{256, 257} {
		b := fixture(1, span{10240, 8})
		orig := b.Records[2].Data
		m := bytes.Clone(orig[:332])
		for i := range n {
			var g [48]byte
			g[0], g[1] = byte('A'+i/26), byte('a'+i%26)
			le.PutUint64(g[40:], 4096)
			m = append(m, g[:]...)
		}
		le.PutUint32(m[108:], uint32(n))
		le.PutUint32(m[116:], uint32(len(m)-256))
		le.PutUint32(m[304:], uint32(n-1))
		m = append(m, orig[380:]...)
		seal(m)
		b.Records[2].Data = m
		b.Records[3].Data = bytes.Clone(m)
		want := Sharing{}
		if n == 256 {
			want = Sharing{true, 8}
		}
		checkShare(t, a, b, 16<<20, want)
	}
}
