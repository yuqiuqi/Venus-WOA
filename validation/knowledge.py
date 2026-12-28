"""Check the repository role routes and selected case bindings without executing prose."""
import ast
from pathlib import Path
import re

from tools import ledger

ROOT = Path(__file__).resolve().parents[1]
INDEX = "docs/test_cases/README.md"
FLOW = "docs/test-flows/README.md"
REPORT = "docs/research/handoff-chain.md"
DOCS = ("_archive", "test-flows", "superpowers", "test-plans", "tech", "tickets", "test_cases")

# Manually reviewed examples. This table is for comparison only.
COMMANDS = {
    "daily-ut": "python3 -B -m unittest discover -s tests -v\npython3 -B -m tools.ledger",
    "module-review": "python3 -B -m integration.requirements --id C07 --summary",
    "qa-handoff": "python3 -B -m tools.evidence\npython3 -B -m tools.ledger",
    "bug-analysis": "(cd toolbox && GOTOOLCHAIN=local GOPROXY=off GOWORK=off CGO_ENABLED=0 go test -count=1 -tags=purego -trimpath -buildvcs=false -run '^TestInputTimeout$/^P$' -v)",
    "e2e-test": "python3 -B -m tools.reverse_review",
    "pr-impact": "python3 -B -m integration.requirements --id A04 --summary\npython3 -B -m integration.requirements --id A05 --summary",
    "test-design": "python3 -B -m unittest discover -s tests -p test_timer_contract.py -v",
    "code-standards": "python3 -B -m unittest discover -s tests -p check_link.py -v",
    "pr-review": "python3 -B -m unittest discover -s tests -p test_ledger.py -v",
    "skill-creator": "python3 -B -m validation.knowledge\npython3 -B -m unittest discover -s tests -p check_knowledge.py -v",
    "unit-test": "python3 -B -m unittest discover -s tests -p test_ufs.py -v",
}
CASES = [
    ("A01", "test_boot.py", "Boot.test_initializer"),
    ("A01", "test_boot.py", "Boot.test_paths"),
    ("A04", "test_boot.py", "Boot.test_routes"),
    ("A04", "test_storage.py", "Storage.test_intervals"),
    ("A04", "test_storage.py", "Storage.test_masks"),
    ("A04", "test_ufs.py", "Audit.test_damaged_mapping_array"),
    ("A04", "test_ufs.py", "Audit.test_status_marker_is_insufficient"),
    ("A10", "test_timer_contract.py", "TimerContract.test_checksum_and_limits"),
    ("A10", "test_timer_contract.py", "TimerContract.test_generated_tables_against_byte_oracle"),
    ("U02", "test_usb.py", "Routing.test_mixed"),
    ("U03", "test_usb.py", "Routing.test_missing_dependency"),
]
STATES = [
    "Linux x64 synthetic tests | RAN",
    "QEMU ARM64 Linux user tests | RAN",
    "Private raw reference behind synthetic parents | RAN",
    "Windows ARM64 test PE | CROSS_COMPILED",
    "Windows ARM64 execution | NOT_RUN",
    "Native WDK driver build | NOT_BUILT",
    "Installed Venus ACPI chain | UNVERIFIED",
    "A04 and A05 physical | NOT_TESTED",
]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def local(path):
    # Only local file links, without anchors, escapes or reference syntax.
    require(re.fullmatch(r"[a-zA-Z0-9_./-]+", path) and not Path(path).is_absolute(), "link syntax")
    current = ROOT
    for part in Path(path).parts:
        if part == "..":
            require(current != ROOT, "link outside repository")
            current = current.parent
        else:
            current /= part
            require(not current.is_symlink(), "link through symlink")
    require(current.is_file(), "link missing " + path)
    return current.relative_to(ROOT).as_posix()


def read(path):
    return (ROOT / local(path)).read_text(encoding="utf-8")


def links(page, text):
    targets = re.findall(r"\[[^\]\n]+\]\(([^)\n]+)\)", text)
    require(targets and len(targets) == text.count("]("), "link syntax " + page)
    return {local(str(Path(page).parent / target)) for target in targets}


def role(name):
    return "skills/" + name + "/SKILL.md"


def navigation():
    roles = [role(name) for name in COMMANDS]
    pages = ["docs/" + d + "/README.md" for d in DOCS] + ["docs/glossary.md"]
    routes = {p: links(p, read(p)) for p in pages + roles + [
        "AGENTS.md", "README.md", "docs/README.md", "skills/README.md"]}
    for start in ("AGENTS.md", "README.md"):
        require("docs/README.md" in routes[start], "route " + start)
    require(set(pages + ["skills/README.md", role("pr-impact")]) <= routes["docs/README.md"], "docs route")
    require(set(roles + [role("venus-offline")]) <= routes["skills/README.md"], "role route")
    chain = [role(n) for n in ("pr-impact", "module-review", "qa-handoff")]
    for page, target in zip(chain, chain[1:] + [FLOW], strict=True):
        require({target, REPORT, FLOW} <= routes[page], "handoff route " + page)
    require({REPORT, "validation/handoff/replay.py"} <= routes[FLOW], "replay route")
    for name, command in COMMANDS.items():
        text = read(role(name))
        header, sep, body = text.partition("\n---\n")
        require(sep and header.startswith("---\nname: " + name + "\n"), "identity " + name)
        require(re.fullmatch(r"description: Use when [^\n:<>#]{8,1000}", header.split("\n", 2)[2]),
                "trigger " + name)
        parts = re.split(r"^## (.+)$", body, flags=re.M)
        require(parts[1::2] == ["Inputs", "Checks", "Output", "Stop"] and
                all(s.strip() for s in parts[2::2]), "section " + name)
        require(body.count("```") == 2 and "\n```sh\n" + command + "\n```\n" in parts[4],
                "command " + name)


def table(text, heading, divider, reason):
    # Each of these two pages has one canonical table. Reject unframed
    # Markdown rows, extra tables, headings with changed meaning and gaps.
    lines = text.splitlines()
    positions = [i for i, line in enumerate(lines) if "|" in line]
    require(len(positions) >= 3 and positions == list(range(positions[0], positions[-1]+1)), reason)
    first, last = positions[0], positions[-1]
    require(first > 0 and not lines[first-1].strip() and
            (last+1 == len(lines) or not lines[last+1].strip()), reason)
    require(lines[first:first+2] == [heading, divider], reason)
    return lines[first+2:last+1]


def trace(ids):
    text = read(INDEX)
    require("Physical acceptance remains NOT_TESTED." in text, "gate")
    require("OFFLINE_CASE marks a runnable assertion without claiming execution." in text, "case meaning")
    rows = table(text, "| ID | Test file | Symbol | Scope | Expected observation |",
                 "| --- | --- | --- | --- | --- |", "case header")
    require(len(rows) == len(CASES), "case count")
    for row, (identity, filename, symbol) in zip(rows, CASES, strict=True):
        fields = [s.strip() for s in row.split("|")]
        require(identity in ids and len(fields) == 7 and not fields[0] and not fields[-1] and
                fields[5] and fields[1:5] == [
            identity, f"[{filename}](../../tests/{filename})", symbol, "OFFLINE_CASE"], "case " + symbol)
        cls, method = symbol.split(".")
        module = ast.parse(read("tests/" + filename))
        matches = [fn for node in module.body if isinstance(node, ast.ClassDef) and node.name == cls
                   for fn in node.body if isinstance(fn, ast.FunctionDef) and fn.name == method]
        require(len(matches) == 1, "test symbol " + symbol)
    flow = read(FLOW)
    evidence = table(flow, "| PR 163 evidence | Recorded state |", "| --- | --- |", "scope header")
    require(evidence == ["| " + state + " |" for state in STATES], "handoff scope")
    require("A04's historical 90% feasibility index is a planning estimate only." in flow,
            "index scope")
    require("\n```sh\npython3 -B -m validation.handoff.replay\n```\n" in flow and
            "5744a52133d24db993313986b6fb76f4f23beade" in flow, "replay scope")


def audit():
    matrix, rows = ledger.load()
    ledger.validate(matrix, rows)
    navigation()
    trace({row["ID"] for row in rows})


if __name__ == "__main__":
    audit()
    print("Verified role routes and selected case bindings", len(COMMANDS), len(CASES))
