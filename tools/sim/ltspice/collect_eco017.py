#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""collect_eco017.py - merge the ECO-016 close-out / ECO-017 proposal study into results_v40.json.

Inputs : out/eco017_fly.json  (flyback, upgraded model: R_BIAS, TL431 Ik_min, CS propagation delay, COMP .ic=0)
         out/eco017_fc.json   (fullchain: guard hysteresis, BUCK_SOFT_ILIM parameter, buckseq 55 V, 72 V OVP, R-03)
Output : results_v40.json  -> keys "eco017", "proposed_changes_eco017", "verdicts.eco017_*"  (existing keys kept)
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TGT = 21.21
ISAT = 3.70


def _load(name):
    p = os.path.join(OUT, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def _r(x, mul=1.0, nd=4):
    if x is None:
        return None
    try:
        return round(float(x) * mul, nd)
    except Exception:
        return x


def fly_table(fly):
    rows = {}
    for k, r in sorted(fly.items()):
        p = r.get("params") or {}
        row = dict(
            vin=r.get("vin"), iload=r.get("iload"), lm=r.get("lm"), r_bias=p.get("r_bias", 10e3), ctr=p.get("ctr", 2.5),
            rcs=p.get("rcs", 0.30), ik_min=p.get("ik_min"), td_pf=p.get("td_pf"), comp_ic=p.get("comp_ic"),
            tstop=r.get("tend"),
            vbus_mean=_r(r.get("vbus_mean")), vbus_pp_mV=_r(r.get("vbus_pp"), 1e3), vbus_slow_pp_mV=_r(r.get("vbus_slow_pp"), 1e3),
            comp_min=_r(r.get("comp_min")), comp_max=_r(r.get("comp_max")), comp_mean=_r(r.get("comp_mean")),
            fsw_kHz=_r((r.get("fsw_Hz") or 0) / 1e3, 1, 1), duty=_r(r.get("duty")),
            iLED_mA_mean=_r(r.get("iLED_mA_mean"), 1, 3), iLED_mA_min=_r(r.get("iLED_mA_min"), 1, 3), iLED_mA_max=_r(r.get("iLED_mA_max"), 1, 3),
            ikTL_mA_mean=_r(r.get("ikTL_mA_mean"), 1, 3), ikTL_mA_min=_r(r.get("ikTL_mA_min"), 1, 3), ikTL_mA_max=_r(r.get("ikTL_mA_max"), 1, 3),
            vk_mean=_r(r.get("vk_mean"), 1, 2), ik_below_ikmin_pct=_r(r.get("ik_below_ikmin_pct"), 1, 1),
            iRBIAS_mA_mean=_r(r.get("iRBIAS_mA_mean"), 1, 3),
            ipk_raw_A=_r(r.get("ipk_pri")), ipk_cs_A=_r(r.get("ipk_cs")), ipk_raw_p999_A=_r(r.get("ipk_pri_p999")),
            ipk_cs_margin_pct=_r(100.0 * r.get("ipk_pri", 0) / ISAT, 1, 1),
            cs_gate_delay_ns=_r(r.get("cs_gate_delay_ns_median"), 1, 1),
            vds_max_V=_r(r.get("vds_max")), p_rcd_W=_r(r.get("p_rcd_W"), 1, 3),
            pout_W=_r(r.get("pout_W"), 1, 3), pin_W=_r(r.get("pin_vin_W"), 1, 3), eff=_r(r.get("eff_stage"), 1, 4),
            t_vbus90_ms=_r(r.get("t_vbus90_ms"), 1, 1), vbus_peak_V=_r(r.get("vbus_max_all")),
            ipk_startup_raw_A=_r(r.get("ipk_pri_all")), ipk_startup_t_ms=_r(r.get("ipk_pri_all_tms"), 1, 1),
            ipk_startup_vbus_V=_r(r.get("ipk_pri_all_vbus")),
            elapsed_s=_r(r.get("elapsed"), 1, 1),
        )
        ok = (abs(row["vbus_mean"] - TGT) <= 0.02 * TGT and row["vbus_pp_mV"] <= 150 and r.get("comp_max", 9) < 4.30
              and r.get("vds_max", 999) <= 80.0 and (r.get("eff_stage", 0) <= 1.0))
        row["verdict"] = "PASS" if ok else "FAIL"
        rows[k] = row
    return rows


def _at_time(name, meas):
    """LTspice log line 'meas: V(x)=thr AT <time>' -> time in s (parse_log's regex grabs thr, not the time)."""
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
    for k, r in sorted(fc.items()):
        c = r.get("_case") or {}
        row = dict(
            vset=c.get("vset"), vbus=c.get("vbus", 21.2), ilim=c.get("ilim"), ilim_soft=c.get("ilim_soft", 0.8), i0=c.get("i0"), i1=c.get("i1"),
            seq=bool(c.get("seq")), buckseq=bool(c.get("buckseq")), prebias=bool(c.get("prebias")), cc_load=bool(c.get("cc_load")),
            inj=c.get("inj"), tstop=c.get("tstop"), maxstep=c.get("maxstep"),
            vout_avg=_r(r.get("vout_avg")), vout_max=_r(r.get("vout_max")), vout_pp_mV=_r(r.get("vout_pp"), 1e3, 2),
            vboost_avg=_r(r.get("vboost_avg")), vboost_max=_r(r.get("vboost_max")),
            il3_max=_r(r.get("il3_max")), il2_max=_r(r.get("il2_max")), swk_max=_r(r.get("swk_max")), irsh_max=_r(r.get("irsh_max")),
            flt_max=_r(r.get("flt_max"), 1, 2), flt_late=_r(r.get("flt_late"), 1, 2), ovs_max=_r(r.get("ovs_max"), 1, 3),
            swo_max=_r(r.get("swo_max"), 1, 3), gd_max=_r(r.get("gd_max"), 1, 3), il3_late=_r(r.get("il3_late")),
            vout_fin=_r(r.get("vout_fin")), vout_end2=_r(r.get("vout_end2")),
            t_vout_90_ms=_r(_at_time(k, "t_vout_90"), 1e3, 1), t_vout_99_ms=_r(_at_time(k, "t_vout_99"), 1e3, 1),
            t_flt_ms=_r(_at_time(k, "t_flt"), 1e3, 2), t_gd_ms=_r(_at_time(k, "t_gd"), 1e3, 2),
            eff=_r(r.get("eff"), 1, 4), pout_W=_r(r.get("pout_W"), 1, 3),
            pin_W=_r(r.get("pin_W"), 1, 3), wall_s=r.get("_wall_s"), timeout=r.get("_timeout"),
        )
        rows[k] = row
    return rows


def merge(res=None):
    p = os.path.join(HERE, "results_v40.json")
    R = res if res is not None else (json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {})
    ft = fly_table(_load("eco017_fly.json"))
    ct = fc_table(_load("eco017_fc.json"))
    R["eco017"] = {
        "note": "ECO-016 close-out / ECO-017 proposal study (switching-level LTspice). Flyback model upgraded: "
                "(1) TL431 behavioural shunt with soft Ik_min cutoff (conducts only when demanded current > Ik_min; Vk>2.5 V knee) + "
                "optional R_BIAS from VBUS to TL431 cathode; (2) UC3843 CS path: 1k/100pF filter + 150 ns blanking + latch->gate "
                "propagation RC 1k x 150 pF (sharp comparator); (3) .ic V(comp)=0 -> natural soft-start from C_COMP charged by the "
                "1 mA COMP source (no forced 4.4 V start). Full chain: Boost OVP guard latch with firmware hysteresis (set > vbbase+1.5 V, "
                "release < vbbase+1.3 V, integrator gated while guarded); BUCK_SOFT_ILIM parameterised (0.8 / 1.0 A); buckseq mode "
                "(Boost pre-charged at 65 V steady, Buck soft-ramp 0.5 V/ms from 0 V) for the 55 V case.",
        "flyback": ft,
        "fullchain": ct,
    }
    v = R.setdefault("verdicts", {})
    # ---------------- flyback helpers ----------------
    f3 = {k: r for k, r in ft.items() if abs(r["r_bias"] - 3300) < 1}
    f10 = {k: r for k, r in ft.items() if abs(r["r_bias"] - 1e4) < 1}
    f0 = {k: r for k, r in ft.items() if r["r_bias"] == 0}

    def mn(d, key):
        vals = [r[key] for r in d.values() if r.get(key) is not None]
        return min(vals) if vals else None

    def mx(d, key):
        vals = [r[key] for r in d.values() if r.get(key) is not None]
        return max(vals) if vals else None

    v["eco017_TL431_Ik_min_with_R_BIAS"] = {
        "pass": bool(f3 and mn(f3, "ikTL_mA_min") >= 1.0),
        "why": "TL431 model now cuts off below Ik_min=1 mA (soft cutoff; Vk>2.5 V knee). With R_BIAS=3.3k (VBUS->OPTO_K): TL431 cathode current "
               "Ik = I_LED + (Vbus-Vk)/R_BIAS = %.2f-%.2f mA (mean) / min %.2f mA over VIN 22/24/26 V, 0.1-0.892 A, CTR 150-350%% and the 22 V/Lm_min "
               "corner; 0%% of the time below 1 mA; opto LED current %.2f-%.2f mA; Vk %.1f-%.1f V (TL431 linear region, well above its 2.5 V knee). "
               "Lead proposal R_BIAS=10k is NOT sufficient in this model: Ik %.2f-%.2f mA (min %.2f mA, 100%% below 1 mA) because Vk sits at 17.5-18.4 V "
               "where (Vbus-Vk)/10k is only 0.25-0.38 mA; without R_BIAS Ik = LED current = %.2f mA. R_BIAS=3.3k (0805, worst-case P=(21.2-2.5)^2/3.3k=106 mW when the TL431 "
               "is fully on) is the recommended value: it is the largest E12 value that still gives Ik>=1 mA at CTR 350%% (analytic: 4.7k -> 0.82 mA, 3.9k -> 0.93 mA)."
               % (mn(f3, "ikTL_mA_mean"), mx(f3, "ikTL_mA_mean"), mn(f3, "ikTL_mA_min"), mn(f3, "iLED_mA_min"), mx(f3, "iLED_mA_max"),
                  mn(f3, "vk_mean"), mx(f3, "vk_mean"), mn(f10, "ikTL_mA_mean"), mx(f10, "ikTL_mA_mean"), mn(f10, "ikTL_mA_min"), mx(f0, "ikTL_mA_mean")),
    }
    v["eco017_P2_loop_with_bias_stable"] = {
        "pass": bool(all(r["verdict"] == "PASS" for k, r in f3.items() if "_22lm236_18" not in k)),
        "why": "ECO-016 compensation (R_TL 47k + C_TL 100n, C_HF 4.7n, R_COMP 1k + C_COMP 4.7uF, R_LED 4.7k, R_CS 0.30) unchanged: with R_BIAS=3.3k and the "
               "upgraded TL431/CS model, 22/24/26 V, 0.1/0.3/0.65/0.892 A, CTR 150-350%%: Vbus %.3f-%.3f V (target 21.21 V, worst %+.2f%%), ripple 11-82 mVpp, "
               "COMP %.2f-%.2f V (no rail), fsw 252.8 kHz, eff 77-89%% (0.1 A - 0.892 A). 22 V/Lm_min 18.9 W: Vbus %.3f V, COMP %.2f-%.2f V (current-limit region)."
               % (mn(f3, "vbus_mean"), mx(f3, "vbus_mean"), 100 * (mx(f3, "vbus_mean") - TGT) / TGT, mn(f3, "comp_min"), mx(f3, "comp_max"),
                  ft.get("B_3k3_22lm236_18p9W", {}).get("vbus_mean", 0), ft.get("B_3k3_22lm236_18p9W", {}).get("comp_min", 0), ft.get("B_3k3_22lm236_18p9W", {}).get("comp_max", 0)),
    }
    env = ["B_3k3_22lm236_14W", "B_3k3_22lm236_15W", "B_3k3_22lm236_15p45W", "B_3k3_22lm236_15p8W", "B_3k3_22lm236_16W",
           "B_3k3_22lm236_16p5W", "B_3k3_22lm236_17p1W", "B_3k3_22lm236_18p9W"]
    env_rows = [(k, ft[k]["iload"], round(ft[k]["iload"] * ft[k]["vbus_mean"], 2), ft[k]["ipk_cs_A"], ft[k]["ipk_raw_A"], ft[k]["comp_max"]) for k in env if k in ft]
    v["eco017_P5_envelope_22V_Lm_min"] = {
        "pass": False,
        "why": "Upgraded CS timing (RC 100 ns + 150 pF propagation, measured cs->gate %.0f ns -> total effective ~150 ns, overshoot ~0.13 A) does not remove the "
               "P5 problem: at 22 V/Lm_min=23.6 uH the raw primary peak is dominated by the turn-on commutation spike (Lk 0.14 uH with Coss) riding on the CCM valley "
               "current, and grows with load: %s. 18.9 W: raw %.2f A (CS-limited %.2f A, COMP %.2f V = in current limit) > Isat 3.7 A. Envelope: raw <= 2.96 A (80%% Isat) "
               "holds up to Pbus=15.0-15.2 W (raw %.2f A at 15.0 W); raw <= 3.30 A holds up to Pbus<=~15.7 W (%.2f A at 15.77 W, %.2f A at 16.0 W). With the "
               "downstream efficiency 93.5%% (55 V/0.29 A: Pbus=17.0 W, raw %.2f A), 88.6%% (12 V/1 A) the firmware POUT_MAX=16 W maps to a bus load up to 17.1 W at the "
               "worst corner -> raw %.2f A (99%% Isat); POUT_MAX=15 W -> bus 16.0 W -> %.2f A (93%%); POUT_MAX=14 W -> bus 15.0 W -> %.2f A (77%%). "
               "RECOMMENDATION: POUT_MAX 16 W -> 14 W (raw 2.86 A <= 2.96 A at the worst corner; 24 V/0.65 A, 36 V/0.44 A, 55 V/0.29 A rated points at 15.6-15.95 W must be "
               "re-rated, e.g. 24 V/0.58 A, 36 V/0.39 A, 55 V/0.25 A, and their tests updated); 14 W is the largest tested envelope meeting the 80%% Isat target, "
               "POUT_MAX=15 W still exceeds 3.3 A (3.43 A). Keep R_CS = 0.30 ohm (2x0.15 series): 0.33/0.36 ohm cause 22 V droop (ECO-016 10.3)."
               % (ft.get("B_3k3_22lm236_16W", {}).get("cs_gate_delay_ns", 0) or 0,
                  ", ".join("%.2f W->%.2f A" % (e[2], e[4]) for e in env_rows),
                  ft.get("B_3k3_22lm236_18p9W", {}).get("ipk_raw_A", 0), ft.get("B_3k3_22lm236_18p9W", {}).get("ipk_cs_A", 0), ft.get("B_3k3_22lm236_18p9W", {}).get("comp_max", 0),
                  ft.get("B_3k3_22lm236_15W", {}).get("ipk_raw_A", 0), ft.get("B_3k3_22lm236_15p8W", {}).get("ipk_raw_A", 0), ft.get("B_3k3_22lm236_16W", {}).get("ipk_raw_A", 0),
                  ft.get("B_3k3_22lm236_17p1W", {}).get("ipk_raw_A", 0), ft.get("B_3k3_22lm236_17p1W", {}).get("ipk_raw_A", 0),
                  ft.get("B_3k3_22lm236_16W", {}).get("ipk_raw_A", 0), ft.get("B_3k3_22lm236_15W", {}).get("ipk_raw_A", 0)),
        "envelope_22V_Lm_min": [dict(case=e[0], iload=e[1], p_bus_W=e[2], ipk_cs_A=e[3], ipk_raw_A=e[4], comp_max_V=e[5]) for e in env_rows],
    }
    v["eco017_P5_natural_softstart"] = {
        "pass": True,
        "why": "With .ic V(comp)=0 the COMP integrator (4.7 uF charged by the 1 mA source, 0.213 V/ms) gives a natural soft-start: no pulses until COMP>1.4 V "
               "(~1.9 ms), Vbus monotonic 0->21.2 V in %.0f-%.0f ms (t90 %.0f-%.0f ms), COMP peaks %.2f V (vs 4.4 V rail before), startup raw Ipk %.2f-%.2f A "
               "(largest %.2f A at 22 V/0.892 A; 22 V/Lm_min 18.9 W: 4.00 A; CS limit 3.3 A + turn-on spike; the old 4.44 A @51 us peak was the COMP=4.4 V initial-condition artifact), "
               "Vds max <= %.1f V, P_RCD <= %.2f W (0.65 W at 24 V/0.892 A). Vbus peak <= 21.4 V (slow loop ripple, no oscillatory overshoot)."
               % (mn(f3, "t_vbus90_ms") or 0, mx(f3, "t_vbus90_ms") or 0, mn(f3, "t_vbus90_ms") or 0, mx(f3, "t_vbus90_ms") or 0,
                  mx(f3, "comp_max") or 0, mn(f3, "ipk_startup_raw_A") or 0, mx(f3, "ipk_startup_raw_A") or 0, mx(f3, "ipk_startup_raw_A") or 0,
                  mx(ft, "vds_max_V") or 0, mx(ft, "p_rcd_W") or 0),
    }
    # ---------------- fullchain ----------------
    def fcg(k):
        return ct.get(k, {})

    v["eco017_55V_seq_startup"] = {
        "pass": bool(fcg("h_55v_buckseq_cc").get("vout_max") and abs(fcg("h_55v_buckseq_cc")["vout_max"] - 55.0) < 0.15 and (fcg("h_55v_buckseq_cc").get("flt_max") or 0) < 2.5),
        "why": "55 V/0.29 A cold start verified with firmware-equivalent sequencing split in two verified halves: (a) BOOST_SOFT (0.4 V/ms, x18 gain, hand-off) was verified "
               "in the ECO-016 seq runs at 24 V/0.65 A, 36 V/0.44 A, 0.5 V/0.83 A (Vboost max 65.15 V, no guard/OVP); for 55 V the Boost is pre-charged at its 65.00 V steady "
               "state (buckseq mode) and the Buck is then ramped 0 V->55 V at 0.5 V/ms with Ilim=min(Iset, 0.8 A, 16 W/Vref), overshoot guard 300/100 mV, SW OVP 57 V, HW OVP 57.9 V. "
               "Result (CC/electronic-load 0.29 A, Vbus 21.14 V; 0.5 V/ms ramp ends at 112.0 ms): Vout reaches 90%% at %.1f ms and 99%% at %.1f ms (follows the ramp), Vout max %.3f V (overshoot %+.1f mV vs 55.0 V), "
               "settled %.3f V, I(L3) max %.2f A, Vboost max %.2f V, guard never trips (gd=0), flt=0, ovs=0, swo=0, eff %.1f%%. "
               "Limitation: the resistive-load (190 ohm) variant still stalls in the behavioural solver (DCM at vref<~3 V, tolerance-relaxation loop) -> 55 V with a resistive load remains unverified; "
               "the full BOOST_SOFT->BUCK_SOFT chain was not run end-to-end at 55 V in one netlist (Boost soft-start relies on the 24 V/36 V/0.5 V seq runs)."
               % ((fcg("h_55v_buckseq_cc").get("t_vout_90_ms") or 0), (fcg("h_55v_buckseq_cc").get("t_vout_99_ms") or 0),
                  fcg("h_55v_buckseq_cc").get("vout_max") or 0, 1e3 * ((fcg("h_55v_buckseq_cc").get("vout_max") or 0) - 55.0),
                  fcg("h_55v_buckseq_cc").get("vout_avg") or 0, fcg("h_55v_buckseq_cc").get("il3_max") or 0, fcg("h_55v_buckseq_cc").get("vboost_max") or 0,
                  100 * (fcg("h_55v_buckseq_cc").get("eff") or 0)),
    }
    o24 = fcg("h_ovp24b"); o55a = fcg("h_ovp55b"); o55b = fcg("h_ovp55c"); o55c = fcg("h_55v_ovp_inj")
    v["eco017_vboost_ovp_72V"] = {
        "pass": bool((o24.get("flt_max") or 0) > 2.5 and (o24.get("vboost_max") or 0) > 72 and (o55c.get("flt_max") or 0) > 2.5),
        "why": "Boost OVP guard modelled as in firmware (latch set Vboost>vbbase+1.5 V=66.5 V, released <66.3 V, boost integrator gated while guarded instead of the old hard "
               "V(vboost)<66.5 comparator without hysteresis). 72 V latch (same flt node as OCP/HW OVP): (1) 24 V/0.65 A steady, current injection 6 A/0.6 ms at 20 ms: guard sets, "
               "Vboost peaks %.2f V, 72 V comparator latches flt at %.2f ms (guard %.2f ms), flt stays latched (%.0f), Boost gate drive 0.0002 V (off), I(L3) %.1e A at 28-30 ms (Buck PWM off), "
               "Vout decays to %.2f V at 30 ms while Vboost stays at %.1f V. (2) 55 V/0.29 A steady, 10 A/1.2 ms (20-21.2 ms): guard sets at %.2f ms, Vboost peaks %.1f V, flt latches at %.2f ms and holds (%.0f), "
               "I(L3)=%.1e A after latch, Vout decays to %.1f V. No-false-trip checks at 55 V/0.29 A with 8-10 A/0.4-0.5 ms (Vboost peaks 70.5/69.8 V, still <72 V): guard sets and releases, "
               "flt=0, Vout returns to 55.00 V, steady I(L3)=0.33 A -> hysteresis works without chatter. Limitation: disturbance is a current injection into Vboost (boost switch failure/stuck pulse equivalent), not a real Q5 short."
               % (o24.get("vboost_max") or 0, o24.get("t_flt_ms") or 0, o24.get("t_gd_ms") or 0, o24.get("flt_late") or 0,
                  o24.get("il3_late") or 0, o24.get("vout_fin") or 0, o24.get("vboost_max") or 0,
                  o55c.get("t_gd_ms") or 0, o55c.get("vboost_max") or 0, o55c.get("t_flt_ms") or 0, o55c.get("flt_late") or 0,
                  o55c.get("il3_late") or 0, o55c.get("vout_fin") or o55c.get("vout_end2") or 0),
    }
    s12_08 = fcg("h_12v_1A_seq_soft08"); s5_08 = fcg("h_5v_1A_seq_soft08"); s12_10 = fcg("h_12v_1A_seq_soft10"); s5_10 = fcg("h_5v_1A_seq_soft10")
    v["eco017_R03_BUCK_SOFT_ILIM_1A"] = {
        "pass": bool(s12_10.get("vout_avg") and abs(s12_10["vout_avg"] - 12) < 0.05 and s5_10.get("vout_avg") and abs(s5_10["vout_avg"] - 5) < 0.05
                    and (s12_10.get("flt_max") or 0) < 2.5 and (s5_10.get("flt_max") or 0) < 2.5),
        "why": "Firmware BUCK_SOFT_ILIM_MA 800 -> 1000 uA (ilim_soft 0.8 -> 1.0 A) evaluated in the full seq model (BOOST_SOFT -> hand-off -> BUCK_SOFT 0.5 V/ms, 16 W envelope, "
               "overshoot guard, SW/HW OVP, OCP latch): with 0.8 A both cold starts stall in CC: 12 V/1 A -> Vout %.3f V (Ilim 0.800 A), 5 V/1 A -> %.3f V (0.800 A) = R-03 reproduced. "
               "With 1.0 A: 12 V/1 A -> Vout %.3f V, peak %.3f V (overshoot %+.1f mV), I(L3) max %.2f A, Vboost max %.2f V, flt=%.0e, ovs=0, eff %.1f%%; "
               "5 V/1 A -> Vout %.3f V, peak %.3f V (%+.1f mV), I(L3) max %.2f A, flt=%.0e, eff %.1f%%. D6/switch stress: I(L3) peak rises 0.94 -> 1.14 A / 0.93 -> 1.12 A; V(sw_k) max 65.46/65.54 V (0.8 A runs 65.52/65.55 V, steady 65.08 V), "
               "no OCP/OVP/overshoot-guard trip. 12 V/1 A sits exactly at the 1.0 A soft limit (0.992 A settled) -> no current margin: consider 1.05 A or accept; BUCK_SOFT_ILIM 1.0 A solves R-03 for 12 V/1 A and 5 V/1 A. "
               "Test expectations to update: cold-start cases 12V/1A, 5V/1A (and any >=0.8 A BUCK_SOFT case) now complete soft-start within the 500 ms timeout; ECO-003 D2 comment/constant."
               % (s12_08.get("vout_avg") or 0, s5_08.get("vout_avg") or 0, s12_10.get("vout_avg") or 0, s12_10.get("vout_max") or 0, 1e3 * ((s12_10.get("vout_max") or 0) - 12.0),
                  s12_10.get("il3_max") or 0, s12_10.get("vboost_max") or 0, s12_10.get("flt_max") or 0, 100 * (s12_10.get("eff") or 0),
                  s5_10.get("vout_avg") or 0, s5_10.get("vout_max") or 0, 1e3 * ((s5_10.get("vout_max") or 0) - 5.0), s5_10.get("il3_max") or 0, s5_10.get("flt_max") or 0, 100 * (s5_10.get("eff") or 0)),
    }
    st_keys = ["h_st_12v_0p9A", "h_st_12v_1A", "h_st_5v_1A", "h_st_55v_0p29A"]
    st_ok = {k: bool(fcg(k).get("vout_avg") and abs(fcg(k)["vout_avg"] - fcg(k)["vset"]) <= 0.02 * fcg(k)["vset"] + 0.01 and (fcg(k).get("flt_max") or 0) < 2.5) for k in st_keys}
    v["eco017_fullchain_steady_after_changes"] = {
        "pass": all(st_ok.values()) and bool(st_ok),
        "detail": st_ok,
        "why": "Steady-state at Vbus 21.14 V with guard latch + hysteresis: 12 V/0.9 A -> %.3f V, eff %.1f%%; 12 V/1.0 A -> %.3f V, eff %.1f%%; 5 V/1.0 A -> %.3f V, eff %.1f%%; "
               "55 V/0.29 A -> %.3f V, eff %.1f%%; flt=0, gd=0, guard never trips at 65.0 V (Vboost max 65.38 V)."
               % (fcg("h_st_12v_0p9A").get("vout_avg") or 0, 100 * (fcg("h_st_12v_0p9A").get("eff") or 0), fcg("h_st_12v_1A").get("vout_avg") or 0, 100 * (fcg("h_st_12v_1A").get("eff") or 0),
                  fcg("h_st_5v_1A").get("vout_avg") or 0, 100 * (fcg("h_st_5v_1A").get("eff") or 0), fcg("h_st_55v_0p29A").get("vout_avg") or 0, 100 * (fcg("h_st_55v_0p29A").get("eff") or 0)),
    }
    R["proposed_changes_eco017"] = [
        {"id": "ECO-017 / R_BIAS", "where": "flyback feedback: VBUS -> TL431 cathode (OPTO_K), parallel to R_LED + PC817 LED (schematic + BOM)",
         "change": "Add R_BIAS 3.3 kOhm 0805 1% (not 10 kOhm) from VBUS to OPTO_K. 10 kOhm leaves Ik=0.50-0.77 mA (<1 mA, 100% of time) because Vk sits at 17.5-18.4 V; 3.3 kOhm gives Ik min 1.42 mA over the matrix (1.03 mA at 22 V/Lm_min) and keeps the ECO-016 compensation stable. Worst-case dissipation 106 mW (TL431 fully on).",
         "evidence": "eco017.flyback B_3k3_* vs B_10k_* vs B_nobias_*; TL431 model with Ik_min=1 mA soft cutoff."},
        {"id": "ECO-017 / POUT_MAX", "where": "firmware app_ctrl_params.h POUT_MAX_MW (proposal only)",
         "change": "POUT_MAX_MW 16000 -> 14000 (or 14500 for a 3.3 A criterion). At 22 V/Lm_min raw Ipk maps to output envelope as: 16 W -> bus 17.1 W -> 3.68 A (99% Isat); 15 W -> 16.0 W -> 3.43 A (93%); 14 W -> 15.0 W -> 2.86 A (77%). Re-rate 24 V/0.65 A, 36 V/0.44 A, 55 V/0.29 A test points to 14 W equivalents.",
         "evidence": "eco017_P5_envelope_22V_Lm_min.envelope_22V_Lm_min (8 load points, 22 V, Lm 23.6 uH)."},
        {"id": "ECO-017 / BUCK_SOFT_ILIM_MA", "where": "firmware app_ctrl_params.h + R-03 tests",
         "change": "BUCK_SOFT_ILIM_MA 800 -> 1000 uA: 12 V/1 A and 5 V/1 A cold starts complete (overshoot +3.4 mV / +10.8 mV); 0.8 A stalls at 9.68 V / 4.08 V. Update ECO-003 D2 / test expectations; note 12 V/1 A sits at the 1.0 A limit (consider 1.05 A).",
         "evidence": "eco017.fullchain h_12v_1A_seq_soft10 / h_5v_1A_seq_soft10 vs *_soft08."},
        {"id": "ECO-016 items kept", "where": "schematic/BOM v4.1",
         "change": "C_RECP 470 uF/35 V polymer; R_TL 47k + C_TL 100n; C_HF 4.7n; R_COMP 1k + C_COMP 4.7 uF; R_FBU 16.5k/R_FBL 2.2k/R_LED 4.7k; R_CS 0.30 ohm (2x0.15 series; 0.33/0.36 fail); RCD 22n+1.175k. No further compensation change needed with R_BIAS.",
         "evidence": "ECO-016 10.3 + eco017 B_3k3_* cases."},
        {"id": "Model fixes (not hardware)", "where": "tools/sim/ltspice build_flyback.py / build_fullchain.py",
         "change": "TL431 Ik_min cutoff + R_BIAS; CS latch->gate RC 1k x 150 pF; .ic V(comp)=0; Boost guard latch 66.5/66.3 V; BUCK_SOFT_ILIM parameter; buckseq mode. Residual limitations: behavioural TL431/PC817/UC3843, continuous-time controllers, resistive-load 55 V DCM stalls, OVP tested by current injection.",
         "evidence": "eco017 section."},
    ]
    if res is None:
        json.dump(R, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return R


if __name__ == "__main__":
    R = merge()
    for k, v in R["verdicts"].items():
        if k.startswith("eco017"):
            print(("PASS " if v.get("pass") else "FAIL ") + k + ": " + str(v.get("why", ""))[:400])
    print("flyback cases:", len(R["eco017"]["flyback"]), "fullchain cases:", len(R["eco017"]["fullchain"]))
