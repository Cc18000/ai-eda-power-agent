#!/usr/bin/env python3
"""Prove that EDA v1.5 -> v1.6 connectivity changes are EXACTLY ECO-007 (E7-01/E7-02/E7-05)
plus the R10/R11 additions, and nothing else.

Compares git rev 06e23b8 (v1.5) Netlist_main_power.net + gen_report.json with the
current working-tree exports. Writes hardware/eda/main_power/netlist_diff_v15_v16.json.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT_DIR = REPO / "hardware" / "eda" / "main_power"
OLD_REV = sys.argv[1] if len(sys.argv) > 1 else "06e23b8"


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


def by_des(nets: dict[str, set[str]]) -> dict[str, dict[str, str]]:
    out = {}
    for net, pins in nets.items():
        for p in pins:
            d, n = p.rsplit("-", 1)
            out.setdefault(d, {})[n] = net
    return out


old_text = git_show("hardware/eda/main_power/Netlist_main_power.net")
old_gen = json.loads(git_show("tools/eda/main_power/gen_report.json"))["value"]
new_text = (OUT_DIR / "Netlist_main_power.net").read_text(encoding="utf-8", errors="replace")
new_gen = json.loads((HERE / "gen_report.json").read_text(encoding="utf-8"))["value"]

on, nn = parse_nets(old_text), parse_nets(new_text)
old_parts = {p["des"]: p for p in old_gen.get("parts", [])}
new_parts = {p["des"]: p for p in new_gen.get("parts", [])}

# expected net-level diff (v1.5 -> v1.6)
expected_removed_nets = {"VOUT_PRE"}
expected_added_nets = {"VOUT_TERM", "OVP_REF"}
expected_net_changes = {
    "VOUT_F": {"removed": ["F2-2"], "added": ["C3-1", "C3B-1", "C3C-1", "C3D-1", "L3-2"]},
    "VOUT": {"removed": ["J2-1"], "added": ["F2-1"]},
    "3V3": {"removed": [], "added": ["R10-1"]},
    "GND": {"removed": ["U8-5", "U8-6"], "added": ["R11-2"]},
    "VOUT_ADC": {"removed": [], "added": ["U8-5"]},
    "BKIN": {"removed": [], "added": ["U8-7"]},
}
actual_net_changes = {}
removed_nets, added_nets = sorted(set(on) - set(nn)), sorted(set(nn) - set(on))
for net in sorted(set(on) & set(nn)):
    if on[net] != nn[net]:
        actual_net_changes[net] = {"removed": sorted(on[net] - nn[net]), "added": sorted(nn[net] - on[net])}
net_diff_ok = (set(removed_nets) == expected_removed_nets and set(added_nets) == expected_added_nets and actual_net_changes == expected_net_changes)

added_parts, removed_parts = sorted(set(new_parts) - set(old_parts)), sorted(set(old_parts) - set(new_parts))
parts_set_ok = added_parts == ["R10", "R11"] and removed_parts == []
lcsc_changes = {d: {"old": old_parts[d].get("lcsc"), "new": new_parts[d].get("lcsc")}
                for d in sorted(set(old_parts) & set(new_parts)) if old_parts[d].get("lcsc") != new_parts[d].get("lcsc")}
lcsc_ok = lcsc_changes == {"TVS6": {"old": "C49242706", "new": "C283898"}}
name_changes = {d: {"old": old_parts[d].get("name"), "new": new_parts[d].get("name")}
                for d in sorted(set(old_parts) & set(new_parts)) if old_parts[d].get("name") != new_parts[d].get("name")}
name_ok = set(name_changes) == {"TVS6"}

od, nd = by_des(on), by_des(nn)
expected_des_changes = {"C3", "C3B", "C3C", "C3D", "F2", "J2", "L3", "R10", "R11", "U8"}
des_changes = {}
for d in sorted(set(od) | set(nd)):
    if od.get(d) != nd.get(d):
        des_changes[d] = {"old": od.get(d), "new": nd.get(d)}
des_ok = set(des_changes) == expected_des_changes

value_changes = sorted(d for d in set(old_parts) & set(new_parts) if old_parts[d].get("value") != new_parts[d].get("value"))
mpn_changes = sorted(d for d in set(old_parts) & set(new_parts) if old_parts[d].get("mpn") != new_parts[d].get("mpn"))

report = {
    "old_rev": OLD_REV,
    "new_source": "hardware/eda/main_power/Netlist_main_power.net",
    "components": {"old": len(old_parts), "new": len(new_parts), "added": added_parts, "removed": removed_parts},
    "nets": {"old": len(on), "new": len(nn), "removed": removed_nets, "added": added_nets},
    "pin_connections": {"old": sum(len(v) for v in on.values()), "new": sum(len(v) for v in nn.values())},
    "expected_net_changes": expected_net_changes,
    "actual_net_changes": actual_net_changes,
    "net_diff_ok": net_diff_ok,
    "parts_set_ok": parts_set_ok,
    "lcsc_changes": lcsc_changes,
    "lcsc_change_only_TVS6_ok": lcsc_ok,
    "parttype_changes": name_changes,
    "parttype_change_only_TVS6_ok": name_ok,
    "designator_pin_net_changes": des_changes,
    "designator_changes_exact_ok": des_ok,
    "attribute_text_sync": {"value_changes": value_changes, "mpn_changes": mpn_changes,
                            "note": "non-connectivity: MAP v1.6 Value/MPN text sync (incl. TVS6 E7-01, TVS2-5 wording, D12/D13, F1, J1/J2, L4, Q7/Q8, C8)"},
    "eco007_connectivity_proof": net_diff_ok and parts_set_ok and lcsc_ok and name_ok and des_ok,
    "pass": net_diff_ok and parts_set_ok and lcsc_ok and name_ok and des_ok,
}
(OUT_DIR / "netlist_diff_v15_v16.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k not in ("expected_net_changes", "attribute_text_sync")}, ensure_ascii=False, indent=2))
sys.exit(0 if report["pass"] else 1)
