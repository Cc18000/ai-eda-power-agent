#!/usr/bin/env python3
"""Verify the AI_EDA Main Power schematic from the *real* JLCEDA Pro export.

Inputs (all produced by the real client, no hand editing):
  <base>/Netlist_main_power.net                        Protel2 netlist (default base hardware/eda/main_power_v30)
  hardware/eda/main_power/Schematic_main_power_<page>.svg  10 standalone page SVGs (ECO-008 v1.7: no zip dependency)
  <base>/gen_report.json                               generator report (placed parts + resolved pin->net + lcsc_sync)
  <base>/export_report.json                            export/DRC report
  hardware/bom/BOM_v1.6.csv                             BOM v1.7 authoritative (139 designators)
  hardware/bom/LCSC_MAP_v1.6.json                       LCSC map v1.6 (source of lcsc_sync)

Outputs:
  <base>/verify_main.json                    pass/fail, key-net checks, net diff vs generator intent, stats, BOM v1.5 LCSC checks
  <base>/BOM_main_power.csv                  BOM derived from the exported netlist (client getBomFile fails headless)
  <base>/bom_crosscheck.csv                  BOM_main_power vs BOM_v1.7
  <base>/drc_summary.json                    compact DRC summary
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def _parse_args():
    ap = argparse.ArgumentParser(description="Verify EDA main power schematic (default v3.0 dir)")
    ap.add_argument("--base", default="hardware/eda/main_power_v30",
                    help="deliverable dir containing Netlist/SVGs/reports (default hardware/eda/main_power_v30)")
    ap.add_argument("--gen-report", default=None, help="override gen_report.json path")
    ap.add_argument("--export-report", default=None, help="override export_report.json path")
    a = ap.parse_args()
    base = Path(a.base)
    if not base.is_absolute():
        base = REPO / base
    return base.resolve(), a.gen_report, a.export_report


OUT_DIR, _GEN_ARG, _EXPORT_ARG = _parse_args()
NETLIST = OUT_DIR / "Netlist_main_power.net"
GEN_REPORT_PATH = Path(_GEN_ARG) if _GEN_ARG else (OUT_DIR / "gen_report.json")
if not GEN_REPORT_PATH.exists():
    GEN_REPORT_PATH = HERE / "gen_report.json"
EXPORT_REPORT_PATH = Path(_EXPORT_ARG) if _EXPORT_ARG else (OUT_DIR / "export_report.json")
if not EXPORT_REPORT_PATH.exists():
    EXPORT_REPORT_PATH = HERE / "export_report.json"
BOM_V17 = REPO / "hardware" / "bom" / "BOM_v3.0.csv"
LCSC_MAP = REPO / "hardware" / "bom" / "LCSC_MAP_v1.6.json"
PAGES = ["00_Block_Diagram", "01_Input_Protection", "02_FullBridge_Power", "03_GateDriver_IR2104",
         "04_Transformer_Rectifier_LC", "05_Boost_Stage", "06_Buck_Stage", "07_Sense_Protection",
         "08_Aux_Power_Isolation", "09_MCU_HMI"]

# ---------------------------------------------------------------------------
# Hand-written key-net expectations (pin numbers verified against symbol pin
# names from sch_SourcePin.getGeometry and the design in docs/14 + ECO-001/002).
# 64 critical nets (KEY_NETS) / 74 total nets; each must be EXACTLY the listed pin set in the real netlist.
# ---------------------------------------------------------------------------
KEY_NETS: dict[str, set[str]] = {
    # ---- input protection / reverse polarity ----
    "VIN":        {"J1-1", "F1-1"},
    "VIN_F":      {"F1-2", "TVS1-1", "Q7-2"},
    "VIN_PROT":   {"Q7-3", "D12-1", "Q1-2", "Q3-2", "TVS2-1", "TVS4-1", "C0-1", "C0B-1", "C8-1",
                   "C_A7-1", "R9-1", "PS1-1"},
    "Q7_G":       {"Q7-1", "D12-2", "RQ7G-1"},
    # ---- full bridge inverter (Q1/Q2 left leg, Q3/Q4 right leg) ----
    "SW_A":       {"Q1-3", "Q2-2", "TVS2-2", "TVS3-1", "U2-6", "C4-2", "RGS1-2", "C_DC1-1", "C_DC2-1", "R_DC-2"},
    "T1_P":       {"C_DC1-2", "C_DC2-2", "R_DC-1", "T1-1"},
    "SW_B":       {"Q3-3", "Q4-2", "TVS4-2", "TVS5-1", "U3-6", "C5-2", "RGS3-2", "T1-3"},
    "HO_A":       {"U2-7", "RG1-1"},
    "HO_B":       {"U3-7", "RG3-1"},
    "LO_A":       {"U2-5", "RG2-1"},
    "LO_B":       {"U3-5", "RG4-1"},
    "G1":         {"RG1-2", "Q1-1", "RGS1-1"},
    "G2":         {"RG2-2", "Q2-1", "RGS2-1"},
    "G3":         {"RG3-2", "Q3-1", "RGS3-1"},
    "G4":         {"RG4-2", "Q4-1", "RGS4-1"},
    "BST_A":      {"D7-2", "C4-1", "U2-8"},
    "BST_B":      {"D8-2", "C5-1", "U3-8"},
    "PWM_A":      {"U4-7", "U2-2", "RIN1-1"},
    "PWM_B":      {"U4-6", "U3-2", "RIN2-1"},
    "SD_A":       {"RSD1-2", "U2-3"},
    "SD_B":       {"RSD2-2", "U3-3"},
    # ---- isolated domains ----
    "PGND":       {"J1-2", "TVS1-2", "RQ7G-2", "C0-2", "C0B-2", "Q2-3", "Q4-3", "TVS3-2", "TVS5-2", "RGS2-2", "RGS4-2",
                   "U2-4", "U3-4", "RIN1-2", "RIN2-2", "U9-2", "U10-2", "C_A1-2", "C_A2-2", "C_A3-2", "C_A4-2",
                   "C_A6-2", "C_A7-2", "C8-2", "PS1-2", "U4-5", "TVS6-2"},
    "GND":        {"D3-2", "D4-2", "C1-2", "Q5-3", "RGS5-2", "C2-2", "C2B-2", "R4-2", "RBP1-2", "C3-2", "C3B-2", "C3C-2",
                   "C3D-2", "J2-2", "R5-2", "D6-2", "RIN3-2", "U5-2", "U5-12", "U5-13",
                   "C_DEC_U5-2", "C_DEC_U6-2", "U6-3", "U6-4", "PS1-4", "C7-2", "C_A8-2", "C_A10-2", "C_A11-2",
                   "C_A12-2", "C_A5-2", "U4-4", "R6-2", "C31-2", "R7-2", "C32-2", "R8-2", "C33-2", "U7-2", "U7-3",
                   "U7-7", "C34-2", "C_DEC_U7-2", "U8-4", "C_DEC_U8-2", "C_OCP-2", "C_BKIN-2", "RQ9PD-2", "RP1-3",
                   "D10-2", "D11-2", "C_D1-2", "C_D2-2", "C_D3-2", "J3-3", "J4-3", "J5-2", "K1-2", "K2-2",
                   "U1-19", "U1-39", "U1-40", "Q9-2", "U11-2", "RSD3-1", "R11-2"},
    # ---- transformer secondary + rectifier + precharge bypass (NTC1 / Q8 / Q9) ----
    "SEC_A":      {"T1-4", "D1-2", "D3-1"},
    "SEC_B":      {"T1-6", "D2-2", "D4-1"},
    "RECT_P":     {"D1-1", "D2-1", "NTC1-1", "Q8-3", "RQ8GS-2", "D13-1"},
    "V_NTC":      {"NTC1-2", "L1-1", "Q8-2"},
    "Q8_G":       {"Q8-1", "RQ8GS-1", "Q9-3", "D13-2"},
    "Q9_G":       {"Q9-1", "RQ9G-2", "RQ9PD-1"},
    "PB14":       {"U1-3", "RQ9G-1"},
    "VBUS":       {"L1-2", "C1-1", "L2-1", "R2-1"},
    # ---- Boost (Q5 / D5 / L2 / C2 / U6 TC4427) ----
    "SW_BOOST":   {"L2-2", "Q5-2", "D5-2"},
    "VBOOST":     {"D5-1", "C2-1", "C2B-1", "R4-1", "Q6-2", "R3-1"},
    "DRV_BOOST":  {"U6-7", "RG5-1"},
    "G5":         {"RG5-2", "Q5-1", "RGS5-1"},
    "PWM_BOOST":  {"U1-8", "U6-2", "RBP1-1"},
    # ---- Buck (Q6 / D6 / L3 / U5 IR2110) ----
    "SW_BUCK":    {"Q6-3", "D6-1", "L3-1", "U5-5", "C6-2", "RGS6-2"},
    "DRV_BUCK":   {"U5-7", "RG6-1"},
    "G6":         {"RG6-2", "Q6-1", "RGS6-1"},
    "BST_BUCK":   {"D9-2", "C6-1", "U5-6"},
    "PWM_BUCK":   {"U1-7", "U5-10", "RIN3-1"},
    "SD_BUCK":    {"RSD3-2", "U5-11"},
    # ---- output + current/voltage sensing ----
    "VOUT_F":     {"L3-2", "C3-1", "C3B-1", "C3C-1", "C3D-1", "Rsh-1", "U7-8"},
    "VOUT":       {"Rsh-2", "U7-1", "R1-1", "R5-1", "F2-1"},
    "VOUT_TERM":  {"F2-2", "J2-1"},
    "I_SENSE":    {"U7-5", "RS4-1"},
    "IOUT_ADC":   {"RS4-2", "C34-1", "U1-26", "U8-3"},
    "VOUT_ADC":   {"RS1-2", "C31-1", "U1-25", "U8-5"},
    "VBUS_ADC":   {"RS2-2", "C32-1", "U1-29"},
    "VBOOST_ADC": {"RS3-2", "C33-1", "U1-30"},
    # ---- hardware OCP (INA240 -> LM393 -> BKIN) ----
    "OCP_TH":     {"RP1-2", "C_OCP-1", "U8-2"},
    "OVP_REF":    {"R10-2", "R11-1", "U8-6"},
    "BKIN":       {"U8-1", "U8-7", "R_OCP-2", "C_BKIN-1", "U1-1", "U1-2"},
    "LED10_A":    {"RL10-2", "D10-1"},
    "LED11_A":    {"RL11-2", "D11-1"},
    # ---- auxiliary supplies + digital isolation ----
    "12V_RAW":    {"PS1-6", "L4-1"},
    "12V_SEC":    {"L4-2", "C7-1", "C_A8-1", "C_A10-1", "U11-1", "U5-3", "U6-6", "D9-1", "C_DEC_U5-1", "C_DEC_U6-1"},
    "5V_SEC":     {"U11-3", "C_A11-1", "C_A12-1", "C_DEC_U7-1", "C_DEC_U8-1", "D14-2", "U7-6", "J4-4", "U8-8"},
    "5V_MCU":     {"D14-1", "U1-18", "C_D1-1"},
    "VIN_U9":     {"R9-2", "U9-1", "TVS6-1", "C_A1-1"},
    "12V_PRI":    {"U9-3", "C_A2-1", "C_A3-1", "U10-1", "U2-1", "U3-1", "D7-1", "D8-1", "RSD1-1", "RSD2-1"},
    "5V_PRI":     {"U10-3", "C_A4-1", "C_A6-1", "U4-8"},
    "3V3":        {"U1-20", "U1-38", "U5-9", "RP1-1", "R_OCP-1", "RL10-1",
                   "C_D2-1", "C_D3-1", "J3-4", "J5-1", "U4-1", "C_A5-1", "R10-1"},
    "PWM_A_MCU":  {"U1-5", "U4-2"},
    "PWM_B_MCU":  {"U1-6", "U4-3"},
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


def intent_nets(gen: dict) -> dict[str, set[str]]:
    exp: dict[str, set[str]] = {}
    for p in gen.get("parts", []):
        for pl in p.get("pins", []):
            pin, rest = pl.split(":", 1)
            if "=" in rest and not rest.endswith("=NC"):
                net = rest.split("=", 1)[1]
                exp.setdefault(net, set()).add(f"{p['des']}-{pin}")
    return exp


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


def check_svgs() -> tuple[list[dict], list[str]]:
    """ECO-006 E6-08 / ECO-008: read the 10 standalone SVG files (never depends on any zip bundle)."""
    svgs = []
    errors = []
    for pg in PAGES:
        fp = OUT_DIR / f"Schematic_main_power_{pg}.svg"
        if not fp.exists():
            errors.append(f"missing standalone SVG: {fp.name}")
            continue
        txt = fp.read_text(encoding="utf-8", errors="replace")
        if len(txt) < 1000 or "<svg" not in txt:
            errors.append(f"invalid standalone SVG: {fp.name}")
            continue
        svgs.append({"file": fp.name, "bytes": fp.stat().st_size})
    return svgs, errors


def main() -> int:
    text = NETLIST.read_text(encoding="utf-8", errors="replace")
    comps = parse_components(text)
    nets = parse_nets(text)
    gen = json.loads(GEN_REPORT_PATH.read_text(encoding="utf-8")).get("value", {})
    export = json.loads(EXPORT_REPORT_PATH.read_text(encoding="utf-8")).get("value", {})
    exp = intent_nets(gen)

    # --- 1. key-net checks (hand-written expectations) ----------------------
    key_results = {}
    key_fail = []
    for net, pins in KEY_NETS.items():
        got = nets.get(net, set())
        ok = got == pins
        key_results[net] = {"pass": ok, "expected_n": len(pins), "got_n": len(got),
                            "missing": sorted(pins - got), "extra": sorted(got - pins)}
        if not ok:
            key_fail.append(net)

    # --- 2. full connectivity vs generator intent ---------------------------
    diff = []
    for net in sorted(set(exp) | set(nets)):
        e, g = exp.get(net, set()), nets.get(net, set())
        if e != g:
            diff.append({"net": net, "missing": sorted(e - g), "extra": sorted(g - e)})
    pin_total = sum(len(v) for v in nets.values())
    connected_pins_expected = sum(len(v) for v in exp.values())

    # --- 3. DRC summary -----------------------------------------------------
    drc = export.get("drcSummary") or {}
    drc_out = {"total": drc.get("total"), "byType": drc.get("byType"), "byRule": drc.get("byRule"),
               "items": drc.get("items"), "errors": (drc.get("byType") or {}).get("error", 0)}
    (OUT_DIR / "drc_summary.json").write_text(json.dumps(drc_out, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- 4. SVG check (10 standalone files; ECO-006 E6-08 / ECO-008 v1.7) ---
    svgs, svg_errors = check_svgs()

    # --- 5. BOM from real netlist -------------------------------------------
    groups: dict[tuple, list[str]] = {}
    for c in comps:
        key = (c.get("PARTTYPE", ""), c.get("Value", ""), c.get("FOOTPRINT", ""), c.get("Supplier Part", ""),
               c.get("Manufacturer Part", ""), c.get("Manufacturer", ""), c.get("Description", "")[:80])
        groups.setdefault(key, []).append(c.get("DESIGNATOR", ""))
    rows = []
    for (ptype, value, fp, sup, mpn, mfr, desc), refs in sorted(groups.items(), key=lambda kv: sorted(kv[1])[0]):
        rows.append({"Designators": ",".join(sorted(refs)), "Quantity": len(refs), "PartType": ptype, "Value": value,
                     "Footprint": fp, "SupplierPart(LCSC)": sup, "ManufacturerPart": mpn, "Manufacturer": mfr,
                     "Description": desc})
    with (OUT_DIR / "BOM_main_power.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # --- 6. cross-check against BOM v1.7 (ECO-007) --------------------------
    bom17 = []
    with BOM_V17.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r["_des"] = expand_designators(r.get("Designator", r.get("Designators", "")))
            bom17.append(r)
    cross = []
    tally = {"exact_lcsc": 0, "placeholder_lcsc": 0, "exact_mpn": 0, "substitute": 0, "not_in_bom": 0}
    lcsc_mismatch = []
    for c in sorted(comps, key=lambda x: x["DESIGNATOR"]):
        des = c["DESIGNATOR"]
        hit = next((b for b in bom17 if des in b["_des"]), None)
        ours_id = (c.get("Supplier Part") or "").strip()
        ours_mpn = (c.get("Manufacturer Part") or "").strip().upper()
        row_lcsc = ((hit or {}).get("LCSC") or "").strip()
        row_mpn = ((hit or {}).get("MPN") or "").strip()
        if hit is None:
            status = "not_in_bom"
            lcsc_mismatch.append({"designator": des, "ours": ours_id, "bom15": row_lcsc, "reason": "not_in_bom"})
        elif row_lcsc == ours_id:
            if re.match(r"^C\d+$", row_lcsc):
                status = "exact_lcsc"
            else:
                status = "placeholder_lcsc"  # 自绕（外购磁材）等非 LCSC 占位
        elif ours_mpn and (ours_mpn == row_mpn.upper() or ours_mpn.split("（")[0] == row_mpn.upper().split("（")[0]):
            status = "exact_mpn"
            lcsc_mismatch.append({"designator": des, "ours": ours_id, "bom15": row_lcsc})
        else:
            status = "substitute"
            lcsc_mismatch.append({"designator": des, "ours": ours_id, "bom15": row_lcsc})
        tally[status] += 1
        cross.append({"Designator": des, "OurPart": c.get("PARTTYPE", ""), "OurValue": c.get("Value", ""),
                      "OurLCSC": ours_id, "OurMPN": c.get("Manufacturer Part", ""), "OurFootprint": c.get("FOOTPRINT", ""),
                      "BOM17_Value": (hit or {}).get("Value_or_Spec", ""), "BOM17_MPN": row_mpn,
                      "BOM17_LCSC": row_lcsc, "BOM17_Footprint": (hit or {}).get("Footprint", ""), "Status": status})
    with (OUT_DIR / "bom_crosscheck.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cross[0].keys()))
        w.writeheader()
        w.writerows(cross)

    # --- 7. legacy / C99 check on BOM_main_power ----------------------------
    legacy_c99 = []
    for r in rows:
        line = " | ".join(str(v) for v in r.values())
        if re.search(r"C99\d{4,}", line) or "MF-R110" in line or "C2992607" in line:
            legacy_c99.append(r["Designators"])
    netlist_c99 = sorted({m for m in re.findall(r"C99\d{4,}", text)})
    # remove anything that is only in the LCSC_MAP? netlist itself must not contain C99 system ids
    lcsc_sync = gen.get("lcsc_sync") or {}

    problems = []
    if key_fail:
        problems.append(f"key-net mismatches: {key_fail}")
    if diff:
        problems.append(f"{len(diff)} nets differ from generator intent")
    if len(comps) != gen.get("partCount"):
        problems.append(f"component count {len(comps)} != generated {gen.get('partCount')}")
    if drc_out["total"] != 0:
        problems.append(f"DRC not clean: total={drc_out['total']} byRule={drc_out['byRule']}")
    if len(gen.get("noConnectMarked") or []) != 28:
        problems.append(f"NC marked {len(gen.get('noConnectMarked') or [])} != 28")
    if svg_errors:
        problems.append(f"SVG errors: {svg_errors}")
    if lcsc_mismatch:
        problems.append(f"BOM v1.7 LCSC mismatches: {len(lcsc_mismatch)}")
    if legacy_c99:
        problems.append(f"legacy/C99 rows in BOM_main_power: {legacy_c99}")
    if netlist_c99:
        problems.append(f"C99 ids in netlist: {netlist_c99}")
    if not lcsc_sync:
        problems.append("gen_report.lcsc_sync missing")
    elif lcsc_sync.get("diff"):
        problems.append(f"lcsc_sync diff: {lcsc_sync.get('diff')}")

    try:
        net_rel = str(NETLIST.relative_to(REPO)).replace("\\", "/")
    except ValueError:
        net_rel = str(NETLIST)
    result = {
        "base": str(OUT_DIR),
        "source": net_rel,
        "schematic": gen.get("schematic"),
        "pages": PAGES,
        "components": len(comps),
        "nets_total": len(nets),
        "pin_connections": pin_total,
        "expected_pin_connections": connected_pins_expected,
        "key_nets_checked": len(KEY_NETS),
        "key_nets_pass": len(KEY_NETS) - len(key_fail),
        "key_net_failures": key_results and {k: key_results[k] for k in key_fail},
        "intent_net_diff": diff,
        "drc": {"errors": drc_out["errors"], "warnings": sum((drc_out["byType"] or {}).values()) - drc_out["errors"],
                "byRule": drc_out["byRule"]},
        "bom_rows": len(rows),
        "bom_crosscheck": tally,
        "bom17_lcsc_match": len(comps) - len(lcsc_mismatch),
        "bom17_lcsc_mismatch": lcsc_mismatch,
        "legacy_c99_hits": legacy_c99,
        "lcsc_sync": {"source": lcsc_sync.get("source"), "map_version": lcsc_sync.get("map_version"),
                      "total": lcsc_sync.get("total"), "matched": lcsc_sync.get("matched"),
                      "replaced_from_lib": lcsc_sync.get("replaced_from_lib"),
                      "placeholder_count": len(lcsc_sync.get("placeholder") or []),
                      "placeholder": lcsc_sync.get("placeholder") or [], "diff": lcsc_sync.get("diff") or []},
        "svgs": svgs,
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
        "problems": problems,
        "pass": not problems,
    }
    (OUT_DIR / "verify_main.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("key_net_failures", "nets")}, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
