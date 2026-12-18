#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_lcsc_map_v1_6.py -- 生成 hardware/bom/LCSC_MAP_v1.6.json（ECO-007）
139 个 EDA 位号（137 + ECO-007 新增 R10、R11）-> {designator, final_lcsc, mpn, value, footprint_bom, ec7_changes, note}
用法：python tools/bom/gen_lcsc_map_v1_6.py
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_bom as g  # noqa: E402

OUT = REPO / "hardware" / "bom" / "LCSC_MAP_v1.6.json"
EDA_XCHECK = REPO / "hardware" / "eda" / "main_power" / "bom_crosscheck.csv"
DATE = "2026-12-19"
ECO7_NEW = ["R10", "R11"]

# 自绕 4 位号（沿用 v1.5）
SELF_WIND = {
    "T1": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：EE30/15/7 PC40 + 卧式骨架 5+5/6+6，20:20 0.6mm）",
               value="EE30/PC40 20:20 0.6mm（自绕）",
               footprint_bom="XFMR-TH_6P-L19.0-W17.0-P5.00-D0.8-S11.0",
               note="占位/自绕：保留占位符号（LCSC 属性标“占位/自绕”，final_lcsc=自绕（外购磁材），非立创料号）；PCB 阶段改 EE30 卧式骨架 P5.0/行距 25.0；AL 3000–5000 均可、Lm 验收 1.4–2.1mH、Lk≤5µH、1kV 1min；严禁按占位料号采购"),
    "L1": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：T106-26 49T/0.8mm）",
               value="220µH/Isat≥2A/DCR≤0.15Ω（自绕 T106-26 49T 0.8mm）", footprint_bom="IND-SMD_L18.5-W15.2",
               note="占位/自绕：PCB 阶段改 TH 磁环 T106-26 OD26.9；DCR 0.109–0.126Ω、Isat(−30%)≈3.0–3.1A；保留占位符号"),
    "L2": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：T157-26 98T/1.2mm）",
               value="1mH/Isat≥2.5A/DCR≤0.30Ω（自绕 T157-26 98T 1.2mm）", footprint_bom="IND-TH_BD11.4-L22.9-P26.90-D0.8",
               note="占位/自绕：PCB 阶段改 TH 磁环 T157-26 OD39.9；DCR 0.150–0.174Ω、Isat(−30%)≈2.5A（临界，验收 ≥2.5A@25℃ 实测）；保留占位符号"),
    "L3": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：T157-26 145T/1.2mm）",
               value="2.2mH/Isat≥1.5A/DCR≤0.35Ω（自绕 T157-26 145T 1.2mm）", footprint_bom="IND-TH_BD4.0-L10.5-P14.50-D0.6",
               note="占位/自绕：PCB 阶段改 TH 磁环 T157-26 OD39.9；DCR 0.222–0.257Ω、Isat(−30%)≈1.55–1.6A（临界，验收 ≥1.5A@25℃ 实测）；保留占位符号"),
}

OVERRIDES = {
    "TVS6": dict(final_lcsc="C283898", mpn="SMAJ26A（DOWO 东沃）", value="SMAJ26A（单向 TVS，26V 截止，SMA，400W）",
                 footprint_bom="SMA_L4.4-W2.6-LS5.0-RD",
                 ec7_changes="E7-01: TVS6 由 1SMA4752A 齐纳（C49242706）改为低钳位单向 TVS SMAJ26A（C283898，SMA/DO-214214? 见 note）；Vrwm 26V，Vbr 28.9–31.9V，Vc 42.1V@Ipp 9.5A（页面值；ECO 文本 9.8A 已于 Round 4 勘误为 9.5A），400W；R9 22Ω/1W + C_A1 100nF 保留".replace("SMA/DO-214214? 见 note", "SMA/DO-214AC"),
                 note="钳位自洽计算：I=(45.4−V)/22、V=Vbr+Rd·I（Rd≈1.35Ω）→ VIN_U9,max≈32.6V ≤35V（余量 2.4V）；P_R9≈7.4W、P_TVS6≈18.9W 脉冲（10/1000µs 量级）；正常 26V 输入 VIN_U9≈25.6V<Vrwm=26V 不导通；持续过压故障见 R-09（瞬态设计）；立创库存 2459；备选 C383018（晶导微，库存 18K+）/ C5334021（ElecSuper，库存 685）/ C5189781（MSKSEMI，库存 41）；SMBJ26A 记录为备选；阴极（K）→VIN_U9，阳极（A）→PGND"),
    "R10": dict(final_lcsc="C17395", mpn="0805W8F1741T5E（UNI-ROYAL 厚声）", value="1.74kΩ ±1% 0805（OVP 分压上臂）",
                footprint_bom="R0805",
                ec7_changes="E7-05 新增：硬件 Vout OVP 分压上臂 R10（OVP_REF=3V3×R11/(R10+R11)；U8-6=2IN−）",
                note="1.74kΩ ±1% 125mW 0805（厚膜，UNI-ROYAL 0805W8F 系列同现有电阻）；OVP_REF=3V3×10k/(1.74k+10k)=2.811V → Vout 阈值 57.9V（±1% 最坏 56.8–59.1V，高于 55V 额定 ≥1.8V、低于 65V Vbus）；库存以下单页为准；备选 YAGEO C482980（RC0805FR-071K74L）/ FH C304822（RS-05K1741FT）；若 1.74k 无货改 1.80k C139934（FH，现货 12,200，MOQ 100）→ 2.797V/57.65V 并在报告写明"),
    "R11": dict(final_lcsc="C17414", mpn="0805W8F1002T5E（UNI-ROYAL 厚声）", value="10kΩ ±1% 0805（OVP 分压下臂）",
                footprint_bom="R0805",
                ec7_changes="E7-05 新增：硬件 Vout OVP 分压下臂 R11（OVP_REF；U8-6=2IN−）；与 10k 组同料 C17414，独立位号行",
                note="10kΩ ±1% 0805（0805W8F1002T5E，同 10k 组 C17414）；OVP_REF=3V3×10k/(R10+10k)=2.811V（R10=1.74k）；U8-5(2IN+)=VOUT_ADC、U8-6(2IN−)=OVP_REF、U8-7(2OUT) 与 U8-1(1OUT) 线与→BKIN；固件读 BKIN：vout>56V 报 0x0D HW_OVP，否则 0x01 HW_OCP"),
    "F2": dict(final_lcsc="C49326266", mpn="2920L200/60GR（LUTE 陆特）", value="2920L200/60GR（60V/2.0A/4A trip，2920）",
               footprint_bom="F2920",
               ec7_changes="E7-02/E7-07: F2 回退到电压反馈点之后（VOUT→F2→VOUT_TERM；反馈点 VOUT_F={L3-2,C3+,Rsh-1,U7-8} 在 F2 之前；脱扣不破坏环路；PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)）；降额数字更正：25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A（≤60℃ 环温；连续 1A 注意）；LOFC 后备 2 tick=0.2ms（E7-04）；料号仍 C49326266",
               note="60V/2.0A hold/4A trip/40A/Pd 2W/Rmin 20mΩ/R1max 120mΩ/2920；立创库存 12,073，¥1.0764@1+；OCP 1.16A 先动作；LOFC 后备 2 tick=0.2ms（E7-04）；备选 C50766776（SMD200L-60V，MOQ 5）"),
    "TVS1": dict(final_lcsc="C178227", mpn="SMBJ28A（Littelfuse）", value="SMBJ28A（单向 TVS，28V 截止，SMB/DO-214AA，600W）",
                 footprint_bom="SMB_L4.6-W3.6-LS5.3-RD",
                 ec7_changes="",
                 note="已同步（EDA LCSC = C178227，Littelfuse SMBJ28A）；Vrwm 28V，Vc 45.4V，Ipp 13.3A，600W；单向，阴极→VIN_F；v1.4 备选记录 C356769 作废不再引用"),
    "C_DC1": dict(final_lcsc="C3775356", mpn="R60DN44705030J（KEMET 基美）", value="4.7µF/63V film（±5%，P=22.5mm）",
                  footprint_bom="CAP-TH_L26.5-W7.0-P22.5-D0.8",
                  note="KEMET R60 盒式 26.5×7×16mm（EDA 现占位 P15.0/D0.9 为占位，PCB 阶段换 P22.5）；每只分担 0.74A rms@50kHz；Irms@100kHz 列为“下单前规格书截图核对（每只 0.74A rms@50kHz）”；备选 TDK C3774618（P=15mm）；立创现货 50+50"),
    "C0": dict(final_lcsc="C3291472", mpn="SVZ1HM221GCRE00RAXXX（AISHI 艾华，固态）", value="220µF/50V 固态聚合物",
               footprint_bom="CAP-SMD_BD10.0-L10.3-W10.3-LS11.0-FD",
               note="2.3A@100kHz，ESR 30mΩ，2000h@105℃；库存以商城页为准（不写死）；EDA 封装已更新为 Ø10"),
    "C2": dict(final_lcsc="C5178523", mpn="NXA100V220M16*20 LO（SAMYOUNG 三莹）", value="220µF/100V 105℃ 高频低阻电解",
               footprint_bom="CAP-TH_BD16.0-P7.50-D1.2-FD",
               note="1.35A@100kHz，ESR 48mΩ，10000h@105℃；库存以商城页为准（约 200–500 只，够 2 只→尽快）；备选 C150382 / C430202 / C1597294"),
}

NOTES = {
    "TVS2": "TVS2–TVS5 逆变钳位（SMAJ33A，C143131）；TVS6 已改 SMAJ26A（C283898，ECO-007 E7-01），不在本组",
    "TVS3": "同 TVS2（SMAJ33A，C143131）", "TVS4": "同 TVS2（SMAJ33A，C143131）", "TVS5": "同 TVS2（SMAJ33A，C143131）",
    "C_DEC_U8": "5V_SEC（U8 VCC 去耦；netlist 5V_SEC 含 C_DEC_U8-1）",
    "U8": "VCC（U8-8）=5V_SEC；1IN+=IOUT_ADC/1IN−=RP1 2.9V/1OUT→BKIN（OCP）；2IN+=VOUT_ADC（U8-5）/2IN−=OVP_REF（U8-6）/2OUT（U8-7）与 1OUT 线与→BKIN（硬件 Vout OVP，阈值 57.9V；ECO-007 E7-05）",
    "Q7": "Q7/Q8 同型号 C400894 ×2", "Q8": "Q7/Q8 同型号 C400894 ×2",
    "R1": "100k 0805（分压上臂；C149504 组）", "R2": "100k 0805（分压上臂；C149504 组）", "R3": "100k 0805（分压上臂；C149504 组）",
    "RQ9PD": "100k 0805（Q9 栅极下拉；C149504 组）", "R_DC": "100k 0805（隔直直流电位；C149504 组）",
    "RQ7G": "10k 0805（C17414 组）", "RQ8GS": "10k 0805（C17414 组）", "RSD3": "10k 0805（U5 SD 下拉至 GND；C17414 组）",
    "R7": "10k 0805（Vbus 分压下臂；C17414 组）",
    "R8": "4.3k ±1% 0805（ECO-005 E5-11）", "R9": "22Ω ±1% 1W 2512（配 TVS6 SMAJ26A；限流 22Ω）",
    "C8": "CL31B106KBHNNNE X7R 10µF/50V 1206（ECO-006 E6-06；LCSC 108,710+）；备选 C13585",
    "J1P": "", "J2P": "",
}

OVERRIDES["C_DC2"] = dict(OVERRIDES["C_DC1"])
OVERRIDES["C1"] = dict(final_lcsc="C46550472", mpn="MA35V470M10X13（JIERR 捷而瑞，固态）", value="470µF/35V 固态聚合物",
                       footprint_bom="CAP-SMD_BD10.0-L10.3-W10.3-FD-LS11.0",
                       note="3.8A@100kHz，ESR 16mΩ，2000h@105℃；EDA 已同步 C46550472（封装 BD10.0-L10.3）；PCB 阶段按实料 Ø10×13 核焊盘")
OVERRIDES["C0"] = dict(final_lcsc="C3291472", mpn="SVZ1HM221GCRE00RAXXX（AISHI 艾华，固态）", value="220µF/50V 固态聚合物",
                       footprint_bom="CAP-SMD_BD10.0-L10.3-W10.3-LS11.0-FD",
                       note="2.3A@100kHz，ESR 30mΩ，2000h@105℃；库存以商城页为准（不写死）；EDA 已同步 C3291472（封装 BD10.0-L10.3；实料 D10×12.5）")
OVERRIDES["TVS6"] = dict(OVERRIDES["TVS6"])
OVERRIDES["TVS6"]["note"] = OVERRIDES["TVS6"]["note"] + "；SMA 封装：EDA 现 1SMA4752A 符号为 SMA_L4.3-W2.6-LS5.0-RD，与 TVS2–TVS5 的 SMA_L4.4-W2.6-LS5.0-RD 均为 SMA（DO-214AC）2 焊盘；PCB 阶段统一以 SMAJ26A 库封装/焊盘为准"
OVERRIDES["C3"] = dict(OVERRIDES["C2"])


def main():
    rows = g.rows_v15()
    by_des = {}
    for r in rows:
        if g._is_dnp(r):
            continue
        for d in g.expand_designators(r["Designator"]):
            by_des[d] = r
    eda = []
    if EDA_XCHECK.exists():
        with open(EDA_XCHECK, encoding="utf-8-sig") as f:
            eda = [x["Designator"] for x in csv.DictReader(f) if x.get("Designator")]
    seen, eda_sorted = set(), []
    for d in eda:
        if d not in seen:
            seen.add(d); eda_sorted.append(d)
    # ECO-007 新增 R10/R11（EDA 同步前先纳入映射）
    for d in ECO7_NEW:
        if d not in seen:
            seen.add(d); eda_sorted.append(d)
    items = []
    for d in eda_sorted:
        if d == "R10":
            base = dict(designator="R10", final_lcsc="", mpn="", value="", footprint_bom="", ec7_changes="", note="")
            base.update(OVERRIDES["R10"]); items.append(base); continue
        if d == "R11":
            base = dict(designator="R11", final_lcsc="", mpn="", value="", footprint_bom="", ec7_changes="", note="")
            base.update(OVERRIDES["R11"]); items.append(base); continue
        r = by_des.get(d)
        if r is None:
            raise SystemExit("designator not in BOM rows: " + d)
        it = {"designator": d, "final_lcsc": r["LCSC"], "mpn": r["MPN"], "value": r["Value_or_Spec"],
              "footprint_bom": r["Footprint"], "ec7_changes": "", "note": NOTES.get(d, "")}
        if d in SELF_WIND:
            it.update(SELF_WIND[d])
        if d in OVERRIDES:
            it.update(OVERRIDES[d])
        fp = it["footprint_bom"]
        if "（" in fp:
            clean, ann = fp.split("（", 1)
            it["footprint_bom"] = clean.strip()
            ann = ann.rstrip("）").strip()
            it["note"] = (ann + "；" + it["note"]) if it["note"] else ann
        items.append(it)
    # R10/R11 的 footprint 归一化（已为 R0805，无需处理）
    doc = {
        "meta": {
            "version": "v1.6", "eco": "ECO-007", "date": DATE,
            "purpose": "139 个 EDA 位号（137 + 新增 R10、R11）→ BOM v1.6 最终采购身份（供 EDA 器件库/属性全量对齐；E7-01/E7-05/E7-06）",
            "source": "hardware/bom/BOM_v1.6.csv + LCSC_MAP_v1.5.json + ECO-007 + 2026-12-19 补检索（SMAJ26A C283898 等；1.74k 0805 C17395 等）",
            "count": len(items), "eda_components": len(eda_sorted),
            "eda_sync": "EDA v1.6 139 器件 / 74 网（BOM_main_power.csv 已同步 139/139；占位白名单：T1/L1/L2/L3 自绕）",
            "self_wind_designators": ["T1", "L1", "L2", "L3"],
            "self_wind_policy": "自绕磁件保留 EDA 占位符号，Value/属性标 BOM 规格并注明“占位/自绕”；final_lcsc = 自绕（外购磁材）；严禁按占位料号采购",
            "ec7_eda_changes": [
                {"designator": "TVS6", "change": "1SMA4752A（C49242706）→ SMAJ26A（C283898，DOWO，SMA，26V，400W，Vc 42.1V）；SMA 封装 SMA_L4.4-W2.6-LS5.0-RD 不变"},
                {"designator": "R10", "change": "新增：1.74kΩ ±1% 0805（C17395，UNI-ROYAL 0805W8F1741T5E）— 硬件 Vout OVP 分压上臂（OVP_REF）"},
                {"designator": "R11", "change": "新增：10kΩ ±1% 0805（C17414，UNI-ROYAL 0805W8F1002T5E）— 硬件 Vout OVP 分压下臂（与 10k 组同料，独立位号行）"},
                {"designator": "F2", "change": "料号不变 C49326266；位置回退至反馈点之后（VOUT→F2→VOUT_TERM），降额 25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A；固件 0.10Ω 补偿"},
                {"designator": "TVS1", "change": "C178227（Littelfuse SMBJ28A）已同步；不再引用 C356769"},
                {"designator": "C_DC1,C_DC2", "change": "C3775356（KEMET R60DN44705030J），Irms 列为下单前规格书截图核对项"},
            ],
            "not_in_eda": {"J1P,J2P": "DORABO DB2EK-5.08-2P-BK-S C430453（板外配套插头）", "F1-SOCKET": "C206887", "MAT1/HS/TPAD/ST/SC/SW/BASE1/W/TRM1/DUP": "结构/辅材（非 EDA）", "PCB1–PCB5": "150×100？→ 160×110mm 4 层板 5 片/套（ECO-007 E7-06）".replace("150×100？→ ", "")},
        },
        "items": items,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"LCSC_MAP_v1.6.json written: {len(items)} items -> {OUT}")
    from collections import Counter
    c = Counter(1 if i["final_lcsc"].startswith("C") else 0 for i in items)
    print("real lcsc:", c[1], "self-wind:", c[0])


if __name__ == "__main__":
    main()
