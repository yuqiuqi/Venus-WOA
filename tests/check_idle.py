import unittest
from struct import pack

from tools.idle import compare, local_states, rail


def fixture():
    text = []
    tree = {}
    for i in range(8):
        g = i // 4
        name = ("KryoPrime" if g else "KryoGold") + str(i % 4)
        r, w = (4490, 1500) if g else (3950, 910)
        uid = ("Zero", "One")[i] if i < 2 else f"0x{i:02X}"
        text.append(f'Device (CPU{i}) {{ Name (_HID, "ACPI0007" ) Name (_UID, {uid}) '
                    'Method (_STA, 0, NotSerialized) { Return (0x0F) } '
                    'Name (_LPI, Package (0x07) { Zero, Zero, 0x04, ')
        for level in range(1, 5):
            address = (0xffffffff, 2, 0x40000003, 0x40000004)[level-1]
            fields = f"0x{r:04X}, 0x{w:04X}, One, One, Zero, 0x02" if level == 4 else (
                "Zero, Zero, One, Zero, Zero, Zero")
            text.append(f'Package (0x0A) {{ {fields}, ResourceTemplate () {{ Register '
                        f'(FFixedHW, 0x20, 0x00, 0x{address:016X}, 0x03, ) }}, ' +
                        'ResourceTemplate () { Register (SystemMemory, 0x00, 0x00, '
                        '0x0000000000000000, ,) }, ' * 2 +
                        f'"{name}.C{level}" }}' + (', ' if level < 4 else ' }) } '))
        tree[f"/cpus/cpu@{i*256:x}"] = {"reg": pack(">Q", i*256),
                                         "cpu-idle-states": pack(">I", g+1)}
        state = f"/state{g}"
        tree[state] = {"phandle": pack(">I", g+1), "compatible": b"arm,idle-state\0",
                       "idle-state-name": b"rail-pc\0", "local-timer-stop": b"",
                       "arm,psci-suspend-param": pack(">I", 0x40000004),
                       "min-residency-us": pack(">I", 4488 if g else 3934),
                       "entry-latency-us": pack(">I", 702 if g else 360),
                       "exit-latency-us": pack(">I", 1061 if g else 531)}
    return "".join(text), tree


class Timing(unittest.TestCase):
    def test_difference(self):
        text, nodes = fixture()
        rows = compare(local_states(text), rail(nodes))
        self.assertEqual([r["delta_us"] for r in rows], [[16, 19]]*4 + [[2, -263]]*4)
        self.assertEqual([r["dt_us"] for r in rows], [[3934, 891]]*4 + [[4488, 1763]]*4)

    def test_dependencies(self):
        text, nodes = fixture()
        nodes["/alias"] = dict(nodes["/state0"], phandle=pack(">I", 3))
        nodes["/cpus/cpu@0"]["cpu-idle-states"] = pack(">I", 3)
        with self.assertRaisesRegex(ValueError, "grouping"):
            rail(nodes)
        for key in ("phandle", "entry-latency-us", "min-residency-us", "local-timer-stop"):
            _, nodes = fixture()
            del nodes["/state0"][key]
            with self.assertRaises(ValueError):
                rail(nodes)
        with self.assertRaisesRegex(ValueError, "CPU count"):
            compare(local_states(text), [])

    def test_namespace(self):
        text, _ = fixture()
        for old, new in [("CPU0", "CPU1"), ("_UID, Zero", "_UID, One"), ("C4", "C3"),
                         ("40000004", "40000003"), ("0x0F6E", "0x0000"),
                         ("0x038E", "0x038F"), ("0x05DC", "0x038E"),
                         ("0x0A", "0x09"), ("0x20", "0x10"), ("FFixedHW", "SystemMemory"),
                         ("One, One, Zero", "Zero, One, Zero")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                local_states(text.replace(old, new, 1))
        for bad in (text + text, text[:-25]):
            with self.assertRaises(ValueError):
                local_states(bad)

    def test_resource(self):
        for path, key, value in [
            ("/state0", "wakeup-latency-us", 891), ("/state1", "entry-latency-us", 701),
            ("/state0", "arm,psci-suspend-param", 4), ("/state0", "local-timer-stop", 0),
            ("/state1", "min-residency-us", 0), ("/state1", "phandle", 1),
            ("/cpus/cpu@0", "cpu-idle-states", 2), ("/cpus/cpu@100", "reg", 256),
            ("/cpus/cpu@700", "cpu-idle-states", 9)]:
            _, tree = fixture()
            tree[path][key] = pack(">I", value)
            with self.subTest(key=key), self.assertRaises(ValueError):
                rail(tree)
