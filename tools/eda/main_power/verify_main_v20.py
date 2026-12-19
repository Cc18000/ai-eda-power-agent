#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_main_v20.py — verify schematic v2.0 (ECO-012) from the real JLCEDA Pro export.

Inputs under --base (default hardware/eda/main_power_v20):
  Netlist_main_power.net, gen_report.json, export_report.json,
  Schematic_main_power_<page>.svg x7 (standalone), ../bom/BOM_v2.0.csv
Outputs: verify_main.json, BOM_main_power.csv, bom_crosscheck.csv, drc_summary.json
Checks: all 46 nets exact pin sets; full intent diff; 88 parts / 46 nets / 230 pin connections / 30 NC marked;
        DRC 0 error / 0 warn (ATTRMATCHCODE 0, CHECKFLOATPIN 0); 7 SVGs; BOM v2.0 LCSC+MPN 88/88; no legacy ids.
"""
from __future__ import annotations
import argparse, csv, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--base", default="hardware/eda/main_power_v20")
a = ap.parse_args()
OUT_DIR = (REPO / a.base).resolve() if not Path(a.base).is_absolute() else Path(a.base)
NETLIST = OUT_DIR / "Netlist_main_power.net"
GEN_REPORT_PATH = OUT_DIR / "gen_report.json"
EXPORT_REPORT_PATH = OUT_DIR / "export_report.json"
BOM_V20 = REPO / "hardware" / "bom" / "BOM_v2.0.csv"
PAGES = ["00_Block_Diagram", "01_Input_Protection", "02_Isolation_Module", "03_Boost_Stage",
         "04_Buck_Output", "05_Sense_Protection", "06_Aux_MCU_HMI"]
EXPECT_PARTS, EXPECT_NETS, EXPECT_PINS, EXPECT_NC = 88, 46, 230, 30

KEY_NETS = {
    "12V_RAW": set(["L4-1", "PS1-6"]),
    "12V_SEC": set(["C7-1", "C_A10-1", "C_A8-1", "C_DEC_U5-1", "C_DEC_U6-1", "D9-1", "L4-2", "U11-1", "U5-3", "U6-6"]),
    "3V3": set(["C_D2-1", "C_D3-1", "J3-4", "J5-1", "R10-1", "RL10-1", "RP1-1", "R_OCP-1", "U1-20", "U1-38", "U5-9"]),
    "5V_MCU": set(["C_D1-1", "D14-1", "U1-18"]),
    "5V_SEC": set(["C_A11-1", "C_A12-1", "C_DEC_U7-1", "C_DEC_U8-1", "D14-2", "J4-4", "U11-3", "U7-6", "U8-8"]),
    "BKIN": set(["C_BKIN-1", "R_OCP-2", "U1-1", "U1-2", "U8-1", "U8-7"]),
    "BST_BUCK": set(["C6-1", "D9-2", "U5-6"]),
    "DRV_BOOST": set(["RG5-1", "U6-7"]),
    "DRV_BUCK": set(["RG6-1", "U5-7"]),
    "G5": set(["Q5-1", "RG5-2", "RGS5-1"]),
    "G6": set(["Q6-1", "RG6-2", "RGS6-1"]),
    "GND": set(["C1-2", "C2-2", "C2B-2", "C3-2", "C31-2", "C32-2", "C33-2", "C34-2", "C3B-2", "C3C-2", "C3D-2", "C7-2", "C_A10-2", "C_A11-2", "C_A12-2", "C_A8-2", "C_BKIN-2", "C_D1-2", "C_D2-2", "C_D3-2", "C_DEC_U5-2", "C_DEC_U6-2", "C_DEC_U7-2", "C_DEC_U8-2", "C_OCP-2", "D10-2", "D11-2", "D6-2", "J2-2", "J3-3", "J4-3", "J5-2", "K1-2", "K2-2", "M1-4", "PS1-4", "Q5-3", "R11-2", "R4-2", "R5-2", "R6-2", "R7-2", "R8-2", "RBP1-2", "RGS5-2", "RIN3-2", "RP1-3", "RSD3-1", "U1-19", "U1-39", "U1-40", "U11-2", "U5-12", "U5-13", "U5-2", "U6-3", "U6-4", "U7-2", "U7-3", "U7-7", "U8-4"]),
    "IOUT_ADC": set(["C34-1", "RS4-2", "U1-26", "U8-3"]),
    "I_SENSE": set(["RS4-1", "U7-5"]),
    "KEY_SET": set(["K1-1", "U1-33"]),
    "LED10_A": set(["D10-1", "RL10-2"]),
    "LED11_A": set(["D11-1", "RL11-2"]),
    "NRST": set(["K2-1", "U1-37"]),
    "OCP_TH": set(["C_OCP-1", "RP1-2", "U8-2"]),
    "OLED_SCL": set(["J5-3", "U1-14"]),
    "OLED_SDA": set(["J5-4", "U1-15"]),
    "OVP_REF": set(["R10-2", "R11-1", "U8-6"]),
    "PC13": set(["RL11-1", "U1-22"]),
    "PGND": set(["C0-2", "C0B-2", "C8-2", "C_A7-2", "J1-2", "M1-2", "PS1-2", "RQ7G-2", "TVS1-2"]),
    "PWM_BOOST": set(["RBP1-1", "U1-8", "U6-2"]),
    "PWM_BUCK": set(["RIN3-1", "U1-7", "U5-10"]),
    "Q7_G": set(["D12-2", "Q7-1", "RQ7G-1"]),
    "SD_BUCK": set(["RSD3-2", "U5-11"]),
    "SW_BOOST": set(["D5-2", "L2-2", "Q5-2"]),
    "SW_BUCK": set(["C6-2", "D6-1", "L3-1", "Q6-3", "RGS6-2", "U5-5"]),
    "USART2_RX": set(["J4-2", "U1-28"]),
    "USART2_TX": set(["J4-1", "U1-27"]),
    "VBOOST": set(["C2-1", "C2B-1", "D5-1", "Q6-2", "R3-1", "R4-1"]),
    "VBOOST_ADC": set(["C33-1", "RS3-2", "U1-30"]),
    "VBOOST_DIV": set(["R3-2", "R8-1", "RS3-1"]),
    "VBUS": set(["C1-1", "L2-1", "M1-6", "R2-1"]),
    "VBUS_ADC": set(["C32-1", "RS2-2", "U1-29"]),
    "VBUS_DIV": set(["R2-2", "R7-1", "RS2-1"]),
    "VIN": set(["F1-1", "J1-1"]),
    "VIN_F": set(["F1-2", "Q7-2", "TVS1-1"]),
    "VIN_PROT": set(["C0-1", "C0B-1", "C8-1", "C_A7-1", "D12-1", "M1-1", "PS1-1", "Q7-3"]),
    "VOUT": set(["F2-1", "R1-1", "R5-1", "Rsh-2", "U7-1"]),
    "VOUT_ADC": set(["C31-1", "RS1-2", "U1-25", "U8-5"]),
    "VOUT_DIV": set(["R1-2", "R6-1", "RS1-1"]),
    "VOUT_F": set(["C3-1", "C3B-1", "C3C-1", "C3D-1", "L3-2", "Rsh-1", "U7-8"]),
    "VOUT_TERM": set(["F2-2", "J2-1"]),
}


COMPONENT_KEYS = {
    "DESIGNATOR", "FOOTPRINT", "PARTTYPE", "DESCRIPTION", "Value", "Supplier Part",
    "Manufacturer Part", "Manufacturer", "JLCPCB Part Class", "Supplier Footprint", "Name",
    "LCSC Part Name", "PCB Layer",
}

def parse_components(text):
    comps = []
    for block in re.findall(r"\[\r?\n(.*?)\r?\n\]", text, flags=re.S):
        lines = block.splitlines()
        cur, i = {}, 0
        while i < len(lines):
            key = lines[i].strip()
            if key in COMPONENT_KEYS and i + 1 < len(lines):
                cur[key] = lines[i + 1].strip(); i += 2
            else:
                i += 1
        if "DESIGNATOR" in cur:
            comps.append(cur)
    return comps

def parse_nets(text):
    nets = {}
    for block in re.findall(r"\(\r?\n(.*?)\r?\n\)", text, flags=re.S):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines: continue
        name, pins = lines[0], set()
        for ln in lines[1:]:
            m = re.match(r"^([A-Za-z0-9_]+)-(\d+)\s", ln)
            if m: pins.add(f"{m.group(1)}-{m.group(2)}")
        nets[name] = pins
    return nets

def intent_nets(gen):
    exp = {}
    for p in gen.get("parts", []):
        for pl in p.get("pins", []):
            pin, rest = pl.split(":", 1)
            if "=" in rest and not rest.endswith("=NC"):
                exp.setdefault(rest.split("=", 1)[1], set()).add(f"{p['des']}-{pin}")
    return exp

def expand_designators(cell):
    out = set()
    for tok in re.split(r"[,，\s]+", cell.strip()):
        if not tok: continue
        m = re.match(r"^([A-Za-z_]+)(\d+)-([A-Za-z_]*)(\d+)$", tok)
        if m and (m.group(3) == "" or m.group(1).startswith(m.group(3))):
            for n in range(int(m.group(2)), int(m.group(4)) + 1):
                out.add(f"{m.group(1)}{n}")
        else:
            out.add(tok)
    return out

def norm_mpn(s):
    return (s or "").strip().upper().split("（")[0].split("(")[0].strip()

def main():
    text = NETLIST.read_text(encoding="utf-8", errors="replace")
    comps = parse_components(text)
    nets = parse_nets(text)
    gen = json.loads(GEN_REPORT_PATH.read_text(encoding="utf-8")).get("value", {})
    export = json.loads(EXPORT_REPORT_PATH.read_text(encoding="utf-8")).get("value", {})
    exp = intent_nets(gen)

    key_results, key_fail = {}, []
    for net, pins in KEY_NETS.items():
        got = nets.get(net, set())
        ok = got == set(pins)
        key_results[net] = {"pass": ok, "expected_n": len(pins), "got_n": len(got),
                            "missing": sorted(set(pins) - got), "extra": sorted(got - set(pins))}
        if not ok: key_fail.append(net)
    diff = []
    for net in sorted(set(exp) | set(nets)):
        if exp.get(net, set()) != nets.get(net, set()):
            diff.append({"net": net, "missing": sorted(exp.get(net, set()) - nets.get(net, set())), "extra": sorted(nets.get(net, set()) - exp.get(net, set()))})
    pin_total = sum(len(v) for v in nets.values())

    drc = export.get("drcSummary") or {}
    byType = drc.get("byType") or {}
    errors = byType.get("error", 0) + byType.get("fatalError", 0)
    warnings = byType.get("warn", 0)
    drc_out = {"total": drc.get("total"), "byType": byType, "byRule": drc.get("byRule"), "items": drc.get("items"), "errors": errors, "warnings": warnings}
    (OUT_DIR / "drc_summary.json").write_text(json.dumps(drc_out, ensure_ascii=False, indent=2), encoding="utf-8")

    svgs, svg_errors = [], []
    for pg in PAGES:
        fp = OUT_DIR / f"Schematic_main_power_{pg}.svg"
        if not fp.exists(): svg_errors.append("missing " + fp.name); continue
        txt = fp.read_text(encoding="utf-8", errors="replace")
        if len(txt) < 1000 or "<svg" not in txt: svg_errors.append("invalid " + fp.name); continue
        svgs.append({"file": fp.name, "bytes": fp.stat().st_size})

    groups = {}
    for c in comps:
        key = (c.get("PARTTYPE", ""), c.get("Value", ""), c.get("FOOTPRINT", ""), c.get("Supplier Part", ""),
               c.get("Manufacturer Part", ""), c.get("Manufacturer", ""), c.get("Description", "")[:80])
        groups.setdefault(key, []).append(c.get("DESIGNATOR", ""))
    rows = []
    for (ptype, value, fp, sup, mpn, mfr, desc), refs in sorted(groups.items(), key=lambda kv: sorted(kv[1])[0]):
        rows.append({"Designators": ",".join(sorted(refs)), "Quantity": len(refs), "PartType": ptype, "Value": value,
                     "Footprint": fp, "SupplierPart(LCSC)": sup, "ManufacturerPart": mpn, "Manufacturer": mfr, "Description": desc})
    with (OUT_DIR / "BOM_main_power.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    bom20 = {}
    with BOM_V20.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not re.match(r"^C\d+$", (r.get("LCSC") or "").strip()):
                continue
            for d in expand_designators(r.get("Designator", "")):
                bom20[d] = r
    cross, mismatch = [], []
    for c in sorted(comps, key=lambda x: x["DESIGNATOR"]):
        des = c["DESIGNATOR"]; hit = bom20.get(des)
        ours_lcsc = (c.get("Supplier Part") or "").strip(); ours_mpn = norm_mpn(c.get("Manufacturer Part"))
        row_lcsc = ((hit or {}).get("LCSC") or "").strip(); row_mpn = norm_mpn((hit or {}).get("MPN"))
        ok_lcsc = hit is not None and row_lcsc == ours_lcsc
        ok_mpn = hit is not None and (ours_mpn == row_mpn or row_mpn.startswith(ours_mpn) or ours_mpn.startswith(row_mpn))
        status = "exact" if (ok_lcsc and ok_mpn) else ("lcsc_only" if ok_lcsc else "mismatch")
        if not ok_lcsc: mismatch.append({"designator": des, "ours_lcsc": ours_lcsc, "bom20_lcsc": row_lcsc, "ours_mpn": ours_mpn, "bom20_mpn": row_mpn})
        cross.append({"Designator": des, "OurValue": c.get("Value", ""), "OurLCSC": ours_lcsc, "OurMPN": c.get("Manufacturer Part", ""),
                      "OurFootprint": c.get("FOOTPRINT", ""), "BOM20_LCSC": row_lcsc, "BOM20_MPN": (hit or {}).get("MPN", ""),
                      "BOM20_Value": (hit or {}).get("Value_or_Spec", ""), "Status": status})
    with (OUT_DIR / "bom_crosscheck.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cross[0].keys())); w.writeheader(); w.writerows(cross)
    exact = sum(1 for x in cross if x["Status"] == "exact")
    lcsc_ok = sum(1 for x in cross if x["Status"] in ("exact", "lcsc_only"))

    legacy = sorted(set(re.findall(r"C99\d{4,}|C142702|C5178523|C3775356", text)))
    nc_marked = gen.get("noConnectMarked") or []
    problems = []
    if key_fail: problems.append("key-net mismatches: %s" % key_fail)
    if diff: problems.append("%d nets differ from generator intent" % len(diff))
    if len(comps) != EXPECT_PARTS: problems.append("components %d != %d" % (len(comps), EXPECT_PARTS))
    if len(nets) != EXPECT_NETS: problems.append("nets %d != %d" % (len(nets), EXPECT_NETS))
    if pin_total != EXPECT_PINS: problems.append("pin connections %d != %d" % (pin_total, EXPECT_PINS))
    if len(nc_marked) != EXPECT_NC or len(gen.get("ncPins") or []) != EXPECT_NC: problems.append("NC %d/%d != %d" % (len(nc_marked), len(gen.get("ncPins") or []), EXPECT_NC))
    if errors or drc_out["total"] != 0: problems.append("DRC not clean: total=%s errors=%s byRule=%s" % (drc_out["total"], errors, drc_out["byRule"]))
    if svg_errors: problems.append("SVG errors: %s" % svg_errors)
    if len(svgs) != len(PAGES): problems.append("SVG count %d != %d" % (len(svgs), len(PAGES)))
    if lcsc_ok != EXPECT_PARTS: problems.append("BOM v2.0 LCSC mismatch: %d/%d" % (lcsc_ok, EXPECT_PARTS))
    if exact != EXPECT_PARTS: problems.append("BOM v2.0 MPN/LCSC exact: %d/%d" % (exact, EXPECT_PARTS))
    if legacy: problems.append("legacy ids in netlist: %s" % legacy)
    if gen.get("errorCount"): problems.append("generator errors: %s" % gen.get("errorCount"))
    if gen.get("collisionCount"): problems.append("endpoint collisions: %s" % gen.get("collisionCount"))
    if (gen.get("schematic") or {}).get("name") != "Schematic_main_power": problems.append("schematic name: %s" % (gen.get("schematic") or {}).get("name"))

    result = {
        "base": str(OUT_DIR),
        "schematic": gen.get("schematic"),
        "pages": PAGES,
        "components": len(comps),
        "nets_total": len(nets),
        "pin_connections": pin_total,
        "key_nets_checked": len(KEY_NETS),
        "key_nets_pass": len(KEY_NETS) - len(key_fail),
        "key_net_failures": {k: key_results[k] for k in key_fail},
        "intent_net_diff": diff,
        "drc": {"errors": errors, "warnings": warnings, "total": drc_out["total"], "byRule": drc_out["byRule"]},
        "nc_pins": len(gen.get("ncPins") or []),
        "no_connect_marked": len(nc_marked),
        "grid": gen.get("grid"),
        "bom_rows": len(rows),
        "bom_v20_lcsc_match": lcsc_ok,
        "bom_v20_exact": exact,
        "bom_v20_mismatch": mismatch,
        "legacy_hits": legacy,
        "svgs": svgs,
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
        "problems": problems,
        "pass": not problems,
    }
    (OUT_DIR / "verify_main.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("key_net_failures", "nets", "svgs")}, ensure_ascii=False, indent=2))
    return 0 if not problems else 1

if __name__ == "__main__":
    sys.exit(main())
