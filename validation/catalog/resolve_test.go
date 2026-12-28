package catalog

import (
	"flag"
	"io"
	"os"
	"testing"
)

var stage = flag.Bool("stage", false, "compare pinned offline fragments")

func TestSources(t *testing.T) {
	for i := 0; i < 256; i++ {
		var sources [4]string
		seen := map[string]bool{}
		bad := false
		for j := range sources {
			sources[j] = []string{"", "_a", "_b", "x"}[(i>>(2*j))&3]
			if s := sources[j]; s != "" {
				seen[s] = true
				bad = bad || s == "x"
			}
		}
		want := ""
		if !bad && len(seen) == 1 {
			for x := range seen {
				want = x
			}
		}
		if suffix(sources) != want {
			t.Fatalf("source disagreement %d", i)
		}
	}
}

func TestProjection(t *testing.T) {
	var inventory [6]Summary
	inputs := [4]string{"", "", "", "_b"}
	for i := range inventory {
		if got, ok := Project(inventory, [4]string{"_a"}); ok || got != [5]byte{} {
			t.Fatal("incomplete groups")
		}
		inventory[i].Labels = map[string]uint64{"vendor_a": 4096, "vendor_boot_b": 1, "system_bak": 2}
	}
	if _, ok := Project(inventory, [4]string{}); ok {
		t.Fatal("empty source")
	}
	stems := []string{"vbmeta", "boot", "system", "vendor", "dtbo"}
	for i, stem := range stems {
		for mask := 0; mask < 64; mask++ {
			var want [5]byte
			want[i] = byte(mask)
			for j, g := range inventory {
				delete(g.Labels, stem+"_b")
				if mask&(1<<j) != 0 {
					g.Labels[stem+"_b"] = 0
				}
			}
			if got, ok := Project(inventory, inputs); !ok || got != want {
				t.Fatalf("projection %s %d", stem, mask)
			}
		}
		for _, g := range inventory {
			delete(g.Labels, stem+"_b")
		}
	}
	got, ok := Project(inventory, [4]string{"_a"})
	if !ok || got != [5]byte{0, 0, 0, 63, 0} {
		t.Fatal("projection A")
	}
}

func TestStage(t *testing.T) {
	if !*stage {
		t.Skip("private")
	}
	const n = 20480
	data, err := io.ReadAll(io.LimitReader(os.Stdin, 12*n+1))
	if err != nil || len(data) != 12*n {
		t.Fatal("length")
	}
	var inventory [6]Summary
	for j, i := range []int{0, 1, 2, 5, 7, 8} {
		b := data[i*n : (i+1)*n]
		g, ok := Inspect(b[:4096], b[4096:])
		if !ok {
			t.Fatal("fragment")
		}
		inventory[j] = g
	}
	for _, s := range []string{"_a", "_b"} {
		got, ok := Project(inventory, [4]string{"", "", s})
		if !ok || got != [5]byte{16, 16, 0, 0, 16} {
			t.Fatal("stock projection")
		}
	}
}
