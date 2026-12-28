// Package handoff compares detached ACPI envelopes against a narrow MU
// publication profile. It performs no address dereferences or firmware I/O.
package handoff

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"sort"
)

// Span holds an immutable copy supplied by a trusted caller. Generation is
// an external snapshot label. A matching label cannot authenticate a capture.
type Span struct {
	Generation uint64
	Address    uint64
	Data       []byte
}

// Evidence identifies bytes, never a boot verdict. Ordered covers RSDP,
// XSDT, its entries in firmware order and the indirect DSDT.
type Evidence struct {
	Ordered, DSDT, IORT [32]byte
}

var invalid = errors.New("incomplete or inconsistent MU table envelope")

func zero(b []byte) bool {
	var s byte
	for _, v := range b {
		s += v
	}
	return s == 0
}

func header(b []byte) bool {
	return len(b) >= 36 && int(binary.LittleEndian.Uint32(b[4:])) == len(b) && zero(b)
}

// Inspect checks the ACPI 2.0+ pointer chain after the caller has independently
// selected the EFI configuration entry. Supply only the RSDP, XSDT, every
// directly listed SDT and the FADT-selected DSDT. No FACS or RSDT traversal.
// Payloads including AML and IORT node contents are opaque.
func Inspect(generation, root uint64, spans []Span) (Evidence, error) {
	if generation == 0 || len(spans) < 5 || len(spans) > 512 {
		return Evidence{}, invalid
	}
	le := binary.LittleEndian
	index := make(map[uint64][]byte, len(spans))
	order := make([]uint64, 0, len(spans))
	remaining := 16 << 20
	for _, s := range spans {
		n := len(s.Data)
		if s.Generation != generation || s.Address == 0 || n < 36 || n > remaining || s.Address > ^uint64(0)-uint64(n-1) {
			return Evidence{}, invalid
		}
		remaining -= n
		order = append(order, s.Address)
		index[s.Address] = s.Data
	}
	sort.Slice(order, func(i, j int) bool { return order[i] < order[j] })
	for i, a := range order[1:] {
		prev := order[i]
		if a-prev < uint64(len(index[prev])) {
			return Evidence{}, invalid
		}
	}
	h := sha256.New()
	take := func(a uint64) []byte {
		b := index[a]
		delete(index, a)
		h.Write(le.AppendUint64(nil, a))
		h.Write(b)
		return b
	}
	r := take(root)
	if len(r) != 36 || string(r[:8]) != "RSD PTR " || r[15] != 2 || le.Uint32(r[20:]) != 36 ||
		!zero(r[:20]) || !zero(r) || !zeroReserved(r[33:]) {
		return Evidence{}, invalid
	}
	x := take(le.Uint64(r[24:]))
	if !header(x) || string(x[:4]) != "XSDT" || len(x) != 36+8*(len(spans)-3) {
		return Evidence{}, invalid
	}
	var f, ioTable []byte
	for p := 36; p < len(x); p += 8 {
		b := take(le.Uint64(x[p:]))
		if !header(b) || (p == 36 && string(b[:4]) != "FACP") {
			return Evidence{}, invalid
		}
		switch string(b[:4]) {
		case "FACP":
			if f != nil || len(b) < 148 || !bytes.Equal(b[16:24], x[16:24]) {
				return Evidence{}, invalid
			}
			f = b
		case "IORT":
			if ioTable != nil || len(b) < 48 {
				return Evidence{}, invalid
			}
			ioTable = b
		case "MSDM", "DSDT", "FACS", "XSDT", "RSDT", "RSD ":
			return Evidence{}, invalid
		}
	}
	if f == nil || ioTable == nil {
		return Evidence{}, invalid
	}
	d := le.Uint64(f[140:])
	var legacy uint32
	if d < 1<<32 {
		legacy = uint32(d)
	}
	if d == 0 || le.Uint32(f[40:]) != legacy {
		return Evidence{}, invalid
	}
	body := take(d)
	if !header(body) || string(body[:4]) != "DSDT" || len(index) != 0 {
		return Evidence{}, invalid
	}
	return Evidence{[32]byte(h.Sum(nil)), sha256.Sum256(body), sha256.Sum256(ioTable)}, nil
}

func zeroReserved(b []byte) bool {
	for _, v := range b {
		if v != 0 {
			return false
		}
	}
	return true
}
