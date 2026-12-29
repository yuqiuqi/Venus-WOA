"""Pin, selection and failure checks. Source-backed execution is separate."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from validation.watch import dispatch


class SourceTests(unittest.TestCase):
    def test_wrong_bytes(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "WatchdogTimer.c"
            for data in (b"", bytes(8247), bytes(8248), bytes(8249)):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    dispatch.select(path)
            with self.assertRaises(ValueError):
                dispatch.select(Path(directory))

    def test_no_compile_on_pin_failure(self):
        with TemporaryDirectory() as directory, patch.object(dispatch, "matrix") as build:
            path = Path(directory) / "WatchdogTimer.c"
            path.write_bytes(bytes(8248))
            with self.assertRaises(ValueError):
                dispatch.replay(path)
            build.assert_not_called()
