// All fixtures are local text. Nothing here discovers or communicates with hardware.
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
)

const (
	version = "0.1.0-preview.1"
	input   = "venus-input"
	session = "venus-session"
	base    = "synthetic base for venus\n"
	child   = "synthetic layout exercise\n"
	backup  = "synthetic restore sample for venus\n"
	limit   = 8192
)

type board struct{ Product, SoC, Model string }

var target = board{"venus", "SM8350", "Xiaomi Mi 11 standard"}

type observation struct {
	Synthetic           bool
	Devices             []board
	Screen, PriorAction string
	Observed            int64
	AvailableBytes      int64
}
type artifact struct {
	Name, Version, Requires, SHA256 string
}
type manifest struct {
	Synthetic             bool
	Board                 board
	Architecture, Version string
	Files                 []artifact
}
type recovery struct {
	Board                    board
	Captured                 int64
	BackupHash, RestoredHash string
}
type state struct {
	Version, InputDigest, Next string
}

func digest(b []byte) string { return fmt.Sprintf("%x", sha256.Sum256(b)) }
func encode(v any) []byte {
	b, err := json.Marshal(v)
	if err != nil {
		panic("invalid internal schema")
	}
	return append(b, '\n')
}
func approved() manifest {
	return manifest{true, target, "ARM64", version, []artifact{
		{"base.txt", version, "", digest([]byte(base))},
		{"layout.txt", version, "base.txt@" + version, digest([]byte(child))},
	}}
}
func identity(ds []board) bool    { return len(ds) == 1 && ds[0] == target }
func fresh(stamp, now int64) bool { return stamp > 0 && now >= stamp && now-stamp <= 900 }
func directory(name string) bool {
	info, err := os.Lstat(name)
	return err == nil && info.IsDir() && info.Mode()&os.ModeSymlink == 0
}

// Only fixed basenames inside a private local working directory are used.
func read(folder, name string) []byte {
	if !directory(folder) {
		return nil
	}
	path := filepath.Join(folder, name)
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() || info.Size() > limit {
		return nil
	}
	f, err := os.Open(path)
	if err != nil {
		return nil
	}
	defer f.Close()
	cur, err := f.Stat()
	if err != nil || !os.SameFile(info, cur) {
		return nil
	}
	b, err := io.ReadAll(io.LimitReader(f, limit+1))
	if err != nil || len(b) > limit || int64(len(b)) != info.Size() {
		return nil
	}
	return b
}

// Canonical round trip also rejects duplicate keys, extra fields and ambiguous casing.
func decode(b []byte, v any) bool {
	return json.Unmarshal(b, v) == nil && bytes.Equal(encode(v), b)
}
func demo(now int64) bool {
	if os.Mkdir(input, 0700) != nil {
		return false
	}
	h := digest([]byte(backup))
	files := map[string][]byte{
		"device.json":   encode(observation{true, []board{target}, "PREVIEW", "NONE", now, 4096}),
		"manifest.json": encode(approved()), "base.txt": []byte(base), "layout.txt": []byte(child),
		"backup.txt": []byte(backup), "restored.txt": []byte(backup),
		"recovery.json": encode(recovery{target, now, h, h}),
	}
	for name, b := range files {
		f, e := os.OpenFile(filepath.Join(input, name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
		if e != nil {
			return false
		}
		_, e = f.Write(b)
		if f.Close() != nil || e != nil {
			return false
		}
	}
	return true
}
func inspect(now int64) (string, string) {
	raw := read(input, "device.json")
	var d observation
	if !decode(raw, &d) || !d.Synthetic || !identity(d.Devices) {
		return "", "identity"
	}
	if d.PriorAction != "NONE" {
		return "", "uncertain"
	}
	if d.Screen != "PREVIEW" || !fresh(d.Observed, now) {
		return "", "screen"
	}
	m := approved()
	if !bytes.Equal(read(input, "manifest.json"), encode(m)) {
		return "", "manifest"
	}
	// The compiled allowlist fixes dependency order, versions and architecture.
	need := int64(1024) // Synthetic workspace allowance.
	for _, item := range m.Files {
		b := read(input, item.Name)
		if digest(b) != item.SHA256 {
			return "", "payload"
		}
		need += int64(len(b))
	}
	if d.AvailableBytes < need {
		return "", "space"
	}
	h := digest([]byte(backup))
	if !bytes.Equal(read(input, "recovery.json"), encode(recovery{target, d.Observed, h, h})) ||
		digest(read(input, "backup.txt")) != h || digest(read(input, "restored.txt")) != h {
		return "", "backup"
	}
	// All other input bytes must match compiled constants or this observation.
	return digest(raw), ""
}
