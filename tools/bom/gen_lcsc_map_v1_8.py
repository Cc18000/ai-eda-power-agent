#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_lcsc_map_v1_8.py -- 生成 hardware/bom/LCSC_MAP_v1.8.json（ECO-011 / 布局 v1.9 同步）
基线：LCSC_MAP_v1.7.json（140 项，与 EDA v1.8 crosscheck 140 件逐位号 LCSC 一致）
变更：Q1–Q4 裸 TO-220 无散热片（ECO-011）；PCB1–5 孔位/隔离带/无槽；BASE1 孔位；ENCL1 口径；
      non_eda_items 由 BOM v1.8 行重建（HS/TPAD 两行已取消）。
用法：python tools/bom/gen_lcsc_map_v1_8.py
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_bom as g  # noqa: E402

OUT = REPO / "hardware" / "bom" / "LCSC_MAP_v1.8.json"
BASE = REPO / "hardware" / "bom" / "LCSC_MAP_v1.7.json"
EDA_XCHECK = REPO / "hardware" / "eda" / "main_power_v18" / "bom_crosscheck.csv"
DATE = "2026-12-19"

Q14_EC = ("ECO-011：Q1–Q4 亦改裸 TO-220 无散热片（布局 v1.9：顶面 19 件/底面 121 件；Q1–Q4 各 ≈0.15W，"
          "RθJA≈62℃/W → ΔT≈9.3℃，环温 50℃ 下 Tj≤60℃；取消 HS1–HS4/HS7/HS8 与 TPAD；原 ECO-010 HS/TPAD 各 6 件方案作废）")

OV = {
    "Q1": dict(final_lcsc="C2566", mpn="IRF540NPBF", value="IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）",
               footprint_bom="TO-220-3_L10.0-W4.5-P2.54-L", ec7_changes=Q14_EC,
               note="Q1/Q2=A 桥；裸 TO-220 无散热片（ECO-011）；每管并 TVS2–TVS5；RC 吸收位 SNBR/SNBC 预留不装"),
    "Q5": dict(final_lcsc="C2566", mpn="IRF540NPBF", value="IRF540NPBF（100V/33A N-MOS）",
               footprint_bom="TO-220-3_L10.0-W4.5-P2.54-L",
               ec7_changes="ECO-010：Q5/Q6 裸 TO-220 无散热片（Q5 损耗≈0.30W、Q6≈0.12W，RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃）；"
                           "ECO-011：Q1–Q6 全部裸 TO-220（Q1–Q4 亦取消 HS/TPAD；布局 v1.9 顶 19/底 121）",
               note="Q5=Boost 主开关；裸 TO-220 无散热片（ECO-010/011）；配 RG5/RGS5"),
    "Q6": dict(final_lcsc="C2566", mpn="IRF540NPBF", value="IRF540NPBF（100V/33A N-MOS）",
               footprint_bom="TO-220-3_L10.0-W4.5-P2.54-L",
               ec7_changes="ECO-010：Q5/Q6 裸 TO-220 无散热片（Q5 损耗≈0.30W、Q6≈0.12W，RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃）；"
                           "ECO-011：Q1–Q6 全部裸 TO-220（Q1–Q4 亦取消 HS/TPAD；布局 v1.9 顶 19/底 121）",
               note="Q6=Buck 高边开关；裸 TO-220 无散热片（ECO-010/011）；配 RG6/RGS6"),
    "BASE1": dict(final_lcsc="立创FA/外购（非LCSC）", mpn="亚克力板 3mm（立创FA TPNB 系列/淘宝定制）",
                  value="亚克力绝缘底板 100×100×3mm（4×M3 孔随 PCB；孔心 (6,5)(94,6)(32.5,84)(32.5,15)）",
                  footprint_bom="100×100×3mm（4×M3 孔随 PCB 孔心）",
                  ec7_changes="ECO-010：板框 100×100mm 双面布局 → 底板 100×100×3mm；ECO-011：孔位随布局 v1.9 改为 "
                              "(6,5)(94,6)(32.5,84)(32.5,15)（非等距四角，打孔按此 4 点坐标）；取消铣槽",
                  note="非 EDA 结构件；立创FA 100×100×3mm 整板直购 ¥3.31 未税起 或淘宝定制 4×M3 孔 ¥8–20（以下单页为准）；等 PCB 孔位定稿（§B）"),
    "ENCL1": dict(final_lcsc="外购（选配）", mpn="—（选配，外购/定制）",
                  value="简易绝缘外壳（选配：亚克力拼装盒/3D 打印，适配 100×100mm 板框双面布局）",
                  footprint_bom="按 100×100mm 板框 + 双面器件高度定制",
                  ec7_changes="ECO-010：ENCL1 适配 100×100mm 双面布局；ECO-011：布局 v1.9 顶面 19 件（最高 F1 22.0mm）/底面 121 件，外壳随板框",
                  note="非 EDA 选配件；EVT 后按实测高度定制；不计入 ¥500 约束"),
    "PCB1": dict(final_lcsc="嘉立创 PCB 下单（非LCSC）", mpn="嘉立创 4 层板（普通工艺，按叠层）",
                 value="4 层板 1.6mm 外层 1oz，100×100mm（5 片/套；双面布局，ECO-011 布局 v1.9）",
                 footprint_bom="100×100mm，4 层，1.6mm，外层 1oz",
                 ec7_changes="ECO-010：板框 100×100mm 双面布局（4 层 1.6mm 1oz，5 片/套 ¥55–95）；ECO-011（布局 v1.9）："
                             "4×M3 非金属化安装孔孔心 (6,5)(94,6)(32.5,84)(32.5,15)（Ø3.2mm，孔禁布 r=4.6 全层无铜）；"
                             "隔离带 X=37.5–43.5mm（6mm 全层无铜：填充/导线/铺铜/内电层全禁，不禁元件；跨带白名单 T1/PS1/ADuM1200）；"
                             "不设 2mm 贯穿铣槽（无槽线，仅 1 圈外框）；双面分配顶 19/底 121；布局级 DRC Clearance 0 / Prohibited Region 0 / Connection Error 75 网未布线",
                 note="非 EDA 采购行（PCB1–PCB5，5 片/套）；Gerber 未产出前不下单；安装孔 4×M3 孔心 (6,5)(94,6)(32.5,84)(32.5,15)"),
}
for k in ("Q2", "Q3", "Q4"):
    OV[k] = dict(OV["Q1"])
for k in ("PCB2", "PCB3", "PCB4", "PCB5"):
    OV[k] = dict(OV["PCB1"])


def main():
    base = json.loads(BASE.read_text(encoding="utf-8"))
    # EDA v1.8 crosscheck（140 件，含 D14）
    eda_order, seen = [], set()
    with open(EDA_XCHECK, encoding="utf-8-sig") as f:
        for x in csv.DictReader(f):
            d = x.get("Designator", "")
            if d and d not in seen:
                seen.add(d); eda_order.append(d)
    base_items = {x["designator"]: dict(x) for x in base["items"]}
    items = []
    for d in eda_order:
        it = base_items.get(d, {"designator": d, "final_lcsc": "", "mpn": "", "value": "", "footprint_bom": "", "ec7_changes": "", "note": ""})
        it["designator"] = d
        if d in OV:
            it.update(OV[d])
        items.append(it)
    missing_base = sorted(set(eda_order) - set(base_items))
    extra_base = sorted(set(base_items) - set(eda_order))

    # 与 BOM v1.8 行 LCSC 对账
    R = g.rows_v18()
    by = {}
    for r in R:
        if g._is_dnp(r):
            continue
        for dd in g.expand_designators(r["Designator"]):
            by[dd] = r
    diff = [x["designator"] for x in items if by.get(x["designator"]) is None or by[x["designator"]]["LCSC"].strip() != x["final_lcsc"].strip()]

    # 非 EDA 采购/结构件（由 BOM v1.8 行重建：HS/TPAD 已取消不再出现）
    eda_set = set(eda_order)
    non_eda = []
    for r in R:
        if g._is_dnp(r):
            continue
        ds = g.expand_designators(r["Designator"])
        if any(dd not in eda_set for dd in ds):
            non_eda.append({"designators": r["Designator"], "qty": int(r["Qty"]), "category": r["Category"],
                            "final_lcsc": r["LCSC"], "mpn": r["MPN"], "value": r["Value_or_Spec"],
                            "footprint_bom": r["Footprint"], "note": r["Order_Note"][:200]})

    doc = {
        "meta": {
            "version": "v1.8", "eco": "ECO-011", "date": DATE,
            "purpose": "140 个 EDA 位号（EDA v1.8 实产 140 件含 D14）→ BOM v1.8 最终采购身份（布局 v1.9 同步：Q1–Q4 裸 TO-220 无散热片、HS/TPAD 取消、安装孔 (6,5)(94,6)(32.5,84)(32.5,15)、隔离带 X=37.5–43.5mm、无铣槽）",
            "source": "LCSC_MAP_v1.7.json（140 项）+ ECO-011 + hardware/eda/main_power_v18/bom_crosscheck.csv（140 件）+ BOM v1.8",
            "count": len(items), "eda_components": len(eda_order),
            "eda_sync": "EDA 已同步 140/140（hardware/eda/main_power_v18/bom_crosscheck.csv 140 件含 D14；与 BOM v1.8 / 本 MAP 逐位号 LCSC 0 差异；占位白名单：T1/L1/L2/L3 自绕，LCSC=自绕（外购磁材））",
            "fields_note": "ec7_changes 字段沿用：记录 ECO-007 / ECO-010 / ECO-011 全部位号级变更（v1.8 新增 ECO-011 标注）",
            "self_wind_designators": ["T1", "L1", "L2", "L3"],
            "self_wind_policy": "自绕磁件保留 EDA 占位符号，Value/属性标 BOM 规格并注明“占位/自绕”；final_lcsc = 自绕（外购磁材）；严禁按占位料号采购；L2/L3 按 EE30/15/7 PC40 卧式 35×27mm 建封装（ECO-010）",
            "ec11_changes": [
                {"designator": "Q1,Q2,Q3,Q4", "change": "裸 TO-220 无散热片（ECO-011；各 ≈0.15W，RθJA≈62℃/W → ΔT≈9.3℃，环温 50℃ 下 Tj≤60℃）；HS/TPAD 两行取消（原 ECO-010 各 6 件方案作废）"},
                {"designator": "PCB1–PCB5 / BASE1", "change": "安装孔 (6,5)(94,6)(32.5,84)(32.5,15)（Ø3.2mm，孔禁布 r=4.6 全层无铜）；隔离带 X=37.5–43.5mm（6mm 全层无铜，不禁元件；跨带 T1/PS1/ADuM1200）；不设 2mm 贯穿铣槽（无槽线）"},
                {"designator": "ENCL1", "change": "布局 v1.9 顶 19 件（最高 F1 22.0mm）/底 121 件；适配 100×100mm 双面布局（选配，不计入 ¥500 约束）"},
            ],
            "not_in_eda": {"J1P,J2P": "DORABO DB2EK-5.08-2P-BK-S C430453（板外配套插头）", "F1-SOCKET": "C206887",
                           "ST1–8 / SC1–12 / SW1–12 / BASE1 / ENCL1 / W1,W2 / TRM1 / DUP1–10 / MAT1": "结构/线材/辅材（非 EDA；HS/TPAD 已于 ECO-011 取消）",
                           "PCB1–PCB5": "100×100mm 4 层板 5 片/套（ECO-010/011）"},
            "verify_vs_bom_v18": {"diff": diff, "ok": not diff},
            "base_check": {"missing_from_v17": missing_base, "extra_in_v17": extra_base},
        },
        "items": items,
        "non_eda_items": non_eda,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"LCSC_MAP_v1.8.json written: {len(items)} items, non_eda={len(non_eda)} -> {OUT}; diff_vs_BOM={diff}; missing={missing_base} extra={extra_base}")
    from collections import Counter
    c = Counter(1 if i["final_lcsc"].startswith("C") else 0 for i in items)
    print("real lcsc:", c[1], "self-wind/non-lcsc:", c[0])
    return 0 if (not diff and not missing_base and not extra_base and len(items) == 140) else 1


if __name__ == "__main__":
    raise SystemExit(main())
