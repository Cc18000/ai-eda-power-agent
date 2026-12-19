#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_bom_v42.py — build hardware/bom/BOM_v4.2.csv (+ LCSC_MAP_v4.2.json + BOM_v4.2_summary.md)
for schematic v4.2 (ECO-018: in-stock LCSC swaps on the v4.1 circuit).

Base: hardware/bom/BOM_v4.1.csv (95 rows). Circuit topology / values / nets unchanged; only
prices/part numbers/brand notes change:
  D5,D6 / D1,D2,D_RCD  C142454 -> C15874    SS310 (MDD)              SMA
  R_RT                 C2103766 -> C23212   0603WAF6801T5E 6.8k 0603  UNI-ROYAL
  C31,C32,C33          C57112 -> C1589      CL10B103KB8NNNC 10nF 0603 SAMSUNG
  L4                   C84608 -> C167967    FNR5040S100MT 10uH 5x5    cjiang
  PS1                  C970829 -> C2992384  B2412S-2WR3 SIP-4         YLPTEC
  U7                   C2060768 -> C544529  INA240A2QPWRQ1 TSSOP-8    TI (pin remap, gain 50)
  L2                   C51484194 -> C53190548 PDMTAT3321-102MLG 1mH D=13mm THT  PROD Tech
  H1,H2 (BOM-only)     C53244563 -> C46595982 PM254V-11-20-H85        XFCN
  TRM1 (accessory)     C37354276 -> C125331  E0508                    HIWA
  T1                   C39327599 POE40Q-24ED — retained (stock 10, D-grade, flagged)
Cross-checks against the real export (hardware/eda/main_power_v42/Netlist_main_power.net):
  every one of 129 designators present exactly once, LCSC == Supplier Part, MPN prefix match;
  footprint of every changed EDA designator taken from the exported netlist.
Outputs: hardware/bom/BOM_v4.2.csv, hardware/bom/LCSC_MAP_v4.2.json, hardware/bom/BOM_v4.2_summary.md
"""
from __future__ import annotations
import csv, io, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOM = ROOT / "hardware" / "bom"
NETLIST = ROOT / "hardware" / "eda" / "main_power_v42" / "Netlist_main_power.net"
FIELDS = ['Designator', 'Qty', 'Category', 'Value_or_Spec', 'MPN', 'LCSC', 'Footprint', 'Function',
          'Rating_Derating_Notes', 'Order_Note', 'Source']
ECO = "ECO-018"
EXPECT_PARTS = 129


def parse_netlist(text):
    info = {}
    for block in re.findall(r"\[\r?\n(.*?)\r?\n\]", text, flags=re.S):
        lines = [ln.strip() for ln in block.splitlines()]
        if "DESIGNATOR" not in lines:
            continue
        d, i = {}, 0
        while i < len(lines):
            if lines[i] in ("DESIGNATOR", "FOOTPRINT", "PARTTYPE", "Value", "Name", "Manufacturer",
                            "Supplier Part", "Manufacturer Part") and i + 1 < len(lines):
                d[lines[i]] = lines[i + 1]
                i += 2
            else:
                i += 1
        info[d["DESIGNATOR"]] = d
    return info


# designator (BOM row key) -> field updates (Footprint is overwritten from the netlist below)
UPDATES = {
    "D5,D6": {
        "Value_or_Spec": "SS310（100V/3A 肖特基，SMA；MDD 辰达，ECO-018 替代元基）",
        "MPN": "SS310（MDD(辰达半导体)）",
        "LCSC": "C15874",
        "Rating_Derating_Notes": "100V/3A；SMA(DO-214AC)，Vf 850mV@3A，Ir 300µA@100V，IFSM 80A，−55~+125℃；反压 65V（1.54×）；D5 If≤0.45A（0.21W）、D6 If≤1A（0.36–0.59W）；尖峰大改 150V 级（SS315/ES3J）；与 D1/D2/D_RCD 同料 C15874（5 只/套）",
        "Order_Note": "立创 C15874（MDD 辰达）现货 31 万+；ECO-018 替代 C142454（元基，库存 0）；二供 C2848687（GOODWORK，29.8 万）/ C7420364（R+O，28 万）；禁 SS34（40V）",
        "Source": "EDA v1.4 C142454 + ECO-012 → ECO-018 C15874 + EDA v4.2",
    },
    "D1,D2,D_RCD": {
        "Value_or_Spec": "SS310（100V/3A 肖特基，SMA；MDD 辰达，ECO-018 替代元基；副边整流 D1/D2 并联 + RCD 钳位 D_RCD）",
        "MPN": "SS310（MDD(辰达半导体)）",
        "LCSC": "C15874",
        "Rating_Derating_Notes": "D_RCD：Vr≈VIN_PROT+V_RCD≈37V≪100V；D1/D2：Vr=26+21.2+0.5≈47.7V≪100V；Is_pk≈2.9A，Is_rms 总 ≈1.48A（每绕组/每只 ≈0.74A）<3A；与 D5/D6 同料 C15874（库名 SS310_C15874，Name=Manufacturer Part=SS310，pin2=A / pin1=K 与旧料一致）",
        "Order_Note": "立创 C15874（MDD 辰达）现货；D1/D2/D_RCD 3 只 + D5/D6 2 只 = 5 只/套；SMA 封装；ECO-018 替代 C142454（元基，库存 0）",
        "Source": "ECO-015 §3 + EDA v4.0 C142454 → ECO-018 C15874 + EDA v4.2",
    },
    "R_RT": {
        "MPN": "0603WAF6801T5E（UNI-ROYAL(厚声)）",
        "LCSC": "C23212",
        "Rating_Derating_Notes": "±1% 6.8kΩ 0603 100mW 75V ±100ppm −55~+155℃（原 ROHM 250mW 额定）；f≈1.72/(6.8k×1nF)=253kHz；实际功耗 ≈(5V)²/6.8k≈3.7mW，余量充足；紧靠 U2-4 放置",
        "Order_Note": "立创 C23212（UNI-ROYAL 厚声）Basic 现货 72 万；ECO-018 替代 C2103766（ROHM，库存 0）；二供 C114632（YAGEO RC0603FR-076K8L，118 万）",
        "Source": "ECO-015 §3 + EDA v4.0 C2103766 → ECO-018 C23212 + EDA v4.2",
    },
    "C31,C32,C33": {
        "Value_or_Spec": "10nF ±10% 50V X7R 0603（电压采样滤波 ×3，ECO-001 E7；ECO-012 0603 化；ECO-018 换 Samsung）",
        "MPN": "CL10B103KB8NNNC（SAMSUNG(三星)）",
        "LCSC": "C1589",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603；C1589 = 10nF ±10% 50V X7R 0603（Samsung 三星，ECO-018 替代 FH C57112）；RC 滤波时间常数不变（RS1–RS3 100Ω × 10nF）；原 0805 C83170 停用",
        "Order_Note": "立创 C1589（Samsung 三星）现货 93 万；ECO-018 替代 C57112（FH，库存 0）；二供 C100042（YAGEO CC0603KRX7R9BB103，513 万）",
        "Source": "ECO-001 E7 + ECO-012 §4 + ECO-018",
    },
    "L4": {
        "Value_or_Spec": "10µH ±20% 屏蔽功率电感（FNR5040S100MT，cjiang 长江微电，5×5mm 磁胶屏蔽；ECO-018 替代顺络 SWPA5040S100MT）",
        "MPN": "FNR5040S100MT（cjiang(长江微电)）",
        "LCSC": "C167967",
        "Rating_Derating_Notes": "ECO-005 E5-17 → ECO-018：10µH ±20%，Irms 2.35A，Isat 2.7A，DCR 83mΩ（原 SWPA5040S100MT：2.1A / 2.9A / 83mΩ）；5×5×4mm 磁胶屏蔽、闭合磁路；需求 10µH / ≤0.17A → 电流余量 >13×；损耗 ≈(0.2A)²×0.083Ω≈3mW",
        "Order_Note": "立创 C167967（cjiang）现货 3 万+；ECO-018 替代 C84608（Sunlord，已下架）；二供 C7427121（APV ANR5040T100M，5×5，25,070）；PCB 以新 EDA 封装 IND-SMD_L5.0-W5.0_FNR50XXS 为准（5×5 焊盘）",
        "Source": "ECO-005 E5-17 + sourcing_v1.4 S-02 + ECO-018 + EDA v4.2",
    },
    "PS1": {
        "Value_or_Spec": "B2412S-2WR3（YLPTEC 易川 24V→12V 隔离辅助电源，2W，SIP-4；ECO-018 替代金升阳）",
        "MPN": "B2412S-2WR3（YLPTEC(易川)）",
        "LCSC": "C2992384",
        "Rating_Derating_Notes": "输入 21.6–26.4V（直接由 VIN_PROT 供电，仅稳态保护，ECO-005 残余风险 R-05）；输出 12V/166mA/2W；隔离 1.5kVrms；负载率 ~43%；效率 89%（原 84%）；纹波 50mVp-p；开关频率 100kHz（原 260kHz，输出 10µF×2+10µF 滤波满足）；工作温度 −40~+85℃（原 Mornsun −40~+105℃；整机环温 ≤50–60℃、43% 负载，可接受但需降额说明）；SIP-4 脚位 1=Vin 2=GND 4=0V 6=+VO 与原件/封装一致（克隆件，首件必须核对脚位/极性）",
        "Order_Note": "立创 C2992384（YLPTEC 易川）现货 1,156；ECO-018 替代 C970829（金升阳，已下架）；二供 C7500924（EVISUN，699 只，−40~+105℃）；首批 2 只做纹波、温升、启动与短路保护实测",
        "Source": "EDA v1.4 C970829 → ECO-018 C2992384 + EDA v4.2",
    },
    "U7": {
        "Value_or_Spec": "INA240A2QPWRQ1（电流检测放大器，增益 50，TSSOP-8，车规 Q1；ECO-018 替代 SOIC-8 INA240A2DR）",
        "MPN": "INA240A2QPWRQ1（TI(德州仪器)）",
        "LCSC": "C544529",
        "Function": "输出电流采样放大（2=IN+←VOUT_F、3=IN−←VOUT，Kelvin 接 Rsh；8=OUT→I_SENSE；4=GND、5=VS←5V_SEC、6=REF2、7=REF1→GND；1=NC）",
        "Rating_Derating_Notes": "增益 50，0.05Ω→2.5V/A（不变，OCP 2.9V≈1.16A 与固件阈值不变）；共模 −4~80V（输出 ≤55V，1.45×）；供电 2.7–5.5V（5V_SEC）；带宽 400kHz；−40~+125℃；TSSOP-8 脚号按 TI 数据手册表 6-1 重排（2=IN+ 3=IN− 4=GND 5=VS 6=REF2 7=REF1 8=OUT 1=NC；原 SOIC-8：8=IN+ 1=IN− 2=GND 5=OUT 6=VS 3=REF2 7=REF1 4=NC）",
        "Order_Note": "立创 C544529（TI，TSSOP-8，增益 50，车规）现货 193；ECO-018 替代 C2060768（SOIC-8，库存 0）；二供 C129949（INA240A2PWR，TSSOP-8 同脚位，308 只）；封装 SOIC-8→TSSOP-8（PCB 需用新封装），建议补 5–10 只备件",
        "Source": "EDA v1.4 C2060768 → ECO-018 C544529 + EDA v4.2 + TI SBOS662 表 6-1",
    },
    "L2": {
        "Value_or_Spec": "1.0mH ±20% 5A DCR 80mΩ 插件电感 D=13mm（PROD Tech PDMTAT3321-102MLG；ECO-018 替代 XR 33mm 环形 C51484194）",
        "MPN": "PDMTAT3321-102MLG（PROD(谱罗德)）",
        "LCSC": "C53190548",
        "Function": "Boost 电感（Vbus→Q5 漏极，D5 续流；原 EE30 自绕与 XR 33mm 环形停用）",
        "Rating_Derating_Notes": "ECO-018：1.0mH ±20%，额定 5A，DCR 80mΩ，插件 D=13mm（2 脚）；Boost 14W 连续包络：平均 ≈0.78A、纹波 ≈0.29App@1mH、峰值 ≈0.92A → 额定余量 >5×；DCR 80mΩ（原 XR 未公开、估 130–150mΩ）→ 铜损 ≈49mW、压降 ≈62mV，对效率/占空比略有利；LCSC 未列 Isat → 到料前索取规格书并做 1A 偏置 L–I 与温升复测；感值 ±20%（0.8–1.2mH）需在环路边坡/容差中复核（ECO-018 §3 待验证）",
        "Order_Note": "立创 C53190548（PROD Tech）现货 440；ECO-018 替代 C51484194（库存 9）；封装 33mm 环形→D=13mm 插件，PCB 需按新封装重做布局；二供 C5273925（PDMTAT5728F-102MLG，D=55mm，库存 41，仅最后备选）",
        "Source": "ECO-012 §3 + docs/25 + ECO-018 §1（C 级：封装变更） + EDA v4.2 probe_v42_lib.json",
    },
    "H1,H2": {
        "Value_or_Spec": "PM254V-11-20-H85（1×20P 单排母座，2.54mm，直插，方孔，塑高 8.5mm，针长 3.2mm，3A，−40~+105℃；ECO-018 替代 XYECONN）",
        "MPN": "PM254V-11-20-H85（XFCN(兴飞)）",
        "LCSC": "C46595982",
        "Rating_Derating_Notes": "ECO-010 修正：两条 1×20P 单排母座（非 2×20P 双排）；ECO-018 现货替代 XFCN PM254V-11-20-H85：1×20P / 2.54mm / 直插 / 方孔 / 塑高 8.5mm / 针长 3.2mm / 3A / 黄铜 / −40~+105℃ 逐项与原件一致；H1/H2 行距 15.24mm（0.6in）不变；结构件不上板、不进 EDA 网表",
        "Order_Note": "立创 C46595982（XFCN 兴飞）现货 2,095，$0.2321@1+；ECO-018 替代 C53244563（XYECONN，库存 0）；二供 C2905423（kinghelm KH-2.54FH-1X20P-H8.5，库存 6,760，针长 3.0mm，−0.2mm）；**不可用 2×20 双排排母**；到料核对针长 3.2mm/塑高 8.5mm/方孔",
        "Source": "ECO-010 + ECO-018 + 2026-12-20 02:24 stock_recovery_v41",
    },
    "TRM1": {
        "Value_or_Spec": "HIWA E0508 管形预绝缘冷压端子（0.5mm²，铜管 8mm，总长 14mm，红色护套；ECO-018 替代 UPUN）",
        "MPN": "E0508（HIWA）",
        "LCSC": "C125331",
        "Rating_Derating_Notes": "适配 0.5mm²（22AWG）；铜管 8mm / 总长 14mm；纯铜；红色护套（原 UPUN 白色，不影响压接与螺钉压线框）；线材附件：不上板、无 EDA 封装/网表位号",
        "Order_Note": "立创 C125331（HIWA）现货 1,589，MOQ 1，$0.0181 → 买 20–50 只即可（约 $0.4–0.9）；ECO-018 替代 C37354276（UPUN，下架/无记录）；批量备选 C22387874（Toponelec，12,000 只，MOQ 50）",
        "Source": "EDA v1.4 + ECO-012 + ECO-018",
    },
    "T1": {
        "Order_Note": "立创 C39327599 库存 10 只（2026-12-20 02:24 复核仍为 10，MOQ 1，1+ $7.104）→ 仅 10 板，踩 ≥10 板最低线、不满足充足库存（D 级）；建议立即锁单 10 只并向立创确认补货/整盘（1000 只）货期；EDA 系统库无符号/封装 → 工程库自定义器件 POE40Q-24ED（tools/eda/main_power/poe40q/，每次会话先 _gen_create.js）；POE51Q-24ED（C5340768）库存 0；POE36PR-12ED（C39773733，25 只）非直替需重设计；不可用 25µH 漏感旧模型核算",
        "Source": "ECO-015 §2/§4 + Coilcraft Document 1468 + 立创商品页（2026-12-19 22:10–22:25；2026-12-20 02:24 复核） + ECO-018（保留，D 级）",
    },
}

# stock snapshot observed 2026-12-20 02:24:28–02:25:05 (docs/research/stock_recovery_v41.md); STOCK_v4.2.md is the fresh re-check
STOCK = {
    "C15874": ("313,940", "SS310 (MDD 辰达, SMA 100V/3A)", "MOQ 20, $0.0369@1+"),
    "C23212": ("722,100", "0603WAF6801T5E (UNI-ROYAL, 6.8k 0603 1%)", "MOQ 100, $0.0016@1+"),
    "C1589": ("930,650", "CL10B103KB8NNNC (SAMSUNG, 10nF 50V X7R 0603)", "MOQ 50, $0.0067@1+"),
    "C167967": ("31,290", "FNR5040S100MT (cjiang, 10µH 5×5)", "MOQ 10, $0.0933@1+"),
    "C2992384": ("1,156", "B2412S-2WR3 (YLPTEC, SIP-4 2W)", "MOQ 1, $2.3084@1+"),
    "C544529": ("193", "INA240A2QPWRQ1 (TI, TSSOP-8 gain 50)", "MOQ 1, $4.4592@1+"),
    "C53190548": ("440", "PDMTAT3321-102MLG (PROD Tech, 1mH D=13mm)", "MOQ 1, $2.3117@1+"),
    "C46595982": ("2,095", "PM254V-11-20-H85 (XFCN, 1×20P 2.54mm)", "MOQ 5, $0.2321@1+"),
    "C125331": ("1,589", "E0508 (HIWA, 0.5mm² ferrule)", "MOQ 1, $0.0181@1+"),
    "C39327599": ("10", "POE40Q-24ED (Coilcraft, T1; retained)", "MOQ 1, $7.1043@1+"),
}
FALLBACKS = {
    "C15874": "C2848687 GOODWORK (298,720) / C7420364 R+O (280,300)",
    "C23212": "C114632 YAGEO RC0603FR-076K8L (1,180,000)",
    "C1589": "C100042 YAGEO CC0603KRX7R9BB103 (5,128,900)",
    "C167967": "C7427121 APV ANR5040T100M (25,070)",
    "C2992384": "C7500924 EVISUN (699)",
    "C544529": "C129949 TI INA240A2PWR (308, same TSSOP-8 pinout)",
    "C53190548": "C5273925 PDMTAT5728F-102MLG (41, D=55mm, last resort)",
    "C46595982": "C2905423 kinghelm (6,760, pin 3.0mm)",
    "C125331": "C22387874 Toponelec (12,000, MOQ 50)",
    "C39327599": "none — POE36PR-12ED C39773733 (25) is NOT a drop-in (redesign); retain + lock 10 pcs",
}


def main():
    nl = parse_netlist(NETLIST.read_text(encoding="utf-8", errors="replace"))
    nl_des = set(nl)
    assert len(nl_des) == EXPECT_PARTS, len(nl_des)

    base = list(csv.DictReader(open(BOM / "BOM_v4.1.csv", encoding="utf-8-sig", newline="")))
    rows = [dict(r) for r in base]
    by = {r["Designator"]: r for r in rows}
    for des, upd in UPDATES.items():
        assert des in by, des
        by[des].update(upd)

    # footprint of changed EDA designators = exported netlist FOOTPRINT
    changed_eda = ["D5", "D6", "D1", "D2", "D_RCD", "R_RT", "C31", "C32", "C33", "L4", "PS1", "U7", "L2"]
    for des in changed_eda:
        assert des in nl, des
        hit = next(r for r in rows if des in [x.strip() for x in r["Designator"].split(",")])
        fp = nl[des]["FOOTPRINT"].strip()
        hit["Footprint"] = fp
        assert nl[des]["Supplier Part"].strip() == hit["LCSC"].strip(), (des, nl[des]["Supplier Part"], hit["LCSC"])

    # ---- integrity checks vs real netlist ----
    des_rows = {}
    for r in rows:
        if r["Designator"] == "F1-FUSE":
            continue
        if not re.match(r"^C\d+$", r["LCSC"]):
            continue
        for d in [x.strip() for x in r["Designator"].split(",") if x.strip()]:
            des_rows.setdefault(d, []).append(r)
    problems = []
    for d in sorted(nl_des):
        if d not in des_rows:
            problems.append(f"missing in BOM: {d}"); continue
        if len(des_rows[d]) != 1:
            problems.append(f"duplicate BOM rows for {d}: {len(des_rows[d])}")
        r = des_rows[d][0]
        if nl[d].get("Supplier Part", "").strip() != r["LCSC"].strip():
            problems.append(f"LCSC mismatch {d}: netlist {nl[d].get('Supplier Part')} vs BOM {r['LCSC']}")
        a = (nl[d].get("Manufacturer Part") or "").strip().upper()
        b = r["MPN"].strip().upper().split("（")[0].split("(")[0].strip()
        if not (a == b or b.startswith(a) or a.startswith(b)):
            problems.append(f"MPN mismatch {d}: netlist {a} vs BOM {b}")
    nl41 = parse_netlist((ROOT / "hardware" / "eda" / "main_power_v41" / "Netlist_main_power.net").read_text(encoding="utf-8", errors="replace"))
    kit_des = set()
    for r in base:
        if r["Designator"] == "F1-FUSE" or not re.match(r"^C\d+$", r["LCSC"]):
            continue
        for d in [x.strip() for x in r["Designator"].split(",") if x.strip()]:
            if d not in nl41:
                kit_des.add(d)
    extra = sorted(d for d in des_rows if d not in nl_des and d not in kit_des)
    if extra:
        problems.append(f"BOM designators not in netlist: {extra}")
    assert len(kit_des) == 47, len(kit_des)  # v2.0 kit/structural refs not on the PCB (DUP1-10, H1/H2, J1P/J2P, SC1-12, ST1-8, SW1-12, TRM1)
    assert not problems, problems
    # old ids must be gone
    old_ids = {"C142454", "C2103766", "C57112", "C84608", "C970829", "C2060768", "C51484194", "C53244563", "C37354276"}
    left = sorted({r["LCSC"].strip() for r in rows} & old_ids)
    assert not left, left

    with io.open(BOM / "BOM_v4.2.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    # ---- LCSC_MAP_v4.2.json ----
    items = []
    for d in sorted(nl_des):
        r = des_rows[d][0]
        items.append({"designator": d, "final_lcsc": r["LCSC"], "mpn": r["MPN"], "value": r["Value_or_Spec"],
                      "category": r["Category"], "footprint_bom": r["Footprint"],
                      "eda_footprint": nl[d].get("FOOTPRINT", ""), "eda_parttype": nl[d].get("PARTTYPE", ""),
                      "supplier_part": nl[d].get("Supplier Part", ""), "bom_row": r["Designator"]})
    f1_fuse = next(r for r in rows if r["Designator"] == "F1-FUSE")
    mapdoc = {
        "meta": {
            "version": "v4.2", "eco": "ECO-018", "date": "2026-12-20",
            "purpose": "129 个 EDA PCB 位号 → BOM v4.2 采购身份（电路/取值/网络同 v4.1；13 个位号按 ECO-018 换立创现货料号；T1=工程库自定义器件 POE40Q-24ED C39327599；其余立创库可解析）",
            "source": "BOM_v4.1.csv（95 行）按 ECO-018 更新 11 个 BOM 行（D5,D6 / D1,D2,D_RCD / R_RT / C31,C32,C33 / L4 / PS1 / U7 / L2 / H1,H2 / TRM1 / T1 备注）；对 hardware/eda/main_power_v42/Netlist_main_power.net（真实导出）逐位号核对",
            "count": len(items), "eda_components": len(nl_des),
            "eco018_swaps_eda": {"D1": "C15874", "D2": "C15874", "D5": "C15874", "D6": "C15874", "D_RCD": "C15874",
                                 "R_RT": "C23212", "C31": "C1589", "C32": "C1589", "C33": "C1589",
                                 "L2": "C53190548", "L4": "C167967", "PS1": "C2992384", "U7": "C544529"},
            "eco018_swaps_bom_only": {"H1": "C46595982", "H2": "C46595982", "TRM1": "C125331"},
            "pin_remap_v42": {"U7": {"old_SOIC8_C2060768": {"1": "IN-=VOUT", "2": "GND", "4": "NC", "5": "OUT=I_SENSE", "6": "VS=5V_SEC", "8": "IN+=VOUT_F"},
                                     "new_TSSOP8_C544529": {"2": "IN+=VOUT_F", "3": "IN-=VOUT", "4": "GND", "5": "VS=5V_SEC", "6": "REF2=GND", "7": "REF1=GND", "8": "OUT=I_SENSE", "1": "NC"}}},
            "fuse_holder": {"designator": "F1", "lcsc": "C206887", "mpn": "64600001003"},
            "fuse_accessory": {"designator": "F1-FUSE", "lcsc": f1_fuse["LCSC"], "mpn": "0218002.MXP", "note": "not a PCB designator"},
            "custom_library_parts": [{"designator": "T1", "name": "POE40Q-24ED", "lcsc": "C39327599", "script": "tools/eda/main_power/poe40q/_gen_create.js"}],
            "stock_snapshot_2026-12-20_0224": {k: {"in_stock": v[0], "part": v[1], "note": v[2], "fallback": FALLBACKS[k]} for k, v in STOCK.items()},
            "eda_sync": "原理图 v4.2 已生成并导出（verify_main_v42.py: 129/129 LCSC+MPN crosscheck）",
        },
        "items": items,
    }
    (BOM / "LCSC_MAP_v4.2.json").write_text(json.dumps(mapdoc, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- summary ----
    eda_set = {it["designator"] for it in items}
    lc_rows = [r for r in rows if re.match(r"^C\d+$", r["LCSC"])]
    eda_rows = [r for r in lc_rows if r["Designator"] != "F1-FUSE" and eda_set & set(x.strip() for x in r["Designator"].split(","))]
    kit_rows = [r for r in lc_rows if r["Designator"] != "F1-FUSE" and not (eda_set & set(x.strip() for x in r["Designator"].split(",")))]
    nonlc_rows = [r for r in rows if not re.match(r"^C\d+$", r["LCSC"])]
    qty_pcb = sum(int(r["Qty"]) for r in eda_rows)
    qty_kit = sum(int(r["Qty"]) for r in kit_rows)
    L = []
    L.append("# BOM v4.2 摘要（ECO-018 立创现货料号替换 · 电路/取值/网络同 v4.1）\n")
    L.append(f"- 文件：`hardware/bom/BOM_v4.2.csv`（{len(rows)} 行，与 v4.1 行数相同）：EDA 位号 **129** 个 / {qty_pcb} 件（含自备 U1 1 件，不采购；PCB 采购件 {qty_pcb - 1} 件）+ 沿用 v2.0 的接口/结构/线材配件 {len(kit_rows)} 行 / {qty_kit} 件 + 配件行 `F1-FUSE`（C142702，Qty 1，不上板）+ 非 LCSC 行 {len(nonlc_rows)} 行（亚克力底板/外壳/线材/PCB/DNP 预留等，不计入 129 位号）")
    L.append("- 生成：`tools/bom/gen_bom_v42.py`（读 BOM_v4.1.csv + ECO-018 变更表，逐位号对 `hardware/eda/main_power_v42/Netlist_main_power.net` 实产网表核对 LCSC/MPN/位号/封装 → 129/129 PASS）")
    L.append("- 映射：`hardware/bom/LCSC_MAP_v4.2.json`（129 位号 → final_lcsc/mpn/value/footprint，含 U7 脚号重映射表）")
    L.append("- 库存复核：`hardware/bom/STOCK_v4.2.md` / `stock_v42.json`（当前时点全 75 个唯一 LCSC 料号查询）；来源分析：`docs/research/stock_recovery_v41.md`\n")
    L.append("## 相对 v4.1 的变化（仅料号/品牌/封装，13 个 EDA 位号 + 2 个 BOM-only 项；无原理图拓扑/取值/网络变化）\n")
    L.append("| 位号 | 原 LCSC / 型号 | 新 LCSC / 型号 | 规格/封装变化 | 库存快照 02:24 | 二供 |")
    L.append("|---|---|---|---|---:|---|")
    SW = [
        ("D1,D2,D5,D6,D_RCD（×5；BOM 两行 D5,D6 与 D1,D2,D_RCD）", "C142454 SS310（元基）", "**C15874** SS310（MDD 辰达）", "A：同规格同封装 SMA 100V/3A；新 EDA 封装 SMA_L4.3-W2.6-LS5.2-RD；pin2=A / pin1=K 与旧料一致", "313,940", "C2848687 GOODWORK（298,720）"),
        ("R_RT", "C2103766 ESR03EZPF6801（ROHM，250mW）", "**C23212** 0603WAF6801T5E（UNI-ROYAL，100mW）", "A：6.8kΩ ±1% 0603；功耗 ≈3.7mW ≪100mW", "722,100", "C114632 YAGEO（1,180,000）"),
        ("C31,C32,C33（×3）", "C57112 0603B103K500NT（FH）", "**C1589** CL10B103KB8NNNC（Samsung）", "A：10nF ±10% 50V X7R 0603", "930,650", "C100042 YAGEO（5,128,900）"),
        ("L4", "C84608 SWPA5040S100MT（Sunlord，已下架）", "**C167967** FNR5040S100MT（cjiang）", "B：10µH ±20% 2.35A/Isat 2.7A/83mΩ 5×5 屏蔽；新 EDA 封装 IND-SMD_L5.0-W5.0_FNR50XXS", "31,290", "C7427121 APV（25,070）"),
        ("PS1", "C970829 B2412S-2WR3（金升阳，已下架）", "**C2992384** B2412S-2WR3（YLPTEC）", "B：同型号 SIP-4 克隆，脚位 1=Vin 2=GND 4=0V 6=+VO 一致；封装 PWRM-TH_YLPTEC_BXXXXS-2WR3；−40~+85℃", "1,156", "C7500924 EVISUN（699）"),
        ("U7", "C2060768 INA240A2DR（TI，SOIC-8，增益 50，库存 0）", "**C544529** INA240A2QPWRQ1（TI，TSSOP-8，增益 50，车规）", "C：封装 SOIC-8→TSSOP-8（TSSOP-8_L4.4-W3.0-P0.65-LS6.4-BL）+ 脚号按 TI 表 6-1 重排；增益/2.5V/A/OCP 1.16A/固件不变", "193", "C129949 INA240A2PWR（308）"),
        ("L2", "C51484194 XR106125T102MV1L（XR 33mm 环形，库存 9）", "**C53190548** PDMTAT3321-102MLG（PROD Tech，1mH ±20% 5A 80mΩ D=13mm）", "C：外形 33mm 环形→D=13mm 插件（EDA 封装名 IND-TH_L33.0-W21.0-P15.3-D1.0；LCSC 供应商封装 插件,D=13mm）→ PCB 需重做封装/布局；Isat 待规格书确认", "440", "C5273925（D=55mm，41，仅最后备选）"),
        ("H1,H2（结构件，不上板）", "C53244563 PM2.54-1-20P-Z（XYECONN，库存 0）", "**C46595982** PM254V-11-20-H85（XFCN）", "B：1×20P 2.54mm 直插母座，方孔，塑高 8.5mm，针长 3.2mm，3A；仅 BOM 结构件（EDA 库器件无符号，不放置）", "2,095", "C2905423 kinghelm（6,760，针长 3.0mm）"),
        ("TRM1（线材附件，不上板）", "C37354276 UPUN E0508（已下架）", "**C125331** HIWA E0508", "A：0.5mm² 管形预绝缘端子；MOQ 1", "1,589", "C22387874 Toponelec（12,000）"),
        ("T1（保留）", "C39327599 POE40Q-24ED（Coilcraft）", "**不变** C39327599", "D：无充足现货替代；库存 10 只 = 10 板（最低线）→ 需立即锁单并跟催补货", "10", "无直替（POE36PR-12ED 需重设计）"),
    ]
    for r in SW:
        L.append("| " + " | ".join(r) + " |")
    L.append("\n- 其余 65 个 LCSC 料号不变（v4.1 基线：全部覆盖 ≥20 板，其中 63 个 ≥66 板）。")
    L.append("- 已从 BOM 清除的旧料号：C142454、C2103766、C57112、C84608、C970829、C2060768、C51484194、C53244563、C37354276。")
    L.append("\n## 新料 LCSC 编号与库存快照（2026-12-20 02:24:28–02:25:05，LCSC product/detail；下单前须再核）\n")
    L.append("| 位号 | LCSC | MPN / 规格 | 库存（02:24 快照） | MOQ / 1+ USD | 二供（库存） |\n|---|---|---|---:|---|---|")
    REF = [("D1,D2,D5,D6,D_RCD", "C15874", "SS310 · SMA 100V/3A"), ("R_RT", "C23212", "0603WAF6801T5E · 6.8k 0603 1%"),
           ("C31,C32,C33", "C1589", "CL10B103KB8NNNC · 10nF 50V X7R 0603"), ("L4", "C167967", "FNR5040S100MT · 10µH 5×5 2.35A"),
           ("PS1", "C2992384", "B2412S-2WR3 · SIP-4 2W 隔离"), ("U7", "C544529", "INA240A2QPWRQ1 · TSSOP-8 增益 50"),
           ("L2", "C53190548", "PDMTAT3321-102MLG · 1mH 5A 80mΩ D=13mm 插件"), ("H1,H2", "C46595982", "PM254V-11-20-H85 · 1×20P 2.54mm"),
           ("TRM1", "C125331", "E0508 · 0.5mm² 冷压端子"), ("T1（保留）", "C39327599", "POE40Q-24ED · Coilcraft 反激变压器")]
    for des, lc, part in REF:
        st = STOCK[lc]
        L.append(f"| {des} | {lc} | {part} | **{st[0]}** | {st[2]} | {FALLBACKS[lc]} |")
    L.append("\n## 注意 / 风险（如实）\n")
    L.append("- **T1（C39327599）立创库存 10 只**（2026-12-20 02:24 复核仍为 10；见 `STOCK_v4.2.md`）——仅 10 板，踩 ≥10 板最低线，不满足“充足库存”。建议立即锁单 10 只并跟催补货；>10 板唯一在库路线 POE36PR-12ED（25 只）非直替，需重设计。")
    L.append("- **U7 换 TSSOP-8（C544529，现货 193）**：封装与脚号已按 TI 数据手册表 6-1 在原理图重排（2=IN+ 3=IN− 4=GND 5=VS 6=REF2 7=REF1 8=OUT 1=NC），增益 50/2.5V/A/OCP 1.16A 不变；库存仅 193 只（非海量），建议补 5–10 只备件；二供 C129949（308 只）。")
    L.append("- **L2 换 C53190548（1mH ±20%，5A，D=13mm 插件，现货 440）**：封装由 33mm 环形变为 D=13mm，PCB 需重做；LCSC 未列 Isat，到料前索取规格书并做 1A 偏置 L–I/温升复测；感值 ±20%（0.8–1.2mH）需在环路边坡/容差中复核（ECO-018 §3 待验证）。")
    L.append("- **PS1 换 YLPTEC 克隆件（C2992384，现货 1,156）**：工作温度 −40~+85℃（原 −40~+105℃），整机环温 ≤50–60℃、43% 负载可接受但需降额说明；首件必须核对脚位/极性、纹波、温升与短路保护；二供 C7500924（EVISUN，−40~+105℃，699 只）。")
    L.append("- **L4 换 cjiang FNR5040S100MT（C167967，现货 31,290）**：Irms 2.35A/Isat 2.7A/DCR 83mΩ，与原 SWPA5040S100MT（2.1A/2.9A/83mΩ）几乎相同；PCB 用新 EDA 封装 5×5。")
    L.append("- **H1/H2 换 XFCN PM254V-11-20-H85（C46595982，现货 2,095）**：仅 BOM 结构件（EDA 库器件“未绑定符号”，不能放置，也不需放置）；二供 C2905423（kinghelm，6,760，针长 3.0mm，−0.2mm）。")
    L.append("- **其它观察项（未破 10 板线，v4.1 起已在 STOCK 表）**：L3 C52128410 库存 20（20 板）、DUP 杜邦线 C47344445 库存 370（37 板）——低于 ≥50 板目标，建议提前锁单。")
    L.append("- 库存/价格为 2026-12-20 02:24–02:25 快照与实时复核（`STOCK_v4.2.md`）；未下单。本表为采购/选型口径。\n")
    (BOM / "BOM_v4.2_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"BOM_v4.2 rows={len(rows)} lcsc_rows={len(lc_rows)} eda_rows={len(eda_rows)} eda_qty={qty_pcb} kit_rows={len(kit_rows)} kit_qty={qty_kit} nonlc={len(nonlc_rows)}")
    print("checks: 129/129 netlist designators mapped, LCSC and MPN match; old ids removed")


if __name__ == "__main__":
    main()
