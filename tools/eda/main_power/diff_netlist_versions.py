#!/usr/bin/env python3
"""Compare EDA netlist v1.4 baseline vs current (ECO-006 E6-04) with raw + semantic diff.

Raw diff compares Protel2 pin-number members. Semantic diff maps each netlist pin
to its library pin name (from gen_report.json pins "num:name=net"; C/K normalized
as cathode) so pure symbol pin-number swaps (e.g. new LED/TVS symbols) do not
count as connectivity changes. Writes hardware/eda/main_power/netlist_diff_v14_v15.json.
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
OLD_REV = sys.argv[1] if len(sys.argv) > 1 else "00f5992"


def git_show(path: str) -> str:
    return subprocess.check_output(["git", "show", f"{OLD_REV}:{path}"], cwd=REPO).decode("utf-8", errors="replace")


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


def pin_name_map(gen: dict) -> dict[str, dict[str, str]]:
    """designator -> {pinNumber: canonicalPinName}."""
    out: dict[str, dict[str, str]] = {}
    for p in gen.get("parts", []):
        m: dict[str, str] = {}
        for pl in p.get("pins", []):
            left = pl.split("=", 1)[0]
            num, nm = left.split(":", 1)
            nm = nm.strip()
            if nm.upper() in ("C", "K"):
                nm = "K"
            if not nm or nm.isdigit():
                nm = num
            m[num] = nm.upper()
        out[p["des"]] = m
    return out


def semantic(nets: dict[str, set[str]], pmap: dict[str, dict[str, str]]) -> dict[str, set[str]]:
    out = {}
    for net, pins in nets.items():
        sp = set()
        for ref in pins:
            des, num = ref.rsplit("-", 1)
            nm = pmap.get(des, {}).get(num, num)
            sp.add(f"{des}.{nm}")
        out[net] = sp
    return out


old_text = git_show("hardware/eda/main_power/Netlist_main_power.net")
old_gen = json.loads(git_show("tools/eda/main_power/gen_report.json"))["value"]
new_text = (OUT_DIR / "Netlist_main_power.net").read_text(encoding="utf-8", errors="replace")
new_gen = json.loads((HERE / "gen_report.json").read_text(encoding="utf-8"))["value"]

on, nn = parse_nets(old_text), parse_nets(new_text)
raw_changed = []
for net in sorted(set(on) | set(nn)):
    if on.get(net, set()) != nn.get(net, set()):
        raw_changed.append({"net": net, "removed_members": sorted(on.get(net, set()) - nn.get(net, set())),
                            "added_members": sorted(nn.get(net, set()) - on.get(net, set())),
                            "old_members": sorted(on.get(net, set())), "new_members": sorted(nn.get(net, set()))})
opm, npm = pin_name_map(old_gen), pin_name_map(new_gen)
so, sn = semantic(on, opm), semantic(nn, npm)
sem_changed = []
for net in sorted(set(so) | set(sn)):
    if so.get(net, set()) != sn.get(net, set()):
        sem_changed.append({"net": net, "removed": sorted(so.get(net, set()) - sn.get(net, set())),
                            "added": sorted(sn.get(net, set()) - so.get(net, set()))})
pin_remap = []
old_parts = {p["des"]: p for p in old_gen.get("parts", [])}
for p in new_gen.get("parts", []):
    d = p["des"]
    if d not in old_parts:
        continue
    o = {pl.split("=")[0]: pl.split("=", 1)[1] for pl in old_parts[d]["pins"]}
    n = {pl.split("=")[0]: pl.split("=", 1)[1] for pl in p["pins"]}
    # express as pin number -> (pinName, net) change only when names swapped
    o2 = {k.split(":")[0]: (k.split(":")[1], v) for k, v in o.items() if v != "NC"}
    n2 = {k.split(":")[0]: (k.split(":")[1], v) for k, v in n.items() if v != "NC"}
    if o2 != n2:
        pin_remap.append({"designator": d, "old_pins": o2, "new_pins": n2,
                          "old_parttype": old_parts[d].get("name"), "new_parttype": p.get("name"),
                          "old_lcsc": old_parts[d].get("lcsc"), "new_lcsc": p.get("lcsc")})
report = {
    "old_rev": OLD_REV,
    "new_source": "hardware/eda/main_power/Netlist_main_power.net",
    "components_old": old_gen.get("partCount"), "components_new": new_gen.get("partCount"),
    "nets_old": len(on), "nets_new": len(nn),
    "pins_old": sum(len(v) for v in on.values()), "pins_new": sum(len(v) for v in nn.values()),
    "raw_net_diff_count": len(raw_changed), "raw_net_diff": raw_changed,
    "pin_number_remaps": pin_remap,
    "semantic_net_diff_count": len(sem_changed), "semantic_net_diff": sem_changed,
    "semantic_equal": not sem_changed,
}
(OUT_DIR / "netlist_diff_v14_v15.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k not in ("raw_net_diff",)}, ensure_ascii=False, indent=2))
sys.exit(0 if report["semantic_equal"] else 1)
