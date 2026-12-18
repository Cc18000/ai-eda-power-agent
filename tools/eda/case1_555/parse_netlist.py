#!/usr/bin/env python3
"""Parse the JLCEDA Pro Protel2 netlist exported from Case 1 (555 breathing LED).

The EDA CLI client's BOM API returned an internal error in headless mode, so the
BOM is derived from the *real exported netlist* (not hand-written), and the
connectivity is checked against the intended netlist. Outputs:
  - BOM_case1_555.csv
  - verify_case1.json   (PASS/FAIL + per-net comparison)
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
NETLIST = REPO / "hardware" / "eda" / "case1_555" / "Netlist_case1_555.net"
OUT_DIR = REPO / "hardware" / "eda" / "case1_555"

EXPECTED_NETS: dict[str, set[str]] = {
    "VCC": {"U1-8", "U1-4", "R1-1", "C4-1", "J1-1"},
    "GND": {"U1-1", "C1-2", "C2-2", "C3-2", "C4-2", "D1-2", "J1-2"},
    "DIS": {"U1-7", "R1-2", "R2-1"},
    "THR": {"U1-6", "U1-2", "R2-2", "C1-1"},
    "CV": {"U1-5", "C2-1"},
    "OUT": {"U1-3", "R3-1"},
    "RC": {"R3-2", "R4-1", "C3-1"},
    "LEDA": {"R4-2", "D1-1"},
}

COMPONENT_KEYS = {
    "DESIGNATOR", "FOOTPRINT", "PARTTYPE", "DESCRIPTION", "Value",
    "Supplier Part", "Manufacturer Part", "Manufacturer", "JLCPCB Part Class",
    "Supplier Footprint", "Name", "LCSC Part Name", "PCB Layer",
}


def parse_components(text: str) -> list[dict[str, str]]:
    comps: list[dict[str, str]] = []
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
            comps.append(cur)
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
    text = NETLIST.read_text(encoding="utf-8", errors="replace")
    comps = parse_components(text)
    nets = parse_nets(text)

    # --- connectivity check -------------------------------------------------
    problems: list[str] = []
    for net, exp in EXPECTED_NETS.items():
        got = nets.get(net, set())
        if got != exp:
            problems.append(f"{net}: expected {sorted(exp)} got {sorted(got)}")
    extra = sorted(set(nets) - set(EXPECTED_NETS))
    if extra:
        problems.append(f"unexpected nets: {extra}")
    all_pins_in_components = sum(len(v) for v in nets.values())
    if len(comps) != 11:
        problems.append(f"expected 11 components, got {len(comps)}")

    # --- BOM grouped by PARTTYPE + Value + Footprint + Supplier Part -------
    groups: dict[tuple, list[str]] = {}
    for c in comps:
        key = (
            c.get("PARTTYPE", ""),
            c.get("Value", ""),
            c.get("FOOTPRINT", ""),
            c.get("Supplier Part", ""),
            c.get("Manufacturer Part", ""),
            c.get("Description", "")[:80],
        )
        groups.setdefault(key, []).append(c.get("DESIGNATOR", ""))

    rows = []
    for (ptype, value, fp, sup, mpn, desc), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
        rows.append({
            "Designators": ",".join(sorted(refs)),
            "Quantity": len(refs),
            "PartType": ptype,
            "Value": value,
            "Footprint": fp,
            "SupplierPart(LCSC)": sup,
            "ManufacturerPart": mpn,
            "Description": desc,
        })

    with (OUT_DIR / "BOM_case1_555.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    result = {
        "source": str(NETLIST.relative_to(REPO)).replace("\\", "/"),
        "components": len(comps),
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
        "pin_connections": all_pins_in_components,
        "bom_rows": len(rows),
        "problems": problems,
        "pass": not problems,
    }
    (OUT_DIR / "verify_case1.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
