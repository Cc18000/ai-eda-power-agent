#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
power_calc.py -- 24V 隔离宽输出数控电源 (v1.1) 参数计算内核

纯标准库实现（不依赖 numpy）。输入为规格字典，输出：
  - out/params.json            全部设计参数（含公式与依赖关系）
  - out/dependency_graph.json  参数依赖图（供 Skill / 改版重算使用）
  - 控制台 markdown 摘要表

用法：
  python power_calc.py            # 计算并写文件
  python power_calc.py --check    # 仅校验关键断言
  python -m unittest test_power_calc.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "out")

# --------------------------------------------------------------------------
# 规格（v1.1 基线，见 docs/08、docs/09、docs/ECO/ECO-001.md）
# --------------------------------------------------------------------------
SPEC: Dict[str, float] = {
    "Vin_min": 22.0,
    "Vin_nom": 24.0,
    "Vin_max": 26.0,
    "Vout_min": 0.5,
    "Vout_max": 55.0,
    "Iout_max": 1.0,
    "Pout_max": 25.0,
    "f_sw": 50e3,
    "t_dead_inv": 520e-9,          # IR2104 内部死区（典型）
    "Vf_rect": 0.55,               # SS36 @ ~0.6A
    "rect_Vf": 0.48,               # 整流平均压降（损耗用）
    # 变压器 T1（EE30/PC40）
    "T1_Np": 20.0,
    "T1_Ns": 20.0,
    "T1_Ae_mm2": 60.0,
    "T1_AL_nH": 3000.0,
    "Bsat_T": 0.38,
    # 逆变
    "Rds_hot": 0.066,              # 热态 Rds(on), IRF540N 66mΩ
    "Qg": 71e-9,
    "tr_tf_sw": 200e-9,
    "Vg": 12.0,
    # 整流 / LC
    "Isec_dc": 1.24,               # 25W 时副边直流电流估算
    "L1_H": 220e-6,
    "C1_F": 470e-6,
    "L1_DCR": 0.15,
    "C1_ESR": 0.08,
    # Boost
    "Vboost_default": 65.0,
    "Vboost_min": 30.0,
    "Vboost_max": 65.0,
    "L2_H": 1e-3,
    "C2_F": 230e-6,
    "L2_DCR": 0.30,
    "boost_eta": 0.93,
    "Coss": 250e-12,
    # Buck
    "L3_H": 2.2e-3,
    "C3_F": 240e-6,
    "L3_DCR": 0.35,
    "C3_ESR": 0.30,
    "tr_tf_buck": 60e-9,
    # 采样
    "R_vout_top": 100e3, "R_vout_bot": 5.1e3,
    "R_vbus_top": 100e3, "R_vbus_bot": 10e3,
    "R_vboost_top": 100e3, "R_vboost_bot": 4.7e3,
    "Rsh": 0.05, "INA_gain": 50.0,
    "Vadc_ref": 3.3, "adc_full": 4095.0,
    "ocp_vth": 2.9,
    # 泄放 / 辅助
    "R4_bleed": 22e3, "R5_bleed": 10e3,
    "P_aux": 1.44,
    "P_misc": 0.05,
    "eta_est": 0.79,
}


class Calc:
    def __init__(self, spec: Dict[str, float]):
        self.s = spec
        self.nodes: Dict[str, dict] = {}
        self._compute()

    def add(self, name: str, value: float, unit: str, formula: str, deps: List[str], note: str = ""):
        self.nodes[name] = {
            "value": round(float(value), 6),
            "unit": unit,
            "formula": formula,
            "deps": deps,
            "note": note,
        }
        return value

    # ------------------------------------------------------------------
    def _compute(self):
        s = self.s
        add = self.add

        # --- 系统 / 输入 ---
        T = 1.0 / s["f_sw"]
        f_half = T / 2.0
        add("T_sw_period_us", T * 1e6, "us", "1/f_sw", ["f_sw"])
        add("T_half_us", f_half * 1e6, "us", "T_sw/2", ["f_sw"])
        add("D_eff", 1.0 - s["t_dead_inv"] / f_half, "1",
            "1 - t_dead/(T/2)", ["f_sw", "t_dead_inv"])
        for tag, vin_key in (("min", "Vin_min"), ("nom", "Vin_nom"), ("max", "Vin_max")):
            add(f"Vbus_noload_{tag}_V",
                self.nodes["D_eff"]["value"] * s[vin_key] - 2 * s["Vf_rect"],
                "V", "D_eff*Vin - 2*Vf_rect", ["D_eff", vin_key, "Vf_rect"])

        add("Pout_ref_W", s["Pout_max"], "W", "Pout_max", ["Pout_max"])
        add("Pin_ref_W", s["Pout_max"] / s["eta_est"], "W", "Pout/eta_est", ["Pout_max", "eta_est"])
        add("Iin_nom_A", self.nodes["Pin_ref_W"]["value"] / s["Vin_nom"], "A", "Pin/Vin_nom", ["Pin_ref_W", "Vin_nom"])
        add("Iin_max_A", self.nodes["Pin_ref_W"]["value"] / s["Vin_min"], "A", "Pin/Vin_min", ["Pin_ref_W", "Vin_min"])

        # --- 逆变 ---
        add("Irms_pri_A", self.nodes["Iin_max_A"]["value"] / math.sqrt(self.nodes["D_eff"]["value"]),
            "A", "Iin_max/sqrt(D_eff)", ["Iin_max_A", "D_eff"])
        add("P_inv_cond_W", 2 * self.nodes["Irms_pri_A"]["value"] ** 2 * s["Rds_hot"],
            "W", "2*Irms^2*Rds_hot", ["Irms_pri_A", "Rds_hot"])
        add("P_inv_sw_W", s["Vin_nom"] * self.nodes["Irms_pri_A"]["value"] * s["tr_tf_sw"] * s["f_sw"],
            "W", "Vin*Irms*tr_tf*f_sw", ["Vin_nom", "Irms_pri_A", "tr_tf_sw", "f_sw"])
        add("P_gate_inv_W", 4 * s["Qg"] * s["Vg"] * s["f_sw"], "W", "4*Qg*Vg*f_sw", ["Qg", "Vg", "f_sw"])

        # --- 变压器 ---
        t_on = self.nodes["D_eff"]["value"] / (2.0 * s["f_sw"])
        add("T1_ton_us", t_on * 1e6, "us", "D_eff/(2*f_sw)", ["D_eff", "f_sw"])
        Ae_m2 = s["T1_Ae_mm2"] * 1e-6
        add("T1_dB_T", s["Vin_max"] * t_on / (s["T1_Np"] * Ae_m2), "T",
            "Vin_max*ton/(Np*Ae)", ["Vin_max", "T1_ton_us", "T1_Np", "T1_Ae_mm2"])
        add("T1_Bpk_T", self.nodes["T1_dB_T"]["value"] / 2.0, "T", "dB/2", ["T1_dB_T"])
        add("T1_sat_margin", s["Bsat_T"] / self.nodes["T1_Bpk_T"]["value"], "x", "Bsat/Bpk",
            ["Bsat_T", "T1_Bpk_T"])
        Lm = s["T1_AL_nH"] * 1e-9 * s["T1_Np"] ** 2
        add("T1_Lm_mH", Lm * 1e3, "mH", "AL*Np^2", ["T1_AL_nH", "T1_Np"])
        add("T1_Im_pk_A", s["Vin_max"] * t_on / Lm, "A", "Vin_max*ton/Lm",
            ["Vin_max", "T1_ton_us", "T1_Lm_mH"])

        # --- 整流 / LC ---
        add("D_rect_PIV_V", s["Vin_max"] * s["T1_Ns"] / s["T1_Np"], "V", "Vin_max*Ns/Np",
            ["Vin_max", "T1_Ns", "T1_Np"])
        add("D_rect_Iavg_A", s["Isec_dc"] / 2.0, "A", "Isec_dc/2", ["Isec_dc"])
        add("P_rect_W", 4 * self.nodes["D_rect_Iavg_A"]["value"] * s["rect_Vf"], "W",
            "4*Iavg_per_diode*Vf", ["D_rect_Iavg_A", "rect_Vf"])
        f0_lc = 1.0 / (2 * math.pi * math.sqrt(s["L1_H"] * s["C1_F"]))
        add("LC_f0_Hz", f0_lc, "Hz", "1/(2*pi*sqrt(L1*C1))", ["L1_H", "C1_F"])
        v_in_rect = self.nodes["Vbus_noload_nom_V"]["value"] + 2 * s["Vf_rect"]  # approx
        dIL_rect = (v_in_rect - self.nodes["Vbus_noload_nom_V"]["value"]) * self.nodes["D_eff"]["value"] * T / s["L1_H"]
        add("L1_dIL_A", dIL_rect, "A", "(Vrect-Vbus)*D*T/L1", ["Vbus_noload_nom_V", "D_eff", "f_sw", "L1_H"])
        add("P_L1_W", s["Isec_dc"] ** 2 * s["L1_DCR"], "W", "Isec_dc^2*DCR", ["Isec_dc", "L1_DCR"])
        add("Vbus_ripple_esr_mV", dIL_rect * s["C1_ESR"] * 1e3, "mV", "dIL*ESR", ["L1_dIL_A", "C1_ESR"])

        # --- Boost ---
        Vbus22 = self.nodes["Vbus_noload_min_V"]["value"]
        Vb = s["Vboost_default"]
        add("Boost_D_max", 1.0 - Vbus22 / Vb, "1", "1 - Vbus_min/Vboost", ["Vbus_noload_min_V", "Vboost_default"])
        add("Boost_Iout_max_A", s["Pout_max"] / Vb, "A", "Pout/Vboost", ["Pout_max", "Vboost_default"])
        add("Boost_IL_avg_A", s["Pout_max"] / (s["boost_eta"] * Vbus22), "A",
            "Pout/(eta_b*Vbus_min)", ["Pout_max", "boost_eta", "Vbus_noload_min_V"])
        add("Boost_dIL_A", Vbus22 * self.nodes["Boost_D_max"]["value"] / (s["L2_H"] * s["f_sw"]), "A",
            "Vbus_min*D/(L2*f)", ["Vbus_noload_min_V", "Boost_D_max", "L2_H", "f_sw"])
        add("Boost_IL_pk_A", self.nodes["Boost_IL_avg_A"]["value"] + self.nodes["Boost_dIL_A"]["value"] / 2.0,
            "A", "IL_avg + dIL/2", ["Boost_IL_avg_A", "Boost_dIL_A"])
        add("Boost_IL_rms_A",
            math.sqrt(self.nodes["Boost_IL_avg_A"]["value"] ** 2 + self.nodes["Boost_dIL_A"]["value"] ** 2 / 12.0),
            "A", "sqrt(Iavg^2+dIL^2/12)", ["Boost_IL_avg_A", "Boost_dIL_A"])
        R_load = Vb ** 2 / s["Pout_max"]
        add("Boost_RHPZ_Hz", (1 - self.nodes["Boost_D_max"]["value"]) ** 2 * R_load / (2 * math.pi * s["L2_H"]),
            "Hz", "(1-D)^2*R/(2*pi*L2)", ["Boost_D_max", "Pout_max", "Vboost_default", "L2_H"])
        add("Boost_f0_Hz", 1.0 / (2 * math.pi * math.sqrt(s["L2_H"] * s["C2_F"])), "Hz",
            "1/(2*pi*sqrt(L2*C2))", ["L2_H", "C2_F"])
        p_q_boost = (self.nodes["Boost_IL_rms_A"]["value"] ** 2 * self.nodes["Boost_D_max"]["value"] * s["Rds_hot"]
                     + 0.5 * Vb * self.nodes["Boost_IL_avg_A"]["value"] * 80e-9 * s["f_sw"]
                     + 0.5 * s["Coss"] * Vb ** 2 * s["f_sw"])
        add("P_boost_Q_W", p_q_boost, "W", "Irms^2*D*Rds + 0.5*V*I*tr*f + 0.5*Coss*V^2*f",
            ["Boost_IL_rms_A", "Boost_D_max", "Rds_hot", "Vboost_default", "Boost_IL_avg_A", "f_sw", "Coss"])
        add("P_boost_D_W", self.nodes["Boost_Iout_max_A"]["value"] * 0.55, "W", "Iout*Vf", ["Boost_Iout_max_A"])
        p_l2 = self.nodes["Boost_IL_rms_A"]["value"] ** 2 * s["L2_DCR"] + 0.10
        add("P_boost_L_W", p_l2, "W", "IL_rms^2*DCR + Pcore(0.10)", ["Boost_IL_rms_A", "L2_DCR"])

        # --- Buck ---
        add("Buck_D_max", s["Vout_max"] / Vb, "1", "Vout_max/Vboost", ["Vout_max", "Vboost_default"])
        add("Buck_D_min", s["Vout_min"] / Vb, "1", "Vout_min/Vboost", ["Vout_min", "Vboost_default"])
        add("Buck_dIL_max_A", (Vb / 2.0) * 0.5 / (s["L3_H"] * s["f_sw"]), "A",
            "Vout(1-Vout/Vb)/(L3*f) @ Vout=Vb/2", ["Vboost_default", "L3_H", "f_sw"])
        # 25V / 1A 参考点
        vref = 25.0
        iref = s["Pout_max"] / vref
        dref = vref / Vb
        add("Buck_D_at_25V", dref, "1", "25/Vboost", ["Vboost_default"])
        add("Buck_dIL_at_25V_A", vref * (1 - dref) / (s["L3_H"] * s["f_sw"]), "A",
            "V(1-D)/(L3*f)", ["Vboost_default", "L3_H", "f_sw"])
        add("Buck_f0_Hz", 1.0 / (2 * math.pi * math.sqrt(s["L3_H"] * s["C3_F"])), "Hz",
            "1/(2*pi*sqrt(L3*C3))", ["L3_H", "C3_F"])
        add("Buck_fz_esr_Hz", 1.0 / (2 * math.pi * s["C3_ESR"] * s["C3_F"]), "Hz",
            "1/(2*pi*ESR*C3)", ["C3_ESR", "C3_F"])
        add("Buck_ripple_esr_mV", self.nodes["Buck_dIL_max_A"]["value"] * s["C3_ESR"] * 1e3, "mV",
            "dIL_max*ESR", ["Buck_dIL_max_A", "C3_ESR"])
        p_q_buck = ((iref * math.sqrt(dref)) ** 2 * s["Rds_hot"]
                    + 0.5 * Vb * iref * s["tr_tf_buck"] * s["f_sw"]
                    + 0.5 * s["Coss"] * Vb ** 2 * s["f_sw"])
        add("P_buck_Q_W", p_q_buck, "W", "Irms^2*Rds + 0.5*V*I*tr*f + 0.5*Coss*V^2*f",
            ["Pout_max", "Vboost_default", "Rds_hot", "tr_tf_buck", "f_sw", "Coss"])
        add("P_buck_D_W", (1 - dref) * iref * 0.6, "W", "(1-D)*Iout*Vf(0.6)", ["Buck_D_at_25V", "Pout_max"])
        p_l3 = iref ** 2 * s["L3_DCR"] + 0.10
        add("P_buck_L_W", p_l3, "W", "Iout^2*DCR + Pcore(0.10)", ["L3_DCR", "Pout_max"])

        # --- 采样 ---
        for nm, top, bot in (("Vout", "R_vout_top", "R_vout_bot"),
                             ("Vbus", "R_vbus_top", "R_vbus_bot"),
                             ("Vboost", "R_vboost_top", "R_vboost_bot")):
            ratio = (s[top] + s[bot]) / s[bot]
            add(f"{nm}_div_ratio", ratio, "1", f"({top}+{bot})/{bot}", [top, bot])
            add(f"{nm}_fullscale_V", s["Vadc_ref"] * ratio, "V", "Vref*ratio", ["Vadc_ref", f"{nm}_div_ratio"])
            add(f"{nm}_lsb_mV", s["Vadc_ref"] / s["adc_full"] * ratio * 1e3, "mV",
                "Vref/4095*ratio", ["Vadc_ref", "adc_full", f"{nm}_div_ratio"])
        v_per_a = s["Rsh"] * s["INA_gain"]
        add("Iout_V_per_A", v_per_a, "V/A", "Rsh*gain", ["Rsh", "INA_gain"])
        add("Iout_fullscale_A", s["Vadc_ref"] / v_per_a, "A", "Vref/(Rsh*gain)", ["Vadc_ref", "Rsh", "INA_gain"])
        add("Iout_lsb_mA", s["Vadc_ref"] / s["adc_full"] / v_per_a * 1e3, "mA",
            "Vref/4095/(Rsh*gain)", ["Vadc_ref", "adc_full", "Rsh", "INA_gain"])
        add("OCP_threshold_A", s["ocp_vth"] / v_per_a, "A", "Vth/(Rsh*gain)", ["ocp_vth", "Rsh", "INA_gain"])

        # --- 损耗汇总（25V/1A 参考点，25W）---
        add("P_bleed_vboost_W", Vb ** 2 / s["R4_bleed"], "W", "Vboost^2/R4", ["Vboost_default", "R4_bleed"])
        add("P_bleed_out_W", vref ** 2 / s["R5_bleed"], "W", "Vout^2/R5", ["R5_bleed"])
        add("P_aux_W", s["P_aux"], "W", "辅助电源预算 (docs/14 §2.9)", ["P_aux"])
        add("P_misc_W", s["P_misc"], "W", "采样/显示/LED 等", ["P_misc"])
        p_trafo = 0.38 + 0.35
        add("P_trafo_W", p_trafo, "W", "Pcu(0.38)+Pcore(0.35)", [], "估算，见 docs/14 §2.3")
        p_inv = self.nodes["P_inv_cond_W"]["value"] + self.nodes["P_inv_sw_W"]["value"]
        add("P_inv_total_W", p_inv, "W", "P_cond+P_sw", ["P_inv_cond_W", "P_inv_sw_W"])
        p_boost = p_q_boost + self.nodes["P_boost_D_W"]["value"] + p_l2
        add("P_boost_total_W", p_boost, "W", "P_Q+P_D+P_L", ["P_boost_Q_W", "P_boost_D_W", "P_boost_L_W"])
        p_buck = self.nodes["P_buck_Q_W"]["value"] + self.nodes["P_buck_D_W"]["value"] + p_l3
        add("P_buck_total_W", p_buck, "W", "P_Q+P_D+P_L", ["P_buck_Q_W", "P_buck_D_W", "P_buck_L_W"])
        items = ["P_inv_total_W", "P_trafo_W", "P_rect_W", "P_L1_W", "P_boost_total_W",
                 "P_buck_total_W", "P_bleed_vboost_W", "P_bleed_out_W", "P_aux_W", "P_misc_W"]
        p_loss = sum(self.nodes[k]["value"] for k in items)
        add("P_loss_total_W", p_loss, "W", "sum(loss items)", items)
        eff = s["Pout_max"] / (s["Pout_max"] + p_loss)
        add("efficiency_est", eff, "1", "Pout/(Pout+Ploss)", ["P_loss_total_W", "Pout_max"])
        add("Pin_calc_W", s["Pout_max"] / eff, "W", "Pout/eff", ["efficiency_est", "Pout_max"])
        add("Iin_calc_nom_A", self.nodes["Pin_calc_W"]["value"] / s["Vin_nom"], "A", "Pin/Vin_nom",
            ["Pin_calc_W", "Vin_nom"])
        add("Iin_calc_max_A", self.nodes["Pin_calc_W"]["value"] / s["Vin_min"], "A", "Pin/Vin_min",
            ["Pin_calc_W", "Vin_min"])

    # ------------------------------------------------------------------
    def value(self, name: str) -> float:
        return self.nodes[name]["value"]

    def params_out(self) -> dict:
        return {
            "meta": {
                "project": "24V isolated wide-output digital power supply",
                "baseline": "v1.1 (ECO-001)",
                "generator": "tools/calc/power_calc.py",
            },
            "spec": self.s,
            "nodes": self.nodes,
        }

    def dep_graph(self) -> dict:
        return {
            name: {"deps": n["deps"], "value": n["value"], "unit": n["unit"]}
            for name, n in self.nodes.items()
        }

    def summary(self) -> str:
        def f(name, digits=3):
            return f"{self.nodes[name]['value']:.{digits}f} {self.nodes[name]['unit']}"
        lines = [
            "## power_calc v1.1 关键结果",
            "",
            "| 项 | 值 |",
            "| --- | --- |",
            f"| D_eff | {f('D_eff', 4)} |",
            f"| Vbus (22/24/26V, 空载) | {f('Vbus_noload_min_V',2)} / {f('Vbus_noload_nom_V',2)} / {f('Vbus_noload_max_V',2)} |",
            f"| 变压器 ΔB / Bpk / 饱和裕量 | {f('T1_dB_T',3)} / {f('T1_Bpk_T',3)} / {f('T1_sat_margin',2)} |",
            f"| Lm / Im_pk | {f('T1_Lm_mH',3)} / {f('T1_Im_pk_A',3)} |",
            f"| 逆变 Irms / P_cond / P_sw | {f('Irms_pri_A',2)} / {f('P_inv_cond_W',2)} / {f('P_inv_sw_W',2)} |",
            f"| 整流 PIV / Iavg/管 / P_rect | {f('D_rect_PIV_V',1)} / {f('D_rect_Iavg_A',3)} / {f('P_rect_W',2)} |",
            f"| LC f0 / L1_dIL | {f('LC_f0_Hz',0)} / {f('L1_dIL_A',3)} |",
            f"| Boost D_max / IL_avg / dIL / IL_pk | {f('Boost_D_max',3)} / {f('Boost_IL_avg_A',2)} / {f('Boost_dIL_A',3)} / {f('Boost_IL_pk_A',2)} |",
            f"| Boost f0 / RHPZ | {f('Boost_f0_Hz',0)} / {f('Boost_RHPZ_Hz',0)} |",
            f"| Buck D_min..D_max / dIL_max | {f('Buck_D_min',4)}..{f('Buck_D_max',3)} / {f('Buck_dIL_max_A',3)} |",
            f"| Buck f0 / ESR零点 / 纹波(ESR) | {f('Buck_f0_Hz',0)} / {f('Buck_fz_esr_Hz',0)} / {f('Buck_ripple_esr_mV',1)} |",
            f"| Vout 比 / 满量程 / LSB | {f('Vout_div_ratio',2)} / {f('Vout_fullscale_V',1)} / {f('Vout_lsb_mV',2)} |",
            f"| Iout V/A / 满量程 / LSB | {f('Iout_V_per_A',2)} / {f('Iout_fullscale_A',2)} / {f('Iout_lsb_mA',2)} |",
            f"| OCP 阈值 | {f('OCP_threshold_A',3)} |",
            f"| 损耗合计 (25W) / η | {f('P_loss_total_W',2)} / {f('efficiency_est',3)} |",
            f"| Pin / Iin(24V) / Iin(22V) | {f('Pin_calc_W',2)} / {f('Iin_calc_nom_A',2)} / {f('Iin_calc_max_A',2)} |",
        ]
        return "\n".join(lines)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    c = Calc(SPEC)
    if "--check" in argv:
        checks = {
            "D_eff==0.948": abs(c.value("D_eff") - 0.948) < 1e-9,
            "Vbus_nom~21.65": abs(c.value("Vbus_noload_nom_V") - 21.65) < 0.05,
            "T1_dB<0.25": c.value("T1_dB_T") < 0.25,
            "Boost_OCP~1.16": abs(c.value("OCP_threshold_A") - 1.16) < 0.01,
            "Buck_f0 200-240": 200 < c.value("Buck_f0_Hz") < 240,
            "Boost_f0 300-360": 300 < c.value("Boost_f0_Hz") < 360,
            "efficiency>0.70": c.value("efficiency_est") > 0.70,
        }
        for k, v in checks.items():
            print(f"[{'PASS' if v else 'FAIL'}] {k}")
        return 0 if all(checks.values()) else 1

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "params.json"), "w", encoding="utf-8") as fp:
        json.dump(c.params_out(), fp, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "dependency_graph.json"), "w", encoding="utf-8") as fp:
        json.dump(c.dep_graph(), fp, ensure_ascii=False, indent=2)
    text = c.summary()
    with open(os.path.join(OUT_DIR, "summary.md"), "w", encoding="utf-8") as fp:
        fp.write(text + "\n")
    print(text)
    print(f"\nwritten: {OUT_DIR}/params.json, dependency_graph.json, summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
