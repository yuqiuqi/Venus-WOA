"""No upstream files required for rejection checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from validation.runtime_map import retry


class RejectSource(unittest.TestCase):
    def test_reject_before_build(self):
        with TemporaryDirectory() as temp, patch.object(retry, "matrix") as build:
            root = Path(temp)
            for count in (0, 76746, 76747, 76748):
                (root / "Page.c").write_bytes(bytes(count))
                with self.assertRaises(ValueError):
                    retry.replay(root)
            build.assert_not_called()

    def test_second_pin(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("Page.c", "DxeMain.c"):
                with self.assertRaises(ValueError):
                    retry.select(root, name)
                (root / name).write_bytes(b"unexpected")
                with self.assertRaises(ValueError):
                    retry.select(root, name)
