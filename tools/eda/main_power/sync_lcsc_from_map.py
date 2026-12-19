#!/usr/bin/env python3
"""Audit EDA LCSC/MPN/Value sync against hardware/bom/LCSC_MAP_v1.6.json.

ECO-006/007 E6-04/E7: the authoritative map is hardware/bom/LCSC_MAP_v1.6.json
(140 designators -> final LCSC / MPN / Value / note). gen_main_power.js embeds
the same fields per designator and reports lcsc_sync; this script re-checks it
against gen_report.json, the exported netlist/BOM_main_power.csv and BOM_v1.7.csv.
Re-runnable after every regeneration.

Outputs: hardware/eda/main_power_v18/lcsc_sync_report.json
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
MAP_PATH = REPO / "hardware" / "bom" / "LCSC_MAP_v1.6.json"
BOM17_PATH = REPO / "hardware" / "bom" / "BOM_v1.7.csv"
OUT_DIR = REPO / "hardware" / "eda" / "main_power_v18"
GEN_REPORT = OUT_DIR / "gen_report.json"
if not GEN_REPORT.exists():
    GEN_REPORT = HERE / "gen_report.json"
BOM_MAIN = OUT_DIR / "BOM_main_power.csv"
TVS6_VALUE_OVERRIDE = "SMAJ26A 26V TVS"


def expand_designators(cell: str) -> set[str]:
    out: set[str] = set()
    for tok in re.split(r"[,，\s]+", cell.strip()):
        if not tok:
            continue
        m = re.match(r"^([A-Za-z_]+)(\d+)-([A-Za-z_]*)(\d+)$", tok)
        if m and (m.group(3) == "" or m.group(1).startswith(m.group(3))):
            for n in range(int(m.group(2)), int(m.group(4)) + 1):
                out.add(f"{m.group(1)}{n}")
        else:
            out.add(tok)
    return out


def main() -> int:
    m = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    items = {it["designator"]: it for it in m["items"]}
    gen = json.loads(GEN_REPORT.read_text(encoding="utf-8")).get("value", {})
    sync = gen.get("lcsc_sync") or {}
    parts = {p["des"]: p for p in gen.get("parts", [])}

    bom_main = {}
    with BOM_MAIN.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            for d in expand_designators(r.get("Designators", "")):
                bom_main[d] = r

    bom17 = {}
    with BOM17_PATH.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            for d in expand_designators(r.get("Designator", r.get("Designators", ""))):
                if d in items:
                    bom17[d] = r

    lcsc_mismatch, mpn_mismatch, value_mismatch, bom17_mismatch = [], [], [], []
    for d, it in sorted(items.items()):
        exp_lcsc = str(it["final_lcsc"])
        exp_mpn = str(it["mpn"])
        exp_value = TVS6_VALUE_OVERRIDE if d == "TVS6" else str(it["value"])
        p = parts.get(d)
        if not p:
            lcsc_mismatch.append({"des": d, "reason": "missing_in_gen_report"})
            continue
        if str(p.get("lcsc", "")) != exp_lcsc:
            lcsc_mismatch.append({"des": d, "gen": p.get("lcsc"), "map": exp_lcsc})
        if str(p.get("mpn", "")) != exp_mpn:
            mpn_mismatch.append({"des": d, "gen": p.get("mpn"), "map": exp_mpn})
        if str(p.get("value", "")) != exp_value:
            value_mismatch.append({"des": d, "gen": p.get("value"), "map": exp_value})
        bm = bom_main.get(d)
        if not bm or (bm.get("SupplierPart(LCSC)") or "").strip() != exp_lcsc:
            lcsc_mismatch.append({"des": d, "bom_main": (bm or {}).get("SupplierPart(LCSC)"), "map": exp_lcsc})
        b16 = bom17.get(d)
        if not b16 or (b16.get("LCSC") or "").strip() != exp_lcsc:
            bom17_mismatch.append({"des": d, "bom17": (b16 or {}).get("LCSC"), "map": exp_lcsc})

    all_text = BOM_MAIN.read_text(encoding="utf-8-sig", errors="replace")
    c99_hits = sorted(set(re.findall(r"C99\d{4,}", all_text)))

    report = {
        "source": "hardware/bom/LCSC_MAP_v1.6.json",
        "map_version": m.get("meta", {}).get("version"),
        "map_items": len(items),
        "gen_lcsc_sync": {
            "source": sync.get("source"),
            "total": sync.get("total"),
            "matched": sync.get("matched"),
            "replaced_from_lib": sync.get("replaced_from_lib"),
            "placeholder_count": len(sync.get("placeholder") or []),
            "placeholder": sync.get("placeholder") or [],
            "diff": sync.get("diff") or [],
        },
        "bom17_designators": len(bom17),
        "lcsc_mismatch": lcsc_mismatch,
        "mpn_mismatch": mpn_mismatch,
        "value_mismatch": value_mismatch,
        "bom17_mismatch": bom17_mismatch,
        "c99_hits_in_bom_main": c99_hits,
        "pass": not (lcsc_mismatch or mpn_mismatch or value_mismatch or bom17_mismatch or c99_hits or sync.get("diff")),
    }
    (OUT_DIR / "lcsc_sync_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("gen_lcsc_sync",)}, ensure_ascii=False, indent=2))
    print(json.dumps({"gen_lcsc_sync": {k: v for k, v in report["gen_lcsc_sync"].items() if k != "placeholder"}}, ensure_ascii=False))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
