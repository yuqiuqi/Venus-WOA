package catalog

import (
	"encoding/binary"
	"flag"
	"io"
	"os"
	"testing"
)

var reference = flag.Bool("reference", false, "check detached stock fragments on stdin")

func checksum(b []byte) uint32 {
	c := uint32(0xffffffff)
	for _, v := range b {
		c ^= uint32(v)
		for range 8 {
			if c&1 != 0 {
				c = c>>1 ^ 0xedb88320
			} else {
				c >>= 1
			}
		}
	}
	return ^c
}

func seal(h, a []byte, n int) {
	le := binary.LittleEndian
	le.PutUint32(h[80:], uint32(n))
	le.PutUint32(h[88:], checksum(a[:128*n]))
	clear(h[16:20])
	le.PutUint32(h[16:], checksum(h[:92]))
}

// Only detached fields used by the parser. No usable disk or partition table.
func sample() ([]byte, []byte) {
	h, a := make([]byte, 4096), make([]byte, 16384)
	copy(h, "EFI PART")
	h[10] = 1
	h[12] = 92
	h[84] = 128
	a[0] = 1
	a[32] = 12
	a[40] = 12
	a[56] = 'x'
	a[128+56] = 'y'
	seal(h, a, 32)
	return h, a
}

func reject(t *testing.T, h, a []byte) {
	t.Helper()
	if got, ok := Inspect(h, a); ok || got.Labels != nil || got.Residue != 0 || got.Descending != 0 {
		t.Fatal("accepted malformed input")
	}
}

func TestProfile(t *testing.T) {
	for _, n := range []int{32, 64, 96} {
		h, a := sample()
		last := a[(n-1)*128 : n*128]
		last[15], last[32], last[40], last[56] = 1, 15, 14, 'z'
		seal(h, a, n)
		got, ok := Inspect(h, a)
		size, found := got.Labels["z"]
		if !found || size != 0 || got.Descending != 1 {
			t.Fatal("missing final record")
		}
		if !ok || len(got.Labels) != 2 || got.Labels["x"] != 4096 || got.Residue != 1 {
			t.Fatal("profile mismatch")
		}
	}
}

func TestBounds(t *testing.T) {
	h, a := sample()
	for i := 0; i < len(h); i++ {
		reject(t, h[:i], a)
	}
	for i := 0; i < len(a); i++ {
		reject(t, h, a[:i])
	}
	reject(t, append(h, 0), a)
	reject(t, h, append(a, 0))
}

func TestCRC(t *testing.T) {
	h, a := sample()
	for _, b := range [][]byte{h[:92], a[:4096]} {
		for i := range b {
			b[i] ^= 1
			reject(t, h, a)
			b[i] ^= 1
		}
	}
}

func TestFields(t *testing.T) {
	for _, i := range []int{0, 8, 12, 20, 84, 92, 4095} {
		h, a := sample()
		h[i] ^= 1
		seal(h, a, 32)
		reject(t, h, a)
	}
	for _, n := range []int{0, 31, 33, 128} {
		h, a := sample()
		seal(h, a, n)
		reject(t, h, a)
	}
	for _, i := range []int{56, 57, 58, 4096, 16383} {
		h, a := sample()
		a[i] = 1
		seal(h, a, 32)
		reject(t, h, a)
	}
	h, a := sample()
	clear(a[56:128])
	seal(h, a, 32)
	reject(t, h, a)
	h, a = sample()
	a[60] = 'z'
	seal(h, a, 32)
	reject(t, h, a)
	h, a = sample()
	for i := 56; i < 128; i += 2 {
		a[i] = 'z'
	}
	seal(h, a, 32)
	reject(t, h, a)
	h, a = sample()
	copy(a[128:], a[:128])
	seal(h, a, 32)
	reject(t, h, a)
}

func TestExtent(t *testing.T) {
	h, a := sample()
	a[40] = 11
	seal(h, a, 32)
	got, ok := Inspect(h, a)
	if !ok || got.Descending != 1 || len(got.Labels) != 1 || got.Labels["x"] != 0 {
		t.Fatal("missed descending extent")
	}
	a[40] = 10
	seal(h, a, 32)
	reject(t, h, a)
	clear(a[32:48])
	binary.LittleEndian.PutUint64(a[40:], 1<<52-1)
	seal(h, a, 32)
	reject(t, h, a)
	binary.LittleEndian.PutUint64(a[40:], 1<<52-2)
	seal(h, a, 32)
	if got, ok := Inspect(h, a); !ok || got.Labels["x"] != ^uint64(4095) {
		t.Fatal("size boundary")
	}
}

func TestReference(t *testing.T) {
	if !*reference {
		t.Skip("stock prefix not supplied")
	}
	const record = 4096 + 16384
	data, err := io.ReadAll(io.LimitReader(os.Stdin, 12*record+1))
	if err != nil || len(data) != 12*record {
		t.Fatal("reference length")
	}
	all := map[string][]int{}
	for i, group := range []int{0, 1, 2, 2, 2, 3, 3, 4, 5, 5, 5, 5} {
		b := data[i*record : (i+1)*record]
		got, ok := Inspect(b[:4096], b[4096:])
		if !ok || len(got.Labels) != []int{34, 2, 2, 5, 71, 6}[group] {
			t.Fatal("reference shape")
		}
		if group == 0 {
			size, found := got.Labels["userdata"]
			if !found || size != 0 || got.Descending != 1 || got.Residue != 0 || got.Labels["super"] != 9126805504 {
				t.Fatal("reference unresolved")
			}
		} else if got.Descending != 0 || got.Residue != 1 {
			t.Fatal("reference residue")
		}
		if group == 4 {
			for _, suffix := range []string{"_a", "_b"} {
				if got.Labels["boot"+suffix] != 201326592 || got.Labels["vendor_boot"+suffix] != 100663296 {
					t.Fatal("reference size")
				}
			}
		}
		if i == []int{0, 1, 2, 5, 7, 8}[group] {
			for name := range got.Labels {
				all[name] = append(all[name], group)
			}
		}
	}
	pairs := 0
	for name, groups := range all {
		if len(groups) > 1 && name != "splash" && name != "logdump" {
			t.Fatal("unexpected collision")
		}
		if len(name) > 2 && name[len(name)-2:] == "_b" && len(all[name[:len(name)-2]+"_a"]) == 0 {
			t.Fatal("unpaired B")
		}
		if len(name) > 2 && name[len(name)-2:] == "_a" {
			if len(all[name[:len(name)-2]+"_b"]) == 0 {
				t.Fatal("missing counterpart")
			}
			pairs++
		}
	}
	if len(all) != 118 || pairs != 28 {
		t.Fatal("label inventory")
	}
	for _, name := range []string{"splash", "logdump"} {
		g := all[name]
		if len(g) != 2 || g[0] != 0 || g[1] != 4 {
			t.Fatal("missing collision")
		}
	}
}
