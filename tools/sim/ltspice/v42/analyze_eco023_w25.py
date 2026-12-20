#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_eco023_w25.py - evaluate ECO-023 step-1 25 W feasibility runs (cir/eco023_w25).

Metrics: Vbus (21.2 +/-0.2 V), Vout/VOUT_TERM vs setpoint, Vboost, single-cycle primary peaks
(alternation = subharmonic detector), peak %Isat (POE51Q Isat 4.7 A), efficiency, flt/BKIN.
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from raw_read import read_raw

D = HERE / "cir" / "eco023_w25"

CASES = {
    "w25_22v":       dict(vin=22, vset=24.0, iload=1.0, lm=22.2),
    "w25_22v_lmmin": dict(vin=22, vset=24.0, iload=1.0, lm=22.2 * 0.9),
    "w25_24v":       dict(vin=24, vset=24.0, iload=1.0, lm=22.2),
    "w25_36v":       dict(vin=24, vset=36.0, iload=0.69, lm=22.2),
    "w25_55v":       dict(vin=24, vset=55.0, iload=0.45, lm=22.2),
    "e23_ocp_5v_2ohm": dict(vin=24, vset=5.0, iload=2.5, lm=22.2, iset=3.0),
}
ISAT = 4.7


def parse_log(p: Path) -> dict:
    d = {}
    if not p.exists():
        return d
    txt = p.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r"^([a-z0-9_]+):\s+(.*)$", txt, re.M):
        line = m.group(2)
        mm = re.search(r"\bAT\s+([-+0-9.eE]+)", line) or re.search(r"=\s*([-+0-9.eE]+)", line)
        if mm:
            try:
                d[m.group(1)] = float(mm.group(1))
            except ValueError:
                pass
    m = re.search(r"Total elapsed time:\s+([0-9.]+)", txt)
    d["_elapsed"] = float(m.group(1)) if m else None
    d["_done"] = "Total elapsed time" in txt
    return d


def peak_stats(x, t, t0, t1, thr):
    s = (t >= t0) & (t <= t1)
    xs = x[s]
    ts = t[s]
    idx = np.where((xs[1:-1] > xs[:-2]) & (xs[1:-1] >= xs[2:]) & (xs[1:-1] > thr))[0] + 1
    peaks = xs[idx]
    tpk = ts[idx]
    if len(peaks) < 4:
        return dict(n=int(len(peaks)), mean=float("nan"), std=float("nan"), mn=float("nan"), mx=float("nan"),
                    alt=float("nan"), oe=float("nan"))
    mean = float(peaks.mean())
    std = float(peaks.std())
    # alternation: alternating component = mean(|p[k]-p[k-1]|)/2 vs cycle-to-cycle mean
    diffs = np.abs(np.diff(peaks))
    alt = float(np.mean(diffs) / 2.0 / mean) if mean > 0 else float("nan")
    # odd/even difference (only if even count)
    odd = peaks[0::2]; even = peaks[1::2]
    n2 = min(len(odd), len(even))
    oe = float(abs(odd[:n2].mean() - even[:n2].mean()) / mean) if n2 > 0 else float("nan")
    return dict(n=int(len(peaks)), mean=mean, std=std, mn=float(peaks.min()), mx=float(peaks.max()),
                alt=alt, oe=oe)


def evaluate(name, spec):
    logp = D / (name + ".log"); rawp = D / (name + ".raw")
    m = parse_log(logp)
    rec = {"case": name, "spec": spec, "elapsed_s": m.get("_elapsed"), "done": bool(m.get("_done"))}
    if not logp.exists() or not rawp.exists() or not m.get("_done"):
        rec["status"] = "INCOMPLETE"; return rec
    rd = read_raw(str(rawp), max_points=800000)
    t = rd["t"]; nm = [n.lower() for n in rd["names"]]
    N = {n: i for i, n in enumerate(nm)}

    def C(n):
        k = n.lower()
        return rd["V"][:, N[k] - 1].astype(float) if k in N else None

    tstop = float(t[-1]); win0 = max(0.0, tstop - 0.012)

    def avg(v, a=win0, b=tstop):
        s = (t >= a) & (t <= b)
        return float(v[s].mean()) if s.any() else float("nan")

    def pp(v, a=win0, b=tstop):
        s = (t >= a) & (t <= b)
        return float(np.ptp(v[s])) if s.any() else float("nan")

    vo = C("V(VOUT)"); vt = C("V(VOUT_TERM)"); vb = C("V(VBOOST)"); vbus = C("V(VBUS)")
    ir = C("I(Rsh)"); ip = C("I(L_T1P)"); il2 = C("I(L2)"); il3 = C("I(L3)"); iv = C("I(V_J1)")
    flt = C("V(m_flt)"); bkin = C("V(BKIN)"); run = C("V(m_run)")
    ipk_wave = -ip  # positive primary switch current
    alt = peak_stats(ipk_wave, t, win0, tstop, 0.5)
    rec.update(dict(
        vbus_avg=avg(vbus), vbus_min=float(vbus[t >= win0].min()), vbus_max=float(vbus[t >= win0].max()), vbus_pp=pp(vbus),
        vout_term_avg=avg(vt), vout_term_end=float(vt[-1]), vout_avg=avg(vo), vout_pp=pp(vo), vout_max=float(vo.max()),
        vout_term_max=float(vt.max()),
        vboost_avg=avg(vb), vboost_max=float(vb.max()),
        irsh_avg=avg(ir), irsh_pp=pp(ir), iin_avg=avg(iv),
        il2_max=float(il2.max()), il3_max=float(il3.max()),
        ipk_mean=alt["mean"], ipk_max=alt["mx"], ipk_min=alt["mn"], ipk_std=alt["std"], npeaks=alt["n"],
        alt_ratio=alt["alt"], oe_diff=alt["oe"],
        ipk_abs_max=float(ipk_wave.max()), ipk_abs_max_win=float(ipk_wave[t >= win0].max()),
        flt_max=float(flt.max()), bkin_min_after250ms=float(bkin[t > 0.25].min()) if (t > 0.25).any() else None,
        reached_run=bool((run > 0.5).any()),
    ))
    vin = avg(C("V(VIN_PROT)"))
    rec["vin_avg"] = vin
    pin = vin * abs(rec["iin_avg"])
    pout = rec["vout_term_avg"] * rec["irsh_avg"]
    rec["pin_w"] = pin; rec["pout_w"] = pout
    rec["eff_pct"] = 100.0 * pout / pin if pin > 0 else float("nan")
    return rec


def main():
    res = {}
    for name, spec in CASES.items():
        try:
            res[name] = evaluate(name, spec)
        except Exception as e:
            res[name] = {"case": name, "status": "ERROR", "error": repr(e)}
    (D / "eco023_w25_summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    hdr = "%-14s %-7s %-7s %-8s %-7s %-7s %-7s %-7s %-7s %-6s %-6s %-6s %-5s" % (
        "case", "Vbus", "VbusPP", "Vout", "Vbst", "Iout", "IpkMean", "IpkMax", "alt%", "n", "eff%", "flt", "stat")
    print(hdr)
    for name, r in res.items():
        if r.get("status"):
            print("%-14s %s" % (name, r.get("status") or r.get("error"))); continue
        ok = []
        if abs(r["vbus_avg"] - 21.2) <= 0.2: ok.append("Vbus")
        if abs(r["vout_term_avg"] - r["spec"]["vset"]) <= 0.01 * r["spec"]["vset"] + 0.1: ok.append("Vout")
        if r["ipk_abs_max_win"] <= 4.0: ok.append("Ipk<=4.0")
        if (r["oe_diff"] if not np.isnan(r["oe_diff"]) else 1) < 0.10: ok.append("noAlt")
        if r["flt_max"] < 0.1: ok.append("noFlt")
        print("%-14s %-7.3f %-7.3f %-8.3f %-7.2f %-7.3f %-7.2f %-7.2f %-7.1f %-6d %-6.1f %-6.2f %s" % (
            name, r["vbus_avg"], r["vbus_pp"], r["vout_term_avg"], r["vboost_avg"], r["irsh_avg"],
            r["ipk_mean"], r["ipk_max"], 100 * (r["alt_ratio"] or 0), r["npeaks"], r["eff_pct"], r["flt_max"], ",".join(ok)))
    print("peak %Isat: " + ", ".join("%s %.1f%%" % (k, 100 * v.get("ipk_max", float("nan")) / ISAT) for k, v in res.items() if "ipk_max" in v))


if __name__ == "__main__":
    main()
