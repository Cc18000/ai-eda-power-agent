#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_gen_v42.py — build tools/eda/main_power/gen_main_power_v43.js from data tables.

v4.3 / ECO-018: 129 designators, 8 pages, 65 nets. Electrical topology, values and all
net names are identical to v4.1 (ECO-016 + ECO-017, 129 parts / 65 nets / 325 pin connections /
33 NC); only BOM/EDA part numbers (LCSC ids) are swapped for in-stock equivalents:
  D1,D2,D5,D6,D_RCD  C142454 -> C15874    SS310 MDD (SMA 100V/3A; pins 2=A / 1=K, same as old)
  R_RT               C2103766 -> C23212   0603WAF6801T5E 6.8k 0603 UNI-ROYAL
  C31,C32,C33        C57112 -> C1589      CL10B103KB8NNNC 10nF/50V X7R 0603 Samsung
  L4                 C84608 -> C167967    FNR5040S100MT 10µH 2.35A/2.7A 83mΩ 5×5 (cjiang)
  PS1                C970829 -> C2992384  YLPTEC B2412S-2WR3 SIP-4 (1=Vin 2=GND 4=0V 6=+VO)
  U7                 C2060768 -> C544529  INA240A2QPWRQ1 TSSOP-8 gain 50 (pins re-mapped per TI
                                          table 6-1: 2=IN+=VOUT_F 3=IN-=VOUT 4=GND 5=VS=5V_SEC
                                          6=REF2=GND 7=REF1=GND 8=OUT=I_SENSE 1=NC)
  L2                 C51484194 -> C53190548 PDMTAT3321-102MLG 1mH ±20% 5A 80mΩ THT D=13mm
  T1                 C39327599 POE40Q-24ED (custom project-library device) — unchanged
  BOM-only (not in EDA): H1,H2 C53244563 -> C46595982 (XFCN PM254V-11-20-H85; EDA device has no
  symbol -> BOM row only), TRM1 C37354276 -> C125331 (HIWA E0508, accessory).
New probe data: hardware/bom/probe_v42_lib.json (real lib_Device.getByLcscIds + placement).
Pages: 0 00_Block_Diagram, 1 01_Input_Protection, 2 02_Flyback_Primary, 3 03_Flyback_Secondary,
       4 04_Boost_Stage, 5 05_Buck_Output, 6 06_Sense_Protection, 7 07_Aux_MCU_HMI.
F1 -> 5x20mm fuse holder C206887 (fuse C142702 is BOM accessory F1-FUSE, not on PCB).
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MAP = json.loads((ROOT / "hardware/bom/LCSC_MAP_v2.0.json").read_text(encoding="utf-8"))
P20 = json.loads((ROOT / "hardware/bom/probe_v20_lib.json").read_text(encoding="utf-8"))
P30 = json.loads((ROOT / "hardware/bom/probe_v30_lib.json").read_text(encoding="utf-8"))
P40 = json.loads((ROOT / "hardware/bom/probe_v40_lib.json").read_text(encoding="utf-8"))
PEX = json.loads((ROOT / "hardware/bom/probe_v40_extra.json").read_text(encoding="utf-8"))
P41 = json.loads((ROOT / "hardware/bom/probe_v41_lib.json").read_text(encoding="utf-8"))
P42 = json.loads((ROOT / "hardware/bom/probe_v42_lib.json").read_text(encoding="utf-8"))
PROBES = [P42, P20, P41, P40, P30, PEX]

CUSTOM_T1 = "C39327599"
T1_DEV_NAME = "POE40Q-24ED"
T1_PINS = [{"n": str(i), "nm": str(i), "side": ("left" if i <= 5 else "right")} for i in range(1, 11)]


def dev_other(lcsc: str) -> dict:
    for p in PROBES:
        d = (p.get("devices") or {}).get(lcsc)
        if d and not d.get("error"):
            return d.get("other") or {}
    return {}


def dev_pins(lcsc: str):
    if lcsc == CUSTOM_T1:
        return T1_PINS
    got = None
    for p in PROBES:
        pins = (p.get("pins") or {}).get(lcsc)
        if pins:
            got = [{"n": str(x["n"]), "nm": str(x.get("nm", ""))} for x in pins]
            break
    assert got, lcsc
    return got


# ---- new v4.0 part table: designator -> (lcsc, value/spec note) ----
NEW = {
    "T1": (CUSTOM_T1, "POE40Q-24ED（Coilcraft 40W PoE 反激变压器；Lm 27.8µH ±15%，Lk≤0.14µH，Isat 3.7A typ，1:1:0.5，1500Vrms，SMD-10P 14.5×13×14mm；ECO-015）"),
    "Q1": ("C2566", "IRF540NPBF（100V/33A N-MOS，TO-220AB；反激主开关，低边）"),
    "R_CS1": ("C2941075", "0.15Ω ±1% 2W 2512（LR122WF150LT4E，电流采样串联 1/2）"),
    "R_CS2": ("C2941075", "0.15Ω ±1% 2W 2512（LR122WF150LT4E，电流采样串联 2/2 → 0.30Ω 总，限流 3.33A）"),
    "R_G": ("C22859", "10Ω ±1% 0603（0603WAF100JT5E，Q1 栅极串联电阻）"),
    "RGS_F": ("C25804", "10kΩ ±1% 0603（0603WAF1002T5E，Q1 栅-源下拉）"),
    "R_CSF": ("C21190", "1kΩ ±1% 0603（0603WAF1001T5E，CS 前沿滤波电阻）"),
    "C_CS": ("C14858", "100pF ±5% 50V C0G 0603（CL10C101JB8NNNC，CS 前沿滤波电容）"),
    "D_RCD": ("C142454", "SS310（100V/3A 肖特基，SMA；RCD 钳位二极管）"),
    "C_RCD": ("C48996", "22nF ±10% 100V X7R 1206（1206B223K101NT，RCD 钳位电容）"),
    "R_RCD1": ("C333626", "4.7kΩ ±1% 1W 2512（RTT254701FTE，RCD 泄放电阻并联 1/4）"),
    "R_RCD2": ("C333626", "4.7kΩ ±1% 1W 2512（RTT254701FTE，RCD 泄放电阻并联 2/4）"),
    "R_RCD3": ("C333626", "4.7kΩ ±1% 1W 2512（RTT254701FTE，RCD 泄放电阻并联 3/4）"),
    "R_RCD4": ("C333626", "4.7kΩ ±1% 1W 2512（RTT254701FTE，RCD 泄放电阻并联 4/4；1.175k/4W）"),
    "D1": ("C142454", "SS310（100V/3A 肖特基，SMA；副边整流并联 1/2）"),
    "D2": ("C142454", "SS310（100V/3A 肖特基，SMA；副边整流并联 2/2）"),
    "L1": ("C5273828", "220µH ±20% 3A（Isat 5A，DCR 0.32Ω）屏蔽贴片功率电感 13.2×12.8mm（PSPMAA1270H-221M-CBF）"),
    "R_BLEED": ("C333626", "4.7kΩ ±1% 1W 2512（RTT254701FTE，Vbus 泄放/最小负载）"),
    "U2": ("C75526", "UC3843BP-SO8-R（电流模式 PWM 控制器，SOIC-8；RT/CT=6.8k/1nF→253kHz）"),
    "R_RT": ("C2103766", "6.8kΩ ±1% 0603（ESR03EZPF6801，UC3843 RT）"),
    "C_CT": ("C1588", "1nF ±10% 50V X7R 0603（CL10B102KB8NNNC，UC3843 CT）"),
    "C_VREF": ("C14663", "100nF ±10% 50V X7R 0603（CC0603KRX7R9BB104，UC3843 VREF 去耦）"),
    "C_VCC": ("C14663", "100nF ±10% 50V X7R 0603（CC0603KRX7R9BB104，U2 VCC 去耦）"),
    "C_VCC2": ("C96446", "10µF ±20% 25V X5R 0603（CL10A106MA8NRNC，U2 VCC 储能去耦）"),
    "C_COMP": ("C19666", "4.7µF ±10% 16V X5R 0603（CL10A475KO8NNNC，U2 COMP 补偿电容：COMP_MID→PGND，替代原 10nF；与 R_COMP 1k 串联，并作自然软启电容；ECO-016 P2）"),
    "U3": ("C23892", "TL431AIDBZR（可调精密并联稳压器，SOT-23-3；Vref 2.495V）"),
    "R_FBU": ("C273769", "16.5kΩ ±1% 0603（RC0603FR-0716K5L，Vbus 反馈分压上臂）"),
    "R_FBL": ("C4190", "2.2kΩ ±1% 0603（0603WAF2201T5E，Vbus 反馈分压下臂 → 21.21V）"),
    "C_TL": ("C14663", "100nF ±10% 50V X7R 0603（CC0603KRX7R9BB104，TL431 补偿串联电容：TL_MID→FB_REF，与 R_TL 47k 串联；ECO-016 P2）"),
    # ---- v4.1 / ECO-016 + ECO-017 additions & replacements ----
    "C_RECP": ("C46550472", "470µF/35V 固态聚合物电容（低 ESR 高频低阻，105℃；与 C1 同料；REC_P→GND，与 L1 220µH + C1 470µF 构成 π 滤波，ECO-016 P1）"),
    "R_TL": ("C25819", "47kΩ ±1% 0603（0603WAF4702T5E，TL431 补偿串联电阻：OPTO_K→TL_MID；ECO-016 P2）"),
    "C_HF": ("C53987", "4.7nF ±10% 50V X7R 0603（0603B472K500NT，跨 OPTO_K–FB_REF 高频极点电容；ECO-016 P2）"),
    "R_COMP": ("C21190", "1kΩ ±1% 0603（0603WAF1001T5E，U2 COMP 补偿串联电阻：UC_COMP→COMP_MID；ECO-016 P2）"),
    "R_BIAS": ("C26010", "3.3kΩ ±1% 0805（0805W8F3301T5E，VBUS→OPTO_K，TL431 阴极偏置电阻：Ik 最小 1.03mA≥1mA；ECO-017）"),
    "U4": ("C7472816", "PC817C-MS（光电耦合器，CTR 200–400%，SOP-4）"),
    "R_LED": ("C23162", "4.7kΩ ±1% 0603（0603WAF4701T5E，光耦 LED 限流；I_LED≈3.56mA）"),
    "U9": ("C347282", "78M12（TO-252，12V/0.5A 线性稳压；初级偏置 12V_PRI）"),
    "R9": ("C175252", "22Ω ±1% 1W 2512（CRH2512F22R0E04Z，U9 输入限流）"),
    "TVS6": ("C283898", "SMAJ26A（单向 TVS，26V 截止，SMA，400W；U9 输入钳位）"),
    "C_A1": ("C14663", "100nF ±10% 50V X7R 0603（CC0603KRX7R9BB104，VIN_U9 去耦）"),
    "C_A3": ("C14663", "100nF ±10% 50V X7R 0603（CC0603KRX7R9BB104，VIN_U9 去耦）"),
    "C_A2": ("C96446", "10µF ±20% 25V X5R 0603（CL10A106MA8NRNC，12V_PRI 输出去耦）"),
}

ITEMS: dict[str, dict[str, str]] = {}
for it in MAP["items"]:
    if it["designator"] == "M1":
        continue
    ITEMS[it["designator"]] = {"final_lcsc": it["final_lcsc"], "value": it["value"]}
assert len(ITEMS) == 87, len(ITEMS)
# F1 -> 5x20mm fuse holder (ECO-015/ECO-014); fuse itself is BOM accessory F1-FUSE (C142702)
ITEMS["F1"] = {
    "final_lcsc": "C206887",
    "value": "5×20mm 保险丝座（Littelfuse 64600001003，250V/6.3A 支座型，插件；配 2A/250V 慢断保险管 C142702，BOM 列 F1-FUSE 配件，不上板）",
}
for d, (lcsc, val) in NEW.items():
    assert d not in ITEMS, d
    ITEMS[d] = {"final_lcsc": lcsc, "value": val}
assert len(ITEMS) == 129, len(ITEMS)

# ---- v4.3 / ECO-018: stock-recovery LCSC swaps (topology / values / nets unchanged) ----
V42_REPLACE = {
    "D_RCD": ("C15874", "SS310（100V/3A 肖特基，SMA；MDD 辰达，ECO-018 替代元基 C142454；RCD 钳位二极管）"),
    "D1": ("C15874", "SS310（100V/3A 肖特基，SMA；MDD 辰达，ECO-018；副边整流并联 1/2）"),
    "D2": ("C15874", "SS310（100V/3A 肖特基，SMA；MDD 辰达，ECO-018；副边整流并联 2/2）"),
    "D5": ("C15874", "SS310（100V/3A 肖特基，SMA；MDD 辰达，ECO-018 替代元基 C142454；Boost 续流）"),
    "D6": ("C15874", "SS310（100V/3A 肖特基，SMA；MDD 辰达，ECO-018 替代元基 C142454；Buck 续流）"),
    "R_RT": ("C23212", "6.8kΩ ±1% 0603（0603WAF6801T5E，UNI-ROYAL 厚声；ECO-018 替代 ROHM C2103766；UC3843 RT）"),
    "C31": ("C1589", "10nF ±10% 50V X7R 0603（CL10B103KB8NNNC，Samsung 三星；ECO-018 替代 FH C57112；VOUT_ADC 滤波）"),
    "C32": ("C1589", "10nF ±10% 50V X7R 0603（CL10B103KB8NNNC，Samsung 三星；ECO-018；VBUS_ADC 滤波）"),
    "C33": ("C1589", "10nF ±10% 50V X7R 0603（CL10B103KB8NNNC，Samsung 三星；ECO-018；VBOOST_ADC 滤波）"),
    "L2": ("C53190548", "1.0mH ±20% 5A DCR 80mΩ 插件电感 D=13mm（PROD Tech PDMTAT3321-102MLG；ECO-018 替代 XR 33mm 环形 C51484194；Boost 储能）"),
    "L4": ("C167967", "10µH ±20% 2.35A/Isat 2.7A DCR 83mΩ 5×5mm 屏蔽功率电感（cjiang 长江微电 FNR5040S100MT；ECO-018 替代顺络 C84608；12V_RAW→12V_SEC 滤波）"),
    "PS1": ("C2992384", "B2412S-2WR3（YLPTEC 易川 24V→12V 2W 隔离辅助电源 SIP-4；ECO-018 替代金升阳 C970829；1=Vin 2=GND 4=0V 6=+VO）"),
    "U7": ("C544529", "INA240A2QPWRQ1（TI 电流检测放大器，增益 50V/V，TSSOP-8，车规 Q1；ECO-018 替代 SOIC-8 C2060768；2=IN+ 3=IN− 4=GND 5=VS 6=REF2 7=REF1 8=OUT）"),
}
for d, (lcsc, val) in V42_REPLACE.items():
    assert d in ITEMS, d
    ITEMS[d] = {"final_lcsc": lcsc, "value": val}
assert len(ITEMS) == 129, len(ITEMS)

PAGES = ["00_Block_Diagram", "01_Input_Protection", "02_Flyback_Primary", "03_Flyback_Secondary",
         "04_Boost_Stage", "05_Buck_Output", "06_Sense_Protection", "07_Aux_MCU_HMI"]

# designator -> (page, x, y)
PLACE = {
    # p1 input protection (unchanged from v2.0; F1 source is now the C206887 fuse holder)
    "J1": (1, 110, 870), "F1": (1, 250, 870), "TVS1": (1, 400, 870), "Q7": (1, 560, 870),
    "D12": (1, 730, 935), "RQ7G": (1, 730, 800),
    "C0": (1, 130, 560), "C0B": (1, 280, 560), "C8": (1, 430, 560), "C_A7": (1, 580, 560),
    # p2 flyback primary (+ PS1 isolation aux)
    "T1": (2, 200, 900), "Q1": (2, 440, 890),
    "D_RCD": (2, 640, 940), "C_RCD": (2, 840, 940), "R_RCD1": (2, 1030, 940), "R_RCD2": (2, 1220, 940),
    "R_RCD3": (2, 1030, 830), "R_RCD4": (2, 1220, 830), "R_G": (2, 620, 820),
    "RGS_F": (2, 330, 780), "R_CS1": (2, 560, 780), "R_CS2": (2, 780, 780),
    "R_CSF": (2, 400, 670), "C_CS": (2, 620, 670),
    "U2": (2, 740, 520), "R_RT": (2, 1000, 570), "C_CT": (2, 1190, 570), "C_VREF": (2, 1190, 480),
    "C_COMP": (2, 520, 520), "R_COMP": (2, 320, 520), "C_VCC": (2, 1380, 545), "C_VCC2": (2, 1380, 460),
    "U9": (2, 190, 330), "R9": (2, 360, 350), "TVS6": (2, 540, 350),
    "C_A1": (2, 720, 350), "C_A3": (2, 900, 350), "C_A2": (2, 720, 270), "PS1": (2, 400, 290),
    # p3 flyback secondary + feedback
    "D1": (3, 300, 950), "D2": (3, 300, 880), "C_RECP": (3, 460, 880), "L1": (3, 520, 950), "C1": (3, 760, 950), "R_BLEED": (3, 980, 950),
    "R_FBU": (3, 420, 700), "R_FBL": (3, 660, 700), "R_BIAS": (3, 220, 580), "R_TL": (3, 440, 580), "C_TL": (3, 660, 580), "C_HF": (3, 880, 580),
    "U3": (3, 900, 700), "R_LED": (3, 1150, 680), "U4": (3, 1160, 540),
    # p4 boost (= v2.0 page 3)
    "L2": (4, 140, 860), "Q5": (4, 320, 860), "D5": (4, 500, 860), "C2": (4, 670, 860),
    "C2B": (4, 820, 860), "R4": (4, 970, 860),
    "RG5": (4, 140, 590), "RGS5": (4, 290, 590), "RBP1": (4, 440, 590), "U6": (4, 640, 600),
    "C_DEC_U6": (4, 840, 590),
    # p5 buck + output (= v2.0 page 4)
    "Q6": (5, 110, 900), "L3": (5, 280, 900), "Rsh": (5, 450, 900), "F2": (5, 620, 900),
    "J2": (5, 780, 900), "R5": (5, 930, 900),
    "C3": (5, 110, 700), "C3B": (5, 250, 700), "C3C": (5, 390, 700), "C3D": (5, 530, 700),
    "C6": (5, 690, 700), "D6": (5, 840, 700), "D9": (5, 990, 700),
    "U5": (5, 180, 470), "C_DEC_U5": (5, 370, 470), "RSD3": (5, 520, 470),
    "RIN3": (5, 670, 470), "RG6": (5, 820, 470), "RGS6": (5, 970, 470),
    # p6 sense / protection (= v2.0 page 5)
    "R1": (6, 110, 930), "R6": (6, 260, 930), "RS1": (6, 410, 930), "C31": (6, 560, 930),
    "R2": (6, 760, 930), "R7": (6, 910, 930), "RS2": (6, 1060, 930), "C32": (6, 1210, 930),
    "R3": (6, 110, 800), "R8": (6, 260, 800), "RS3": (6, 410, 800), "C33": (6, 560, 800),
    "U7": (6, 220, 620), "RS4": (6, 420, 620), "C34": (6, 570, 620),
    "C_DEC_U7": (6, 720, 620), "C_DEC_U8": (6, 870, 620),
    "U8": (6, 230, 420), "R10": (6, 450, 470), "R11": (6, 450, 370), "RP1": (6, 620, 420),
    "C_OCP": (6, 790, 420), "R_OCP": (6, 940, 470), "C_BKIN": (6, 1090, 420),
    # p7 aux + MCU / HMI (= v2.0 page 6)
    "L4": (7, 110, 900), "U11": (7, 270, 890), "C7": (7, 110, 760), "C_A8": (7, 250, 760),
    "C_A10": (7, 390, 760), "C_A11": (7, 110, 620), "C_A12": (7, 250, 620),
    "D14": (7, 420, 620), "C_D1": (7, 560, 620), "C_D2": (7, 700, 620), "C_D3": (7, 840, 620),
    "U1": (7, 1090, 660),
    "J3": (7, 1330, 900), "J4": (7, 1330, 780), "J5": (7, 1330, 660),
    "K1": (7, 1480, 900), "K2": (7, 1480, 780),
    "RL10": (7, 1330, 500), "D10": (7, 1470, 500), "RL11": (7, 1330, 390), "D11": (7, 1470, 390),
}
assert set(PLACE) == set(ITEMS), (set(PLACE) ^ set(ITEMS))

# per-part layout options
OPTS = {
    "U5": {"stub": {"1": 10, "4": 10, "8": 10, "14": 10}, "flagRot": {"2": 180}},
    "U6": {"stub": {"1": 10, "8": 10, "5": 20}},
    "U7": {"forceLabel": ["5", "6", "7"], "stub": {"2": 30, "3": 55, "4": 10, "5": 35, "6": 10, "7": 35, "8": 60}},  # TSSOP-8 pins 5-8 all on the right: plain net labels staggered in x for 5V_SEC (5) + GND (6,7) so no graphics overlap
    "L2": {"rot": 180},  # new symbol has pin1 on the right; rotate 180 so 1=VBUS stays on the left (reading order)
    "RS4": {"stub": {"1": 5}},  # shorten RS4 pin1 I_SENSE label stub to free space left of RS4 for U7-5 5V_SEC
    "U11": {"stub": {"2": 70, "1": 20, "3": 20}},
    "PS1": {"stub": {"1": 20, "2": 30, "4": 15, "6": 50}},
    "U9": {"stub": {"2": 70}},
    "U1": {"stub": {"19": 40, "39": 55, "40": 85}, "forceLabel": ["20", "38"]},
    "J3": {"stub": {"3": 40, "4": 20}},
    "J4": {"stub": {"3": 70, "4": 20}},
    "J5": {"stub": {"2": 60, "1": 20, "3": 20, "4": 20}},
    "Q7": {"bend": ["3"]},
    "Q5": {"bend": ["3"]},
    "Q6": {"bend": ["3"]},
    "C_BKIN": {"flagRot": {"2": 180}, "bend": ["1"]},
}

# pin-number keyed nets (pin numbers from probe_*_lib.json; T1 = custom 10-pin symbol)
NETS_SRC = r"""
J1  1=VIN 2=PGND
F1  1=VIN 2=VIN_F
TVS1 1=VIN_F 2=PGND
Q7  1=Q7_G 2=VIN_F 3=VIN_PROT
D12 1=VIN_PROT 2=Q7_G
RQ7G 1=Q7_G 2=PGND
C0  1=VIN_PROT 2=PGND
C0B 1=VIN_PROT 2=PGND
C8  1=VIN_PROT 2=PGND
C_A7 1=VIN_PROT 2=PGND
PS1 1=VIN_PROT 2=PGND 4=GND 6=12V_RAW
C1  1=VBUS 2=GND
L2  1=VBUS 2=SW_BOOST
Q5  1=G5 2=SW_BOOST 3=GND
RG5 1=DRV_BOOST 2=G5
RGS5 1=G5 2=GND
D5  1=VBOOST 2=SW_BOOST
C2  1=VBOOST 2=GND
C2B 1=VBOOST 2=GND
R4  1=VBOOST 2=GND
U6  2=PWM_BOOST 3=GND 4=GND 6=12V_SEC 7=DRV_BOOST
RBP1 1=PWM_BOOST 2=GND
C_DEC_U6 1=12V_SEC 2=GND
L3  1=SW_BUCK 2=VOUT_F
Q6  1=G6 2=VBOOST 3=SW_BUCK
D6  1=SW_BUCK 2=GND
C6  1=BST_BUCK 2=SW_BUCK
U5  2=GND 3=12V_SEC 5=SW_BUCK 6=BST_BUCK 7=DRV_BUCK 9=3V3 10=PWM_BUCK 11=SD_BUCK 12=GND 13=GND
RG6 1=DRV_BUCK 2=G6
RGS6 1=G6 2=SW_BUCK
RSD3 1=GND 2=SD_BUCK
RIN3 1=PWM_BUCK 2=GND
D9  1=12V_SEC 2=BST_BUCK
C_DEC_U5 1=12V_SEC 2=GND
C3  1=VOUT_F 2=GND
C3B 1=VOUT_F 2=GND
C3C 1=VOUT_F 2=GND
C3D 1=VOUT_F 2=GND
Rsh 1=VOUT_F 2=VOUT
F2  1=VOUT 2=VOUT_TERM
J2  1=VOUT_TERM 2=GND
R5  1=VOUT 2=GND
U7  2=VOUT_F 3=VOUT 4=GND 5=5V_SEC 6=GND 7=GND 8=I_SENSE
RS4 1=I_SENSE 2=IOUT_ADC
C34 1=IOUT_ADC 2=GND
C_DEC_U7 1=5V_SEC 2=GND
C_DEC_U8 1=5V_SEC 2=GND
U8  1=BKIN 2=IOUT_ADC 3=OCP_TH 4=GND 5=OVP_REF 6=VOUT_ADC 7=BKIN 8=5V_SEC
R10 1=3V3 2=OVP_REF
R11 1=OVP_REF 2=GND
RP1 1=3V3 2=OCP_TH 3=GND
C_OCP 1=OCP_TH 2=GND
R_OCP 1=3V3 2=BKIN
C_BKIN 1=BKIN 2=GND
R1  1=VOUT 2=VOUT_DIV
R6  1=VOUT_DIV 2=GND
RS1 1=VOUT_DIV 2=VOUT_ADC
C31 1=VOUT_ADC 2=GND
R2  1=VBUS 2=VBUS_DIV
R7  1=VBUS_DIV 2=GND
RS2 1=VBUS_DIV 2=VBUS_ADC
C32 1=VBUS_ADC 2=GND
R3  1=VBOOST 2=VBOOST_DIV
R8  1=VBOOST_DIV 2=GND
RS3 1=VBOOST_DIV 2=VBOOST_ADC
C33 1=VBOOST_ADC 2=GND
L4  1=12V_RAW 2=12V_SEC
U11 1=12V_SEC 2=GND 3=5V_SEC
C7  1=12V_SEC 2=GND
C_A8 1=12V_SEC 2=GND
C_A10 1=12V_SEC 2=GND
C_A11 1=5V_SEC 2=GND
C_A12 1=5V_SEC 2=GND
D14 1=5V_MCU 2=5V_SEC
C_D1 1=5V_MCU 2=GND
C_D2 1=3V3 2=GND
C_D3 1=3V3 2=GND
J3  3=GND 4=3V3
J4  1=USART2_TX 2=USART2_RX 3=GND 4=5V_SEC
J5  1=3V3 2=GND 3=OLED_SCL 4=OLED_SDA
K1  1=KEY_SET 2=GND
K2  1=NRST 2=GND
RL10 1=3V3 2=LED10_A
D10 1=LED10_A 2=GND
RL11 1=PC13 2=LED11_A
D11 1=LED11_A 2=GND
U1  1=BKIN 2=BKIN 7=PWM_BUCK 8=PWM_BOOST 14=OLED_SCL 15=OLED_SDA 18=5V_MCU 19=GND 20=3V3 22=PC13 25=VOUT_ADC 26=IOUT_ADC 27=USART2_TX 28=USART2_RX 29=VBUS_ADC 30=VBOOST_ADC 33=KEY_SET 37=NRST 38=3V3 39=GND 40=GND
T1  1=SW_FLY 3=VIN_PROT 6=GND 7=GND 9=SEC_A 10=SEC_A
Q1  1=GATE_FLY 2=SW_FLY 3=CS_FLY
R_CS1 1=CS_FLY 2=CS_MID
R_CS2 1=CS_MID 2=PGND
R_G  1=DRV_FLY 2=GATE_FLY
RGS_F 1=GATE_FLY 2=CS_FLY
R_CSF 1=CS_FLY 2=CS_PIN
C_CS 1=CS_PIN 2=PGND
D_RCD 1=CLAMP 2=SW_FLY
C_RCD 1=CLAMP 2=VIN_PROT
R_RCD1 1=CLAMP 2=VIN_PROT
R_RCD2 1=CLAMP 2=VIN_PROT
R_RCD3 1=CLAMP 2=VIN_PROT
R_RCD4 1=CLAMP 2=VIN_PROT
D1  1=REC_P 2=SEC_A
D2  1=REC_P 2=SEC_A
C_RECP 1=REC_P 2=GND
L1  1=REC_P 2=VBUS
R_BLEED 1=VBUS 2=GND
U2  1=UC_COMP 2=PGND 3=CS_PIN 4=UC_RTCT 5=PGND 6=DRV_FLY 7=12V_PRI 8=UC_VREF
R_RT 1=UC_VREF 2=UC_RTCT
C_CT 1=UC_RTCT 2=PGND
C_VREF 1=UC_VREF 2=PGND
C_VCC 1=12V_PRI 2=PGND
C_VCC2 1=12V_PRI 2=PGND
R_COMP 1=UC_COMP 2=COMP_MID
C_COMP 1=COMP_MID 2=PGND
U3  1=OPTO_K 2=FB_REF 3=GND
R_FBU 1=VBUS 2=FB_REF
R_FBL 1=FB_REF 2=GND
R_TL 1=OPTO_K 2=TL_MID
C_TL 1=TL_MID 2=FB_REF
C_HF 1=OPTO_K 2=FB_REF
R_BIAS 1=VBUS 2=OPTO_K
U4  1=OPTO_A 2=OPTO_K 3=PGND 4=UC_COMP
R_LED 1=VBUS 2=OPTO_A
U9  1=VIN_U9 2=PGND 3=12V_PRI
R9  1=VIN_PROT 2=VIN_U9
TVS6 1=VIN_U9 2=PGND
C_A1 1=VIN_U9 2=PGND
C_A3 1=VIN_U9 2=PGND
C_A2 1=12V_PRI 2=PGND
"""

NETS: dict[str, dict[str, str]] = {}
for ln in NETS_SRC.strip().splitlines():
    toks = ln.split()
    des = toks[0]
    d = {}
    for kv in toks[1:]:
        k, v = kv.split("=")
        d[k] = v
    NETS[des] = d
assert set(NETS) == set(ITEMS), (set(NETS) ^ set(ITEMS))

# validate pin numbers against probed symbol pins; compute NC
NC = []
for des, it in ITEMS.items():
    pins = dev_pins(it["final_lcsc"])
    pnums = {p["n"] for p in pins}
    netpins = set(NETS[des])
    bad = netpins - pnums
    assert not bad, (des, bad, sorted(pnums))
    for p in pins:
        if p["n"] not in netpins:
            NC.append(f"{des}.{p['n']}({p['nm']})")

ALL_NETS: dict[str, set[str]] = {}
for des, d in NETS.items():
    for pn, net in d.items():
        ALL_NETS.setdefault(net, set()).add(f"{des}-{pn}")
PIN_TOTAL = sum(len(v) for v in NETS.values())
single = [n for n, s in ALL_NETS.items() if len(s) < 2]
assert not single, single
N_PARTS, N_NETS, N_PINS, N_NC = len(ITEMS), len(ALL_NETS), PIN_TOTAL, len(NC)
print(f"parts={N_PARTS} nets={N_NETS} pin_conn={N_PINS} nc={N_NC}")
print("single-pin nets:", single)
print("NC:", ", ".join(NC))

# ---- page decorations ------------------------------------------------------
COMMON_FOOT = [
    "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；",
    "② v4.3 / ECO-018：电路拓扑、取值、网络与 v4.1 完全一致，仅 13 个位号替换为立创现货料号——D1/D2/D5/D6/D_RCD C15874（SS310 MDD，SMA）、R_RT C23212（6.8k 0603）、C31/C32/C33 C1589（10nF Samsung）、L4 C167967（10µH cjiang 5×5）、PS1 C2992384（YLPTEC B2412S-2WR3）、U7 C544529（INA240A2QPWRQ1 TSSOP-8，脚号重排，增益 50/2.5V/A 不变）、L2 C53190548（1mH 5A 插件 D=13mm）；T1 仍为工程库自定义件 POE40Q-24ED C39327599；输出包络 14W 连续（15W 短时）；",
    f"③ {N_PARTS} 器件 / {N_NETS} 网络 / {N_PINS} 引脚连接 / {N_NC} NC（均已加 No-Connect 标记）；详细导读 docs/35-原理图v4.3导读.md，预览 hardware/eda/main_power_v42/preview/。",
]
TITLES = {
    0: "主电源 24V 隔离宽输出数控电源（0.5–55V / 0–1A / 14W 连续 · 15W 短时）— v4.3 系统框图与封面（ECO-018：现货料号替换，电路/取值/网络同 v4.1；POE40Q-24ED 单管反激 + UC3843 + TL431/PC817；C_RECP π 滤波 + 补偿网络 + R_BIAS）",
    1: "01 输入保护（Input Protection & Reverse Polarity）",
    2: "02 反激原边（Flyback Primary：T1 POE40Q-24ED · Q1 IRF540N · UC3843 U2 · RCD · R_COMP/C_COMP 补偿 · 初级偏置 U9 · PS1 YLPTEC）",
    3: "03 反激副边与反馈（Flyback Secondary & Feedback：D1/D2 SS310 · C_RECP + L1/C1 π 滤波 · TL431 U3 + R_TL/C_TL/C_HF/R_BIAS · PC817 U4）",
    4: "04 Boost 升压级（Vbus 21.2V → VBOOST 65V 可设 30–65V；14W 连续 / 15W 短时）",
    5: "05 Buck 降压与输出（VBOOST → VOUT 0.5–55V / 0–1A / 14W 连续 · 15W 短时）",
    6: "06 采样保护（Sense & Hardware Protection：U7 INA240A2QPWRQ1 TSSOP-8 电流采样 / 电压 / OCP / OVP）",
    7: "07 辅助电源与 MCU/人机接口（12V_SEC / 5V_SEC / Blue Pill / 接口）",
}

BOXES = {
    "01_Input_Protection": [
        {"x": 50, "y": 740, "w": 1300, "h": 290, "title": "A. 输入接口 / 保险丝座 / TVS / P-MOS 防反接",
         "notes": ["J1 输入 24V/5A（VIN 22–26V）；F1 = 5×20mm 保险丝座 C206887（Littelfuse 64600001003，250V/6.3A 支座型；内装 2A/250V 慢断玻璃管 C142702，BOM 列 F1-FUSE 配件、不上板）；TVS1 SMBJ28A 单向 28V 截止（VIN_F 对 PGND）",
                   "Q7 AOD4185 P-MOS 防反接（D=VIN_F → S=VIN_PROT）；D12 BZT52C12 栅源 12V 钳位；RQ7G 10k 栅极下拉至 PGND"],
         "bottom": ["读图：VIN → F1（保险丝座）→ VIN_F → TVS1 钳位 → Q7 → VIN_PROT（→ 02 页 T1-3 / R9 / PS1-1 与本页去耦）"]},
        {"x": 50, "y": 470, "w": 1300, "h": 200, "title": "B. 输入储能 / 去耦（VIN_PROT ↔ PGND）",
         "notes": ["C0 220µF/50V 固态 + C0B 100nF + C_A7 100nF（0603）+ C8 10µF/50V（1206），紧靠 T1 原边输入、U9 偏置与 Q7 源极"],
         "bottom": ["C0 承担低频储能与反激脉冲输入纹波电流；C0B/C_A7/C8 为高频去耦"]},
    ],
    "02_Flyback_Primary": [
        {"x": 50, "y": 640, "w": 1440, "h": 435, "title": "A. 反激原边功率级（T1 POE40Q-24ED · Q1 IRF540N 低边开关 · RCD 吸收 · R_CS 电流采样）",
         "notes": ["T1 POE40Q-24ED（Coilcraft 40W PoE 反激，Lm 27.8µH，Lk≤0.14µH，Isat 3.7A，1:1:0.5，1500Vrms，SMD-10P）：1(dot)=SW_FLY←Q1-D，3=VIN_PROT，9/10(dot)=SEC_A→03 页 D1/D2 阳极，6/7=GND，2/4/5/8=NC",
                   "Q1 IRF540N：G=GATE_FLY←R_G 10Ω←DRV_FLY(U2-6)，D=SW_FLY，S=CS_FLY→R_CS1+R_CS2 2×0.15Ω 串联→PGND（0.30Ω，限流 3.33A）；RGS_F 10k 栅-源",
                   "RCD 吸收：D_RCD SS310（A=SW_FLY，K=CLAMP）+ C_RCD 22nF/100V + R_RCD1–4 4×4.7k/1W 并联（1.175k/4W，τ≈25.8µs；CLAMP↔VIN_PROT）",
                   "电流检测：R_CSF 1k（CS_FLY→CS_PIN）+ C_CS 100pF（CS_PIN→PGND）→ U2-3 Isense；峰值 2.77–2.91A（Isat 3.7A 的 75–79%）"],
         "bottom": []},
        {"x": 50, "y": 440, "w": 1440, "h": 190, "title": "B. UC3843 电流模式控制器 U2（RT/CT 振荡 253kHz · COMP 补偿 R_COMP 1k + C_COMP 4.7µF · VREF/VCC 去耦）",
         "notes": ["U2：1=COMP←UC_COMP（U4-4 光耦拉低；R_COMP 1kΩ 串 C_COMP 4.7µF/16V 到 PGND，即 UC_COMP→COMP_MID→PGND，替代 v4.0 的 C_COMP 10nF；与 03 页 R_TL/C_TL/C_HF 组成单积分+零极点补偿，ECO-016 P2），2=VFB→PGND，3=Isense←CS_PIN，4=RT/CT←R_RT 6.8k(U2-8 VREF)+C_CT 1nF(PGND)",
                   "U2：5=GND→PGND，6=OUT→DRV_FLY→R_G→Q1-G，7=VCC→12V_PRI（C_VCC 100nF + C_VCC2 10µF），8=VREF→UC_VREF（C_VREF 100nF）；f≈1.72/(RT·CT)≈253kHz，D<0.5 无需斜率补偿；14W 连续（15W 短时）输出包络下 22V/Lm_min 原始峰值 2.86A（77% Isat）"],
         "bottom": []},
        {"x": 50, "y": 230, "w": 1440, "h": 200, "title": "C. 初级偏置 12V_PRI（U9 78M12 + R9 22Ω + TVS6 SMAJ26A）与隔离辅助电源 PS1",
         "notes": ["U9 78M12：1=IN←VIN_U9，2=GND→PGND，3=OUT→12V_PRI（供 U2-7、U4 初级侧，负载≈0.6W 需铺铜）；R9 22Ω/1W 限流 + TVS6 SMAJ26A 钳位 + C_A1/C_A3 100nF → 12V_PRI 由 C_A2 10µF 储能",
                   "PS1 B2412S-2WR3（YLPTEC 易川 C2992384，ECO-018 替代金升阳 C970829，2W 隔离 1.5kVrms）：1=Vin←VIN_PROT，2=GND→PGND（初级侧）；4=0V→GND，6=+VO→12V_RAW → 07 页 L4 → 12V_SEC → U11 78M05 → 5V_SEC（首件核对克隆件脚位/极性）"],
         "bottom": []},
    ],
    "03_Flyback_Secondary": [
        {"x": 50, "y": 840, "w": 1430, "h": 230, "title": "A. 副边整流与 π 滤波输出（T1-9/10 → D1∥D2 → REC_P → C_RECP + L1 → VBUS → C1 / R_BLEED）",
         "notes": ["T1 副边两绕组并联：9/10(dot)=SEC_A（两同名端相连，02 页 T1 侧短接为同一网络），6/7=GND（次级地）；D1/D2 SS310 并联整流（A=SEC_A，K=REC_P），Vr=26+21.2+0.5≈47.7V≪100V",
                   "C_RECP 470µF/35V 固态（C46550472，与 C1 同料）接 REC_P→GND，与 L1 220µH 3A + C1 470µF 构成 π 滤波（ECO-016 P1：原 REC_P 无电容致关断电流无去路/Vds 159V；加 C_RECP 后 Vbus 21.14–21.23V、Vds≤60.1V）；R_BLEED 4.7k/1W 为最小负载（≈4.5mA）",
                   "Vbus 设定 21.2V（TL431：2.495×(1+16.5k/2.2k)=21.21V）；14W 连续（15W 短时）输出包络对应反激母线 ≈15.0–16.0W；Vbus 24V 包络下 D=0.474@24V（D<0.5 全输入范围，无需斜率补偿）"],
         "bottom": []},
        {"x": 50, "y": 450, "w": 1430, "h": 370, "title": "B. 电压反馈与隔离（TL431 U3 + PC817C U4：VBUS 采样 → OPTO_K/A → COMP；R_TL+C_TL / C_HF / R_BIAS 补偿）",
         "notes": ["分压：R_FBU 16.5k（VBUS→FB_REF）+ R_FBL 2.2k（FB_REF→GND）→ FB_REF≈2.495V 时 VBUS=21.21V；U3 TL431：1=CATHODE→OPTO_K，2=REF→FB_REF，3=ANODE→GND",
                   "补偿（ECO-016 P2 / ECO-017）：R_TL 47k（OPTO_K→TL_MID）串 C_TL 100nF（TL_MID→FB_REF）；C_HF 4.7nF 直接跨 OPTO_K–FB_REF；R_BIAS 3.3k 0805 由 VBUS→OPTO_K 提供 TL431 阴极偏置（Ik 最小 1.03mA≥1mA，CTR 150–350% 稳定）",
                   "U4 PC817C：1=AN→OPTO_A（R_LED 4.7k←VBUS，R_BIAS 分流后 I_LED≈0.2–0.7mA），2=CAT→OPTO_K，3=EMI→PGND（初级保护地），4=COL→UC_COMP（拉低 U2-1 COMP；02 页 R_COMP 1k+C_COMP 4.7µF→PGND）",
                   "环路（LTspice 开关级）：Vbus 21.15–21.37V（22/24/26V、0.1–0.892A、CTR 150–350%）；COMP 1.95–4.29V 不顶轨；fsw≈252.8kHz；光耦 CTR 离散，补偿参数需 EVT 实测整定"],
         "bottom": []},
        {"x": 50, "y": 240, "w": 1430, "h": 190, "title": "C. 反激级设计注记（ECO-015/016/017 定稿参数 · 开关级 LTspice 仿真已 PASS）",
         "notes": ["工作点：VIN 22–26V，f≈253kHz，D=0.497@22V / 0.474@24V / 0.454@26V；14W 连续（15W 短时）包络：22V/Lm_min 原始 Ipk 2.86A@14W（77% Isat）、3.43A@15W（93%）；限流 1.0V/0.30Ω=3.33A（R_CS 0.30Ω 不变）",
                   "应力：RCD 钳位 V_R≈13V → Vds≈56–60V（IRF540N 100V 余量 >40V）；P_leak≈0.15W（Lk≤0.14µH）；D1/D2 Is_pk≈2.9A，Is_rms≈1.48A 总（每绕组 0.74A）；P_RCD 0.44–0.85W（4 颗各 ≤0.21W，EVT 实测温升）",
                   "读图顺序：T1-9/10 → SEC_A → D1/D2 → REC_P → C_RECP→GND + L1 → VBUS →（04 页 Boost / R2 采样 / 本页反馈与 R_BLEED）→ C1 → GND；GND 为次级参考地（与 PGND 隔离，仅 T1/U4/PS1 跨带）"],
         "bottom": []},
    ],
    "04_Boost_Stage": [
        {"x": 50, "y": 710, "w": 1300, "h": 320, "title": "A. Boost 功率级（Vbus 21.2V → VBOOST 默认 65V，可设 30–65V；14W 连续 / 15W 短时包络）",
         "notes": ["L2 1.0mH ±20% 5A DCR 80mΩ 插件 D=13mm（PROD Tech PDMTAT3321-102MLG，C53190548；ECO-018 替代原 33mm 环形 C51484194，封装变更）；Q5 IRF540N 低边开关；D5 SS310（MDD C15874）续流；C2 220µF/100V + C2B 10µF/100V；R4 22k/1W 泄放",
                   "SW_BOOST 节点 = L2-2 / Q5-D / D5-A；VBOOST = D5-K，供 05 页 Buck（Q6-D）与 06 页 R3 分压采样"],
         "bottom": ["能量传输：Vbus → L2 →（Q5 导通储能 / 关断经 D5 释能）→ VBOOST"]},
        {"x": 50, "y": 500, "w": 1300, "h": 190, "title": "B. Boost 低边驱动（U6 TC4427 双路驱动，仅用 OUTA）",
         "notes": ["U6：2=INA←PWM_BOOST（U1-8，RBP1 10k 下拉默认关断）；3=GND，4=INB 接 GND；6=VDD←12V_SEC；7=OUTA→DRV_BOOST→RG5 10Ω→G5→Q5-G；RGS5 10k 栅-源偏置"],
         "bottom": ["U6 的 1/5/8 脚（NC / OUTB）悬空并加 No-Connect 标记"]},
    ],
    "05_Buck_Output": [
        {"x": 50, "y": 790, "w": 1400, "h": 240, "title": "A. Buck 开关级与输出（VBOOST → Q6 / L3 / D6 → VOUT_F → Rsh → F2 → J2）",
         "notes": ["Q6 IRF540N 高边开关；L3 2.0mH 立创现货 XR106125T202MV1L-2S（C52128410）；D6 SS310 续流；Rsh 0.05Ω 采样（VOUT_F→VOUT）；F2 PTC 60V/2.0A；R5 10k/1W 泄放"],
         "bottom": ["J2-1=VOUT_TERM，J2-2=GND；读图：VOUT_F（L3-2）→ Rsh → VOUT（反馈/保护取样点）→ F2 → VOUT_TERM → J2"]},
        {"x": 50, "y": 600, "w": 1400, "h": 175, "title": "B. 输出电容组与自举（VOUT_F ↔ GND）",
         "notes": ["C3 220µF/100V（D16×25）+ C3B/C3C 10µF/100V 插件 + C3D 100nF/100V 0805 紧靠 VOUT_F；C6 1µF 0603 自举（BST_BUCK↔SW_BUCK），D9 1N4148 自举二极管（12V_SEC→BST_BUCK）"],
         "bottom": []},
        {"x": 50, "y": 360, "w": 1400, "h": 225, "title": "C. Buck 高边驱动 U5（IR2110PBF，仅用 HO 通道）",
         "notes": ["U5：3=VCC←12V_SEC；9=VDD←3V3；2=COM、12=LIN、13=VSS→GND；10=HIN←PWM_BUCK；11=SD←SD_BUCK（RSD3 10k 下拉到 GND，SD=0 使能）；5=VS←SW_BUCK；6=VB←BST_BUCK；7=HO→DRV_BUCK→RG6 10Ω→G6→Q6-G；RGS6 10k 栅-源；RIN3 10k 下拉"],
         "bottom": ["U5 的 1=LO、4/8/14=NC 悬空并加 No-Connect 标记（SD 已改下拉，ECO-005 E5-01）"]},
    ],
    "06_Sense_Protection": [
        {"x": 50, "y": 720, "w": 1400, "h": 310, "title": "A. 电压分压采样（Vout / Vbus / Vboost / 初版同名网络复用 → ADC）",
         "notes": ["Vout：R1 100k / R6 5.1k → VOUT_DIV，RS1 100Ω + C31 10nF → VOUT_ADC（U1-25 / U8-5）；Vbus：R2 100k / R7 10k → VBUS_ADC（U1-29）；Vboost：R3 100k / R8 4.3k → VBOOST_ADC（U1-30）",
                   "三路均为 0603 ±1% 阻容（ECO-012 0603 化，参数不变；C31–C33 换 Samsung CL10B103KB8NNNC C1589，ECO-018）"],
         "bottom": []},
        {"x": 50, "y": 540, "w": 1250, "h": 165, "title": "B. 电流采样（U7 INA240A2QPWRQ1，TSSOP-8，增益 50，5V_SEC 供电）",
         "notes": ["U7：2=IN+←VOUT_F（Rsh 前），3=IN−←VOUT（Rsh 后），4=GND、6=REF2、7=REF1→GND，5=VS←5V_SEC，8=OUT→I_SENSE→RS4 100Ω+C34 1nF→IOUT_ADC（U1-26 / U8-3）；1=NC（TSSOP-8 脚号按 TI 表 6-1，ECO-018 替代 SOIC-8 C2060768）"],
         "bottom": []},
        {"x": 50, "y": 320, "w": 1250, "h": 205, "title": "C. 硬件 OCP / OVP（U8 LM393 双路开漏线与 → BKIN，U1 TIM1 封波）",
         "notes": ["OCP：IOUT_ADC(U8-3) vs OCP_TH(U8-2，RP1 3296W-103 10k 可调 + C_OCP 100nF，3V3 基准) → U8-1 拉低 BKIN；OVP：VOUT_ADC(U8-5) vs OVP_REF(U8-6，R10 1.74k/R11 10k → 2.811V) → U8-7 拉低 BKIN；R_OCP 10k 上拉 3V3；C_BKIN 100pF 靠 U8-1"],
         "bottom": []},
    ],
    "07_Aux_MCU_HMI": [
        {"x": 50, "y": 560, "w": 900, "h": 470, "title": "A. 次级辅助电源与去耦（12V_SEC / 5V_SEC / 5V_MCU / 3V3）",
         "notes": ["L4 10µH ±20% 5×5 屏蔽（cjiang FNR5040S100MT，C167967；ECO-018 替代顺络 C84608）+ U11 78M05：12V_RAW（02 页 PS1-6）→ 12V_SEC → 5V_SEC；C7/C_A8/C_A10 10µF+100nF 去耦 12V_SEC；C_A11/C_A12 去耦 5V_SEC",
                   "D14 SS36（SMA）：A=5V_SEC，K=5V_MCU 防倒灌；C_D1 100nF 去耦 5V_MCU（U1-18）；C_D2 100nF + C_D3 10µF 去耦 3V3（U1-20/38）；U11-2=GND"],
         "bottom": []},
        {"x": 960, "y": 330, "w": 590, "h": 690, "title": "B. MCU 核心板 U1（Blue Pill 40P，H1/H2 两排 1×20P 母座插装）与接口/人机",
         "notes": ["U1 引脚：1/2=PB12/PB13→BKIN（硬件封波）；7=PA10→PWM_BUCK（U5-10）；8=PA11→PWM_BOOST（U6-2）；14/15=PB6/PB7→OLED_SCL/SDA",
                   "18=+5V←5V_MCU（D14 防倒灌）；19/39/40=GND；20/38=+3.3V→3V3；22=PC13→RL11 1k→LED11_A（D11 绿）；25=PA0→VOUT_ADC；26=PA1→IOUT_ADC",
                   "27/28=PA2/PA3→USART2_TX/RX（J4）；29/30=PA4/PA5→VBUS_ADC/VBOOST_ADC；33=PB0→KEY_SET（K1）；37=RESET→NRST（K2）；其余未用 IO 悬空并加 No-Connect"],
         "bottom": ["J3：3=GND，4=3V3（1/2 脚 NC）；J4：1/2=USART2，3=GND，4=5V_SEC；J5：1=3V3，2=GND，3/4=OLED I²C；D10 红（3V3→RL10 1k→LED10_A）"]},
    ],
}

TEXTS = {
    0: [
        [60, 1120, "主电源 24V 隔离宽输出数控电源（0.5–55V / 0–1A / 14W 连续 · 15W 短时）— v4.3 系统框图（ECO-018：现货料号替换；电路拓扑/取值/网络与 v4.1 完全一致）"],
        [60, 1092, f"Schematic_main_power · 8 页（00–07）· {N_PARTS} 器件（v4.1 电路不变，13 个位号换现货料号）· {N_NETS} 网络 · {N_PINS} 引脚连接 · {N_NC} NC · DRC 0 error / 0 warning"],
        [60, 196, "版本 v4.3（ECO-018 立创现货替换：D1/D2/D5/D6/D_RCD → C15874 SS310 MDD；R_RT → C23212 6.8k 0603；C31–C33 → C1589 10nF Samsung；L4 → C167967 10µH cjiang 5×5；PS1 → C2992384 YLPTEC B2412S-2WR3；U7 → C544529 INA240A2QPWRQ1 TSSOP-8（脚号按 TI 表 6-1 重排，增益 50/2.5V/A 不变）；L2 → C53190548 1mH 5A 插件 D=13mm；T1 仍为 POE40Q-24ED C39327599；其余同 v4.1）"],
        [60, 174, f"自检：DRC 0 error / 0 warn（ATTRMATCHCODE 0、CHECKFLOATPIN 0，NC 脚均已加 No-Connect）；网表 {N_PARTS} 器件 / {N_NETS} 网 / {N_PINS} 脚；BOM v4.3 {N_PARTS}/{N_PARTS} 实产对账"],
        [60, 152, "预览：hardware/eda/main_power_v42/preview/00_Block_Diagram.png … 07_Aux_MCU_HMI.png｜生成：tools/eda/main_power/gen_main_power_v43.js｜导读：docs/35-原理图v4.3导读.md"],
    ],
    1: [
        [900, 990, "读图顺序（信号流）："], [900, 972, "VIN（J1）→ F1（保险丝座）→ VIN_F → TVS1 对 PGND 钳位"],
        [900, 954, "→ Q7（P-MOS 防反接）→ VIN_PROT → 02 页 T1-3 / R9 / PS1-1"],
        [900, 936, "Q7 栅极：RQ7G 10k 下拉 PGND；D12 12V 钳位"],
        [900, 918, "VIN_PROT 去向：T1-3、R9-1、PS1-1、C0/C0B/C8/C_A7 去耦"],
        [900, 640, "本页参数：F1 保险丝座 64600001003（C206887）+ 保险管 C142702 2A/250V 慢断；TVS1 SMBJ28A（C178227）；"], [900, 624, "Q7 AOD4185（C400894）；D12 BZT52C12（C541639）"],
    ],
    2: [
        [1240, 610, "T1 引脚（10P，左 1–5 / 右 10–6）"], [1240, 594, "1(dot)=SW_FLY  2=NC  3=VIN_PROT  4=NC  5=NC"],
        [1240, 578, "10(dot)=SEC_A  9(dot)=SEC_A  8=NC  7=GND  6=GND"],
        [1240, 500, "隔离边界（PCB）：T1 原边 PGND ↔ 副边 GND；PS1 隔离辅助（YLPTEC C2992384：VIN_PROT/PGND→12V_RAW/GND）"],
    ],
    3: [
        [1060, 800, "读图：T1-9/10（02 页）→ SEC_A → D1∥D2 → REC_P → C_RECP + L1 → VBUS → C1 / R_BLEED"],
        [1060, 784, "→ 04 页 Boost；VBUS → R_BIAS 3.3k→OPTO_K、R_LED 4.7k→OPTO_A；VBUS → R_FBU/R_FBL → FB_REF → U3"],
        [1060, 768, "补偿：R_TL 47k+C_TL 100nF 串（OPTO_K→TL_MID→FB_REF）；C_HF 4.7nF 跨 OPTO_K–FB_REF"],
        [1060, 752, "U3-1→U4-2(CAT)；U4-4(COL)→UC_COMP（02 页 R_COMP 1k→COMP_MID，C_COMP 4.7µF→PGND）；U4-3→PGND"],
    ],
    4: [
        [1060, 968, "读图：L2-1←VBUS 21.2V；L2-2 = SW_BOOST = Q5-D = D5-A"],
        [1060, 952, "D5-K = VBOOST → C2/C2B/R4 → 05 页 Q6-D 与 06 页 R3"],
        [1060, 936, "Q5：G5←RG5 10Ω←DRV_BOOST←U6-7(OUTA)；RGS5 10k 栅-源"],
        [1060, 920, "PWM_BOOST←U1-8(PA11)；RBP1 10k 下拉；U6 12V_SEC 供电"],
        [980, 610, "关键节点电流（14W 连续包络）：Vbus 侧 ≈0.72A，Vboost 65V 侧 ≈0.22A"],
        [980, 594, "L2：1.0mH ±20% 5A DCR 80mΩ 插件 D=13mm（C53190548，PROD Tech PDMTAT3321-102MLG）"],
    ],
    5: [
        [1120, 990, "读图：VBOOST → Q6（高边）→ SW_BUCK → L3 → VOUT_F"],
        [1120, 974, "→ Rsh 0.05Ω → VOUT → F2 PTC → VOUT_TERM → J2"],
        [1120, 958, "Q6 栅极：G6←RG6 10Ω←DRV_BUCK←U5-7；RGS6 10k 栅-源"],
        [1120, 942, "自举：12V_SEC → D9 → BST_BUCK → C6 1µF（随 SW_BUCK 浮动）"],
        [1120, 560, "L3：2.0mH ±20% 5A/Isat 8A 插件（C52128410，32×28×12mm）"],
        [1120, 544, "C3 220µF/100V（C150382，D16×25）；Rsh 0.05Ω 1W 2512（C5127854）"],
        [1120, 528, "F2 PTC 60V/2.0A 2920（C49326266）；J2 DB2EVC-5.08-2P"],
    ],
    6: [
        [760, 300, "注：R1–R3/R6–R8/RS1–RS4/C31–C34 均为 0603 ±1%/X7R（ECO-012 0603 化，分压比与滤波时间常数保持不变）。"],
        [760, 284, "U7 INA240A2QPWRQ1（TSSOP-8，脚号按 TI 表 6-1，增益 50）、Rsh 0.05Ω → IOUT_ADC = 2.5V/A；U8 双路开漏输出线与至 BKIN，任一保护动作即硬件封波。"],
    ],
    7: [
        [60, 300, "注：J3 的 1/2 脚、U1 未用 IO、U5-1/4/8/14、U6-1/5/8、U7-1、T1-2/4/5/8 均已加 No-Connect 标记（DRC CHECKFLOATPIN = 0）。"],
        [60, 284, "U1 由 H1/H2 两排 1×20P 2.54mm 排母（XFCN PM254V-11-20-H85 C46595982，塑高 8.5mm）承接，核心板自备；D14 SS36 防 USB 5V 与 5V_SEC 互灌。"],
    ],
}

# block diagram page (page 0): stage boxes as framed blocks with titles/notes
BOXES["00_Block_Diagram"] = [
    {"x": 60, "y": 900, "w": 230, "h": 150, "title": "① 输入保护", "notes": ["J1 24V / 5A", "F1 5×20 座 + 2A 慢断管", "TVS1 SMBJ28A", "Q7 防反接 + D12"], "bottom": []},
    {"x": 320, "y": 900, "w": 230, "h": 150, "title": "② 反激隔离 T1", "notes": ["POE40Q-24ED 1:1:0.5", "Q1 IRF540N + RCD", "U2 UC3843 + R_COMP/C_COMP", "D1/D2 + C_RECP + L1/C1 π→21.2V"], "bottom": []},
    {"x": 580, "y": 900, "w": 230, "h": 150, "title": "③ Boost 升压", "notes": ["Vbus 21.2V → 65V", "L2 1.0mH + Q5 + D5", "U6 TC4427 驱动", "C2/C2B 220µF/10µF"], "bottom": []},
    {"x": 840, "y": 900, "w": 230, "h": 150, "title": "④ Buck 降压", "notes": ["65V → 0.5–55V", "Q6 + L3 2.0mH + D6", "U5 IR2110 驱动", "0–1A / 14W 连续（15W 短时）"], "bottom": []},
    {"x": 1100, "y": 900, "w": 230, "h": 150, "title": "⑤ 采样 / 保护", "notes": ["Rsh 0.05Ω + U7 INA240", "U8 LM393 OCP/OVP", "→ BKIN 硬件封波", "F2 PTC 60V/2A"], "bottom": []},
    {"x": 1360, "y": 900, "w": 190, "h": 150, "title": "⑥ 输出 J2", "notes": ["0.5–55V", "0–1A / 14W 连续", "VOUT_TERM"], "bottom": []},
    {"x": 60, "y": 660, "w": 350, "h": 190, "title": "辅助电源（隔离 2W + 初级偏置）", "notes": ["PS1 B2412S-2WR3 24V→12V 2W 隔离", "L4 10µH → 12V_SEC → U11 78M05 → 5V_SEC", "U9 78M12 + R9 22Ω + TVS6 → 12V_PRI", "D14 SS36 → 5V_MCU（防倒灌）"], "bottom": []},
    {"x": 450, "y": 660, "w": 450, "h": 190, "title": "MCU 核心板 U1（Blue Pill 40P）", "notes": ["STM32F103C8T6，H1/H2 两排 1×20P 母座", "TIM1 4 路 PWM：PA8–PA11（本版用 PA10/PA11）", "ADC：PA0/PA1/PA4/PA5；BKIN：PB12/PB13", "USART2 PA2/PA3；OLED PB6/PB7；KEY PB0"], "bottom": []},
    {"x": 940, "y": 660, "w": 300, "h": 190, "title": "人机接口", "notes": ["J3 调试/电源（3V3,GND）", "J4 串口（USART2 + 5V_SEC）", "J5 OLED I²C（3V3,GND,SCL,SDA）", "K1 SET / K2 NRST；D10 红 / D11 绿"], "bottom": []},
]
LINES = {
    "00_Block_Diagram": [
        [[290, 975], [320, 975]], [[550, 975], [580, 975]], [[810, 975], [840, 975]],
        [[1070, 975], [1100, 975]], [[1330, 975], [1360, 975]],
    ]
}

# ---- emit JS ---------------------------------------------------------------
parts_js = []
for des in sorted(ITEMS):
    it = ITEMS[des]
    pg, x, y = PLACE[des]
    # strip legacy placeholder LCSC ids from Spec_Note (same policy as make_gen_v20)
    note = it["value"].replace("（ECO-012：C5178523 客户端库缺", "（ECO-012：立创库可解析替换")
    note = note.replace("（原 C5178523", "（原料号").replace("C5178523", "原料号")
    o = {"d": des, "id": it["final_lcsc"], "note": note, "p": pg, "x": x, "y": y}
    if des == "T1":
        o["custom"] = True
    else:
        # DRC ATTRMATCHCODE fix: Name must resolve from Value (some library symbols carry a literal MPN as Name)
        other = dev_other(it["final_lcsc"])
        props = {}
        if other.get("Value") not in (None, ""):
            props["Name"] = "={Value}"
        if des == "D9":
            props["Name"] = "1N4148"
        if des == "D14":
            props["Value"] = "SS36"; props["Name"] = "={Value}"
        if props:
            o["props"] = props
    o.update(OPTS.get(des, {}))
    parts_js.append("  " + json.dumps(o, ensure_ascii=False))

tmpl = r'''// ============================================================================
// AI_EDA Main Power — v4.3 / ECO-018 (8 pages, 129 parts, 65 nets)
//   Generated by tools/eda/main_power/make_gen_v42.py — edit the tables there.
//   v4.1 circuit (ECO-016 + ECO-017) with ECO-018 in-stock LCSC swaps: C15874 (D1/D2/D5/D6/D_RCD),
//   C23212 (R_RT), C1589 (C31-C33), C167967 (L4), C2992384 (PS1), C544529 (U7, TSSOP-8 pin remap),
//   C53190548 (L2). T1 = project-library custom device POE40Q-24ED (C39327599) created
//   in-session by poe40q/_gen_create.js.
//   DRC fixes: library attributes inherited untouched (ATTRMATCHCODE=0),
//   long description in Spec_Note, NC pins marked via sch_SourcePin.setNoConnect.
// ============================================================================
const PAGE_NAMES = __PAGES__;
const report = { stages: [], warnings: [], errors: [], pages: [], placed: [], ncPins: [], noConnectMarked: [], collisions: [], labelCount: 0, flagCount: 0, wireCount: 0, textCount: 0, rectCount: 0, attrHidden: 0 };
const FLAG_TYPE = { GND: 'Ground', PGND: 'ProtectGround', '3V3': 'Power', '5V_SEC': 'Power', '12V_SEC': 'Power', '12V_RAW': 'Power', '12V_PRI': 'Power' };

await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let proj = null;
for (let i = 0; i < 50; i++) {
  try { proj = await eda.dmt_Project.getCurrentProjectInfo(); } catch (e) {}
  if (proj && proj.uuid) break;
  await new Promise(r => eda.sys_Timer.setTimeoutTimer('pw' + i, 400, r));
}
if (!proj || !proj.uuid) { report.errors.push('project not ready'); return report; }
await new Promise(r => eda.sys_Timer.setTimeoutTimer('init' + Math.random(), 1200, r));
let schs = [];
for (let i = 0; i < 20; i++) {
  try { schs = (await eda.dmt_Schematic.getAllSchematicsInfo()) || []; } catch (e) { schs = []; }
  if (schs.length) break;
  await new Promise(r => eda.sys_Timer.setTimeoutTimer('sw' + i, 400, r));
}
let schUuid;
if (schs.length) {
  schUuid = schs[0].uuid;
  for (const ex of schs.slice(1)) {
    try { const rr = await eda.dmt_Schematic.deleteSchematic(ex.uuid); report.warnings.push('delExtraSch ' + ex.name + ':' + rr); } catch (e) {}
  }
} else {
  schUuid = await eda.dmt_Schematic.createSchematic();
  report.stages.push({ createSchematic: schUuid });
}
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('d0' + Math.random(), 700, r));
let sch = null;
for (let i = 0; i < 25; i++) {
  try { sch = await eda.dmt_Schematic.getSchematicInfo(schUuid); } catch (e) { sch = null; }
  if (sch && sch.page && sch.page.length) break;
  await new Promise(r => eda.sys_Timer.setTimeoutTimer('si' + i, 300, r));
}
if (!sch || !sch.page) { report.errors.push('schematic info not available'); return report; }
report.initial = { uuid: schUuid, name: sch.name, pages: sch.page.map(p => p.name) };
for (let i = sch.page.length; i < PAGE_NAMES.length; i++) {
  const pu = await eda.dmt_Schematic.createSchematicPage(schUuid);
  if (!pu) report.errors.push('createSchematicPage failed #' + i);
  await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
}
if (sch.page.length > PAGE_NAMES.length) {
  for (const ex of sch.page.slice(PAGE_NAMES.length)) {
    try { await eda.dmt_Schematic.deleteSchematicPage(ex.uuid); } catch (e) {}
    await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
  }
}
await new Promise(r => eda.sys_Timer.setTimeoutTimer('pg' + Math.random(), 900, r));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
for (let i = 0; i < sch.page.length && i < PAGE_NAMES.length; i++) {
  try {
    const ok = await eda.dmt_Schematic.modifySchematicPageName(sch.page[i].uuid, PAGE_NAMES[i]);
    if (!ok) report.warnings.push('pageRename returned false #' + i);
  } catch (e) { report.warnings.push('pageRename #' + i + ':' + (e && e.message || e)); }
}
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('pg2' + Math.random(), 900, r));
sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
if (sch.page.length !== PAGE_NAMES.length) report.errors.push('expected ' + PAGE_NAMES.length + ' pages, got ' + sch.page.length);
try {
  const tab = await eda.dmt_EditorControl.openDocument(sch.page[0].uuid);
  if (tab && await eda.dmt_EditorControl.waitForDocumentReady(tab)) {
    await eda.dmt_Schematic.modifySchematicName(schUuid, 'Schematic_main_power');
    await eda.dmt_Project.waitForReady(undefined, 30000);
    await new Promise(r => eda.sys_Timer.setTimeoutTimer('rn' + Math.random(), 1500, r));
    const fresh = await eda.dmt_Schematic.getAllSchematicsInfo();
    const me = (fresh || []).find(x => x.uuid === schUuid);
    if (me) sch = me;
  }
} catch (e) { report.warnings.push('renameSch:' + (e && e.message || e)); }
for (let rr = 0; rr < 4 && sch.name !== 'Schematic_main_power'; rr++) {
  try {
    await eda.dmt_Schematic.modifySchematicName(schUuid, 'Schematic_main_power');
    await eda.dmt_Project.waitForReady(undefined, 30000);
    await new Promise(r => eda.sys_Timer.setTimeoutTimer('rn2' + rr, 1500, r));
    const fresh2 = await eda.dmt_Schematic.getAllSchematicsInfo();
    const me2 = (fresh2 || []).find(x => x.uuid === schUuid);
    if (me2) sch = me2;
  } catch (e) { report.warnings.push('renameSch retry:' + (e && e.message || e)); }
}
if (sch.name !== 'Schematic_main_power') report.warnings.push('schematic name after rename: ' + sch.name);
const pageNames = sch.page.map(p => p.name);
report.schematic = { uuid: schUuid, name: sch.name, pages: pageNames };
report.stages.push({ pages: pageNames });

const PARTS = [
__PARTS__
];
const NETS = __NETS__;
const TITLES = __TITLES__;
const FOOT = __FOOT__;
const BOXES = __BOXES__;
const TEXTS = __TEXTS__;
const LINES = __LINES__;

const devCache = {};
async function resolve(id) {
  if (devCache[id]) return devCache[id];
  if (id === 'C39327599') {
    // project-library custom device (created in this session by poe40q/_gen_create.js)
    const hits = await eda.lib_Device.search('POE40Q-24ED', 'project', undefined, undefined, 5, 1);
    const d = Array.isArray(hits) ? (hits.find(x => x && x.name === 'POE40Q-24ED') || hits[0]) : hits;
    if (!d) throw new Error('project-library device POE40Q-24ED not found (run poe40q/_gen_create.js first)');
    devCache[id] = { uuid: d.uuid, libraryUuid: 'project', name: d.name, other: d.otherProperty || {} };
    return devCache[id];
  }
  let d = await eda.lib_Device.getByLcscIds(id);
  if (Array.isArray(d)) d = d[0];
  if (!d) throw new Error('device not found for LCSC ' + id);
  devCache[id] = { uuid: d.uuid, libraryUuid: d.libraryUuid, name: d.name, other: d.otherProperty || {} };
  return devCache[id];
}

const GRID = 10;
const mod10 = v => ((Math.round(v) % GRID) + GRID) % GRID;
const endpointMap = {};
const placedInfo = [];
const gridReport = { grid: GRID, alignedParts: 0, shiftedParts: 0, partialParts: [] };
const staged = [];

async function addText(idObj, x, y, text) {
  const res = await eda.sch_SourcePrimitiveText.add({ ...idObj, text, x, y });
  if (!res || !res.ok) { report.errors.push({ step: 'text', text: String(text).slice(0, 30), err: res && res.error }); return; }
  report.textCount++;
}
for (const pg of PAGE_NAMES) {
  const idObj = { projectId: proj.uuid, schematicName: sch.name, pageName: pg };
  const pi = PAGE_NAMES.indexOf(pg);
  if (TITLES[pi]) await addText(idObj, 60, 1120, TITLES[pi]);
  if (pi > 0) for (let k = 0; k < FOOT.length; k++) await addText(idObj, 64, 206 - 14 * k, FOOT[k]);
  for (const b of (BOXES[pg] || [])) {
    const r = await eda.sch_SourcePrimitiveRectangle.add({ ...idObj, x: b.x, y: b.y, width: b.w, height: b.h });
    if (!r || !r.ok) report.errors.push({ step: 'rect', page: pg, title: b.title, err: r && r.error });
    else report.rectCount++;
    if (b.title) await addText(idObj, b.x + 12, b.y + b.h - 18, b.title);
    (b.notes || []).forEach((n, i) => addText(idObj, b.x + 12, b.y + b.h - 34 - 14 * i, n));
    const nb = (b.bottom || []).length;
    (b.bottom || []).forEach((n, i) => addText(idObj, b.x + 12, b.y + 24 + 14 * (i), n));
  }
  for (const t of (TEXTS[pg] || [])) await addText(idObj, t[0], t[1], t[2]);
  for (const l of (LINES[pg] || [])) {
    const x1 = Math.min(l[0][0], l[1][0]), x2 = Math.max(l[0][0], l[1][0]);
    const y1 = Math.min(l[0][1], l[1][1]), y2 = Math.max(l[0][1], l[1][1]);
    const w = Math.max(1, x2 - x1), h = Math.max(1, y2 - y1);
    const r = await eda.sch_SourcePrimitiveRectangle.add({ ...idObj, x: x1, y: y1, width: w, height: h });
    if (!r || !r.ok) report.errors.push({ step: 'line', page: pg, err: r && r.error });
    else report.rectCount++;
  }
}

// ----- Phase 1: place, measure, align -----
for (const part of PARTS) {
  const pageName = PAGE_NAMES[part.p];
  const identity = { projectId: proj.uuid, schematicName: sch.name, pageName };
  let x = part.x, y = part.y;
  let dev;
  try { dev = await resolve(part.id); } catch (e) { report.errors.push({ step: 'resolve', des: part.d, id: part.id, err: String(e && e.message || e) }); continue; }
  const res = await eda.sch_SourcePrimitiveComponent.add({
    ...identity, libraryUuid: dev.libraryUuid, name: dev.name, x, y, designator: part.d, rotation: (part.rot || 0), mirror: false,
    properties: Object.assign({ Spec_Note: part.note }, part.props || {})
  });
  if (!res || !res.ok) { report.errors.push({ step: 'place', des: part.d, err: res && res.error }); continue; }
  const pid = res.value.primitiveId;
  let pins = [];
  if (part.custom) {
    // project-library device: sch_SourcePin.getGeometry returns [] -> read pins from the placed component
    const comp = await eda.sch_SourcePrimitiveComponent.get({ ...identity, primitiveId: pid });
    const cpins = (comp && comp.ok !== false && comp.value && comp.value.pins) || [];
    if (!cpins.length) { report.errors.push({ step: 'customPins', des: part.d, err: 'no pins on placed component' }); continue; }
    pins = cpins.map(g => ({ pinNumber: g.pinNumber, pinName: g.pinName, pinId: g.pinId, x: g.x, y: g.y, side: (g.x < x ? 'left' : 'right') }));
    const off = pins.filter(g => mod10(g.x) !== 0 || mod10(g.y) !== 0).map(g => g.pinNumber + ':' + g.pinName);
    if (off.length) gridReport.partialParts.push({ des: part.d, page: pageName, x, y, offgridPins: off });
    else gridReport.alignedParts++;
    staged.push({ part, pageName, identity, x, y, pid, pins, dev });
    continue;
  }
  let geoRes = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pid });
  if (!geoRes || !geoRes.ok) { report.errors.push({ step: 'geometry', des: part.d, err: geoRes && geoRes.error }); continue; }
  pins = geoRes.value || [];
  const dxs = new Set(pins.map(g => mod10(g.x - x)));
  const dys = new Set(pins.map(g => mod10(g.y - y)));
  let partial = false, dx = 0, dy = 0;
  if (dxs.size === 1 && dys.size === 1) {
    const ox = [...dxs][0], oy = [...dys][0];
    dx = mod10(-(x + ox)); dy = mod10(-(y + oy));
  } else { partial = true; }
  if (dx || dy) {
    const up = await eda.sch_SourcePrimitiveComponent.update({ ...identity, primitiveId: pid, x: x + dx, y: y + dy });
    if (!up || !up.ok) report.errors.push({ step: 'gridShift', des: part.d, dx, dy, err: up && up.error });
    else {
      x += dx; y += dy; gridReport.shiftedParts++;
      report.warnings.push('gridShift ' + part.d + ' by ' + dx + ',' + dy);
      geoRes = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pid });
      if (!geoRes || !geoRes.ok) { report.errors.push({ step: 'geometry2', des: part.d, err: geoRes && geoRes.error }); continue; }
      pins = geoRes.value || [];
    }
  }
  const offgrid = pins.filter(g => mod10(g.x) !== 0 || mod10(g.y) !== 0).map(g => g.pinNumber + ':' + g.pinName);
  if (partial || offgrid.length) gridReport.partialParts.push({ des: part.d, page: pageName, x, y, offgridPins: offgrid });
  else gridReport.alignedParts++;
  staged.push({ part, pageName, identity, x, y, pid, pins, dev });
}

// ----- Phase 2: stubs + labels/flags; NC pins get No-Connect -----
for (const st of staged) {
  const { part, pageName, identity, x, y, pid, pins } = st;
  const np = NETS[part.d] || {};
  const stubMap = part.stub || {};
  const forceLabel = new Set((part.forceLabel || []).map(String));
  const bendSet = new Set((part.bend || []).map(String));
  const rotMap = part.flagRot || {};
  const pinLog = [];
  for (const g of pins) {
    const num = String(g.pinNumber);
    const net = np[num];
    if (!net) {
      try {
        const nc = await eda.sch_SourcePin.setNoConnect({ ...identity, primitiveId: pid, pinId: g.pinId });
        if (nc && nc.ok !== false) { report.noConnectMarked.push(part.d + '.' + num); }
        else report.warnings.push('noConnect ' + part.d + '.' + num + ':' + JSON.stringify(nc && nc.error || nc));
      } catch (e) { report.warnings.push('noConnect ' + part.d + '.' + num + ':' + (e && e.message || e)); }
      report.ncPins.push(part.d + '.' + num + '(' + g.pinName + ')');
      pinLog.push(num + ':' + g.pinName + '=NC'); continue;
    }
    const L = Number(stubMap[num] || 20);
    let x2, y2, bent = false;
    if (bendSet.has(num)) {
      const sgn = g.side === 'top' ? 1 : -1;
      x2 = g.x + 40; y2 = g.y + sgn * 30; bent = true;
      const w = await eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[g.x, g.y], [g.x, y2], [x2, y2]] });
      if (!w || !w.ok) { report.errors.push({ step: 'wire-bend', des: part.d, pin: num, err: w && w.error }); continue; }
      report.wireCount++;
    } else {
      let dx = 0, dy = 0;
      if (g.side === 'left') dx = -L; else if (g.side === 'right') dx = L;
      else if (g.side === 'top') dy = L; else if (g.side === 'bottom') dy = -L;
      else { report.errors.push({ step: 'side', des: part.d, pin: num, side: g.side }); continue; }
      x2 = g.x + dx; y2 = g.y + dy;
      const w = await eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[g.x, g.y], [x2, y2]] });
      if (!w || !w.ok) { report.errors.push({ step: 'wire', des: part.d, pin: num, err: w && w.error }); continue; }
      report.wireCount++;
    }
    let how;
    if (FLAG_TYPE[net] && !forceLabel.has(num)) {
      const rotation = Number(rotMap[num] || 0);
      const fl = await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...identity, type: FLAG_TYPE[net], net, x: x2, y: y2, rotation });
      if (!fl || !fl.ok) { report.errors.push({ step: 'netflag', des: part.d, pin: num, net, err: fl && fl.error }); continue; }
      report.flagCount++;
      how = 'flag:' + FLAG_TYPE[net] + (rotation ? ':rot' + rotation : '');
    } else {
      const mirror = (g.side === 'left' && !bent);
      const lb = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...identity, net, x: x2, y: y2, rotation: 0, mirror });
      if (!lb || !lb.ok) { report.errors.push({ step: 'label', des: part.d, pin: num, net, err: lb && lb.error }); continue; }
      report.labelCount++;
      how = 'label' + (mirror ? ':m' : '');
    }
    pinLog.push(num + ':' + g.pinName + '=' + net);
    const key = pageName + '@' + Math.round(x2) + ',' + Math.round(y2);
    if (endpointMap[key] && endpointMap[key].net !== net) {
      report.collisions.push({ at: key, netA: endpointMap[key].net, refA: endpointMap[key].des + '.' + endpointMap[key].pin, netB: net, refB: part.d + '.' + num });
    } else if (!endpointMap[key]) {
      endpointMap[key] = { net, des: part.d, pin: num };
    }
  }
  const info = { des: part.d, lcsc: part.id, name: st.dev.name, note: part.note, page: pageName, x, y, pid, pins: pinLog };
  placedInfo.push(info);
  report.placed.push({ des: part.d, lcsc: part.id, name: st.dev.name, page: pageName, x, y, pid });
}

// ----- Phase 3: hide long texts (display only) -----
for (const st of staged) {
  const { part, identity, pid } = st;
  for (const key of (part.hideText || [])) {
    try {
      const u = await eda.sch_SourcePrimitiveComponent.updateAttribute({ ...identity, primitiveId: pid, key, valueVisible: false });
      if (u && u.ok) report.attrHidden++;
      else if (!(u && u.error && u.error.code === 'ATTRIBUTE_KEY_NOT_FOUND')) report.warnings.push('attrHide ' + part.d + '.' + key + ':' + JSON.stringify(u && u.error));
    } catch (e) { report.warnings.push('attrHide ' + part.d + '.' + key + ':' + (e && e.message || e)); }
  }
}
report.grid = gridReport;
report.parts = placedInfo;
report.devices = devCache;
report.pageCount = pageNames.length;
report.partCount = report.placed.length;
report.schematicName = sch.name;
report.layout = { pages: PAGE_NAMES, texts: report.textCount, rects: report.rectCount, labels: report.labelCount, flags: report.flagCount, wires: report.wireCount };

const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: proj.uuid, timeoutMs: 30000 }).catch(e => ({ ok: false, error: String(e) }));
let consistent = null;
try { consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }); } catch (e) { consistent = String(e); }
report.persisted = !!(persisted && persisted.ok);
report.consistent = consistent;
report.errorCount = report.errors.length;
report.collisionCount = report.collisions.length;
return report;
'''

js = (tmpl
      .replace("__PAGES__", json.dumps(PAGES, ensure_ascii=False))
      .replace("__PARTS__", ",\n".join(parts_js))
      .replace("__NETS__", json.dumps(NETS, ensure_ascii=False))
      .replace("__TITLES__", json.dumps(TITLES, ensure_ascii=False))
      .replace("__FOOT__", json.dumps(COMMON_FOOT, ensure_ascii=False))
      .replace("__BOXES__", json.dumps(BOXES, ensure_ascii=False))
      .replace("__TEXTS__", json.dumps({PAGES[k]: v for k, v in TEXTS.items()}, ensure_ascii=False))
      .replace("__LINES__", json.dumps(LINES, ensure_ascii=False)))
out = ROOT / "tools/eda/main_power/gen_main_power_v43.js"
out.write_text(js, encoding="utf-8", newline="\n")
# counts sidecar for docs/BOM/verify (frozen expected numbers)
(ROOT / "tools/eda/main_power/gen_v43_counts.json").write_text(
    json.dumps({"parts": N_PARTS, "nets": N_NETS, "pin_connections": N_PINS, "nc": N_NC, "nc_pins": NC,
                "net_pins": {k: sorted(v) for k, v in sorted(ALL_NETS.items())}}, ensure_ascii=False, indent=2),
    encoding="utf-8")
print("wrote", out, len(js), "bytes")
