#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rule_check.py -- v1.6 设计规则校验器（Skill 的可验证规则层；规则沿用 23 条，基线 v1.3 + ECO-005/006/007）

输入：tools/calc/out/params.json（由 power_calc.py 生成；也可 --params 指定）
输出：控制台 PASS/FAIL 表 + JSON（--json）
规则（23 项）覆盖：变压器饱和/磁通、整流管反压、母线/输出电容降额、Boost/Buck 占空比与
电感电流、电感饱和、OCP 窗口、ADC 量程与分辨率、效率、输入电流。
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
DEFAULT_PARAMS = REPO / "tools" / "calc" / "out" / "params.json"

# 设计假设（与 docs/14/15、ECO-001 一致）
L2_ISAT_A = 2.5
L3_ISAT_A = 1.5
L1_ISAT_A = 2.0
C1_RATED_V = 35.0
C2_RATED_V = 100.0
C3_RATED_V = 100.0
D_RECT_RATED_V = 60.0
D_BOOST_RATED_V = 100.0
BUCK_DMAX_LIMIT = 0.90
BOOST_DMAX_LIMIT = 0.85
TRAFO_DB_LIMIT = 0.25
DEFAULT_SPEC_OVERRIDES = {"R_bleed_vboost": 22e3, "ocp_vth": 2.9}


def load_params(path=None):
    p = json.loads(Path(path or DEFAULT_PARAMS).read_text(encoding="utf-8"))
    return p


def run_rules(p: dict):
    s = p["spec"]; n = {k: v["value"] for k, v in p["nodes"].items()}
    rules = []

    def r(name, value, limit, ok, note=""):
        rules.append({"rule": name, "value": round(float(value), 6), "limit": limit, "pass": bool(ok), "note": note})

    db = n["T1_dB_T"]; sat = n["T1_sat_margin"]
    r("T1_dB<=0.25T", db, "<=0.25", db <= TRAFO_DB_LIMIT, "ΔB 磁通密度")
    r("T1_sat_margin>=2.0", sat, ">=2.0", sat >= 2.0, "Bsat/Bpk")
    r("T1_Im_pk<=0.6A", n["T1_Im_pk_A"], "<=0.6", n["T1_Im_pk_A"] <= 0.6, "励磁峰值")
    r("Rect_PIV<=0.8*60V", n["D_rect_PIV_V"], "<=48", n["D_rect_PIV_V"] <= 0.8 * D_RECT_RATED_V, "SS36 反压")
    r("Vbus_max<=C1/1.3", n["Vbus_noload_max_V"], f"<={C1_RATED_V/1.3:.1f}", n["Vbus_noload_max_V"] <= C1_RATED_V / 1.3, "C1 35V 降额")
    r("Vboost_max<=C2/1.3", s["Vboost_max"], f"<={C2_RATED_V/1.3:.1f}", s["Vboost_max"] <= C2_RATED_V / 1.3, "C2/C3 100V 降额")
    r("Vboost_max<=0.8*100V(MOS)", s["Vboost_max"], "<=80", s["Vboost_max"] <= 80.0, "Q5/Q6 100V 降额")
    r("D5_PIV<=0.7*100V", s["Vboost_default"], "<=70", s["Vboost_default"] <= 0.7 * D_BOOST_RATED_V, "SS310 反压")
    r("Vout_max<=0.6*100V", s["Vout_max"], "<=60", s["Vout_max"] <= 0.6 * C3_RATED_V, "C3 100V 降额")
    r("Boost_Dmax<=0.85", n["Boost_D_max"], "<=0.85", n["Boost_D_max"] <= BOOST_DMAX_LIMIT, "CCM 最大占空比")
    r("Boost_IL_pk<=0.8*L2_Isat", n["Boost_IL_pk_A"], f"<={0.8*L2_ISAT_A:.2f}", n["Boost_IL_pk_A"] <= 0.8 * L2_ISAT_A, "L2 饱和")
    r("Buck_Dmax<=0.90", n["Buck_D_max"], "<=0.90", n["Buck_D_max"] <= BUCK_DMAX_LIMIT, "Buck 最大占空比")
    r("Buck_dIL_max<=0.3*Iout", n["Buck_dIL_max_A"], f"<={0.3*s['Iout_max']:.2f}", n["Buck_dIL_max_A"] <= 0.3 * s["Iout_max"], "L3 纹波")
    r("Buck_dIL_max<=0.8*L3_Isat", n["Buck_dIL_max_A"], f"<={0.8*L3_ISAT_A:.2f}", n["Buck_dIL_max_A"] <= 0.8 * L3_ISAT_A, "L3 饱和")
    ocp = n["OCP_threshold_A"]
    r("OCP in [1.05,1.35]*Iout", ocp, "[1.05,1.35]xIout", 1.05 * s["Iout_max"] <= ocp <= 1.35 * s["Iout_max"], "硬件 OCP 1.16A")
    r("Vout_FS>=1.15*Vout_max", n["Vout_fullscale_V"], f">={1.15*s['Vout_max']:.1f}", n["Vout_fullscale_V"] >= 1.15 * s["Vout_max"], "ADC 余量")
    r("Iout_FS>=1.05*OCP", n["Iout_fullscale_A"], f">={1.05*ocp:.3f}", n["Iout_fullscale_A"] >= 1.05 * ocp, "ADC 不饱和")
    r("Vout_LSB<=20mV", n["Vout_lsb_mV"], "<=20", n["Vout_lsb_mV"] <= 20.0, "0.5V 时约 30 LSB")
    r("Iout_LSB<=1mA", n["Iout_lsb_mA"], "<=1.0", n["Iout_lsb_mA"] <= 1.0, "电流分辨率")
    r("Buck_ripple<=100mV", n["Buck_ripple_esr_mV"], "<=100", n["Buck_ripple_esr_mV"] <= 100.0, "ESR 纹波估算")
    r("eff>=0.70", n["efficiency_est"], ">=0.70", n["efficiency_est"] >= 0.70, "效率估算")
    r("Iin_max<=1.5A", n["Iin_calc_max_A"], "<=1.5", n["Iin_calc_max_A"] <= 1.5, "22V 输入电流")
    r("L1_dIL<=1.0A", n["L1_dIL_A"], "<=1.0", n["L1_dIL_A"] <= 1.0, "L1 纹波")
    return rules


def summarize(rules):
    passed = sum(1 for x in rules if x["pass"])
    return {"total": len(rules), "passed": passed, "failed": len(rules) - passed,
            "pass": passed == len(rules), "failed_rules": [x for x in rules if not x["pass"]], "rules": rules}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    p = load_params(a.params)
    rules = run_rules(p)
    res = summarize(rules)
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"rule_check: {res['passed']}/{res['total']} PASS")
        for x in rules:
            print(f"[{'PASS' if x['pass'] else 'FAIL'}] {x['rule']}: {x['value']} ({x['limit']}) {x['note']}")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
