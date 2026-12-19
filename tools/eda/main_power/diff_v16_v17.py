#!/usr/bin/env python3
"""ECO-008 / SCHEMA-V17: prove that the v1.7 drawing normalization is electrically identical to v1.6.

v1.7 only re-arranges the schematic into 10 pages with module frames, Chinese annotations and
power/ground net symbols (POWER / GROUND / PROTECT_GROUND).  The NETS map, PARTS values and all
component properties are unchanged from v1.6.  This script compares the v1.6 baseline (git rev
7e84171, the last v1.6 commit / order-ready-v1.6) with the current working tree:

  1. Netlist (Protel2): 74 nets, 361 pin connections, 139 components -> per-net pin sets must be
     IDENTICAL; per-component attributes (Value / LCSC / MPN / Footprint / PartType / ...) must be
     IDENTICAL for all 139 designators (no attribute or LCSC change is allowed in v1.7).
  2. Generator reports: v1.6 gen_report.json (git) vs current gen_report.json -> every designator's
     value / mpn / lcsc / lib_lcsc / device name and every pin->net assignment must be IDENTICAL
     (only page names, coordinates and drawing aids differ).

Output: hardware/eda/main_power/netlist_diff_v16_v17.json (pass=true required).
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
OLD_REV = sys.argv[1] if len(sys.argv) > 1 else "7e84171"

COMPONENT_KEYS = {
    "DESIGNATOR", "FOOTPRINT", "PARTTYPE", "DESCRIPTION", "Value",
    "Supplier Part", "Manufacturer Part", "Manufacturer", "JLCPCB Part Class",
    "Supplier Footprint", "Name", "LCSC Part Name", "PCB Layer",
}


def git_show(path: str) -> str:
    return subprocess.check_output(["git", "show", f"{OLD_REV}:{path}"], cwd=REPO).decode("utf-8", errors="replace")


def parse_nets(text: str) -> dict[str, set[str]]:
    nets: dict[str, set[str]] = {}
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
    comps: dict[str, dict[str, str]] = {}
    for block in re.findall(r"\[\r?\n(.*?)\r?\n\]", text, flags=re.S):
        lines = block.splitlines()
        cur: dict[str, str] = {}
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
        net_changed[net] = {"v16_only": sorted(on[net] - nn[net]), "v17_only": sorted(nn[net] - on[net])}
nets_identical = not net_removed and not net_added and not net_changed

des_removed = sorted(set(oc) - set(nc))
des_added = sorted(set(nc) - set(oc))
attr_changed = {}
for d in sorted(set(oc) & set(nc)):
    keys = sorted(set(oc[d]) | set(nc[d]))
    diff = {k: {"v16": oc[d].get(k), "v17": nc[d].get(k)} for k in keys if oc[d].get(k) != nc[d].get(k)}
    if diff:
        attr_changed[d] = diff
comps_identical = not des_removed and not des_added and not attr_changed

# ---- generator report comparison (values / mpn / lcsc / pin->net) ----
old_gen = json.loads(git_show("tools/eda/main_power/gen_report.json"))["value"]
new_gen = json.loads((HERE / "gen_report.json").read_text(encoding="utf-8"))["value"]
old_parts = {p["des"]: p for p in old_gen.get("parts", [])}
new_parts = {p["des"]: p for p in new_gen.get("parts", [])}
part_attr_fields = ("value", "mpn", "lcsc", "lib_lcsc", "name")
gen_attr_changed = {}
pin_net_changed = {}
for d in sorted(set(old_parts) | set(new_parts)):
    op, np_ = old_parts.get(d), new_parts.get(d)
    if not op or not np_:
        gen_attr_changed[d] = {"v16": bool(op), "v17": bool(np_)}
        continue
    diff = {k: {"v16": op.get(k), "v17": np_.get(k)} for k in part_attr_fields if op.get(k) != np_.get(k)}
    if diff:
        gen_attr_changed[d] = diff
    if sorted(op.get("pins", [])) != sorted(np_.get("pins", [])):
        pin_net_changed[d] = {"v16": sorted(op.get("pins", [])), "v17": sorted(np_.get("pins", []))}
gen_identical = not gen_attr_changed and not pin_net_changed and set(old_parts) == set(new_parts)

old_nc = sorted(old_gen.get("ncPins", []))
new_nc = sorted(new_gen.get("ncPins", []))
nc_identical = old_nc == new_nc and len(new_nc) == 28

pin_total_old = sum(len(v) for v in on.values())
pin_total_new = sum(len(v) for v in nn.values())
single_pin_nets = sorted(k for k, v in nn.items() if len(v) < 2)

report = {
    "old_rev": OLD_REV,
    "purpose": "ECO-008 / v1.7 drawing normalization: electrical equivalence proof vs v1.6 (order-ready-v1.6)",
    "new_source": "hardware/eda/main_power/Netlist_main_power.net (v1.7, 10-page schematic)",
    "counts": {
        "v16": {"components": len(oc), "nets": len(on), "pin_connections": pin_total_old},
        "v17": {"components": len(nc), "nets": len(nn), "pin_connections": pin_total_new},
        "expected": {"components": 139, "nets": 74, "pin_connections": 361, "nc_pins": 28},
    },
    "nets": {
        "identical": nets_identical,
        "removed": net_removed, "added": net_added, "changed": net_changed,
        "single_pin_nets": single_pin_nets,
    },
    "components": {
        "identical": comps_identical,
        "removed": des_removed, "added": des_added, "attribute_changes": attr_changed,
        "compared_keys": sorted(COMPONENT_KEYS),
    },
    "generator": {
        "identical": gen_identical,
        "v16_page_names": [p for p in (old_gen.get("schematic", {}).get("pages") or [])],
        "v17_page_names": [p for p in (new_gen.get("schematic", {}).get("pages") or [])],
        "attribute_changes": gen_attr_changed,
        "pin_net_changes": pin_net_changed,
        "nc_pins_identical": nc_identical,
        "nc_pins": new_nc,
    },
    "netlist_byte_size": {"v16_worktree_lf": len(old_text), "v17": len(new_text),
                          "note": "component blocks may be re-ordered and line endings may differ; connectivity and attributes are compared semantically"},
    "pass": bool(nets_identical and comps_identical and gen_identical and nc_identical
                 and len(nc) == 139 and len(nn) == 74 and pin_total_new == 361 and not single_pin_nets),
}
(OUT_DIR / "netlist_diff_v16_v17.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: report[k] for k in ("old_rev", "counts", "pass")}, ensure_ascii=False, indent=2))
print("nets identical:", nets_identical, "| components identical:", comps_identical, "| generator attrs/pins identical:", gen_identical, "| NC identical:", nc_identical)
sys.exit(0 if report["pass"] else 1)
