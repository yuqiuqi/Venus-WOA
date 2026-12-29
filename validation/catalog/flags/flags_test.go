package flags

import (
	"encoding/binary"
	"hash/crc32"
	"testing"

	"venus.example/catalog"
)

type fixture struct{ p, b, w catalog.Observation }

func (f fixture) check(t *testing.T, want Pair) {
	t.Helper()
	if got := Compare(91, 100, f.p, f.b, f.w); got != want {
		t.Fatalf("flags got %+v want %+v", got, want)
	}
}

// Detached synthetic fragments only. B precedes A in GPT and follows A in Windows.
func example(a, b byte, names [3]string, residue bool) fixture {
	le := binary.LittleEndian
	arrays := make([]byte, 16384)
	w := make([]byte, 48+3*144)
	w[0], w[4], w[8], w[40] = 1, 3, 33, 96
	le.PutUint64(w[24:], 6*4096)
	le.PutUint64(w[32:], 90*4096)
	for i, index := range []int{95, 1, 0} {
		e := arrays[index*128:][:128]
		e[0], e[31] = 7, byte(10+i)
		e[32], e[40] = byte(6+i), byte(6+i)
		// Neighboring bytes differ from the status byte.
		e[48], e[54], e[55] = 1, []byte{a, b, 255}[i], 0xe0
		for j, c := range names[i] {
			e[56+2*j] = byte(c)
		}
		r := w[48+144*i:][:144]
		r[0], r[24] = 1, byte(i+5)
		le.PutUint64(r[8:], uint64(6+i)*4096)
		le.PutUint64(r[16:], 4096)
		copy(r[32:64], e[:32])
		copy(r[64:], e[48:])
	}
	if residue {
		arrays[128*2+56] = 1
	}
	record := func(at, other, entries byte) catalog.Observation {
		h := make([]byte, 4096)
		copy(h, "EFI PART")
		h[10], h[12] = 1, 92
		h[24], h[32], h[40], h[48], h[56], h[72], h[80], h[84] = at, other, 6, 95, 33, entries, 96, 128
		le.PutUint32(h[88:], crc32.ChecksumIEEE(arrays[:96*128]))
		le.PutUint32(h[16:], crc32.ChecksumIEEE(h[:92]))
		return catalog.Observation{Ticket: 91, Data: append(h, arrays...)}
	}
	return fixture{record(1, 100, 2), record(100, 1, 96), catalog.Observation{Ticket: 91, Data: w}}
}

var labels = [3]string{"boot_a", "boot_b", "vendor_boot_a"}

func TestFlags(t *testing.T) {
	// Independent arithmetic oracle, including both active and neither active.
	decode := func(x int) State { return State{byte(x), x/4%2 == 1, x/64%2 == 1, x >= 128} }
	for a := range 256 {
		for _, b := range []int{a, 255 - a} {
			example(byte(a), byte(b), labels, false).check(t, Pair{Compared: true, A: decode(a), B: decode(b)})
		}
	}
}

func TestNames(t *testing.T) {
	for _, names := range [][3]string{
		{"boot_abak", "boot_b", "x"}, {"boot_a", "boot_bbak", "x"},
		{"boot_a", "boot_b", "boot_abak"}, {"boot_a", "boot_b", "boot_bbak"},
		{"boot_a", "boot_b", "boot_a"}, {"boot", "boot_b", "vendor_boot_a"},
		{"boot_a", "BOOT_B", "boot_b2"}, {"boot_a1", "boot_b", "boot_a-bak"},
	} {
		example(4, 64, names, false).check(t, Pair{})
	}
}

func TestBinding(t *testing.T) {
	example(4, 64, labels, true).check(t, Pair{})
	for _, damage := range []func(*fixture){
		func(f *fixture) { f.p.Ticket += 1 << 32 },
		func(f *fixture) { f.b.Status = 1 },
		func(f *fixture) { f.w.Data[48+70] ^= 4 },
		func(f *fixture) { f.w.Data[48+144+70] ^= 128 },
		func(f *fixture) { f.b.Data[4096+128+54] ^= 64 },
		func(f *fixture) { f.p.Data = nil },
		func(f *fixture) { f.w.Data = f.w.Data[:48] },
	} {
		f := example(4, 64, labels, false)
		damage(&f)
		f.check(t, Pair{})
	}
}
func TestPriority(t *testing.T) {
	// First-active and strict running maximum under all two-slot permutations.
	for a := range 8 {
		for b := range 8 {
			first, best, priority := -1, -1, 0
			for i, x := range []int{a, b} {
				if x < 4 {
					continue
				}
				if first < 0 {
					first = i
				}
				if x-4 > priority {
					best, priority = i, x-4
				}
			}
			want := Pair{Compared: true, A: State{Raw: byte(a), Active: a >= 4}, B: State{Raw: byte(b), Active: b >= 4},
				PriorityConflict: best >= 0 && first != best}
			example(byte(a), byte(b), labels, false).check(t, want)
		}
	}
	example(0xfd, 0x47, labels, false).check(t, Pair{true, State{0xfd, true, true, true}, State{0x47, true, true, false}, true})
}
func TestOrder(t *testing.T) {
	f := example(0x0f, 0x3f, labels, false)
	expected := Pair{true, State{0x0f, true, false, false}, State{0x3f, true, false, false}, false}
	for _, j := range []int{1, 2, 1, 2, 1, 2} {
		w := f.w.Data[48:]
		for i := range 144 {
			w[i], w[j*144+i] = w[j*144+i], w[i]
		}
		f.check(t, expected)
	}
}
