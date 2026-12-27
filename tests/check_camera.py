import unittest
from struct import pack

from tools.camera import project


def word(value):
    return pack(">I", value)


def node(kind, index):
    return {"cell-index": word(index), "compatible": kind, "status": b"ok\0"}


def fixture():
    tree = {}
    handle = 100
    slots = [(2, 0, 0, 0), (5, None, None, None),
             (3, None, None, 1), (4, 1, None, 2)]
    for i, (phy, actuator, ois, flash) in enumerate(slots):
        bus = f"/soc/qcom,cci{i//2}"
        tree[bus] = node(b"qcom,cci\0simple-bus\0", i//2)
        tree[f"/soc/qcom,csiphy{phy}"] = node(b"qcom,csiphy-v1.2.3\0qcom,csiphy\0", phy)
        sensor = node(b"qcom,cam-sensor\0", i)
        tree[f"{bus}/qcom,cam-sensor{i}"] = sensor
        sensor.update({"sensor-position-roll": word(270 if i == 1 else 90),
                       "sensor-position-pitch": word(0),
                       "sensor-position-yaw": word(0 if i == 1 else 180),
                       "cci-master": word([1, 0, 1, 0][i]), "csiphy-sd-index": word(phy)})
        for kind, index in [("eeprom", i), ("actuator", actuator), ("ois", ois), ("camera-flash", flash)]:
            if index is None:
                continue
            endpoint = node(f"qcom,{kind}\0".encode(), index)
            key = "led-flash-src" if kind == "camera-flash" else kind+"-src"
            path = f"/soc/qcom,camera-flash@{index}" if kind == "camera-flash" else f"{bus}/qcom,{kind}{index}"
            tree[path] = endpoint
            sensor[key] = endpoint["phandle"] = word(handle)
            handle += 1
    return tree


class Camera(unittest.TestCase):
    def test_order(self):
        records = project(dict(reversed(list(fixture().items()))))
        self.assertEqual(records[0], (0, 0, 0, 90, 180, 0, 0, 0, 0, 2))
        self.assertEqual(records[3], (3, 0, 0, 90, 180, 1, 3, 0xffffffff, 2, 4))

    def test_drift(self):
        slot = "/soc/qcom,cci0/qcom,cam-sensor0"
        for path, key, value in [(slot, "sensor-position-roll", word(270)),
                                 (slot, "sensor-position-yaw", bytes(8)),
                                 (slot, "cci-master", word(0)),
                                 (slot, "ois-src", None), (slot, "ois-src", word(987)),
                                 (slot, "actuator-src", word(100)),
                                 (slot, "eeprom-src", word(104)),
                                 (slot, "csiphy-sd-index", word(5)),
                                 ("/soc/qcom,csiphy2", "status", b"disabled\0"),
                                 ("/soc/qcom,cci0/qcom,ois0", "phandle", word(100)),
                                 ("/soc/qcom,camera-flash@0", "cell-index", word(2))]:
            tree = fixture()
            if value is None:
                del tree[path][key]
            else:
                tree[path][key] = value
            with self.subTest(path=path, key=key), self.assertRaises(ValueError):
                project(tree)
