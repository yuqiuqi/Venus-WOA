package main

import (
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func exercise(t *testing.T, command, answers string) (int, string) {
	t.Helper()
	var b bytes.Buffer
	rc := run(command, strings.NewReader(answers), &b)
	return rc, b.String()
}
func start(t *testing.T) {
	t.Helper()
	t.Chdir(t.TempDir())
	if rc, _ := exercise(t, "demo", ""); rc != 2 {
		t.Fatal(rc)
	}
}
func change(t *testing.T, name, from, to string) {
	t.Helper()
	p := filepath.Join(input, name)
	b, err := os.ReadFile(p)
	if err != nil || !strings.Contains(string(b), from) {
		t.Fatal(name, err)
	}
	if os.WriteFile(p, bytes.Replace(b, []byte(from), []byte(to), 1), 0600) != nil {
		t.Fatal(name)
	}
}

const yes = "\n\nREHEARSE ONLY\n"

func TestWalk(t *testing.T) {
	start(t)
	if rc, s := exercise(t, "resume", yes); rc != 0 || !strings.Contains(s, "NOT_TESTED") {
		t.Fatal(rc, s)
	}
	if rc, _ := exercise(t, "resume", yes); rc == 0 {
		t.Fatal("replayed completion")
	}
	if rc, s := exercise(t, "diagnose", ""); rc != 0 || !strings.Contains(s, "DISABLED") {
		t.Fatal(rc, s)
	}
}
func TestBlock(t *testing.T) {
	for _, v := range [][3]string{
		{"device.json", "venus", "haydn"}, {"device.json", "SM8350", "SM8450"},
		{"device.json", "PREVIEW", "RECOVERY"}, {"device.json", "NONE", "UNKNOWN"},
		{"manifest.json", "ARM64", "x64"}, {"manifest.json", "0.1.0", "0.1.1"},
		{"manifest.json", "base.txt", "evil.txt"}, {"base.txt", "base", "oops"},
		{"backup.txt", "synthetic", "bad"}, {"device.json", `"AvailableBytes":4096`, `"AvailableBytes":1`},
		{"device.json", "{", "{\"serial\":\"PRIVATE\","},
	} {
		t.Run(v[2], func(t *testing.T) {
			start(t)
			change(t, v[0], v[1], v[2])
			if rc, s := exercise(t, "resume", yes); rc != 1 || strings.Contains(s, "PRIVATE") {
				t.Fatal(rc, s)
			}
		})
	}
}
func TestIdentity(t *testing.T) {
	for _, ds := range [][]board{nil, {}, {target, target}, {{"venus", "SM8350", ""}}} {
		if identity(ds) {
			t.Fatal(ds)
		}
	}
	if !identity([]board{target}) {
		t.Fatal()
	}
}
func TestExpired(t *testing.T) {
	if fresh(100, 100+901) || fresh(100, 99) || !fresh(100, 100) || fresh(-1, time.Now().Unix()) {
		t.Fatal()
	}
}
func TestPauseAndConfirm(t *testing.T) {
	start(t)
	if rc, _ := exercise(t, "resume", "\n"); rc != 2 {
		t.Fatal(rc)
	}
	if rc, _ := exercise(t, "resume", "\nYES\n"); rc == 0 {
		t.Fatal("weak confirmation")
	}
	if rc, _ := exercise(t, "resume", yes); rc != 0 {
		t.Fatal(rc)
	}
}
func TestClosed(t *testing.T) {
	start(t)
	for _, cmd := range []string{"force", "install", "skip", "demo", "check"} {
		if rc, _ := exercise(t, cmd, yes); rc == 0 {
			t.Fatal(cmd)
		}
	}
	if err := os.Remove(filepath.Join(input, "backup.txt")); err != nil {
		t.Fatal(err)
	}
	if rc, _ := exercise(t, "resume", yes); rc == 0 {
		t.Fatal("missing backup")
	}
}
