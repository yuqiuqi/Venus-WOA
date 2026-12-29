package catalog

import (
	"bytes"
	"encoding/binary"
)

// Observation is one immutable detached record. Zero status means success.
// The caller must validate actual lengths, source positions, whole-unit
// identity and generation before assigning a common nonzero local ticket.
type Observation struct {
	Ticket uint64
	Status uint32
	Data   []byte
}

type PairResult uint8

const (
	Unresolved    PairResult = iota
	UnusedResidue            // Matching active rows, nonempty unused slot. Stop for review.
	Agreement                // Selected fields only. Never grants storage or recovery clearance.
)

// CompareLayout checks a specific 4 KiB profile. Supply the independently
// established inclusive last LBA, two normalized records (header followed by
// its detached 16 KiB entry region), and exactly the returned Windows bytes.
// No media access, copy preference or repair. See docs/research/layout-pair.md.
func CompareLayout(ticket, last uint64, primary, backup, windows Observation) PairResult {
	if ticket == 0 || last < 11 || last > 1<<51-2 {
		return Unresolved
	}
	for _, s := range [...]Observation{primary, backup, windows} {
		if s.Status != 0 || s.Ticket != ticket {
			return Unresolved
		}
	}
	p, b, w := primary.Data, backup.Data, windows.Data
	if len(p) != 20480 || len(b) != 20480 || len(w) < 48 {
		return Unresolved
	}
	le := binary.LittleEndian
	a := p[4096:]
	info, ok := Inspect(p[:4096], a)
	if !ok || info.Descending != 0 {
		return Unresolved
	}
	if _, ok := Inspect(b[:4096], b[4096:]); !ok {
		return Unresolved
	}
	if le.Uint64(p[24:]) != 1 || le.Uint64(p[32:]) != last ||
		le.Uint64(b[24:]) != last || le.Uint64(b[32:]) != 1 ||
		le.Uint64(p[72:]) != 2 || le.Uint64(b[72:]) != last-4 ||
		le.Uint64(p[40:]) != 6 || le.Uint64(p[48:]) != last-5 ||
		empty(p[56:72]) || !bytes.Equal(p[40:72], b[40:72]) ||
		!bytes.Equal(p[80:88], b[80:88]) || !bytes.Equal(a, b[4096:]) {
		return Unresolved
	}
	n := len(info.Labels)
	if n == 0 || len(w) != 48+144*n || le.Uint32(w) != 1 || le.Uint32(w[4:]) != uint32(n) ||
		!bytes.Equal(p[56:72], w[8:24]) || le.Uint64(w[24:]) != 6*4096 ||
		le.Uint64(w[32:]) != (last-10)*4096 || le.Uint32(w[40:]) != le.Uint32(p[80:]) {
		return Unresolved
	}

	// Match by unique partition ID, independently of names and enumeration order.
	byID := make(map[[16]byte][]byte, n)
	numbers := make(map[uint32]bool, n)
	for i := 48; i < len(w); i += 144 {
		row := w[i : i+144]
		id := [16]byte(row[48:64])
		number := le.Uint32(row[24:])
		if le.Uint32(row) != 1 || number == 0 || numbers[number] || row[28] != 0 ||
			id == [16]byte{} || byID[id] != nil {
			return Unresolved
		}
		numbers[number] = true
		byID[id] = row
	}
	type span struct{ start, end uint64 }
	spans := make([]span, 0, n)
	for i := 0; i < int(le.Uint32(p[80:])); i++ {
		entry := a[i*128 : (i+1)*128]
		if empty(entry[:16]) {
			continue
		}
		id := [16]byte(entry[16:32])
		row := byID[id]
		start, end := le.Uint64(entry[32:]), le.Uint64(entry[40:])
		if row == nil || start < 6 || end > last-5 || le.Uint64(entry[48:])&0x0000fffffffffff8 != 0 ||
			!bytes.Equal(entry[:16], row[32:48]) || !bytes.Equal(entry[48:], row[64:]) ||
			le.Uint64(row[8:]) != start*4096 || le.Uint64(row[16:]) != (end-start+1)*4096 {
			return Unresolved
		}
		for _, prev := range spans {
			if start <= prev.end && prev.start <= end {
				return Unresolved
			}
		}
		spans = append(spans, span{start, end})
		delete(byID, id)
	}
	if info.Residue != 0 {
		return UnusedResidue
	}
	return Agreement
}
