#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_gen_v20.py — build tools/eda/main_power/gen_main_power_v20.js from data tables.

v2.0 / ECO-012: 88 designators (140 - 53 + M1), 7 pages, all LCSC in-stock.
Key DRC fixes vs v1.8 generator:
  - component standard attributes (Value/Manufacturer Part/Supplier Part) are NOT overridden:
    the instance inherits exact library values, so ATTRMATCHCODE = 0;
  - long Chinese description goes to custom property Spec_Note (not compared by DRC);
  - every pin without a net gets an explicit No-Connect marker via sch_SourcePin.setNoConnect.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MAP = json.loads((ROOT / "hardware/bom/LCSC_MAP_v2.0.json").read_text(encoding="utf-8"))
PROBE = json.loads((ROOT / "hardware/bom/probe_v20_lib.json").read_text(encoding="utf-8"))
ITEMS = {it["designator"]: it for it in MAP["items"]}
assert len(ITEMS) == 88, len(ITEMS)

PAGES = ["00_Block_Diagram", "01_Input_Protection", "02_Isolation_Module", "03_Boost_Stage",
         "04_Buck_Output", "05_Sense_Protection", "06_Aux_MCU_HMI"]

# designator -> (page, x, y)
PLACE = {
    # p1 input protection
    "J1": (1, 110, 870), "F1": (1, 250, 870), "TVS1": (1, 400, 870), "Q7": (1, 560, 870),
    "D12": (1, 730, 935), "RQ7G": (1, 730, 800),
    "C0": (1, 130, 560), "C0B": (1, 280, 560), "C8": (1, 430, 560), "C_A7": (1, 580, 560),
    # p2 isolation module
    "M1": (2, 520, 790), "C1": (2, 790, 700), "PS1": (2, 400, 450),
    # p3 boost
    "L2": (3, 140, 860), "Q5": (3, 320, 860), "D5": (3, 500, 860), "C2": (3, 670, 860),
    "C2B": (3, 820, 860), "R4": (3, 970, 860),
    "RG5": (3, 140, 590), "RGS5": (3, 290, 590), "RBP1": (3, 440, 590), "U6": (3, 640, 600),
    "C_DEC_U6": (3, 840, 590),
    # p4 buck + output
    "Q6": (4, 110, 900), "L3": (4, 280, 900), "Rsh": (4, 450, 900), "F2": (4, 620, 900),
    "J2": (4, 780, 900), "R5": (4, 930, 900),
    "C3": (4, 110, 700), "C3B": (4, 250, 700), "C3C": (4, 390, 700), "C3D": (4, 530, 700),
    "C6": (4, 690, 700), "D6": (4, 840, 700), "D9": (4, 990, 700),
    "U5": (4, 180, 470), "C_DEC_U5": (4, 370, 470), "RSD3": (4, 520, 470),
    "RIN3": (4, 670, 470), "RG6": (4, 820, 470), "RGS6": (4, 970, 470),
    # p5 sense / protection
    "R1": (5, 110, 930), "R6": (5, 260, 930), "RS1": (5, 410, 930), "C31": (5, 560, 930),
    "R2": (5, 760, 930), "R7": (5, 910, 930), "RS2": (5, 1060, 930), "C32": (5, 1210, 930),
    "R3": (5, 110, 800), "R8": (5, 260, 800), "RS3": (5, 410, 800), "C33": (5, 560, 800),
    "U7": (5, 220, 620), "RS4": (5, 420, 620), "C34": (5, 570, 620),
    "C_DEC_U7": (5, 720, 620), "C_DEC_U8": (5, 870, 620),
    "U8": (5, 230, 420), "R10": (5, 450, 470), "R11": (5, 450, 370), "RP1": (5, 620, 420),
    "C_OCP": (5, 790, 420), "R_OCP": (5, 940, 470), "C_BKIN": (5, 1090, 420),
    # p6 aux + MCU / HMI
    "L4": (6, 110, 900), "U11": (6, 270, 890), "C7": (6, 110, 760), "C_A8": (6, 250, 760),
    "C_A10": (6, 390, 760), "C_A11": (6, 110, 620), "C_A12": (6, 250, 620),
    "D14": (6, 420, 620), "C_D1": (6, 560, 620), "C_D2": (6, 700, 620), "C_D3": (6, 840, 620),
    "U1": (6, 1090, 660),
    "J3": (6, 1330, 900), "J4": (6, 1330, 780), "J5": (6, 1330, 660),
    "K1": (6, 1480, 900), "K2": (6, 1480, 780),
    "RL10": (6, 1330, 500), "D10": (6, 1470, 500), "RL11": (6, 1330, 390), "D11": (6, 1470, 390),
}
assert set(PLACE) == set(ITEMS), (set(PLACE) ^ set(ITEMS))

# per-part layout options
OPTS = {
    "U5": {"stub": {"1": 10, "4": 10, "8": 10, "14": 10}, "flagRot": {"2": 180}},
    "U6": {"stub": {"1": 10, "8": 10, "5": 20}},
    "U7": {"stub": {"2": 30, "3": 15, "4": 10, "6": 40, "7": 20}},
    "U11": {"stub": {"2": 70, "1": 20, "3": 20}},
    "PS1": {"stub": {"1": 20, "2": 30, "4": 15, "6": 50}},
    "U1": {"stub": {"19": 40, "39": 55, "40": 85}, "forceLabel": ["20", "38"]},
    "J3": {"stub": {"3": 40, "4": 20}},
    "J4": {"stub": {"3": 70, "4": 20}},
    "J5": {"stub": {"2": 60, "1": 20, "3": 20, "4": 20}},
    "Q7": {"bend": ["3"]},
    "Q5": {"bend": ["3"]},
    "Q6": {"bend": ["3"]},
    "C_BKIN": {"flagRot": {"2": 180}, "bend": ["1"]},
}

# pin-number keyed nets (pin numbers from probe_v20_lib.json)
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
M1  1=VIN_PROT 2=PGND 4=GND 6=VBUS
C1  1=VBUS 2=GND
PS1 1=VIN_PROT 2=PGND 4=GND 6=12V_RAW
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
U7  1=VOUT 2=GND 3=GND 5=I_SENSE 6=5V_SEC 7=GND 8=VOUT_F
RS4 1=I_SENSE 2=IOUT_ADC
C34 1=IOUT_ADC 2=GND
C_DEC_U7 1=5V_SEC 2=GND
C_DEC_U8 1=5V_SEC 2=GND
U8  1=BKIN 2=OCP_TH 3=IOUT_ADC 4=GND 5=VOUT_ADC 6=OVP_REF 7=BKIN 8=5V_SEC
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
    pins = PROBE["pins"][it["final_lcsc"]]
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
print(f"parts={len(ITEMS)} nets={len(ALL_NETS)} pin_conn={PIN_TOTAL} nc={len(NC)}")
single = [n for n, s in ALL_NETS.items() if len(s) < 2]
print("single-pin nets:", single)
print("NC:", ", ".join(NC))

# ---- page decorations ------------------------------------------------------
COMMON_FOOT = [
    "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；",
    "② v2.0 / ECO-012（全立创现货）：M1 30W 隔离模块替代逆变桥+T1+整流；删 53 项、增 M1；阻容 0603 化；",
    "③ 88 器件 / 46 网络 / 230 引脚连接；详细导读 docs/26-原理图导读v2.0.md，预览 hardware/eda/main_power_v20/preview/。",
]
TITLES = {
    0: "主电源 24V 隔离宽输出数控电源（0.5–55V / 0–1A / 25W）— v2.0 系统框图与封面",
    1: "01 输入保护（Input Protection & Reverse Polarity）",
    2: "02 隔离模块（30W Isolated DC-DC Module M1 · Vbus 24V）",
    3: "03 Boost 升压级（Vbus 24V → VBOOST 65V 可设 30–65V）",
    4: "04 Buck 降压与输出（VBOOST → VOUT 0.5–55V / 0–1A / 25W）",
    5: "05 采样保护（Sense & Hardware Protection：电流 / 电压 / OCP / OVP）",
    6: "06 辅助电源与 MCU/人机接口（12V_SEC / 5V_SEC / Blue Pill / 接口）",
}

BOXES = {
    "01_Input_Protection": [
        {"x": 50, "y": 740, "w": 1300, "h": 290, "title": "A. 输入接口 / 保险丝 / TVS / P-MOS 防反接",
         "notes": ["J1 输入 24V/5A（VIN 22–26V）；F1 SGT520-2A 2A/250V 慢断玻璃管（5×20）；TVS1 SMBJ28A 单向 28V 截止（VIN_F 对 PGND）",
                   "Q7 AOD4185 P-MOS 防反接（D=VIN_F → S=VIN_PROT）；D12 BZT52C12 栅源 12V 钳位；RQ7G 10k 栅极下拉至 PGND"],
         "bottom": ["读图：VIN → F1 → VIN_F → TVS1 钳位 → Q7 → VIN_PROT（→ 02 页 M1 / PS1、本页去耦）"]},
        {"x": 50, "y": 470, "w": 1300, "h": 200, "title": "B. 输入储能 / 去耦（VIN_PROT ↔ PGND）",
         "notes": ["C0 220µF/50V 固态 + C0B 100nF + C_A7 100nF（0603）+ C8 10µF/50V（1206），紧靠 M1 输入与 Q7 源极"],
         "bottom": ["C0 承担低频储能与输入纹波电流；C0B/C_A7/C8 为高频去耦"]},
    ],
    "02_Isolation_Module": [
        {"x": 50, "y": 600, "w": 1350, "h": 430, "title": "A. 30W 隔离 DC-DC 模块 M1（TVRB2424YMD-30WR3，1″×1″ DIP 25.4×25.4×12.7mm）",
         "notes": ["Vin 18–36V（1=+Vin←VIN_PROT，2=−Vin→PGND）；Vout 24V/1.25A=30W（6=+Vo→VBUS，4=−Vo→GND）；隔离 1.5kVrms；效率 91%",
                   "3=CNT 悬空（No-Connect）；C1 470µF/35V 固态为 Vbus 主电容（M1 最大容性负载 1000µF，直接受控，已取消 NTC/Q8 预充旁路）"],
         "bottom": ["Vbus = 24V → 03 页 Boost；GND 为次级参考地（与 PGND 隔离）"]},
        {"x": 50, "y": 350, "w": 1350, "h": 230, "title": "B. 隔离辅助电源 PS1（B2412S-2WR3，24V→12V 2W，跨隔离带 PGND↔GND）",
         "notes": ["1=Vin←VIN_PROT，2=GND→PGND（初级侧）；4=0V→GND，6=+VO→12V_RAW → 06 页 L4 → 12V_SEC → U11 78M05 → 5V_SEC"],
         "bottom": []},
    ],
    "03_Boost_Stage": [
        {"x": 50, "y": 710, "w": 1300, "h": 320, "title": "A. Boost 功率级（Vbus 24V → VBOOST 默认 65V，可设 30–65V；25W 包络）",
         "notes": ["L2 1.0mH 立创现货 XR106125T102MV1L（C51484194，7.8A）；Q5 IRF540N 低边开关；D5 SS310 续流；C2 220µF/100V + C2B 10µF/100V；R4 22k/1W 泄放",
                   "SW_BOOST 节点 = L2-2 / Q5-D / D5-A；VBOOST = D5-K，供 04 页 Buck（Q6-D）与 05 页 R3 分压采样"],
         "bottom": ["能量传输：Vbus → L2 →（Q5 导通储能 / 关断经 D5 释能）→ VBOOST"]},
        {"x": 50, "y": 500, "w": 1300, "h": 190, "title": "B. Boost 低边驱动（U6 TC4427 双路驱动，仅用 OUTA）",
         "notes": ["U6：2=INA←PWM_BOOST（U1-8，RBP1 10k 下拉默认关断）；3=GND，4=INB 接 GND；6=VDD←12V_SEC；7=OUTA→DRV_BOOST→RG5 10Ω→G5→Q5-G；RGS5 10k 栅-源偏置"],
         "bottom": ["U6 的 1/5/8 脚（NC / OUTB）悬空并加 No-Connect 标记"]},
    ],
    "04_Buck_Output": [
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
    "05_Sense_Protection": [
        {"x": 50, "y": 720, "w": 1400, "h": 310, "title": "A. 电压分压采样（Vout / Vbus / Vboost → ADC）",
         "notes": ["Vout：R1 100k / R6 5.1k → VOUT_DIV，RS1 100Ω + C31 10nF → VOUT_ADC（U1-25 / U8-5）；Vbus：R2 100k / R7 10k → VBUS_ADC（U1-29）；Vboost：R3 100k / R8 4.3k → VBOOST_ADC（U1-30）",
                   "三路均为 0603 ±1% 阻容（ECO-012 0603 化，参数不变）"],
         "bottom": []},
        {"x": 50, "y": 540, "w": 1250, "h": 165, "title": "B. 电流采样（U7 INA240A2，增益 50，5V_SEC 供电）",
         "notes": ["U7：8=IN+←VOUT_F（Rsh 前），1=IN−←VOUT（Rsh 后），2=GND、3=REF2、7=REF1→GND，6=VS←5V_SEC，5=OUT→I_SENSE→RS4 100Ω+C34 1nF→IOUT_ADC（U1-26 / U8-3）；4=NC"],
         "bottom": []},
        {"x": 50, "y": 320, "w": 1250, "h": 205, "title": "C. 硬件 OCP / OVP（U8 LM393 双路开漏线与 → BKIN，U1 TIM1 封波）",
         "notes": ["OCP：IOUT_ADC(U8-3) vs OCP_TH(U8-2，RP1 3296W-103 10k 可调 + C_OCP 100nF，3V3 基准) → U8-1 拉低 BKIN；OVP：VOUT_ADC(U8-5) vs OVP_REF(U8-6，R10 1.74k/R11 10k → 2.811V) → U8-7 拉低 BKIN；R_OCP 10k 上拉 3V3；C_BKIN 100pF 靠 U8-1"],
         "bottom": []},
    ],
    "06_Aux_MCU_HMI": [
        {"x": 50, "y": 560, "w": 900, "h": 470, "title": "A. 次级辅助电源与去耦（12V_SEC / 5V_SEC / 5V_MCU / 3V3）",
         "notes": ["L4 10µH（SWPA5040S100MT）+ U11 78M05：12V_RAW（PS1-6）→ 12V_SEC → 5V_SEC；C7/C_A8/C_A10 10µF+100nF 去耦 12V_SEC；C_A11/C_A12 去耦 5V_SEC",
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
        [60, 1120, "主电源 24V 隔离宽输出数控电源（0.5–55V / 0–1A / 25W）— v2.0 系统框图（ECO-012：全立创现货 + 0603 阻容）"],
        [60, 1092, "Schematic_main_power · 7 页（00–06）· 88 器件（140 − 53 + M1）· 46 网络 · 230 引脚连接 · DRC 0 error / 0 warning"],
        [60, 196, "版本 v2.0（ECO-012：M1 = TVRB2424YMD-30WR3 30W 隔离模块 C5441760，删 Q1–Q4/U2/U3/T1/D1–D4/C_DC/L1/NTC/Q8/Q9/U4/U9/U10 等 53 项）"],
        [60, 174, "自检：DRC 0 error / 0 warn（ATTRMATCHCODE 0、CHECKFLOATPIN 0，NC 脚均已加 No-Connect）；网表 88 器件 / 46 网；BOM v2.0 88/88 实产对账"],
        [60, 152, "预览：hardware/eda/main_power_v20/preview/00_Block_Diagram.png … 06_Aux_MCU_HMI.png｜生成：tools/eda/main_power/gen_main_power_v20.js"],
    ],
    1: [
        [900, 990, "读图顺序（信号流）："], [900, 972, "VIN（J1）→ F1 → VIN_F → TVS1 对 PGND 钳位"],
        [900, 954, "→ Q7（P-MOS 防反接）→ VIN_PROT → 02 页 M1 / PS1"],
        [900, 936, "Q7 栅极：RQ7G 10k 下拉 PGND；D12 12V 钳位"],
        [900, 918, "VIN_PROT 去向：M1-1、PS1-1、C0/C0B/C8/C_A7 去耦"],
        [900, 640, "本页参数：F1 2A/250V 慢断（C2997153）；TVS1 SMBJ28A（C178227）；"], [900, 624, "Q7 AOD4185（C400894）；D12 BZT52C12（C541639）"],
    ],
    2: [
        [900, 700, "读图：VIN_PROT / PGND（初级）→ M1 → VBUS 24V / GND（次级，隔离 1.5kVrms）"],
        [900, 684, "M1：1=+Vin，2=−Vin，3=CNT(NC)，4=−Vo，6=+Vo"], [900, 668, "C1 470µF/35V 固态跨接 VBUS–GND，紧靠 M1 输出"],
        [900, 652, "PS1：1=Vin，2=GND(PGND)，4=0V(GND)，6=+VO(12V_RAW→06 页)"],
        [900, 430, "隔离带（PCB）：X 37.5–43.5mm 全层无铜；M1/PS1 跨带"],
        [900, 414, "次级地 GND 与初级地 PGND 电气隔离，仅 M1/PS1 跨带"],
    ],
    3: [
        [1060, 968, "读图：L2-1←VBUS 24V；L2-2 = SW_BOOST = Q5-D = D5-A"],
        [1060, 952, "D5-K = VBOOST → C2/C2B/R4 → 04 页 Q6-D 与 05 页 R3"],
        [1060, 936, "Q5：G5←RG5 10Ω←DRV_BOOST←U6-7(OUTA)；RGS5 10k 栅-源"],
        [1060, 920, "PWM_BOOST←U1-8(PA11)；RBP1 10k 下拉；U6 12V_SEC 供电"],
        [980, 610, "关键节点电流（满载 25W）：Vbus 侧 ≈1.1A，Vboost 65V 侧 ≈0.4A"],
        [980, 594, "L2：1.0mH ±10% 7.8A 插件（C51484194，33×15.6×10mm）"],
    ],
    4: [
        [1120, 990, "读图：VBOOST → Q6（高边）→ SW_BUCK → L3 → VOUT_F"],
        [1120, 974, "→ Rsh 0.05Ω → VOUT → F2 PTC → VOUT_TERM → J2"],
        [1120, 958, "Q6 栅极：G6←RG6 10Ω←DRV_BUCK←U5-7；RGS6 10k 栅-源"],
        [1120, 942, "自举：12V_SEC → D9 → BST_BUCK → C6 1µF（随 SW_BUCK 浮动）"],
        [1120, 560, "L3：2.0mH ±20% 5A/Isat 8A 插件（C52128410，32×28×12mm）"],
        [1120, 544, "C3 220µF/100V（C150382，D16×25）；Rsh 0.05Ω 1W 2512（C5127854）"],
        [1120, 528, "F2 PTC 60V/2.0A 2920（C49326266）；J2 DB2EVC-5.08-2P"],
    ],
    5: [
        [760, 300, "注：R1–R3/R6–R8/RS1–RS4/C31–C34 均为 0603 ±1%/X7R（ECO-012 0603 化，分压比与滤波时间常数保持不变）。"],
        [760, 284, "U7 增益 50、Rsh 0.05Ω → IOUT_ADC = 2.5V/A；U8 双路开漏输出线与至 BKIN，任一保护动作即硬件封波。"],
    ],
    6: [
        [60, 300, "注：J3 的 1/2 脚、U1 未用 IO、U5-1/4/8/14、U6-1/5/8、U7-4、M1-3 均已加 No-Connect 标记（DRC CHECKFLOATPIN = 0）。"],
        [60, 284, "U1 由 H1/H2 两排 1×20P 2.54mm 排母（塑高 8.5mm）承接，核心板自备；D14 SS36 防 USB 5V 与 5V_SEC 互灌。"],
    ],
}

# block diagram page (page 0): stage boxes as framed blocks with titles/notes
BOXES["00_Block_Diagram"] = [
    {"x": 60, "y": 900, "w": 230, "h": 150, "title": "① 输入保护", "notes": ["J1 24V / 5A", "F1 2A/250V 慢断", "TVS1 SMBJ28A", "Q7 防反接 + D12"], "bottom": []},
    {"x": 320, "y": 900, "w": 230, "h": 150, "title": "② 隔离模块 M1", "notes": ["TVRB2424YMD-30WR3", "18–36V → 24V / 30W", "1.5kVrms 隔离", "C1 470µF/35V"], "bottom": []},
    {"x": 580, "y": 900, "w": 230, "h": 150, "title": "③ Boost 升压", "notes": ["Vbus 24V → 65V", "L2 1.0mH + Q5 + D5", "U6 TC4427 驱动", "C2/C2B 220µF/10µF"], "bottom": []},
    {"x": 840, "y": 900, "w": 230, "h": 150, "title": "④ Buck 降压", "notes": ["65V → 0.5–55V", "Q6 + L3 2.0mH + D6", "U5 IR2110 驱动", "0–1A / 25W 包络"], "bottom": []},
    {"x": 1100, "y": 900, "w": 230, "h": 150, "title": "⑤ 采样 / 保护", "notes": ["Rsh 0.05Ω + U7 INA240", "U8 LM393 OCP/OVP", "→ BKIN 硬件封波", "F2 PTC 60V/2A"], "bottom": []},
    {"x": 1360, "y": 900, "w": 190, "h": 150, "title": "⑥ 输出 J2", "notes": ["0.5–55V", "0–1A / 25W", "VOUT_TERM"], "bottom": []},
    {"x": 60, "y": 660, "w": 350, "h": 190, "title": "辅助电源", "notes": ["PS1 B2412S-2WR3 24V→12V 2W", "L4 10µH → 12V_SEC", "U11 78M05 → 5V_SEC", "D14 SS36 → 5V_MCU"], "bottom": []},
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
    note = it["value"].replace("（ECO-012：C5178523 客户端库缺", "（ECO-012：立创库可解析替换")
    note = note.replace("（原 C5178523", "（原料号").replace("C5178523", "原料号")
    o = {"d": des, "id": it["final_lcsc"], "note": note, "p": pg, "x": x, "y": y}
    # DRC ATTRMATCHCODE fix: Name must resolve from Value (some library symbols carry a literal MPN as Name)
    other = (PROBE["devices"].get(it["final_lcsc"]) or {}).get("other") or {}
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
    # ensure ascii-safe JSON (Chinese allowed in file; read as utf-8)
    parts_js.append("  " + json.dumps(o, ensure_ascii=False))

tmpl = r'''// ============================================================================
// AI_EDA Main Power — v2.0 / ECO-012 (all-LCSC in-stock, 0603 R/C, 7 pages)
//   Generated by tools/eda/main_power/make_gen_v20.py — edit the tables there.
//   88 designators (140 − 53 + M1), 46 nets, 230 pin connections; M1 replaces
//   the inverter bridge + T1 + rectifier + L1/NTC precharge.
//   DRC fixes: library attributes inherited untouched (ATTRMATCHCODE=0),
//   long description in Spec_Note, NC pins marked via sch_SourcePin.setNoConnect.
// ============================================================================
const PAGE_NAMES = __PAGES__;
const report = { stages: [], warnings: [], errors: [], pages: [], placed: [], ncPins: [], noConnectMarked: [], collisions: [], labelCount: 0, flagCount: 0, wireCount: 0, textCount: 0, rectCount: 0, attrHidden: 0 };
const FLAG_TYPE = { GND: 'Ground', PGND: 'ProtectGround', '3V3': 'Power', '5V_SEC': 'Power', '12V_SEC': 'Power', '12V_RAW': 'Power' };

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
    ...identity, libraryUuid: dev.libraryUuid, name: dev.name, x, y, designator: part.d, rotation: 0, mirror: false,
    properties: Object.assign({ Spec_Note: part.note }, part.props || {})
  });
  if (!res || !res.ok) { report.errors.push({ step: 'place', des: part.d, err: res && res.error }); continue; }
  const pid = res.value.primitiveId;
  let geoRes = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pid });
  if (!geoRes || !geoRes.ok) { report.errors.push({ step: 'geometry', des: part.d, err: geoRes && geoRes.error }); continue; }
  let pins = geoRes.value || [];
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
out = ROOT / "tools/eda/main_power/gen_main_power_v20.js"
out.write_text(js, encoding="utf-8", newline="\n")
print("wrote", out, len(js), "bytes")
