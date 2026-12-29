import unittest

from validation.cfg import feature, text_bytes, control


class Guard(unittest.TestCase):
    def test_marker(self):
        feature("00000800 a @feat.00", True)
        for line in ["", "00000000 a @feat.00", "00000800 T @feat.00",
                     "00000800 a @feat.00\n00000800 a @feat.00"]:
            with self.assertRaises(ValueError):
                feature(line, True)

    def test_short(self):
        for blob in (b"", bytes(60), b"\x64\xaa" + bytes(18) + b".text" + bytes(35)):
            with self.assertRaises(ValueError):
                text_bytes(blob)

    def test_missing_instrumentation(self):
        with self.assertRaises(ValueError):
            control("00000800 a @feat.00", "blr\tx8\nbr\tx2")
        with self.assertRaises(ValueError):
            control("00000800 a @feat.00\n         U __guard_check_icall_fptr", "br\tx2")

    def test_section_bounds(self):
        from struct import pack_into
        blob = bytearray(64)
        blob[:4] = b"\x64\xaa\x01\x00"
        blob[20:25] = b".text"
        blob[60:] = b"code"
        pack_into("<II", blob, 36, 4, 60)
        self.assertEqual(text_bytes(blob), b"code")
        for size, offset in [(4, 59), (5, 60), (0, 60), (4, 0xffffffff)]:
            pack_into("<II", blob, 36, size, offset)
            with self.assertRaises(ValueError):
                text_bytes(blob)

    def test_control(self):
        symbols = "00000800 a @feat.00\n         U __guard_check_icall_fptr"
        control(symbols, "blr\tx8\nbr\tx2")
        for value in ["br\tx2\nblr\tx8", "blr\tx2\nbr\tx8", "blr\tx8"]:
            with self.assertRaises(ValueError):
                control(symbols, value)
