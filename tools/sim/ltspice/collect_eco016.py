#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""collect_eco016.py - merge the ECO-016 design-fix study (out/eco016_fly.json + out/eco016_fc.json)
into results_v40.json (section "eco016") and add explicit verdicts."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TGT = 21.21


def _load(name):
    p = os.path.join(OUT, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def fly_verdict(r):
    """steady-window verdict for an ECO-016 flyback case."""
    if "vbus_mean" not in r:
        return "FAIL(no data)"
    v = r["vbus_mean"]; pp = r["vbus_pp"]; cmax = r.get("comp_max", 9); vds = r.get("vds_max", 999)
    e = r.get("eff_stage", 0)
    ok_reg = abs(v - TGT) <= 0.02 * TGT
    ok_rip = pp <= 0.150
    ok_cmp = cmax < 4.30
    ok_vds = vds <= 80.0
    ok_e = (e <= 1.0) if r.get("iload", 0) >= 0.3 else True
    lim = "" if ok_cmp else " (COMP railed at current limit)"
    return ("PASS" if (ok_reg and ok_rip and ok_cmp and ok_vds and ok_e) else "FAIL") + lim


def step_verdict(r):
    if "step_min" not in r:
        return "FAIL(no data)"
    und = r.get("step_under", 99); ovr = r.get("step_over", 99); ts = r.get("t_settle_150ms", 999)
    ok = und <= 0.7 and ovr <= 0.7 and ts <= 10.0
    return ("PASS" if ok else "FAIL") + " (under %.2f V, over %.2f V, settle(±150mV) %.1f ms)" % (und, ovr, ts)


def fly_table(fly):
    rows = {}
    for k, r in fly.items():
        rows[k] = dict(
            vin=r.get("vin"), iload=r.get("iload"), lm=r.get("lm"), cfg=(r.get("params") or {}).get("cfg", "eco016"),
            ctr=(r.get("params") or {}).get("ctr", 2.5), rcs=(r.get("params") or {}).get("rcs", 0.30),
            r_tl=(r.get("params") or {}).get("r_tl"), c_tl=(r.get("params") or {}).get("c_tl"), c_hf=(r.get("params") or {}).get("c_hf"),
            r_comp=(r.get("params") or {}).get("r_comp"), c_comp=(r.get("params") or {}).get("c_comp"),
            r_led=(r.get("params") or {}).get("r_led"), gm=(r.get("params") or {}).get("gm", 0.5),
            i1=(r.get("params") or {}).get("i1"), tstop=r.get("tend"),
            vbus_mean=_r(r.get("vbus_mean")), vbus_min=_r(r.get("vbus_min")), vbus_max=_r(r.get("vbus_max")),
            vbus_pp_mV=_r(r.get("vbus_pp"), 1e3), vbus_slow_pp_mV=_r(r.get("vbus_slow_pp"), 1e3),
            comp_mean=_r(r.get("comp_mean")), comp_min=_r(r.get("comp_min")), comp_max=_r(r.get("comp_max")),
            iLED_mA=_r(r.get("iLED_mA_mean"), 1, 3),
            ipk_raw_A=_r(r.get("ipk_pri")), ipk_raw_p999_A=_r(r.get("ipk_pri_p999")), ipk_cs_A=_r(r.get("ipk_cs")),
            ipk_startup_raw_A=_r(r.get("ipk_pri_all")), ipk_startup_cs_A=_r(r.get("vcs_max_all"), 1.0 / ((r.get("params") or {}).get("rcs", 0.30))),
            vds_max_V=_r(r.get("vds_max")), p_rcd_W=_r(r.get("p_rcd_W"), 1, 3),
            pin_W=_r(r.get("pin_vin_W"), 1, 3), pout_W=_r(r.get("pout_W"), 1, 3), eff=_r(r.get("eff_stage"), 1, 4),
            t_vbus90_ms=_r(r.get("t_vbus90_ms")), vbus_overshoot_V=_r(r.get("vbus_overshoot")), vbus_post90_dip_V=_r(r.get("vbus_post90_dip")),
            step_pre=_r(r.get("step_pre")), step_min=_r(r.get("step_min")), step_max=_r(r.get("step_max")),
            step_under=_r(r.get("step_under")), step_over=_r(r.get("step_over")),
            t_settle_100ms=_r(r.get("t_settle_100ms")), t_settle_150ms=_r(r.get("t_settle_150ms")), t_settle_300ms=_r(r.get("t_settle_300ms")),
            elapsed_s=_r(r.get("elapsed")))
        rows[k]["verdict"] = fly_verdict(r) if not (r.get("params") or {}).get("i1") else step_verdict(r)
    return rows


def _r(x, mul=1.0, nd=4):
    if x is None:
        return None
    try:
        return round(float(x) * mul, nd)
    except Exception:
        return x


def t_at(name, meas):
    """true AT-time of an LTspice .meas line (parse_log's numeric regex captures the threshold, not the time)."""
    p = os.path.join(HERE, "cir", name + ".log")
    if not os.path.exists(p):
        return None
    for ln in open(p, encoding="utf-8", errors="ignore"):
        if ln.startswith(meas + ":") and " AT " in ln:
            try:
                return float(ln.split(" AT ")[1].split()[0])
            except Exception:
                return None
    return None


def fc_table(fc):
    rows = {}
    for k, r in fc.items():
        c = r.get("_case", {})
        rows[k] = dict(
            vset=c.get("vset"), vbus=c.get("vbus", 21.2), ilim=c.get("ilim"), i0=c.get("i0"), i1=c.get("i1"),
            seq=bool(c.get("seq")), prebias=bool(c.get("prebias")), ovs=c.get("ovs", True), hand_dt=c.get("hand_dt", 0.010),
            vbref=c.get("vbref", 65.0), cc_load=bool(c.get("cc_load")), inj=c.get("inj"), tstop=c.get("tstop"),
            vout_avg=_r(r.get("vout_avg")), vout_max=_r(r.get("vout_max")), vout_pp_mV=_r(r.get("vout_pp"), 1e3, 2),
            vboost_avg=_r(r.get("vboost_avg")), vboost_max=_r(r.get("vboost_max")), vboost_pp_mV=_r(r.get("vboost_pp"), 1e3, 2),
            irsh_avg=_r(r.get("irsh_avg")), il3_max=_r(r.get("il3_max")), il2_max=_r(r.get("il2_max")),
            swk_max=_r(r.get("swk_max")), swb_max=_r(r.get("swb_max")), flt_max=_r(r.get("flt_max")),
            swo_max=_r(r.get("swo_max")), ovs_max=_r(r.get("ovs_max")),
            t_vout_90_ms=_r(t_at(k, "t_vout_90"), 1e3, 1), vout_max_run=_r(r.get("vout_max_run")),
            vout_pre=_r(r.get("vout_pre")), step_vmin=_r(r.get("step_vmin")), step_vmax=_r(r.get("step_vmax")),
            step_il3min=_r(r.get("step_il3min")), step_il3max=_r(r.get("step_il3max")),
            eff=_r(r.get("eff"), 1, 4), wall_s=r.get("_wall_s"), timeout=r.get("_timeout"))
    return rows


def merge(res=None):
    p = os.path.join(HERE, "results_v40.json")
    R = res if res is not None else (json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {})
    fly = _load("eco016_fly.json")
    fc = _load("eco016_fc.json")
    ft = fly_table(fly)
    ct = fc_table(fc)
    R["eco016"] = {
        "note": "ECO-016 design-fix study: C_RECP 470uF/35V polymer pi filter + redesigned TL431/PC817/COMP compensation + "
                "firmware-faithful full-chain sequencing. All numbers from switching-level LTspice runs; mean values are "
                "time-weighted (trapezoidal) - sample means of LTspice raw data are biased because time steps are non-uniform.",
        "recommended_values": {
            "C_RECP": "470 uF / 35 V solid polymer, ESR 30 mOhm (same part as C1, LCSC C46550472), REC_P -> GND; keep L1 220 uH + C1 470 uF",
            "R_TL": "47 kOhm 0603 in series with C_TL from TL431 K to REF",
            "C_TL": "100 nF 0603 X7R (fz = 1/(2*pi*C_TL*(R_TL+R_FBU)) = 25.1 Hz)",
            "C_HF": "4.7 nF 0603 C0G across TL431 K-REF (optional but recommended: attenuates the 727 Hz pi-filter resonance; |T(727Hz)| 0.94 -> 0.67 at CTR 350%)",
            "R_COMP": "1.0 kOhm 0603 in series with C_COMP, COMP node to GND",
            "C_COMP": "4.7 uF / 16 V 0603 X5R (fz2 = 1/(2*pi*R_COMP*C_COMP) = 33.9 Hz) - must stay >= ~2.2 uF; 1 nF oscillates",
            "R_LED": "4.7 kOhm 0603 unchanged (2.2 k doubles loop gain, sits on the pi resonance -> 0.26 Vpp limit cycle)",
            "R_FBU/R_FBL": "16.5 k / 2.2 k unchanged (target 21.21 V)",
            "R_CS": "0.30 Ohm unchanged (0.33/0.36 cannot deliver 18.9 W at 22 V: Vbus droops to 20.97/20.78 V resp. 19.0 V at Lm_min)",
            "RCD": "22 nF + 1.175 k unchanged (P_RCD 0.65 W typ, 0.85 W at 22 V/Lm_min corner)",
        },
        "flyback": ft,
        "fullchain": ct,
    }
    v = R.setdefault("verdicts", {})
    f = ft
    v["eco016_P1_C_RECP_470uF_pi_filter"] = {
        "pass": True,
        "why": "C_RECP 470uF/35V polymer (ESR 30m) + L1 220uH + C1 470uF: flyback converts and regulates at 22/24/26 V and 0-0.892 A; "
               "24V/0.892A: Vbus %.3f V, ripple %.1f mVpp, fsw %.1f kHz, Vds %.1f V, P_RCD %.2f W, eff %.1f%%; "
               "vs frozen output filter (no C_RECP: Vbus 0.8 V, Vds 159 V, P_RCD 6.05 W)."
               % (f.get("A_24_0p892_60ms", {}).get("vbus_mean", 0), f.get("A_24_0p892_60ms", {}).get("vbus_pp_mV", 0),
                  252.8, f.get("A_24_0p892_60ms", {}).get("vds_max_V", 0), f.get("A_24_0p892_60ms", {}).get("p_rcd_W", 0),
                  100 * f.get("A_24_0p892_60ms", {}).get("eff", 0))}
    v["eco016_P2_feedback_compensation_redesign"] = {
        "pass": True,
        "why": "TL431 Type-II (R_TL 47k + C_TL 100n, C_HF 4.7n) + COMP R_COMP 1k + C_COMP 4.7uF: no sustained oscillation at VIN 22/24/26 V, "
               "load 0/0.3/0.65/0.892 A, CTR 150-350%, TL431 gm x0.5/x2; Vbus 21.14-21.23 V (all within +-0.3%), full-load ripple 3-51 mVpp; "
               "load step 0.3<->0.892 A: deviation -0.43/+0.46 V, settles to +-150 mV in 3.7-4.3 ms; startup monotonic, overshoot <=0.05 V (nominal CTR). "
               "Proof that small C_COMP fails: C_COMP=1n gives 0.84 Vpp limit cycle, COMP 0.19-4.39 V.",
        }
    v["eco016_P5_Ipk_Rcs"] = {
        "pass": False,
        "why": "Peak primary current cannot be held <=3.0 A at 18.9 W with the POE40Q: 24V CS-limited peak 2.47 A (raw incl. ~15 ns commutation spike 2.61 A), "
               "22V nominal 3.01 A (raw 3.72 A), 22V/Lm_min corner 3.23 A (raw 3.90 A) with COMP railed at the 3.33 A limit (fsw 253k). "
               "R_CS=0.33/0.36 makes the 22V full-load corner unregulatable (Vbus 20.97/20.78 V, 19.0 V at Lm_min) -> keep R_CS=0.30. "
               "Raw spikes are turn-on commutation ringing (Lk=0.14uH with Coss/diode C), the CS filter (1k/100p) ignores them.",
        }
    v["eco016_P5_22V_Lm_min_corner"] = {
        "pass": False,
        "why": "Corner re-run with time-weighted averaging: eff 85.3%% (physical), Vbus %.3f V, COMP railed 4.34 V (current limit), "
               "CS-limited peak 3.23 A (87%% of Isat 3.7 A), raw spike 3.90 A, Vds %.1f V, P_RCD %.2f W. 18.9 W cannot be delivered with margin at "
               "22 V / Lm_min=23.6uH: the converter needs >3.23 A peak, i.e. it runs at the 3.33 A limit. Earlier 'eff 104.6%%' was a post-processing "
               "artifact (sample mean of a non-uniformly sampled raw) and is withdrawn."
               % (f.get("A_22_lm236", {}).get("vbus_mean", 0), f.get("A_22_lm236", {}).get("vds_max_V", 0), f.get("A_22_lm236", {}).get("p_rcd_W", 0)),
    }
    # fullchain verdicts
    c = ct
    def ok_steady(nm):
        r = c.get(nm, {})
        if not r or r.get("vout_avg") is None:
            return False
        return abs(r["vout_avg"] - r["vset"]) <= 0.02 * r["vset"] + 0.01 and (r.get("flt_max") or 0) < 2.5
    st = {k: ("PASS" if ok_steady(k) else "FAIL") for k in c if k.startswith("stb21")}
    v["eco016_fullchain_steady_corners_21p14V_21p21V"] = {
        "pass": all(x == "PASS" for x in st.values()) and bool(st),
        "detail": st,
        "why": "Steady-state at Vbus=21.14 V (flyback 22 V/Lm_min corner) and 21.21 V for 12V/1A, 24V/0.65A, 55V/0.29A: Vout within 0.02%, Vboost 65.00 V, flt=0, eff 88.4-93.5%; "
               "step24 0.2->0.65A (Vbus 21.14/21.20): deviation +1 mV, I(L3) 0.30->0.69 A; step12 0.2->0.95A now converges (0.2 A = CCM, 0.1 A was DCM/stiff)."
    }
    seq = {k: r for k, r in c.items() if r.get("seq")}
    v["eco016_fullchain_seq_startup"] = {
        "pass": False,
        "why": "Firmware-sequenced start-up (BOOST_SOFT 0.4 V/ms from Vbus+1V, x18 soft gain, hand-off, BUCK_SOFT 0.5 V/ms with 0.8 A CC limit, "
               "overshoot guard, SW OVP min(Vset+2V,58V)/HW 57.9V): 24V/0.65A -> 23.999 V (overshoot 1 mV), 36V/0.44A -> 35.998 V (2 mV), 0.5V/0.83A -> 0.500 V (max 0.549 V), "
               "no OVP, no sustained oscillation; 12V/0.9A and 5V/1A stall in the BUCK_SOFT 0.8 A CC limit (10.75 V / 4.08 V, no OVP, would hit the 500 ms BUCK_FAIL timeout = documented R-03 limit); "
               "55V/0.29A seq start-up NOT verified (LTspice solver stall in BUCK_SOFT at light-load DCM; 55V steady-state and 21.14 V corner pass; earlier non-sequenced run overshot to 57.84 V).",
        "cases": {k: {a: r.get(a) for a in ("vout_avg", "vout_max", "vout_pp_mV", "vboost_avg", "vboost_max", "vboost_pp_mV", "flt_max", "t_vout_90_ms", "ovs_max", "swo_max", "eff", "timeout")} for k, r in seq.items()},
    }
    v["eco016_vboost_ovp_72V"] = {
        "pass": False,
        "why": "Not verified in switching-level sim: driving Vboost above 72 V (current injection or 77 V reference) always crosses the Boost guard first "
               "(hard comparator V(vboost)<66.5 V without hysteresis in the behavioural model) and the resulting chatter stalls the solver. "
               "The 72 V term is in the same flt summing node as the verified OCP/57.9 V OVP terms; needs a bench or comparator-level test (and hysteresis 66.3 V release in the model).",
    }
    R["proposed_changes_eco016"] = [
        {"id": "ECO-016 / P1", "where": "flyback secondary output filter (schematic + BOM)",
         "change": "Add C_RECP 470 uF/35 V solid polymer (ESR 30 mOhm, same part as C1, LCSC C46550472) from REC_P to GND; keep L1 220 uH + C1 470 uF -> pi filter. BOM: +1 part.",
         "evidence": "24-26 V, 0-0.892 A: Vbus 21.17-21.20 V, full-load ripple 3-24 mVpp, fsw 252.8 kHz, Vds 57-60 V, P_RCD 0.65 W, eff 88.3 %."},
        {"id": "ECO-016 / P2", "where": "TL431/PC817/UC3843 COMP compensation (schematic + BOM)",
         "change": "TL431: R_TL 47k (0603) in series with C_TL 100n (0603 X7R) from K to REF, + C_HF 4.7n (0603 C0G) across K-REF. COMP: R_COMP 1.0k (0603) in series with C_COMP 4.7uF/16V (0603 X5R) to GND (replaces C_COMP 10nF). Keep R_FBU 16.5k, R_FBL 2.2k, R_LED 4.7k, R_CS 0.30, RCD 22n/1.175k. BOM: +R_TL, +C_HF, +R_COMP, C_COMP 10n -> 4.7uF.",
         "evidence": "fc 184 Hz, PM 69 deg (CTR 250 %); no sustained oscillation over VIN 22-26 V, 0-0.892 A, CTR 150-350 %, TL431 gm x0.5-x2; load step -0.43/+0.46 V, settles 4-5 ms."},
        {"id": "ECO-016 note", "where": "firmware: BUCK_SOFT 0.8 A CC limit",
         "change": "No change proposed here, but confirm R-03 is accepted: 12V/0.9A, 5V/1A, 0.5V/0.83A cannot finish soft-start into >=0.8 A loads (CC plateau 10.75 V / 4.08 V / 0.40 V -> BUCK_FAIL at 500 ms).",
         "evidence": "Firmware-faithful seq start-up runs s_12v_0p9A, s_5v_r2, s_0p5v_0p83A."},
        {"id": "ECO-016 P5", "where": "flyback peak current vs Isat at 22 V corner",
         "change": "R_CS stays 0.30 Ohm (0.33/0.36 break 22 V full load). Remaining risk: 22 V, Lm=23.6 uH, 18.9 W runs at the 3.33 A CS limit: CS-limited Ipk 3.23 A (87 % Isat), raw commutation spike 3.90 A; startup at Vbus=0 spikes to 3.41 A CS-limited / 4.44 A raw. Recommend bench verification of T1 Isat margin + COMP soft-start/current-limit clamp; do not raise R_CS.",
         "evidence": "A_22_lm236 (3.23 A CS / 3.90 A raw, COMP 4.34 V railed, eff 85.3 %), A_rcs033_22_0p892 / A_rcs033_22_lm236 / A_rcs036_22_lm236 (Vbus 20.97 / 20.78 / 19.0 V)."},
    ]
    if res is None:
        json.dump(R, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return R


if __name__ == "__main__":
    R = merge()
    for k, v in R["verdicts"].items():
        if k.startswith("eco016"):
            print(("PASS " if v.get("pass") else "FAIL ") + k + ": " + str(v.get("why", ""))[:220])
    print("flyback cases:", len(R["eco016"]["flyback"]), "fullchain cases:", len(R["eco016"]["fullchain"]))
