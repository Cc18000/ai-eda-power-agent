#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_bom_v40.py — build hardware/bom/BOM_v4.0.csv (+ LCSC_MAP_v4.0.json) for schematic v4.0 (ECO-015).

Base: hardware/bom/BOM_v2.0.csv (66 rows, 88 EDA designators + accessories).
Changes (ECO-015 / v4.0):
  - remove M1 (TVRB2424YMD-30WR3 C5441760) and old F1 fuse (SGT520-2A C2997153) / F1-SOCKET rows;
  - F1 = 5x20mm fuse holder 64600001003 C206887; fuse 0218002.MXP C142702 becomes accessory row F1-FUSE
    (Qty 1, not a PCB designator);
  - add 37 new flyback/feedback/bias designators (T1 custom POE40Q-24ED C39327599, Q1, R_CS1/2, R_G,
    RGS_F, R_CSF, C_CS, D_RCD, C_RCD, R_RCD1-4, D1, D2, L1, R_BLEED, U2 UC3843, R_RT, C_CT, C_VREF,
    C_VCC, C_VCC2, C_COMP, U3 TL431, R_FBU, R_FBL, C_TL, U4 PC817, R_LED, U9 78M12, R9, TVS6,
    C_A1, C_A3, C_A2) -> 124 PCB designators.
Cross-checks against the real export (hardware/eda/main_power_v40/Netlist_main_power.net):
  every one of 124 designators present, LCSC == Supplier Part, MPN prefix match;
  footprints of new rows are taken from the exported netlist.
Outputs: hardware/bom/BOM_v4.0.csv, hardware/bom/LCSC_MAP_v4.0.json, hardware/bom/BOM_v4.0_summary.md
"""
from __future__ import annotations
import csv, io, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOM = ROOT / "hardware" / "bom"
NETLIST = ROOT / "hardware" / "eda" / "main_power_v40" / "Netlist_main_power.net"
FIELDS = ['Designator', 'Qty', 'Category', 'Value_or_Spec', 'MPN', 'LCSC', 'Footprint', 'Function',
          'Rating_Derating_Notes', 'Order_Note', 'Source']
REMOVE = {"M1", "F1", "F1-SOCKET"}
ECO15 = "ECO-015"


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
    assert len(nl_des) == 124, len(nl_des)

    def fp(des):
        return nl[des]["FOOTPRINT"]

    def mfr(des):
        return nl[des].get("Manufacturer", "")

    NEW = [
        # ---- ICs (after PS1) ----
        ("PS1", row("U2", 1, "IC/模块", "UC3843BP-SO8-R（电流模式 PWM 控制器，SOIC-8；反激控制器）",
                    f"UC3843BP-SO8-R（{mfr('U2')}）", "C75526", fp("U2"),
                    "反激电流模式 PWM 控制器：1=COMP←UC_COMP（U4-4 光耦拉低），2=VFB→PGND，3=Isense←CS_PIN（R_CSF/C_CS），4=RT/CT←R_RT/C_CT，5=GND→PGND，6=OUT→DRV_FLY→R_G→Q1-G，7=VCC→12V_PRI，8=VREF→UC_VREF",
                    "VCC=12V_PRI（>8.4V UVLO 启动，由 U9 78M12 供电）；f≈1.72/(RT·CT)=1.72/(6.8k×1nF)=253kHz；逐周期限流 1.0V/R_CS(0.30Ω)=3.33A；D<0.5 全输入范围（22–26V）无需斜率补偿；SOP-8 封装；初级侧参考 PGND",
                    "立创 C75526（UTC 友顺）现货核对；同型 UC3843BP-SO8-R；ECO-015 新增",
                    f"{ECO15} §3 + EDA v4.0 C75526")),
        ("PS1", row("U3", 1, "IC/模块", "TL431AIDBZR（可调精密并联稳压器，SOT-23-3；Vbus 反馈基准）",
                    f"TL431AIDBZR（{mfr('U3')}）", "C23892", fp("U3"),
                    "Vbus 电压反馈：1=CATHODE→OPTO_K（U4-2/C_TL），2=REF→FB_REF（R_FBU/R_FBL 分压），3=ANODE→GND；Vbus=2.495×(1+16.5k/2.2k)=21.21V",
                    "阴极电流 ≈4.7mA（>1mA 最小工作电流）；Vka≈21.2−1.2−2.495≈17.5V（<36V 最大）；Vref 2.495V；需 EVT 实测环路稳定（C_TL 10nF 补偿；光耦 CTR 200–400% 离散）",
                    "立创 C23892（TI）现货；SOT-23-3 与 EDA 符号 1=CATHODE/2=REF/3=ANODE 对应",
                    f"{ECO15} §3 + EDA v4.0 C23892")),
        ("PS1", row("U4", 1, "IC/模块", "PC817C-MS（光电耦合器，CTR 200–400%，SOP-4；反馈隔离传输）",
                    f"PC817C-MS（{mfr('U4')}）", "C7472816", fp("U4"),
                    "反馈隔离：1=AN←R_LED 4.7k←VBUS（OPTO_A），2=CAT→OPTO_K（U3-1/C_TL），3=EMI→PGND（初级保护地），4=COL→UC_COMP（U2-1 COMP，初级侧）",
                    "CTR 200–400%（C 档）；I_LED≈(21.2−1.2)/4.7k≈3.56mA（实际扣除 TL431 压降按 ≈16.8V 计 3.56mA）；Vceo 80V；隔离 5kVrms（SOP-4）；跨隔离带器件，PCB 需保证初级/次级爬电距离",
                    "立创 C7472816（MSKSEMI 美森科）；同型 PC817C；ECO-015 新增",
                    f"{ECO15} §3 + EDA v4.0 C7472816")),
        ("PS1", row("U9", 1, "IC/模块", "78M12（TO-252，12V/0.5A 线性稳压；初级偏置 12V_PRI）",
                    f"78M12（{mfr('U9')}）", "C347282", fp("U9"),
                    "初级 12V 偏置：1=IN←VIN_U9（R9 22Ω/1W + TVS6 后），2=GND→PGND，3=OUT→12V_PRI（U2-7 VCC、U4 初级侧；C_A2 10µF + C_VCC/C_VCC2 去耦）",
                    "Vin 标称 24V（TVS6 SMAJ26A 钳位 ≤32.7V 瞬态）<35V 最大输入；负载 ≈0.6W（UC3843 ≈15mA + 外围）；功耗 (24−12)×I；TO-252 需铺铜；与 v3.0 同料",
                    "立创 C347282（UMW 友台）现货；沿用 v3.0 初级偏置方案",
                    f"{ECO15} §3 + v3.0 沿用")),
        # ---- MOSFET (after Q7) ----
        ("Q7", row("Q1", 1, "MOSFET", "IRF540NPBF（100V/33A N-MOS，TO-220AB；反激主开关，低边）",
                   f"IRF540NPBF（{mfr('Q1')}）", "C2566", fp("Q1"),
                   "反激原边低边开关：G=GATE_FLY←R_G 10Ω←U2-6 DRV_FLY，D=SW_FLY→T1-1（dot），S=CS_FLY→R_CS1+R_CS2→PGND",
                   "Vds≈VIN_PROT_max+V_RCD（≈26+13=39V typ，实测 RCD 钳位 56–60V 峰值）≪100V（余量 >40V）；Ipk 2.77–2.91A（Isat 3.7A 的 75–79%，器件 33A 额定）；Vgs 12V（±20V 内）；RGS_F 10k 栅-源防误导通；TO-220AB 立式/卧式需散热余量",
                   "与 Q5/Q6 同料 C2566（Infineon）；立创现货；ECO-015 新增",
                   f"{ECO15} §3 + EDA v4.0 C2566")),
        # ---- diodes (after D14) ----
        ("D14", row("D1,D2,D_RCD", 3, "二极管", "SS310（100V/3A 肖特基，SMA；副边整流 D1/D2 并联 + RCD 钳位 D_RCD）",
                    f"SS310（{mfr('D1')}）", "C142454", fp("D1"),
                    "D_RCD=RCD 钳位二极管（A=SW_FLY，K=CLAMP）；D1/D2=副边整流并联（A=SEC_A←T1-9/10，K=REC_P→L1）",
                    "D_RCD：Vr≈VIN_PROT+V_RCD≈37V≪100V；D1/D2：Vr=26+21.2+0.5≈47.7V≪100V；Is_pk≈2.9A，Is_rms 总 ≈1.48A（每绕组/每只 ≈0.74A）<3A；与 D5/D6 同料 C142454（库值 Name=SS310，Value 为空 → 不改 Name）",
                    "立创 C142454（元基）现货；3 只（D1/D2/D_RCD）；SMA 封装",
                    f"{ECO15} §3 + EDA v4.0 C142454")),
        # ---- protection: F1 holder + accessory fuse (after TVS1) ----
        ("TVS1", row("F1", 1, "保护", "64600001003（5×20mm 保险丝 PCB 支座，带透明防护盖，250V/6.3A，插件，Littelfuse）",
                     f"64600001003（{mfr('F1')}）", "C206887", fp("F1"),
                     "输入保险丝座（VIN→F1→VIN_F→Q7）；内装 5×20mm 2A/250V 慢断玻璃管保险丝（BOM 配件行 F1-FUSE C142702，可更换、不上板）",
                     "额定 250V/6.3A（座体）≥ 输入 26.4V/2A 保险管；接触电阻与温升 EVT 实测；PCB 占位按 FUSE-TH_L22.6-W9.0-H13.5（3D 名）",
                     "立创 C206887（Littelfuse）现货；ECO-015 起 F1 位号=座体；原 v2.0 的 F1 保险管（C2997153）与 F1-SOCKET 行合并为 F1 座 + F1-FUSE 配件",
                     f"{ECO15} §4 + EDA v4.0 C206887")),
        ("TVS1", row("F1-FUSE", 1, "保护", "保险管 2A/250V 慢断玻璃管 5×20mm（装于 F1 座；配件，不单独上 PCB）",
                     "0218002.MXP（Littelfuse 218 系列，2A/250V 慢断）", "C142702",
                     "5×20mm 玻璃管 Ø5.2×L20（装于 F1 座 C206887，配件行，不计入 124 个 PCB 位号）",
                     "F1 座内可更换保险管（配件，不上板，不占 PCB 位号）；输入过流/短路保护 2A/250V 慢断",
                     "与 v3.0 F1-FUSE 同料；I²t 需 EVT 复测（输入 22–26V，冷启动浪涌）；座内可更换",
                     "立创 C142702 现货；按 ECO-014/015 列 BOM 配件；按 2 只备件建议（MOQ 以商品页为准）",
                     f"{ECO15} §4 + ECO-014")),
        ("TVS1", row("TVS6", 1, "保护", "SMAJ26A（单向 TVS，26V 截止，峰值脉冲电流 9.5A，SMA，400W；U9 输入钳位）",
                     f"SMAJ26A（{mfr('TVS6')}）", "C283898", fp("TVS6"),
                     "U9 78M12 输入瞬态钳位（VIN_U9↔PGND），与 R9 22Ω/1W 限流配合保护 U9（≤35V）",
                     "Vrwm 26V（输入 22–26.4V 边界，瞬态由 R9 限流后钳位 ≤32.7V）；单向 SMA 400W；与 v3.0 同料",
                     "立创 C283898（DOWO 东沃）现货；沿用 v3.0 初级偏置保护",
                     f"{ECO15} §3 + v3.0 沿用")),
        # ---- magnetics (after L4) ----
        ("L4", row("T1", 1, "磁元件", "POE40Q-24ED（Coilcraft 40W PoE 反激变压器；Lm 27.8µH ±15%，Lk≤0.14µH，Isat 3.7A typ，1:1:0.5，1500Vrms，SMD-10P 14.5×13.0×14.0mm）",
                    "POE40Q-24ED（Coilcraft）", "C39327599", fp("T1"),
                    "反激隔离变压器（飞顺反激极性）：1(dot,原边)=SW_FLY←Q1-D；3(原边)=VIN_PROT；9/10(dot,副边)=SEC_A→D1/D2 阳极；6/7(副边)=GND；2/4/5/8=NC（不用 aux）",
                    "Lm 27.8µH±15%@250kHz；Lk≤0.14µH；Isat 3.7A typ（25℃）；DCR pri 35mΩ / sec 69mΩ/路；1:1:0.5；1500Vrms 1min；AEC-Q200 Grade1；−40~+125℃；24V/20W 工况核验：Ipk 2.77–2.91A（Isat 75–79%）、伏秒 48µVs 低于额定 48V 工况、副边每路 RMS ≈0.74A ≪40W 额定；24V 属手册应用外 → 必须样机温升/Vds 实测（EVT gate）",
                    "立创 C39327599 库存约 10 只（MOQ 1，1+ $7.104）仅够 1–3 块样板，批量前确认补货；EDA 系统库无符号/封装 → 工程库自定义器件 POE40Q-24ED（tools/eda/main_power/poe40q/，每次会话先 _gen_create.js）；备选 POE36PR-12ED（C39773733）非直接替换；不可用 25µH 漏感旧模型核算",
                    f"{ECO15} §2/§4 + Coilcraft Document 1468 + 立创商品页（2026-12-19 22:10–22:25）")),
        ("L4", row("L1", 1, "磁元件", "220µH ±20% 3A（Isat 5A，DCR 0.32Ω）屏蔽贴片功率电感 13.2×12.8mm（PSPMAA1270H-221M-CBF）",
                    f"PSPMAA1270H-221M-CBF（{mfr('L1')}）", "C5273828", fp("L1"),
                    "Vbus 输出 LC 滤波电感（REC_P→VBUS；与 C1 470µF/35V 组成 LC）",
                    "3A 额定 ≫ Iout_avg（16W/21.2V≈0.75A）+ 纹波；Isat 5A；DCR 0.32Ω → 铜损 ≈0.18W@0.75A；与 v3.0 同料",
                    "立创 C5273828（PROD 谱罗德）现货 / 库存约 1741；沿用 v3.0 与 docs/30 选型",
                    f"{ECO15} §3 + docs/30")),
        # ---- capacitors (after C_BKIN) ----
        ("C_BKIN", row("C_RCD", 1, "电容", "22nF ±10% 100V X7R 1206（RCD 钳位电容）",
                        f"1206B223K101NT（{mfr('C_RCD')}）", "C48996", fp("C_RCD"),
                        "RCD 钳位电容（CLAMP↔VIN_PROT）：吸收 Q1 关断漏感能量，τ=R_RCD·C_RCD=1.175k×22nF≈25.8µs",
                        "100V 额定 ≥ VIN_PROT_max+V_RCD≈39V（余量 >2.5×）；X7R 1206；P_leak≈0.15W（Lk≤0.14µH）；Vds 峰值 56–60V 实测确认",
                        "立创 C48996（FH 风华）现货；ECO-015 新增",
                        f"{ECO15} §3 + EDA v4.0 C48996")),
        ("C_BKIN", row("C_CS", 1, "电容", "100pF ±5% 50V C0G 0603（CS 前沿滤波）",
                        f"CL10C101JB8NNNC（{mfr('C_CS')}）", "C14858", fp("C_CS"),
                        "电流采样前沿滤波电容（CS_PIN→PGND），配 R_CSF 1k，滤除 Q1 开通前沿尖峰",
                        "τ=R_CSF·C_CS=1k×100pF=100ns（≪Ts≈3.95µs）；C0G 低失真；50V/0603",
                        "立创 C14858（SAMSUNG）现货；ECO-015 新增",
                        f"{ECO15} §3 + EDA v4.0 C14858")),
        ("C_BKIN", row("C_CT", 1, "电容", "1nF ±10% 50V X7R 0603（UC3843 CT 振荡电容）",
                        f"CL10B102KB8NNNC（{mfr('C_CT')}）", "C1588", fp("C_CT"),
                        "UC3843 振荡定时电容（UC_RTCT→PGND），配 R_RT 6.8k → f≈253kHz",
                        "X7R 0603；振荡频率容差由 R_RT ±1% + C_CT ±10% 决定（±5–10% 需 EVT 实测）",
                        "立创 C1588（SAMSUNG）现货；ECO-015 新增",
                        f"{ECO15} §3 + EDA v4.0 C1588")),
        ("C_BKIN", row("C_VREF,C_VCC,C_A1,C_A3", 4, "电容", "100nF ±10% 50V X7R 0603（去耦 ×4：C_VREF=UC_VREF、C_VCC=12V_PRI/U2-7、C_A1/C_A3=VIN_U9）",
                        f"CC0603KRX7R9BB104（{mfr('C_VREF')}）", "C14663", fp("C_VREF"),
                        "C_VREF：U2-8 VREF→PGND；C_VCC：U2-7 12V_PRI→PGND；C_A1/C_A3：U9 输入 VIN_U9→PGND 高频去耦",
                        "50V 0603 X7R；C_VREF 为 UC3843 基准去耦必须；C_VCC/C_A1/C_A3 紧靠 U2-7/U9-1 放置；注：C_A3 按任务书接 VIN_U9（v3.0 曾接 12V_PRI 输出）",
                        "立创 C14663（YAGEO）现货；与既有 100nF 同行同料；ECO-015 新增 4 只",
                        f"{ECO15} §3 + EDA v4.0 C14663")),
        ("C_BKIN", row("C_A2,C_VCC2", 2, "电容", "10µF ±20% 25V X5R 0603（12V_PRI 储能/去耦 ×2：C_A2=U9 输出、C_VCC2=U2 VCC）",
                        f"CL10A106MA8NRNC（{mfr('C_VCC2')}）", "C96446", fp("C_VCC2"),
                        "C_A2：12V_PRI→PGND（U9 输出滤波）；C_VCC2：12V_PRI→PGND（U2-7 VCC 旁路）",
                        "25V 0603 X5R，12V 偏压下有效容量约 30–50%（去耦可接受）；与 C7/C_A11/C_D3 同料 C96446（ECO-012 勘误 E12-01）",
                        "立创 C96446（SAMSUNG）现货；ECO-015 新增 2 只",
                        f"{ECO15} §3 + EDA v4.0 C96446")),
        ("C_BKIN", row("C_COMP,C_TL", 2, "电容", "10nF ±10% 50V X7R 0603（补偿 ×2：C_COMP=U2 COMP、C_TL=TL431 阴极-REF）",
                        f"0603B103K500NT（{mfr('C_COMP')}）", "C57112", fp("C_COMP"),
                        "C_COMP：U2-1 COMP→PGND（高频极点，配 U4-4 光耦下拉）；C_TL：FB_REF↔OPTO_K（跨 TL431 阴极-REF，环路补偿）",
                        "X7R 0603 50V；补偿参数需 EVT 环路实测整定（光耦 CTR 离散）；与 C31–C33 同料 C57112",
                        "立创 C57112（FH 风华）现货；ECO-015 新增 2 只",
                        f"{ECO15} §3 + EDA v4.0 C57112")),
        # ---- resistors (after RS1..RS4) ----
        ("RS1,RS2,RS3,RS4", row("R_CS1,R_CS2", 2, "采样/精密", "0.15Ω ±1% 2W 2512（反激峰值电流采样，2 颗串联=0.30Ω/4W）",
                                f"LR122WF150LT4E（{mfr('R_CS1')}）", "C2941075", fp("R_CS1"),
                                "R_CS1：CS_FLY→CS_MID；R_CS2：CS_MID→PGND（串联 0.30Ω → 限流 1.0V/0.30Ω=3.33A）",
                                "2512 2W/颗，串联 4W 总额定（较最坏 Ipk 2.91A 余量 14%）；±1% 限流精度；采样电阻路径需开尔文接至 R_CSF/U2-3 并铺铜散热",
                                "立创 C2941075 现货（150mΩ ±1% 2W 2512，库厂商 UNI-ROYAL 厚声）；同料 2 只",
                                f"{ECO15} §3 + EDA v4.0 C2941075")),
        ("RS1,RS2,RS3,RS4", row("R_G", 1, "采样/精密", "10Ω ±1% 0603（Q1 栅极串联电阻）",
                                f"0603WAF100JT5E（{mfr('R_G')}）", "C22859", fp("R_G"),
                                "Q1 栅极驱动串联电阻（DRV_FLY→GATE_FLY），抑制栅极振铃",
                                "0603 100mW；栅极脉冲峰值 ≈1.2A（12V/10Ω）瞬时 <100ns 在耐受内；与 RGS_F 10k 组成栅-源偏置",
                                "立创 C22859（UNI-ROYAL 厚声）；与 RG5/RG6 同料",
                                f"{ECO15} §3 + EDA v4.0 C22859")),
        ("RS1,RS2,RS3,RS4", row("RGS_F", 1, "采样/精密", "10kΩ ±1% 0603（Q1 栅-源下拉）",
                                f"0603WAF1002T5E（{mfr('RGS_F')}）", "C25804", fp("RGS_F"),
                                "Q1 栅-源下拉电阻（GATE_FLY→CS_FLY），保证 U2 未输出时 Q1 关断",
                                "0603 100mW；Vgs 12V 时功耗 14mW；与既有 10k 行同料 C25804",
                                "立创 C25804（UNI-ROYAL 厚声）；与 R7 等 9 位同料",
                                f"{ECO15} §3 + EDA v4.0 C25804")),
        ("RS1,RS2,RS3,RS4", row("R_CSF", 1, "采样/精密", "1kΩ ±1% 0603（CS 前沿滤波电阻）",
                                f"0603WAF1001T5E（{mfr('R_CSF')}）", "C21190", fp("R_CSF"),
                                "电流采样前沿滤波电阻（CS_FLY→CS_PIN），配 C_CS 100pF 送 U2-3 Isense",
                                "τ=1k×100pF=100ns；0603 100mW；与 RL10/RL11 同料 C21190",
                                "立创 C21190（UNI-ROYAL 厚声）",
                                f"{ECO15} §3 + EDA v4.0 C21190")),
        ("RS1,RS2,RS3,RS4", row("R_RT", 1, "采样/精密", "6.8kΩ ±1% 0603（UC3843 RT 振荡电阻）",
                                f"ESR03EZPF6801（{mfr('R_RT')}）", "C2103766", fp("R_RT"),
                                "UC3843 振荡定时电阻（UC_VREF→UC_RTCT），配 C_CT 1nF → f≈253kHz",
                                "±1%；f≈1.72/(6.8k×1nF)=253kHz；0603 250mW；紧靠 U2-4 放置",
                                "立创 C2103766（ROHM 罗姆）现货",
                                f"{ECO15} §3 + EDA v4.0 C2103766")),
        ("RS1,RS2,RS3,RS4", row("R_FBU", 1, "采样/精密", "16.5kΩ ±1% 0603（Vbus 反馈分压上臂）",
                                f"RC0603FR-0716K5L（{mfr('R_FBU')}）", "C273769", fp("R_FBU"),
                                "Vbus 电压反馈分压上臂（VBUS→FB_REF），配 R_FBL 2.2k → Vbus=2.495×(1+16.5/2.2)=21.21V",
                                "±1%；分压电流 ≈1.13mA；功耗 ≤12mW≪100mW；0603 耐压 75V > 21.2V；分压点 FB_REF 紧靠 U3-2",
                                "立创 C273769（YAGEO 国巨）现货；ECO-015 新增（ECO-014 曾为 19.1k C103370，被本表取代）",
                                f"{ECO15} §3 + EDA v4.0 C273769")),
        ("RS1,RS2,RS3,RS4", row("R_FBL", 1, "采样/精密", "2.2kΩ ±1% 0603（Vbus 反馈分压下臂）",
                                f"0603WAF2201T5E（{mfr('R_FBL')}）", "C4190", fp("R_FBL"),
                                "Vbus 电压反馈分压下臂（FB_REF→GND）",
                                "±1%；Vbus 目标 21.2V（落在 v3.0 仿真/固件 19.2–21.5V 容差内，固件参考 21.5V）",
                                "立创 C4190（UNI-ROYAL 厚声）现货",
                                f"{ECO15} §3 + EDA v4.0 C4190")),
        ("RS1,RS2,RS3,RS4", row("R_LED", 1, "采样/精密", "4.7kΩ ±1% 0603（光耦 LED 限流）",
                                f"0603WAF4701T5E（{mfr('R_LED')}）", "C23162", fp("R_LED"),
                                "光耦 U4-1(AN) 限流电阻（VBUS→OPTO_A）；I_LED≈(21.2−1.2−R_FBU 压降后约 16.8V)/4.7k≈3.56mA",
                                "0603 100mW；实际功耗 ≈(3.56mA)²×4.7k≈60mW（注意降额，建议 0805 备选）；I_LED 落在 PC817 推荐 3–5mA",
                                "立创 C23162（UNI-ROYAL 厚声）现货",
                                f"{ECO15} §3 + EDA v4.0 C23162")),
        ("RS1,RS2,RS3,RS4", row("R9", 1, "采样/精密", "22Ω ±1% 1W 2512（U9 78M12 输入限流/滤波）",
                                f"CRH2512F22R0E04Z（{mfr('R9')}）", "C175252", fp("R9"),
                                "U9 输入串联电阻（VIN_PROT→VIN_U9），与 TVS6/C_A1 构成输入钳位/滤波",
                                "1W 2512；U9 输入电流 ~30–50mA → 压降 <1.1V、功耗 <55mW；与 v3.0 同料",
                                "立创 C175252（EVER OHMS 天二）现货；沿用 v3.0",
                                f"{ECO15} §3 + v3.0 沿用")),
        ("RS1,RS2,RS3,RS4", row("R_RCD1,R_RCD2,R_RCD3,R_RCD4,R_BLEED", 5, "采样/精密", "4.7kΩ ±1% 1W 2512（RCD 泄放 ×4 并联 + Vbus 泄放 ×1）",
                                f"RTT254701FTE（{mfr('R_RCD1')}）", "C333626", fp("R_RCD1"),
                                "R_RCD1–4：4×4.7k/1W 并联 = 1.175k/4W（CLAMP↔VIN_PROT，RCD 吸收）；R_BLEED：VBUS→GND 泄放/最小负载（≈4.5mA）",
                                "RCD：P_leak≈0.15W ≪4W 总额定，单颗功耗 <40mW；τ=1.175k×22nF≈25.8µs；R_BLEED：21.2V/4.7k≈4.5mA，功耗 96mW ≪1W；2512 1W",
                                "立创 C333626（RALEC 旺诠）现货；5 只同料",
                                f"{ECO15} §3 + EDA v4.0 C333626")),
    ]

    # ---- assemble rows ----
    v20 = list(csv.DictReader(open(BOM / "BOM_v2.0.csv", encoding="utf-8-sig", newline="")))
    base = [r for r in v20 if r["Designator"] not in REMOVE]
    assert len(base) == len(v20) - 3, (len(base), len(v20))
    inserts = {}
    for after, r in NEW:
        inserts.setdefault(after, []).append(r)
    rows = []
    for r in base:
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
    new_des = set()
    for _, r in NEW:
        if r["Designator"] == "F1-FUSE":
            continue
        new_des.update(x.strip() for x in r["Designator"].split(",") if x.strip())
    extra = sorted(d for d in new_des if d not in nl_des)
    if extra:
        problems.append(f"new BOM designators not in netlist: {extra}")
    assert not problems, problems

    with io.open(BOM / "BOM_v4.0.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)

    # ---- LCSC_MAP_v4.0.json ----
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
            "version": "v4.0", "eco": "ECO-015", "date": "2026-12-19",
            "purpose": "124 个 EDA PCB 位号（88 v2.0 − M1 + 37 反激/反馈/偏置新增）→ BOM v4.0 采购身份（全立创现货；T1=工程库自定义器件 POE40Q-24ED C39327599）",
            "source": "LCSC_MAP_v2.0.json（88 项）− M1 + 37 新增 + hardware/eda/main_power_v40/Netlist_main_power.net（真实导出）",
            "count": len(items), "eda_components": len(nl_des),
            "fuse_holder": {"designator": "F1", "lcsc": "C206887", "mpn": "64600001003"},
            "fuse_accessory": {"designator": "F1-FUSE", "lcsc": f1_fuse["LCSC"], "mpn": "0218002.MXP", "note": "not a PCB designator"},
            "custom_library_parts": [{"designator": "T1", "name": "POE40Q-24ED", "lcsc": "C39327599", "script": "tools/eda/main_power/poe40q/_gen_create.js"}],
            "eda_sync": "原理图 v4.0 已生成并导出（verify_main_v40.py: 124/124 LCSC+MPN crosscheck）",
        },
        "items": items,
    }
    (BOM / "LCSC_MAP_v4.0.json").write_text(json.dumps(mapdoc, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- summary ----
    eda_set = {it["designator"] for it in items}
    lc_rows = [r for r in rows if re.match(r"^C\d+$", r["LCSC"])]
    eda_rows = [r for r in lc_rows if r["Designator"] != "F1-FUSE" and eda_set & set(x.strip() for x in r["Designator"].split(","))]
    kit_rows = [r for r in lc_rows if r["Designator"] != "F1-FUSE" and not (eda_set & set(x.strip() for x in r["Designator"].split(",")))]
    nonlc_rows = [r for r in rows if not re.match(r"^C\d+$", r["LCSC"])]
    qty_pcb = sum(int(r["Qty"]) for r in eda_rows)
    qty_kit = sum(int(r["Qty"]) for r in kit_rows)
    lines = []
    lines.append("# BOM v4.0 摘要（ECO-015 · v4.0 原理图：POE40Q-24ED 单管反激 + UC3843 + TL431/PC817）\n")
    lines.append(f"- 文件：`hardware/bom/BOM_v4.0.csv`（{len(rows)} 行）：EDA 位号 124 个 / {qty_pcb} 件（含自备 U1 1 件，不采购；PCB 采购件 {qty_pcb - 1} 件）+ 沿用 v2.0 的接口/结构/线材配件 {len(kit_rows)} 行 / {qty_kit} 件 + 配件行 `F1-FUSE`（C142702，Qty 1，不上板）+ 非 LCSC 行 {len(nonlc_rows)} 行（亚克力底板/外壳/线材/PCB/DNP 预留等，不计入 124 位号）")
    lines.append("- 生成：`tools/bom/gen_bom_v40.py`（读 BOM_v2.0.csv + 新器件表，逐位号对 `hardware/eda/main_power_v40/Netlist_main_power.net` 实产网表核对 LCSC/MPN/位号 → 124/124 PASS）")
    lines.append("- 映射：`hardware/bom/LCSC_MAP_v4.0.json`（124 位号 → final_lcsc/mpn/value/footprint）\n")
    lines.append("## 相对 v2.0 的变化\n")
    lines.append("| 项 | 内容 |\n|---|---|")
    lines.append("| 删除 | M1（TVRB2424YMD-30WR3 C5441760）；原 F1 保险管 SGT520-2A（C2997153）与 F1-SOCKET 合并 |")
    lines.append("| F1 | 改为 5×20mm 保险丝座 64600001003（C206887，Littelfuse，250V/6.3A 支座型）；保险管 2A/250V 慢断 0218002.MXP（C142702）列配件行 `F1-FUSE`（Qty 1，不上板） |")
    lines.append("| 新增隔离/反激功率件 | T1 POE40Q-24ED C39327599（自定义工程库器件）；Q1 IRF540N C2566；D_RCD、D1、D2 SS310 C142454 ×3；C_RCD 22nF/100V 1206 C48996；R_RCD1–4 + R_BLEED 4.7k/1W 2512 C333626 ×5；R_CS1/R_CS2 0.15Ω 2W 2512 C2941075 ×2；R_G 10Ω C22859；RGS_F 10k C25804；R_CSF 1k C21190；C_CS 100pF C14858；L1 220µH 3A C5273828 |")
    lines.append("| 新增控制/反馈/偏置 | U2 UC3843BP-SO8-R C75526；R_RT 6.8k C2103766；C_CT 1nF C1588；C_VREF/C_VCC/C_A1/C_A3 100nF C14663 ×4；C_A2/C_VCC2 10µF/25V C96446 ×2；C_COMP/C_TL 10nF C57112 ×2；U3 TL431AIDBZR C23892；R_FBU 16.5k C273769；R_FBL 2.2k C4190；U4 PC817C-MS C7472816；R_LED 4.7k C23162；U9 78M12 C347282；R9 22Ω/1W C175252；TVS6 SMAJ26A C283898 |")
    lines.append("\n## 注意 / 风险（如实）\n")
    lines.append("- **T1（C39327599）立创库存约 10 只**（2026-12-19 22:10–22:25 时点，MOQ 1，1+ $7.104）——仅够 1–3 块样板；批量前确认补货；备选 POE36PR-12ED（C39773733）为重新设计（非直接替换）。")
    lines.append("- **T1 为 EDA 工程库自定义器件**：系统库 `getByLcscIds('C39327599')` 返回 null；每次新会话放置前须先运行 `tools/eda/main_power/poe40q/_gen_create.js`（详见 docs/research/poe40q_lib_part.md）。")
    lines.append("- **C_A3 接法**：按任务书 C_A1、C_A3 均接 VIN_U9（U9 输入去耦）；v3.0 曾把 C_A3 接 12V_PRI（输出去耦）。12V_PRI 输出侧本版仅 C_A2 10µF；如需输出高频去耦，可在 `make_gen_v40.py` 把 C_A3 改为 1=12V_PRI 后重跑 build（1 行改动）。")
    lines.append("- **R_LED（C23162 4.7k 0603）功耗 ≈60mW/100mW**（3.56mA）：长期高温降额偏紧，EVT 实测温升，必要时改 0805 或 ≥4.7k 规格。")
    lines.append("- **R_FBU=16.5k / R_FBL=2.2k → Vbus 21.21V**：固件参考 21.5V（19.2–21.5V 容差内）；R_FBU 由 ECO-014 的 19.1k（C103370）更新为 16.5k（C273769）。")
    lines.append("- 价格/库存为 2026-12-19 时点，未下单；本表为采购/选型口径。\n")
    (BOM / "BOM_v4.0_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"BOM_v4.0 rows={len(rows)} lcsc_rows={len(lc_rows)} eda_rows={len(eda_rows)} eda_qty={qty_pcb} kit_rows={len(kit_rows)} kit_qty={qty_kit} new_rows={len(NEW)}")
    print("checks: 124/124 netlist designators mapped, LCSC and MPN match")


if __name__ == "__main__":
    main()
