#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_bom_v41.py — build hardware/bom/BOM_v4.1.csv (+ LCSC_MAP_v4.1.json + BOM_v4.1_summary.md)
for schematic v4.1 (ECO-016 + ECO-017).

Base: hardware/bom/BOM_v4.0.csv (90 rows, 124 EDA designators + F1-FUSE accessory + legacy v2.0 kit rows).
Changes (ECO-016 / ECO-017 / v4.1, +5 PCB designators -> 129):
  - C1 row becomes "C1,C_RECP" Qty 2 (C46550472 470µF/35V solid, π filter REC_P->GND; ECO-016 P1);
  - remove the v4.0 "C_COMP,C_TL" 10nF C57112 row (both caps replaced);
  - add C_TL 100nF C14663, C_HF 4.7nF C53987, C_COMP 4.7µF/16V C19666, R_COMP 1k C21190,
    R_TL 47k C25819, R_BIAS 3.3k 0805 C26010;
  - refresh U2 / U3 / U4 / R_LED text for the new compensation network + R_BIAS.
Cross-checks against the real export (hardware/eda/main_power_v41/Netlist_main_power.net):
  every one of 129 designators present exactly once, LCSC == Supplier Part, MPN prefix match;
  F1-FUSE accessory (C142702) retained; U1 self-provided row retained.
Outputs: hardware/bom/BOM_v4.1.csv, hardware/bom/LCSC_MAP_v4.1.json, hardware/bom/BOM_v4.1_summary.md
"""
from __future__ import annotations
import csv, io, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOM = ROOT / "hardware" / "bom"
NETLIST = ROOT / "hardware" / "eda" / "main_power_v41" / "Netlist_main_power.net"
FIELDS = ['Designator', 'Qty', 'Category', 'Value_or_Spec', 'MPN', 'LCSC', 'Footprint', 'Function',
          'Rating_Derating_Notes', 'Order_Note', 'Source']
ECO = "ECO-016 + ECO-017"
EXPECT_PARTS = 129

# LCSC stock snapshot observed on 2026-12-20 02:05-02:10 (LCSC product pages, WebFetch)
STOCK = {
    "C25819": ("251,800", "0603WAF4702T5E (UNI-ROYAL 47kΩ 0603 1%, Basic)", "MOQ 100"),
    "C53987": ("230,700", "0603B472K500NT (FH 4.7nF 50V X7R 0603, Basic)", "MOQ 50"),
    "C19666": ("234,040", "CL10A475KO8NNNC (SAMSUNG 4.7µF 16V X5R 0603, Basic)", "MOQ 10"),
    "C26010": ("504,200", "0805W8F3301T5E (UNI-ROYAL 3.3kΩ 0805 1%, Basic)", "MOQ 100"),
    "C39327599": ("10", "POE40Q-24ED (Coilcraft, T1; 1+ $7.104)", "MOQ 1"),
    "C46550472": ("47,607", "MA35V470M10X13 (JIERR 470µF 35V solid; C1 + C_RECP = 2 pcs)", "MOQ 1"),
    "C14663": ("in stock", "CC0603KRX7R9BB104 (YAGEO 100nF 0603, Basic; reused v4.0 part)", "not re-probed"),
    "C21190": ("in stock", "0603WAF1001T5E (UNI-ROYAL 1k 0603, Basic; reused v4.0 part)", "not re-probed"),
}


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


def row(des, qty, cat, val, mpn, lcsc, fp, fn, rating, order, src):
    return {"Designator": des, "Qty": str(qty), "Category": cat, "Value_or_Spec": val, "MPN": mpn,
            "LCSC": lcsc, "Footprint": fp, "Function": fn, "Rating_Derating_Notes": rating,
            "Order_Note": order, "Source": src}


def main():
    nl = parse_netlist(NETLIST.read_text(encoding="utf-8", errors="replace"))
    nl_des = set(nl)
    assert len(nl_des) == EXPECT_PARTS, len(nl_des)
    fp = lambda des: nl[des]["FOOTPRINT"]

    v40 = list(csv.DictReader(open(BOM / "BOM_v4.0.csv", encoding="utf-8-sig", newline="")))
    by = lambda des: next(r for r in v40 if r["Designator"] == des)

    # ---- updates to existing rows ----
    by("C1").update({
        "Designator": "C1,C_RECP",
        "Qty": "2",
        "Value_or_Spec": "470µF/35V 固态聚合物电容（低 ESR 高频低阻，105℃，EDA 占位 10×10 → 实料 Ø10×13；C_RECP 与 C1 同料）",
        "Function": "C1 = Vbus 主电容（VBUS↔GND）；C_RECP = π 滤波输入电容（REC_P→GND，接 D1/D2 阴极，与 L1 220µH + C1 470µF 构成 π 滤波，ECO-016 P1）",
        "Rating_Derating_Notes": "ECO-005 E5-14/E5-20：470µF/35V；纹波 3.8A@100kHz；ESR 16mΩ@100kHz；2000h@105℃；−55~+105℃；ECO-016 P1：原 REC_P 无电容致关断副边电流无去路（Vbus 0.8V、Vds 159V、P_RCD 6.05W），加 C_RECP 后 Vbus 21.14–21.23V（≤0.3%）、Vds≤60.1V、P_RCD 0.44–0.85W；两处 35V 耐压对 21.2V 母线 ≥1.65×",
        "Order_Note": "首选 C46550472（供货充足）；C1 + C_RECP 共 2 只；EVT 测纹波/温升（ΔT≤10℃）",
        "Source": "ECO-005 E5-14/E5-20 + sourcing_v1.4 S-18 + ECO-012 + ECO-016 §1 P1",
    })
    by("U2").update({
        "Function": "反激电流模式 PWM 控制器：1=COMP←UC_COMP（U4-4 光耦拉低；R_COMP 1k 串 C_COMP 4.7µF 到 PGND，即 UC_COMP→COMP_MID→PGND），2=VFB→PGND，3=Isense←CS_PIN（R_CSF/C_CS），4=RT/CT←R_RT/C_CT，5=GND→PGND，6=OUT→DRV_FLY→R_G→Q1-G，7=VCC→12V_PRI，8=VREF→UC_VREF",
        "Rating_Derating_Notes": "VCC=12V_PRI（>8.4V UVLO 启动，由 U9 78M12 供电）；f≈1.72/(RT·CT)=1.72/(6.8k×1nF)=253kHz；逐周期限流 1.0V/R_CS(0.30Ω)=3.33A；D<0.5 全输入范围（22–26V）无需斜率补偿；COMP 补偿改为 R_COMP 1k + C_COMP 4.7µF（ECO-016 P2，替代 10nF），C_COMP 兼作自然软启（1mA 对 4.7µF 充电 0.213V/ms，t90 19.0–31.4ms）；SOP-8 封装；初级侧参考 PGND",
        "Source": "ECO-015 §3 + ECO-016 P2 + ECO-017 §5.1 + EDA v4.1 C75526",
    })
    by("U3").update({
        "Function": "Vbus 电压反馈：1=CATHODE→OPTO_K（U4-2 / R_TL / C_HF / R_BIAS），2=REF→FB_REF（R_FBU/R_FBL 分压 / C_TL / C_HF），3=ANODE→GND；Vbus=2.495×(1+16.5k/2.2k)=21.21V",
        "Rating_Derating_Notes": "阴极电流 Ik：R_BIAS 3.3k（VBUS→OPTO_K）提供 1.07–2.32mA、最小 1.03mA（≥1mA，CTR 150–350%，22V/Lm_min 角落）；无 R_BIAS 时 Ik=LED≈0.4mA 不足；Vk≈17.5–18.5V（<36V 最大）；Vref 2.495V；补偿 R_TL 47k+C_TL 100nF 串（OPTO_K→TL_MID→FB_REF）+ C_HF 4.7nF（OPTO_K–FB_REF，ECO-016 P2）；光耦 CTR 150–350% 仿真稳定，EVT 需实测整定",
        "Order_Note": "立创 C23892（TI）现货；SOT-23-3 与 EDA 符号 1=CATHODE/2=REF/3=ANODE 对应；外围新增 R_TL/C_TL/C_HF/R_BIAS 见同行",
        "Source": "ECO-015 §3 + ECO-016 P2 + ECO-017 §5.2 + EDA v4.1 C23892",
    })
    by("U4").update({
        "Function": "反馈隔离：1=AN←R_LED 4.7k←VBUS（OPTO_A），2=CAT→OPTO_K（U3-1 / R_TL / C_HF / R_BIAS），3=EMI→PGND（初级保护地），4=COL→UC_COMP（U2-1 COMP，初级侧）",
        "Rating_Derating_Notes": "CTR 200–400%（C 档，仿真覆盖 150–350%）；R_LED 4.7k 保留，R_BIAS 3.3k 分流后 I_LED≈0.2–0.7mA（TL431 Ik≥1.03mA 由 R_BIAS 保证）；Vceo 80V；隔离 5kVrms（SOP-4）；跨隔离带器件，PCB 需保证初级/次级爬电距离",
        "Order_Note": "立创 C7472816（MSKSEMI 美森科）；同型 PC817C；v4.0 沿用，v4.1 仅改外围补偿/偏置",
        "Source": "ECO-015 §3 + ECO-016 P2 + ECO-017 §5.2 + EDA v4.1 C7472816",
    })
    by("R_LED").update({
        "Function": "光耦 U4-1(AN) 限流电阻（VBUS→OPTO_A）；R_BIAS 3.3k（VBUS→OPTO_K）分流后 I_LED≈0.2–0.7mA（TL431 线性区 Vk≈17.5–18.5V）",
        "Rating_Derating_Notes": "0603 100mW；R_BIAS 分流后功耗 ≤(0.7mA)²×4.7k≈2.3mW（余量充足）；ECO-016 关键反例：R_LED=2.2k 出现 0.26Vpp 极限环 → 4.7k 保留、不可改小",
        "Order_Note": "立创 C23162（UNI-ROYAL 厚声）Basic 现货；v4.0 沿用",
        "Source": "ECO-015 §3 + ECO-016 §1 P2 + EDA v4.1 C23162",
    })
    # T1 stock re-checked 2026-12-20 (still 10 pcs)
    t1 = by("T1")
    t1["Order_Note"] = t1["Order_Note"].replace("2026-12-19 22:10–22:25", "2026-12-19 22:10–22:25，2026-12-20 02:05 复核仍为 10 只")

    # ---- new v4.1 rows ----
    NEW = [
        # caps: in place of the removed "C_COMP,C_TL" row (after C_A2,C_VCC2)
        ("C_A2,C_VCC2", row("C_TL", 1, "电容", "100nF ±10% 50V X7R 0603（TL431 补偿串联电容，与 R_TL 47k 串联）",
                            "CC0603KRX7R9BB104（YAGEO(国巨)）", "C14663", fp("C_TL"),
                            "TL431 补偿串联电容（TL_MID→FB_REF，与 R_TL 47k 组成零极点；ECO-016 P2 取代 v4.0 直接跨 K–REF 的 10nF）",
                            "50V 0603 X7R；与 C_VREF/C_VCC 等 100nF 同料 C14663；紧靠 U3-2 放置；原 C_TL 10nF（C57112）撤销",
                            "立创 C14663（YAGEO 国巨）Basic 现货；v4.1 换料（原 C57112）",
                            f"{ECO} §5.6 + EDA v4.1 C14663")),
        ("C_A2,C_VCC2", row("C_HF", 1, "电容", "4.7nF ±10% 50V X7R 0603（跨 OPTO_K–FB_REF 高频极点）",
                     "0603B472K500NT（FH(风华)）", "C53987", fp("C_HF"),
                     "TL431 补偿高频极点电容（OPTO_K–FB_REF，直接跨接阴极-REF，与 R_TL+C_TL 串臂并联）",
                     "50V 0603 X7R；ECO-016 开关级扫参选定 4.7nF（与 R_TL 47k + C_TL 100nF 组合）；同规格 CL10B472KB8NNNC C1621（SAMSUNG，Extended）可作备选，本版未用",
                     "立创 C53987（FH 风华）Basic 现货；ECO-016 P2 新增",
                     f"{ECO} §5.6 + EDA v4.1 C53987")),
        ("C_A2,C_VCC2", row("C_COMP", 1, "电容", "4.7µF ±10% 16V X5R 0603（U2 COMP 补偿电容，替代原 10nF）",
                     "CL10A475KO8NNNC（SAMSUNG(三星)）", "C19666", fp("C_COMP"),
                     "UC3843 COMP 补偿电容（COMP_MID→PGND，与 R_COMP 1k 串联；兼作自然软启电容）",
                     "16V 0603 X5R；COMP 稳态 1.95–4.29V（不顶轨）；1mA 源对 4.7µF 充电 0.213V/ms → t90 19.0–31.4ms；替代原 10nF（C57112）；ECO-016 关键反例：C_COMP=1nF 再振荡（0.84Vpp）",
                     "立创 C19666（SAMSUNG 三星）Basic 现货；v4.1 换料（原 C57112）",
                     f"{ECO} §5.6 + EDA v4.1 C19666")),
        # resistors: R_COMP after R_CSF; R_TL after R_RT; R_BIAS after R_LED
        ("R_CSF", row("R_COMP", 1, "采样/精密", "1kΩ ±1% 0603（U2 COMP 补偿串联电阻）",
                      "0603WAF1001T5E（UNI-ROYAL(厚声)）", "C21190", fp("R_COMP"),
                      "UC3843 COMP 补偿串联电阻（UC_COMP→COMP_MID，与 C_COMP 4.7µF 串联到 PGND）",
                      "0603 100mW；R_COMP·C_COMP=1k×4.7µF → 零点 ≈33.9Hz；与 R_CSF/RL10/RL11 同料 C21190",
                      "立创 C21190（UNI-ROYAL 厚声）Basic 现货；与 R_CSF 同料；ECO-016 P2 新增",
                      f"{ECO} §5.6 + EDA v4.1 C21190")),
        ("R_RT", row("R_TL", 1, "采样/精密", "47kΩ ±1% 0603（TL431 补偿串联电阻）",
                     "0603WAF4702T5E（UNI-ROYAL(厚声)）", "C25819", fp("R_TL"),
                     "TL431 补偿串联电阻（OPTO_K→TL_MID，与 C_TL 100nF 串联到 FB_REF）",
                     "0603 100mW；R_TL·C_TL=47k×100nF → 零点 ≈33.9Hz；ECO-016 P2（取代原 10nF 直接跨 K–REF 的双积分）",
                     "立创 C25819（UNI-ROYAL 厚声）Basic 现货；ECO-016 P2 新增",
                     f"{ECO} §5.6 + EDA v4.1 C25819")),
        ("R_LED", row("R_BIAS", 1, "采样/精密", "3.3kΩ ±1% 0805（TL431 阴极偏置电阻）",
                      "0805W8F3301T5E（UNI-ROYAL(厚声)）", "C26010", fp("R_BIAS"),
                      "TL431 阴极偏置电阻（VBUS→OPTO_K）：提供 Ik≥1mA，光耦 LED 仅需 0.2–0.7mA（R_LED 4.7k 保留）",
                      "0805 125mW（最坏全导通 (21.2−2.5)²/3.3k≈106mW，降额可接受，紧靠 U3 放置并留铜）；Ik 均值 1.07–2.32mA、最小 1.03mA（CTR 150–350%）；10k 不足（0.50–0.77mA）、4.7k 仅 0.82mA，3.3k 为满足 CTR350% 的最大 E12 值",
                      "立创 C26010（UNI-ROYAL 厚声）Basic 现货；ECO-017 §5.2 新增",
                      f"{ECO} §5.6 + EDA v4.1 C26010")),
    ]

    # ---- assemble ----
    REMOVE = {"C_COMP,C_TL"}
    inserts = {}
    for after, r in NEW:
        inserts.setdefault(after, []).append(r)
    rows = []
    for r in v40:
        if r["Designator"] in REMOVE:
            continue
        rows.append(r)
        if r["Designator"] in inserts:
            rows.extend(inserts.pop(r["Designator"]))
    assert not inserts, inserts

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
            problems.append(f"missing in BOM: {d}")
            continue
        if len(des_rows[d]) != 1:
            problems.append(f"duplicate BOM rows for {d}: {len(des_rows[d])}")
        r = des_rows[d][0]
        if nl[d].get("Supplier Part", "").strip() != r["LCSC"].strip():
            problems.append(f"LCSC mismatch {d}: netlist {nl[d].get('Supplier Part')} vs BOM {r['LCSC']}")
        a = (nl[d].get("Manufacturer Part") or "").strip().upper()
        b = r["MPN"].strip().upper().split("（")[0].split("(")[0].strip()
        if not (a == b or b.startswith(a) or a.startswith(b)):
            problems.append(f"MPN mismatch {d}: netlist {a} vs BOM {b}")
    # legacy kit/accessory rows from BOM_v2.0/v4.0 (not PCB designators) are allowed to stay
    nl40 = parse_netlist((ROOT / "hardware" / "eda" / "main_power_v40" / "Netlist_main_power.net").read_text(encoding="utf-8", errors="replace"))
    kit_des = set()
    for r in v40:
        if r["Designator"] == "F1-FUSE" or not re.match(r"^C\d+$", r["LCSC"]):
            continue
        for d in [x.strip() for x in r["Designator"].split(",") if x.strip()]:
            if d not in nl40:
                kit_des.add(d)
    extra = sorted(d for d in des_rows if d not in nl_des and d not in kit_des)
    if extra:
        problems.append(f"BOM designators not in netlist: {extra}")
    assert len(kit_des) == 48, len(kit_des)
    assert not problems, problems

    with io.open(BOM / "BOM_v4.1.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    # ---- LCSC_MAP_v4.1.json ----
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
            "version": "v4.1", "eco": "ECO-016 + ECO-017", "date": "2026-12-20",
            "purpose": "129 个 EDA PCB 位号（v4.0 124 + C_RECP/R_COMP/R_TL/C_HF/R_BIAS）→ BOM v4.1 采购身份（T1=工程库自定义器件 POE40Q-24ED C39327599；其余均立创库可解析）",
            "source": "BOM_v4.0.csv（124 位号）改 C1→C1,C_RECP；撤 C_COMP,C_TL 10nF 行；新增 C_TL/C_HF/C_COMP/R_COMP/R_TL/R_BIAS；对 hardware/eda/main_power_v41/Netlist_main_power.net（真实导出）逐位号核对",
            "count": len(items), "eda_components": len(nl_des),
            "new_parts": {"C_RECP": "C46550472", "C_TL": "C14663", "C_HF": "C53987", "C_COMP": "C19666",
                          "R_COMP": "C21190", "R_TL": "C25819", "R_BIAS": "C26010"},
            "fuse_holder": {"designator": "F1", "lcsc": "C206887", "mpn": "64600001003"},
            "fuse_accessory": {"designator": "F1-FUSE", "lcsc": f1_fuse["LCSC"], "mpn": "0218002.MXP", "note": "not a PCB designator"},
            "custom_library_parts": [{"designator": "T1", "name": "POE40Q-24ED", "lcsc": "C39327599", "script": "tools/eda/main_power/poe40q/_gen_create.js"}],
            "stock_snapshot_2026-12-20": {k: {"in_stock": v[0], "part": v[1], "note": v[2]} for k, v in STOCK.items()},
            "qty_C46550472": 2,
            "eda_sync": "原理图 v4.1 已生成并导出（verify_main_v41.py: 129/129 LCSC+MPN crosscheck）",
        },
        "items": items,
    }
    (BOM / "LCSC_MAP_v4.1.json").write_text(json.dumps(mapdoc, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- summary ----
    eda_set = {it["designator"] for it in items}
    lc_rows = [r for r in rows if re.match(r"^C\d+$", r["LCSC"])]
    eda_rows = [r for r in lc_rows if r["Designator"] != "F1-FUSE" and eda_set & set(x.strip() for x in r["Designator"].split(","))]
    kit_rows = [r for r in lc_rows if r["Designator"] != "F1-FUSE" and not (eda_set & set(x.strip() for x in r["Designator"].split(",")))]
    nonlc_rows = [r for r in rows if not re.match(r"^C\d+$", r["LCSC"])]
    qty_pcb = sum(int(r["Qty"]) for r in eda_rows)
    qty_kit = sum(int(r["Qty"]) for r in kit_rows)
    qty_465 = sum(int(r["Qty"]) for r in lc_rows if r["LCSC"] == "C46550472")
    assert qty_465 == 2, qty_465
    new_rows = len(NEW) + 1  # + C1,C_RECP merged row
    L = []
    L.append("# BOM v4.1 摘要（ECO-016 + ECO-017 · v4.1 原理图：π 滤波 C_RECP + TL431/COMP 补偿重设计 + R_BIAS）\n")
    L.append(f"- 文件：`hardware/bom/BOM_v4.1.csv`（{len(rows)} 行）：EDA 位号 **129** 个 / {qty_pcb} 件（含自备 U1 1 件，不采购；PCB 采购件 {qty_pcb - 1} 件）+ 沿用 v2.0 的接口/结构/线材配件 {len(kit_rows)} 行 / {qty_kit} 件 + 配件行 `F1-FUSE`（C142702，Qty 1，不上板）+ 非 LCSC 行 {len(nonlc_rows)} 行（亚克力底板/外壳/线材/PCB/DNP 预留等，不计入 129 位号）")
    L.append("- 生成：`tools/bom/gen_bom_v41.py`（读 BOM_v4.0.csv + v4.1 变更表，逐位号对 `hardware/eda/main_power_v41/Netlist_main_power.net` 实产网表核对 LCSC/MPN/位号 → 129/129 PASS）")
    L.append("- 映射：`hardware/bom/LCSC_MAP_v4.1.json`（129 位号 → final_lcsc/mpn/value/footprint）\n")
    L.append("## 相对 v4.0 的变化（+5 位号，124 → 129）\n")
    L.append("| 项 | 内容 |\n|---|---|")
    L.append("| 新增（ECO-016 P1） | **C_RECP** 470µF/35V 固态聚合物 C46550472（与 C1 同料；REC_P→GND，与 L1 220µH + C1 470µF 构成 π 滤波）；BOM 行 `C1,C_RECP` Qty **2**，C46550472 合计 **2 只** |")
    L.append("| 反馈补偿（ECO-016 P2） | 撤 v4.0 行 `C_COMP,C_TL` 10nF C57112 ×2；新增 **R_TL** 47kΩ 0603 C25819（OPTO_K→TL_MID）+ **C_TL** 100nF 0603 C14663（TL_MID→FB_REF，串臂）+ **C_HF** 4.7nF 0603 C53987（跨 OPTO_K–FB_REF）；**R_COMP** 1kΩ 0603 C21190（UC_COMP→COMP_MID）+ **C_COMP** 4.7µF/16V X5R 0603 C19666（COMP_MID→PGND，替代原 10nF）；R_FBU 16.5k C273769 / R_FBL 2.2k C4190 / R_LED 4.7k C23162 / R_CS 2×0.15Ω C2941075 不变 |")
    L.append("| 阴极偏置（ECO-017） | 新增 **R_BIAS** 3.3kΩ 0805 C26010（VBUS→OPTO_K，TL431 Ik≥1.03mA，CTR 150–350% 稳定；10k/4.7k 不足） |")
    L.append("| 未改 | T1 POE40Q-24ED C39327599（自定义工程库器件）；F1 座 C206887 + 配件 F1-FUSE C142702；U1 自备；其余 119 位号与 v4.0 完全相同 |")
    L.append("\n## 新增 / 换料 LCSC 编号与库存快照（2026-12-20 02:05–02:10，LCSC 商品页抓取，非下单锁库）\n")
    L.append("| 位号 | LCSC | MPN / 规格 | 类别 | 库存（观测） | 备注 |\n|---|---|---|---|---|---|")
    NEWSTOCK = [
        ("C_RECP（并入 C1 行）", "C46550472", "MA35V470M10X13 · 470µF/35V 固态 D10×13", "电容", STOCK["C46550472"]),
        ("R_TL", "C25819", "0603WAF4702T5E · 47kΩ ±1% 0603", "电阻", STOCK["C25819"]),
        ("C_TL", "C14663", "CC0603KRX7R9BB104 · 100nF ±10% 50V X7R 0603", "电容", STOCK["C14663"]),
        ("C_HF", "C53987", "0603B472K500NT · 4.7nF ±10% 50V X7R 0603", "电容", STOCK["C53987"]),
        ("C_COMP", "C19666", "CL10A475KO8NNNC · 4.7µF ±10% 16V X5R 0603", "电容", STOCK["C19666"]),
        ("R_COMP", "C21190", "0603WAF1001T5E · 1kΩ ±1% 0603（与 R_CSF/RL10/RL11 同料）", "电阻", STOCK["C21190"]),
        ("R_BIAS", "C26010", "0805W8F3301T5E · 3.3kΩ ±1% 0805", "电阻", STOCK["C26010"]),
        ("T1（未改，复核）", "C39327599", "POE40Q-24ED · Coilcraft 40W PoE 反激变压器", "磁元件", STOCK["C39327599"]),
    ]
    for des, lc, part, cat, st in NEWSTOCK:
        L.append(f"| {des} | {lc} | {part} | {cat} | **{st[0]}** | {st[2]}；{st[1]} |")
    L.append("\n## 注意 / 风险（如实）\n")
    L.append("- **T1（C39327599）立创库存仅 10 只**（2026-12-20 02:05 复核，MOQ 1，1+ $7.104）——仅够 1–3 块样板；批量前必须确认补货；备选 POE36PR-12ED（C39773733）为重新设计，非直接替换。")
    L.append("- **R_BIAS 3.3k（C26010）0805 最坏功耗 ≈106mW/125mW**（TL431 全导通、Vk=2.5V 极端）——紧靠 U3 放置并留铜，EVT 实测温升。")
    L.append("- **R_LED 4.7k 保留且不可改小**（ECO-016 反例：2.2k 出现 0.26Vpp 极限环）；R_BIAS 分流后光耦 LED 电流仅 0.2–0.7mA，需 EVT 复核 CTR 下限（150%）下的环路相位裕度。")
    L.append("- **输出连续包络 14W（15W 短时）**：ECO-017 P5 建议 POUT_MAX 16W→14W（仅提案/固件待改）；BOM 硬件本身不因包络改变，但 24V/0.65A、36V/0.44A、55V/0.29A 额定点须按 14W 重定额。")
    L.append("- 库存/价格为 2026-12-20 时点，未下单；C14663/C21190 为 v4.0 沿用料（未在本次单独复核库存）。本表为采购/选型口径，未做全 BOM 库存签核。\n")
    (BOM / "BOM_v4.1_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"BOM_v4.1 rows={len(rows)} lcsc_rows={len(lc_rows)} eda_rows={len(eda_rows)} eda_qty={qty_pcb} kit_rows={len(kit_rows)} kit_qty={qty_kit} added_rows={new_rows} qty_C46550472={qty_465}")
    print("checks: 129/129 netlist designators mapped, LCSC and MPN match")


if __name__ == "__main__":
    main()
