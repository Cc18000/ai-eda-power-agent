#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_lcsc_map_v1_7.py -- 生成 hardware/bom/LCSC_MAP_v1.7.json（ECO-010）
140 个 EDA 位号（139 既有 + 新增 D14）-> {designator, final_lcsc, mpn, value, footprint_bom, ec7_changes, note}
基线：LCSC_MAP_v1.6.json（139 项）+ ECO-010 覆盖项（U1/H1/H2/D14/L2/L3/T1/HS*/TPAD*/Q5/Q6/ST5–ST8/BASE1/ENCL1/PCB1–5）。
ec7_changes 字段沿用（记录 ECO-007 与 ECO-010 全部变更）。
用法：python tools/bom/gen_lcsc_map_v1_7.py
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_bom as g  # noqa: E402

OUT = REPO / "hardware" / "bom" / "LCSC_MAP_v1.7.json"
BASE = REPO / "hardware" / "bom" / "LCSC_MAP_v1.6.json"
EDA_XCHECK = REPO / "hardware" / "eda" / "main_power" / "bom_crosscheck.csv"
DATE = "2026-12-19"

OV = {
    "U1": dict(final_lcsc="C22396880", mpn="LCKFB-DKX-STM32F103C8T6（Blue Pill，自备已有）",
               value="STM32F103C8T6 Blue Pill 核心板（自备，不采购、不计价）",
               footprint_bom="CONN-TH_L53.3-W22.9_STM32F103C8T6-CARD",
               ec7_changes="ECO-010：U1 改自备（已有，不采购、不计价；Category=自备（已有，不采购），Qty 1，单价 0）；EDA 对应保留 C22396880；Order_Note=“已有核心板；不自购；板上焊 H1/H2 两排母座后插装”",
               note="2×20P（2.54mm）插装于 H1/H2 两排 1×20P 母座（行距 15.24mm=0.6in；H1=U1 pin1–20、H2=U1 pin21–40）；5V 由 D14 输出 5V_MCU 供电；预算与采购件数不含 U1"),
    "H1": dict(final_lcsc="C53244563", mpn="PM2.54-1-20P-Z（XYECONN 辛译）",
               value="1×20P 单排母座 2.54mm 直插 方孔 塑高 8.5mm 3A（Blue Pill 母座）",
               footprint_bom="插件 P=2.54mm 1×20P",
               ec7_changes="ECO-010：修正 v1.6 错误——H1/H2 由 2×20P 双排排母（行距 2.54mm，无法插 Blue Pill）改为两条 1×20P 单排母座（C53244563，XYECONN PM2.54-1-20P-Z）；Footprint=插件 P=2.54mm 1×20P",
               note="H1=U1 pin1–20；两排行距 15.24mm（0.6in）；备选 C53202183（LXWCONN 254PM-1x20P-V，库存 1236，MOQ 5）/ C7500785（XUNPU FH2.54-09-20PZD，库存 1159，MOQ 5）；不可用 2×20 双排排母；到料核针长 3.2mm/塑高 8.5mm/方孔"),
    "H2": dict(final_lcsc="C53244563", mpn="PM2.54-1-20P-Z（XYECONN 辛译）",
               value="1×20P 单排母座 2.54mm 直插 方孔 塑高 8.5mm 3A（Blue Pill 母座）",
               footprint_bom="插件 P=2.54mm 1×20P",
               ec7_changes="ECO-010：修正 v1.6 错误——H1/H2 由 2×20P 双排排母（行距 2.54mm，无法插 Blue Pill）改为两条 1×20P 单排母座（C53244563，XYECONN PM2.54-1-20P-Z）；Footprint=插件 P=2.54mm 1×20P",
               note="H2=U1 pin21–40；两排行距 15.24mm（0.6in）；备选 C53202183（库存 1236，MOQ 5）/ C7500785（库存 1159，MOQ 5）；不可用 2×20 双排排母"),
    "D14": dict(final_lcsc="C52191496", mpn="SS36",
                value="SS36（60V/3A 肖特基，SMA，5V 防倒灌串联二极管）",
                footprint_bom="SMA-SMD_L4.4-W2.7-LS5.4-RD",
                ec7_changes="ECO-010 新增位号 D14（待 EDA v1.8 同步）：阳极 A=5V_SEC→阴极 K=5V_MCU→U1-18（Blue Pill 5V）；SS36（C52191496，与 D1–D4 同料，MOQ 20 合并下单）",
                note="5V 防倒灌：阻断 USB 5V 与底板 5V_SEC 互灌；Vf≈0.35–0.45V@0.1A → 5V_MCU≈4.55–4.65V；EDA v1.8 需新增 D14 及 5V_MCU 网络（5V_SEC→D14→5V_MCU→U1-18）"),
    "L2": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：EE30/15/7 PC40 80T/0.75mm）",
               value="1mH 自绕：EE30/15/7 PC40 铁氧体磁芯（中柱气隙≈0.9mm，AL≈156 nH/N²）80 匝 0.75mm 漆包线（约 4 层）",
               footprint_bom="IND-TH_BD11.4-L22.9-P26.90-D0.8",
               ec7_changes="ECO-010 磁件改型：L2 由 T157-26 铁粉磁环 98T/1.2mm 改为 EE30/15/7 PC40 卧式（中柱气隙≈0.9mm，AL≈156 nH/N²）80 匝 0.75mm（约 4 层）；L@1kHz=1.0mH±10%、Isat≥2.5A（B≈0.29T）、DCR≤0.30Ω（≈0.18Ω）、包络≈35×27mm 高≈20mm；原 T157-26 方案作废；EDA 仍为占位符号（IND-TH_BD11.4…），PCB 阶段按 35×27 建 EE30 卧式封装",
               note="自绕/占位：保留占位符号，final_lcsc=自绕（外购磁材）；EE30/15/7 PC40 磁芯+骨架 5+5 共 3 套（T1/L2/L3 共用）；0.75mm 漆包线 100g；中柱气隙垫片 Kapton 0.9mm 叠层+点胶；Value/属性按 BOM v1.7 标注；不得改电感量"),
    "L3": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：EE30/15/7 PC40 102T/0.65mm）",
               value="2.2mH 自绕：EE30/15/7 PC40 铁氧体磁芯（中柱气隙≈0.65mm，AL≈211 nH/N²）102 匝 0.65mm 漆包线（约 4 层）",
               footprint_bom="IND-TH_BD4.0-L10.5-P14.50-D0.6",
               ec7_changes="ECO-010 磁件改型：L3 由 T157-26 铁粉磁环 145T/1.2mm 改为 EE30/15/7 PC40 卧式（中柱气隙≈0.65mm，AL≈211 nH/N²）102 匝 0.65mm（约 4 层）；L@1kHz=2.2mH±10%、Isat≥1.5A（B≈0.30T）、DCR≤0.35Ω（≈0.30Ω）、包络≈35×27mm 高≈20mm；原 T157-26 方案作废；EDA 仍为占位符号（IND-TH_BD4.0…），PCB 阶段按 35×27 建 EE30 卧式封装",
               note="自绕/占位：保留占位符号，final_lcsc=自绕（外购磁材）；EE30/15/7 PC40 磁芯+骨架 5+5 共 3 套（T1/L2/L3 共用）；0.65mm 漆包线 100g；中柱气隙垫片 Kapton 0.65mm 叠层+点胶；Value/属性按 BOM v1.7 标注；不得改电感量"),
    "T1": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：EE30/15/7 PC40 + 卧式骨架 5+5/6+6，20:20 0.6mm）",
               value="EE30/PC40 20:20 0.6mm（自绕）",
               footprint_bom="XFMR-TH_6P-L19.0-W17.0-P5.00-D0.8-S11.0",
               note="占位/自绕：保留占位符号；ECO-010：EE30/15/7 PC40 磁芯+骨架 5+5 共 3 套（T1/L2/L3 各 1 套合并采购）；T1 仍 20:20 0.6mm 无气隙（AL 3000–5000 均可；Lm 验收 1.4–2.1mH；Lk≤5µH；1kV 1min）；PCB 阶段改 EE30 卧式骨架 P5.0/行距 25.0"),
    "Q5": dict(final_lcsc="C2566", mpn="IRF540NPBF", value="IRF540NPBF（100V/33A N-MOS）", footprint_bom="TO-220-3_L10.0-W4.5-P2.54-L",
               ec7_changes="ECO-010：Q5/Q6 裸 TO-220 无散热片（Q5 损耗≈0.30W、Q6≈0.12W，RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃）；BOM 取消 Q5/Q6 散热片与导热垫（HS/TPAD 改 6 件：HS1–4,HS7–8 / TPAD1–4,TPAD7–8）",
               note="Q5=Boost 主开关；裸 TO-220 无散热片（ECO-010）；配 RG5/RGS5"),
    "Q6": dict(final_lcsc="C2566", mpn="IRF540NPBF", value="IRF540NPBF（100V/33A N-MOS）", footprint_bom="TO-220-3_L10.0-W4.5-P2.54-L",
               ec7_changes="ECO-010：Q5/Q6 裸 TO-220 无散热片（Q5 损耗≈0.30W、Q6≈0.12W，RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃）；BOM 取消 Q5/Q6 散热片与导热垫（HS/TPAD 改 6 件：HS1–4,HS7–8 / TPAD1–4,TPAD7–8）",
               note="Q6=Buck 高边开关；裸 TO-220 无散热片（ECO-010）；配 RG6/RGS6"),
    "ST5": dict(final_lcsc="C3010640", mpn="XHHD M3*10+6", value="M3×10+6 单头六角尼龙柱（16mm，OLED 立柱）", footprint_bom="M3×10+6 六角（对边 5.6mm）",
                ec7_changes="ECO-010 H-01：OLED 立柱 ST5–ST8 由 M3×5+6（11mm，C3010635）改为 M3×10+6（16mm，C3010640，与 ST1–ST4 同料）；避让核心板插装后顶面 ≈13.3mm",
                note="OLED 立柱 16mm（H-01：原 11mm < 核心板顶面 13.3mm，干涉 ≈2.3mm）；OLED 顶面 ≈19.6mm < F1 22.0mm"),
    "BASE1": dict(final_lcsc="立创FA/外购（非LCSC）", mpn="亚克力板 3mm（立创FA TPNB 系列/淘宝定制）",
                  value="亚克力绝缘底板 100×100×3mm（透明/茶色，四角 M3 孔；孔心 (6,6)(94,6)(6,94)(94,94)，孔距 88×88mm）",
                  footprint_bom="100×100×3mm（四角 M3 孔，孔距 88×88mm）",
                  ec7_changes="ECO-010：板框 100×100mm（双面布局，甲方硬约束；替代 v1.6 160×110 与 ECO-008 草案 180×120，草案作废）→ 底板 100×100×3mm（四角 M3 孔距 88×88mm）",
                  note="非 EDA 结构件；立创FA 100×100×3mm 整板直购 ¥3.31 未税起 或淘宝定制 4×M3 孔 ¥8–20（以下单页为准）；等 PCB 孔位定稿（§B）"),
    "ENCL1": dict(final_lcsc="外购（选配）", mpn="—（选配，外购/定制）", value="简易绝缘外壳（选配：亚克力拼装盒/3D 打印，适配 100×100mm 板框双面布局）",
                  footprint_bom="按 100×100mm 板框 + 双面器件高度定制",
                  ec7_changes="ECO-010：ENCL1 由适配 160×110 改为适配 100×100mm 双面布局（选配，不计入 ¥500 约束；估 ¥15–30）",
                  note="非 EDA 选配件；EVT 后按实测高度定制"),
    "PCB1": dict(final_lcsc="嘉立创 PCB 下单（非LCSC）", mpn="嘉立创 4 层板（普通工艺，按叠层）",
                 value="4 层板 1.6mm 外层 1oz，100×100mm（5 片/套；双面布局）",
                 footprint_bom="100×100mm，4 层，1.6mm，外层 1oz",
                 ec7_changes="ECO-010：板框 100×100mm（4 层 1.6mm 1oz，双面布局，甲方硬约束；替代 v1.6 160×110 与 ECO-008 草案 180×120，草案作废不再采纳）；4×M3 安装孔孔心 (6,6)(94,6)(6,94)(94,94)（孔距 88×88mm，距板边 6mm）；PCB 5 片/套估 ¥55–95（不计入 ¥500 约束）；Gerber 未产出前不下单",
                 note="非 EDA 采购行（PCB1–PCB5，5 片/套）；双面布局；孔径 Ø3.2mm，孔禁布 r=4.6 全层无铜"),
}
for k in ("HS1", "HS2", "HS3", "HS4", "HS7", "HS8"):
    OV[k] = dict(final_lcsc="C54320918", mpn="XSD 15*10*20 带针 本色", value="TO-220 铝散热片 15×10×20mm U 型 带针 本色（Q1–Q4 用 4 + 备 HS7/HS8）",
                 footprint_bom="15×10×20mm U 型 带针",
                 ec7_changes="ECO-010：Q5/Q6 取消散热片（裸 TO-220 无散热片）→ 散热片由 8 件改 6 件：HS1–HS4（Q1–Q4）+ HS7/HS8（备）；HS5/HS6 取消",
                 note="非 EDA 结构件；Q1–Q4 各 1 片 + 2 备；Q5 损耗≈0.30W、Q6≈0.12W，裸 TO-220 RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃")
for k in ("TPAD1", "TPAD2", "TPAD3", "TPAD4", "TPAD7", "TPAD8"):
    OV[k] = dict(final_lcsc="C2826364", mpn="NDST TO-220 有孔 13×19×0.3", value="NDST TO-220 绝缘导热矽胶片 13×19×0.3mm 有孔（Q1–Q4 用 4 + 备 TPAD7/TPAD8）",
                 footprint_bom="13×19×0.3mm",
                 ec7_changes="ECO-010：Q5/Q6 取消散热片（裸 TO-220）→ 导热矽胶片由 8 件改 6 件：TPAD1–TPAD4（Q1–Q4）+ TPAD7/TPAD8（备）；TPAD5/TPAD6 取消",
                 note="非 EDA 结构件；Q1–Q4 散热片与 TO-220 背板绝缘+导热；6 件（4 用 + 2 备）")
for k in ("ST6", "ST7", "ST8"):
    OV[k] = dict(OV["ST5"])
for k in ("PCB2", "PCB3", "PCB4", "PCB5"):
    OV[k] = dict(OV["PCB1"])


def main():
    base = json.loads(BASE.read_text(encoding="utf-8"))
    items = []
    seen, eda_order = set(), []
    with open(EDA_XCHECK, encoding="utf-8-sig") as f:
        for x in csv.DictReader(f):
            d = x.get("Designator", "")
            if d and d not in seen:
                seen.add(d); eda_order.append(d)
    # ECO-010 新增 D14（EDA v1.8 同步前先纳入）
    for d in g.ECO10_NEW:
        if d not in seen:
            seen.add(d); eda_order.append(d)
    # 基础项：来自 MAP v1.6（按位号）；新增位号 D14 用空底板
    base_items = {x["designator"]: dict(x) for x in base["items"]}
    for d in eda_order:
        it = base_items.get(d, {"designator": d, "final_lcsc": "", "mpn": "", "value": "", "footprint_bom": "", "ec7_changes": "", "note": ""})
        it["designator"] = d
        if d in OV:
            it.update(OV[d])
        items.append(it)
    # 与 BOM v1.7 行 LCSC 对账
    R = g.rows_v17()
    by = {}
    for r in R:
        if g._is_dnp(r):
            continue
        for dd in g.expand_designators(r["Designator"]):
            by[dd] = r
    diff = [x["designator"] for x in items if by.get(x["designator"]) is None or by[x["designator"]]["LCSC"].strip() != x["final_lcsc"].strip()]
    # 非 EDA 采购/结构件（供采购/EDA Agent 参考；不计入 140 个 EDA 位号）
    eda_set_all = set(eda_order)
    non_eda = []
    for r in R:
        if g._is_dnp(r):
            continue
        ds = g.expand_designators(r["Designator"])
        if any(dd not in eda_set_all for dd in ds):
            non_eda.append({"designators": r["Designator"], "qty": int(r["Qty"]), "category": r["Category"],
                            "final_lcsc": r["LCSC"], "mpn": r["MPN"], "value": r["Value_or_Spec"],
                            "footprint_bom": r["Footprint"], "note": r["Order_Note"][:200]})
    doc = {
        "meta": {
            "version": "v1.7", "eco": "ECO-010", "date": DATE,
            "purpose": "140 个 EDA 位号（139 既有 + ECO-010 新增 D14）→ BOM v1.7 最终采购身份（供 EDA v1.8 同步：U1 自备、H1/H2 两条 1×20P 母座、D14 5V 防倒灌、L2/L3 EE30 卧式自绕）",
            "source": "LCSC_MAP_v1.6.json（139 项）+ ECO-010 + 2026-12-19 WebSearch（H1/H2 C53244563 库存以下单页为准；备选 C53202183 库存 1236；C7500785 库存 1159）+ BOM v1.7",
            "count": len(items), "eda_components": len(eda_order),
            "eda_sync": f"EDA 已同步 140/140 口径：crosscheck 现有 {len(eda_order) - 1} 件（v1.7 状态）+ ECO-010 新增 D14（待 EDA v1.8 同步：新增 D14 与 5V_MCU 网络 5V_SEC→D14→5V_MCU→U1-18）= 140",
            "fields_note": "ec7_changes 字段沿用：记录 ECO-007 与 ECO-010 全部位号级变更（v1.7 新增 ECO-010 标注）",
            "self_wind_designators": ["T1", "L1", "L2", "L3"],
            "self_wind_policy": "自绕磁件保留 EDA 占位符号，Value/属性标 BOM 规格并注明“占位/自绕”；final_lcsc = 自绕（外购磁材）；严禁按占位料号采购；L2/L3 已由 T157-26 改 EE30/15/7 PC40 卧式（ECO-010），PCB 阶段按 35×27mm 建 EE30 卧式封装",
            "ec10_eda_changes": [
                {"designator": "U1", "change": "自备（已有，不采购、不计价）；EDA 保留 C22396880；H1/H2 两排 1×20P 母座（行距 15.24mm）插装"},
                {"designator": "H1,H2", "change": "C2977589（2×20P 双排错误）→ C53244563（XYECONN PM2.54-1-20P-Z，1×20P 单排母座，2.54mm，方孔，直插，塑高 8.5mm，3A）；Footprint=插件 P=2.54mm 1×20P；EDA v1.8 需改为两条 1×20P（行距 15.24mm）"},
                {"designator": "D14", "change": "新增 D14 = SS36（C52191496，SMA，与 D1–D4 同料）；A=5V_SEC→K=5V_MCU→U1-18；5V 防倒灌（阻断 USB 5V 与底板 5V_SEC 互灌）；EDA v1.8 新增 D14 与 5V_MCU 网络"},
                {"designator": "L2,L3", "change": "自绕磁件改型（值/电流不变）：L2=EE30/15/7 PC40 气隙≈0.9mm AL≈156 nH/N² 80T/0.75mm；L3=EE30/15/7 PC40 气隙≈0.65mm AL≈211 nH/N² 102T/0.65mm；包络≈35×27mm 高≈20mm；EDA 保留占位符号；原 T157-26 方案作废"},
                {"designator": "Q5,Q6", "change": "裸 TO-220 无散热片（ECO-010）；BOM HS/TPAD 各改 6 件（HS1–4,HS7–8 / TPAD1–4,TPAD7–8）"},
                {"designator": "ST5–ST8", "change": "OLED 立柱改 M3×10+6（16mm）C3010640（H-01；与 ST1–ST4 同料）"},
                {"designator": "PCB1–PCB5 / BASE1 / ENCL1", "change": "板框 100×100mm 双面布局（4 层 1.6mm 1oz；5 片/套 ¥55–95；4×M3 孔心 (6,6)(94,6)(6,94)(94,94)）；底板 100×100×3mm；外壳适配 100×100；ECO-008 草案（180×120）作废"},
            ],
            "not_in_eda": {"J1P,J2P": "DORABO DB2EK-5.08-2P-BK-S C430453（板外配套插头）", "F1-SOCKET": "C206887", "HS1–4,HS7–8 / TPAD1–4,TPAD7–8 / ST1–8 / SC1–12 / SW1–12 / BASE1 / ENCL1 / W1,W2 / TRM1 / DUP1–10 / MAT1": "结构/线材/辅材（非 EDA）", "PCB1–PCB5": "100×100mm 4 层板 5 片/套（ECO-010）"},
            "verify_vs_bom_v17": {"diff": diff, "ok": not diff},
        },
        "items": items,
        "non_eda_items": non_eda,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"LCSC_MAP_v1.7.json written: {len(items)} items -> {OUT}; diff_vs_BOM={diff}")
    from collections import Counter
    c = Counter(1 if i["final_lcsc"].startswith("C") else 0 for i in items)
    print("real lcsc:", c[1], "self-wind/non-lcsc:", c[0])


if __name__ == "__main__":
    main()
