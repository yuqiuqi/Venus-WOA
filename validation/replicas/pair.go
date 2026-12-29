// Package replicas compares detached Android metadata envelopes. It never
// selects a copy, interprets extents or grants permission to use storage.
package replicas

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
)

// Record holds an immutable, complete detached structure and its byte offset
// within the same super partition. Ticket binds independently proven provenance.
type Record struct {
	Ticket, Offset uint64
	Complete       bool
	Data           []byte
}

type Outcome uint8

const (
	Unresolved Outcome = iota
	DifferentEnvelope
	SameEnvelope
)

func word(p []byte) uint32 { return binary.LittleEndian.Uint32(p) }

func digestOK(p []byte, i int) bool {
	var buf [256]byte
	copy(buf[:], p)
	clear(buf[i : i+32])
	return sha256.Sum256(buf[:len(p)]) == [32]byte(p[i:i+32])
}

// Compare checks geometry then metadata, primary before backup within each
// pair. Supply just the defined structure lengths, excluding slot padding.
func Compare(ticket uint64, slot uint32, records [4]Record) Outcome {
	for _, r := range records {
		if ticket == 0 || r.Ticket != ticket || !r.Complete {
			return Unresolved
		}
	}
	g := records[0].Data
	if records[0].Offset != 4096 || records[1].Offset != 8192 || len(g) != 52 || len(records[1].Data) != 52 ||
		!bytes.Equal(g, records[1].Data) || word(g) != 0x616c4467 || word(g[4:]) != 52 || !digestOK(g, 8) || word(g[48:]) != 4096 {
		return Unresolved
	}
	size, count := word(g[40:]), word(g[44:])
	if count < 2 || count > 3 || slot >= count || size < 512 || size > 1<<20 || size%512 != 0 {
		return Unresolved
	}
	for i, r := range records[2:] {
		pos := 12288 + uint64(size)*uint64(slot+uint32(i)*count)
		if r.Offset != pos || !envelope(r.Data, size) {
			return Unresolved
		}
	}
	if !bytes.Equal(records[2].Data, records[3].Data) {
		return DifferentEnvelope
	}
	return SameEnvelope
}

func envelope(m []byte, limit uint32) bool {
	if len(m) < 256 || len(m) > int(limit) || word(m) != 0x414c5030 || word(m[4:]) != 0x0002000a ||
		word(m[8:]) != 256 || word(m[44:]) != uint32(len(m)-256) || word(m[128:]) > 1 ||
		!bytes.Equal(m[132:256], make([]byte, 124)) || !digestOK(m[:256], 12) ||
		sha256.Sum256(m[256:]) != [32]byte(m[48:80]) {
		return false
	}
	// Require four contiguous nonempty packed tables in descriptor order.
	var used uint64
	for i, width := range [...]uint32{52, 24, 48, 64} {
		d := m[80+i*12:]
		n := word(d[4:])
		if uint64(word(d)) != used || n == 0 || word(d[8:]) != width {
			return false
		}
		used += uint64(n) * uint64(width)
	}
	return used == uint64(len(m)-256)
}

// Snapshot contains explicit observations of persistent UpdateState and HAL
// MergeStatus, independently attributed to the selected metadata slot context.
// A defaulted or inferred value must not have its Observed flag set.
type Snapshot struct {
	Ticket                      uint64
	Slot                        uint32
	UpdateObserved, HALObserved bool
	Update                      int32
	HAL                         string
}
type SnapshotResult uint8

const (
	Unknown SnapshotResult = iota
	Conflict
	Pending
	Failed
	ReportedNone
)

// Classify compares two reported labels only. Even ReportedNone cannot
// establish snapshot absence, a stable mapping, or recovery readiness.
func Classify(ticket uint64, slot uint32, s Snapshot) SnapshotResult {
	if ticket == 0 || s.Ticket != ticket || slot > 2 || s.Slot != slot || !s.UpdateObserved || !s.HALObserved ||
		(s.HAL != "NONE" && s.HAL != "MERGING" && s.HAL != "SNAPSHOTTED") {
		return Unknown
	}
	expected, result := "NONE", Pending
	switch s.Update {
	case 0:
		result = ReportedNone
	case 1, 4, 5:
	case 2:
		expected = "SNAPSHOTTED"
	case 3:
		expected = "MERGING"
	case 6:
		expected, result = "MERGING", Failed
	default:
		return Unknown
	}
	if s.HAL != expected {
		return Conflict
	}
	return result
}
