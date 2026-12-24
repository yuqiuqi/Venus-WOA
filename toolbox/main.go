// Venus Toolbox is a synthetic walkthrough. It has no device backend.
package main

import (
	"bufio"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"time"
)

type step struct{ ID, Kind, Instruction, Expected string }

var steps = []step{
	{"identity", "check", "One synthetic Xiaomi Mi 11 standard", "venus / SM8350"},
	{"files", "check", "Approved preview and dependencies", "ARM64 and exact SHA-256"},
	{"space", "check", "Check the mock workspace", "payload bytes plus 1024"},
	{"backup", "check", "Compare backup and restored text", "matching approved samples"},
	{"screen", "pause", "On the simulated phone card below, look for PREVIEW. Leave your phone disconnected. Press Enter.", ""},
	{"review", "pause", "Review the plan. Only local text is checked. Installation would require independent release approval. Press Enter.", ""},
	{"risk", "pause", "Real changes could erase data. Type REHEARSE ONLY to acknowledge this simulation.", "REHEARSE ONLY"},
	{"install", "disabled", "Installation and all hardware changes", "DISABLED"},
	{"rollback", "disabled", "Recovery would need verified stock evidence and separate approval. No retry.", "DISABLED"},
	{"acceptance", "disabled", "Future read-only checks require independent hardware results.", "NOT_TESTED"},
}
var fixes = map[string]string{
	"identity":  "Use one canonical simulated Venus board. No other board or extra fields are allowed.",
	"uncertain": "Possible prior action. Stop. Preserve evidence and request a recovery review. Never retry.",
	"screen":    "Expected a PREVIEW observation at most 15 minutes old. Check the clock and use a fresh simulation.",
	"manifest":  "Use the approved ARM64 preview manifest with its exact dependency order and versions.",
	"payload":   "A required text sample is missing or changed. Restore the approved samples.",
	"space":     "The simulated workspace is too small. No real disk capacity was measured.",
	"backup":    "Provide matching backup, restored text and recovery evidence for this observation.",
	"state":     "Session missing, changed, complete or unsafe. Preserve it. Use a new empty folder for a separate demo.",
	"pause":     "Paused. Resume repeats all checks and prompts. Time runs from the original observation, never from pause.",
	"usage":     "Choose demo, check, resume, diagnose or contracts. No other options are supported.",
}

func validNext(id string) bool {
	return id == "screen" || id == "review" || id == "risk" || id == "complete"
}
func previous() (state, bool) {
	if !directory(session) {
		return state{}, false
	}
	entries, err := os.ReadDir(session)
	if err != nil || len(entries) != 1 || entries[0].Name() != "checkpoint.json" {
		return state{}, false
	}
	var s state
	ok := decode(read(session, "checkpoint.json"), &s) && s.Version == version && validNext(s.Next)
	return s, ok
}
func save(s state) bool {
	if !directory(session) {
		return false
	}
	f, e := os.CreateTemp(session, ".pending-")
	if e != nil {
		return false
	}
	defer os.Remove(f.Name())
	_, e = f.Write(encode(s))
	if e == nil {
		e = f.Sync()
	}
	if f.Close() != nil || e != nil {
		return false
	}
	return os.Rename(f.Name(), filepath.Join(session, "checkpoint.json")) == nil
}

type report struct {
	Version, Scope, Status, Next, Hardware, Physical string
}

func remaining(stamp, now int64) string {
	if !fresh(stamp, now) {
		return ""
	}
	return fmt.Sprintf("Time remaining (seconds) = %d", 900-(now-stamp))
}

func run(command string, in io.Reader, out io.Writer) int {
	now := func() int64 { return time.Now().Unix() }
	stop := func(code string) int {
		fmt.Fprintln(out, fixes[code])
		if code == "pause" {
			return 2
		}
		return 1
	}
	if command == "--help" || command == "help" {
		fmt.Fprintln(out, "Venus Toolbox", version, "| Offline simulation only. Keep all phones disconnected.")
		fmt.Fprintln(out, "Run in a private, empty, writable local folder. Use one process at a time.")
		fmt.Fprintln(out, "demo       Create and rehearse a synthetic example (default)")
		fmt.Fprintln(out, "check      Rehearse an approved local venus-input example")
		fmt.Fprintln(out, "resume     Recheck a paused simulation in this folder")
		fmt.Fprintln(out, "diagnose   Print a shareable JSON summary")
		fmt.Fprintln(out, "contracts  Print the ordered step definitions as JSON")
		return 0
	}
	if command == "contracts" {
		fmt.Fprint(out, string(encode(steps)))
		return 0
	}
	if command == "diagnose" {
		id, problem := inspect(now())
		next := "unknown"
		if old, ok := previous(); ok && problem == "" && old.InputDigest == id {
			next = old.Next
			problem = "fixture-verified"
		} else if problem == "" {
			problem = "state"
		}
		fmt.Fprint(out, string(encode(report{version, "simulation", problem, next, "DISABLED", "NOT_TESTED"})))
		if next == "unknown" {
			return 1
		}
		return 0
	}
	fmt.Fprintln(out, "Venus Toolbox", version, "| SIMULATION ONLY | Keep phones disconnected.")
	switch command {
	case "demo", "check":
		if _, err := os.Lstat(session); !os.IsNotExist(err) {
			return stop("state")
		}
		if command == "demo" && !demo(now()) {
			return stop("state")
		}
	case "resume":
	default:
		return stop("usage")
	}
	id, problem := inspect(now())
	if problem != "" {
		return stop(problem)
	}
	if command == "resume" {
		old, ok := previous()
		if !ok || old.InputDigest != id || old.Next == "complete" {
			return stop("state")
		}
		fmt.Fprintln(out, "Saved step:", old.Next, "| Repeating all checks and prompts.")
	} else if os.Mkdir(session, 0700) != nil {
		return stop("state")
	}
	reader := bufio.NewReaderSize(in, 128)
	for i, s := range steps {
		fmt.Fprintf(out, "[%d/%d] %s - %s\n", i+1, len(steps), s.ID, s.Instruction)
		if s.Kind != "pause" {
			fmt.Fprintln(out, s.Expected)
			continue
		}
		if !save(state{version, id, s.ID}) {
			return stop("state")
		}
		if s.ID == "screen" {
			fmt.Fprintln(out, "[Simulated phone] Venus | PREVIEW")
		}
		var observed observation
		currentTime := now()
		raw := read(input, "device.json")
		if digest(raw) != id || !decode(raw, &observed) {
			return stop("screen")
		}
		countdown := remaining(observed.Observed, currentTime)
		if countdown == "" {
			return stop("screen")
		}
		fmt.Fprintf(out, "Original observation expires after age 900s. %s at this prompt. Pausing does not reset it.\n", countdown)
		line, err := reader.ReadSlice('\n')
		if err != nil || strings.TrimSuffix(strings.TrimSuffix(string(line), "\n"), "\r") != s.Expected {
			return stop("pause")
		}
		current, reason := inspect(now())
		if reason != "" {
			return stop(reason)
		}
		old, ok := previous()
		if current != id || !ok || old != (state{version, id, s.ID}) {
			return stop("state")
		}
	}
	if !save(state{version, id, "complete"}) {
		return stop("state")
	}
	fmt.Fprintln(out, "Rehearsal complete. No hardware tested. Run diagnose for a shareable summary.")
	return 0
}
func main() {
	cmd := "demo"
	if len(os.Args) == 2 {
		cmd = os.Args[1]
	} else if len(os.Args) > 2 {
		cmd = ""
	}
	os.Exit(run(cmd, os.Stdin, os.Stdout))
}
