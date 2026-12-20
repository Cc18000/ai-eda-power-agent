#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""parse_v42.py - parse the real JLCEDA v4.2 netlist into JSON (single source of truth for the v4.2 simulation).

Input : hardware/eda/main_power_v42/Netlist_main_power.net (PROTEL NETLIST 2.0)
Output: tools/sim/ltspice/v42/netlist_v42.json
        { "source": ..., "components": {des: {...}}, "nets": {net: {pin: {"des":..,"num":..,"name":..}}},
          "counts": {"components":129,"nets":65,"pins":325,"nc":33} }
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
NETLIST = REPO / "hardware" / "eda" / "main_power_v42" / "Netlist_main_power.net"
OUT = HERE / "netlist_v42.json"

COMPONENT_KEYS = {
    "DESIGNATOR", "FOOTPRINT", "PARTTYPE", "DESCRIPTION", "Value", "Supplier Part",
    "Manufacturer Part", "Manufacturer", "JLCPCB Part Class", "Supplier Footprint", "Name",
    "LCSC Part Name", "PCB Layer", "Spec_Note", "Tolerance", "Voltage Rating",
    "Equivalent Series Resistance(ESR)", "Power(Watts)", "Rated Current", "Inductance",
    "Number of Pins", "Pin Spacing", "Current Rating",
}


def parse_components(text):
    comps = {}
    for block in re.findall(r"\[\r?\n(.*?)\r?\n\]", text, flags=re.S):
        lines = block.splitlines()
        cur, i = {}, 0
        while i < len(lines):
            key = lines[i].strip()
            if key in COMPONENT_KEYS and i + 1 < len(lines):
                cur[key] = lines[i + 1].strip()
                i += 2
            else:
                i += 1
        des = cur.get("DESIGNATOR")
        if des:
            comps[des] = {k: v for k, v in cur.items() if k != "DESIGNATOR"}
    return comps


def parse_nets(text):
    nets = {}
    for block in re.findall(r"\(\r?\n(.*?)\r?\n\)", text, flags=re.S):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if not lines:
            continue
        name = lines[0]
        members = {}
        for l in lines[1:]:
            m = re.match(r"^([A-Za-z0-9_]+)-(\d+)\s+(.*)$", l)
            if m:
                des, num, pname = m.group(1), int(m.group(2)), m.group(3).strip()
                members[f"{des}-{num}"] = {"des": des, "num": num, "name": pname}
        nets[name] = members
    return nets


def main():
    text = NETLIST.read_text(encoding="utf-8", errors="replace")
    comps = parse_components(text)
    nets = parse_nets(text)
    # NC pins from gen_report (intent) for completeness
    gen_path = NETLIST.parent / "gen_report.json"
    nc = []
    if gen_path.exists():
        gen = json.loads(gen_path.read_text(encoding="utf-8")).get("value", {})
        nc = gen.get("ncPins") or []
    data = {
        "source": str(NETLIST.relative_to(REPO)).replace("\\", "/"),
        "components": comps,
        "nets": nets,
        "nc_pins": nc,
        "counts": {
            "components": len(comps),
            "nets": len(nets),
            "pins": sum(len(v) for v in nets.values()),
            "nc": len(nc),
        },
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("parsed:", data["counts"])
    if data["counts"] != {"components": 129, "nets": 65, "pins": 325, "nc": 33}:
        print("WARNING: counts differ from v4.2 expected 129/65/325/33", file=sys.stderr)


if __name__ == "__main__":
    main()
