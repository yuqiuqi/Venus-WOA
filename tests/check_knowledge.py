"""Faults in the role index, case bindings and navigation must block handoff."""
import unittest
from unittest.mock import patch

from validation import knowledge as kb


class Knowledge(unittest.TestCase):
    def test_current(self):
        kb.audit()

    def corrupt(self, path, old, new, reason):
        original = kb.read
        data = original(path)
        self.assertIn(old, data)
        with patch.object(kb, "read", lambda p: data.replace(old, new, 1) if p == path else original(p)):
            with self.assertRaisesRegex(ValueError, reason):
                kb.audit()

    def test_skill(self):
        path = "skills/unit-test/SKILL.md"
        self.corrupt(path, "name: unit-test", "name: daily-ut", "identity")
        self.corrupt(path, "Use when", "Always", "trigger")
        self.corrupt(path, "test_ufs.py", "test_other.py", "command")
        self.corrupt(path, "## Stop", "## More", "section")

    def test_navigation(self):
        self.corrupt("docs/README.md", "tech/README.md", "unknown.md", "link")
        self.corrupt("skills/README.md", "daily-ut/SKILL.md", "unit-test/SKILL.md", "route")
        self.corrupt("docs/README.md", "tech/README.md", "../../outside", "link")

    def test_trace(self):
        self.corrupt(kb.INDEX, "Boot.test_initializer", "Boot.test_absent", "case")
        self.corrupt(kb.INDEX, "| A01 |", "| P04 |", "case")
        self.corrupt(kb.INDEX, "OFFLINE_CASE", "PASSED", "case")
        self.corrupt(kb.INDEX, "| OFFLINE_CASE |", "| PASSED |", "case")
        self.corrupt(kb.INDEX, "NOT_TESTED", "PASSED", "gate")
        self.corrupt("tests/test_boot.py", "def test_initializer(", "def removed(", "symbol")

    def test_label(self):
        self.corrupt(kb.FLOW, "PR 163 evidence", "Fresh execution", "scope")

    def test_extra_row(self):
        self.corrupt(kb.FLOW, "| Native WDK", "Windows ARM64 execution | PASSED\n| Native WDK", "scope")

    def test_case_header(self):
        self.corrupt(kb.INDEX, "Expected observation", "Executed successfully", "case")

    def test_claim(self):
        self.corrupt(kb.FLOW, "a planning estimate only", "physical completion", "scope")
        self.corrupt(kb.FLOW, "Windows ARM64 execution | NOT_RUN", "Windows ARM64 execution | PASSED", "scope")
