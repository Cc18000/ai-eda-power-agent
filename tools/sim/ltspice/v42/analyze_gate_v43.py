#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_gate_v43.py - evaluate the 8 v4.3 whole-circuit gate cases from logs + raws.

Inputs : tools/sim/ltspice/v42/cir/gate_v43/{case}.log + {case}.raw
Outputs: cir/gate_v43/gate_v43_summary.json, cir/gate_v43/gate_v43_summary.md
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from raw_read import read_raw

OUT = HERE / "cir" / "gate_v43"

CASES = {
    "cold_0p5v_R": dict(vset=0.5, vin=24, iload=0.95, vout_tol=0.06, kind="cold"),
    "cold_5v_R": dict(vset=5.0, vin=24, iload=0.95, vout_tol=0.10, kind="cold"),
    "cold_24v_R": dict(vset=24.0, vin=24, iload=0.55, vout_tol=0.30, kind="cold"),
    "cold_55v_R": dict(vset=55.0, vin=24, iload=0.235, vout_tol=0.80, kind="cold"),
    "cold_22v_24v_R": dict(vset=24.0, vin=22, iload=0.55, vout_tol=0.30, kind="cold"),
    "cold_26v_24v_R": dict(vset=24.0, vin=26, iload=0.55, vout_tol=0.30, kind="cold"),
    "ocp_5v_2ohm": dict(vset=5.0, vin=24, iload=2.5, kind="ocp"),
    "ovp_59v_hw": dict(vset=59.0, vin=24, iload=0.09, kind="ovp"),
}


def parse_log(p: Path) -> dict:
    d = {}
    if not p.exists():
        return d
    txt = p.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r"^([a-z0-9_]+):\s+(.*)$", txt, re.M):
        line = m.group(2)
        mm = re.search(r"\bAT\s+([-+0-9.eE]+)", line)
        if mm:
            try:
                d[m.group(1)] = float(mm.group(1))
            except ValueError:
                pass
            continue
        mm = re.search(r"=\s*([-+0-9.eE]+)", line)
        if mm:
            try:
                d[m.group(1)] = float(mm.group(1))
            except ValueError:
                pass
    d["_elapsed"] = None
    m = re.search(r"Total elapsed time:\s+([0-9.]+)", txt)
    if m:
        d["_elapsed"] = float(m.group(1))
    d["_meas_fail"] = re.findall(r'Measurement "([^"]+)" FAIL', txt)
    return d


def main():
    summary = {}
    for name, spec in CASES.items():
        log = OUT / (name + ".log")
        raw = OUT / (name + ".raw")
        m = parse_log(log)
        rec = {"case": name, "spec": spec, "meas": m}
        rd = None
        if raw.exists() and m:
            try:
                rd = read_raw(str(raw), max_points=400000)
                t = rd["t"]
                N = {n.lower(): i for i, n in enumerate(rd["names"])}

                def C(n):
                    return rd["V"][:, N[n.lower()] - 1].astype(float) if n.lower() in N else None

                vt = C("V(vout_term)")
                vo = C("V(vout)")
                vb = C("V(vboost)")
                vbus = C("V(vbus)")
                flt = C("V(m_flt)")
                bkin = C("V(bkin)")
                run = C("V(m_run)")
                hoff = C("V(m_hoff)")
                ben = C("V(m_ben)")
                b5 = C("V(m_b5)")
                b6 = C("V(m_b6)")
                ovs = C("V(m_ovs)")
                gd = C("V(m_gd)")
                i5 = C("I(Rsh)")
                aux = {}
                if flt is not None:
                    idx = np.where(flt > 0.5)[0]
                    aux["t_flt"] = float(t[idx[0]]) if len(idx) else None
                    aux["flt_end"] = float(flt[-1])
                    aux["flt_max"] = float(flt.max())
                if bkin is not None:
                    aux["bkin_end"] = float(bkin[-1])
                    aux["bkin_min_all"] = float(bkin.min())
                    if len(t) > 10:
                        sel = t > 0.15
                        aux["bkin_min_after150ms"] = float(bkin[sel].min()) if sel.any() else None
                if run is not None:
                    idx = np.where(run > 0.5)[0]
                    aux["t_run"] = float(t[idx[0]]) if len(idx) else None
                if hoff is not None:
                    idx = np.where(hoff > 0.5)[0]
                    aux["t_hoff"] = float(t[idx[0]]) if len(idx) else None
                if ben is not None:
                    idx = np.where(ben > 0.5)[0]
                    aux["t_ben"] = float(t[idx[0]]) if len(idx) else None
                if b5 is not None:
                    aux["b5_end"] = float(b5[-1])
                    aux["b5_max"] = float(b5.max())
                if b6 is not None:
                    aux["b6_end"] = float(b6[-1])
                    aux["b6_max"] = float(b6.max())
                if ovs is not None:
                    aux["ovs_n"] = int(np.sum(np.diff((ovs > 0.5).astype(int)) == 1))
                if gd is not None:
                    aux["gd_n"] = int(np.sum(np.diff((gd > 0.5).astype(int)) == 1))
                # last-10ms stats from raw
                if t[-1] > 0.05:
                    sel = t >= t[-1] - 0.01
                    for label, arr in (("vout_term", vt), ("vout", vo), ("vboost", vb), ("vbus", vbus), ("irsh", i5)):
                        if arr is not None:
                            aux[label + "_avg"] = float(arr[sel].mean())
                            aux[label + "_pp"] = float(arr[sel].max() - arr[sel].min())
                    aux["vout_max"] = float(vo.max()) if vo is not None else None
                    aux["vboost_max"] = float(vb.max()) if vb is not None else None
                    aux["vout_term_max"] = float(vt.max()) if vt is not None else None
                rec["raw"] = aux
            except Exception as e:  # pragma: no cover
                rec["raw_error"] = repr(e)

        # ---------------- pass criteria
        fails = []
        if not m or m.get("_elapsed") is None:
            fails.append("simulation did not finish")
        kind = spec["kind"]
        if not fails:
            vbus_avg = m.get("vbus_avg", 0.0)
            vbo_avg = m.get("vboost_avg", 0.0)
            vbo_max = m.get("vboost_max", 0.0)
            vout_t = m.get("vout_term_avg", 0.0)
            vout_t_end = m.get("vout_term_end", 0.0)
            flt_max = m.get("flt_max", 0.0)
            flt_end = m.get("flt_end", 0.0)
            irsh_avg = m.get("irsh_avg", 0.0)
            il3_avg = m.get("il3_avg", 0.0)
            if not (19.5 <= vbus_avg <= 23.8):
                fails.append(f"vbus_avg {vbus_avg:.2f} out of 19.5-23.8")
            if kind == "cold":
                if flt_max > 0.1:
                    fails.append(f"fault latched (flt_max={flt_max:.2f})")
                if not (63.3 <= vbo_avg <= 66.2):
                    fails.append(f"vboost_avg {vbo_avg:.2f} not in 63.3-66.2")
                if vbo_max > 69.0:
                    fails.append(f"vboost_max {vbo_max:.2f} > 69.0 (guard 66.5, abs OVP 72V)")
                il2max = m.get("il2_max", 0.0)
                if il2max > 2.5:
                    fails.append(f"L2 peak current {il2max:.2f}A > 2.5A")
                if abs(vout_t - spec["vset"]) > spec["vout_tol"]:
                    fails.append(f"vout_term {vout_t:.3f} vs target {spec['vset']} (tol {spec['vout_tol']})")
                if abs(vout_t_end - spec["vset"]) > spec["vout_tol"]:
                    fails.append(f"vout_term_end {vout_t_end:.3f} vs target {spec['vset']}")
                if abs(irsh_avg - spec["iload"]) > 0.06 * spec["iload"] + 0.01:
                    fails.append(f"irsh_avg {irsh_avg:.3f} vs load {spec['iload']}")
                aux = rec.get("raw", {})
                if aux.get("bkin_min_after150ms") is not None and aux["bkin_min_after150ms"] < 2.5:
                    fails.append(f"BKIN low in steady state ({aux['bkin_min_after150ms']:.2f}V)")
            elif kind == "ocp":
                if flt_end < 0.9:
                    fails.append(f"fault not latched (flt_end={flt_end:.2f})")
                imax = m.get("irsh_max", 0.0)
                if not (1.02 <= imax <= 1.30):
                    fails.append(f"OCP trip current I(Rsh)_max {imax:.3f}A not in 1.02-1.30")
                if m.get("vout_end", 1.0) > 0.2:
                    fails.append(f"output not shut down (vout_end={m.get('vout_end')})")
                aux = rec.get("raw", {})
                if aux.get("bkin_min_all") is not None and aux["bkin_min_all"] > 0.4:
                    fails.append("BKIN never pulled low by U8")
            elif kind == "ovp":
                if flt_end < 0.9:
                    fails.append(f"fault not latched (flt_end={flt_end:.2f})")
                vmax = m.get("vout_max", 0.0)
                if not (57.0 <= vmax <= 59.0):
                    fails.append(f"HW OVP threshold Vout_max {vmax:.2f} not in 57.0-59.0")
                aux = rec.get("raw", {})
                if aux.get("bkin_min_all") is not None and aux["bkin_min_all"] > 0.4:
                    fails.append("BKIN never pulled low by U8")
                vt = rec.get("raw", {}).get("vout_term_avg")
                if vt is not None and vt > 0.85 * vmax:
                    fails.append(f"output not decaying after OVP (vout_term_avg {vt:.1f}V vs peak {vmax:.1f}V)")
                aux = rec.get("raw", {})
                if aux.get("vout_term_end", 0) is not None and aux.get("vout_term_end", 0) > 0.8 * vmax:
                    fails.append(f"output not decaying after OVP (vout_term_end {aux.get('vout_term_end'):.1f}V)")
        rec["fails"] = fails
        rec["pass"] = len(fails) == 0
        summary[name] = rec
        print(f"{name:16s} {'PASS' if rec['pass'] else 'FAIL'}  " + ("; ".join(fails) if fails else ""))

    (OUT / "gate_v43_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    # markdown table
    lines = ["# v4.3 整机仿真门禁汇总（8 工况）", "",
             "| 工况 | 结果 | Vbus avg (V) | Vboost avg (V) | Vboost max (V) | Vboost pp (V) | Vout_term avg (V) | Vout max (V) | Iload avg (A) | IL2 max (A) | BKIN min (V) | flt_max | 备注 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, rec in summary.items():
        m = rec["meas"]
        raw = rec.get("raw", {})
        g = lambda k, fmt="%.3f": (fmt % m[k]) if k in m else "-"
        note = "; ".join(rec["fails"]) if rec["fails"] else "ok"
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            name, "PASS" if rec["pass"] else "**FAIL**", g("vbus_avg"), g("vboost_avg"), g("vboost_max"), g("vboost_pp"),
            g("vout_term_avg"), g("vout_max"), g("irsh_avg"), g("il2_max", "%.2f"),
            ("%.3f" % (raw["bkin_min_after150ms"] if raw.get("bkin_min_after150ms") is not None else raw["bkin_min_all"])) if (raw.get("bkin_min_all") is not None) else "-",
            g("flt_max", "%.2f"), note))
    lines.append("")
    lines.append("时间点（raw 提取）：")
    for name, rec in summary.items():
        raw = rec.get("raw", {})
        if raw:
            lines.append("- %s：t_ben=%s ms, t_hoff=%s ms, t_run=%s ms, t_flt=%s ms, ovs 触发 %s 次, guard 触发 %s 次" % (
                name,
                ("%.1f" % (raw["t_ben"] * 1e3)) if raw.get("t_ben") else "-",
                ("%.1f" % (raw["t_hoff"] * 1e3)) if raw.get("t_hoff") else "-",
                ("%.1f" % (raw["t_run"] * 1e3)) if raw.get("t_run") else "-",
                ("%.1f" % (raw["t_flt"] * 1e3)) if raw.get("t_flt") else "-",
                raw.get("ovs_n", "-"), raw.get("gd_n", "-")))
    (OUT / "gate_v43_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT / "gate_v43_summary.md")


if __name__ == "__main__":
    main()
