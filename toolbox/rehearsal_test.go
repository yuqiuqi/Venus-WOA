package main

import (
	"bytes"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

type timeoutReader struct{}

func (timeoutReader) Read([]byte) (int, error) { return 0, os.ErrDeadlineExceeded }

func TestInputTimeout(t *testing.T) {
	for _, prefix := range []string{"", "\n", "\n\n", "\n\nREHEARSE ONLY"} {
		t.Run(string(rune('A'+len(prefix))), func(t *testing.T) {
			start(t)
			r := io.MultiReader(strings.NewReader(prefix), timeoutReader{})
			if run("resume", r, io.Discard) != 2 {
				t.Fatalf("timeout accepted after %q", prefix)
			}
			s, ok := previous()
			if !ok || s.Next == "complete" {
				t.Fatal("lost pause")
			}
		})
	}
}

func TestGuardReasons(t *testing.T) {
	for _, reason := range []string{"identity", "payload", "space", "backup", "uncertain", "manifest", "screen"} {
		t.Run(reason, func(t *testing.T) {
			start(t)
			var d observation
			if !decode(read(input, "device.json"), &d) {
				t.Fatal()
			}
			switch reason {
			case "identity":
				change(t, "device.json", "venus", "haydn")
			case "payload":
				change(t, "base.txt", "base", "bad")
			case "space":
				t.Chdir(t.TempDir())
				d.Observed = 1794096000
				if !demo(d.Observed) {
					t.Fatal()
				}
				change(t, "device.json", `"AvailableBytes":4096`, `"AvailableBytes":0`)
			case "uncertain":
				change(t, "device.json", "NONE", "PARTIAL")
			case "backup":
				var b recovery
				if !decode(read(input, "recovery.json"), &b) {
					t.Fatal()
				}
				b.Captured -= 901
				if err := os.WriteFile(filepath.Join(input, "recovery.json"), encode(b), 0600); err != nil {
					t.Fatal(err)
				}
			case "manifest":
				m := approved()
				m.Files[1].Requires = ""
				if err := os.WriteFile(filepath.Join(input, "manifest.json"), encode(m), 0600); err != nil {
					t.Fatal(err)
				}
			case "screen":
				change(t, "device.json", "PREVIEW", "OTHER")
			}
			if _, got := inspect(d.Observed); got != reason {
				t.Fatalf("want %s got %s", reason, got)
			}
		})
	}
}

func TestPromptDisconnect(t *testing.T) {
	start(t)
	r := &onRead{func() {
		if err := os.Remove(filepath.Join(input, "device.json")); err != nil {
			t.Fatal(err)
		}
	}, strings.NewReader(yes)}
	if run("resume", r, io.Discard) != 1 {
		t.Fatal("disconnect accepted")
	}
}

func TestSyntheticStates(t *testing.T) {
	for _, test := range []struct {
		answers, want string
		rc            int
	}{
		{"", "screen", 2}, {"\n", "review", 2}, {"\n\n", "risk", 2}, {"\n\nYES\n", "risk", 2},
		{"\n\nREHEARSE ONLY", "risk", 2}, {"\r\n\r\nREHEARSE ONLY\r\n", "complete", 0}, {"\n\nREHEARSE ONLY\n", "complete", 0},
	} {
		t.Run(test.want, func(t *testing.T) {
			start(t)
			rc, out := exercise(t, "resume", test.answers)
			got, ok := previous()
			if !ok || rc != test.rc || got.Next != test.want {
				t.Fatalf("wrong transition %q", test.answers)
			}
			if rc == 0 && (strings.Count(out, "DISABLED") != 2 || !strings.Contains(out, "NOT_TESTED")) {
				t.Fatal("unsafe gates")
			}
		})
	}
}

func TestMutatedRecords(t *testing.T) {
	pristine := encode(observation{true, []board{target}, "PREVIEW", "NONE", 100, 4096})
	name := []byte("venus")
	start := bytes.Index(pristine, name)
	if start < 0 {
		t.Fatal("missing product")
	}
	for i := start; i < start+len(name); i++ {
		for bit := 0; bit < 8; bit++ {
			b := bytes.Clone(pristine)
			b[i] ^= 1 << bit
			var d observation
			if decode(b, &d) && identity(d.Devices) {
				t.Fatalf("offset=%d bit=%d", i, bit)
			}
		}
	}
}

func FuzzRecord(f *testing.F) {
	for _, s := range []string{"", "null", "{}", "{\"Synthetic\":true,\"Synthetic\":false}", "[", "\xff",
		string(encode(observation{true, []board{target}, "PREVIEW", "NONE", 100, 4096}))} {
		f.Add([]byte(s))
	}
	f.Fuzz(func(t *testing.T, b []byte) {
		if len(b) > limit {
			return
		}
		var d observation
		if decode(b, &d) && (!bytes.Equal(encode(d), b) || (identity(d.Devices) && !bytes.Contains(b, []byte(`"Product":"venus","SoC":"SM8350","Model":"Xiaomi Mi 11 standard"`)))) {
			t.Fatal("noncanonical")
		}
	})
}

func TestClockBoundary(t *testing.T) {
	start(t)
	var d observation
	if !decode(read(input, "device.json"), &d) {
		t.Fatal()
	}
	for _, age := range []int64{899, 900, 901} {
		_, reason := inspect(d.Observed + age)
		want := ""
		if age == 901 {
			want = "screen"
		}
		if got := remaining(d.Observed, d.Observed+age); got != map[int64]string{899: "Time remaining (seconds) = 1", 900: "Time remaining (seconds) = 0", 901: ""}[age] {
			t.Fatalf("age %d display %q", age, got)
		}
		if reason != want {
			t.Fatalf("age %d got %q want %q", age, reason, want)
		}
	}
}

func TestReplacementFailure(t *testing.T) {
	start(t)
	s, ok := previous()
	if !ok {
		t.Fatal()
	}
	path := filepath.Join(session, "checkpoint.json")
	if os.Remove(path) != nil || os.Mkdir(path, 0700) != nil {
		t.Fatal()
	}
	if save(s) {
		t.Fatal("replaced a directory")
	}
	entries, err := os.ReadDir(session)
	if err != nil || len(entries) != 1 || !entries[0].IsDir() || entries[0].Name() != "checkpoint.json" {
		t.Fatal("unexpected checkpoint residue")
	}
	if rc, _ := exercise(t, "resume", yes); rc != 1 {
		t.Fatal("resumed after replacement failure")
	}
}
