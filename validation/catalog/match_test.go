package catalog

import (
	"bytes"
	"encoding/binary"
	"flag"
	"io"
	"os"
	"testing"
)

var projection = flag.Bool("projection", false, "detached template comparison on stdin")
var order = binary.LittleEndian

type trial struct {
	last    uint64
	p, b, w Observation
}

func (x trial) result() PairResult { return CompareLayout(7, x.last, x.p, x.b, x.w) }

// Two sparse entries in reverse Windows order. No complete disk or MBR.
func example(last uint64) trial {
	h, a := sample()
	clear(a)
	h[56] = 31
	order.PutUint64(h[24:], 1)
	order.PutUint64(h[32:], last)
	order.PutUint64(h[40:], 6)
	order.PutUint64(h[48:], last-5)
	order.PutUint64(h[72:], 2)
	w := make([]byte, 48+2*144)
	w[0], w[4], w[8], w[40] = 1, 2, 31, 32
	order.PutUint64(w[24:], 6*4096)
	order.PutUint64(w[32:], (last-10)*4096)
	for j := range 2 {
		i := j * 31 * 128
		r := a[i : i+128]
		r[0], r[31], r[55], r[56] = 2, byte(4+j), 16, byte('a'+j)
		start, end := uint64(6), uint64(6)
		if j == 1 {
			start, end = 7, last-5
		}
		order.PutUint64(r[32:], start)
		order.PutUint64(r[40:], end)
		s := w[48+(1-j)*144:]
		s[0], s[24] = 1, byte(j+1)
		order.PutUint64(s[8:], start*4096)
		order.PutUint64(s[16:], (end+1)*4096-start*4096)
		s[32], s[63], s[71], s[72] = 2, byte(4+j), 16, byte('a'+j)
	}
	seal(h, a, 32)
	back := bytes.Clone(h)
	order.PutUint64(back[24:], last)
	order.PutUint64(back[32:], 1)
	order.PutUint64(back[72:], last-4)
	seal(back, a, 32)
	return trial{last, Observation{7, 0, append(h, a...)}, Observation{7, 0, append(back, a...)}, Observation{7, 0, w}}
}

func deny(t *testing.T, x trial) {
	t.Helper()
	if x.result() != Unresolved {
		t.Fatal("accepted unmatched pair")
	}
}

func TestPair(t *testing.T) {
	// One usable block and one active partition, then no active entries.
	one := example(11)
	for _, o := range []*Observation{&one.p, &one.b} {
		clear(o.Data[4096+128:])
		seal(o.Data[:4096], o.Data[4096:], 32)
	}
	copy(one.w.Data[48:192], one.w.Data[192:])
	one.w.Data = one.w.Data[:192]
	one.w.Data[4] = 1
	if one.result() != Agreement {
		t.Fatal("lost minimum pair")
	}
	for _, o := range []*Observation{&one.p, &one.b} {
		clear(o.Data[4096:])
		seal(o.Data[:4096], o.Data[4096:], 32)
	}
	one.w.Data = one.w.Data[:48]
	one.w.Data[4] = 0
	deny(t, one)

	for _, last := range []uint64{12, 40, 1 << 32, 1<<51 - 2} {
		x := example(last)
		if x.result() != Agreement {
			t.Fatal("lost consistent pair")
		}
		for _, o := range []*Observation{&x.p, &x.b} {
			o.Data[4096+128+56] = 1
			seal(o.Data[:4096], o.Data[4096:], 32)
		}
		if x.result() != UnusedResidue {
			t.Fatal("lost residue")
		}
	}
	deny(t, example(1<<51-1))
	x := example(40)
	if CompareLayout(0, 40, Observation{Data: x.p.Data}, Observation{Data: x.b.Data}, Observation{Data: x.w.Data}) != Unresolved {
		t.Fatal("zero ticket")
	}
	for i := range 3 {
		x := example(40)
		r := []*Observation{&x.p, &x.b, &x.w}[i]
		r.Ticket += 1 << 32
		deny(t, x)
		r.Ticket = 7
		r.Status = 1
		deny(t, x)
		r.Status = 0
		d := r.Data
		for _, n := range []int{0, 1, 47, 48, len(d) - 1, len(d) + 1} {
			r.Data = append(bytes.Clone(d), 0)[:n]
			deny(t, x)
		}
	}
}

func TestPairHeaders(t *testing.T) {
	x := example(40)
	x.last++
	deny(t, x)
	for _, backup := range []bool{false, true} {
		for _, i := range []int{16, 24, 32, 40, 48, 56, 72, 4096} {
			x := example(40)
			d := x.p.Data
			if backup {
				d = x.b.Data
			}
			d[i] ^= 1
			if i != 16 {
				seal(d[:4096], d[4096:], 32)
			}
			deny(t, x)
		}
	}
	x = example(40)
	seal(x.b.Data[:4096], x.b.Data[4096:], 64)
	deny(t, x)
	x = example(40)
	x.b.Data[4096+128+56] = 1
	seal(x.b.Data[:4096], x.b.Data[4096:], 32)
	deny(t, x)
}

func TestPairIdentity(t *testing.T) {
	// Both raw copies agree. Mode 8 leaves distinct Windows IDs.
	for mode := range 9 {
		x := example(40)
		w := x.w.Data
		for _, o := range []*Observation{&x.p, &x.b} {
			h, a := o.Data[:4096], o.Data[4096:]
			second := a[31*128:]
			switch mode {
			case 0:
				h[56], w[8] = 0, 0
			case 1:
				a[31], w[192+63] = 0, 0
			case 2:
				second[31], w[48+63] = 4, 4
			case 8:
				second[31] = 4
			case 3:
				second[32] = 6
				order.PutUint64(w[56:], 6*4096)
				order.PutUint64(w[64:], 30*4096)
			case 4:
				a[32], a[40] = 5, 5
				order.PutUint64(w[200:], 5*4096)
			case 5:
				second[40] = 36
				order.PutUint64(w[64:], 30*4096)
			case 7:
				a[48] = 8
				w[192+64] = 8
			case 6:
				a[40] = 5
				order.PutUint64(w[208:], 0)
			}
			seal(h, a, 32)
		}
		deny(t, x)
	}
}

func TestPairWindows(t *testing.T) {
	for _, i := range []int{0, 4, 8, 24, 32, 40, 48, 56, 64, 76, 80, 96, 112, 120, 335} {
		x := example(40)
		x.w.Data[i] ^= 1
		deny(t, x)
	}
	x := example(40)
	order.PutUint64(x.w.Data[32:], (35-6)*4096)
	deny(t, x)
	x = example(40)
	x.w.Data[72] = 0
	deny(t, x)
	x.w.Data[72] = 1
	deny(t, x)
	x = example(40)
	copy(x.w.Data[192:], x.w.Data[48:192])
	deny(t, x)
	x = example(40)
	x.w.Data[4] = 1
	x.w.Data = x.w.Data[:192]
	deny(t, x)
	x = example(40)
	x.w.Data[4] = 0
	x.w.Data = x.w.Data[:48]
	deny(t, x)
	x = example(40)
	order.PutUint32(x.w.Data[4:], 1<<31|2)
	deny(t, x)
}

func TestLayoutProjection(t *testing.T) {
	if !*projection {
		t.Skip("private projection")
	}
	for _, last := range []uint64{2186, 1348, 6660} {
		var size [4]byte
		if _, err := io.ReadFull(os.Stdin, size[:]); err != nil {
			t.Fatal("frame")
		}
		n := order.Uint32(size[:])
		if n > 48+96*144 {
			t.Fatal("length")
		}
		x := trial{last, Observation{7, 0, make([]byte, 20480)}, Observation{7, 0, make([]byte, 20480)}, Observation{7, 0, make([]byte, n)}}
		for _, s := range []Observation{x.p, x.b, x.w} {
			if _, err := io.ReadFull(os.Stdin, s.Data); err != nil {
				t.Fatal("span")
			}
		}
		if x.result() != UnusedResidue {
			t.Fatal("projection")
		}
		x.w.Data[8] ^= 1
		deny(t, x)
	}
	if _, err := io.ReadFull(os.Stdin, make([]byte, 1)); err != io.EOF {
		t.Fatal("trailing")
	}
}
