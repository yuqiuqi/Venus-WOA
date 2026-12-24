package main

import (
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

type onRead struct {
	f func()
	r io.Reader
}

func (r *onRead) Read(b []byte) (int, error) {
	if r.f != nil {
		r.f()
		r.f = nil
	}
	return r.r.Read(b)
}
func TestRecheckAfterPrompt(t *testing.T) {
	start(t)
	r := &onRead{func() { change(t, "device.json", "PREVIEW", "OTHER") }, strings.NewReader(yes)}
	if run("resume", r, io.Discard) != 1 {
		t.Fatal("acknowledgment replaced evidence")
	}
}
func TestEvidence(t *testing.T) {
	for _, key := range []string{"future", "expired", "changed", "multiple", "empty", "duplicate", "too large", "forged", "tamper", "lost", "dependency", "hash", "restored"} {
		t.Run(key, func(t *testing.T) {
			start(t)
			p := filepath.Join(input, "device.json")
			var d observation
			if !decode(read(input, "device.json"), &d) {
				t.Fatal()
			}
			put := func(path string, b []byte) {
				if err := os.WriteFile(path, b, 0600); err != nil {
					t.Fatal(err)
				}
			}
			switch key {
			case "future":
				d.Observed += 1000
				put(p, encode(d))
			case "expired":
				d.Observed -= 1000
				put(p, encode(d))
			case "changed":
				d.AvailableBytes++
				put(p, encode(d))
			case "multiple":
				d.Devices = append(d.Devices, target)
				put(p, encode(d))
			case "empty":
				d.Devices = nil
				put(p, encode(d))
			case "duplicate":
				change(t, "device.json", "{", "{\"Synthetic\":true,")
			case "too large":
				put(p, make([]byte, limit+1))
			case "forged":
				s, _ := previous()
				s.Next = "install"
				put(filepath.Join(session, "checkpoint.json"), encode(s))
			case "tamper":
				put(filepath.Join(session, "checkpoint.json"), []byte("{"))
			case "lost":
				if err := os.Remove(filepath.Join(session, "checkpoint.json")); err != nil {
					t.Fatal(err)
				}
			case "dependency":
				change(t, "manifest.json", "base.txt@", "other.txt@")
			case "hash":
				change(t, "manifest.json", approved().Files[0].SHA256, strings.Repeat("0", 64))
			case "restored":
				change(t, "restored.txt", "sample", "bad")
			}
			if rc, _ := exercise(t, "resume", yes); rc != 1 {
				t.Fatal(key, rc)
			}
		})
	}
}
func TestUserFixtureAndContracts(t *testing.T) {
	t.Chdir(t.TempDir())
	if !demo(time.Now().Unix()) {
		t.Fatal()
	}
	if rc, _ := exercise(t, "check", yes); rc != 0 {
		t.Fatal(rc)
	}
	rc, text := exercise(t, "contracts", "")
	var got []step
	if rc != 0 || !decode([]byte(text), &got) || len(got) != 10 {
		t.Fatal()
	}
	for _, s := range got[7:] {
		if s.Kind != "disabled" {
			t.Fatal(s)
		}
	}
}
func TestNoLinks(t *testing.T) {
	start(t)
	p := filepath.Join(input, "backup.txt")
	if err := os.Remove(p); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink("restored.txt", p); err != nil {
		t.Fatal(err)
	}
	if rc, _ := exercise(t, "resume", yes); rc != 1 {
		t.Fatal(rc)
	}
}
func TestDiagnosticPrivacy(t *testing.T) {
	start(t)
	change(t, "device.json", "venus", "PRIVATE")
	rc, s := exercise(t, "diagnose", "")
	if rc != 1 || strings.Contains(s, "PRIVATE") || strings.Contains(s, "Digest") {
		t.Fatal(rc, s)
	}
}
