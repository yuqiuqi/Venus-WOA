// Package buildmeta inventories names and properties from detached, bounded
// descriptor arrays. It does not authenticate anything or select a slot.
package buildmeta

import "encoding/binary"

type Inventory struct {
	Images  map[string]uint64 // partition name to descriptor tag
	Values  map[string]string
	Repeats int // identical extra property occurrences
}

func plain(b []byte) bool {
	for _, x := range b {
		if x < 32 || x > 126 {
			return false
		}
	}
	return true
}

func padded(b []byte, n uint64) bool {
	if n > uint64(len(b)) || uint64(len(b))-n >= 8 {
		return false
	}
	for _, x := range b[n:] {
		if x != 0 {
			return false
		}
	}
	return true
}

func (out Inventory) image(tag uint64, b []byte) bool {
	fixed, start := 0, 0
	switch tag {
	case 1:
		fixed, start = 180, 104
	case 2:
		fixed, start = 132, 56
	case 4:
		fixed, start = 92, 20
	default:
		return false
	}
	if len(b) < fixed {
		return false
	}
	word := func(i int) uint64 { return uint64(binary.BigEndian.Uint32(b[i:])) }
	n := word(start)
	used := uint64(fixed) + n + word(start+4)
	flags := start + 8
	if tag != 4 {
		used += word(start + 8)
		flags += 4
	}
	if word(flags) != 0 || n == 0 || n > 64 || !padded(b, used) {
		return false
	}
	name := b[fixed : fixed+int(n)]
	for _, x := range name {
		if !(x >= 'a' && x <= 'z' || x >= '0' && x <= '9' || x == '_') {
			return false
		}
	}
	if _, found := out.Images[string(name)]; found {
		return false
	}
	out.Images[string(name)] = tag
	return true
}

func (out *Inventory) property(b []byte) bool {
	if len(b) < 32 {
		return false
	}
	k, v := binary.BigEndian.Uint64(b[16:]), binary.BigEndian.Uint64(b[24:])
	if k == 0 || k > 64 || v == 0 || v > 128 || !padded(b, 34+k+v) ||
		b[32+k] != 0 || b[33+k+v] != 0 {
		return false
	}
	key, val := b[32:32+k], b[33+k:33+k+v]
	if !plain(key) || !plain(val) {
		return false
	}
	if old, ok := out.Values[string(key)]; ok {
		if old != string(val) {
			return false
		}
		out.Repeats++
	}
	out.Values[string(key)] = string(val)
	return true
}

// Read accepts only the local metadata profile. Image content, reserved
// fields and opaque suffix data are outside this comparison.
func Read(data []byte) (Inventory, bool) {
	if len(data) == 0 || len(data) > 4096 {
		return Inventory{}, false
	}
	out := Inventory{Images: map[string]uint64{}, Values: map[string]string{}}
	for len(data) > 0 {
		if len(data) < 16 {
			return Inventory{}, false
		}
		tag, n := binary.BigEndian.Uint64(data), binary.BigEndian.Uint64(data[8:])
		if n%8 != 0 || n > uint64(len(data)-16) {
			return Inventory{}, false
		}
		b := data[:16+n]
		if tag == 0 {
			if !out.property(b) {
				return Inventory{}, false
			}
		} else if !out.image(tag, b) {
			return Inventory{}, false
		}
		data = data[16+n:]
	}
	return out, true
}
