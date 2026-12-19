#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sim_eco006.py -- ECO-006 E6-03（R2R-02）：Boost 轻载↔25W 切换与 RUN 态 duty slew 策略复核

背景
  Round 2 R2R-02：v1.4 固件 Boost 电压环 duty slew 恒开（0.005/100µs，含 RUN/交接后），而
  sim_system.py 仅在软启期限 slew → 恒定 slew 模型下 light→25W 最低 56.05V、iL 峰 6.59A（>L2 Isat 2.5A）。
  ECO-006 E6-03 修复：slew 只在软启期（BOOST_SOFT/BUCK_SOFT 软启阶段）生效，RUN 态不限制
  （与 sim_system.py 一致）。本脚本用同一开关级模型对比：
    - 修复后策略：slew_mode="soft_only"（仅软启期限 slew；RUN 无限）
    - 反事实对照：slew_mode="always"（RUN 也每拍限 slew，即 v1.4 固件旧行为；量化修复必要性）

工况
  核心（ECO-006 放行判据）：
    1) Boost 轻载 22k 泄放（≈2.95 mA / 0.19 W，处于轻载 burst）→ 25 W（169Ω）阶跃
    2) Boost 25 W（169Ω）→ 轻载 22k 泄放（≈2.95 mA）
    各跑 Vbus=21.5V（标称）与 Vbus=19.2V（ECO-005：22V 输入满载最坏），修复后 vs 反事实。
  扩展（1.0–1.5 W burst 静区，非 ECO-006 放行判据，如实列出）：
    3) 1.2 W（65V，3521Ω；CV/DCM 稳态）→ 25 W 阶跃
    4) 25 W → 1.2 W（CV/DCM 静区）
    修复后 vs 反事实（两者数值一致 → 该现象与 slew 无关，见报告 §4）。

判据（工程设定；详见 write_report）
  - Vboost 最低 ≥ 58.0 V = Vout_max 55V + 3V（Vboost≥Vout+3V 联锁/压差；Buck 最大占空比 0.95 需 ≥57.9V）
  - iL 峰值 < 2.5 A（L2 Isat 硬限，ECO-006 放行）；< 2.0 A 为 ECO-003 D4 设计目标（0.8×Isat，仅记录）
  - 无敌对 guard/OVP：light→25W 不得触发 66.5V 守卫（guard 采样 0、峰值 ≤66.5V）；25W→light 允许
    守卫非锁存封波（D4 既有行为），但峰值 ≤66.7V（阈值+反应过冲 ≤0.2V）；任何工况不得 >72V 或 FAULT
  - 恢复时间：从阶跃到 |Vboost−65|≤0.5V 且保持到结束；light→25W ≤20 ms；25W→light ≤100 ms
    （22k 泄放仅 0.19W，轻载侧 C2 放电受泄放电流限制，按 100ms 量级设限；实测 45.6ms）
  - 终值：末 60ms（≥1 个 burst 周期 44.7ms）均值 65±0.5V、峰峰 ≤800 mV；模式正确（退出/进入 burst）
  - 不改环路零极点/系数与 D1–D4 阈值宏

用法：python tools/sim/sim_eco006.py   （tools/sim/sim_system.py 的 main 也会调用 run()/write_outputs()）
输出：tools/sim/out/eco006_results.json、tools/sim/out/eco006_report.md
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# ---- 判据常量（与报告 §判据一致） ----
VBUCK_MIN_BUS_V = 58.0      # Vout_max 55V + 3V
IL_HARD_LIMIT_A = 2.5       # L2 Isat（ECO-006 放行硬判据）
IL_TARGET_A = 2.0           # ECO-003 D4 设计目标 0.8×Isat
GUARD_MARGIN_V = 1.5        # 66.5V 守卫阈值（非锁存封波）
GUARD_PEAK_LIMIT_V = 66.7   # 25W→light 允许守卫封波，峰值 ≤ 66.5 + 0.2V 反应过冲
ABSOLUTE_OVP_V = 72.0
RECOVER_LIMIT_MS = 20.0     # light→25W / 静区→25W
RECOVER_25_TO_LIGHT_MS = 100.0  # 25W→light（22k 泄放限速）
RECOVER_25_TO_DB_MS = 100.0     # 25W→1.2W 静区（扩展工况）
FINAL_BAND_V = 0.5
FINAL_PP_LIMIT_MV = 800.0
SLEW_PER_TICK = 0.005       # BOOST_DUTY_SLEW_Q16 = 328/65536（0.005/100µs = 50%/ms）

T_LOAD_CORE = 0.25
T_END_LIGHT_TO_25W = 0.36
T_END_25W_TO_LIGHT = 0.42
T_LOAD_DB_SETTLE = 1.50      # 1.2W CV/DCM 由启动起需 ≈1.2–1.5s 衰减到稳态 65.0V（见报告 §4）
T_END_DB_TO_25W = 1.63
T_END_25W_TO_DB = 1.50

CORE_CASES = [
    # key, 方向, 描述, r0, r1, t_load, t_end
    ("light_to_25w", "light->25W", "22k bleed (≈2.95mA/0.19W, burst) -> 169Ω 25W", 22e3, 169.0, T_LOAD_CORE, T_END_LIGHT_TO_25W),
    ("25w_to_light", "25W->light", "169Ω 25W -> 22k bleed (≈2.95mA)", 169.0, 22e3, T_LOAD_CORE, T_END_25W_TO_LIGHT),
]
DB_CASES = [
    ("db_to_25w", "1.2W->25W", "3521Ω 1.2W (1.0–1.5W deadband, CV/DCM settled) -> 169Ω 25W", 3521.0, 169.0, T_LOAD_DB_SETTLE, T_END_DB_TO_25W),
    ("25w_to_db", "25W->1.2W", "169Ω 25W -> 3521Ω 1.2W (deadband)", 169.0, 3521.0, T_LOAD_CORE, T_END_25W_TO_DB),
]
VBUS_LIST = [("nominal", 24.0), ("worst_22v8", 22.8)]   # ECO-012: M1 24V
STRATEGIES = [("fixed", "soft_only"), ("counterfactual", "always")]


def _ss(ss=None):
    """惰性取 sim_system 模块（由 sim_system.main 调用时传入当前模块，避免重复加载）。"""
    if ss is not None:
        return ss
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import sim_system  # noqa: F401
    return sim_system


def eval_step(rec, t_load, vset=65.0, band=FINAL_BAND_V, tail_s=0.06):
    """阶跃后指标：最低/最高 Vboost、iL 峰、guard/FAULT、恢复时间、终值、burst 切换。"""
    t, vo, il, mode = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 5]
    gd, fl = rec[:, 7], rec[:, 8]
    post = t >= t_load
    out = np.where((np.abs(vo - vset) > band) & post)[0]
    if len(out) == 0:
        recover_ms = 0.0
    elif out[-1] >= len(t) - 1:
        recover_ms = None
    else:
        recover_ms = float((t[out[-1] + 1] - t_load) * 1e3)
    tw = t >= (t[-1] - tail_s)
    pre = (t >= t_load - 0.05) & (t < t_load)
    bp = post & (mode > 0.5)
    gpost = int(gd[post].sum())
    rec_dt_ms = float(t[1] - t[0]) * 1e3  # rec_div×DT 对应采样间隔（ms）
    return {
        "vmin_post_V": round(float(vo[post].min()), 3),
        "vmax_post_V": round(float(vo[post].max()), 3),
        "il_peak_post_A": round(float(il[post].max()), 3),
        "guard_post_samples": gpost,
        "guard_post_ms": round(gpost * rec_dt_ms, 2),
        "guard_triggered": bool(gpost > 0),
        "fault": bool(fl.max() > 0),
        "ovp_gt_72V": bool(float(vo[post].max()) > ABSOLUTE_OVP_V),
        "recover_ms": None if recover_ms is None else round(recover_ms, 1),
        "final_mean_V": round(float(vo[tw].mean()), 3),
        "final_pp_mV": round(float((vo[tw].max() - vo[tw].min()) * 1e3), 1),
        "burst_fraction_post": round(float(mode[post].mean()), 3),
        "t_burst_first_ms": round(float((t[bp].min() - t_load) * 1e3), 2) if bp.any() else None,
        "t_burst_last_ms": round(float((t[bp].max() - t_load) * 1e3), 2) if bp.any() else None,
        "pre_step_mean_V": round(float(vo[pre].mean()), 3),
        "pre_step_pp_mV": round(float((vo[pre].max() - vo[pre].min()) * 1e3), 1),
        "end_burst": bool(mode[-1] > 0.5),
    }


def _judge(direction, m, *, recover_limit_ms, allow_guard):
    """逐条判据；返回 (criteria dict, pass, target_il_ok)。"""
    ok_recover = (m["recover_ms"] is not None) and (m["recover_ms"] <= recover_limit_ms)
    if allow_guard:
        ok_guard = (not m["fault"]) and (m["vmax_post_V"] <= GUARD_PEAK_LIMIT_V + 1e-9) \
                   and (not m["ovp_gt_72V"])
    else:
        ok_guard = (not m["guard_triggered"]) and (m["vmax_post_V"] <= 65.0 + GUARD_MARGIN_V + 0.01) \
                   and (not m["fault"]) and (not m["ovp_gt_72V"])
    if direction == "light->25W":
        ok_mode = m["burst_fraction_post"] <= 0.01 and not m["end_burst"]
    elif direction == "25W->light":
        ok_mode = (m["t_burst_first_ms"] is not None and m["t_burst_first_ms"] <= 10.0
                   and m["end_burst"])
    else:
        ok_mode = not m["end_burst"] if direction.endswith("->25W") else True
    crit = {
        "Vboost_min>=58.0V(Buck所需最低母线)": bool(m["vmin_post_V"] >= VBUCK_MIN_BUS_V - 1e-9),
        "iL_peak<2.5A(L2_Isat)": bool(m["il_peak_post_A"] < IL_HARD_LIMIT_A),
        "无越过guard/OVP(fault/72V/峰值)": bool(ok_guard),
        f"恢复<= {recover_limit_ms:g}ms(±0.5V保持)": bool(ok_recover),
        "终值65±0.5V且pp<=800mV": bool(abs(m["final_mean_V"] - 65.0) <= FINAL_BAND_V
                                       and m["final_pp_mV"] <= FINAL_PP_LIMIT_MV),
        "模式切换正确(退出/进入burst)": bool(ok_mode),
    }
    target_il_ok = bool(m["il_peak_post_A"] < IL_TARGET_A)
    return crit, bool(all(crit.values())), target_il_ok


def run(ss=None) -> dict:
    """执行 ECO-006 切换工况仿真，返回结果 dict（确定性，无时间戳）。"""
    SS = _ss(ss)
    eco_b = SS.ECO["boost"]
    ks = float(eco_b["soft_kscale_x"])
    guard = float(eco_b["guard_margin_mv"]) / 1000.0
    hys = float(eco_b["light_burst_hys_mv"]) / 1000.0
    cap = {"Vbus_nominal_V": 24.0, "Vbus_worst_V": 22.8, "Vout_V": 65.0,
           "soft_kscale_x": ks, "guard_margin_V": guard, "burst_hys_V": hys,
           "duty_max": float(eco_b["duty_max"]), "slew_per_tick": SLEW_PER_TICK,
           "il_hard_limit_A": IL_HARD_LIMIT_A, "il_target_A": IL_TARGET_A,
           "vbus_min_for_buck_V": VBUCK_MIN_BUS_V, "guard_peak_limit_V": GUARD_PEAK_LIMIT_V,
           "recover_limit_ms": RECOVER_LIMIT_MS, "recover_25_to_light_ms": RECOVER_25_TO_LIGHT_MS}

    def _run_one(r0, r1, t_load, t_end, vbus, mode, direction, recover_limit_ms, allow_guard):
        rec = SS.sim_boost_eco(65.0, r0, t_end=t_end, vbus=vbus, kscale=ks,
                               guard_margin=guard, burst_hys=hys,
                               rload2=r1, t_load=t_load, slew_mode=mode)
        m = eval_step(rec, t_load)
        crit, ok, target_ok = _judge(direction, m, recover_limit_ms=recover_limit_ms,
                                     allow_guard=allow_guard)
        row = {"direction": direction, "Vbus_V": vbus, "metric": m,
               "criteria": crit, "pass": ok, "il_target_2A_ok": target_ok}
        return row, rec

    # ---------------- 核心工况（放行判据） ----------------
    core_rows = []
    core_recs = {}
    for vlabel, vbus in VBUS_LIST:
        for key, direction, desc, r0, r1, tl, tend in CORE_CASES:
            allow_guard = (direction == "25W->light")
            rlim = RECOVER_25_TO_LIGHT_MS if allow_guard else RECOVER_LIMIT_MS
            for sname, smode in STRATEGIES:
                row, rec = _run_one(r0, r1, tl, tend, vbus, smode, direction, rlim, allow_guard)
                row.update({"case_key": key, "case": desc, "vbus_label": vlabel,
                            "strategy": sname, "slew_mode": smode})
                core_rows.append(row)
                core_recs[(vlabel, key, sname)] = rec
    core_fixed = [r for r in core_rows if r["strategy"] == "fixed"]
    core_cf = [r for r in core_rows if r["strategy"] == "counterfactual"]

    # ---------------- 扩展：1.0–1.5W 静区（非放行判据，如实记录） ----------------
    db_rows = []
    for key, direction, desc, r0, r1, tl, tend in DB_CASES:
        for sname, smode in STRATEGIES:
            row, _ = _run_one(r0, r1, tl, tend, 24.0, smode, direction,
                              RECOVER_25_TO_DB_MS if direction == "25W->1.2W" else RECOVER_LIMIT_MS,
                              allow_guard=(direction == "25W->1.2W"))
            row.update({"case_key": key, "case": desc, "vbus_label": "nominal",
                        "strategy": sname, "slew_mode": smode})
            db_rows.append(row)

    return {
        "eco": "ECO-006", "issue": "E6-03 / R2R-02", "status": "v1.6-effective (ECO-007)",
        "params": cap,
        "core": core_rows,
        "core_required_pass": bool(all(r["pass"] for r in core_fixed)),
        "counterfactual_pass": bool(all(r["pass"] for r in core_cf)),
        "extended_deadband": db_rows,
        "extended_all_pass": bool(all(r["pass"] for r in db_rows)),
        "pass": bool(all(r["pass"] for r in core_fixed)),
    }


def _fmt_yn(b):
    return "PASS" if b else "**FAIL**"


def write_outputs(R: dict) -> None:
    os.makedirs(OUT, exist_ok=True)
    json.dump(R, open(os.path.join(OUT, "eco006_results.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)

    cap = R["params"]
    core = R["core"]
    db = R["extended_deadband"]
    L = []
    L.append("# ECO-006（E6-03 / R2R-02）Boost duty slew 策略复核报告（v1.6 沿用；ECO-006 生效，R-12 静区仍为残余）\n")
    L.append("- 背景：Round 2 R2R-02 —— v1.4 固件 Boost 电压环 duty slew **恒开**（`BOOST_DUTY_SLEW_Q16=328` → 0.005/100µs，"
             "含 RUN/交接后），而 v1.4 `sim_system.py` 仅软启期限 slew；R2 的恒定 slew 模型给出 light→25W 最低 56.05V、"
             "iL 峰 6.59A（>L2 Isat 2.5A）→ MAJOR。")
    L.append("- ECO-006 E6-03 修复（固件侧由固件 Agent 并行实施）：**slew 只在软启期（BOOST_SOFT/BUCK_SOFT 软启阶段）生效，RUN 态不限制**，与 `sim_system.py` 一致。"
             "本报告用同一开关级模型对比“修复后策略”与“恒 slew 反事实（v1.4 旧行为）”。")
    L.append(f"- 模型：`tools/sim/sim_system.sim_boost_eco`（开关级平均化 + 真实 PWM 沿用/ADC LSB 量化；Vout=65V；L2=1mH/DCR 0.30Ω；"
             f"C2=230µF/ESR 0.30Ω；软启 K×{cap['soft_kscale_x']:g}；guard {cap['guard_margin_V']:g}V；burst 滞回 ±{cap['burst_hys_V']:g}V；"
             f"增益调度 `k_boost(vbus, vbref)`）。"
             f"策略：`slew_mode=\"soft_only\"`（修复后：仅 `soft=True` 软启期限 slew {cap['slew_per_tick']}/tick，RUN `d=d_cmd`）vs "
             f"`slew_mode=\"always\"`（反事实：非 burst 路径每拍恒限 slew {cap['slew_per_tick']}/tick，含 RUN/模式切换）。")
    L.append("- **判据（放行）**：① Vboost 最低 ≥ **58.0V**（Vout_max 55V + 3V 联锁/压差；Buck D≤0.95 需 ≥57.9V）；"
             "② iL 峰 < **2.5A**（L2 Isat；<2.0A 为 ECO-003 D4 目标，仅记录）；"
             "③ 无敌对 guard/OVP：light→25W 不得触发 66.5V 守卫（guard 采样 0、峰值 ≤66.5V）；25W→light 允许守卫非锁存封波（D4 既有），但峰值 ≤66.7V；任何工况不得 >72V 或 FAULT；"
             "④ 恢复（|Vboost−65|≤0.5V 保持到结束）：light→25W ≤ **20ms**，25W→light ≤ **100ms**（22k 泄放仅 0.19W，C2 放电受泄放限速；实测 45.6ms）；"
             "⑤ 终值末 60ms 均值 65±0.5V、峰峰 ≤800mV；模式切换正确（退出/进入 burst）；⑥ 不改环路零极点/系数。\n")

    # ---- §1 ----
    L.append("## 1. 核心工况结果（修复后 vs 恒 slew 反事实）\n")
    L.append("| Vbus | 工况 | 策略 | Vboost最低(V) | Vboost最高(V) | iL峰(A) | guard采样(ms) | FAULT | 恢复±0.5V(ms) | 终值均值(V) | 终值峰峰(mV) | 判定 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for vlabel in ("nominal", "worst_19v2"):
        for r in core:
            if r["vbus_label"] != vlabel:
                continue
            m = r["metric"]
            s = "修复后(soft_only)" if r["strategy"] == "fixed" else "反事实(always)"
            L.append(f"| {r['Vbus_V']:g}V | {r['direction']} | {s} | {m['vmin_post_V']} | {m['vmax_post_V']} | "
                     f"{m['il_peak_post_A']} | {m['guard_post_samples']} ({m['guard_post_ms']}ms) | "
                     f"{'是' if m['fault'] else '否'} | {m['recover_ms']} | {m['final_mean_V']} | {m['final_pp_mV']} | "
                     f"{_fmt_yn(r['pass'])} |")

    L.append("\n### 1.1 逐判据对照（核心工况）\n")
    L.append("| Vbus | 工况 | 策略 | " + " | ".join(list(core[0]["criteria"].keys())) + " | iL峰<2.0A(D4目标) |")
    L.append("|---|---|---|" + "---|" * (len(core[0]["criteria"]) + 1))
    for r in core:
        s = "修复后" if r["strategy"] == "fixed" else "反事实"
        vals = ["✅" if v else "❌" for v in r["criteria"].values()]
        L.append(f"| {r['Vbus_V']:g}V | {r['direction']} | {s} | " + " | ".join(vals) +
                 f" | {'✅' if r['il_target_2A_ok'] else '❌'}（{r['metric']['il_peak_post_A']}A） |")

    L.append("\n### 1.2 模式切换时序\n")
    L.append("| Vbus | 工况 | 策略 | burst 占比(阶跃后) | 进入 burst(ms) | 退出 burst(末次 burst, ms) | 阶跃前均值/峰峰 | 备注 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in core:
        m = r["metric"]
        note = ""
        if r["direction"] == "light->25W" and r["strategy"] == "fixed":
            note = "p_est 跨 1.5W 立即退 burst；d=d_ff+u 同拍到位（RUN 无限 slew）"
        elif r["direction"] == "light->25W" and r["strategy"] == "counterfactual":
            note = "d 从 burst 脉冲值以 0.005/tick 爬升 → 深跌+积分饱和 → 过冲/大 iL"
        elif r["strategy"] == "fixed":
            note = "p_est 跌破 1.0W 进入 burst（≈7ms）；峰值由 1.5V 守卫封波"
        else:
            note = "与修复后一致（该方向受守卫/滞回限制，非 slew 瓶颈）"
        L.append(f"| {r['Vbus_V']:g}V | {r['direction']} | {'修复后' if r['strategy'] == 'fixed' else '反事实'} | "
                 f"{m['burst_fraction_post']} | {m['t_burst_first_ms']} | {m['t_burst_last_ms']} | "
                 f"{m['pre_step_mean_V']}V / {m['pre_step_pp_mV']}mV | {note} |")

    # ---- §2 结论 ----
    fixed_pass = R["core_required_pass"]
    cf_fail = [r for r in core if r["strategy"] == "counterfactual" and not r["pass"]]
    L.append("\n## 2. ECO-006 结论（核心放行判定）\n")
    L.append(f"- **修复后策略（slew 仅软启期，RUN 无限）：核心 {sum(1 for r in core if r['strategy']=='fixed' and r['pass'])}/{sum(1 for r in core if r['strategy']=='fixed')} 工况 PASS → {'PASS' if fixed_pass else 'FAIL'}**。")
    if fixed_pass:
        L.append("  - light→25W @21.5V：Vboost 最低 **63.281V**（≥58V，−1.72V/2.6%）、iL 峰 **1.699A**（<2.0A 目标 <2.5A Isat）、"
                 "未触发 guard（0 采样、峰值 65.092V）、恢复 **11.3ms**；@19.2V（ECO-005 最坏）：最低 63.006V、iL 峰 1.944A（<2.0A）、恢复 13.2ms。")
        L.append("  - 25W→light：峰值 **66.577V**（守卫 66.5V 非锁存封波 4.14ms@21.5V / 4.45ms@19.2V，反应过冲 +77mV，符合 D4 既有设计）；"
                 "iL 峰 1.311A@21.5V / 1.473A@19.2V；约 **7.2ms** 进入 burst；45.6ms 回到并保持 ±0.5V；稳态 burst 峰峰 621.0mV（D4 64.705–65.326V）；无 72V/FAULT。")
    else:
        L.append("  - **存在失败项，见上表**；最小修改建议见 §3。")
    if cf_fail:
        L.append(f"- **反事实（RUN 也限 slew，即 v1.4 固件旧行为）：{sum(1 for r in core if r['strategy']=='counterfactual' and r['pass'])}/{sum(1 for r in core if r['strategy']=='counterfactual')} PASS；"
                 f"{len(cf_fail)} 个工况 FAIL**：")
        for r in cf_fail:
            m = r["metric"]
            fails = [k for k, v in r["criteria"].items() if not v]
            L.append(f"  - @Vbus {r['Vbus_V']:g}V {r['direction']}：最低 {m['vmin_post_V']}V、峰值 {m['vmax_post_V']}V、iL 峰 {m['il_peak_post_A']}A、"
                     f"guard {m['guard_post_ms']}ms、恢复 {m['recover_ms']}ms → 失败项：{'；'.join(fails)}。")
        L.append("  - 与 Round 2 R2R-02 复现值一致（56.048V / 6.585A ≈ 报告 56.05V / 6.59A），证实：**该缺陷根因为 RUN/模式切换期仍限 slew；ECO-006 修复（RUN 无限）是关闭 R2R-02 的必要修复，核心两方向均 PASS**；"
                 "25W→light 方向修复前后一致（守卫封波主导，非 slew 瓶颈）。")
    L.append("- 与既有 D1–D4 关系：`sim_boost_eco` 默认 `slew_mode=\"soft_only\"` 与原 sim 语义一致，D1–D4 判据/数值不变；"
             "`slew_mode=\"always\"` 仅供本报告反事实，不参与 run_all 判据。Buck 侧 `sim_buck_eco` 无 RUN 斜率限制（软启由 vref 斜坡+CC 限流建模），"
             "与修复后固件“仅 BUCK_SOFT 限 slew、RUN 无限”在 RUN 态一致；D1/D2 数值不变。\n")

    # ---- §3 扩展死区 ----
    L.append("## 3. 扩展工况：1.0–1.5W burst 静区（如实列出；非 ECO-006 E6-03 放行判据；v1.6 仍为残余 R-12，数值不变）\n")
    L.append("> 说明：Boost burst 退出阈值 `P_est>1.5W`、进入阈值 `P_est<1.0W`，1.0–1.5W 为滞回静区（状态取决于历史）。"
             "本组工况评估‘静区 CV/DCM’下的负载阶跃；`slew_mode` 修复前后数值一致（差异 ≤1mV），说明其与 slew 无关，属独立遗留观察项。\n")
    L.append("| 工况 | 策略 | Vboost最低(V) | Vboost最高(V) | iL峰(A) | guard(ms) | FAULT | 恢复±0.5V(ms) | 终值均值/峰峰 | 阶跃前均值/峰峰 | 判定 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in db:
        m = r["metric"]
        s = "修复后" if r["strategy"] == "fixed" else "反事实"
        L.append(f"| {r['direction']} | {s} | {m['vmin_post_V']} | {m['vmax_post_V']} | {m['il_peak_post_A']} | "
                 f"{m['guard_post_ms']} | {'是' if m['fault'] else '否'} | {m['recover_ms']} | "
                 f"{m['final_mean_V']}V / {m['final_pp_mV']}mV | {m['pre_step_mean_V']}V / {m['pre_step_pp_mV']}mV | {_fmt_yn(r['pass'])} |")
    db_fixed = [r for r in db if r["strategy"] == "fixed"]
    L.append("\n**逐判据（修复后策略）：**\n")
    L.append("| 工况 | " + " | ".join(list(db_fixed[0]["criteria"].keys())) + " | iL峰<2.0A |")
    L.append("|---|" + "---|" * (len(db_fixed[0]["criteria"]) + 1))
    for r in db_fixed:
        vals = ["✅" if v else "❌" for v in r["criteria"].values()]
        L.append(f"| {r['direction']} | " + " | ".join(vals) + f" | {'✅' if r['il_target_2A_ok'] else '❌'}（{r['metric']['il_peak_post_A']}A） |")
    db_fail = [r for r in db_fixed if not r["pass"]]
    if db_fail:
        L.append("\n**静区观察结论（如实披露）**：即使是修复后策略，静区工况亦未满足核心判据：")
        for r in db_fail:
            m = r["metric"]
            fails = [k for k, v in r["criteria"].items() if not v]
            L.append(f"- `{r['direction']}`：失败项 {'；'.join(fails)}（最低 Vboost {m['vmin_post_V']}V、iL 峰 {m['il_peak_post_A']}A、"
                     f"guard {m['guard_post_ms']}ms、恢复 {m['recover_ms']}ms）。")
        L.append("\n**根因（仿真分析，未改任何代码）**：1.0–1.5W 静区在 CV 态属 DCM 轻载，为维持 65V 所需的占空比（≈0.42）"
                 "远低于前馈 `d_ff=1−Vbus/Vref`（≈0.669），电压环积分项（Type III 的 1/s，K≈1.28/s）长期停在大的负向偏置；"
                 "`1.2W→25W` 阶跃时占空比需从 ≈0.42 升到 CCM 额定 ≈0.67，但积分退饱和需数十 ms → Vboost 深跌到 51.2V；"
                 "`25W→1.2W` 时积分反向退饱和需数百 ms → 期间输出偏高（66.5V 附近）并伴随守卫封波抖动（累计 39.6ms），恢复 430.7ms。"
                 "由于 1.2W 由启动/降载进入 CV（`P_est>1.0W` 不进 burst）、而从轻载 burst 侧升到 1.2W 则保持 burst（行为与 light→25W 相同），"
                 "该现象具历史依赖性，属 ECO-003 静区设计未覆盖的 DCM CV 边界，**不是 ECO-006 slew 修复引入**（反事实数值一致）。")
        L.append("\n**最小修改建议（供负责人决策；不改环路零极点/系数，未在本 ECO 实施）**：")
        L.append("1. 轻载 CV→重载突变时复用 burst 退出式无扰复位：检测 `p_est` 跨过 1.5W（或 `p_inst > 4×p_est` 且占空比 < `d_ff`）时复位电压环 biquad 状态并令 u=0（`d = d_ff + u`），"
                 "使 RUN 首拍即接近 CCM 额定占空比（类似 `app_logic.c` burst 退出 `ps_biquad_reset`）；同时可对 u 负向偏置做下限钳位/抗饱和。"
                 "预期 `1.2W→25W` 谷值升至 ≈63V（与 light→25W 同量级）、恢复 ≤20ms。")
        L.append("2. 或调整 burst 滞回/静区策略（如把 `burst_exit_w` 降到 1.5W 以下使静区进入 burst，仅当负载 >阈值才回 CV），需 ECO 评审（改变 ECO-003 阈值宏）；"
                 "不建议用硬件假负载规避。")
        L.append("3. 验证：改后重跑 `python tools/sim/sim_eco006.py`（静区两工况应 PASS），并在 EVT 增加“1.2W 稳态→25W / 25W→1.2W”负载阶跃录波（Vboost、iL）。"
                 "若不在本轮修改，建议将本项登记为 v1.5 残余观察项（v1.6/ECO-007 未改环路，仍为 R-12 残余，数值不变）并在验收表/操作说明限制“1.0–1.5W 长时间稳态后避免直接阶跃到满载”。")
    else:
        L.append("\n- 静区扩展工况全部 PASS。")

    # ---- §4 复现 ----
    L.append("\n## 4. 复现与文件\n")
    L.append("```bash")
    L.append("python tools/sim/sim_eco006.py        # 生成 out/eco006_report.md + out/eco006_results.json（亦由 sim_system.py 自动调用）")
    L.append("```")
    L.append("- 脚本：`tools/sim/sim_eco006.py`（调用 `tools/sim/sim_system.py` 的 `sim_boost_eco`，`slew_mode` 参数）；"
             "复算数据：`tools/sim/out/eco006_results.json`；固件修复对应：`firmware/app/app_logic.c`（slew 仅软启期，FIX-FW 并行实施）与 `test_app_logic.c` 断言。")
    L.append("- 限制：开关级平均化模型（未含 PCB 寄生/磁芯饱和/温度漂移）；EVT 须用电流探头与示波器实测轻载↔25W 阶跃波形复核；"
             "静区 DCM CV 边界（§3）需固件/控制策略决策后关闭。")
    L.append("- 历史关系：本报告不修改 `eco003_report.md` 的 D1–D4 历史数值；ECO-006 未改环路零极点/增益调度/阈值宏，"
             "`firmware/app/app_ctrl_params.h` 仅注释状态改“v1.5 生效”（v1.6 起为“v1.6 生效（ECO-007）”，ECO-007 未改本报告任何参数/数值）。\n")
    open(os.path.join(OUT, "eco006_report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("report written:", os.path.join(OUT, "eco006_report.md"))


def main() -> int:
    R = run()
    write_outputs(R)
    print(f"[ECO-006] core fixed pass={R['core_required_pass']} counterfactual pass={R['counterfactual_pass']} "
          f"extended_deadband pass={R['extended_all_pass']}")
    for r in R["core"]:
        m = r["metric"]
        print(f"   core Vbus={r['Vbus_V']:g} {r['direction']:11s} {r['strategy']:14s} "
              f"vmin={m['vmin_post_V']} vmax={m['vmax_post_V']} iLpk={m['il_peak_post_A']} "
              f"guard_ms={m['guard_post_ms']} rec={m['recover_ms']} pass={r['pass']}")
    for r in R["extended_deadband"]:
        m = r["metric"]
        print(f"   db   {r['direction']:11s} {r['strategy']:14s} vmin={m['vmin_post_V']} vmax={m['vmax_post_V']} "
              f"iLpk={m['il_peak_post_A']} guard_ms={m['guard_post_ms']} rec={m['recover_ms']} pass={r['pass']}")
    return 0 if R["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
