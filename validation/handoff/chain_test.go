package handoff

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"flag"
	"io"
	"os"
	"testing"
)

func seal(data []byte, at int) {
	data[at] = 0
	var sum byte
	for _, b := range data {
		sum += b
	}
	data[at] = -sum
}

func fixture(addr uint64) []Span {
	tables := []Span{}
	for i, name := range []string{"RSD PTR ", "XSDT", "FACP", "IORT", "DSDT"} {
		b := make([]byte, []int{36, 52, 276, 48, 80}[i])
		copy(b, name)
		if i == 0 {
			b[15] = 2
			binary.LittleEndian.PutUint32(b[20:], 36)
			binary.LittleEndian.PutUint64(b[24:], 0x2000)
			seal(b[:20], 8)
			seal(b, 32)
		} else {
			binary.LittleEndian.PutUint32(b[4:], uint32(len(b)))
			copy(b[16:], "SYNTHETC")
			b[8] = 1
			switch i {
			case 1:
				binary.LittleEndian.PutUint64(b[36:], 0x3000)
				binary.LittleEndian.PutUint64(b[44:], 0x4000)
			case 2:
				b[8] = 6
				if addr < 1<<32 {
					binary.LittleEndian.PutUint32(b[40:], uint32(addr))
				}
				binary.LittleEndian.PutUint64(b[140:], addr)
			case 4:
				copy(b[70:], []byte{8, 'S', 'T', 'O', 'R', 12, 1, 0, 0, 0})
			}
			seal(b, 9)
		}
		tables = append(tables, Span{7, []uint64{0x1000, 0x2000, 0x3000, 0x4000, addr}[i], b})
	}
	return tables
}

func TestGraph(t *testing.T) {
	for _, a := range []uint64{0x5000, 1 << 32, 1<<32 + 0x5000} {
		s := fixture(a)
		s[0], s[4] = s[4], s[0]
		got, err := Inspect(7, 0x1000, s)
		if err != nil || got.DSDT != sha256.Sum256(s[0].Data) || got.IORT != sha256.Sum256(s[3].Data) {
			t.Fatal("valid chain", err)
		}
	}
}

func TestReject(t *testing.T) {
	for label, change := range map[string]func([]Span){
		"FADT second": func(s []Span) {
			x := s[1].Data
			x[37], x[45] = x[45], x[37] // Swap 0x3000 and 0x4000 without changing the checksum.
		},
		"RSDP identity": func(s []Span) { s[0].Data[0]++; seal(s[0].Data[:20], 8) },
		"revision":      func(s []Span) { s[0].Data[15]++; seal(s[0].Data[:20], 8) },
		"RSDP length":   func(s []Span) { s[0].Data[20]++; seal(s[0].Data, 32) },
		"XSDT identity": func(s []Span) { copy(s[1].Data, "SSDT"); seal(s[1].Data, 9) },
		"DSDT identity": func(s []Span) { copy(s[4].Data, "SSDT"); seal(s[4].Data, 9) },
		"SDT length":    func(s []Span) { s[3].Data[4]++; seal(s[3].Data, 9) },
		"generation":    func(s []Span) { s[3].Generation++ },
		"overlap": func(s []Span) {
			s[3].Address = 0x3020
			binary.LittleEndian.PutUint64(s[1].Data[44:], 0x3020)
			seal(s[1].Data, 9)
		},
		"absent":            func(s []Span) { s[4].Address = 0x6000 },
		"bad checksum":      func(s []Span) { s[3].Data[47]++ },
		"legacy checksum":   func(s []Span) { s[0].Data[8]++; seal(s[0].Data, 32) },
		"extended checksum": func(s []Span) { s[0].Data[32]++ },
		"duplicate entry":   func(s []Span) { s[1].Data[45] = 0x30; seal(s[1].Data, 9) },
		"misaligned count":  func(s []Span) { s[1].Data = append(s[1].Data, 0); s[1].Data[4]++; seal(s[1].Data, 9) },
		"missing pointer":   func(s []Span) { clear(s[2].Data[40:44]); clear(s[2].Data[140:148]); seal(s[2].Data, 9) },
		"conflict":          func(s []Span) { s[2].Data[41] = 0x30; seal(s[2].Data, 9) },
		"legacy only":       func(s []Span) { clear(s[2].Data[140:148]); seal(s[2].Data, 9) },
		"OEM":               func(s []Span) { s[2].Data[16]++; seal(s[2].Data, 9) },
		"duplicate FADT":    func(s []Span) { copy(s[3].Data, "FACP"); seal(s[3].Data, 9) },
		"self reference":    func(s []Span) { s[1].Data[37] = 0x20; seal(s[1].Data, 9) },
	} {
		t.Run(label, func(t *testing.T) {
			s := fixture(0x5000)
			change(s)
			reject(t, s)
		})
	}
	reject(t, fixture(^uint64(0)-39))
	reject(t, fixture(0x3000))
	reject(t, fixture(0))
	s := fixture(0x5000)
	reject(t, append(s, Span{7, 0x8000, s[3].Data}))
	reject(t, s[:4])
	for i, r := range s {
		for n := 0; n < len(r.Data); n++ {
			s[i].Data = r.Data[:n]
			reject(t, s)
		}
		s[i] = r
	}
}

func reject(t *testing.T, s []Span) {
	t.Helper()
	if got, err := Inspect(7, 0x1000, s); err == nil || got != (Evidence{}) {
		t.Fatal("accepted invalid chain")
	}
}

func TestReplacement(t *testing.T) {
	s := fixture(0x5000)
	before, err := Inspect(7, 0x1000, s)
	if err != nil {
		t.Fatal(err)
	}
	s[4].Data[76]++
	seal(s[4].Data, 9)
	after, err := Inspect(7, 0x1000, s)
	if err != nil || after.DSDT == before.DSDT || before.Ordered == after.Ordered {
		t.Fatal("missed replacement")
	}
}

func TestBoundary(t *testing.T) {
	if _, err := Inspect(7, 0x1000, fixture(^uint64(0)-79)); err != nil {
		t.Fatal("final byte")
	}
	reject(t, fixture(^uint64(0)-78))
	reject(t, fixture(0x402f))
	if _, err := Inspect(7, 0x1000, fixture(0x4030)); err != nil {
		t.Fatal("adjacent")
	}
	s := fixture(0x5000)
	if _, err := Inspect(7, 0x5000, s); err == nil {
		t.Fatal("wrong root")
	}
	for i := range s {
		s[i].Generation = 0
	}
	if _, err := Inspect(0, 0x1000, s); err == nil {
		t.Fatal("unknown generation")
	}
	s = fixture(1<<32 + 0x5000)
	s[2].Data[41] = 0x50
	seal(s[2].Data, 9)
	reject(t, s)
	s = fixture(0x5000)
	s[0].Data[33] = 1
	s[0].Data[34] = 255
	reject(t, s)
}

func TestList(t *testing.T) {
	s := fixture(0x5000)
	x := append(s[1].Data, make([]byte, 16)...)
	s[1].Data = x
	x[4] = byte(len(x))
	for i := 0; i < 2; i++ {
		addr := uint64(0x6000 + i*0x1000)
		binary.LittleEndian.PutUint64(x[52+i*8:], addr)
		b := make([]byte, 48)
		copy(b, "SSDT")
		b[4] = 48
		b[36] = byte(i)
		seal(b, 9)
		s = append(s, Span{7, addr, b})
	}
	seal(x, 9)
	first, err := Inspect(7, 0x1000, s)
	if err != nil {
		t.Fatal("two SSDTs", err)
	}
	x[53], x[61] = x[61], x[53]
	second, err := Inspect(7, 0x1000, s)
	if err != nil || first.Ordered == second.Ordered {
		t.Fatal("order")
	}
	for _, id := range []string{"RSD ", "MSDM", "IORT", "DSDT", "RSDT", "FACS", "XSDT", "FACP"} {
		copy(s[5].Data, id)
		seal(s[5].Data, 9)
		reject(t, s)
	}
}

func TestLengths(t *testing.T) {
	for i, n := range map[int]int{2: 147, 3: 47} {
		s := fixture(0x5000)
		b := s[i].Data[:n]
		binary.LittleEndian.PutUint32(b[4:], uint32(n))
		seal(b, 9)
		s[i].Data = b
		reject(t, s)
	}
}

func TestBitChanges(t *testing.T) {
	s := fixture(0x5000)
	for _, r := range s {
		for i := range r.Data {
			for bit := byte(1); bit != 0; bit <<= 1 {
				r.Data[i] ^= bit
				reject(t, s)
				r.Data[i] ^= bit
			}
		}
	}
}

func TestLimits(t *testing.T) {
	s := fixture(0x5000)
	copy(s[3].Data, "SSDT")
	seal(s[3].Data, 9)
	reject(t, s)
	s = fixture(0x5000)
	s[4].Data = make([]byte, 16<<20)
	copy(s[4].Data, "DSDT")
	binary.LittleEndian.PutUint32(s[4].Data[4:], 16<<20)
	seal(s[4].Data, 9)
	reject(t, s)
}

func TestTranscript(t *testing.T) {
	got, err := Inspect(7, 0x1000, fixture(0x5000))
	if err != nil || hex.EncodeToString(got.Ordered[:]) != "dae0cfd321e70a2c28335b898e9c5326995a2f6fbdc11c05daa2a76189df6f62" {
		t.Fatal("ordered digest")
	}
}

var reference = flag.Bool("reference", false, "require exact reference DSDT on standard input")

func TestDetached(t *testing.T) {
	s := fixture(0x5000)
	if *reference {
		b, err := io.ReadAll(io.LimitReader(os.Stdin, 96825))
		h := sha256.Sum256(b)
		if err != nil || len(b) != 96824 || hex.EncodeToString(h[:]) != "e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266" {
			t.Fatal("wrong private input")
		}
		s[4].Data = b
	}
	got, err := Inspect(7, 0x1000, s)
	if err != nil || got.DSDT != sha256.Sum256(s[4].Data) {
		t.Fatal("detached DSDT")
	}
}

func expand(count int) []Span {
	s := fixture(0x5000)
	s[1].Address = 0x10000
	binary.LittleEndian.PutUint64(s[0].Data[24:], s[1].Address)
	seal(s[0].Data, 32)
	x := make([]byte, 36+8*(count-3))
	copy(x, s[1].Data)
	s[1].Data = x
	binary.LittleEndian.PutUint32(x[4:], uint32(len(x)))
	for len(s) < count {
		addr := uint64(0x20000 + len(s)*0x1000)
		b := make([]byte, 36)
		copy(b, "SSDT")
		b[4] = 36
		seal(b, 9)
		binary.LittleEndian.PutUint64(x[36+8*(len(s)-3):], addr)
		s = append(s, Span{7, addr, b})
	}
	seal(x, 9)
	return s
}

func TestSpanLimit(t *testing.T) {
	if _, err := Inspect(7, 0x1000, expand(512)); err != nil {
		t.Fatal("exact count")
	}
	reject(t, expand(513))
}

func TestAggregateLimit(t *testing.T) {
	s := fixture(0x5000)
	n := 16 << 20
	for _, span := range s[:4] {
		n -= len(span.Data)
	}
	for _, size := range []int{n, n + 1} {
		b := make([]byte, size)
		copy(b, "DSDT")
		binary.LittleEndian.PutUint32(b[4:], uint32(size))
		seal(b, 9)
		s[4].Data = b
		if size == n {
			if _, err := Inspect(7, 0x1000, s); err != nil {
				t.Fatal("exact aggregate")
			}
		} else {
			reject(t, s)
		}
	}
}

func TestDuplicateFADT(t *testing.T) {
	s := expand(6)
	s[5].Data = append([]byte(nil), s[2].Data...)
	reject(t, s)
}
