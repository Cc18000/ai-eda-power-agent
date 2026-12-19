#!/usr/bin/env python3
"""ECO-010 / v1.8 proof: ONLY two electrical changes vs v1.7 (git 8a7bac6).

Changes:
  (a) 5V_SEC loses U1-18 (+5V) and C_D1-1; gains D14-2 (D14 anode A=5V_SEC)
  (b) new net 5V_MCU = {D14-1 (cathode K), U1-18, C_D1-1}
  (c) new component D14 = SS36 (C52191496, SMA, same lib as D1-D4)
Everything else (74 old nets incl. all other 73, 139 old parts + attributes,
pin->net map of all other designators, 28 NC pins, part positions) is identical.

Outputs hardware/eda/main_power_v18/netlist_diff_v17_v18.json (pass=true required).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT_DIR = REPO / "hardware" / "eda" / "main_power_v18"
OLD_REV = sys.argv[1] if len(sys.argv) > 1 else "8a7bac6"

COMPONENT_KEYS = {
    "DESIGNATOR", "FOOTPRINT", "PARTTYPE", "DESCRIPTION", "Value",
    "Supplier Part", "Manufacturer Part", "Manufacturer", "JLCPCB Part Class",
    "Supplier Footprint", "Name", "LCSC Part Name", "PCB Layer",
}


def git_show(path: str) -> str:
    return subprocess.check_output(["git", "show", f"{OLD_REV}:{path}"], cwd=REPO).decode("utf-8", errors="replace")


def parse_nets(text: str) -> dict[str, set[str]]:
    nets = {}
    for block in re.findall(r"\(\r?\n(.*?)\r?\n\)", text, flags=re.S):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        pins = set()
        for ln in lines[1:]:
            m = re.match(r"^([A-Za-z0-9_]+)-(\d+)\s", ln)
            if m:
                pins.add(f"{m.group(1)}-{m.group(2)}")
        nets[lines[0]] = pins
    return nets


def parse_components(text: str) -> dict[str, dict[str, str]]:
    comps = {}
    for block in re.findall(r"\[\r?\n(.*?)\r?\n\]", text, flags=re.S):
        lines = block.splitlines()
        cur = {}
        i = 0
        while i < len(lines):
            key = lines[i].strip()
            if key in COMPONENT_KEYS and i + 1 < len(lines):
                cur[key] = lines[i + 1].strip()
                i += 2
            else:
                i += 1
        if "DESIGNATOR" in cur:
            comps[cur["DESIGNATOR"]] = cur
    return comps


old_text = git_show("hardware/eda/main_power/Netlist_main_power.net")
new_text = (OUT_DIR / "Netlist_main_power.net").read_text(encoding="utf-8", errors="replace")
on, nn = parse_nets(old_text), parse_nets(new_text)
oc, nc = parse_components(old_text), parse_components(new_text)

net_removed = sorted(set(on) - set(nn))
net_added = sorted(set(nn) - set(on))
net_changed = {}
for net in sorted(set(on) & set(nn)):
    if on[net] != nn[net]:
        net_changed[net] = {"removed": sorted(on[net] - nn[net]), "added": sorted(nn[net] - on[net])}
expected_net_changed = {"5V_SEC": {"removed": ["C_D1-1", "U1-18"], "added": ["D14-2"]}}
expected_5V_MCU = {"D14-1", "C_D1-1", "U1-18"}
nets_ok = (net_removed == [] and net_added == ["5V_MCU"] and net_changed == expected_net_changed
           and nn.get("5V_MCU") == expected_5V_MCU)

des_removed = sorted(set(oc) - set(nc))
des_added = sorted(set(nc) - set(oc))
attr_changed = {}
for d in sorted(set(oc) & set(nc)):
    diff = {k: {"v17": oc[d].get(k), "v18": nc[d].get(k)} for k in sorted(set(oc[d]) | set(nc[d])) if oc[d].get(k) != nc[d].get(k)}
    if diff:
        attr_changed[d] = diff
comps_ok = (des_removed == [] and des_added == ["D14"] and not attr_changed)

# ---- gen_report comparison (attrs / pins / coords / NC) ----
old_gen = json.loads(git_show("tools/eda/main_power/gen_report.json"))["value"]
new_gen = json.loads((OUT_DIR / "gen_report.json").read_text(encoding="utf-8"))["value"]
old_parts = {p["des"]: p for p in old_gen.get("parts", [])}
new_parts = {p["des"]: p for p in new_gen.get("parts", [])}
part_attr_fields = ("value", "mpn", "lcsc", "lib_lcsc", "name", "page", "x", "y", "nominalX", "nominalY")
gen_attr_changed = {}
pin_net_changed = {}
for d in sorted(set(old_parts) | set(new_parts)):
    op, np_ = old_parts.get(d), new_parts.get(d)
    if not op or not np_:
        gen_attr_changed[d] = {"v17": bool(op), "v18": bool(np_)}
        continue
    diff = {k: {"v17": op.get(k), "v18": np_.get(k)} for k in part_attr_fields if op.get(k) != np_.get(k)}
    if diff:
        gen_attr_changed[d] = diff
    if sorted(op.get("pins", [])) != sorted(np_.get("pins", [])):
        pin_net_changed[d] = {"v17": sorted(op.get("pins", [])), "v18": sorted(np_.get("pins", []))}
expected_pin_changed = {"U1", "C_D1"}
gen_ok = (set(gen_attr_changed) == {"D14"} and set(pin_net_changed) == expected_pin_changed
          and set(old_parts) == set(new_parts) - {"D14"})
old_nc = sorted(old_gen.get("ncPins", []))
new_nc = sorted(new_gen.get("ncPins", []))
nc_identical = old_nc == new_nc and len(new_nc) == 28
new_d14 = new_parts.get("D14", {})
d14_ok = (new_d14.get("lcsc") == "C52191496" and new_d14.get("mpn") == "SS36"
          and new_d14.get("value") == "SS36（60V/3A 肖特基，SMA，5V_SEC→U1-18 防倒灌）"
          and sorted(new_d14.get("pins", [])) == ["1:K=5V_MCU", "2:A=5V_SEC"])

pin_total_old = sum(len(v) for v in on.values())
pin_total_new = sum(len(v) for v in nn.values())
single_pin_nets = sorted(k for k, v in nn.items() if len(v) < 2)
expected_counts = {"components": 140, "nets": 75, "pin_connections": 363, "nc_pins": 28}

report = {
    "old_rev": OLD_REV,
    "purpose": "ECO-010 / v1.8: prove ONLY D14 + 5V_MCU changes vs v1.7 (git 8a7bac6)",
    "new_source": "hardware/eda/main_power_v18/Netlist_main_power.net",
    "counts": {
        "v17": {"components": len(oc), "nets": len(on), "pin_connections": pin_total_old},
        "v18": {"components": len(nc), "nets": len(nn), "pin_connections": pin_total_new},
        "expected": expected_counts,
        "nc_pins": {"v17": len(old_nc), "v18": len(new_nc), "identical": nc_identical},
    },
    "nets": {
        "ok": bool(nets_ok), "removed": net_removed, "added": net_added,
        "changed": net_changed, "new_5V_MCU": sorted(nn.get("5V_MCU", set())),
        "single_pin_nets": single_pin_nets,
    },
    "components": {
        "ok": bool(comps_ok), "added": des_added, "removed": des_removed,
        "attribute_changes_existing_139": attr_changed,
        "new_D14": {k: new_d14.get(k) for k in ("lcsc", "lib_lcsc", "name", "mpn", "value", "page", "x", "y", "pins")},
        "D14_ok": bool(d14_ok),
    },
    "generator": {
        "ok": bool(gen_ok), "attribute_or_position_changes": gen_attr_changed,
        "pin_net_changes": pin_net_changed, "allowed_pin_net_changes": sorted(expected_pin_changed),
        "nc_pins": new_nc,
    },
    "pass": bool(nets_ok and comps_ok and gen_ok and nc_identical and d14_ok
                 and len(nc) == 140 and len(nn) == 75 and pin_total_new == 363
                 and not single_pin_nets and len(new_nc) == 28),
}
(OUT_DIR / "netlist_diff_v17_v18.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: report[k] for k in ("old_rev", "counts", "nets", "components", "pass")}, ensure_ascii=False, indent=2))
sys.exit(0 if report["pass"] else 1)
