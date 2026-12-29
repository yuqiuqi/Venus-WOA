// Package linear counts shared base sectors in detached LP maps.
package linear

import (
	"bytes"
	"encoding/binary"
	"sort"

	"venus.example/replicas"
)

func word(p []byte) uint32 { return binary.LittleEndian.Uint32(p) }

// Slot contains the same four records as Compare for one metadata slot.
type Slot struct {
	Index   uint32
	Records [4]replicas.Record
}

// Sharing measures referenced base sectors only. No result proves independence.
// When Known is false the count is unavailable.
type Sharing struct {
	Known   bool
	Sectors uint64
}

type interval struct{ lo, hi uint64 }

// Intersect requires two independently bound, contemporaneous maps of the
// same single super, its verified byte size and one shared nonzero ticket.
// Inputs must remain immutable. No snapshot overlays are interpreted.
func Intersect(ticket, capacity uint64, a, b Slot) Sharing {
	if a.Index == b.Index || capacity == 0 || capacity%4096 != 0 || capacity > 1<<63-1 ||
		replicas.Compare(ticket, a.Index, a.Records) != replicas.SameEnvelope || replicas.Compare(ticket, b.Index, b.Records) != replicas.SameEnvelope ||
		!bytes.Equal(a.Records[0].Data, b.Records[0].Data) {
		return Sharing{}
	}
	x, y := a.Records[2].Data, b.Records[2].Data
	if !bytes.Equal(x[len(x)-64:], y[len(y)-64:]) {
		return Sharing{}
	}
	g := a.Records[0].Data
	reserved := 12288 + 2*uint64(word(g[40:]))*uint64(word(g[44:]))
	left, right := ranges(x, reserved, capacity), ranges(y, reserved, capacity)
	if len(left) == 0 || len(right) == 0 {
		return Sharing{}
	}
	var total uint64
	for len(left) > 0 && len(right) > 0 {
		l, r := left[0], right[0]
		lo, hi := max(l.lo, r.lo), min(l.hi, r.hi)
		if lo < hi {
			total += hi - lo
		}
		if l.hi <= r.hi {
			left = left[1:]
		} else {
			right = right[1:]
		}
	}
	return Sharing{true, total}
}

func unique(field []byte, seen map[string]bool) bool {
	name := bytes.TrimRight(field, "\x00")
	if len(name) == 0 || seen[string(name)] {
		return false
	}
	for _, c := range name {
		if !(c >= '0' && c <= '9' || c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c == '_') {
			return false
		}
	}
	seen[string(name)] = true
	return true
}

// ranges requires an envelope already checked by Compare. Its table
// descriptors therefore describe contiguous, nonempty, in-bounds spans.
func ranges(m []byte, reserved, capacity uint64) []interval {
	u := binary.LittleEndian.Uint64
	parts, n, groups := word(m[84:]), word(m[96:]), word(m[108:])
	if word(m[120:]) != 1 || n > 4096 || parts > n || groups > 256 {
		return nil
	}
	d := m[len(m)-64:]
	first, end := u(d), capacity/512
	alignment := uint64(word(d[8:]))
	if u(d[16:]) != capacity || first > end || first%8 != 0 || first*512 < reserved ||
		alignment < 4096 || alignment%4096 != 0 || word(d[12:]) != 0 || word(d[60:]) != 0 ||
		string(bytes.TrimRight(d[24:60], "\x00")) != "super" {
		return nil
	}
	p := m[256:]
	ext := p[word(m[92:]):]
	group := p[word(m[104:]):]
	limits := make([]uint64, groups)
	names := map[string]bool{}
	for i := range groups {
		row := group[i*48:][:48]
		if !unique(row[:36], names) || word(row[36:]) != 0 {
			return nil
		}
		limits[i] = u(row[40:])
		if limits[i] == 0 {
			limits[i] = capacity
		}
	}
	clear(names)
	var next uint32
	out := make([]interval, 0, n)
	for i := range parts {
		row := p[i*52:][:52]
		count, id := word(row[44:]), word(row[48:])
		if !unique(row[:36], names) || word(row[36:])&^5 != 0 || id >= groups ||
			word(row[40:]) != next || count == 0 || count > n-next {
			return nil
		}
		for range count {
			e := ext[next*24:][:24]
			size, start := u(e), u(e[12:])
			if word(e[8:]) != 0 || word(e[20:]) != 0 || size == 0 || size%8 != 0 ||
				start < first || start > end || size > end-start || start*512%alignment != 0 ||
				size*512 > limits[id] {
				return nil
			}
			limits[id] -= size * 512
			out = append(out, interval{start, start + size})
			next++
		}
	}
	if next != n {
		return nil
	}
	sort.Slice(out, func(i, j int) bool { return out[i].lo < out[j].lo })
	for i := 1; i < len(out); i++ {
		if out[i].lo < out[i-1].hi {
			return nil
		}
	}
	return out
}
