#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_bom_v20.py -- BOM v2.0（ECO-012：全立创现货化 + 0603 化 + L2/L3 现货锁型）

基线：hardware/bom/BOM_v1.8.csv（80 行 / 198 件 / 采购 197）与 LCSC_MAP_v1.8.json（140 个 EDA 位号）
变更（ECO-012）：
  1) 隔离级改 30W 隔离 DC-DC 模块 M1 = TVRB2424YMD-30WR3（C5441760），删除 53 项位号（Q1–Q4/U2/U3/U4/U9/U10/T1/D1–D4/…）；
  2) L2 = XR106125T102MV1L（C51484194，1.0mH 7.8A），L3 = XR106125T202MV1L-2S（C52128410，2.0mH 5A/Isat 8A）（docs/25 锁型）；
  3) 0805 → 0603 阻容（ECO-012 §4）；其中 10µF/25V 0603 用 C96446（§4 原文 C19702 经 EDA 库实测为 10µF/10V → 勘误 E12-01）；
  4) F1 换库内可解析 5×20 玻璃管慢断 2A/250V C2997153（原 C142702 库缺）；C2/C3 换库内可解析 C150382（原 C5178523 库缺）；
  5) 器件数 140 − 53 + 1 = 88；v1.2–v1.8 历史文件逐字节不变。

用法：python tools/bom/gen_bom_v20.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_bom as g  # noqa: E402

OUT = REPO / "hardware" / "bom"
DATE = "2026-12-19"
BUDGET_CAP = 500
FIELDS = list(g.FIELDS13)
MAP18 = OUT / "LCSC_MAP_v1.8.json"
MAP20 = OUT / "LCSC_MAP_v2.0.json"

# ---- ECO-012 §2 删除清单（53 位号，逐位号） ----
DELETE53 = [
    "Q1", "Q2", "Q3", "Q4", "U2", "U3", "T1", "D1", "D2", "D3", "D4", "C_DC1", "C_DC2", "R_DC", "C4", "C5",
    "D7", "D8", "RG1", "RG2", "RG3", "RG4", "RGS1", "RGS2", "RGS3", "RGS4", "RIN1", "RIN2", "RSD1", "RSD2",
    "TVS2", "TVS3", "TVS4", "TVS5", "NTC1", "Q8", "Q9", "D13", "RQ8GS", "RQ9G", "RQ9PD", "L1", "U9", "U10",
    "R9", "TVS6", "C_A1", "C_A2", "C_A3", "C_A4", "C_A5", "C_A6", "U4",
]
# R11（10k 0603，与 10k 组合并同料）并入 10k 行
MERGE_INTO = {"R11": "R7"}
# 整行删除（非 EDA 器件）：MAT1 自绕辅材（ECO-012 §1：取消自绕后一并删除）
ROW_DELETE = {"MAT1"}


def read_v18():
    with open(OUT / "BOM_v1.8.csv", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# ---- ECO-012 变更文本（统一片段） ----
E12 = "ECO-012"

OVERRIDES = {
    # ===== 新增器件 =====
    "M1": {
        "Category": "IC/模块",
        "Value_or_Spec": "TVRB2424YMD-30WR3（TDPOWER 腾达电源，30W 隔离 DC-DC 模块；Vin 18–36V → Vout 24V/1.25A；隔离 1.5kVrms；1″×1″ DIP 25.4×25.4×12.7mm；ECO-012 新增）",
        "MPN": "TVRB2424YMD-30WR3（TDPOWER 腾达电源）",
        "LCSC": "C5441760",
        "Footprint": "PWRM-TH_TDPOWER_TDK30-XXSXXWH（DIP 1″×1″，25.4×25.4×12.7mm；EDA 库 3D 名 PWRM-TH_TDPOWER_TDK30-XXSXXWH）",
        "Function": "隔离级（替代 T1 + Q1–Q4 + U2/U3 + U4 + D1–D4 + RECT/LC 级）：+Vin=VIN_PROT、−Vin=PGND → +Vout=VBUS（24V）、−Vout=GND；Ctrl/Trim 悬空 NC",
        "Rating_Derating_Notes": "ECO-012 §2：Vin 18–36V（VIN_PROT 22–26.4V，余量足）；Vout 24V/1.25A=30W（输出规格 0.5–55V/0–1A/25W ≤30W）；隔离 1.5kVrms；效率 91%；纹波 100mVp-p；开关 300kHz；−40~+85℃；最大容性负载 1000µF（C1 470µF 直接受控 → 取消 NTC1 + Q8/Q9 预充，含 D13/RQ8GS/RQ9G/RQ9PD）；内置输入欠压/输出过流/短路保护、自动故障恢复；1″×1″ DIP 25.4×25.4×12.7mm；行宽 25.4×高 12.7（库页 25.5×25.4×12.7）；Vbus 21.5V→24V（VBUS 标称常量/仿真/固件需回归）",
        "Order_Note": "【ECO-012】EDA 客户端库 getByLcscIds(C5441760) 实测可解析（同名 TVRB2424YMD-30WR3）；立创商品页库存 79、盒装；备选 C53454443 VRB2424LD-30WR3（50.8×25.4）/ C7137207 URB2424LD-30WHR3（51.4×26.2）— 尺寸/脚位不同须改布局；模块输出就近去耦（可选 C_M1O，不计入 88 器件）：0603 10µF 耐压仅 10–25V，不适用于 24V Vbus → 如需就近去耦用 1µF/50V 0603 C15849 或保留 0805 10µF/50V C15850",
        "Source": "ECO-012 §2 + 2026-12-19 EDA 库 getByLcscIds(C5441760) + 立创商品页（C5441760，库存 79）",
    },
    # ===== 0603 化：电阻 =====
    "R1": {
        "Value_or_Spec": "100kΩ ±1% 0603（分压上臂 R1–R3；ECO-012 0603 化）",
        "MPN": "0603WAF1003T5E（UNI-ROYAL 厚声）",
        "LCSC": "C25803",
        "Footprint": "R0603",
        "Function": "R1/R2/R3=Vout/Vboost 电压采样分压上臂（3 只；原 5 位含 RQ9PD/R_DC 随 Q9/C_DC 删除）",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C25803 = 100kΩ ±1% 100mW 0603，工作电压 75V，±100ppm/℃）；分压支路功耗 <0.5mW ≪100mW；阻值/精度不变（分压比不变，环路/OVP 阈值不变）；原 0805 C149504 停用",
        "Order_Note": "ECO-012：C25803（0603 100kΩ 1%）；原 C149504（0805）停用",
        "Source": "EDA v1.4 C149504 + ECO-012 §4",
    },
    "R6": {
        "Value_or_Spec": "5.1kΩ ±1% 0603（Vout 分压下臂；ECO-012 0603 化）",
        "MPN": "0603WAF5101T5E（UNI-ROYAL 厚声）",
        "LCSC": "C23186",
        "Footprint": "R0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C23186 = 5.1kΩ ±1% 100mW 0603，±100ppm/℃）；阻值不变（Vout 分压比不变）；原 0805 C27834 停用",
        "Order_Note": "ECO-012：C23186（0603 5.1kΩ 1%）",
        "Source": "EDA v1.4 C27834 + ECO-012 §4",
    },
    "R7": {
        "Value_or_Spec": "10kΩ ±1% 0603（9 位：栅极/使能偏置、分压、R11 并入；ECO-012 0603 化）",
        "MPN": "0603WAF1002T5E（UNI-ROYAL 厚声）",
        "LCSC": "C25804",
        "Footprint": "R0603",
        "Function": "10kΩ 偏置/分压组（9 位：R7 Vboost 分压下臂、RBP1 U6 输入下拉、RGS5/RGS6 Q5/Q6 栅源下拉、RIN3、RQ7G Q7 栅极下拉、RSD3 U5 SD 下拉、R_OCP、R11 硬件 OVP 分压下臂）",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C25804 = 10kΩ ±1% 100mW 0603，±100ppm/℃）；阻值不变；位号 18→9：删除 RGS1–RGS4 / RIN1 / RIN2 / RSD1 / RSD2 / RQ8GS / RQ9G（随 Q1–Q4/Q8/Q9/U2/U3 删除），R11 由原独立行并入本行（同料同封装）；原 0805 C17414 停用",
        "Order_Note": "ECO-012：C25804（0603 10kΩ 1%）；原 C17414（0805）停用",
        "Source": "EDA v1.4 C17414 + ECO-012 §4",
    },
    "R8": {
        "Value_or_Spec": "4.3kΩ ±1% 0603（Vboost 分压下臂，ECO-005 E5-11；ECO-012 0603 化）",
        "MPN": "0603WAF4301T5E（UNI-ROYAL 厚声）",
        "LCSC": "C23159",
        "Footprint": "R0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C23159 = 4.3kΩ ±1% 100mW 0603，±100ppm/℃）；阻值不变；原 0805 C17667 停用",
        "Order_Note": "ECO-012：C23159（0603 4.3kΩ 1%）",
        "Source": "ECO-005 E5-11 + ECO-012 §4",
    },
    "R10": {
        "Value_or_Spec": "1.74kΩ ±1% 0603（硬件 Vout OVP 分压上臂，ECO-007 E7-05 新增；ECO-012 0603 化）",
        "MPN": "0603WAF1741T5E（UNI-ROYAL 厚声）",
        "LCSC": "C22848",
        "Footprint": "R0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C22848 = 1.74kΩ ±1% 100mW 0603，±100ppm/℃）；阻值不变 → OVP 阈值 57.9V 不变（R10/R11 同批 0603）；原 0805 C17395 停用",
        "Order_Note": "ECO-012：C22848（0603 1.74kΩ 1%）",
        "Source": "ECO-007 E7-05 + ECO-012 §4",
    },
    "RS1": {
        "Value_or_Spec": "100Ω ±1% 0603（采样滤波电阻 ×4；ECO-012 0603 化）",
        "MPN": "0603WAF1000T5E（UNI-ROYAL 厚声）",
        "LCSC": "C22775",
        "Footprint": "R0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C22775 = 100Ω ±1% 100mW 0603，±200ppm/℃）；RC 滤波时间常数不变；原 0805 C17408 停用",
        "Order_Note": "ECO-012：C22775（0603 100Ω 1%）",
        "Source": "EDA v1.4 C17408 + ECO-012 §4",
    },
    "RG1": {
        "Value_or_Spec": "10Ω ±1% 0603（栅极串联电阻 ×2：RG5→Q5、RG6→Q6；ECO-012 0603 化）",
        "MPN": "0603WAF100JT5E（UNI-ROYAL 厚声）",
        "LCSC": "C22859",
        "Footprint": "R0603",
        "Function": "Q5/Q6 栅极串联电阻（RG5→Q5、RG6→Q6；RG1–RG4 随 Q1–Q4 删除；ECO-012）",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C22859 = 10Ω ±1% 100mW 0603，±400ppm/℃）；仅脉冲电流（平均 <5mW ≪100mW）；位号 6→2（RG1–RG4 随 Q1–Q4 删除）；原 0805 C96347 停用",
        "Order_Note": "ECO-012：C22859（0603 10Ω 1%）；原 C96347（0805）停用",
        "Source": "EDA v1.4 C96347 + ECO-012 §4",
    },
    "RL10": {
        "Value_or_Spec": "1kΩ ±1% 0603（LED 限流 ×2；ECO-012 0603 化）",
        "MPN": "0603WAF1001T5E（UNI-ROYAL 厚声）",
        "LCSC": "C21190",
        "Footprint": "R0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C21190 = 1kΩ ±1% 100mW 0603，±100ppm/℃）；LED 电流不变；原 0805 C17513 停用",
        "Order_Note": "ECO-012：C21190（0603 1kΩ 1%）",
        "Source": "EDA v1.4 C17513 + ECO-012 §4",
    },
    # ===== 0603 化：电容 =====
    "C0B": {
        "Value_or_Spec": "100nF/50V X7R 0603（去耦，12 位：C0B + C_A7/C_A8/C_A10/C_A12/C_D1/C_D2/C_DEC_U5/U6/U7/U8/C_OCP；ECO-012 0603 化）",
        "MPN": "CC0603KRX7R9BB104（YAGEO 国巨）",
        "LCSC": "C14663",
        "Footprint": "C0603",
        "Function": "去耦 100nF（12 位；ECO-012：C_A1/C_A3/C_A5/C_A6 随 U2–U4 删除，16→12 位）",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C14663 = 100nF ±10% 50V X7R 0603）；容量/耐压不变；位号 16→12（C_A1/C_A3 随 U2/U3 删除，C_A5/C_A6 随 U4 删除）；原 0805 C49678 停用",
        "Order_Note": "ECO-012：C14663（0603 100nF/50V X7R）；原 C49678（0805）停用",
        "Source": "EDA v1.4 C49678 + ECO-012 §4",
    },
    "C31": {
        "Value_or_Spec": "10nF/50V X7R 0603（电压采样滤波 ×3，ECO-001 E7；ECO-012 0603 化）",
        "MPN": "0603B103K500NT（FH 风华）",
        "LCSC": "C57112",
        "Footprint": "C0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C57112 = 10nF ±10% 50V X7R 0603）；RC 滤波时间常数不变；原 0805 C83170 停用",
        "Order_Note": "ECO-012：C57112（0603 10nF/50V X7R）",
        "Source": "ECO-001 E7 + ECO-012 §4",
    },
    "C34": {
        "Value_or_Spec": "1nF/50V X7R 0603（Iout 采样滤波；ECO-012 0603 化）",
        "MPN": "CL10B102KB8NNNC（SAMSUNG 三星）",
        "LCSC": "C1588",
        "Footprint": "C0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C1588 = 1nF ±10% 50V X7R 0603）；原 0805 C94121 停用",
        "Order_Note": "ECO-012：C1588（0603 1nF/50V X7R）",
        "Source": "EDA v1.4 C94121 + ECO-012 §4",
    },
    "C4": {
        "Value_or_Spec": "1µF/50V X5R 0603（C6 = U5 IR2110 自举电容；ECO-012 0603 化）",
        "MPN": "CL10A105KB8NNNC（SAMSUNG 三星）",
        "LCSC": "C15849",
        "Footprint": "C0603",
        "Function": "C6=U5（IR2110）自举电容（C4/C5 随 U2/U3 删除，ECO-012）",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C15849 = 1µF ±10% 50V X5R 0603，原 0805 X7R C141772）；容量/耐压不变（自举 Vboot ≤12V+5V，50V 余量足）；X5R 温漂略差于 X7R（±15%）可接受；位号 3→1（C4/C5 随 U2/U3 删除）；原 0805 C141772 停用",
        "Order_Note": "ECO-012：C15849（0603 1µF/50V X5R）",
        "Source": "EDA v1.4 C141772 + ECO-012 §4",
    },
    "C7": {
        "Value_or_Spec": "10µF/25V X5R 0603（局部储能/去耦 ×3；ECO-012 0603 化，勘误 E12-01）",
        "MPN": "CL10A106MA8NRNC（SAMSUNG 三星）",
        "LCSC": "C96446",
        "Footprint": "C0603",
        "Function": "局部储能/去耦（12V_SEC 等；C7 + C_A11 + C_D3；C_A2/C_A4 随 U2/U3 删除）",
        "Rating_Derating_Notes": "ECO-012 §4 勘误（E12-01）：§4 原文写「10µF/25V X5R 0603 C19702」，但 EDA 库 getByLcscIds(C19702) 实测 = CL10A106KP8NNNC 10µF ±10% **10V** X5R → 10V 档低于 C7 所在 12V_SEC 轨，不可用；改用同规格 0603 10µF/25V X5R **C96446**（CL10A106MA8NRNC，±20%，25V，EDA 库可解析）；0603 X5R 直流偏压降额明显（12V 下有效容量约 30–50%）→ 去耦用途接受，EVT 实测 12V_SEC 纹波；原 0805 X7R C15850 停用；位号 5→3（C_A2/C_A4 随 U2/U3 删除）",
        "Order_Note": "ECO-012：C96446（0603 10µF/25V X5R）；不用 C19702（实测 10V，E12-01）",
        "Source": "EDA v1.4 C15850 + ECO-012 §4 + 2026-12-19 EDA 库 getByLcscIds(C19702/C96446)（勘误 E12-01）",
    },
    "C_BKIN": {
        "Value_or_Spec": "100pF/50V C0G 0603（BKIN 封波滤波，靠 U8-1；ECO-012 0603 化）",
        "MPN": "CL10C101JB8NNNC（SAMSUNG 三星）",
        "LCSC": "C14858",
        "Footprint": "C0603",
        "Rating_Derating_Notes": "ECO-012 §4：0805→0603（C14858 = 100pF ±5% 50V C0G 0603）；C0G 温度特性不变（BKIN 滤波时序不变）；原 0805 C273672 停用",
        "Order_Note": "ECO-012：C14858（0603 100pF/50V C0G）",
        "Source": "EDA v1.4 C273672 + ECO-012 §4",
    },
    # ===== 磁件：L2/L3 现货锁型（docs/25） =====
    "L2": {
        "Category": "磁元件",
        "Value_or_Spec": "1.0mH ±10% 7.8A 插件环形电感（XR106125T102MV1L，祥如；ECO-012 立创现货锁型，替代 EE30 自绕）",
        "MPN": "XR106125T102MV1L（XR 祥如）",
        "LCSC": "C51484194",
        "Footprint": "IND-TH_L33.0-W15.6-P15.00-D1.5（33.0×15.6×10.0mm 插件）",
        "Function": "Boost 电感（Vbus→Q5 漏极，D5 续流；原 EE30/15/7 PC40 自绕 1mH 80T 停用）",
        "Rating_Derating_Notes": "ECO-012 §3 / docs/25 锁型：1.0mH ±10% @1kHz/0.3V；额定 7.8A±5%（峰值 7.8–10A）；81±2 匝 2UEW Ø1.0mm；磁环 106-125；−40~+130℃；33.0×15.6×10.0mm；DCR 未公开（同绕组 2mH 型 145mΩ max，估 0.13–0.15Ω）；Isat 富余（7.8A ≫ 2.5A 需求）；纹波 ΔIL 同 1.0mH 不变；高度 20→10mm；courtyard 945→514.8mm²",
        "Order_Note": "ECO-012 锁型（docs/25）：C51484194；立创现货 9，¥15.419@1+；到货 LCR 100Hz/1kHz 复测 L≥0.90mH；1.5A 偏置 L–I 与 DCR 实测（未公开，估 0.13–0.15Ω）；缺货回 ECO 不擅自替换",
        "Source": "ECO-012 §3 + docs/25-ECO-012磁件锁型-L2L3.md + 2026-12-19 EDA 库 getByLcscIds(C51484194)",
    },
    "L3": {
        "Category": "磁元件",
        "Value_or_Spec": "2.0mH ±20% 5A/Isat 8A 插件环形电感（XR106125T202MV1L-2S，祥如；ECO-012 立创现货锁型，替代 EE30 自绕）",
        "MPN": "XR106125T202MV1L-2S（XR 祥如）",
        "LCSC": "C52128410",
        "Footprint": "IND-TH_L32.0-W28.0-P28.00-D1.1（32.0×28.0×12.0mm 插件）",
        "Function": "Buck 电感（Q6 漏极/SW → VOUT_F；原 EE30/15/7 PC40 自绕 2.2mH 102T 停用）",
        "Rating_Derating_Notes": "ECO-012 §3 / docs/25 锁型：2.0mH ±20%（样品 2.04–2.30mH）@1kHz/0.25V；DCR 145mΩ max（样品 144.2–145.8mΩ）；IR 5A；Isat 8A；81 匝 Ø1.0mm；32.0×28.0×12.0mm；原 2.2mH −9.1%（在原 ±10% 下限 1.98mH 内）→ ΔIL 0.148→0.163A（+10%）、DCR 0.35→0.145Ω；高度 20→12mm；courtyard 1,890→1,410.8mm²；L3=2.0mH 下环路/纹波需仿真回归（ECO-012 §7.3）",
        "Order_Note": "ECO-012 锁型（docs/25）：C52128410；$6.2579@1+（≈¥45）；立创库存仅 20 且无合格第二货源 → 下单前必须复核库存，缺货回 ECO 不擅自替换；到货 LCR + 偏置复测",
        "Source": "ECO-012 §3 + docs/25-ECO-012磁件锁型-L2L3.md + 2026-12-19 EDA 库 getByLcscIds(C52128410)",
    },
    # ===== 库可解析替换：F1 / C2,C3 =====
    "F1": {
        "Value_or_Spec": "SGT520-2A T2AL250V（玻璃管保险丝 2A/250V 慢断，D5×L20mm，SET 赛尔特；ECO-012 换库内可解析 5×20）",
        "MPN": "SGT520-2A T2AL250V（SET 赛尔特）",
        "LCSC": "C2997153",
        "Footprint": "5×20mm 玻璃管 Ø5×L20（EDA 库封装 FUSE-SMD_L20.0-W5.2；配 F1-SOCKET C206887 座）",
        "Function": "输入保险丝（J1-1→F1→VIN_F→Q7）",
        "Rating_Derating_Notes": "ECO-005 E5-19 口径保留：2A/250V 延时型（慢断）、分断 35A@250VAC、−55~+125℃；稳态最大 1.44A=72% 额定；ECO-012 §5：原 C142702（0218002.MXP）在 EDA 客户端库缺失（getByLcscIds missing）→ 换库内可解析的 5×20 玻璃管慢断 2A/250V C2997153（实测：玻璃管保险丝 2A 250V 35A@250VAC D5×L20mm）；上电浪涌（M1 输入 + C0 220µF）I²t 需 EVT 实测复核",
        "Order_Note": "ECO-012：C2997153（SET 赛尔特 SGT520-2A T2AL250V，立创现货 2832）；原 C142702 不可用于 v2.0 原理图（库缺）；与 F1-SOCKET C206887（5×20 带盖座）配套；应急 泓达 C47278831 / C47278814（慢断 2A/250V 5×20）",
        "Source": "ECO-005 E5-19 + ECO-012 §5（库可解析替换） + 2026-12-19 EDA 库 getByLcscIds(C2997153)",
    },
    "F1-SOCKET": {
        "Order_Note": "ECO-012：座保留（C206887 库可解析，3D FUSE-TH_L22.6-W9.0-H13.5）；与 F1 C2997153 配套 ×1（可备 1）；替代：JDTfuse PTF45-J C55251144（5×20 座）/ xcfuse 9A.520SW1G1 C2927393（夹型 P=4.8mm，每管 2 只，无盖）",
        "Source": "ECO-005 E5-19 + 2026-12-19 EDA 库（C206887）+ ECO-012",
    },
    "C2": {
        "Value_or_Spec": "220µF/100V 105℃ 高频低阻电解（D16×25，P=7.5mm；ECO-012：C5178523 客户端库缺失 → 改库内可解析 C150382）",
        "MPN": "PXB100V220UF16*25（SAMYOUNG 三莹）",
        "LCSC": "C150382",
        "Footprint": "CAP-TH_D16.0-H25.0-P7.50（插件 D16×L25mm P=7.5mm）",
        "Function": "C2=Vboost 主电容（VBOOST→GND）；C3=输出主电容（VOUT_PRE→GND，F2 之前）",
        "Rating_Derating_Notes": "ECO-012 §5：C150382 = 220µF ±20% 100V，1.32A@100kHz（需求 ≥0.4A，3.3×），ESR 140mΩ@100kHz（原 C5178523 48mΩ），5000h@125℃；**D16×25 → 高度 25mm（较原 D16×20 +5mm），布局 v3 高度预算须按 25mm**；ESR 升高 → 纹波压降/温升 EVT 复测；备选 C430202（890mA@100kHz，100mΩ，D16×25）/ C1597294（720mA@120Hz）",
        "Order_Note": "ECO-012：C150382（立创现货/价格以下单页为准）；原 C5178523 在 EDA 客户端库缺失（getByLcscIds missing）不可用于 v2.0 原理图；到料复核 ESR/纹波",
        "Source": "ECO-005 E5-17/E5-20 + ECO-012 §5（库可解析替换） + 2026-12-19 EDA 库 getByLcscIds(C150382)",
    },
    # ===== 删除连带：保留位号的口径更新 =====
    "Q7": {
        "Value_or_Spec": "AOD4185（P-MOS −40V/40A/15mΩ，TO-252，AOS 原厂；仅 Q7 1 只）",
        "Function": "Q7=输入防反接（S=VIN_PROT、D=VIN_F）；ECO-012 取消 Q8 预充旁路（M1 最大容性负载 1000µF，C1 470µF 直接受控）",
        "Rating_Derating_Notes": "ECO-005 E5-22：AOS 原厂 C400894 替代缺货 C2984007（ISC）；Vdss −40V、Id −40A、Rds(on) 15mΩ@−10V（<20mΩ@−4.5V）、Vgs ±20V、Pd 62.5W、Qg 55nC；Vds 26V/24V（1.54×）；Q7 配 D12+RQ7G 10k（偏置 1.2–1.44mA，Vsg≈−12V）；ECO-012：Q8 删除（预充旁路/NTC1 一并取消，含 D13/RQ8GS/RQ9G/RQ9PD）",
        "Order_Note": "ECO-012：仅 Q7 1 只（原 Q7/Q8 ×2）；C400894（库存约 2,164，尽快）；备选 MSKSEMI AOD4185(MS) C22399561 / JSMSEMI AOD4185-JSM C18189874",
        "Source": "ECO-005 E5-22 + sourcing_v1.4 S-24（C400894 库存约 2,164） + ECO-012",
    },
    "D9": {
        "Value_or_Spec": "1N4148（快恢复开关二极管，DO-35；仅 D9 1 只）",
        "Function": "D9=U5（IR2110）自举二极管（ECO-012：D7/D8 随 U2/U3 删除）",
        "Rating_Derating_Notes": "自举电流仅 mA 级；反向电压余量足（具体 VR 档下单核对规格书）；紧贴 VB/VS；ECO-012：位号 3→1（D7/D8 随 U2/U3 删除）",
        "Order_Note": "ECO-012：仅 D9 1 只（可多备 1 只）；替代 UF4007/BAT54（应急）",
        "Source": "EDA v1.4 C7437620 + ECO-012",
    },
    "D12": {
        "Value_or_Spec": "BZT52C12（12V 稳压二极管，SOD-123，350mW 页面值/规格书 500mW；仅 D12 1 只）",
        "Function": "D12=Q7 栅-源 12V 钳位（阴极 C=VIN_PROT/Q7 源极，阳极 A=Q7_G）；ECO-012 取消 D13（Q8 预充删除）",
        "Rating_Derating_Notes": "Vz 12V（11.4–12.6V）；Zzt 25Ω；D12 偏置 (24−12)/10k≈1.2–1.44mA≥Izt；功耗 ~14–17mW ≪350mW；ECO-012：仅 D12 1 只（D13 随 Q8 取消）",
        "Order_Note": "ECO-012：仅需 D12 1 只（原 D12/D13 同料 2 只）；库存 230 偏紧（需 1，+备 1）→ 尽快下单；备选 NH C7427959 / SHIKUES C216721 / R+O C19077410",
        "Source": "ECO-005 E5-04/E5-05 + sourcing_v1.4 S-14 + ECO-012",
    },
    "D14": {
        "Value_or_Spec": "SS36（60V/3A 肖特基，SMA，5V 防倒灌串联二极管，ECO-010 新增；ECO-012 仅 D14 1 只）",
        "Rating_Derating_Notes": "ECO-010：5V 防倒灌串联二极管；60V/3A 肖特基 SMA；5V 支路电流 ≤80mA（U11 负载），Vf≈0.35–0.45V@0.1A → 5V_MCU≈4.55–4.65V（Blue Pill 板载 LDO 3.3V 输入余量足）；USB 5V 经 U1 板载二极管与 D14 反向隔离；反压 ≤5V ≪ 60V；ECO-012：D1–D4 删除 → 本料仅 D14 用 1 只",
        "Order_Note": "ECO-012：仅 D14 1 只（D1–D4 删除）；C52191496（SS36，SMA）MOQ 20 → 按 20 只下单（余作备件），每只约 ¥0.08–0.15；EDA v1.8 同步 140 件中的 D14 保留至 v2.0",
        "Source": "ECO-010（5V 防倒灌）+ 2026-12-19（C52191496） + ECO-012",
    },
    "U10": {
        "Value_or_Spec": "78M05（TO-252，次级 5V 稳压；ECO-012：U10 删除，仅 U11 1 只）",
        "Function": "U11 次级 5V（12V_SEC→5V_SEC：核心板/OLED/INA240/U8 VCC）；ECO-012：U10（ADuM1200 B 侧 5V）随 U4 删除",
        "Rating_Derating_Notes": "Vin=12V_SEC；U11 负载 ≤80mA、耗散 ~0.46W、铺铜 ≥100mm²；输入 12V 对 5V 压差 7V；ECO-012：位号 2→1（仅 U11）",
        "Order_Note": "ECO-012：仅 U11 1 只；替代任意 78M05（TO-252）；AMS1117-5.0 需注意输入压差/封装",
        "Source": "EDA v1.4 C2992579 + ECO-012",
    },
    "C0": {
        "Function": "输入储能（VIN_PROT→PGND，M1 输入侧；ECO-012：取消 NTC1+Q8/Q9 预充旁路）",
        "Rating_Derating_Notes": "ECO-005 E5-10/E5-20：必须 50V（26.4/35=1.33× 不足；50V/26.4V=1.89×）；纹波 2.3A@100kHz（需求 ≥1.2A，余量 1.9×）；ESR 30mΩ@100kHz；2000h@105℃；−55~+105℃；ECO-012：M1 最大容性负载 1000µF 指输出侧；输入侧 C0 220µF 直接由 VIN_PROT 上电（无预充，M1 输入欠压/过流保护在内）",
        "Source": "ECO-005 E5-10/E5-20 + sourcing_v1.4 S-17（2026-12-19 价格/库存补检索） + ECO-007 E7-09（库存口径改“以商城页为准”） + ECO-012",
    },
    "C1": {
        "Function": "Vbus 主电容（M1 +Vout=VBUS → −Vout=GND；ECO-012：Vbus 24V，容量 470µF < M1 最大容性负载 1000µF，直接受控免预充）",
        "Rating_Derating_Notes": "ECO-005 E5-14/E5-20：470µF/35V；纹波 3.8A@100kHz（需求 ≥1.5A，余量 2.5×）；ESR 16mΩ@100kHz；2000h@105℃；−55~+105℃；ECO-012：Vbus 由 21.5V 改 24V → 24/35=**1.46×**（仍 ≥1.4×，余量较原 1.63× 下降）；取消 NTC1+Q8/Q9 预充（M1 最大容性负载 1000µF，C1 470µF 直接受控）",
        "Source": "ECO-005 E5-14/E5-20 + sourcing_v1.4 S-18 + ECO-012",
    },
    "PS1": {
        "Function": "隔离辅助电源（VIN_PROT→12V_RAW→L4→12V_SEC；供 U5 VCC / U6 VDD / U11 输入）",
        "Source": "EDA v1.4 C970829 + sourcing 2026-12-19 + ECO-012（链路不变）",
    },
    "U5": {
        "Source": "ECO-005 E5-01 + EDA v1.4 C2967 + ECO-012（保留：Buck 高边驱动）",
    },
    "U6": {
        "Source": "EDA v1.4 C5804606 + R3 表 A + ECO-012（保留：Boost 低边驱动，RG5→Q5）",
    },
    "Q5": {
        "Source": "EDA v1.4 C2566 + ECO-010 + ECO-011 + ECO-012（保留：Boost 主开关 Q5 / Buck 高边 Q6）",
    },
    "D5": {
        "Source": "EDA v1.4 C142454 + ECO-012（保留：D5 Boost 升压 / D6 Buck 续流）",
    },
    "F2": {
        "Source": "ECO-006 E6-02/E6-05 + ECO-007 E7-02/E7-04/E7-07 + 2026-12-19（Littelfuse 2920L200 降额表） + ECO-012（保留）",
    },
    "L4": {
        "Source": "ECO-005 E5-17 + sourcing_v1.4 S-02 + ECO-012（保留）",
    },
    "C8": {
        "Source": "ECO-005 E5-07 + ECO-006 E6-06 + 2026-12-19 WebSearch（C89632 库存 108,710+；C13585） + ECO-012（保留 1206）",
    },
    "Rsh": {
        "Source": "ECO-005 E5-17 + sourcing_v1.4 S-01 + ECO-012（保留 2512）",
    },
    "R4": {
        "Source": "EDA v1.4 C175352 + ECO-012（保留 2512）",
    },
    "R5": {
        "Source": "EDA v1.4 C175347 + ECO-012（保留 2512）",
    },
    "C2B": {
        "Rating_Derating_Notes": "100V 对 65V=1.54×/55V=1.82×；EDA 为直插 5×11（BOM 原 1210 X7R MLCC）；ECO-012：非 0603 化范围（保留直插 5×11）",
        "Source": "EDA v1.4 C55565695 + ECO-012（保留）",
    },
    "U7": {
        "Source": "EDA v1.4 C2060768 + ECO-012（保留）",
    },
    "U8": {
        "Source": "ECO-005 E5-03 + EDA v1.4 C67470 + ECO-006（R3R-05） + ECO-007 E7-05 + ECO-012（保留）",
    },
    "RP1": {
        "Source": "EDA v1.4 C48641779 + ECO-012（保留）",
    },
    "J1": {
        "Source": "ECO-005 E5-18 + sourcing_v1.4 S-07 + ECO-006 E6-05 + ECO-012（保留）",
    },
    "J3": {
        "Source": "ECO-005 E5-12 + EDA v1.4 C2691448 + R3 表 A（MOQ 20） + ECO-012（保留）",
    },
    "K1": {
        "Source": "ECO-005 E5-17 + sourcing_v1.4 S-04 + ECO-012（保留）",
    },
    "H1": {
        "Source": "ECO-010 + 2026-12-19 WebSearch（C53244563；C53202183 库存 1236；C7500785 库存 1159） + ECO-012（保留）",
    },
    "U1": {
        "Source": "ECO-010（自备，不采购）+ EDA v1.8 C22396880 + BOM v1.6 + ECO-012（保留）",
    },
    "D10": {
        "Source": "EDA v1.8 C2295 + ECO-012（保留 0805 LED）",
    },
    "D11": {
        "Source": "EDA v1.8 C2297 + ECO-012（保留 0805 LED）",
    },
    "C3D": {
        "Source": "EDA v1.8 C28233 + ECO-012（保留 0805：0603/100V 余量差，§4）",
    },
    "TVS1": {
        "Source": "ECO-005 E5-10 + sourcing_v1.4 S-12 + ECO-007 E7-08 勘误（C178227 已同步） + ECO-012（保留）",
    },
    "PCB1": {
        "Value_or_Spec": "4 层板 1.6mm 外层 1oz，100×100mm（5 片/套；ECO-012 布局 v3：顶面除小阻容外全部器件 / 底面仅 0603 阻容）",
        "Rating_Derating_Notes": "ECO-010/011/012：板框 100×100mm，4 层 1.6mm 外层 1oz；4×M3 非金属化安装孔孔心 (6,5)(94,6)(32.5,84)(32.5,15)（Ø3.2mm，孔禁布 r=4.6 全层无铜）；隔离带 X=37.5–43.5mm（6mm 全层无铜：填充/导线/铺铜/内电层全禁，不禁元件；跨带件 ECO-012：M1/PS1（ADuM1200 已删））；不设 2mm 贯穿铣槽；ECO-012 布局 v3：顶面 = 除 0603 阻容外全部器件（88 器件中约 69 颗 0603 阻容放底面，按 IC 背面对位），底面仅 0603 阻容（≈420–450mm²，<10%）；顶面需求 6.29×10³ mm²（扣除隔离带+孔+U1 排母窗），≤85% 门禁待布局 v3 实测",
        "Order_Note": "【Gerber 未产出前不下 PCB 单】；5 片/套合计估 ¥55–95（不计入 ¥500 约束，不含运费）；需 PCB 布线/DRC 0 error/DFM 完成后再下单；安装孔 4×M3 孔心 (6,5)(94,6)(32.5,84)(32.5,15)；ECO-012 布局 v3 未重跑前，本行为规范口径",
        "Source": "ECO-010/011 + ECO-012 §6（布局 v3）+ ECO-006 E6-07 + 负责人拍板 #3",
    },
    "BASE1": {
        "Source": "ECO-010/011（100×100 孔位 v1.9）+ ECO-007 E7-06 + sourcing_v1.4 S-28 + ECO-012（沿用，布局 v3 孔位不变）",
    },
    "ENCL1": {
        "Rating_Derating_Notes": "ECO-012 §6：布局 v3 板框 100×100mm 双面（顶面除小阻容外全部器件：M1 12.7mm、L2 10mm、L3 12mm、C2/C3 25mm（C150382 加高 5mm）、F1 座约 22mm；底面仅 0603 阻容）→ 外壳随板框与最终高度；选配项，不计入 ¥500 约束；价格估 ¥15–30",
        "Source": "ECO-010/011 + ECO-012 §6（布局 v3）+ ECO-007 E7-06",
    },
    "W1": {
        "Source": "EDA v1.4 + ECO-012（保留）",
    },
    "TRM1": {
        "Source": "EDA v1.4 + ECO-012（保留）",
    },
    "DUP1": {
        "Source": "EDA v1.4 + ECO-012（保留）",
    },
    "SC1": {
        "Source": "EDA v1.4 + ECO-012（保留）",
    },
    "SW1": {
        "Source": "EDA v1.4 + ECO-012（保留）",
    },
    "ST1": {
        "Source": "ECO-010 + ECO-012（保留：ST5–8 16mm OLED 立柱）",
    },
    "ST5": {
        "Source": "ECO-010 H-01（16mm）+ ECO-012（保留）",
    },
    "J1P": {
        "Source": "ECO-006 E6-05 + ECO-012（保留）",
    },
    "TP1": {
        "Source": "EDA v1.4 + ECO-012（保留 DNP）",
    },
    "SNBR1": {
        "Source": "ECO-005 + ECO-012（保留 DNP：Q5/Q6 RC 吸收位）",
    },
    "SNBC1": {
        "Source": "ECO-005 + ECO-012（保留 DNP）",
    },
    "INJ_VOUT": {
        "Source": "ECO-005 + ECO-012（保留 DNP）",
    },
}


def rows_v20():
    src = read_v18()
    out = []
    for r in src:
        r = dict(r)
        ds = g.expand_designators(r["Designator"])
        key = ds[0]
        keep = [d for d in ds if d not in DELETE53 and d not in MERGE_INTO and d not in ROW_DELETE]
        if not keep:
            continue
        if key == "R7":
            keep = keep + ["R11"]  # R11 并入 10k 组（同料 0603）
        r["Designator"] = ",".join(keep)
        dnp = g._is_dnp(r)
        r["Qty"] = "0" if dnp else str(len(keep))
        ov = OVERRIDES.get(key)
        if ov:
            r.update(ov)
        out.append(r)
        if key == "PS1":
            m1 = {k: "" for k in FIELDS}
            m1.update({"Designator": "M1", "Qty": "1", "Category": "IC/模块"})
            m1.update(OVERRIDES["M1"])
            out.append(m1)
    # 校验：M1 仅 1 行
    assert sum(1 for r in out if r["Designator"] == "M1") == 1
    return out


# ---------------- 预算 ----------------
PRICE20 = dict(g.PRICE18)
PRICE20.update({
    "M1": (35.0, 55.0, "TVRB2424YMD-30WR3（C5441760，30W 隔离 DC-DC 模块）估 ¥35–55/只（以下单页为准）"),
    "U11": (0.4, 0.6, "78M05 估 ¥0.4–0.6/只（同 v1.8 U10/U11）"),
    "L2": (14.5, 16.5, "C51484194 ¥15.419@1+（docs/25 锁型）"),
    "L3": (43.0, 47.0, "C52128410 $6.2579@1+ ≈ ¥45（docs/25 锁型）"),
    "F1": (0.35, 0.80, "C2997153 SGT520-2A T2AL250V（SET 赛尔特 5×20 慢断 2A/250V，已由 EDA 库确认料号，价格估）"),
    "C2": (3.5, 6.0, "C150382 PXB100V220UF16*25（220µF/100V D16×25，价格估）"),
    "D9": (0.03, 0.06, "1N4148 估 ¥0.05/只（同 v1.8 D7）"),
    "C6": (0.04, 0.09, "C15849 1µF/50V X5R 0603 估 ¥0.05–0.08"),
    "RG5": (0.008, 0.02, "C22859 10Ω 0603 1% 估"),
    # 0603 阻容单价（估，以下单页为准）
    "R1": (0.008, 0.02, "C25803 100kΩ 0603 1% 估"),
    "R6": (0.008, 0.02, "C23186 5.1kΩ 0603 1% 估"),
    "R7": (0.005, 0.012, "C25804 10kΩ 0603 1% 估"),
    "R8": (0.008, 0.02, "C23159 4.3kΩ 0603 1% 估"),
    "R10": (0.012, 0.03, "C22848 1.74kΩ 0603 1% 估"),
    "RS1": (0.008, 0.02, "C22775 100Ω 0603 1% 估"),
    "RL10": (0.008, 0.02, "C21190 1kΩ 0603 1% 估"),
    "C0B": (0.012, 0.035, "C14663 100nF/50V 0603 X7R 估"),
    "C31": (0.012, 0.03, "C57112 10nF/50V 0603 X7R 估"),
    "C34": (0.012, 0.03, "C1588 1nF/50V 0603 X7R 估"),
    "C7": (0.20, 0.45, "C96446 10µF/25V 0603 X5R 估"),
    "C_BKIN": (0.06, 0.14, "C14858 100pF/50V 0603 C0G 估"),
})
for _k in ("F1-SOCKET",):
    PRICE20[_k] = g.PRICE18[_k]

BUDGET_CATS = ["IC/模块", "MOSFET", "二极管", "保护", "磁元件", "电容", "采样/精密", "通用阻容(KIT)",
               "接口/结构", "结构/绝缘"]
EXCLUDE_CATS = ("结构/选配（不计入预算）", "PCB（不计入预算）", "自备（已有，不采购）")


def budget_v20(R):
    cats = {c: {"low": 0.0, "high": 0.0} for c in BUDGET_CATS}
    for r in R:
        if g._is_dnp(r):
            continue
        k = g._first_des(r)
        if k not in PRICE20:
            raise KeyError("PRICE20 missing: " + k)
        lo, hi, _ = PRICE20[k]
        q = int(r["Qty"])
        cat = r["Category"]
        if cat in EXCLUDE_CATS:
            continue
        if cat not in cats:
            raise KeyError("budget category not mapped: " + cat)
        cats[cat]["low"] += q * lo
        cats[cat]["high"] += q * hi
    tot_lo = round(sum(v["low"] for v in cats.values()), 2)
    tot_hi = round(sum(v["high"] for v in cats.values()), 2)
    rows = [{"category": c, "low": round(v["low"], 2), "high": round(v["high"], 2)} for c, v in cats.items()]
    return {"currency": "CNY",
            "basis": "1 套样机，BOM 表列数量（不含自备 U1，不计价）；含税参考价（2026-12-19 估算/检索，以下单页为准）；不含运费、不含 PCB、不含已有 OLED/工具；ECO-012 变更已计入：删 53 项（逆变级/自绕磁件/ADuM1200/78M12 等）+ 新增 M1（估 ¥35–55）+ L2/L3 现货锁型（¥15.42 / ≈¥45）+ F1/C2·C3 库可解析替换 + 0603 阻容（单价估）；M1 单价为估算，须以下单页复核",
            "rows": rows, "total_low": tot_lo, "total_high": tot_hi, "cap": BUDGET_CAP, "within_cap": tot_hi <= BUDGET_CAP,
            "excluded": {"自备已有 U1（Blue Pill，1 件，¥0）": "自备（已有，不采购、不计价）",
                         "选配外壳 ENCL1（适配 100×100，估 ¥15–30）": "选配，不计入约束",
                         "PCB 5 片/套 100×100mm（估 ¥55–95/套）": "ECO-010/011/012，不计入 ¥500 约束，Gerber 未产出前不下单",
                         "运费（立创 1–2 单 + 外购，估 ¥40–75）": "不计入约束（负责人口径）",
                         "MAT1 自绕辅材 / 漆包线 / 磁芯材料包": "随 T1/L1/L2/L3 删除（ECO-012 全现货化）"}}


# ---------------- 校验 ----------------
EDA88 = None  # 延迟计算


def eda_set_from_map18():
    m = json.loads(MAP18.read_text(encoding="utf-8"))
    return [it["designator"] for it in m["items"]]


def map_v20(R):
    """LCSC_MAP_v2.0.json：88 个 EDA 位号（MAP v1.8 140 − 53 + M1），逐位号取 BOM v2.0 行的采购身份。"""
    m18 = json.loads(MAP18.read_text(encoding="utf-8"))
    by_des = {}
    for r in R:
        for d in g.expand_designators(r["Designator"]):
            by_des[d] = r
    items = []
    for it in m18["items"]:
        d = it["designator"]
        if d in DELETE53:
            continue
        r = by_des.get(d)
        if r is None:
            raise KeyError("EDA designator missing in BOM v2.0: " + d)
        ec12 = ""
        if it.get("ec7_changes"):
            ec12 = it["ec7_changes"]
        new = dict(it)
        new.update({"final_lcsc": r["LCSC"], "mpn": r["MPN"], "value": r["Value_or_Spec"],
                    "footprint_bom": r["Footprint"]})
        # ECO-012 变更说明
        ch = ECO12_MAP_NOTES.get(d)
        new["ec12_changes"] = ch if ch else (("ECO-012：随行更新：" + OVERRIDES.get(g._first_des(r), {}).get("Value_or_Spec", "")[:0]) if False else ch)
        if ch is None:
            new["ec12_changes"] = "ECO-012：不改料（随 0603 化/删除联动见同行）" if d in EDA_CHANGED12 else ""
        new["note"] = MAP_NOTE.get(d, new.get("note", ""))
        items.append(new)
    r1 = by_des["M1"]
    m1 = {"designator": "M1", "final_lcsc": r1["LCSC"], "mpn": r1["MPN"],
          "value": r1["Value_or_Spec"], "footprint_bom": r1["Footprint"], "ec7_changes": "",
          "ec12_changes": "ECO-012 新增（替代 T1+Q1–Q4+U2/U3+U4+D1–D4 等 53 项）",
          "note": "+Vin=VIN_PROT、−Vin=PGND、+Vout=VBUS、−Vout=GND；Ctrl/Trim NC；EDA 库 getByLcscIds 实测可解析"}
    items.append(m1)
    # M1 插到 L4 之后（按序稳定）
    items.sort(key=lambda x: _natkey(x["designator"]))
    non_eda = []
    for r in R:
        ds = g.expand_designators(r["Designator"])
        if any(d in by_des and by_des[d] is r and d not in EDA_SET for d in ds):
            if not any(d in EDA_SET for d in ds):
                non_eda.append({"designators": r["Designator"], "qty": int(r["Qty"]) if r["Qty"].isdigit() else r["Qty"],
                                "category": r["Category"], "final_lcsc": r["LCSC"], "mpn": r["MPN"],
                                "value": r["Value_or_Spec"], "footprint_bom": r["Footprint"],
                                "note": r["Order_Note"][:300]})
    meta = {
        "version": "v2.0", "eco": "ECO-012", "date": DATE,
        "purpose": "88 个 EDA 位号（ECO-012：140 − 53 删除 + M1 新增）→ BOM v2.0 最终采购身份（全立创现货化、0603 阻容、L2/L3 现货锁型、F1/C2·C3 库可解析替换）",
        "source": "LCSC_MAP_v1.8.json（140 项）− ECO-012 §2 删除 53 项 + M1 + BOM_v2.0.csv + docs/25 磁件锁型 + 2026-12-19 EDA 库 getByLcscIds 实测",
        "count": len(items), "eda_components": 88,
        "eda_sync": "原理图 v2.0 尚未生成（ECO-012 §7.2 进行中）：本 MAP 为 v2.0 生成器/原理图 v2.0 的料号依据，待 EDA v2.0 实产后再做 88/88 crosscheck",
        "self_wind_designators": [], "self_wind_policy": "ECO-012 全现货化：已无自绕磁件（T1/L1/L2/L3 全部删除或改立创现货）；L2=C51484194、L3=C52128410",
        "ec12_changes": [
            {"designator": "M1", "change": "新增 TVRB2424YMD-30WR3 C5441760（30W 隔离 DC-DC 模块）"},
            {"designator": "53 项删除", "change": "Q1–Q4,U2,U3,U4,U9,U10,T1,D1–D4,D7,D8,D13,C_DC1,C_DC2,R_DC,C4,C5,RG1–4,RGS1–4,RIN1/2,RSD1/2,TVS2–6,NTC1,Q8,Q9,RQ8GS,RQ9G,RQ9PD,L1,R9,C_A1–A6"},
            {"designator": "0603 化", "change": "8 组电阻 + 6 组电容 0805→0603（ECO-012 §4）；10µF/25V 用 C96446（E12-01 勘误：C19702 实测 10V）"},
            {"designator": "L2/L3", "change": "立创现货锁型 C51484194 / C52128410（docs/25）"},
            {"designator": "F1 / C2,C3", "change": "库可解析替换 C2997153 / C150382"},
        ],
        "verify_vs_bom_v20": "逐位号 final_lcsc/mpn/value/footprint_bom = BOM v2.0 行；见 tools/bom/gen_bom_v20.py check_v20",
        "base_check": {"map_v18_items": len(m18["items"]), "deleted": len(DELETE53), "added": 1, "items": len(items)},
    }
    return {"meta": meta, "items": items, "non_eda_items": non_eda}


def _natkey(s):
    import re
    parts = re.split(r"(\d+)", s)
    return [int(p) if p.isdigit() else p for p in parts]


# EDA 88 位号集合（MAP v1.8 − 53 + M1）
EDA_SET = set(eda_set_from_map18()) - set(DELETE53) | {"M1"}

# 逐位号 ECO-012 说明（MAP ec12_changes）；仅列有实质变更的
_0603_R = {"R1": "C25803 100k", "R2": "C25803 100k", "R3": "C25803 100k", "R6": "C23186 5.1k",
           "R7": "C25804 10k", "RBP1": "C25804 10k", "RGS5": "C25804 10k", "RGS6": "C25804 10k",
           "RIN3": "C25804 10k", "RQ7G": "C25804 10k", "RSD3": "C25804 10k", "R_OCP": "C25804 10k",
           "R11": "C25804 10k（并入 10k 组）", "R8": "C23159 4.3k", "R10": "C22848 1.74k",
           "RS1": "C22775 100Ω", "RS2": "C22775 100Ω", "RS3": "C22775 100Ω", "RS4": "C22775 100Ω",
           "RG5": "C22859 10Ω", "RG6": "C22859 10Ω", "RL10": "C21190 1k", "RL11": "C21190 1k",
           "C0B": "C14663 100nF", "C_A7": "C14663 100nF", "C_A8": "C14663 100nF", "C_A10": "C14663 100nF",
           "C_A12": "C14663 100nF", "C_D1": "C14663 100nF", "C_D2": "C14663 100nF", "C_DEC_U5": "C14663 100nF",
           "C_DEC_U6": "C14663 100nF", "C_DEC_U7": "C14663 100nF", "C_DEC_U8": "C14663 100nF", "C_OCP": "C14663 100nF",
           "C31": "C57112 10nF", "C32": "C57112 10nF", "C33": "C57112 10nF", "C34": "C1588 1nF",
           "C6": "C15849 1µF", "C7": "C96446 10µF/25V（E12-01）", "C_A11": "C96446 10µF/25V（E12-01）",
           "C_D3": "C96446 10µF/25V（E12-01）", "C_BKIN": "C14858 100pF C0G"}
ECO12_MAP_NOTES = {
    "M1": "ECO-012 新增（C5441760 TVRB2424YMD-30WR3，30W 隔离模块）",
    "L2": "ECO-012 锁型：C51484194 XR106125T102MV1L（1.0mH 7.8A，33.0×15.6×10.0mm）",
    "L3": "ECO-012 锁型：C52128410 XR106125T202MV1L-2S（2.0mH 5A/Isat 8A，32.0×28.0×12.0mm）",
    "F1": "ECO-012：C142702 库缺 → C2997153 SGT520-2A T2AL250V（5×20 玻璃管慢断 2A/250V）",
    "C2": "ECO-012：C5178523 库缺 → C150382 PXB100V220UF16*25（D16×25，ESR 140mΩ）",
    "C3": "ECO-012：C5178523 库缺 → C150382 PXB100V220UF16*25（D16×25，ESR 140mΩ）",
    "Q7": "ECO-012：Q8 删除 → 仅 Q7（防反接）",
    "D9": "ECO-012：D7/D8 删除 → 仅 D9（U5 自举）",
    "D12": "ECO-012：D13 删除 → 仅 D12（Q7 钳位）",
    "D14": "ECO-012：D1–D4 删除 → 仅 D14（5V 防倒灌）",
    "U11": "ECO-012：U10 删除 → 仅 U11（5V_SEC）",
    "C0": "ECO-012：取消 NTC1+Q8/Q9 预充；C0 保留（M1 输入侧）",
    "C1": "ECO-012：Vbus 24V（24/35=1.46×）；M1 最大容性负载 1000µF 合规",
    "PS1": "ECO-012：保留（隔离辅助电源 12V_SEC/5V_SEC 不变）",
}
for _d, _s in _0603_R.items():
    ECO12_MAP_NOTES[_d] = "ECO-012 0603 化：→ " + _s
EDA_CHANGED12 = set(_0603_R) | {"M1", "L2", "L3", "F1", "C2", "C3", "Q7", "D9", "D12", "D14", "U11", "C0", "C1"}
MAP_NOTE = {
    "M1": "+Vin=VIN_PROT −Vin=PGND +Vout=VBUS −Vout=GND；Ctrl/Trim NC；25.4×25.4×12.7mm；EDA 库 getByLcscIds 实测可解析（库存 79）",
    "L2": "1.0mH ±10% 7.8A；81 匝 Ø1.0mm；DCR 未公开（估 0.13–0.15Ω）；现货 9，¥15.419@1+",
    "L3": "2.0mH ±20%；DCR 145mΩ max；IR 5A / Isat 8A；32×28×12mm；现货仅 20 无第二货源，下单前复核",
    "F1": "5×20 玻璃管慢断 2A/250V 35A@250VAC；配 F1-SOCKET C206887；立创库存 2832",
    "C2": "220µF ±20% 100V；1.32A@100kHz；ESR 140mΩ；D16×25 P7.5；高 25mm（布局 v3 高度按此）",
    "C3": "220µF ±20% 100V；1.32A@100kHz；ESR 140mΩ；D16×25 P7.5；高 25mm（布局 v3 高度按此）",
    "C7": "10µF/25V X5R 0603 C96446；不用 C19702（实测 10V，E12-01）；12V 偏压下有效容量约 30–50%",
    "Q7": "Q7=输入防反接；Q8 预充旁路已删（ECO-012）",
    "D9": "D9=U5 自举二极管；D7/D8 已删",
    "D12": "D12=Q7 栅源 12V 钳位；D13 已删",
    "D14": "D14 5V 防倒灌；D1–D4 已删；MOQ 20 按 20 只下单",
    "U11": "78M05 次级 5V（12V_SEC→5V_SEC）；U10 已删",
    "C0": "输入储能 220µF/50V 固态；取消预充（M1 输入侧）",
    "C1": "Vbus 主电容 470µF/35V 固态；24/35=1.46×；< M1 最大容性负载 1000µF",
}


def check_v20(R):
    problems, warnings = [], []
    seen, qty_bad = {}, []
    for i, r in enumerate(R):
        ds = g.expand_designators(r["Designator"])
        q = int(r["Qty"])
        dnp = g._is_dnp(r)
        if q != len(ds) and not (dnp and q == 0):
            qty_bad.append({"row": i + 1, "designator": r["Designator"], "qty": q, "count": len(ds)})
        for d in ds:
            if d in seen:
                problems.append(f"duplicate designator {d} (rows {seen[d] + 1} and {i + 1})")
            seen[d] = i
        if not (r["Function"] and r["Value_or_Spec"] and r["Category"]):
            problems.append(f"row {i + 1}: missing function/value/category")
    all_des = set(seen)
    # 88 器件集合（EDA/MAP 口径）
    map18_des = set(eda_set_from_map18())
    expect88 = (map18_des - set(DELETE53)) | {"M1"}
    b = budget_v20(R)

    # BOM 电子器件数 = BOM 行位号（含非 EDA 电子件如 F1-SOCKET/J1P/J2P/K2? 不含结构/线材/PCB/DNP）
    NON_DEVICE_PREFIX = ("ST", "SC", "SW", "BASE", "ENCL", "W", "TRM", "DUP", "TP", "SNBR", "SNBC", "INJ", "PCB", "ENCL")
    dev_des = [d for d in all_des if not g._is_dnp({"Order_Note": ""}) ]
    # 上面不够精确，改为按行
    dev_des = []
    for r in R:
        if g._is_dnp(r):
            continue
        if r["Category"] in ("结构/绝缘", "结构/选配（不计入预算）", "PCB（不计入预算）"):
            continue
        dev_des += g.expand_designators(r["Designator"])
    non_dev = [d for d in dev_des if d in NON_EDA_ELEC]

    checks = {
        "器件数 = 88（EDA 器件位号，排除 F1-SOCKET/J1P/J2P/H1/H2 板外或非 EDA 件）": len([d for d in dev_des if d not in NON_EDA_ELEC]) == 88,
        "88 位号集合 = MAP v1.8 140 − 53 删除 + M1（逐位号一致）": set(dev_des) - set(non_dev) == expect88,
        "删除清单 53 位号全部不在 BOM/MAP 中": not (set(DELETE53) & all_des) and len(DELETE53) == 53,
        "M1 在列（C5441760 / TVRB2424YMD-30WR3 / PWRM-TH 封装）": any(r["Designator"] == "M1" and r["LCSC"] == "C5441760" and "TVRB2424YMD-30WR3" in r["MPN"] for r in R),
        "L2 = C51484194（XR106125T102MV1L）": any(r["Designator"] == "L2" and r["LCSC"] == "C51484194" for r in R),
        "L3 = C52128410（XR106125T202MV1L-2S）": any(r["Designator"] == "L3" and r["LCSC"] == "C52128410" for r in R),
        "F1 = C2997153（5×20 玻璃管慢断 2A/250V，库可解析）": any(r["Designator"] == "F1" and r["LCSC"] == "C2997153" for r in R),
        "C2/C3 = C150382（220µF/100V D16×25）": any(r["Designator"] == "C2,C3" and r["LCSC"] == "C150382" and "D16.0-H25.0" in r["Footprint"] for r in R),
        "0603 化电阻 8 组（0603 LCSC 与 ECO-012 §4 指定一致，封装 R0603）": _check_0603(R, "R0603", {"C25804": 9, "C25803": 3, "C23186": 1, "C23159": 1, "C22848": 1, "C22775": 4, "C22859": 2, "C21190": 2}),
        "0603 化电容 6 组（C14663 12 / C15849 1 / C57112 3 / C1588 1 / C14858 1 / C96446 3；封装 C0603）": _check_0603(R, "C0603", {"C14663": 12, "C15849": 1, "C57112": 3, "C1588": 1, "C14858": 1, "C96446": 3}),
        "E12-01 勘误：10µF/25V 0603 用 C96446，未使用 C19702（实测 10V）": not any(r["LCSC"] == "C19702" for r in R),
        "保留原封装（非 0603 化）：C3D=C28233/C0805、C8=C89632/C1206、D10/D11 0805、Rsh/R4/R5 2512": _check_keep(R),
        "Qty = 位号个数（逐行，DNP 行 Qty=0）": not qty_bad,
        "无重复位号": len(all_des) == sum(len(g.expand_designators(r["Designator"])) for r in R),
        "无自绕料号残留（自绕（外购磁材））": not any("自绕" in r["LCSC"] for r in R),
        "LCSC 列格式：电子料 C 开头 / 非电子外部件白名单（自备、外购、DNP、嘉立创 PCB）": _check_lcsc(R),
        "DNP 预留行保留（TP/SNBR/SNBC/INJ 共 4 行，Qty=0；TP1–TP20 20 位号）": sum(1 for r in R if g._is_dnp(r)) == 4 and any(len(g.expand_designators(r["Designator"])) == 20 and int(r["Qty"]) == 0 for r in R),
        "预算 ≤ ¥500（含 M1 估算）": b["within_cap"] and b["total_high"] <= BUDGET_CAP,
        "U1 自备（C22396880，不采购）+ H1/H2 排母 + 结构件保留": _find(R, "U1") is not None and _find(R, "H1,H2") is not None and _find(R, "BASE1") is not None,
        "R11 并入 10k 组（不单独成行）；RG1–4/RGS1–4/RIN1–2/RSD1–2 已删": _find(R, "R11") is None and _find(R, "R7,RBP1,RGS5,RGS6,RIN3,RQ7G,RSD3,R_OCP,R11") is not None,
        "总行数 68±（v1.8 80 行 − 删除 16 行 + M1；R11 并入不多行）": 55 <= len(R) <= 75,
    }
    for k, v in checks.items():
        if not v:
            problems.append("CHECK FAILED: " + k)
    total_qty = sum(int(r["Qty"]) for r in R)
    purchase_qty = sum(int(r["Qty"]) for r in R if r["Category"] not in ("自备（已有，不采购）",))
    chk = {"version": "v2.0", "eco": "ECO-012", "date": DATE, "rows": len(R), "total_qty": total_qty,
           "purchase_qty": purchase_qty, "checks": checks, "problems": problems, "warnings": warnings,
           "budget": b, "qty_bad": qty_bad,
           "deleted": len(DELETE53), "device_count": len([d for d in dev_des if d not in NON_EDA_ELEC]),
           "erratum": "E12-01：ECO-012 §4 写 10µF/25V 0603 = C19702，EDA 库实测 C19702 为 10µF/10V → 改用 C96446（10µF/25V X5R 0603，库可解析）"}
    chk["pass"] = (not problems) and all(checks.values())
    return chk


NON_EDA_ELEC = ("F1-SOCKET", "J1P", "J2P", "H1", "H2")


def _find(R, des):
    for r in R:
        if r["Designator"] == des:
            return r
    return None


def _check_0603(R, fp, want):
    got = {}
    for r in R:
        if r["Footprint"] == fp and r["LCSC"].startswith("C"):
            got[r["LCSC"]] = got.get(r["LCSC"], 0) + int(r["Qty"])
    return got == want


def _check_keep(R):
    spec = [("C3D", "C28233", "C0805"), ("C8", "C89632", "C1206"), ("D10", "C2295", None), ("D11", "C2297", None),
            ("Rsh", "C5127854", "R2512"), ("R4", "C175352", "R2512"), ("R5", "C175347", "R2512")]
    for d, lcsc, fp in spec:
        r = _find(R, d)
        if r is None or r["LCSC"] != lcsc:
            return False
        if fp and not r["Footprint"].startswith(fp):
            return False
    return True


def _check_lcsc(R):
    ok_exact = {"自备（已有，不采购）": None}
    for r in R:
        l = r["LCSC"].strip()
        if l.startswith("C") and l[1:].isdigit():
            continue
        if g._is_dnp(r):
            if l in ("DNP（不买）",):
                continue
            return False
        if l in ("自备已有（不采购）", "已有核心板；不自购；板上焊 H1/H2 两排母座后插装", "外购（淘宝/五金）", "立创FA/外购（非LCSC）",
                 "外购（选配）", "嘉立创 PCB 下单（非LCSC）", "外购（淘宝/五金）"):
            continue
        if l == "C22396880":
            continue
        return False
    return True


def summary_v20(R, chk):
    b = chk["budget"]
    L = []
    L += [f"# BOM v2.0 摘要（ECO-012 全立创现货化 · 0603 化 · L2/L3 锁型 · 2026-12-19）", "",
          f"- 文件：`hardware/bom/BOM_v2.0.csv`（**{chk['rows']} 行 / {chk['total_qty']} 件**（含自备 U1 1 件、PCB 5 片、选配外壳 1）；**采购件数 {chk['purchase_qty']}（不含自备 U1）**）；**电子器件 {chk['device_count']} 个位号（= ECO-012：140 − 53 + 1）**；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（`hardware/bom/bom_v2.0_check.json`，{sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} 项通过）",
          f"- 预算（含税估，1 套）：**¥{b['total_low']:.2f}–{b['total_high']:.2f}**（≤ ¥{b['cap']} 约束，{'PASS' if b['within_cap'] else 'FAIL'}；v1.8 为 ¥222.27–363.70）；不含 PCB/运费/选配外壳/已有 U1",
          "- 基线：`hardware/bom/BOM_v1.8.csv`（ECO-011）；v1.2–v1.8 历史文件逐字节不变", "",
          "## 1. ECO-012 变更总览", "",
          "| 项 | 内容 | 依据 |", "|---|---|---|",
          "| 隔离级 | 新增 **M1 = TVRB2424YMD-30WR3（C5441760）** 30W 隔离 DC-DC 模块（18–36V→24V/1.25A，1.5kVrms，1″×1″ DIP 25.4×25.4×12.7mm） | ECO-012 §2 |",
          "| 删除 53 项 | Q1–Q4、U2、U3、U4、U9、U10、T1、D1–D4、D7、D8、D13、C_DC1/2、R_DC、C4、C5、RG1–4、RGS1–4、RIN1/2、RSD1/2、TVS2–6、NTC1、Q8、Q9、RQ8GS、RQ9G、RQ9PD、L1、R9、C_A1–A4、C_A5、C_A6 | ECO-012 §2 |",
          "| 磁件锁型 | **L2 = C51484194**（XR106125T102MV1L，1.0mH ±10% 7.8A，33.0×15.6×10.0mm，¥15.419@1+）；**L3 = C52128410**（XR106125T202MV1L-2S，2.0mH ±20% DCR 145mΩ max IR 5A Isat 8A，32×28×12mm，$6.2579@1+，现货仅 20） | docs/25 / ECO-012 §3 |",
          "| 0805→0603 | 电阻 8 组（C25804/C25803/C23186/C23159/C22848/C22775/C22859/C21190）；电容 6 组（C14663/C15849/C57112/C1588/C14858/C96446）；参数不变 | ECO-012 §4 |",
          "| 库可解析替换 | **F1 → C2997153**（SGT520-2A T2AL250V，SET 赛尔特 5×20 玻璃管慢断 2A/250V，库存 2832；原 C142702 库缺）；**C2/C3 → C150382**（PXB100V220UF16*25，220µF/100V D16×25 ESR 140mΩ；原 C5178523 库缺） | ECO-012 §5 |",
          "", "## 2. 勘误 E12-01（本轮发现，需甲方知悉）", "",
          "- ECO-012 §4 写「10µF/25V X5R 0603 **C19702**」；2026-12-19 EDA 库 `getByLcscIds(C19702)` 实测 = **CL10A106KP8NNNC，10µF ±10% 10V X5R 0603**（不是 25V）→ 10V 档低于 C7 所在 **12V_SEC** 轨，**不可用**。",
          "- BOM v2.0 改用同规格 **C96446（CL10A106MA8NRNC，10µF ±20% 25V X5R 0603，库可解析）**；0603 X5R 10µF 在 12V 偏压下有效容量约 30–50%，去耦用途可接受，EVT 需实测 12V_SEC 纹波。",
          "- 另：C_M1O（可选输出去耦，原文写 10µF/50V 0603 C19702）同样不成立（0603 10µF 最高 25V）→ 不计入 88 器件；24V Vbus 就近去耦改为可选 1µF/50V 0603 C15849 或保留 0805 10µF/50V。",
          "", "## 3. 相对 v1.8 的位号/数量变化（摘要）", "",
          "| 行 | v1.8 | v2.0 | 备注 |", "|---|---|---|---|",
          "| Q7,Q8 | 2 | **Q7 1** | Q8 预充旁路删除（M1 最大容性负载 1000µF，C1 470µF 直接受控） |",
          "| D7,D8,D9 | 3 | **D9 1** | 仅 U5 自举二极管 |",
          "| D12,D13 | 2 | **D12 1** | 仅 Q7 栅源钳位 |",
          "| D1–D4 + D14 | 5 | **D14 1** | 仅 5V 防倒灌（C52191496 MOQ 20，按 20 只下单） |",
          "| U10,U11 | 2 | **U11 1** | 仅次级 78M05（U10 随 U4/ADuM1200 删除） |",
          "| RG1–RG6 | 6 | **RG5,RG6 2** | 仅 Q5/Q6 栅极串联 |",
          "| R7 组（10k） | 18 | **9**（+R11 并入） | 删 RGS1–4/RIN1/RIN2/RSD1/RSD2/RQ8GS/RQ9G |",
          "| R1–R3 组（100k） | 5 | **3** | 删 RQ9PD/R_DC |",
          "| C0B 组（100nF） | 16 | **12** | 删 C_A1/C_A3/C_A5/C_A6 |",
          "| C7 组（10µF） | 5 | **3** | 删 C_A2/C_A4 |",
          "| C4,C5,C6（1µF） | 3 | **C6 1** | C4/C5 随 U2/U3 删除 |",
          "| 新增 | — | **M1 1** | TVRB2424YMD-30WR3 C5441760 |",
          "", "## 4. 风险与待办（如实）", "",
          "- **M1 单价为估算（¥35–55）**：立创商品页未取到阶梯价，预算合计（含 ¥500 约束）以 M1 实际价为准；若 M1 高于估算需复核预算。",
          "- **L3（C52128410）立创库存仅 20 且无第二货源**（docs/25）；下单前必须复核库存，缺货回 ECO 不擅自替换。",
          "- **C2/C3 换 C150382**：高度 D16×20→D16×25（+5mm）、ESR 48→140mΩ、纹波 1.35→1.32A@100kHz（5000h@125℃）→ 布局 v3 高度预算按 25mm；ESR 升高对纹波/温升影响需 EVT 复测。",
          "- **F1 换 C2997153**：5×20 玻璃管慢断 2A/250V 35A@250VAC（与 C142702 同规格档）；上电浪涌 I²t 需 EVT 复测（M1 输入 + C0 220µF）。",
          "- **0603 X5R 偏压降额**：C7/C_A11/C_D3（10µF/25V 0603）与 C_BKIN（C0G 无影响）需实测；C15849 1µF/50V 为 X5R（非 X7R）。",
          "- 仿真/固件（ECO-012 §7.3）：Vbus 24V、L3 2.0mH 需重跑 sim_loops/sim_system/固件 431 项；原理图 v2.0（§7.2）与布局 v3（§7.4）未做；**未采购/未付款/未产 Gerber**。",
          "- 本 BOM 为采购/选型口径；v2.0 原理图生成器须按 §5 属性修法（Value/Manufacturer Part 取库值，长描述入 Spec_Note）且 LCSC 全部取本表（全部为 EDA 客户端库 getByLcscIds 实测可解析，L2/L3 见 docs/25）。",
          ""]
    return "\n".join(L)


def run_v20():
    R = rows_v20()
    chk = check_v20(R)
    with open(OUT / "BOM_v2.0.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(R)
    m = map_v20(R)
    MAP20.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    chk["map"] = {"count": len(m["items"]), "eda_components": 88,
                  "ok": sorted(x["designator"] for x in m["items"]) == sorted(EDA_SET),
                  "non_eda": len(m["non_eda_items"])}
    if not chk["map"]["ok"]:
        chk["problems"].append("MAP v2.0 items != EDA 88 set")
        chk["pass"] = False
    (OUT / "bom_v2.0_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "BOM_v2.0_summary.md").write_text(summary_v20(R, chk), encoding="utf-8")
    b = chk["budget"]
    print(f"BOM v2.0 rows={chk['rows']} qty={chk['total_qty']} purchase_qty={chk['purchase_qty']} devices={chk['device_count']} pass={chk['pass']} "
          f"checks={sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} budget={b['total_low']:.2f}-{b['total_high']:.2f} "
          f"within={b['within_cap']} map={chk['map']['count']} problems={len(chk['problems'])}")
    if chk["problems"]:
        print("PROBLEMS(v2.0):")
        for p in chk["problems"]:
            print("  -", p)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(run_v20())
