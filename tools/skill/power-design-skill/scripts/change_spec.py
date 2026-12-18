#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""change_spec.py -- 案例 3「改规格增量改版」演示：锁约束、依赖图求影响面、输出 ECO 草案

用法：
  python change_spec.py --change Iout_max=0.5 --tag case3_iout_0p5A
  python change_spec.py --change Vout_max=36 --tag case3_vout_36V
  python change_spec.py --change Vout_max=36 --change Vout_min=1.0 --tag case3_multi

输出到 cases/<tag>/impact.json + impact.md：
  1) 同一条计算内核重跑基线/变体，列出所有数值变化；
  2) 用参数依赖图反向闭包求出"受影响节点"（每个值可追溯）；
  3) 按规则给出硬件/BOM/固件影响清单（区分「必须改」「可选优化」「不受影响」）；
  4) 对“变更后的 spec”重算参数并调用 `rule_check.run_rules` 做规则回归，失败项写入
     `rule_failures` / `impact.md`（必须修复或经 ECO 豁免）；
  5) 输出增量改版 ECO 草案与复验清单。
"""
from __future__ import annotations
import argparse, copy, importlib.util, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
CASE_DIR = HERE.parent / "cases"
CALC_PATH = REPO / "tools" / "calc" / "power_calc.py"

SPEC_KEYS = None  # filled lazily


def load_calc_module():
    spec = importlib.util.spec_from_file_location("power_calc", CALC_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PC = load_calc_module()


def load_rule_module():
    spec = importlib.util.spec_from_file_location("rule_check", HERE / "rule_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RC = load_rule_module()
BASE_SPEC = copy.deepcopy(PC.SPEC)
KNOWN_KEYS = set(BASE_SPEC.keys())
SPEC_LABELS = {
    "Vin_min": "最低输入电压", "Vin_nom": "标称输入电压", "Vin_max": "最高输入电压",
    "Vout_min": "最低输出电压", "Vout_max": "最高输出电压", "Iout_max": "最大输出电流",
    "Pout_max": "最大输出功率", "f_sw": "开关频率", "Vboost_default": "Boost 默认母线",
    "L2_H": "Boost 电感", "C2_F": "Vboost 电容", "L3_H": "Buck 电感", "C3_F": "输出电容",
    "R_vout_top": "Vout 分压上臂", "R_vout_bot": "Vout 分压下臂",
}

# 规格变化 → 人工影响规则（依赖图之外的工程语义；每一条都写清楚依据）
IMPACT_RULES = {
    "Iout_max": {
        "title": "最大输出电流规格",
        "must": [
            "固件：`I_limit = min(Iset, Iout_max_new, 25W/Vout)`；串口协议 Iset 上限、OLED 设定范围同步改为新值；默认启动 Iset 夹到新上限。",
            "验收表 / 需求书 PR-04：最大电流与 25W 包络表更新（低压区功率上限变为 Iout_new×Vout）。",
            "硬件 OCP 规则回归失败：`OCP in [1.05,1.35]*Iout` —— 现 OCP 1.16A（0.05Ω×50×2.9V）要求落在 [1.05,1.35]×0.5=[0.525,0.675]A，实际 1.16A（2.32×）。必须重定 RP1（OCP_TH 2.9V→1.31–1.70V，对应 0.525–0.675A）或改 Rsh/INA240 增益（保持 2.9V 阈值时采样链增益 4.30–5.52V/A），并重跑 rule_check；若不改硬件须在 ECO 中明确豁免（软件 OCP 1.25A 兜底对 0.5A 规格余量偏大）。",
        ],
        "optional": [
            "输出 PTC F2：1A PTC 对 0.5A 规格偏大（保护变慢），可换 0.75A 级，但需核对保持电流与浪涌；可暂不换。",
            "风扇/2804 验证项：12V 下仍可带 0.4A 额定；若 Iout_new=0.5A，36V 以上电流能力降为 0.5A（原 0.694A@36V 改为受 Iset 限制），演示声明需更新。",
        ],
        "unchanged": [
            "逆变桥/变压器/整流 LC/Boost/Buck 功率级与全部磁性件、电容耐压、散热（因为 Pout_max=25W 的热与应力预算不变，仍然覆盖最坏情况）。",
            "电压采样分压、辅助电源；若仅整定 RP1 重定 OCP 阈值则 PCB 布局不变（若改 Rsh/INA240 增益需同步改 BOM/布局，见上条）。",
        ],
    },
    "Vout_max": {
        "title": "最高输出电压规格",
        "must": [
            "固件：Vset 上限改为新值（0.1V 单位）；OVP 判据 `min(Vset+2V, 58V)` 仍成立，无需改硬件；Vboost 联锁 `Vboost>=Vout+3V` 在新上限下更宽松。",
            "验收表 / 需求书 PR-02：输出范围写入新上限；若新上限 <25V，则 25W 包络需改用 `Ilimit=min(1A, 25/Vout)` 重算（本案例 36V>25V，包络不变）。",
        ],
        "optional": [
            "Vout 分压下臂 R6 5.1k（满量程 68V）：36V 规格下可换 9.1k（满量程约 48V，LSB 16.6→11.7mV），不换也完全满足量程与精度。",
            "Vboost 默认 65V 可降到 45V 以降低 Buck 压差与开关损耗（并允许 C2/C3 降 63V），但会改变 Buck 占空比/环路工作点与 Boost 损耗——属于另一项 L1 变更，建议 v2 再做，本次不改。",
            "输出电容 C3 100V 对 36V 过裕量，可降 63V 降本；但 BOM 可先不动以保持唯一变体。",
        ],
        "unchanged": [
            "输入级/逆变/变压器/整流 LC/Boost 主体、采样网络（分压比不变）、辅助电源、PCB（除固件外零硬件改动）。",
            "Boost 默认 65V 与所有器件耐压保持原裕量。",
        ],
    },
    "Vin_min": {
        "title": "最低输入电压",
        "must": ["输入电流、Vbus 最低值、Boost 最大占空比与电感峰值电流变化；需复核保险丝/输入端子/电感饱和与 UVLO 阈值。"],
        "optional": ["可核算 LRS-50-24 限流与适配器功率余量。"],
        "unchanged": ["输出级器件耐压（由 Vout/Vboost 决定，不由 Vin 决定）。"],
    },
    "Vboost_default": {
        "title": "Boost 默认母线电压",
        "must": ["Buck D_max/D_min、Boost D_max、纹波、损耗与环路工作点变化；需重跑 calc + rule_check；Boost 环路增益调度按新值复核。"],
        "optional": ["若提高 Vboost，需核对 C2/C3 与 Q5/Q6/D5/D6 耐压降额（100V）。"],
        "unchanged": ["采样分压不变（Vboost 分压满量程 73.5V 需仍覆盖新值），若超过需改 R8。"],
    },
    "Pout_max": {
        "title": "最大输出功率",
        "must": ["功率级电流/损耗/温升、输入电流、OCP 包络、电感饱和与整流管电流全部重算；需重跑 calc/rule_check/sim。"],
        "optional": ["散热与 PCB 铜厚复核。"],
        "unchanged": [],
    },
}


def spec_constraints(spec):
    errs = []
    if not (spec["Vout_min"] >= 0.5):
        errs.append("Vout_min 不能低于 0.5V（ECO-001 E2：0.5V 以下不保证精度）")
    if not (spec["Vout_max"] <= spec["Vboost_default"] - 3.0):
        errs.append("Vout_max 必须 ≤ Vboost_default − 3V（Buck 压差/联锁）")
    if not (0.05 <= spec["Iout_max"] <= 1.0):
        errs.append("Iout_max 超出硬件能力 0.05–1.0A（OCP 1.16A、L3/PTC/端子限制）")
    if not (spec["Pout_max"] <= 25.0 + 1e-9):
        errs.append("Pout_max 超过 25W 预算（适配器/热/电感）")
    if not (17.5 <= spec["Vin_min"] and spec["Vin_max"] <= 27.0):
        errs.append("输入超出 UVLO 17.5V / 过压 27.5V 窗口")
    if not (spec["Vout_max"] >= spec["Vout_min"]):
        errs.append("Vout_max < Vout_min")
    return errs


def reverse_closure(changed_keys, nodes):
    edges = {}
    for name, nd in nodes.items():
        for dep in nd["deps"]:
            edges.setdefault(dep, set()).add(name)
    seen = set(changed_keys); stack = list(changed_keys)
    while stack:
        cur = stack.pop()
        for nxt in edges.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt); stack.append(nxt)
    return seen


def run_case(changes: dict, tag: str, outroot: Path | None = None):
    bad = [k for k in changes if k not in KNOWN_KEYS]
    if bad:
        raise SystemExit(f"unknown spec key(s): {bad}; known: {sorted(KNOWN_KEYS)}")
    variant_spec = copy.deepcopy(BASE_SPEC)
    variant_spec.update(changes)
    errs = spec_constraints(variant_spec)
    base = PC.Calc(BASE_SPEC)
    var = PC.Calc(variant_spec)
    # 规则回归：针对“变更后的 spec”重算节点并调用 rule_check.run_rules（与 rule_check.py 同一套 23 条规则）
    rule_res = RC.summarize(RC.run_rules({"spec": variant_spec, "nodes": var.params_out()["nodes"]}))
    rule_total = rule_res["total"]
    rule_passed = rule_res["passed"]
    rule_pass = f"{rule_passed}/{rule_total}"
    rule_failures = [{"rule": x["rule"], "value": x["value"], "limit": x["limit"], "note": x["note"]}
                     for x in rule_res["failed_rules"]]
    changed_keys = sorted(changes.keys())
    closure = reverse_closure(changed_keys, base.nodes)
    affected_nodes = sorted(k for k in closure if k in base.nodes)
    nodes_rows = []
    for k in affected_nodes:
        old, new = base.nodes[k]["value"], var.nodes[k]["value"]
        nodes_rows.append({"node": k, "unit": base.nodes[k]["unit"], "formula": base.nodes[k]["formula"],
                           "old": old, "new": new, "changed": abs(new - old) > 1e-9,
                           "delta_pct": (round((new - old) / old * 100.0, 3) if old else None),
                           "deps": base.nodes[k]["deps"]})
    changed_rows = [r for r in nodes_rows if r["changed"]]
    unchanged_affected = [r["node"] for r in nodes_rows if not r["changed"]]

    # curated rules merged
    must, optional, unchanged, titles = [], [], [], []
    for k in changed_keys:
        rule = IMPACT_RULES.get(k)
        if rule:
            titles.append(rule["title"]); must += rule["must"]; optional += rule["optional"]; unchanged += rule["unchanged"]
    # calc-derived automatic warnings
    auto = []
    if "Iout_max" in changes:
        auto.append("计算内核（power_calc.py）的热/应力节点当前以 Pout_max=25W 为最坏条件，不单独依赖 Iout_max；变体能耗不降，属保守设计。Skill 生成参数表时需额外输出新的 Ilimit 包络表（见附录）。")
    envelope = []
    for v in (0.5, 1.0, 5.0, 12.0, 24.0, 25.0, 30.0, 36.0, 48.0, 55.0, variant_spec["Vout_max"]):
        if v > variant_spec["Vout_max"] + 1e-9 or v < variant_spec["Vout_min"] - 1e-9:
            continue
        ilim = min(variant_spec["Iout_max"], 25.0 / v)
        envelope.append({"Vout_V": v, "I_limit_A": round(ilim, 4), "P_max_W": round(ilim * v, 3)})

    verification = [
        f"规则回归（rule_check.run_rules 对变更后 spec）：{rule_pass}"
        + (f"；失败项：{'、'.join(f['rule'] for f in rule_failures)} → 必须修复或 ECO 豁免" if rule_failures else "（无失败项）"),
        "rerun: python tools/calc/power_calc.py --check + unittest",
        "rerun: python tools/skill/power-design-skill/scripts/rule_check.py",
        "若改动影响 Buck/Boost 工作点：重跑 tools/sim/sim_loops.py 与 sim_system.py（本次案例不改环路系数/拓扑）",
        "更新需求书/验收表对应条款并记录变更编号；打板前确认 BOM 差异（如有）",
    ]
    result = {
        "case": tag,
        "baseline": "v1.2",
        "changes": {k: {"old": BASE_SPEC[k], "new": changes[k], "label": SPEC_LABELS.get(k, k)} for k in changed_keys},
        "constraint_errors": errs,
        "rule_total": rule_total,
        "rule_passed": rule_passed,
        "rule_pass": rule_pass,
        "rule_failures": rule_failures,
        "affected_node_count": len(affected_nodes),
        "changed_node_count": len(changed_rows),
        "affected_but_unchanged": unchanged_affected,
        "changed_nodes": changed_rows,
        "affected_nodes": nodes_rows,
        "impacts": {"must": must, "optional": optional, "unchanged": unchanged, "titles": titles, "auto": auto},
        "envelope_new": envelope,
        "verification": verification,
    }
    outdir = (outroot or (CASE_DIR / tag)); outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "impact.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- Markdown ----
    L = [f"# 案例 3 · 改规格增量改版：{tag}\n",
         f"> 基线 v1.2 → 变体；spec 约束校验：**{'PASS' if not errs else 'FAIL: ' + '; '.join(errs)}**；"
         f"规则回归（`rule_check.run_rules` 对变更后 spec）：**{rule_pass}**"
         f"（{len(rule_failures)} 项失败）\n",
         "## 1. 变更输入（锁定的规格）\n", "| 规格 | 含义 | 原值 | 新值 |\n|---|---|---|---|"]
    for k in changed_keys:
        L.append(f"| `{k}` | {SPEC_LABELS.get(k, k)} | {BASE_SPEC[k]:g} | {changes[k]:g} |")
    L.append(f"\n约束检查（spec 范围/联锁）：{'✅ 全部通过' if not errs else '❌ ' + '; '.join(errs)}\n")
    L.append(f"### 规则回归（针对变更后的 spec 重算参数并跑 `rule_check.run_rules`，共 {rule_total} 条）：通过 **{rule_pass}**\n")
    if rule_failures:
        L.append("| 失败规则 | 实测值 | 判据/限值 | 说明 | 处置 |\n|---|---|---|---|---|")
        for f in rule_failures:
            L.append(f"| `{f['rule']}` | {f['value']} | {f['limit']} | {f['note']} | **必须修复或 ECO 豁免** |")
        L.append("\n> 规则回归失败项**必须修复**（重定器件/阈值/固件）**或经 ECO 明确豁免**；未关闭前不得宣称“规则全部通过”或“保护阈值不需改”。")
        L.append("> “spec 约束校验 PASS”只表示规格范围/联锁合法，不代表 23 条设计规则全过；规则以 `rule_check.run_rules` 为准。\n")
    else:
        L.append(f"- 规则回归：通过 **{rule_pass}**，无失败项。\n")
    L.append("## 2. 依赖图影响面（自动计算）\n")
    L.append(f"- 受影响节点（依赖闭包）：**{len(affected_nodes)}** 个，其中数值变化 **{len(changed_rows)}** 个；受影响但数值不变 {len(unchanged_affected)} 个。")
    L.append("\n| 节点 | 原值 | 新值 | 变化 | 公式 |\n|---|---|---|---|---|")
    for r in nodes_rows:
        mark = "**是**" if r["changed"] else "否"
        d = f"{r['delta_pct']:+.2f}%" if r["delta_pct"] is not None else "—"
        L.append(f"| `{r['node']}` | {r['old']:.4g} {r['unit']} | {r['new']:.4g} {r['unit']} | {mark} ({d}) | `{r['formula']}` |")
    L.append("\n## 3. 影响清单（工程语义）\n")
    for k in changed_keys:
        t = IMPACT_RULES.get(k, {}).get("title", k)
        L.append(f"### {t}（`{k}`）\n")
        L.append("**必须改：**")
        L += [f"- {x}" for x in (IMPACT_RULES.get(k, {}).get("must", []))]
        L.append("\n**可选优化：**")
        L += [f"- {x}" for x in (IMPACT_RULES.get(k, {}).get("optional", []))]
        L.append("\n**不受影响：**")
        L += [f"- {x}" for x in (IMPACT_RULES.get(k, {}).get("unchanged", []))]
        L.append("")
    if auto:
        L.append("### 计算内核提示\n")
        L += [f"- {x}" for x in auto]
        L.append("")
    L.append("## 4. 变体后的功率包络（I_limit=min(Iout_max,1A,25W/Vout)）\n")
    L.append("| Vout(V) | I_limit(A) | P_max(W) |\n|---|---|---|")
    for e in envelope:
        L.append(f"| {e['Vout_V']:g} | {e['I_limit_A']:.3f} | {e['P_max_W']:.2f} |")
    L.append("\n## 5. 增量改版 ECO 草案（未生效）\n")
    L.append("```")
    L.append(f"ECO：改规格增量改版 {tag}")
    L.append(f"基线：v1.2（ECO-002）；变更规格：" + "；".join(f"{k} {BASE_SPEC[k]:g}→{changes[k]:g}" for k in changed_keys))
    L.append(f"受影响节点：{len(affected_nodes)} 个（数值变化 {len(changed_rows)}）；硬件改动：见 §3 必须改/可选；不动拓扑。")
    L.append(f"规则回归：{rule_pass}" + (f"；失败项 " + "、".join(f["rule"] for f in rule_failures) + " → 必须修复或 ECO 豁免。" if rule_failures else "（无失败项）。"))
    L.append("复验：calc --check + unittest + rule_check + 相关仿真（如涉及工作点）+ 文档同步。")
    L.append("```\n")
    L.append("## 6. 复验清单\n")
    L += [f"- [ ] {x}" for x in result["verification"]]
    (outdir / "impact.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--change", action="append", default=[], help="key=value, 可多次")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--outroot", default=None)
    a = ap.parse_args(argv)
    changes = {}
    for c in a.change:
        if "=" not in c:
            raise SystemExit(f"bad --change {c}")
        k, v = c.split("=", 1)
        changes[k.strip()] = float(v)
    res = run_case(changes, a.tag, Path(a.outroot) if a.outroot else None)
    print(json.dumps({"case": res["case"], "constraints": res["constraint_errors"], "affected": res["affected_node_count"],
                      "changed": res["changed_node_count"], "rule_pass": res["rule_pass"],
                      "rule_failures": [f["rule"] for f in res["rule_failures"]],
                      "changed_nodes": [(r["node"], r["old"], r["new"]) for r in res["changed_nodes"]]},
                     ensure_ascii=False, indent=1))
    return 0 if not res["constraint_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
