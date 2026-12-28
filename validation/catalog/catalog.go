// Package catalog summarizes detached fields from a narrow 4 KiB template profile.
// It cannot decide whether a disk is valid, recoverable or safe to access.
package catalog

import (
	"encoding/binary"
	"hash/crc32"
)

// Summary is local to one template. Zero bytes means a descending, unresolved
// extent. A caller must check membership separately and retain group identity.
type Summary struct {
	Labels     map[string]uint64
	Descending int
	Residue    int // nonempty records with an unused partition type
}

func empty(p []byte) bool {
	for _, v := range p {
		if v != 0 {
			return false
		}
	}
	return true
}

// Inspect consumes an immutable header block and a detached entry region.
// The boolean means only that these fields could be inventoried. Even a
// checksum-consistent template may contain an unusable descending extent.
func Inspect(h, a []byte) (Summary, bool) {
	if len(h) != 4096 || len(a) != 16384 {
		return Summary{}, false
	}
	le := binary.LittleEndian
	if string(h[:8]) != "EFI PART" || le.Uint32(h[8:]) != 65536 || le.Uint32(h[12:]) != 92 ||
		!empty(h[20:24]) || !empty(h[92:]) {
		return Summary{}, false
	}
	var head [92]byte
	copy(head[:], h)
	clear(head[16:20])
	n := le.Uint32(h[80:])
	if crc32.ChecksumIEEE(head[:]) != le.Uint32(h[16:]) ||
		(n != 32 && n != 64 && n != 96) || le.Uint32(h[84:]) != 128 {
		return Summary{}, false
	}
	if crc32.ChecksumIEEE(a[:n*128]) != le.Uint32(h[88:]) || !empty(a[n*128:]) {
		return Summary{}, false
	}
	out := Summary{Labels: make(map[string]uint64)}
	for i := uint32(0); i < n; i++ {
		row := a[i*128 : (i+1)*128]
		if empty(row[:16]) {
			if !empty(row) {
				out.Residue++
			}
			continue
		}
		name := make([]byte, 0, 35)
		for j := 56; j < 128; j += 2 {
			if empty(row[j:]) {
				break
			}
			if row[j] < 32 || row[j] > 126 || row[j+1] != 0 {
				return Summary{}, false
			}
			name = append(name, row[j])
		}
		key := string(name)
		if _, found := out.Labels[key]; found || len(name) == 0 || len(name) > 35 {
			return Summary{}, false
		}
		first, last := le.Uint64(row[32:]), le.Uint64(row[40:])
		if last < first {
			if first-last != 1 {
				return Summary{}, false
			}
			out.Descending++
			out.Labels[key] = 0
		} else {
			if last-first >= (1<<52)-1 {
				return Summary{}, false
			}
			out.Labels[key] = (last - first + 1) * 4096
		}
	}
	return out, true
}
