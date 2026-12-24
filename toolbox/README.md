# Venus Toolbox 0.1.0-dev.3

Development source requires Enter after each answer, including the final phrase. Start with fresh fixtures. The published preview.2 can count an unterminated final phrase on timeout or EOF as rehearsal completion. Its hardware gates remain disabled. Packaging instructions below apply only to the historical preview.2 source archive.

**Simulation only. Leave every phone disconnected.** This is a practice session for the Xiaomi Mi 11 standard (venus, SM8350). It cannot install Windows, access a phone, back up real data, change storage or restore a device. No administrator access, drivers or online services are needed.

## First run

1. Verify the archive SHA-256 against a trusted copy of SHA256SUMS. Extract to a new private local folder. Do not use shared, synced or network folders. Run only one copy at a time.
2. Open a terminal in that folder. In Windows PowerShell run `.\venus.exe demo`. In a Linux or macOS terminal run `./venus demo`. These are intended command forms. See the release notes for tested systems. If the operating system blocks execution, stop. Do not weaken security settings.
3. Read the simulated PREVIEW card in the terminal. Press Enter when asked. Check the plan, press Enter again and type the exact rehearsal phrase shown to finish. A real phone screen is never required.
4. Look for DISABLED on installation and recovery and NOT_TESTED on acceptance. The only success here is finishing the rehearsal.

Use the same executable with `--help` for command help. Closing input or leaving a requested answer incomplete pauses the session. Run `resume` in the same folder only while the original observation is fresh. The 900 seconds start when that observation was created. Pausing never resets the clock. Each prompt shows the remaining seconds when printed. Age 900 is still accepted, age 901 is expired. After expiry use a new empty folder for a fresh demo. The saved step is displayed. Every prompt and all safety checks repeat. A completed session cannot resume.

To export a summary on Linux or macOS run `./venus diagnose > summary.json` with a new filename. For PowerShell use `.\venus.exe diagnose | Out-File -Encoding utf8 summary.json`. Check the contents before sharing. Share only the summary. Do not send logs or device data.

## What is checked

- The default demo creates seven tiny files in a new venus-input folder. To practice with your own copy, copy that whole fresh folder alone into a second empty workspace and run `check`. The exact approved synthetic manifest is compiled into this version. There is no support for arbitrary driver bundles or downloaded manifests.
- The JSON examples use compact Go encoding with a single LF, exact field names, types and order. The board, synthetic flag, architecture, version, dependency, filenames and two text hashes must match. The available byte count is simulated. It must cover both files and 1,024 bytes of example overhead. This says nothing about disk space on a phone.
- A matching timestamp, expected backup hash and separately checked restored sample are required. The simulated observation must name exactly one target, PREVIEW, no previous action and a time from the last 900 seconds. Content checks repeat after each answer. A human response alone never qualifies.
- The local venus-session/checkpoint.json records the tool version, digest of the synthetic observation and next step. It is an untrusted bookmark. The tool syncs and closes a temporary file before [Rename](https://pkg.go.dev/os#Rename). Replacement is not guaranteed atomic on non-Unix systems. There is no power-loss durability guarantee. If interrupted during a save, preserve the folder and start a separate demo. A missing, damaged or extra file blocks resume. Even an intact bookmark cannot prove that no interruption occurred. Neither it nor these editable samples authenticate real hardware, establish real backups or authorize work. Never insert a serial number, credentials or personal data.
- The `contracts` command emits the ordered JSON step definitions for a future UI. `diagnose` returns fixed summary fields. Exit 0 means command completion, 1 means blocked and 2 means paused. An abrupt interruption may leave a partial folder. Preserve it for inspection. Never force a retry after an uncertain action. For a separate synthetic exercise, start in another empty local folder.

## Portable source

From the source archive open the toolbox directory. With a trusted Go 1.27.5 toolchain, no third-party modules are needed. Run `go test -buildvcs=false ./...` and `go build -buildvcs=false -trimpath -o venus .` (use venus.exe on Windows). The release builder uses the exact flags in package.py. The project license is PolyForm Noncommercial 1.0.0. Go runtime terms are separate.

For deterministic packaging use the complete official Go 1.27.5 Linux amd64 distribution and Python 3.12.16 in a trusted private workspace. From the source archive root run `python3 toolbox/package.py preview GO-LICENSE`. The output directory must be new. The packager validates additional component notices from the toolchain and includes them with the archives.
