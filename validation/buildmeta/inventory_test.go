package buildmeta

import (
	"bytes"
	"encoding/binary"
	"flag"
	"io"
	"os"
	"reflect"
	"strings"
	"testing"
)

var stock = flag.Bool("stock", false, "compare detached metadata on stdin")

// Independent synthetic fixtures. No authentication content or boot image.
func frame(tag byte, n int) []byte {
	b := make([]byte, n)
	b[7] = tag
	binary.BigEndian.PutUint64(b[8:], uint64(n-16))
	return b
}

func prop(key, val string) []byte {
	b := frame(0, (34+len(key)+len(val)+7)/8*8)
	b[23], b[31] = byte(len(key)), byte(len(val))
	copy(b[32:], key)
	copy(b[33+len(key):], val)
	return b
}

func fixture(tag byte) []byte {
	switch tag {
	case 1:
		b := frame(1, 192)
		b[107], b[111], b[115] = 3, 2, 4
		copy(b[180:], "lab")
		return b
	case 2:
		b := frame(2, 144)
		b[59], b[63], b[67] = 4, 4, 4
		copy(b[132:], "test")
		return b
	default:
		b := frame(4, 104)
		b[23], b[27] = 4, 8
		copy(b[92:], "meta")
		return b
	}
}

func reject(t *testing.T, b []byte) {
	t.Helper()
	if got, ok := Read(b); ok || !reflect.DeepEqual(got, Inventory{}) {
		t.Fatal("accepted invalid input")
	}
}

func named(n int) []byte {
	// Isolate the name bound with a fixed eight-byte opaque tail field.
	b := frame(4, (92+n+8+7)/8*8)
	b[23], b[27] = byte(n), 8
	copy(b[92:], strings.Repeat("a", n))
	return b
}

func TestProfile(t *testing.T) {
	for _, n := range []int{1, 64} {
		got, ok := Read(named(n))
		if !ok || got.Images[strings.Repeat("a", n)] != 4 {
			t.Fatal("partition name bound")
		}
	}
	a := prop("foo", "13")
	b := append(append(append(append(a, a...), fixture(1)...), fixture(2)...), fixture(4)...)
	got, ok := Read(b)
	if !ok || !reflect.DeepEqual(got.Images, map[string]uint64{"lab": 1, "test": 2, "meta": 4}) ||
		!reflect.DeepEqual(got.Values, map[string]string{"foo": "13"}) || got.Repeats != 1 {
		t.Fatal("inventory mismatch")
	}
	for _, n := range []int{1, 64} {
		if _, ok := Read(prop(strings.Repeat("a", n), strings.Repeat("v", 128))); !ok {
			t.Fatal("property bound")
		}
	}
}

func TestFaults(t *testing.T) {
	reject(t, named(65))
	reject(t, nil)
	unit := prop("k", strings.Repeat("v", 29))
	if got, ok := Read(bytes.Repeat(unit, 64)); !ok || got.Repeats != 63 {
		t.Fatal("full span")
	}
	reject(t, bytes.Repeat(unit, 65))
	reject(t, prop("k", strings.Repeat("x", 129)))
	short := prop("a", "1")[:39]
	short[15]--
	reject(t, short)
	reject(t, frame(0, 32))
	for _, i := range []int{23, 31} {
		b := prop("foo", "13")
		b[i] = 0
		reject(t, b)
	}
	for _, i := range []int{59, 132} {
		b := fixture(2)
		b[i] = 0
		reject(t, b)
	}
	b := prop("foo", "13")
	b[32] = 0
	reject(t, b)
	x := append(prop("food", "13"), make([]byte, 8)...)
	x[15] += 8
	reject(t, x)
	for _, b := range [][]byte{fixture(1), fixture(2), fixture(4), prop("foo", "13")} {
		for i := 0; i < len(b); i++ {
			reject(t, b[:i])
		}
		for i := 0; i < 16; i++ {
			for x := 1; x < 256; x++ {
				// A changed tag can describe another layout. Use an unknown tag below.
				if i == 7 {
					continue
				}
				b[i] ^= byte(x)
				reject(t, b)
				b[i] ^= byte(x)
			}
		}
		b[7] = 99
		reject(t, b)
	}
	for _, v := range []struct {
		tag    byte
		fields []int
	}{
		{1, []int{104, 108, 112, 119, 180, 191}},
		{2, []int{56, 60, 64, 71, 132}},
		{4, []int{20, 24, 31, 92}},
		{0, []int{16, 24, 32, 35, 36, 38, 39}},
	} {
		for _, i := range v.fields {
			b := fixture(v.tag)
			if v.tag == 0 {
				b = prop("foo", "13")
			}
			b[i] ^= 128
			reject(t, b)
		}
	}
	reject(t, frame(3, 16))
	for _, tag := range []byte{0, 1, 2, 4} {
		reject(t, frame(tag, 16))
	}
	reject(t, prop("", "v"))
	reject(t, prop("k", ""))
	reject(t, prop("01234567890123456789012345678901234567890123456789012345678901234", "v"))
	reject(t, append(prop("key", "13"), prop("key", "14")...))
	reject(t, append(fixture(1), fixture(1)...))
	reject(t, append(fixture(1), 0))
	reject(t, append(prop("key", "13"), make([]byte, 8)...))
}

func TestStock(t *testing.T) {
	if !*stock {
		t.Skip("private")
	}
	b, err := io.ReadAll(io.LimitReader(os.Stdin, 5545))
	if err != nil || len(b) != 5544 {
		t.Fatal("length")
	}
	for i, part := range [][]byte{b[:3648], b[3648:]} {
		got, ok := Read(part)
		want := []map[string]uint64{
			{"vbmeta_system": 4, "boot": 2, "dtbo": 2, "vendor_boot": 2, "mi_ext": 1, "odm": 1, "vendor": 1},
			{"product": 1, "system": 1, "system_ext": 1},
		}[i]
		if !ok || !reflect.DeepEqual(got.Images, want) || got.Repeats != []int{3, 2}[i] || len(got.Values) != []int{13, 9}[i] {
			t.Fatal("stock inventory")
		}
		versions := []map[string]string{
			{"boot": "13", "vendor": "13", "odm": "13", "mi_ext": "14"},
			{"product": "14", "system": "14", "system_ext": "14"},
		}[i]
		for name, version := range versions {
			if got.Values["com.android.build."+name+".os_version"] != version {
				t.Fatal("component version")
			}
		}
	}
}
