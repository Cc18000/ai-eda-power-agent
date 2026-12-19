#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ECO-018 leftover: Boost loop margin for L2 tolerance 0.8-1.2 mH. Read-only."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim_loops as SL

OUT = os.path.join(HERE, "out")
P = json.load(open(os.path.join(OUT, "loop_params.json"), encoding="utf-8"))
L_NOM = 1.0e-3
L_LIST = [0.8e-3, 0.9e-3, 1.0e-3, 1.1e-3, 1.2e-3]
PWR_LIST = [14.0, 7.0, 3.5, 25.0]
VOUT_LIST = [65.0, 60.0, 45.0, 30.0]
VIN_LIST = [21.2, 21.14, 19.76, 19.2]

bode = []
for L in L_LIST:
    SL.BOOST["L"] = L
    for Vout in VOUT_LIST:
        for Pw in PWR_LIST:
            R = Vout * Vout / Pw
            for Vg in VIN_LIST:
                H = SL.plant_freq(SL.boost_plant_ss(Vout, Vg, R, L=L)) * (
                    SL.k_boost(P["boost"], Vg, Vout) * SL.comp_unit_freq(P["boost"]))
                cr, gm = SL.margins(H)
                ok = len(cr) == 1 and cr[0][1] >= 45.0 and (gm is not None and gm >= 8.0)
                row = {"L_mH": round(L * 1e3, 2), "Vout_V": Vout, "Pout_W": Pw, "Vin_V": Vg,
                       "n_cross": len(cr), "pass": bool(ok)}
                row["fc_Hz"] = None if not cr else round(cr[0][0], 2)
                row["PM_deg"] = None if not cr else round(cr[0][1], 2)
                row["GM_dB"] = None if gm is None else round(gm, 2)
                bode.append(row)

steps = []
for L in (0.8e-3, 1.0e-3, 1.2e-3):
    SL.BOOST["L"] = L
    R14 = 65.0 ** 2 / 14.0
    R7 = 65.0 ** 2 / 7.0
    for label, R0, R1 in (("14W_to_7W", R14, R7), ("7W_to_14W", R7, R14)):
        rec = SL.sim_boost(P["boost"], Vg=21.2, Vout=65.0, R0=R0, R1=R1, tstep=20e-3, T=120e-3)
        m = SL.step_metrics(rec, 20e-3, 65.0, 2.0, 0.5, 0.25, lim1=5.0, lim2=12.0)
        m["L_mH"] = round(L * 1e3, 2)
        m["case"] = label
        m["pass"] = bool(m["dev_pass"] and m["band1_pass"] and m["band2_pass"])
        steps.append(m)
SL.BOOST["L"] = L_NOM

summary = []
for L in L_LIST:
    rows = [r for r in bode if r["L_mH"] == round(L * 1e3, 2)]
    pms = [r["PM_deg"] for r in rows if r["PM_deg"] is not None]
    gms = [r["GM_dB"] for r in rows if r["GM_dB"] is not None]
    fcs = [r["fc_Hz"] for r in rows if r["fc_Hz"] is not None]
    worst = min((r for r in rows if r["PM_deg"] is not None), key=lambda r: r["PM_deg"])
    summary.append({"L_mH": round(L * 1e3, 2), "n": len(rows),
                    "pass": sum(1 for r in rows if r["pass"]),
                    "PM_min": min(pms) if pms else None,
                    "GM_min": min(gms) if gms else None,
                    "fc_min": min(fcs) if fcs else None,
                    "fc_max": max(fcs) if fcs else None,
                    "worst": worst})
fails = [r for r in bode if not r["pass"]]
out = {"note": "Boost loop avg model margin vs L2 +/-20% (C53190548 1mH +/-20%); criteria single crossing, PM>=45, GM>=8",
       "summary": summary, "fails": fails, "steps": steps, "bode": bode}
json.dump(out, open(os.path.join(OUT, "l2_tol_check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

lines = ["# L2 +/-20% (0.8-1.2 mH) Boost loop margin check (ECO-018 leftover)", "",
         "Model: sim_loops.py average CCM + 10 kHz digital Type-III + 1 tick delay; criteria single crossing, PM>=45 deg, GM>=8 dB.", "",
         "| L2 (mH) | cases | pass | PM_min (deg) | GM_min (dB) | fc range (Hz) | worst case |", "|---|---|---|---|---|---|---|"]
for s in summary:
    w = s["worst"]
    lines.append("| %.2f | %d | %d | %.2f | %.2f | %.1f-%.1f | Vout=%gV Pout=%gW Vin=%gV |" % (
        s["L_mH"], s["n"], s["pass"], s["PM_min"], s["GM_min"], s["fc_min"], s["fc_max"],
        w["Vout_V"], w["Pout_W"], w["Vin_V"]))
if fails:
    lines.append("")
    lines.append("FAIL rows: " + json.dumps(fails, ensure_ascii=False))
lines += ["", "## Step response 65V, Vbus=21.2V (14W<->7W)", "",
          "| L2 (mH) | case | max dev (V) | t_0.5V (ms) | t_0.25V (ms) | final (V) | verdict |", "|---|---|---|---|---|---|---|"]
for m in steps:
    lines.append("| %.2f | %s | %.3f | %.2f | %.2f | %.3f | %s |" % (
        m["L_mH"], m["case"], m["dev_V"], m["t_band1_ms"], m["t_band2_ms"], m["final_V"], "PASS" if m["pass"] else "FAIL"))
open(os.path.join(OUT, "l2_tol_report.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

for s in summary:
    print("L2=%.2f mH: %d/%d pass, PM_min=%.2f deg, GM_min=%.2f dB, fc %.1f-%.1f Hz" % (
        s["L_mH"], s["pass"], s["n"], s["PM_min"], s["GM_min"], s["fc_min"], s["fc_max"]))
for m in steps:
    print("step L2=%.2f %s dev=%.3f band1=%.2f band2=%.2f final=%.3f %s" % (
        m["L_mH"], m["case"], m["dev_V"], m["t_band1_ms"], m["t_band2_ms"], m["final_V"], "PASS" if m["pass"] else "FAIL"))
print("TOTAL FAIL rows:", len(fails), "step fails:", sum(1 for m in steps if not m["pass"]))
sys.exit(0 if (not fails and all(m["pass"] for m in steps)) else 1)
