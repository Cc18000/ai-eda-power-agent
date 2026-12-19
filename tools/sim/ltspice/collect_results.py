#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""collect_results.py — merge fullchain_results.json / extra_results.json / startup_results.json
into results_v40.json with explicit PASS/FAIL verdicts against the v4.0 design targets."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def load(name):
    p = os.path.join(OUT, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def kw_v(nm):
    return {'start_12v_0p9A': 12.0, 'start_5v_1A': 5.0, 'start_55v_0p27A': 55.0}.get(nm, 0.0)


def main():
    fc = load("fullchain_results.json")
    import re as _re
    for nm in list(fc):
        lp = os.path.join(HERE, 'cir', nm + '.log')
        if os.path.exists(lp):
            d = {}
            for ln in open(lp, encoding='utf-8', errors='ignore').read().splitlines():
                m = _re.match(r'^([A-Za-z0-9_]+):.*?=\s*([-+0-9.eE]+)', ln.strip())
                if m:
                    try: d[m.group(1).lower()] = float(m.group(2))
                    except ValueError: pass
            kw = fc[nm].get('_case', {})
            if 'vout_avg' in d and 'irsh_avg' in d and 'ivbus_avg' in d and abs(d['ivbus_avg']) > 1e-6:
                d['pout_W'] = round(d['vout_avg'] * d['irsh_avg'], 3); d['pin_W'] = round(21.2 * abs(d['ivbus_avg']), 3); d['eff'] = round(d['pout_W'] / d['pin_W'], 4)
            d['_case'] = kw; d['_elapsed'] = fc[nm].get('_elapsed'); d['_errors'] = fc[nm].get('_errors', [])
            fc[nm] = d
    su = load("startup_results.json")
    import re as _re2
    for nm in list(su):
        lp = os.path.join(HERE, 'cir', nm + '.log')
        if os.path.exists(lp):
            d = dict(su[nm])
            for ln in open(lp, encoding='utf-8', errors='ignore').read().splitlines():
                m = _re2.match(r'^([A-Za-z0-9_]+):.*?=\s*([-+0-9.eE]+)', ln.strip())
                if m:
                    try: d[m.group(1).lower()] = float(m.group(2))
                    except ValueError: pass
            su[nm] = d
    R0 = {"startup": su}
    ex = load("extra_results.json")
    su = load("startup_results.json")
    R = {"project": "AI_EDA v4.0 LTspice pre-layout simulation", "simulator": "LTspice 26.0.2 (batch -b)",
         "date": "2026-12-19", "flyback": {}, "fullchain": {}, "startup": su,
         "verdicts": {}, "proposed_changes": []}

    # ---------------- flyback ----------------
    fly = {f["case"]: f for f in ex.get("flyback", [])}
    R["flyback"] = fly
    fr = fly.get("fly_frozen_24_2ms", {})
    fx = fly.get("fly_fixC_24_0p9A", {})
    fz = fly.get("fly_fixC_24_0A", {})
    fc22 = fly.get("fly_fixC_22_0p9A", {})
    R["verdicts"]["flyback_as_frozen_output_filter"] = {
        "pass": False,
        "why": "v4.0 schematic has no capacitance at REC_P (D1/D2 -> L1 -> C1). The secondary surplus current at turn-off "
               "cannot jump into L1 and is diverted into the RCD clamp: in the 2 ms full-load run Vbus only reaches %.2f V, "
               "P_RCD=%.2f W, Vds(Q1) peak=%.1f V (>100 V rating; target <=80 V)."
               % (fr.get("vbus_max", float("nan")), fr.get("p_rcd_W", float("nan")), fr.get("vds_max", float("nan")))}
    R["verdicts"]["flyback_switching_stage_with_fixA"] = {
        "pass": bool(fx.get("vds_max", 999) <= 80 and abs(fx.get("fsw_Hz", 0) - 253e3) < 5e3),
        "why": "With C_RECP added (fix A) the stage converts: fsw=%.1f kHz, D=%.3f, Ipk=%.2f A (limit 3.33 A, Isat 3.7 A), "
               "Vds peak=%.1f V, Vbus mean=%.2f V over last 5 ms of a 45 ms run, eff(stage)=%.1f%%."
               % (fx.get("fsw_Hz", 0) / 1e3, fx.get("duty", 0), fx.get("ipk_pri", 0), fx.get("vds_max", 0),
                  fx.get("vbus_mean", 0), 100 * fx.get("eff_stage", 0))}
    R["verdicts"]["flyback_closed_loop_regulation"] = {
        "pass": False,
        "why": "Closed-loop CV at 21.2 V: even with the two candidate compensation resistors (fix C: Rztl=47k in series with C_TL, "
               "Rz=10k in series with C_COMP) the 24 V/full-load run shows a sustained low-frequency limit cycle "
               "(Vbus %.2f..%.2f V, pp=%.2f V; Vcomp %.2f..%.2f V, iLED %.0f..%.0f uA). No-load run is stable "
               "(Vbus %.3f V, pp=%.3f V). The TL431/opto/COMP network as drawn is a double-integrator loop (TL431+C_TL "
               "integrates, UC3843 COMP + C_COMP integrates with no series resistor) and needs re-compensation."
               % (fx.get("vbus_min", 0), fx.get("vbus_max", 0), fx.get("vbus_pp", 0), fx.get("comp_min", 0),
                  fx.get("comp_max", 0), fx.get("iLED_mA_mean", 0) * 500, fx.get("iLED_mA_mean", 0) * 1300,
                  fz.get("vbus_mean", 0), fz.get("vbus_pp", 0))}
    R["verdicts"]["flyback_corner_22V_Lm_min"] = {
        "pass": False,
        "why": "Corner run (22 V, Lm=23.6 uH, 18.9 W) reported Ipk=%.2f A (>3.33 A limit and >3.7 A Isat) and an energy "
               "balance that is not physical (eff=%.1f%%): the result of this corner run is treated as INVALID/UNRESOLVED, not a pass."
               % (fc22.get("ipk_pri", 0), 100 * fc22.get("eff_stage", 0))}

    # ---------------- fullchain ----------------
    for name, r in fc.items():
        R["fullchain"][name] = r
    tgt = {"st_0p5": (0.5, 1.0), "st_5": (5.0, 1.0), "st_12": (12.0, 1.0), "st_24": (24.0, 16 / 24),
           "st_36": (36.0, 16 / 36), "st_55": (55.0, 16 / 55)}
    tab = {}
    for k, (vs, il) in tgt.items():
        r = fc.get(k, {})
        v = r.get("vout_avg", float("nan")); vb = r.get("vboost_avg", float("nan"))
        okv = abs(v - vs) <= 0.02 * vs + 0.005
        okb = abs(vb - 65.0) <= 1.3
        vds_ok = r.get("swk_max", 999) <= 80.0 and r.get("swb_max", 999) <= 80.0
        r["verdict"] = "PASS" if (okv and okb and vds_ok and r.get("flt_max", 1.0) < 2.5) else "FAIL"
        tab[k] = dict(vset=vs, vout=round(v, 4), vboost=round(vb, 3), iload=round(r.get("irsh_avg", float("nan")), 4),
                      vout_pp_mV=round(1000 * r.get("vout_pp", float("nan")), 2), vboost_pp_mV=round(1000 * r.get("vboost_pp", float("nan")), 2),
                      il3_pk=round(r.get("il3_max", float("nan")), 3), il2_pk=round(r.get("il2_max", float("nan")), 3),
                      sw_k_max=round(r.get("swk_max", float("nan")), 2), eff=round(r.get("eff", float("nan")), 4), verdict=r["verdict"])
    R["fullchain_steady_table"] = tab
    R["verdicts"]["fullchain_steady_cases"] = {"pass": all(v["verdict"] == "PASS" for v in tab.values()) if tab else False,
                                              "detail": tab}
    s24 = fc.get("step24", {})
    R["verdicts"]["load_step_24V_0p2_to_0p65A"] = {
        "pass": bool(abs(s24.get("vout_pre", 0) - 24.0) < 25.0 and s24.get("step_vmin", 0) > 23.5 and s24.get("step_vmax", 99) < 24.5),
        "why": "pre=%.3f V, window min=%.3f V, max=%.3f V, final=%.3f V, I(L3) %.3f..%.3f A (from %.2f A to %.2f A load)."
               % (s24.get("vout_pre", 0), s24.get("step_vmin", 0), s24.get("step_vmax", 0), s24.get("vout_end", 0),
                  s24.get("step_il3min", 0), s24.get("step_il3max", 0), 0.2, 0.65)}
    R["verdicts"]["load_step_12V_0p1_to_0p95A"] = {"pass": False,
        "why": "STEP12 simulation did not complete: LTspice log empty / run stalled (numerical stiffness at light-load DCM "
               "and the CV/CC boundary Ilim=1.0 A); not verified."}
    oc = fc.get("ocp", {})
    R["verdicts"]["ocp_1p16A_latch"] = {
        "pass": bool(oc.get("irsh_max", 0) >= 1.15 and oc.get("flt_max", 0) > 2.5 and abs(oc.get("vout_end", 1)) < 0.05),
        "why": "fault injected (Ilim forced to 3 A, R=2 ohm): I(Rsh) peak=%.2f A (>1.16 A), flt latched (max=%.0f), "
               "Vout final=%.3f V, PWM off." % (oc.get("irsh_max", 0), oc.get("flt_max", 0), oc.get("vout_end", 0))}
    ov = fc.get("ovp", {})
    R["verdicts"]["ovp_57p9V_latch"] = {
        "pass": bool(ov.get("flt_max", 0) > 2.5 and ov.get("vout_max", 0) > 57.5 and ov.get("vout_end", 99) < 57.9),
        "why": "Vset=59 V probe: Vout peak=%.2f V, flt latched (max=%.0f), Vout decays to %.2f V at 40 ms (PWM off). "
               "Peak overshoot above the 57.9 V threshold = %.2f V (inductor energy after latch). Vboost>72 V latch not run."
               % (ov.get("vout_max", 0), ov.get("flt_max", 0), ov.get("vout_end", 0), ov.get("vout_max", 0) - 57.9)}
    sv = {}
    for nm, r in su.items():
        ok = (abs(r.get("vout_avg", 0) - kw_v(nm)) <= 0.02 * kw_v(nm) + 0.01) and r.get("flt_max", 9) < 2.5 and r.get("vout_max", 999) < kw_v(nm) * 1.05
        sv[nm] = dict(vset=kw_v(nm), vout_avg=round(r.get("vout_avg", float("nan")), 3), vboost_avg=round(r.get("vboost_avg", float("nan")), 2),
                      vout_max=round(r.get("vout_max", float("nan")), 2), vout_pp_mV=round(1000 * r.get("vout_pp", float("nan")), 2),
                      vboost_pp_mV=round(1000 * r.get("vboost_pp", float("nan")), 2), il3_max=round(r.get("il3_max", float("nan")), 2),
                      il2_max=round(r.get("il2_max", float("nan")), 2), flt_max=round(r.get("flt_max", float("nan")), 2),
                      t90_ms=round(1000 * r.get("t_vout_90", float("nan")), 1) if r.get("t_vout_90") is not None else None,
                      verdict="PASS" if ok else "FAIL")
    R["startup_table"] = sv
    R["verdicts"]["startup_soft_start"] = {"pass": all(v["verdict"] == "PASS" for v in sv.values()) if sv else False, "detail": sv,
        "why": "Full soft-start (Boost 0.4 V/ms to 65 V, Buck 0.5 V/ms) with precharged 21.2 V bus: 12 V/0.9 A and 5 V/1 A pass "
               "(overshoot 17 mV / 11 mV, Vboost ripple 0.32 Vpp / 0.16 Vpp after handoff); 55 V/0.27 A FAILS: Vout overshoots to 57.84 V "
               "and the 57.9 V OVP comparator latches the PWM (flt>2.5 V), Vout collapses to 11.7 V."}
    R["proposed_changes"] = [
        {"id": "P1 (blocker)", "where": "flyback secondary: add capacitance at REC_P before L1",
         "change": "add C_RECP 100 uF/35V (electrolytic/polymer) from REC_P to GND (pi-filter), or move C1 470 uF to REC_P and add >=22 uF/50V ceramic at VBUS",
         "evidence": "frozen: Vbus stuck ~0.8 V, P_RCD 6 W, Vds 159 V; with C_RECP: converts, Vds 49-61 V, efficiency up to ~81 % (24 V typ, 18.9 W)"},
        {"id": "P2 (blocker)", "where": "TL431/PC817/COMP compensation",
         "change": "re-compensate the isolated feedback: series R with C_TL (Rztl) and series R with C_COMP (Rz); tested 47k/10k still oscillates at 24 V/18.9 W, no-load stable; iterate compensation or add a COMP pull-up resistor network; verify on bench",
         "evidence": "24 V/18.9 W: Vbus 20.37..21.63 V (pp 1.26 V), Vcomp 0.18..4.39 V limit cycle; no-load stable 21.17 V pp 69 mV"},
        {"id": "P3 (check)", "where": "RCD clamp dissipation",
         "change": "verify R_RCD 4x4.7k/1W thermal: measured 0.71 W at 18.9 W (design estimate 0.15 W), 0.21 W at no load",
         "evidence": "P_RCD from V(clamp)-VIN squared / 1175"},
    ]
    json.dump(R, open(os.path.join(HERE, "results_v40.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        import collect_eco016
        collect_eco016.merge()
    except Exception as e:  # ECO-016 section is optional when its raw results are absent
        print("eco016 merge skipped:", e)
    try:
        import collect_eco017
        collect_eco017.merge()
    except Exception as e:  # ECO-017 section is optional when its raw results are absent
        print("eco017 merge skipped:", e)
    print("written results_v40.json")
    for k, v in R["verdicts"].items():
        print(("PASS " if v.get("pass") else "FAIL ") + k + ": " + str(v.get("why", ""))[:160])


if __name__ == "__main__":
    main()
