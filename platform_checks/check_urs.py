"""Synthetic model and scope fixtures. No Windows driver package operations."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from platform_checks import urs as a
from tools.reverse_review import mutant


def parent(i):
    number = ("Zero", "One")[i]
    hid = ("TEST1234", "TEST5678")[i]
    status = ("0x0F", "Zero")[i]
    return (f'Device (URS{i}) {{ Name (_HID, "{hid}") '
            'Name (_CID, Package (0x02) { "PNP0CA1", "TESTFFFF" }) '
            f'Name (_UID, {number}) Method (_STA, 0, NotSerialized) {{ Return ({status}) }} '
            f'Device (USB{i}) {{ Name (_ADR, Zero) Device (HUB0) {{ Name (_ADR, One) }} }} '
            f'Device (UFN{i}) {{ Name (_ADR, One) }} }}')


def package(identity):
    return ("[Manufacturer]\n%Company% = Example, NTarm64.10.0...16299\n"
            "[Example.NTARM64.10.0...16299]\n"
            f"%label% = start, {identity} ; comment\n"
            "[Example.NTamd64]\n%other% = start, URS\\TEST1234&HOST\n")


class Cases(unittest.TestCase):
    def test_join(self):
        ids = ["URS\\TEST1234&FUNCTION", "urs\\test1234&function",
               "URS\\TEST1234&HOST", "ACPI\\TESTFFFF"]
        for mask in range(16):
            catalog = {str(i): a.table(package(s if mask & (1 << i) else s+"0"), "%company%")
                       for i, s in enumerate(ids)}
            first = a.project(parent(0), 0, catalog)
            second = a.project(parent(1), 1, catalog)
            self.assertEqual(first["function"], [str(i) for i in (0, 1) if mask & (1 << i)])
            self.assertEqual(first["host"], ["2"] if mask & 4 else [])
            self.assertEqual(first["compatible"], ["3"] if mask & 8 else [])
            self.assertEqual(first["compatible"], second["compatible"])
            self.assertEqual(second["function"]+second["host"], [])
            self.assertEqual((first["sta"], second["sta"]), (15, 0))

    def test_score(self):
        key = "urs\\test1234&function"
        base = package(key)+"[Start.NT]\nFeatureScore = "
        for byte in range(256):
            source = base+f"{byte:02X}"
            self.assertEqual(a.scores(source, {key: "start"}), {key: byte*65536})
        for bad in ("1", "000", "GG", "80\nFeatureScore=80", "0x80"):
            with self.assertRaises(ValueError):
                a.scores(base+bad, {key: "start"})

    def test_scope(self):
        data = parent(0)
        for bad in (data+data, data.replace("USB0", "USB1"), data.replace("TESTFFFF", "TESTFFF"),
                    data.replace("0x02", "0x03"), data.replace("_UID, Zero", "_UID, One"),
                    data.replace("_ADR, Zero", "_ADR, One"), data.replace("_ADR, One", "_ADR, Zero"),
                    data.replace("Return (0x0F)", "Return (Zero)"),
                    data.replace("Name (_ADR, Zero) ", ""),
                    data.replace("Device (UFN0)", "Device (DUP0) { Device (UFN0)")+" }"):
            with self.assertRaises(ValueError):
                a.project(bad, 0, {})

    def test_model(self):
        text = package("ACPI\\TEST1234")
        for bad in (text.replace("16299", "16298"), text.replace("NTarm64", "NTx86"),
                    text.replace("start,", "start,,"),
                    text.replace("[Example.NTamd64]", "%x% = other, ACPI\\TEST1234\n[Example.NTamd64]"),
                    text.replace("%Company%", "%Else%"), text+text):
            with self.assertRaises(ValueError):
                a.table(bad, "%company%")


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "urs.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Cases)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("<< 16", "<< 8", "test_score"),
                ('"[0-9a-f]{2}"', '"[0-9a-f]+"', "test_score"),
                ('tag == "ntarm64.10.0...16299"', 'True', "test_model"),
                ('uid == ("Zero", "One")[index]', "True", "test_scope"),
                ('status == ("0x0F", "Zero")[index]', "True", "test_scope"),
                ('before.count("{") == before.count("}")+1', "True", "test_scope"),
                ('== [address]', '!= ["Invalid"]', "test_scope"),
                ('if identity.lower() in rows', 'if identity in rows', "test_join"),
                ('+cid)', '+hid)', "test_join"),
                ('+"&FUNCTION"', '+"&HOST"', "test_join"),
                ('+"&HOST"', '+"&FUNCTION"', "test_join"),
                ("if index == 0 else 0", "if index == 0 else 15", "test_join"),
                ('return sorted(key for key, rows in catalog.items() if identity.lower() in rows)',
                 'return sorted(key for key, rows in catalog.items() if identity.lower() in rows)[:1]',
                 "test_join"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
