#!/usr/bin/env python3
"""Compare two Protel2 netlists (baseline v1 vs grid-aligned v2) semantically.

Usage: python tools/eda/main_power/compare_netlists.py OLD.net NEW.net [--json out.json]

Checks:
  1. same component designator set and same per-component attributes
  2. same net name set and exact same pin set per net
  3. byte-level difference report (should be 0 differences)
Exit code 0 iff fully equivalent.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

COMPONENT_KEYS = {
    "DESIGNATOR", "FOOTPRINT", "PARTTYPE", "DESCRIPTION", "Value",
    "Supplier Part", "Manufacturer Part", "Manufacturer", "JLCPCB Part Class",
    "Supplier Footprint", "Name", "LCSC Part Name", "PCB Layer",
}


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


def parse_nets(text: str) -> dict[str, set[str]]:
    nets: dict[str, set[str]] = {}
    for block in re.findall(r"\(\r?\n(.*?)\r?\n\)", text, flags=re.S):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        name = lines[0]
        pins = set()
        for ln in lines[1:]:
            m = re.match(r"^([A-Za-z0-9_]+)-(\d+)\s", ln)
            if m:
                pins.add(f"{m.group(1)}-{m.group(2)}")
        nets[name] = pins
    return nets


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__)
        return 2
    old_path, new_path = Path(args[0]), Path(args[1])
    old_txt = old_path.read_text(encoding="utf-8", errors="replace")
    new_txt = new_path.read_text(encoding="utf-8", errors="replace")
    oc, nc = parse_components(old_txt), parse_components(new_txt)
    on, nn = parse_nets(old_txt), parse_nets(new_txt)

    comp_missing = sorted(set(oc) - set(nc))
    comp_extra = sorted(set(nc) - set(oc))
    comp_attr_diff = []
    for d in sorted(set(oc) & set(nc)):
        if oc[d] != nc[d]:
            keys = sorted(set(oc[d]) | set(nc[d]))
            diff = {k: [oc[d].get(k, ""), nc[d].get(k, "")] for k in keys if oc[d].get(k, "") != nc[d].get(k, "")}
            comp_attr_diff.append({"designator": d, "diff": diff})

    net_missing = sorted(set(on) - set(nn))
    net_extra = sorted(set(nn) - set(on))
    net_diff = []
    for n in sorted(set(on) & set(nn)):
        if on[n] != nn[n]:
            net_diff.append({"net": n, "missing_in_new": sorted(on[n] - nn[n]), "extra_in_new": sorted(nn[n] - on[n])})

    old_norm = old_txt.replace("\r\n", "\n")
    new_norm = new_txt.replace("\r\n", "\n")
    old_lines, new_lines = old_norm.splitlines(), new_norm.splitlines()
    line_diffs = sum(1 for a, b in zip(old_lines, new_lines) if a != b) + abs(len(old_lines) - len(new_lines))

    result = {
        "old": str(old_path), "new": str(new_path),
        "byte_identical": old_path.read_bytes() == new_path.read_bytes(),
        "line_diffs_ignoring_crlf": line_diffs,
        "old_components": len(oc), "new_components": len(nc),
        "components_missing_in_new": comp_missing, "components_extra_in_new": comp_extra,
        "component_attr_diffs": comp_attr_diff,
        "old_nets": len(on), "new_nets": len(nn),
        "old_pin_connections": sum(len(v) for v in on.values()),
        "new_pin_connections": sum(len(v) for v in nn.values()),
        "nets_missing_in_new": net_missing, "nets_extra_in_new": net_extra,
        "net_pin_diffs": net_diff,
        "equivalent": not (comp_missing or comp_extra or comp_attr_diff or net_missing or net_extra or net_diff),
    }
    out_json = None
    if "--json" in sys.argv:
        out_json = Path(sys.argv[sys.argv.index("--json") + 1])
    if out_json:
        out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    compact = {k: v for k, v in result.items() if k not in ("component_attr_diffs", "net_pin_diffs")}
    compact["component_attr_diff_count"] = len(comp_attr_diff)
    compact["net_pin_diff_count"] = len(net_diff)
    print(json.dumps(compact, ensure_ascii=False, indent=2))
    return 0 if result["equivalent"] else 1


if __name__ == "__main__":
    sys.exit(main())
