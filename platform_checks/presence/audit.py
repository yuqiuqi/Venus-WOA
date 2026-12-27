"""P01. Check pinned battery presence IDs and narrow source paths."""
import argparse
from pathlib import Path

from contracts.video.replay import reject
from platform_checks.wired.replay import SOURCES, constant, declaration, mappings
from tools import boot
from tools.ufs import check


def compare(sources):
    mappings(sources)
    vendor = sources["qti_battery_charger.c"]
    linux = sources["qcom_battmgr.c"]
    check(constant(vendor, "BC_BATTERY_STATUS_GET") ==
          constant(linux, "BATTMGR_BAT_PROPERTY_GET") == 48, "opcode")
    first = [x.strip() for x in declaration(vendor, "battery_property_id").split(",")[:3]]
    check(first == ["BATT_STATUS", "BATT_HEALTH", "BATT_PRESENT"]
          and constant(linux, "BATT_PRESENT") == 2, "presence property")
    v = " ".join(vendor.split())
    u = " ".join(linux.split())
    boot.sequence(v, "u32 *prop;", "[BATT_PRESENT] = POWER_SUPPLY_PROP_PRESENT,",
                  "static int battery_chg_write(", "== PMIC_GLINK_STATE_DOWN)",
                  "return 0;", "rc = pmic_glink_write(", "static int read_property_id(",
                  "return battery_chg_write(", "case BC_BATTERY_STATUS_GET:",
                  "pst->prop[resp_msg->property_id] = resp_msg->value;", "ack_set = true;",
                  "complete(&bcdev->ack);", "static int battery_psy_get_prop(",
                  "rc = read_property_id(bcdev, pst, prop_id);",
                  "default: pval->intval = pst->prop[prop_id]; break; } return rc;")
    boot.sequence(u, "struct qcom_battmgr_info { bool valid; bool present;",
                  "[POWER_SUPPLY_PROP_PRESENT] = BATT_PRESENT,",
                  "prop = sm8350_bat_prop_map[psp];",
                  "if (!battmgr->service_up) return -EAGAIN;",
                  "ret = qcom_battmgr_bat_sm8350_update(battmgr, psp);",
                  "case POWER_SUPPLY_PROP_PRESENT: val->intval = battmgr->info.present;",
                  "static void qcom_battmgr_sm8350_callback(",
                  "case BATT_PRESENT: battmgr->info.present = le32_to_cpu(resp->intval.value);")


def audit(folder):
    inputs = {}
    for name, pin in SOURCES.items():
        data = boot.read(folder, name)
        inputs[name] = boot.source(data, pin)
        reject(lambda b: boot.source(b, pin), data[:-1])
    compare(inputs)
    for path, needles in [
        ("qti_battery_charger.c", ["BATT_HEALTH,", "[BATT_PRESENT]", "BC_BATTERY_STATUS_GET",
                                   "PMIC_GLINK_STATE_DOWN", "pval->intval = pst->prop[prop_id];"]),
        ("qcom_battmgr.c", ["bool present;", "BATT_PRESENT", "BATTMGR_BAT_PROPERTY_GET",
                            "return -EAGAIN;", "battmgr->info.present = le32_to_cpu"]),
    ]:
        for token in needles:
            reject(compare, {**inputs, path: inputs[path].replace(token, "changed")})
    print("Presence field 2, getter 48, two service paths. Four truncations and ten changes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("folder", type=Path)
    audit(parser.parse_args().folder)
