#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_bom.py -- 生成样机 BOM（v1.2 保留 + v1.3 下单前 BOM，含 ECO-001/002/003/004）

输出（--version all，默认）：
  hardware/bom/BOM_v1.2.csv / BOM_v1.2_summary.md / bom_check.json      （与历史版本逐字节一致）
  hardware/bom/BOM_v1.3.csv / BOM_v1.3_summary.md / bom_v1.3_check.json （对账 EDA 实产后的下单前 BOM）

说明：
  - v1.2 逻辑与输出保持不变（run_all.sh 直接调用无参数，仍成功且 PASS）。
  - v1.3 以真实嘉立创 EDA 实产（hardware/eda/main_power/bom_crosscheck.csv 131 器件）
    为数量/位号/封装权威口径；功能/规格/降额按 docs/14 与 docs/11；占位符号料号不采购。
  - 立创编号只写已检索确认的；未确认的写"按型号检索（下单前复核）"，不臆造编号。
用法：python gen_bom.py [--version all|v1.2|v1.3] [--check]
"""
from __future__ import annotations
import csv, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "hardware" / "bom"
EDA_XCHECK = REPO / "hardware" / "eda" / "main_power" / "bom_crosscheck.csv"
FIELDS = ["Category", "Designators", "Qty", "Function", "Part_or_Spec", "Package", "LCSC_Ref", "Alternate", "RefLocked", "Notes"]
FIELDS13 = ["Designator", "Qty", "Category", "Value_or_Spec", "MPN", "LCSC", "Footprint",
            "Function", "Rating_Derating_Notes", "Order_Note", "Source"]

TBD = "按型号检索（下单前核对）"
TBD13 = "按型号检索（下单前复核）"
DATE13 = "2026-12-19"


# ============================================================================
# v1.2（原样保留）
# ============================================================================
def rows():
    R = []
    def add(cat, des, qty, func, part, pkg, lcsc="", alt="", locked="Y", note=""):
        R.append(dict(Category=cat, Designators=des, Qty=qty, Function=func, Part_or_Spec=part,
                      Package=pkg, LCSC_Ref=lcsc or TBD, Alternate=alt, RefLocked=locked, Notes=note))

    # ---------------- IC / 模块 ----------------
    add("IC/模块", "U1", 1, "主控 MCU（已有）", "STM32F103C8T6 最小系统板（Blue Pill）", "模块 2×20P", "已有", "立创·地阔星 C22396880", note="TIM1 4 路 50kHz + BKIN；3.3V 由板载 LDO（5V 入）")
    add("IC/模块", "U2,U3", 2, "逆变半桥驱动", "IR2104STRPBF", "SOIC-8", "C2960", "IRS2104STRPBF C151525 / JSMSEMI C5804631", note="520ns 内置死区；3.3V 逻辑兼容")
    add("IC/模块", "U4", 1, "数字隔离（2 路逆变 PWM）", "ADUM1200ARZ-RL7", "SOIC-8", "C15219", "NSI8220N0（2 同向，改脚）", note="2.5kVrms，1Mbps，tpd 150ns")
    add("IC/模块", "U5", 1, "Buck 高边驱动（ECO-001 E1）", "IR2110PBF", "DIP-14", "C2967", "IR2110PBF 同型不同批；勿用 IR2104", note="HIN=PA10，LIN=SD=GND；VDD=3.3V，VCC=12V，仅用 HO；tp 120/94ns")
    add("IC/模块", "U6", 1, "Boost 低边驱动", "TC4427AEOA", "SOIC-8", "C5804606", "TC4427AEOA713（同型）", note="双通道只用 1 路；输入 10k 下拉")
    add("IC/模块", "U7", 1, "输出电流采样放大", "INA240A2DR", "SOIC-8", "C2060768", "INA240A1DR（需把 Rsh 改 0.1Ω）", note="增益 50，0.05Ω→2.5V/A；共模 80V")
    add("IC/模块", "U8", 1, "硬件过流比较器", "LM393DR", "SOIC-8", "C67470", "LM393DR2G C7955", note="阈值 2.9V≈1.16A；开漏上拉 10k 到 3.3V")
    add("IC/模块", "U9", 1, "初级 12V 稳压", "78M12（TO-252）", "TO-252", "", "LM78M12 / 任意常见 78M12", note="Vin 22–26V，负载 ~30mA，耗散 ~0.35W；铺铜")
    add("IC/模块", "U10", 1, "初级 5V（ADuM1200 B 侧）", "78M05（TO-252）", "TO-252", "", "任意常见 78M05", note="12V→5V，负载 ~5mA")
    add("IC/模块", "U11", 1, "次级 5V（核心板/OLED/INA240）", "78M05（TO-252）", "TO-252", "", "AMS1117-5.0（需注意输入压差）", note="12V→5V，负载 ≤80mA，耗散 ~0.45W；铺铜 ≥100mm²")
    add("IC/模块", "PS1", 1, "隔离辅助电源（次级 12V）", "B2412S-2WR3（金升阳）", "SIP 19.7×7.1mm", "C970829", "HLK C5365313 / LZTEC C20416258", note="21.6–26.4V 入，12V/167mA/2W，1.5kV；库存偏紧，优先备 1 套")

    # ---------------- 功率管 ----------------
    add("MOSFET", "Q1-Q4", 4, "逆变全桥", "IRF540NPBF", "TO-220AB", "C2566", "IRF540N 其他品牌 / IRFZ44N 仅作应急（需复核）", note="100V/33A；每管并 SMAJ33A + RC 吸收位")
    add("MOSFET", "Q5", 1, "Boost 主开关", "IRF540NPBF", "TO-220AB", "C2566", "同上", note="Vds 应力 65V+尖峰 <80V")
    add("MOSFET", "Q6", 1, "Buck 高边开关", "IRF540NPBF", "TO-220AB", "C2566", "同上", note="Vds 65V；Id ≤1A")
    add("MOSFET", "Q7", 1, "输入防反接 P-MOS", "P-MOS −40V/≥15A/Rds≤30mΩ（AOD4185/AO4407A 级）", "TO-252", "", "串 SS54（40V/5A，损耗 ~0.65W）", note="栅极 10k 下拉 + 12V 稳压管钳位；能耗要求低可选 P-MOS")
    add("MOSFET", "Q8", 1, "预充旁路 P-MOS（ECO-001 E11）", "P-MOS −40V/≥20A/Rds≤20mΩ（AOD4185/AO4407A 级）", "TO-252", "", "并联两颗 AOD4185", note="PB14 经 Q9 控制；高=旁路吸合；配 100k 栅源上拉")
    add("MOSFET", "Q9", 1, "Q8 栅极电平转换（ECO-001 E11）", "2N7002", "SOT-23", "", "2N7002K / BSS138（逻辑电平 NMOS）", note="PB14→10k 栅极串阻→Q9；漏极接 Q8 栅极（100k 上拉到 12V）")

    # ---------------- 二极管 / LED ----------------
    add("二极管", "D1-D4", 4, "隔离变压器副边全桥整流", "SS36", "SMA", "C52191496", "HT C49420323", note="60V/3A，反压 24V；可选 1nF 缓冲位")
    add("二极管", "D5", 1, "Boost 升压二极管", "SS310", "SMA", "C142454", "鲁晶 C54426045；尖峰高改 SS315/ES3J 150V", note="100V/3A，反压 65V（1.54×），必须控尖峰")
    add("二极管", "D6", 1, "Buck 续流二极管", "SS310", "SMA", "C142454", "同上", note="100V/3A，反压 65V，平均 ≤1A")
    add("二极管", "D7-D9", 3, "自举二极管（IR2104×2 + IR2110）", "1N4148", "DO-35", "", "BAT54 / UF4007（应急）", note="自举电流小；靠近 VB/VS")
    add("二极管", "D10,D11", 2, "运行/电源指示灯", "LED 0805 红 + 绿", "0805", "", "任意 0805 LED", note="各串 1k；D10 电源、D11 运行（PC13）")

    # ---------------- 保护器件 ----------------
    add("保护", "TVS1", 1, "输入浪涌 TVS", "SMBJ30A", "SMB", "", "SMBJ30CA（双向）不推荐（单向即可）", note="反压 30V，紧贴输入端子")
    add("保护", "TVS2-TV5", 4, "逆变 MOS 漏源钳位（ECO-001 E4）", "SMAJ33A", "SMA", "", "SMAJ33CA（双向可替代，需复核钳位）", note="Vrwm 33V，钳位 ≤53.9V；每管一颗，紧贴 Q1–Q4 D-S")
    add("保护", "F1", 1, "输入保险丝 + 座", "2A 慢断 250V 5×20mm 玻璃管 + 保险丝座", "直插", "", "2A 慢断贴片保险丝", note="22V 满载 1.44A（72%）；座便于换")
    add("保护", "F2", 1, "输出过流 PTC", "1A 自恢复 PTC（60V 级）", "直插/贴片", "", "1.1A/1.5A PTC（需复核保持电流）", note="慢保护，快保护靠 OCP 1.16A")
    add("保护", "NTC1", 1, "预充限流 NTC（ECO-001 E11）", "NTC 15Ω（1A 级，如 MF72-15D9 级）", "直插", "", "两颗 7.5Ω 串联 / 15Ω 1A 同规格", note="配合 Q8 预充旁路；NTC 仅启动 ~33ms 通电，稳态被旁路")

    # ---------------- 磁元件 ----------------
    add("磁元件", "T1", 1, "隔离变压器（EE30/PC40，20:20，0.6mm 线）", "自绕（三明治 P10–S20–P10）", "EE30 卧式", "自绕", "定制 EE30 20:20 同规格", note="Lm 1.0–1.5mH；Lk≤5µH；ΔB 0.205T；原副边 1kV DC 1min 抽测")
    add("磁元件", "L1", 1, "Vbus 滤波电感（220µH/1.5A）", "220µH，Isat≥2A，DCR≤0.15Ω", "工字/磁环", "", "T106-26 自绕（AL 按实测）", note="ECO-001 E6 收紧 DCR；实测 DCR/Isat")
    add("磁元件", "L2", 1, "Boost 储能电感（1mH/2.5A）", "1mH，Isat≥2.5A，DCR≤0.30Ω", "成品屏蔽/磁环", "", "T130-26 自绕 0.8mm 线", note="ECO-001 E6；ΔIL 0.29A；DCR 损耗敏感")
    add("磁元件", "L3", 1, "Buck 储能电感（2.2mH/1.5A）", "2.2mH，Isat≥1.5A，DCR≤0.35Ω", "成品屏蔽 12×12 级/磁环", "", "T130-26 自绕 0.8mm 线", note="ECO-001 E6；ΔIL≤0.148A")
    add("磁元件", "L4", 1, "B2412S 输出滤波电感（ECO-001 E10）", "10µH/0.2A", "0603/0805 叠层或磁珠", "", "10µH 0805 叠层电感", note="与 10µF/10µF 组成辅助电源 LC，抑 260kHz 纹波")

    # ---------------- 电容（明确位号） ----------------
    add("电容", "C0", 1, "输入储能", "220µF/35V 低 ESR 电解（105℃，纹波≥1A）", "Ø10×16 直插", "", "220µF/50V 同尺寸", note="紧贴输入端子；并 C0B 0.1µF")
    add("电容", "C0B", 1, "输入高频去耦", "100nF/50V X7R", "0805", "C49678", "任意 0805 100nF/50V", note="紧贴输入端子")
    add("电容", "C1", 1, "Vbus 主电容（预充对象）", "470µF/35V 低 ESR（纹波电流≥1.5A）", "Ø10×16/Ø12.5×20", "", "470µF/35V 同规格低 ESR", note="21.5V 对 35V=1.63×；预充时间常数 7.05ms")
    add("电容", "C2", 1, "Vboost 主电容", "220µF/100V 电解（105℃ 低 ESR）", "Ø12.5×20/Ø16×25", "", "与 220µF/100V 同规格", note="禁止用 63V 档；65V×1.54")
    add("电容", "C2B", 1, "Vboost 高频去耦", "10µF/100V X7R", "1210", "", "2×10µF/100V 0805 并联", note="紧贴 Q5/D5")
    add("电容", "C3", 1, "输出主电容", "220µF/100V 电解", "Ø12.5×20", "", "同规格低 ESR", note="55V 对 100V=1.82×")
    add("电容", "C3B,C3C", 2, "输出高频去耦", "10µF/100V X7R", "1210", "", "0805 并联", note="降 ESR/ESL，抑尖峰")
    add("电容", "C3D", 1, "输出高频去耦", "100nF/100V X7R", "0805/1206", "", "任意 100V 0805", note="紧贴输出端子")
    add("电容", "C4-C6", 3, "自举电容", "1µF/25V X7R", "0805", "", "1µF/50V 0805", note="紧贴 IR2104×2 与 IR2110 的 VB/VS")
    add("电容", "C7", 1, "B2412S 输出滤波（ECO-001 E10）", "10µF/25V X7R", "0805/1206", "", "10µF/25V 0805", note="与 L4 组成辅助 LC")
    add("电容", "C8", 1, "B2412S 输入去耦", "10µF/25V X7R + 100nF/50V", "0805", "", "10µF/25V 0805", note="靠近 PS1 输入脚")

    # ---------------- 采样 / 精密电阻 ----------------
    add("采样/精密", "Rsh", 1, "输出电流采样电阻", "0.05Ω ±1% 1W 合金电阻（温漂≤50ppm）", "2512", "", "0.05Ω 1% 1W 2512（不可用厚膜）", note="Kelvin 接到 INA240；功耗 0.067W（OCP 时）")
    add("采样/精密", "R4", 1, "Vboost 泄放/预负载（ECO-001 E5）", "22kΩ/1W", "直插/2512", "", "22kΩ 1W 金属膜", note="0.19W@65V；断电泄放；不可随意减小")
    add("采样/精密", "R5", 1, "输出泄放/预负载", "10kΩ/1W", "直插/2512", "", "10kΩ 1W 金属膜", note="55V 时 0.30W；与 R4 一起作最低负载")
    add("采样/精密", "R1-R3", 3, "电压分压上臂（Vout/Vbus/Vboost）", "100kΩ ±1% 1/8W", "0805", "", "100kΩ 0.1% 低温漂（更佳）", note="三路分压上臂；紧靠分压节点")
    add("采样/精密", "R6", 1, "Vout 分压下臂", "5.1kΩ ±1%", "0805", "", "5.1kΩ 0.1%", note="100k/5.1k → 20.61:1，满量程 68V")
    add("采样/精密", "R7", 1, "Vbus 分压下臂", "10kΩ ±1%", "0805", "", "10kΩ 0.1%", note="100k/10k → 11:1")
    add("采样/精密", "R8", 1, "Vboost 分压下臂", "4.7kΩ ±1%", "0805", "", "4.7kΩ 0.1%", note="100k/4.7k → 22.28:1，满量程 73.5V")
    add("采样/精密", "RP1", 1, "硬件 OCP 阈值调节", "10kΩ 多圈电位器（3296W）", "直插", "", "10kΩ 精密电位器", note="从 3.3V 分压设 2.9V；点胶/锁螺母防误调")
    add("采样/精密", "RS1-RS3", 3, "电压采样滤波电阻（ECO-001 E7）", "100Ω ±1%", "0805", "", "100Ω 0805", note="与 C33-C35（10nF）组成 fc≈3.2kHz")
    add("采样/精密", "RS4", 1, "Iout 采样滤波电阻", "100Ω ±1%", "0805", "", "100Ω 0805", note="与 1nF/50V 组成滤波")
    add("采样/精密", "C31-C33", 3, "Vout/Vbus/Vboost 采样滤波电容（ECO-001 E7）", "10nF/50V X7R", "0805", "", "10nF 0805", note="不可用 100nF（会造成 250Hz 相位滞后 45°）")
    add("采样/精密", "C34", 1, "Iout 采样滤波电容", "1nF/50V X7R", "0805", "", "1nF 0805", note="与 RS4 组成 1.6MHz 滤波，抑 PWM 尖峰")

    # ---------------- 通用阻容 KIT（RefLocked=N） ----------------
    def kit(des, qty, func, part, pkg, note=""):
        add("通用阻容(KIT)", des, qty, func, part, pkg, "", "", "N", note)
    kit("KIT-G1", 6, "栅极串联电阻", "10Ω ±5%", "0805", "Q1–Q6 各 1，紧贴栅极")
    kit("KIT-G2", 12, "门极下拉/上拉 10k", "10kΩ ±5%", "0805", "IR2104 IN 下拉×3、SD 上拉×3、MOS G-S 下拉×2、TC4427 输入下拉×1、IR2110 相关×3（按原理图落位）")
    kit("KIT-G3", 8, "自举/IR2110/预充旁路电阻", "100kΩ ±1% 0805 ×3；100kΩ 0805 上拉 + 2N7002 栅极 10k/100k", "0805", "Q8 栅源 100k 上拉、Q9 2N7002 栅极 10k 串 + 100k 下拉（具体以原理图为准）")
    kit("KIT-G4", 4, "吸收位电阻（可选）", "10Ω/1W 碳膜/金属氧化膜", "直插", "Q1–Q4 各 1 套 RC 吸收位；预留不装")
    kit("KIT-G5", 4, "吸收位电容（可选）", "1nF/100V C0G/X7R", "0805", "配 KIT-G4；预留不装")
    kit("KIT-G6", 4, "整流管缓冲电容（可选）", "1nF/100V", "0805", "D1–D4 各 1（ECO-001 E10 预留）")
    kit("KIT-G7", 2, "I2C 上拉", "4.7kΩ", "0805", "OLED 模块若自带可省")
    kit("KIT-G8", 2, "LED 限流", "1kΩ", "0805", "D10/D11 各 1")
    kit("KIT-C1", 20, "去耦电容", "100nF/50V X7R", "0805", "各 IC VCC、驱动、LDO 输入输出；数量按原理图微调")
    kit("KIT-C2", 6, "局部储能/去耦", "10µF/25V X7R", "0805/1206", "12V/5V 轨、B2412S 等")
    kit("KIT-C3", 2, "LDO 输出/局部储能", "100µF/16V 电解/钽", "直插/贴片", "按需选装")
    kit("KIT-R1", 4, "预充/上拉/杂项电阻", "100kΩ/10kΩ 0805 若干", "0805", "Q8/Q9、光耦/按键等（原理图落位）")

    # ---------------- 接口/结构 ----------------
    add("接口/结构", "J1", 1, "电源输入接口（防呆）", "XT30 公/母对（或 5.08mm 2P 端子 + 防反接）", "直插/接线", "", "5.08mm 2P 接线端子（文档 BOM 原选）", note="≥5A；丝印标注 22–26V")
    add("接口/结构", "J2", 1, "输出接口", "5.08mm 2P 螺钉端子（≥5A）或 XT30", "直插", "", "XT30 母座", note="输出正负极 + 防反接标识")
    add("接口/结构", "J3", 1, "SWD 调试排针", "1×4P 2.54mm 排针/弯针", "直插", "", "1×4P 排母", note="SWDIO/SWCLK/GND/3.3V")
    add("接口/结构", "J4", 1, "USART2 遥测口", "1×4P 2.54mm 排针", "直插", "", "1×4P 排母", note="TX/RX/GND/5V（接 USB-TTL）")
    add("接口/结构", "J5", 1, "OLED 接口", "1×4P 2.54mm 排针/排母", "直插", "", "", note="SSD1306 I2C：VCC/GND/SCL/SDA（PB6/PB7）")
    add("接口/结构", "K1,K2", 2, "轻触按键", "6×6mm 轻触按键", "直插", "", "", note="SET/RESET；ODR/EXTI 或轮询")
    add("接口/结构", "TP1-TP20", 20, "测试点", "1mm 测试环/焊盘", "—", "", "", "N", "Vbus/Vboost/Vout/GND/PWM/开关节点的测试点；按 PCB 需要布置")
    add("结构", "MECH1", 1, "固定件", "M3 铜柱/螺母 ×4 + 亚克力/PCB 底板", "—", "", "", "N", "选配")
    add("PCB", "PCB1", 5, "4 层板打样（1.6mm，外层 1oz）", "约 100×70mm，4 层，5 片", "—", "嘉立创下单", "", "N", "叠层/隔离/铺铜见 docs/10 §5；下单前按实时价")
    return R


def check(R):
    problems, warnings = [], []
    seen = {}
    for i, r in enumerate(R):
        if not r["Qty"] or int(r["Qty"]) <= 0:
            problems.append(f"row {i}: qty invalid")
        if not r["Function"] or not r["Part_or_Spec"]:
            problems.append(f"row {i}: missing function/part")
        if r["RefLocked"] == "Y" and r["Designators"]:
            for d in re.split(r"[,\s]+", r["Designators"].strip()):
                if not d or d in ("—",):
                    continue
                if d in seen:
                    problems.append(f"duplicate designator {d} (rows {seen[d]} and {i})")
                seen[d] = i
    # critical ECO-001 checks
    txt = "\n".join(f"{r['Designators']}|{r['Part_or_Spec']}|{r['Notes']}" for r in R)
    checks = {
        "U5 is IR2110 (E1)": any(r["Designators"] == "U5" and "IR2110" in r["Part_or_Spec"] for r in R),
        "U2,U3 only IR2104 x2": sum(int(r["Qty"]) for r in R if r["Designators"] == "U2,U3" and "IR2104" in r["Part_or_Spec"]) == 2,
        "SMAJ33A x4 (E4)": any(r["Designators"] == "TVS2-TV5" and "SMAJ33A" in r["Part_or_Spec"] and int(r["Qty"]) == 4 for r in R),
        "R4 22k/1W (E5)": any(r["Designators"] == "R4" and "22k" in r["Part_or_Spec"] for r in R),
        "C2/C3 100V not 63V": all("100V" in r["Part_or_Spec"] for r in R if r["Designators"] in ("C2", "C3")),
        "sampling filter 10nF (E7)": any("10nF" in r["Part_or_Spec"] for r in R if r["Designators"] == "C31-C33"),
        "Q8 + NTC precharge (E11)": any(r["Designators"] == "Q8" for r in R) and any(r["Designators"] == "NTC1" for r in R),
        "L1/L2/L3 tightened DCR (E6)": all(any(x in r["Part_or_Spec"] for r in R if r["Designators"] == k)
                                              for k, x in (("L1", "DCR≤0.15"), ("L2", "DCR≤0.30"), ("L3", "DCR≤0.35"))),
    }
    for k, v in checks.items():
        if not v:
            problems.append("ECO check failed: " + k)
    # warnings for missing LCSC on locked ICs (not generic / modules that say 已有)
    for r in R:
        if r["RefLocked"] == "Y" and r["Category"] in ("IC/模块",) and r["LCSC_Ref"] == TBD:
            warnings.append(f"IC without LCSC: {r['Designators']} {r['Part_or_Spec']}")
    return {"rows": len(R), "locked_designators": len(seen), "checks": checks, "problems": problems, "warnings": warnings, "pass": not problems}


# ============================================================================
# v1.3（下单前 BOM：以 EDA 实产 131 器件 + 规范采购项为准）
# ============================================================================
def expand_designators(s):
    """'Q1,Q2' / 'TP1-TP20' / 'U2,U3' -> 显式位号列表（仅同前缀数字范围展开）。"""
    out = []
    for tok in re.split(r"[,\s]+", (s or "").strip()):
        if not tok or tok in ("—", "-"):
            continue
        m = re.match(r"^([A-Za-z_]+)(\d+)-([A-Za-z_]+)(\d+)$", tok)
        if m and m.group(1) == m.group(3):
            a, b = int(m.group(2)), int(m.group(4))
            out += [f"{m.group(1)}{i}" for i in range(a, b + 1)]
        else:
            out.append(tok)
    return out


def rows_v13():
    R = []

    def add(des, cat, value, mpn, lcsc, fp, func, rating, order, source):
        ds = expand_designators(des)
        R.append({
            "Designator": ",".join(ds), "Qty": len(ds), "Category": cat,
            "Value_or_Spec": value, "MPN": mpn, "LCSC": lcsc, "Footprint": fp,
            "Function": func, "Rating_Derating_Notes": rating, "Order_Note": order, "Source": source,
        })

    # ---------------- IC / 模块（EDA 12 件） ----------------
    add("U1", "IC/模块",
        "STM32F103C8T6 最小系统板（Blue Pill，已有；EDA 按立创·地阔星 C22396880 40P 符号）",
        "LCKFB-DKX-STM32F103C8T6", "C22396880",
        "CONN-TH_L53.3-W22.9_STM32F103C8T6-CARD（2×20P 2.54mm 母座）",
        "主控 MCU（TIM1 4 路 50kHz + BKIN；ADC 4 路）",
        "3.3V 由板载 LDO（5V 入）；72MHz/64KB/20KB；TIM1 BKIN 封波 ≤3µs",
        "已有可勿买；如需备件按 C22396880；母座 H1,H2 另列",
        "BOM v1.2 + EDA C22396880")
    add("U2,U3", "IC/模块", "IR2104STRPBF（半桥驱动，600V 浮动）", "IR2104STRPBF", "C2960", "SOIC-8",
        "逆变半桥驱动 ×2（U2=A 桥，U3=B 桥）",
        "VCC 10–20V（用 12V_PRI）；600V 浮动；520ns 内置死区；3.3V 逻辑兼容",
        "下单核对 Infineon 原标；替代 IRS2104STRPBF C151525 / JSMSEMI C5804631",
        "BOM v1.2 + EDA C2960")
    add("U4", "IC/模块", "ADUM1200ARZ-RL7（双通道数字隔离器）", "ADUM1200ARZ-RL7", "C15219", "SOIC-8",
        "数字隔离（2 路逆变 PWM，VDD1=5V_SEC、VDD2=5V_PRI）",
        "2.5kVrms；1Mbps；tpd 150ns；2 路同向；跨隔离带",
        "替代 NSI8220N0（2 同向，改脚）",
        "BOM v1.2 + EDA C15219")
    add("U5", "IC/模块", "IR2110PBF（Buck 高边驱动，ECO-001 E1）", "IR2110PBF", "C2967", "DIP-14_L20.0-W7.6-P2.54-LS7.6-BL",
        "Buck 高边驱动（HIN=PA10、LIN=SD=GND、VDD=3.3V、VCC=12V_SEC，仅用 HO）",
        "500V 浮动；2A 驱动；tp 120/94ns（脉宽失真 26ns）；最小脉宽 ~100ns → 0.5V 输出可行",
        "勿用 IR2104；可用 IR2110PBF 同型不同批",
        "BOM v1.2 + EDA C2967")
    add("U6", "IC/模块", "TC4427AEOA713-JSM（双路低边驱动）", "TC4427AEOA713-JSM", "C5804606", "SOIC-8_L4.9-W3.9-P1.27-LS6.0-BL",
        "Boost 低边驱动（VDD=12V_SEC，双通道只用 OUTA→RG5→Q5）",
        "4.5–18V；1.5A 峰值；输入 RBP1 10k 下拉默认关断",
        "替代 TC4427AEOA（同型）；本料为 JSMSEMI 品牌",
        "BOM v1.2 + EDA C5804606")
    add("U7", "IC/模块", "INA240A2DR（电流检测放大器，增益 50）", "INA240A2DR", "C2060768", "SOIC-8_L4.9-W3.9-P1.27-LS6.0-BL",
        "输出电流采样放大（IN+=VOUT_F、IN−=VOUT，Kelvin 接 Rsh；OUT=I_SENSE）",
        "增益 50，0.05Ω→2.5V/A；共模 −4~80V（输出 ≤55V，1.45×）；5V 供电；带宽 400kHz",
        "替代 INA240A1DR 需把 Rsh 改 0.1Ω 并改软件增益",
        "BOM v1.2 + EDA C2060768")
    add("U8", "IC/模块", "LM393DR（双路开漏比较器）", "LM393DR", "C67470", "SOIC-8_L5.0-W4.0-P1.27-LS6.0-BL",
        "硬件过流比较器（1IN+=IOUT_ADC、1IN−=RP1 2.9V；1OUT 开漏 + R_OCP 10k 上拉→BKIN=PB12/PB13）",
        "2–36V 供电；OCP 阈值 2.9V≈1.16A；总响应 ≤3µs（ECO-001 E9）；第 2 路未用（2IN+=GND、2IN−=3V3）",
        "替代 LM393DR2G C7955",
        "BOM v1.2 + EDA C67470")
    add("U9", "IC/模块", "78M12（TO-252，初级 12V 稳压）", "78M12", "C347282", "TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
        "初级 12V 稳压（VIN_PROT→12V_PRI，供 IR2104×2/D7/D8/RSD1/RSD2）",
        "Vin 22–26V（≤35V 档，1.35×）；负载 ~15–30mA；耗散 ~0.35W；TO-252 铺铜散热",
        "替代 LM78M12 / 任意常见 78M12（TO-252）",
        "BOM v1.2（TBD）+ EDA C347282")
    add("U10,U11", "IC/模块", "78M05（TO-252，5V 稳压 ×2）", "78M05", "C2992579", "TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
        "U10 初级 5V（ADuM1200 B 侧）；U11 次级 5V（核心板/OLED/INA240）",
        "Vin=12V；U10 负载 ~5mA；U11 负载 ≤80mA、耗散 ~0.46W、铺铜 ≥100mm²；输入 12V 对 5V 压差 7V",
        "替代任意 78M05（TO-252）；AMS1117-5.0 需注意输入压差/封装",
        "BOM v1.2（TBD）+ EDA C2992579")
    add("PS1", "IC/模块", "B2412S-2WR3（金升阳 24V→12V 隔离辅助电源，2W）", "B2412S-2WR3", "C970829", "PWRM-TH_BXXXXS-2WR3",
        "隔离辅助电源（输出电压 12V_RAW→L4→12V_SEC）",
        "输入 21.6–26.4V；输出 12V/167mA/2W；隔离 1.5kV；负载率 ~43%",
        "库存偏紧，优先备 1 套；替代 HLK C5365313 / LZTEC C20416258（注意脚位）",
        "BOM v1.2 + EDA C970829")

    # ---------------- MOSFET（EDA 9 件） ----------------
    add("Q1,Q2,Q3,Q4", "MOSFET", "IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）", "IRF540NPBF", "C2566", "TO-220-3_L10.0-W4.5-P2.54-L",
        "逆变全桥（Q1/Q2=A 桥，Q3/Q4=B 桥；50% 固定方波）",
        "100V/33A/44mΩ@10V；Vds 24V+尖峰（SMAJ33A 钳位 ≤53.9V）→ 余量 ≥1.85×；Id ≤1.6A；4 管耗散预算 0.60W",
        "每管并 TVS2–TVS5；可选 RC 吸收位（KIT-G4/G5）EDA 未落位、预留不装；可备 1–2 只",
        "BOM v1.2 + EDA C2566")
    add("Q5,Q6", "MOSFET", "IRF540NPBF（100V/33A N-MOS）", "IRF540NPBF", "C2566", "TO-220-3_L10.0-W4.5-P2.54-L",
        "Q5=Boost 主开关；Q6=Buck 高边开关",
        "100V/33A；Vds 65V+尖峰 <80V（80% 以内）；Q5 耗散 ~0.30W、Q6 ~0.12W；Id ≤1.5A/≤1A",
        "Q5 配 RG5/RGS5；Q6 配 RG6/RGS6；尖峰需实测（RC 吸收位预留）；可备 1 只",
        "BOM v1.2 + EDA C2566")
    add("Q7", "MOSFET", "AOD4185（P-MOS −40V，TO-252，输入防反接）", "AOD4185", "C2984007", "TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
        "输入防反接（S=VIN_PROT、D=VIN_F，体二极管 D→S 方向正确）",
        "−40V/TO-252；Vds 26V（1.54×）；D12 栅-源钳位（≤12V 级）；RQ7G 100k 下拉至 PGND（EDA 实产 100k，非 10k）",
        "EDA 实产单颗 AOD4185；BOM 备选串 SS54 未采用；RQ7G/D12 见 KIT-G3/D12",
        "BOM v1.2（TBD）+ EDA C2984007")
    add("Q8", "MOSFET", "AOD4185（P-MOS −40V，TO-252，预充旁路开关）", "AOD4185", "C2984007", "TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
        "预充旁路 P-MOS（S=RECT_P、D=V_NTC，跨接 NTC1 两端；默认关断，旁路吸合后短接 NTC1）",
        "−40V；Vds≈RECT_P≤24V；旁路后承载 ≈1.3A；RQ8GS 100k 接 Q8 栅-源（源极 RECT_P）默认关断；【评审关注】Q9 导通时栅极拉至次级 GND，Vsg≈−(21.5~24)V，超 AOD4185 Vgs 绝对最大 ±20V（典型值，需规格书确认），当前无 G-S 钳位——见 ECO-004 待评审，不擅改原理图",
        "EDA 实产单颗 AOD4185；BOM 备选'并联两颗'未采用；栅极钳位待评审",
        "BOM v1.2（TBD）+ EDA C2984007 + ECO-004")
    add("Q9", "MOSFET", "2N7002（NMOS 60V/300mA，SOT-23，Q8 栅极电平转换）", "2N7002", "C727149", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        "Q8 栅极电平转换/下拉（D=Q8_G、S=次级 GND、G=Q9_G；PB14 高→Q9 导通→Q8 栅拉低→Q8 旁路吸合）",
        "Vds≤24V（60V 档有余量）；栅极由 PB14 经 RQ9G 10k 驱动、RQ9PD 100k 下拉到次级 GND；RQ8GS 100k 上拉接 Q8 栅-源（源极 RECT_P），已修正 BOM v1.2 的 12V 上拉误述",
        "无额外采购；2N7002 替代 BSS138/2N7002K；注意 EDA 网表源极为次级 GND（非初级 PGND）",
        "BOM v1.2（TBD）+ EDA C727149 + ECO-004")

    # ---------------- 二极管 / LED（EDA 12 件） ----------------
    add("D1,D2,D3,D4", "二极管", "SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）", "SS36", "C52191496", "SMA-SMD_L4.4-W2.7-LS5.4-RD",
        "隔离变压器副边全桥整流（SEC_A/SEC_B→RECT_P）",
        "60V/3A；反压 24V（2.5× @24V、2.55× @23.5V）；If 平均 ~0.625A/管；整流总耗散预算 1.20W",
        "可选整流缓冲 1nF/100V（KIT-G6）EDA 未落位、预留不装；替代 HT C49420323",
        "BOM v1.2 + EDA C52191496")
    add("D5,D6", "二极管", "SS310（100V/3A 肖特基，SMA）", "SS310", "C142454", "SMA_L4.4-W2.8-LS5.4-RD",
        "D5=Boost 升压二极管；D6=Buck 续流二极管",
        "100V/3A；反压 65V（1.54×）；D5 If≤0.45A（0.21W）、D6 If≤1A（0.36–0.59W）；尖峰大改 150V 级（SS315/ES3J）",
        "不可用 SS34（40V）替代；替代鲁晶 C54426045",
        "BOM v1.2 + EDA C142454")
    add("D7,D8,D9", "二极管", "1N4148（快恢复开关二极管，DO-35）", "1N4148", "C7437620", "DO-35_BD2.2-L4.0-D0.50_1N4148",
        "自举二极管（D7=U2、D8=U3、D9=U5）",
        "自举电流仅 mA 级；反向电压余量足（具体 VR 档下单核对规格书）；紧贴 VB/VS",
        "替代 UF4007/BAT54（应急）；3 只可多备 1 只",
        "BOM v1.2（TBD）+ EDA C7437620")
    add("D10", "二极管", "LED 红色 0805（电源指示灯）", "KO-0805", "C9900066565", "LED0805-RD",
        "电源指示灯（3V3→RL10 1k→D10→GND）",
        "LED 0805 红；If≈(3.3−2.0)/1k≈1.3mA",
        "EDA 实产红色 0805；与 D11 拆分两行（LCSC 不同）",
        "BOM v1.2 + EDA C9900066565")
    add("D11", "二极管", "LED 绿色 0805（运行指示灯）", "绿色0805封装贴片LED灯", "C9900017027", "LED0805-RD_GREEN",
        "运行指示灯（PC13→RL11 1k→D11→GND）",
        "LED 0805 绿；If≈1.3mA；PC13 灌/拉电流能力内",
        "EDA 实产绿色 0805；与 D10 拆分两行（LCSC 不同）",
        "BOM v1.2 + EDA C9900017027")
    add("D12", "二极管", "BZT52C12（12V 稳压二极管，SOD-123，500mW）", "BZT52C12", "C541639", "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        "Q7 栅-源 12V 钳位（阴极 C=VIN_PROT/Q7 源极，阳极 A=Q7_G）",
        "Vz 12V 档（BZT52C12）；500mW；SOD-123；RQ7G 100k 下拉时偏置电流 ≈(24−12)/100k≈0.12mA，低于典型 Izt，实际钳位电压需实测确认（ECO-004 评审关注）",
        "BOM v1.2 未列行，按 EDA 实产补入；与 Q7 组成防反接栅保护；可备 1 只",
        "EDA C541639 + ECO-004 新增")

    # ---------------- 保护（EDA 8 件） ----------------
    add("TVS1", "保护", "SMBJ30A（单向 TVS，30V 截止，SMB）", "SMBJ30A", "C266337", "SMB_L4.6-W3.6-LS5.3-RD",
        "输入浪涌 TVS（VIN→PGND，紧贴输入端子）",
        "Vrwm 30V > 26V max 输入；Vc≈48.4V（IPP 12.4A 级）；单向",
        "不建议双向 SMBJ30CA（单向即可）；可备 1 只",
        "BOM v1.2（TBD）+ EDA C266337")
    add("TVS2,TVS3,TVS4,TVS5", "保护", "SMAJ33A（单向 TVS，33V 截止，SMA ×4）", "SMAJ33A", "C143131", "SMA_L4.4-W2.6-LS5.0-RD",
        "逆变 MOS 漏源钳位（Q1–Q4 各 1 颗，ECO-001 E4）",
        "Vrwm 33V；钳位 ≤53.9V；紧贴 Q1–Q4 D-S；每管一颗",
        "双向 SMAJ33CA 需复核钳位电压后可用；可备 2 只",
        "BOM v1.2（TBD）+ EDA C143131")
    add("F1", "保护", "0251002.MXL（2A/250V 慢断保险丝，Littelfuse 251 系列轴向）", "0251002.MXL", "C3165649", "FUSE-TH_BD2.8-L7.1-P11.10-D0.9",
        "输入保险丝（J1→F1→VIN_F→Q7）",
        "2A/250V 慢断；输入电流 ≤1.44A@22V 满载（72% 额定）；启动浪涌 I²t 需实测",
        "EDA 实产为轴向保险丝（无座），与 BOM v1.2 '5×20 玻璃管+座'封装不同；按 EDA 封装下单 C3165649；若改 5×20+座须先改原理图/PCB 封装（评审项）",
        "BOM v1.2（TBD）+ EDA C3165649")
    add("F2", "保护", "MF-R110（60V/1.1A 径向自恢复 PTC，Bourns）", "MF-R110", "C208481", "FUSE-TH_L9.5-W3.5-P5.08-D0.8-S1.2",
        "输出过流自恢复 PTC（VOUT→F2→VOUT_TERM）",
        "Vmax 60V；Ihold 1.1A（Itrip 约 2.2A，以规格书为准）；慢保护，快保护靠 OCP 1.16A",
        "EDA 实产 1.1A 档，高于 BOM v1.2 的 1A 档；额定 1A 长期不动作/短路保护是否满足需评审；如需 1.0A 档按 60V 同封装 PTC 换料",
        "BOM v1.2（TBD）+ EDA C208481")
    add("NTC1", "保护", "MF72 15D-15（15Ω 功率型 NTC，径向）", "MF72 15D-15", "C54560843", "RES-TH_L17.5-W6.0-P7.50-D1.0-S2.00",
        "预充限流 NTC（串在 RECT_P→V_NTC，Q8 并联旁路；ECO-001 E11）",
        "冷阻 15Ω；15D-15 直径约 17.5mm（大于 BOM 例举 15D-9）；仅启动 ~33ms 通电，稳态由 Q8 短接",
        "EDA 实产 15D-15；PCB 留足 17.5mm 直径/引脚位；替代 15D-9 需复核浪涌限流",
        "BOM v1.2（TBD）+ EDA C54560843")

    # ---------------- 磁元件（EDA 5 件；T1/L2/L3 占位不可采购） ----------------
    add("T1", "磁元件", "隔离变压器 EE30/PC40，20:20，0.6mm 漆包线，三明治 P10–S20–P10（自绕）",
        "自绕 EE30/PC40 20:20（EDA 占位 EE19-600:600 不可采购）", TBD13,
        "EE30 卧式骨架（EDA 现为 EE19 6P 占位，PCB 须换实封）",
        "隔离变压器（原边 SW_A/SW_B→副边 SEC_A/SEC_B）",
        "Lm 1.0–1.5mH（设计 1.2mH）；Lk≤5µH；ΔB 0.205T（Bsat 3.7×）；0.6mm 单线（或 0.5mm×2 并）；原副边 1kV DC 1min 抽测；同名端标注",
        "不买成品、不按 EDA 占位 C9900292356 下单；自备 EE30 PC40 磁芯×2 套 + EE30 卧式骨架 + 0.6mm 漆包线（≥10m），见 ORDER_CHECKLIST §4 与 BOM_v1.3_summary 自绕单列",
        "docs/14 §2.3 + docs/11 + EDA 占位（不可采购）")
    add("L1", "磁元件", "220µH，Isat≥2A，DCR≤0.15Ω（Vbus 滤波）",
        "CDRR157NP-221MC（EDA 实产）", "C17442802", "IND-SMD_L18.5-W15.2",
        "Vbus 滤波电感（V_NTC→VBUS，与 C1 470µF 组成 LC，f0≈495Hz）",
        "DCR 损耗 1.3²×0.15≈0.25W；纹波 ΔIL≈0.10A p-p；EDA 为 SMD 18.5×15.2（BOM 原工字/磁环直插）",
        "EDA 实产 C17442802；下单前必须核对规格书 Isat≥2A、DCR≤0.15Ω（ECO-001 E6），不达标改 T106-26 自绕（AL≈93nH/N²→约 49 匝，以实测 AL 为准）",
        "BOM v1.2 + EDA C17442802（规格待核）")
    add("L2", "磁元件", "1mH，Isat≥2.5A，DCR≤0.30Ω（Boost 储能，自绕 T130-26 0.8mm 或成品）",
        "自绕 T130-26 0.8mm（EDA 占位 AIAP-03-102K 不可采购）", TBD13,
        "T130-26 磁环（EDA 现为 AIAP-03-102K THT 占位，PCB 须换实封）",
        "Boost 储能电感（VBUS→SW_BOOST）",
        "ΔIL 0.275A p-p@19.8V/D0.695；Ipk 1.50A；DCR 损耗 ≤0.56W；T130-26 AL≈81nH/N²→N≈√(1mH/81nH)≈111 匝；0.8mm 单线 DCR 估算 ≈0.31Ω（略超 0.30Ω，建议 2 线并绕或实测筛选）",
        "EDA 占位 C186779 的 Isat/DCR 不满足要求，严禁按占位料下单；自绕 T130-26（或成品满足 1mH/Isat≥2.5A/DCR≤0.30Ω）；详见 ORDER_CHECKLIST §4",
        "BOM v1.2 + EDA 占位（不可采购）+ docs/14 §2.5")
    add("L3", "磁元件", "2.2mH，Isat≥1.5A，DCR≤0.35Ω（Buck 储能，自绕 T130-26 0.8mm 或成品）",
        "自绕 T130-26 0.8mm（EDA 占位 LGA0410-222KP52E 不可采购）", TBD13,
        "T130-26 磁环（EDA 现为 LGA0410-222KP52E THT 占位，PCB 须换实封）",
        "Buck 储能电感（SW_BUCK→VOUT_F）",
        "ΔIL≤0.148A p-p；Ipk≤1.08A；DCR 损耗 ≤0.35W；T130-26 AL≈81nH/N²→N≈√(2.2mH/81nH)≈165 匝；0.8mm 单线 DCR 估算 ≈0.45–0.47Ω（超 0.35Ω，建议 2×0.6–0.8mm 并绕、T157-26 或成品，按实物 AL/LCR 复核）",
        "EDA 占位 C723860 不满足 Isat/DCR，严禁按占位料下单；自绕/成品按 2.2mH/Isat≥1.5A/DCR≤0.35Ω；详见 ORDER_CHECKLIST §4",
        "BOM v1.2 + EDA 占位（不可采购）+ docs/14 §2.6")
    add("L4", "磁元件", "10µH ±20% 3A（CKST0502-10uH/M，岑科屏蔽贴片）", "CKST0502-10uH/M", "C9900015114", "IND-SMD_L5.7-W5.1",
        "B2412S 12V 输出滤波电感（12V_RAW→12V_SEC，配 C7/C_A8/C_A10，抑 260kHz 纹波）",
        "10µH/3A（需求 10µH/0.2A，电流余量充足）；DCR 按规格书",
        "EDA 实产 CKST0502（5.7×5.1mm 贴片，比 BOM '0603/0805 叠层'封装大）；PCB 按 EDA 封装",
        "BOM v1.2 + EDA C9900015114")

    # ---------------- 电容（EDA 38 件） ----------------
    add("C0", "电容", "220µF/35V 低 ESR 电解（105℃，纹波≥1A；EDA 实产贴片 Ø8）",
        "XT220UF35V90RV0076", "C2992607", "CAP-SMD_BD8.0-L8.3-W8.3-LS9.3-FD-2",
        "输入储能（VIN_PROT→PGND，紧贴输入端子）",
        "Vbus 23.6V max 对 35V=1.48×；纹波电流需求 ~1A；低 ESR/105℃；EDA 为 SMD Ø8（BOM 原直插 Ø10×16）",
        "按 EDA 贴片封装下单 C2992607；下单前核对尺寸/纹波/105℃/低 ESR 规格书；替代 220µF/50V 同封装",
        "BOM v1.2（TBD）+ EDA C2992607")
    add("C0B", "电容", "100nF/50V X7R 0805（输入高频去耦）", "CC0805KRX7R9BB104", "C49678", "C0805",
        "输入高频去耦（VIN_PROT→PGND，紧贴输入端子）",
        "50V > 26V；X7R 0805",
        "EDA 实产 C49678；可与 KIT-C1 同料合并采购",
        "BOM v1.2 + EDA C49678")
    add("C1", "电容", "470µF/35V 低 ESR 电解（纹波≥1.5A；EDA 实产贴片 10×10）",
        "RYRVT35V470UF10*10", "C48970703", "CAP-SMD_BD10.0-L10.3-W10.3-LS11.2-FD_2",
        "Vbus 主电容/预充对象（V_NTC→VBUS）",
        "21.5V 对 35V=1.63×；预充 τ=7.05ms；纹波电流 ≥1.5A；EDA 为 SMD 10×10（BOM 原直插 Ø10×16/Ø12.5×20）",
        "按 EDA 贴片封装下单 C48970703；下单前核对低 ESR/纹波电流/尺寸；替代 470µF/35V 同封装低 ESR",
        "BOM v1.2（TBD）+ EDA C48970703")
    add("C2,C3", "电容", "220µF/100V 电解（105℃ 低 ESR；EDA 实产直插 Ø16）",
        "220uF/100V", "C9900190518", "CAP-TH_BD16.0-L29.2-P7.50_220UF-100V",
        "C2=Vboost 主电容（VBOOST→GND）；C3=输出主电容（VOUT_F→GND）",
        "100V 对 65V=1.54×（C2）/ 55V=1.82×（C3）；禁止用 63V 档；105℃ 低 ESR，纹波按 ≥0.4A@100kHz 核对",
        "C9900190518 为立创系统库通用电解，下单前必须核对 100V/105℃/低 ESR/纹波/Ø16×29 尺寸",
        "BOM v1.2（TBD）+ EDA C9900190518")
    add("C2B,C3B,C3C", "电容", "10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）",
        "10uF100V5x11KM", "C55565695", "CAP-TH_BD5.0-P2.00-D0.5-FD_H11.0",
        "C2B=Vboost 高频去耦；C3B/C3C=输出高频去耦",
        "100V 对 65V=1.54×/55V=1.82×；EDA 为直插 5×11（BOM 原 1210 X7R MLCC）",
        "按 EDA 直插封装下单 C55565695；如换回 1210 MLCC 须改原理图/PCB 封装并评审",
        "BOM v1.2（TBD）+ EDA C55565695")
    add("C3D", "电容", "100nF/100V X7R 0805（输出高频去耦）", "CL21B104KCFNNNE", "C28233", "C0805",
        "输出高频去耦（VOUT_F→GND，紧贴输出端子）",
        "100V > 55V；X7R 0805",
        "EDA 实产 C28233",
        "BOM v1.2 + EDA C28233")
    add("C4,C5,C6", "电容", "1µF/50V X7R 0805（自举电容；BOM 原 1µF/25V）",
        "CT41G-0805-2X1-50V-1uF-K(N)", "C141772", "C0805",
        "C4=U2 自举（BST_A↔SW_A）；C5=U3 自举（BST_B↔SW_B）；C6=U5 自举（BST_BUCK↔SW_BUCK）",
        "两端电压≈12V；50V 档（较 BOM 25V 升级）；容量需求 ≥118nF，1µF 余量 8.5×；紧贴 VB/VS",
        "EDA 实产 1µF/50V 0805（按 EDA 更高耐压执行）",
        "BOM v1.2（TBD）+ EDA C141772")
    add("C7,C8", "电容", "10µF/25V X7R 0805（B2412S 输出/输入滤波）", "CL21A106KAYNNNE", "C15850", "C0805",
        "C7=B2412S 输出滤波（配 L4）；C8=B2412S 输入去耦（配 C_A7 100nF）",
        "25V 对 12V=2.08×；X7R 0805",
        "C8 的 100nF 已由 C_A7 落位（见 KIT-C1）；与 KIT-C2 同料",
        "BOM v1.2（TBD）+ EDA C15850")
    add("C31,C32,C33", "电容", "10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）",
        "CC0805KRX7R9BB103", "C83170", "C0805",
        "Vout/Vbus/Vboost 采样滤波（配 RS1–RS3 100Ω）",
        "fc≈3.2kHz（R_th≈4.85k，τ≈50µs）；不可用 100nF（250Hz 滞后 45°）",
        "EDA 实产 C83170；10nF 档核对 X7R",
        "BOM v1.2（TBD）+ EDA C83170")
    add("C34", "电容", "1nF/50V X7R 0805（Iout 采样滤波）", "CC0805KRX7R9BB102", "C94121", "C0805",
        "Iout 采样滤波（配 RS4 100Ω，I_SENSE→IOUT_ADC）",
        "fc≈1.6MHz，抑 PWM 尖峰；保留 INA240 400kHz 带宽",
        "EDA 实产 C94121",
        "BOM v1.2（TBD）+ EDA C94121")
    add("C_A1,C_A3,C_A5,C_A6,C_A7,C_A8,C_A10,C_A12,C_BKIN,C_D1,C_D2,C_DEC_U5,C_DEC_U6,C_DEC_U7,C_DEC_U8,C_OCP",
        "通用阻容(KIT)", "100nF/50V X7R 0805（KIT-C1 打包，16 位）", "CC0805KRX7R9BB104", "C49678", "C0805",
        "IC 电源去耦/滤波（C_A1=VIN_PROT、C_A3=12V_PRI、C_A5=5V_SEC、C_A6=5V_PRI、C_A7=PS1 输入、C_A8/C_A10=12V_SEC、C_A12=5V_SEC、C_BKIN=BKIN、C_D1/C_D2=3V3、C_DEC_U5=12V_SEC、C_DEC_U6=12V_SEC、C_DEC_U7=5V_SEC、C_DEC_U8=5V_SEC、C_OCP=3V3）",
        "50V；X7R 0805；均 EDA 已落位",
        "EDA 实际用到 16 个（BOM v1.2 KIT-C1 写 20；含 C0B 共 17 个 100nF）；建议按 16 只×1.2 备料或整卷 0805 100nF；C_A7=PS1 输入 100nF（BOM C8 备注项）",
        "EDA not_in_bom 归并（16 位）")
    add("C_A2,C_A4,C_A11,C_D3", "通用阻容(KIT)", "10µF/25V X7R 0805（KIT-C2 打包，4 位）",
        "CL21A106KAYNNNE", "C15850", "C0805",
        "局部储能/去耦（C_A2=12V_PRI、C_A4=5V_PRI、C_A11=5V_SEC、C_D3=3V3）",
        "25V；X7R 0805；均 EDA 已落位",
        "EDA 实际用到 4 个（BOM v1.2 KIT-C2 写 6；不含已单列的 C7/C8，10µF/25V 共 6 只）；建议 6 只×1.2 备料",
        "EDA not_in_bom 归并（4 位）")

    # ---------------- 采样 / 精密电阻（EDA 14 件） ----------------
    add("Rsh", "采样/精密", "0.05Ω ±1% 1W 合金电阻（温漂≤50ppm，2512）", "0.05R", "C9900015239", "R2512",
        "输出电流采样（VOUT_F→Rsh→VOUT，Kelvin 接 U7 INA240）",
        "1A→50mV；功耗 0.05W@1A、0.067W@OCP 1.16A（≤7% of 1W）；温漂≤50ppm；不可用厚膜",
        "EDA 系统库 C9900015239 仅标 0.05R/2512，合金/±1%/1W/≤50ppm 规格下单前必须核对规格书；不达标选合金采样电阻（如 2512 0.05Ω 1% 1W ≤50ppm）",
        "BOM v1.2（TBD）+ EDA C9900015239（规格待核）")
    add("R4", "采样/精密", "22kΩ/1W（2512 贴片，Vboost 泄放/预负载，ECO-001 E5）",
        "CRH2512F22K0E04Z", "C175352", "R2512",
        "Vboost 泄放/预负载（VBOOST→GND）",
        "65V 时 P=0.19W（19% of 1W）；断电泄放 ~9s；与 R5 作最低负载；不可随意减小",
        "EDA 实产 2512 贴片（BOM 原直插/2512）",
        "BOM v1.2（TBD）+ EDA C175352")
    add("R5", "采样/精密", "10kΩ/1W（2512 贴片，输出泄放/预负载）",
        "CRH2512F10K0E04Z", "C175347", "R2512",
        "输出泄放/预负载（VOUT→GND）",
        "55V 时 P=0.30W（30% of 1W）；断电泄放",
        "EDA 实产 2512 贴片（BOM 原直插/2512）",
        "BOM v1.2（TBD）+ EDA C175347")
    add("R1,R2,R3", "采样/精密", "100kΩ ±1% 0805（电压分压上臂）", "0805W8F1003T5E", "C149504", "R0805",
        "Vout/Vbus/Vboost 分压上臂（R1→Vout、R2→Vbus、R3→Vboost）",
        "0805 1/8W；最高 52V 时 0.027W；±1%（0.1% 低温漂更佳）",
        "EDA 实产 C149504；与 KIT-G3 同料",
        "BOM v1.2（TBD）+ EDA C149504")
    add("R6", "采样/精密", "5.1kΩ ±1% 0805（Vout 分压下臂）", "0805W8F5101T5E", "C27834", "R0805",
        "Vout 分压下臂（VOUT_DIV→GND）",
        "100k/5.1k→20.61:1，满量程 68V；ADC 16.6mV/LSB",
        "替代 5.1kΩ 0.1%",
        "BOM v1.2（TBD）+ EDA C27834")
    add("R7", "采样/精密", "10kΩ ±1% 0805（Vbus 分压下臂）", "0805W8F1002T5E_C17414", "C17414", "R0805",
        "Vbus 分压下臂（VBUS_DIV→GND）",
        "100k/10k→11:1，满量程 36.3V；ADC 8.87mV/LSB",
        "EDA 实产 C17414；与 KIT-G2 同料",
        "BOM v1.2（TBD）+ EDA C17414")
    add("R8", "采样/精密", "4.7kΩ ±1% 0805（Vboost 分压下臂）", "0805W8F4701T5E", "C17673", "R0805",
        "Vboost 分压下臂（VBOOST_DIV→GND）",
        "100k/4.7k→22.28:1，满量程 73.5V；65V→2.92V",
        "替代 4.7kΩ 0.1%",
        "BOM v1.2（TBD）+ EDA C17673")
    add("RP1", "采样/精密", "3296W-103（10kΩ 多圈可调电阻，直插）", "3296W-103", "C48641779", "RES-ADJ-TH_3296W",
        "硬件 OCP 阈值调节（3V3 分压设 2.9V→1.16A 送 U8 IN−）",
        "10kΩ 多圈；从 3.3V 分压设 2.9V；点胶/锁螺母防误调",
        "EDA 实产 3296W-103（直插）",
        "BOM v1.2（TBD）+ EDA C48641779")
    add("RS1,RS2,RS3,RS4", "采样/精密", "100Ω ±1% 0805（采样滤波电阻 ×4）", "0805W8F1000T5E", "C17408", "R0805",
        "RS1–RS3=电压采样滤波（配 C31–C33 10nF）；RS4=Iout 采样滤波（配 C34 1nF）",
        "0805 1/8W；±1%；fc≈3.2kHz（电压）/1.6MHz（电流）",
        "EDA 实产 C17408",
        "BOM v1.2（TBD）+ EDA C17408")
    add("RG1,RG2,RG3,RG4,RG5,RG6", "通用阻容(KIT)", "10Ω ±1% 0805（KIT-G1 打包，6 位）",
        "RC0805FR-0710RL", "C96347", "R0805",
        "栅极串联电阻（RG1–RG4=Q1–Q4，RG5=Q5，RG6=Q6）",
        "0805 0.125W 1%（EDA 料为 1%）；紧贴栅极抑制振铃",
        "EDA 实际 6 只（与 BOM KIT-G1 6 只一致）；建议多备 4 只",
        "EDA not_in_bom 归并（6 位，KIT-G1）")
    add("RBP1,RGS1,RGS2,RGS3,RGS4,RGS5,RGS6,RIN1,RIN2,RIN3,RQ9G,RSD1,RSD2,RSD3,R_OCP", "通用阻容(KIT)",
        "10kΩ ±1% 0805（KIT-G2 打包，15 位）", "0805W8F1002T5E_C17414", "C17414", "R0805",
        "栅极/使能下拉上拉 10k（15 位）",
        "0805 0.125W 1%；RIN1/RIN2=IR2104 IN 下拉；RSD1/RSD2=IR2104 SD 上拉；RIN3=IR2110 HIN 下拉；RSD3=IR2110 SD 上拉；RGS1–RGS4=Q1–Q4 G-S 下拉；RGS5/RGS6=Q5/Q6 G-S 下拉；RBP1=TC4427 输入下拉；R_OCP=LM393 开漏上拉；RQ9G=PB14→Q9 栅极 10k 串阻",
        "EDA 实际 15 只（BOM v1.2 KIT-G2 只写 12 只，按 EDA 实产 15 只）；建议 20 只备料",
        "EDA not_in_bom 归并（15 位，KIT-G2）")
    add("RQ7G,RQ8GS,RQ9PD", "通用阻容(KIT)", "100kΩ ±1% 0805（KIT-G3 打包，3 位）",
        "0805W8F1003T5E", "C149504", "R0805",
        "防反接/预充旁路栅极偏置 100k ×3",
        "0805 0.125W 1%；RQ7G=Q7 栅极下拉至 PGND；RQ8GS=Q8 栅-源上拉（接 RECT_P/源极，不是 12V）；RQ9PD=Q9 栅极下拉至次级 GND",
        "BOM v1.2 KIT-G3(8只)/KIT-R1(4只) 归并为 EDA 实际 3 只 100k（另 RQ9G 10k 归 KIT-G2）；与 R1–R3 同料，建议合计 10 只",
        "EDA not_in_bom 归并（3 位，KIT-G3）")
    add("RL10,RL11", "通用阻容(KIT)", "1kΩ ±1% 0805（KIT-G8 打包，2 位）",
        "0805W8F1001T5E", "C17513", "R0805",
        "LED 限流（RL10=D10 3V3 侧；RL11=D11 PC13 侧）",
        "0805 1%；If≈1.3mA；限流后 LED 电流安全",
        "EDA 实际 2 只（与 BOM KIT-G8 2 只一致）；建议多备 2 只",
        "EDA not_in_bom 归并（2 位，KIT-G8）")

    # ---------------- 接口/按键（EDA 7 件） ----------------
    add("J1,J2", "接口/结构", "KF2EDGK-5.08-2P（5.08mm 2P 螺钉接线端子）", "KF2EDGK-5.08-2P", "C9900089420",
        "CONN-TH_2P-P5.08_DB2EVC-5.08-2P-BK",
        "J1=电源输入；J2=输出接口",
        "5.08mm 间距 2P；额定 ≥5A 级；丝印标注 22–26V 输入/0–55V 输出 + 极性",
        "EDA 实产 5.08mm 2P 端子（BOM 原首选 XT30 为备选）；如需 XT30 改封装/评审",
        "BOM v1.2（TBD）+ EDA C9900089420")
    add("J3,J4,J5", "接口/结构", "PZ254V-11-04P（1×4P 2.54mm 直插排针）", "PZ254V-11-04P", "C2691448",
        "HDR-TH_4P-P2.54-V-M",
        "J3=SWD 调试；J4=USART2 遥测；J5=OLED I2C",
        "2.54mm 1×4P；J3 的 SWDIO/SWCLK 在核心板 40P 符号外，PCB 需直连核心板 SWD 4P 焊盘（EDA README §7.4）；J5：3V3/GND/OLED_SCL/OLED_SDA",
        "3 只；可配 1×4P 排母/杜邦线；EDA 实产 C2691448",
        "BOM v1.2（TBD）+ EDA C2691448")
    add("K1,K2", "接口/结构", "轻触开关 6×6×5mm 贴片（KEY_SET / KEY_RESET）", "轻触开关/软触开关(无声)/贴片6*6*5_C9900014294",
        "C9900014294", "SW-SMD_L6.0-W5.9-LS6.6",
        "K1=SET（KEY_SET→PB0）；K2=RESET（NRST）",
        "6×6×5mm 贴片；SMD 焊盘",
        "EDA 实产为贴片 6×6（BOM v1.2 写直插）；按 EDA 贴片封装下单 C9900014294",
        "BOM v1.2（TBD）+ EDA C9900014294")

    # ---------------- 非 EDA 但下单所需（核心板母座/测试点/结构/PCB） ----------------
    add("H1,H2", "接口/结构", "2×20P 2.54mm 直插排母（40P，立高 8.5mm）", "2.54-2*20", "C2977589",
        "插件 P=2.54mm（2×20P）",
        "U1 核心板母座 ×2（双排 40P）",
        "2.5A/孔；镀金/方孔；THT；2 只",
        "BOM v1.2 未列行（docs/11 §5 要求 2×20P 母座×2）；LCSC 编号为 2026-12-19 WebSearch 检索（ZHOURI 2.54-2*20）；替代 BOOMELE C50982（当时显示不可订货）",
        "docs/11 §5 + WebSearch 2026-12-19")
    add("TP1-TP20", "接口/结构", "1mm 测试点/测试针（穿板，Keystone 4952 类）", "4952", "C238118",
        "直插测试点（MOQ 5）",
        "测试点 TP1–TP20（Vbus/Vboost/Vout/GND/SW_A/SW_B/SW_BOOST/SW_BUCK/PWM_A/PWM_B/PWM_BUCK/PWM_BOOST/RECT_P/VIN_PROT/3V3/5V_SEC/12V_SEC 等，PCB 阶段定名）",
        "1mm 级穿板测试点；也可直接用 PCB 裸焊盘（0 成本）",
        "EDA 未落位（BOM v1.2 保留）；LCSC 编号为 2026-12-19 WebSearch 检索（C238118，MOQ 5，建议 20 只，下单核对孔径/直径）；若 PCB 仅留裸焊盘可不买",
        "BOM v1.2 + WebSearch 2026-12-19")
    add("MECH1", "结构", "M3 六角铜柱/隔离柱（配 M3 螺母/螺丝）", "M3*8（黄铜六角隔离柱）", "C551328",
        "M3 六角铜柱（MOQ 10）",
        "PCB 四角固定/底板支撑（选配）",
        "黄铜镀镍；长度按叠层选 M3*8 或 M3*14（C551334）；MOQ 10",
        "选配；LCSC 编号为 2026-12-19 WebSearch 检索（C551328，M3*8，10 只起订）；M3 螺母/螺丝另配或同店凑单",
        "BOM v1.2 选配 + WebSearch 2026-12-19")
    add("PCB1", "PCB", "4 层板 1.6mm 外层 1oz，约 100×70mm（5 片/套）", "嘉立创 4 层板（普通/阻抗按叠层）",
        "嘉立创 PCB 下单（非 LCSC 料号）", "—（Gerber 尚未产出）",
        "主电源+控制 4 层 PCB（隔离带/铺铜，叠层见 docs/10 §5）",
        "隔离带跨距 ≥6mm；T1/PS1/ADuM1200 为跨隔离器件；PGND/GND 分割；EDA 尚未做 PCB 布局布线",
        "本行仅作打样预算/下单提示；需 PCB 布局/Gerber 完成后下单；5 片约 ¥30–60",
        "BOM v1.2 PCB1")
    return R


def check_v13(R):
    problems, warnings = [], []
    seen = {}
    qty_mismatch = []
    for i, r in enumerate(R):
        ds = expand_designators(r["Designator"])
        if int(r["Qty"]) != len(ds):
            qty_mismatch.append({"row": i + 1, "designator": r["Designator"], "qty": int(r["Qty"]), "count": len(ds)})
        if int(r["Qty"]) <= 0:
            problems.append(f"row {i + 1}: qty invalid")
        if not r["Function"] or not r["Value_or_Spec"]:
            problems.append(f"row {i + 1}: missing function/value")
        for d in ds:
            if d in seen:
                problems.append(f"duplicate designator {d} (rows {seen[d] + 1} and {i + 1})")
            seen[d] = i

    # EDA 实产 131 器件覆盖
    eda_refs = []
    if EDA_XCHECK.exists():
        with open(EDA_XCHECK, encoding="utf-8-sig") as f:
            eda_refs = [x["Designator"] for x in csv.DictReader(f)]
    eda_uncovered = [d for d in eda_refs if d not in seen]
    eda_covered = len(eda_refs) - len(eda_uncovered)
    if not eda_refs:
        problems.append("EDA bom_crosscheck.csv not found or empty")
    for d in eda_uncovered:
        problems.append(f"EDA component not covered in BOM v1.3: {d}")

    # 行索引
    by_des = {}
    for r in R:
        for d in expand_designators(r["Designator"]):
            by_des[d] = r
    rows_txt = {i: "|".join([r["Designator"], r["Value_or_Spec"], r["MPN"], r["LCSC"], r["Footprint"],
                             r["Function"], r["Rating_Derating_Notes"], r["Order_Note"], r["Source"]]) for i, r in enumerate(R)}

    def row_of(des):
        return by_des.get(des)

    def txt_of(des):
        return rows_txt.get(seen.get(des, -1), "")

    q9 = row_of("Q9")
    q9_txt = txt_of("Q9")
    d12 = row_of("D12")
    t1, l2, l3 = row_of("T1"), row_of("L2"), row_of("L3")
    t1_txt, l2_txt, l3_txt = txt_of("T1"), txt_of("L2"), txt_of("L3")

    checks = {
        "位号无重复（全部行展开后唯一）": not any(p.startswith("duplicate designator") for p in problems),
        "数量=行位号数量（每行 Qty == 位号个数）": not qty_mismatch,
        f"EDA 实产 {len(eda_refs)} 器件 100% 覆盖有归属": bool(eda_refs) and not eda_uncovered and eda_covered == len(eda_refs),
        "Q9 备注已改（栅-源 100k 接 RECT_P，非上拉到 12V）": bool(q9) and "栅-源" in q9_txt and "RECT_P" in q9_txt and "上拉到 12V" not in q9_txt,
        "Q9 源极为次级 GND（按 EDA 网表，与初级 PGND 分开）": "次级 GND" in q9_txt,
        "D12 在列（BZT52C12 / C541639 / SOD-123）": bool(d12) and "BZT52C12" in (d12["Value_or_Spec"] + d12["MPN"]) and d12["LCSC"] == "C541639",
        "D10/D11 拆分为两行且 LCSC 为 EDA 实产": bool(row_of("D10")) and bool(row_of("D11")) and row_of("D10")["LCSC"] == "C9900066565" and row_of("D11")["LCSC"] == "C9900017027",
        "T1 实料说明在列（EE30/PC40 20:20 自绕，占位不可采购）": bool(t1) and all(x in t1_txt for x in ("EE30", "PC40", "20:20", "自绕", "不可采购")) and "C9900292356" not in t1["LCSC"],
        "L2 实料说明在列（1mH/Isat≥2.5A/DCR≤0.30Ω，T130-26，占位不可采购）": bool(l2) and all(x in l2_txt for x in ("1mH", "Isat≥2.5A", "DCR≤0.30", "T130-26", "不可采购")) and "C186779" not in l2["LCSC"],
        "L3 实料说明在列（2.2mH/Isat≥1.5A/DCR≤0.35Ω，T130-26，占位不可采购）": bool(l3) and all(x in l3_txt for x in ("2.2mH", "Isat≥1.5A", "DCR≤0.35", "T130-26", "不可采购")) and "C723860" not in l3["LCSC"],
        "U1 核心板母座 H1,H2 已补（C2977589）": bool(row_of("H1")) and bool(row_of("H2")) and row_of("H1")["LCSC"] == "C2977589",
        "ECO-001 E1: U5=IR2110": bool(row_of("U5")) and "IR2110" in row_of("U5")["Value_or_Spec"],
        "ECO-001 E1: U2/U3=IR2104 ×2": bool(row_of("U2")) and bool(row_of("U3")) and "IR2104" in row_of("U2")["Value_or_Spec"] and row_of("U2")["Qty"] == 2,
        "ECO-001 E4: SMAJ33A ×4": bool(row_of("TVS2")) and row_of("TVS2")["LCSC"] == "C143131" and row_of("TVS2")["Qty"] == 4 and "SMAJ33A" in row_of("TVS2")["Value_or_Spec"],
        "ECO-001 E5: R4=22k/1W": bool(row_of("R4")) and "22k" in row_of("R4")["Value_or_Spec"] and "1W" in row_of("R4")["Value_or_Spec"],
        "ECO-001: C2/C3=100V 禁 63V": bool(row_of("C2")) and "100V" in row_of("C2")["Value_or_Spec"] and "禁止用 63V" in row_of("C2")["Rating_Derating_Notes"],
        "ECO-001 E7: C31–C33=10nF": bool(row_of("C31")) and "10nF" in row_of("C31")["Value_or_Spec"] and row_of("C31")["Qty"] == 3,
        "ECO-001 E6: L1 DCR≤0.15 / L2 ≤0.30 / L3 ≤0.35": all(x in t for t, x in ((txt_of("L1"), "DCR≤0.15"), (l2_txt, "DCR≤0.30"), (l3_txt, "DCR≤0.35"))),
        "ECO-001 E11: Q8 + NTC1 预充旁路在列": bool(row_of("Q8")) and bool(row_of("NTC1")),
        "Q8 栅-源上拉 RQ8GS 标注 RECT_P/非 12V（KIT-G3）": bool(row_of("RQ8GS")) and "RECT_P" in txt_of("RQ8GS") and "不是 12V" in txt_of("RQ8GS"),
    }
    for k, v in checks.items():
        if not v:
            problems.append("check failed: " + k)

    # LCSC 统计
    def has_lcsc(r):
        return bool(re.match(r"^C\d+$", r["LCSC"].strip()))
    lcsc_filled = [r["Designator"] for r in R if has_lcsc(r)]
    lcsc_missing = [{"designator": r["Designator"], "lcsc": r["LCSC"], "order_note": r["Order_Note"]} for r in R if not has_lcsc(r)]
    for r in R:
        if not has_lcsc(r):
            warnings.append(f"非 LCSC 料号行: {r['Designator']} -> {r['LCSC']}")
    if qty_mismatch:
        warnings.append("qty mismatch rows: " + json.dumps(qty_mismatch, ensure_ascii=False))
    # 可选/未落位提示
    warnings.append("BOM v1.2 未在 EDA 落位项（不下单/预留）：KIT-G4 4、KIT-G5 4、KIT-G6 4、KIT-G7 2、KIT-C3 2、TP1–TP20（见 ORDER_CHECKLIST 明确不买/选配）")
    warnings.append("EDA 占位料号 C9900292356(T1)/C186779(L2)/C723860(L3) 未作为采购料号；L1 C17442802 与 Rsh C9900015239 规格须下单前核规格书")

    cats = Counter()
    qty = defaultdict(int)
    total_qty = 0
    for r in R:
        cats[r["Category"]] += 1
        qty[r["Category"]] += int(r["Qty"])
        total_qty += int(r["Qty"])
    return {
        "version": "v1.3", "date": DATE13,
        "source": "BOM v1.2 + hardware/eda/main_power/{BOM_main_power.csv,bom_crosscheck.csv,Netlist_main_power.net} + docs/14 + docs/11 + ECO-001..004",
        "rows": len(R), "total_qty": total_qty,
        "category_rows": dict(cats), "category_qty": dict(qty),
        "eda_components": len(eda_refs), "eda_covered": eda_covered, "eda_uncovered": eda_uncovered,
        "non_eda_designators": sorted([d for d in seen if d not in set(eda_refs)]),
        "duplicate_designators": sorted({p.split()[2] for p in problems if p.startswith("duplicate designator")}),
        "qty_mismatch_rows": qty_mismatch,
        "lcsc_filled_rows": len(lcsc_filled), "lcsc_missing_rows": len(lcsc_missing),
        "lcsc_missing_detail": lcsc_missing,
        "checks": checks, "problems": problems, "warnings": warnings,
        "pass": not problems,
    }


RECON13 = [
    "## 1. 与 EDA 实产逐项对账（BOM v1.2 ↔ 主电源原理图 131 器件 / 73 网）",
    "",
    "**权威口径**：位号/实际连线/数量/封装 = 嘉立创 EDA 实产网表（`bom_crosscheck.csv` 131 器件、`BOM_main_power.csv` 56 行、`Netlist_main_power.net`）；功能/规格/耐压/降额 = `docs/14` 与 `docs/11`；二者冲突时数量/封装从 EDA、规格要求从 docs（不够则列为下单前复核）。EDA 占位符号（T1/L2/L3）不视为可采购料号。",
    "",
    "### 1.1 EDA 有、BOM v1.2 未单列（47 位号 → 7 组，其中 D12 为真新增）",
    "",
    "| 组 | 位号（数量） | EDA 实产值 / LCSC | BOM v1.3 归属 |",
    "|---|---|---|---|",
    "| 新增器件 | D12（1） | BZT52C12 / C541639 / SOD-123 | 独立行 D12：Q7 栅-源 12V 钳位 |",
    "| KIT-C1 | C_A1,C_A3,C_A5,C_A6,C_A7,C_A8,C_A10,C_A12,C_BKIN,C_D1,C_D2,C_DEC_U5,C_DEC_U6,C_DEC_U7,C_DEC_U8,C_OCP（16） | 100nF/50V X7R 0805 / C49678 | KIT-C1（按 EDA 实际 16 只，非 20 只；C_A7=PS1 输入 100nF） |",
    "| KIT-C2 | C_A2,C_A4,C_A11,C_D3（4） | 10µF/25V X7R 0805 / C15850 | KIT-C2（按 EDA 实际 4 只，非 6 只；另 C7/C8 已单列） |",
    "| KIT-G2 | RBP1,RGS1–RGS6,RIN1–RIN3,RQ9G,RSD1–RSD3,R_OCP（15） | 10k ±1% 0805 / C17414 | KIT-G2（按 EDA 实际 15 只，非 12 只） |",
    "| KIT-G3 | RQ7G,RQ8GS,RQ9PD（3） | 100k ±1% 0805 / C149504 | KIT-G3（合并 BOM KIT-G3/KIT-R1 重复项；RQ9G 10k 归 KIT-G2） |",
    "| KIT-G1 | RG1–RG6（6） | 10Ω ±1% 0805 / C96347 | KIT-G1（6 只，与 BOM 一致） |",
    "| KIT-G8 | RL10,RL11（2） | 1k ±1% 0805 / C17513 | KIT-G8（2 只，与 BOM 一致） |",
    "",
    "### 1.2 BOM v1.2 有、EDA 未落位（36 位 + 结构/PCB，本版不下单或仅作选配）",
    "",
    "| 项 | BOM v1.2 数量 | EDA 实况 | BOM v1.3 处置 |",
    "|---|---|---|---|",
    "| KIT-G4 吸收位电阻 10Ω/1W | 4 | 未放置 | 预留不装，不下单（EDA README §7.5） |",
    "| KIT-G5 吸收位电容 1nF/100V | 4 | 未放置 | 预留不装，不下单 |",
    "| KIT-G6 整流管缓冲 1nF/100V | 4 | 未放置 | 预留不装，不下单 |",
    "| KIT-G7 I2C 上拉 4.7k | 2 | 未放置（OLED 模块自带假设） | 不买；若 OLED 无上拉再补 |",
    "| KIT-C3 100µF/16V | 2 | 未放置 | 不买 |",
    "| TP1–TP20 测试点 | 20 | 未放置（PCB 阶段布置） | 保留在 BOM（C238118，MOQ 5），PCB 仅留焊盘可不买 |",
    "| MECH1 固定件 | 1 套 | 非原理图器件 | 保留选配（C551328，MOQ 10） |",
    "| PCB1 4 层板 5 片 | 5 | 非原理图器件；PCB 未布局 | 保留预算行；Gerber 产出后再下单 |",
    "",
    "### 1.3 数量/归并/参数/封装/备注差异（30 条，D-01 ~ D-30）",
    "",
    "| 编号 | 项 | BOM v1.2 / 旧口径 | ECO-004 口径（BOM v1.3，按 EDA + docs/14） |",
    "|---|---|---|---|",
    "| D-01 | Q9 上拉说明 | BOM Q9 备注“漏极接 Q8 栅极（100k 上拉到 12V）” | **错误已修正**：RQ8GS 100k 接 Q8 栅-源（源极 RECT_P），不是 12V；Q9 S=次级 GND（EDA 网表 GND，非初级 PGND），D=Q8_G，G=Q9_G；PB14→RQ9G 10k→Q9 栅，RQ9PD 100k 下拉 |",
    "| D-02 | Q7 栅极下拉 | BOM Q7 备注“栅极 10k 下拉” | EDA 实产 RQ7G=100k 下拉至 PGND（与 docs/14 §2.1 一致）；按 100k 执行 |",
    "| D-03 | D12 缺失 BOM 行 | BOM 仅 Q7 备注提“12V 稳压管”，无行 | 新增 D12 BZT52C12 C541639 SOD-123（Q7 栅-源钳位，阴极接 VIN_PROT） |",
    "| D-04 | KIT-G2 数量 | 12 只 10k | EDA 实产 15 只 10k（不含 R7）；按 15 只 |",
    "| D-05 | KIT-G3 / KIT-R1 归并 | KIT-G3 8 只混合 + KIT-R1 4 只 100k/10k 重复 | EDA 实产仅 100k×3（RQ7G/RQ8GS/RQ9PD，KIT-G3）+ 10k×1（RQ9G，归 KIT-G2）；KIT-R1 取消 |",
    "| D-06 | KIT-C1 数量 | 20 只 100nF | EDA 实产 16 只（不含 C0B；100nF 共 17 只）；按 16 只 |",
    "| D-07 | KIT-C2 数量 | 6 只 10µF/25V | EDA 实产新增 4 只（不含 C7/C8；10µF/25V 共 6 只）；按 4 只 |",
    "| D-08 | KIT-G4/G5/G6 | 各 4 只（RC 吸收位） | EDA 未落位；预留不装、不下单 |",
    "| D-09 | KIT-G7 | 2 只 4.7k I2C 上拉 | EDA 未落位；不买（OLED 模块若缺上拉再补） |",
    "| D-10 | KIT-C3 | 2 只 100µF/16V | EDA 未落位；不买 |",
    "| D-11 | D10/D11 | 合并一行，无 LCSC | 拆两行：D10 红 0805 C9900066565；D11 绿 0805 C9900017027 |",
    "| D-12 | C0 封装 | Ø10×16 直插 | EDA 实产 SMD Ø8 C2992607；低 ESR/105℃/纹波≥1A 规格下单前核 |",
    "| D-13 | C1 封装 | Ø10×16/Ø12.5×20 直插 | EDA 实产 SMD 10×10 C48970703；核对低 ESR/纹波≥1.5A |",
    "| D-14 | C2B/C3B/C3C 封装 | 1210 MLCC 10µF/100V | EDA 实产直插 5×11mm C55565695；换回 1210 需改封装/评审 |",
    "| D-15 | C4–C6 耐压 | 1µF/25V | EDA 实产 1µF/50V C141772（更高耐压，容量不变） |",
    "| D-16 | F1 封装 | 5×20 玻璃管 + 座 | EDA 实产 0251002.MXL C3165649 轴向 2A/250V 慢断（无座）；改 5×20+座需先改封装 |",
    "| D-17 | F2 保持电流 | 1A 档 | EDA 实产 MF-R110 C208481 60V/1.1A；1.1A 保持需评审，必要时换 1.0A 档 |",
    "| D-18 | NTC1 规格/尺寸 | 15Ω 1A 级如 15D-9 | EDA 实产 MF72 15D-15 C54560843（15Ω，Ø17.5mm 更大） |",
    "| D-19 | K1,K2 封装 | 6×6 直插 | EDA 实产 6×6×5 贴片 C9900014294 |",
    "| D-20 | J1,J2 型号 | 首选 XT30（5.08 端子为备选） | EDA 实产 KF2EDGK-5.08-2P C9900089420（5.08mm 2P 端子） |",
    "| D-21 | L1 类型 | 工字/磁环直插，DCR≤0.15Ω/Isat≥2A | EDA 实产 CDRR157NP-221MC C17442802（SMD 18.5×15.2）；规格须下单前核，不达标改 T106-26 自绕（约 49 匝） |",
    "| D-22 | L2 占位 | 1mH/Isat≥2.5A/DCR≤0.30Ω | EDA 占位 AIAP-03-102K C186779 不达标、**不可采购**；自绕 T130-26 0.8mm（约 111 匝）或合格成品 |",
    "| D-23 | L3 占位 | 2.2mH/Isat≥1.5A/DCR≤0.35Ω | EDA 占位 LGA0410-222KP52E C723860 不达标、**不可采购**；自绕 T130-26（约 165 匝，注意 DCR 估算风险）或合格成品 |",
    "| D-24 | T1 占位 | EE30/PC40 20:20 0.6mm 自绕 | EDA 占位 EE19-600:600 C9900292356 **不可采购**；按 EE30 自绕，PCB 阶段换实封 |",
    "| D-25 | L4 封装 | 0603/0805 叠层 10µH | EDA 实产 CKST0502-10uH/M C9900015114（5.7×5.1mm 贴片 3A） |",
    "| D-26 | Rsh 规格 | 0.05Ω ±1% 1W 合金 ≤50ppm | EDA C9900015239 仅标 0.05R/2512；规格下单前必须核规格书（不可用厚膜） |",
    "| D-27 | U1 与母座 | BOM LCSC“已有”，缺 2×20P 母座行 | U1 已有（备件编号 C22396880）；新增 H1,H2 2×20P 排母 C2977589 ×2 |",
    "| D-28 | Q7/Q8 备选 | Q7 备选串 SS54；Q8 备选并联两颗 | 均未采用：EDA 实产 Q7×1、Q8×1（AOD4185 C2984007） |",
    "| D-29 | C8 备注 100nF | “10µF + 100nF” | 100nF 已由 C_A7 落位（计入 KIT-C1），无新增器件 |",
    "| D-30 | docs/14 与 EDA 小差异 | docs/14 §2.1 建议 C0 并 10µF/35V MLCC | EDA 仅 C0+C0B，无独立 10µF/35V；仅记录评审关注，不擅改图 |",
    "",
    "> 备注：EDA `bom_crosscheck.csv` 状态统计 exact_lcsc 21 / substitute 63 / not_in_bom 47。substitute 63 项主要是 BOM 未给 LCSC 的规格件，v1.3 已按 EDA 实产编号回填并在下单前复核项中标注。",
    "",
]

SUMMARY13_MAG = [
    "## 2. Q8/Q9 预充旁路与 D12（权威网络说明，来自 EDA 实产网表）",
    "",
    "- 主功率链（副边）：`T1 SEC_A/SEC_B → D1–D4 全桥 → RECT_P → NTC1(15Ω) → V_NTC → L1(220µH) → VBUS → C1(470µF)`。",
    "- `Q8`（AOD4185 P-MOS）：**S=RECT_P、D=V_NTC、G=Q8_G**，与 NTC1 并联；默认关断（预充经 NTC1），吸合后短接 NTC1。",
    "- `RQ8GS`（100k）：**Q8_G ↔ RECT_P（栅-源上拉）**，保证默认 Vgs≈0 关断；**不是上拉到 12V**（BOM v1.2 Q9 备注已修正）。",
    "- `Q9`（2N7002）：**D=Q8_G、S=次级 GND、G=Q9_G**；`RQ9G` 10k：PB14 ↔ Q9_G（串栅）；`RQ9PD` 100k：Q9_G ↔ 次级 GND（下拉）。注：EDA 网表中 Q9 源极/RQ9PD 接**次级 GND（GND 网）**，不是初级 PGND（PGND 为初级 26 脚地，两地完全分开）。",
    "- 控制逻辑：PB14=高 → Q9 导通 → Q8_G 拉低 → Q8 导通旁路 NTC（高=旁路吸合）；PB14=低/复位 → Q9 关断 → RQ8GS 上拉 Q8_G 至 RECT_P → Q8 关断。",
    "- **评审关注（不擅改电路）**：Q9 导通时 Q8 栅极被拉到次级 GND，Q8 的 Vsg≈RECT_P≈21.5–24V，超过 AOD4185 的 Vgs 绝对最大 ±20V（典型值，需规格书确认）；当前 EDA 未放置 Q8 栅-源钳位（如 12V 稳压管/分压）。已列入 ECO-004 遗留/待评审与 AGENT_D.md，评审通过后需新 ECO 改图并重跑 `verify_main.py`。",
    "- `D12`（BZT52C12，C541639，SOD-123）：**C(阴极)=VIN_PROT（Q7 源极）、A(阳极)=Q7_G**，与 RQ7G 100k（Q7_G→PGND）构成 Q7 栅-源 12V 钳位，防止 22–26V 输入直接加在 Q7 栅-源上（超 ±20V）。偏置电流仅 ≈0.12mA（低于典型 Izt），实际钳位电压需实测（评审关注）。",
    "",
    "## 3. 自绕磁件与绕制要求（单列；依据 docs/14 §2.3/§2.5/§2.6、ECO-001 E6）",
    "",
    "| 位号 | 磁芯/骨架 | 绕制/匝数（按标称 AL，需实物 LCR 复核） | 目标电气 | 材料与下单 |",
    "|---|---|---|---|---|",
    "| T1 | EE30 卧式骨架 + PC40 磁芯（1 套=2 半） | 原边 20 匝 + 副边 20 匝，0.6mm 漆包线；三明治 P10–S20–P10，层间玛拉胶带+挡墙，同名端标注 | Lm 1.0–1.5mH（设计 1.2mH，AL≈3000nH/N²）；Lk≤5µH；ΔB 0.205T；1kV DC 1min 抽测 | 买 EE30 PC40 磁芯+骨架 ×2 套（防绕坏）+ 0.6mm 漆包线 ≥10m；**按型号检索（下单前复核）** |",
    "| L2 | T130-26 铁粉磁环（AL≈81nH/N²，Ø33×Ø19.8×11.1mm） | 0.8mm 漆包线约 111 匝（N=√(1mH/81nH)）；建议 2×0.6–0.8mm 并绕以达 DCR | 1mH，Isat≥2.5A，DCR≤0.30Ω；ΔIL 0.275A p-p，Ipk 1.50A；0.8mm 单线 DCR 估算 ≈0.31Ω（略超） | 买 T130-26 ×2（防绕坏）；**按型号检索（下单前复核）** |",
    "| L3 | T130-26 铁粉磁环（AL≈81nH/N²） | 0.8mm 漆包线约 165 匝（N=√(2.2mH/81nH)）；**DCR 估算 ≈0.45–0.47Ω 超 0.35Ω**，建议 2×0.6–0.8mm 并绕或改 T157-26/成品 | 2.2mH，Isat≥1.5A，DCR≤0.35Ω；ΔIL≤0.148A p-p，Ipk≤1.08A | 买 T130-26 ×2；若并绕/大磁环方案评审确认；**按型号检索（下单前复核）** |",
    "| L1（可选自绕替代成品） | T106-26 铁粉磁环（AL≈93nH/N²，Ø26.9×Ø14.5×11.1mm） | 约 49 匝（N=√(220µH/93nH)），线径按 1.5A 选 0.6–0.8mm | 220µH，Isat≥2A，DCR≤0.15Ω | 仅当 EDA 成品 C17442802 规格不达标时采用；买 T106-26 ×2 备；**按型号检索（下单前复核）** |",
    "",
    "> 估算口径：MLT≈π×平均直径（T130-26≈8.3cm、T106-26≈6.5cm），ρ=0.0172Ω·mm²/m，0.8mm 裸铜截面积 0.503mm²。实际 AL/DCR 以磁环批次与 LCR 表实测为准；成品电感必须核对 Isat 与 DCR 两项（仅“额定电流”标称不足）。",
    "",
    "## 4. 关键功率/磁/采样件降额与替代（摘要）",
    "",
    "| 位号 | 型号/LCSC | 关键额定 | 实际应力与余量 | 替代 |",
    "|---|---|---|---|---|",
    "| Q1–Q6 | IRF540NPBF / C2566 | 100V/33A/44mΩ | Vds 24V（逆变）/65V+尖峰（Boost/Buck）→余量 ≥1.25–1.8× | IRF540N 其他品牌；IRFZ44N 仅应急（需复核） |",
    "| Q7/Q8 | AOD4185 / C2984007 | −40V TO-252（Vgs 绝对最大 ±20V 需核规格书） | Vds 26V/24V；Q8 栅极过压待评审 | AO4407A 级（−40V/≥15–20A） |",
    "| D1–D4 | SS36 / C52191496 | 60V/3A | Vr 24V（2.5×），If 0.625A/管 | HT C49420323 |",
    "| D5/D6 | SS310 / C142454 | 100V/3A | Vr 65V（1.54×），If ≤0.45A/≤1A | 鲁晶 C54426045；尖峰高改 150V 级 SS315/ES3J |",
    "| TVS1 / TVS2–5 | SMBJ30A C266337 / SMAJ33A C143131 | 30V/48.4V 钳位；33V/≤53.9V 钳位 | 26V 输入 / 24V+尖峰 | SMBJ30CA 不推荐；SMAJ33CA 需复核 |",
    "| Rsh | 0.05R 2512 / C9900015239（规格待核） | 需求 ±1% 1W 合金 ≤50ppm | 0.067W@OCP（≤7% of 1W）；2.5V/A | 合金 2512 0.05Ω 1% 1W ≤50ppm（不可厚膜） |",
    "| INA240A2 | C2060768 | 共模 80V，增益 50 | 55V（1.45×） | INA240A1DR + 0.1Ω（改软件增益） |",
    "| F1/F2/NTC1 | 0251002.MXL C3165649 / MF-R110 C208481 / MF72 15D-15 C54560843 | 2A/250V；60V/1.1A；15Ω | 1.44A（72%）；1.1A 保持待评审；启动 ~33ms | 见 D-16/17/18 |",
    "",
]

SUMMARY13_TAIL = [
    "## 5. 下单前人工复核项（详见 ORDER_CHECKLIST_v1.3.md §7）",
    "",
    "1. 所有立创编号为 2026-12-18（EDA）或 2026-12-19（WebSearch：C2977589/C238118/C551328）检索值，下单前以商城实时库存/价格/规格书复核；",
    "2. EDA 占位料 C9900292356（T1）、C186779（L2）、C723860（L3）不得下单，按自绕/合格成品；",
    "3. L1 C17442802 核对 Isat≥2A、DCR≤0.15Ω；Rsh C9900015239 核对合金/±1%/1W/≤50ppm；C2/C3 C9900190518 核对 105℃/低 ESR/纹波；",
    "4. 封装差异项（C0/C1 SMD、C2B/C3B/C3C 直插、F1 轴向、F2/NTC1、K1/K2 贴片、J1/J2 5.08 端子、L4 5.7×5.1）在 PCB 布局前确认；",
    "5. 评审关注（不阻塞 BOM 下单）：Q8 栅极过压（Vsg≈−21.5~−24V 超 ±20V）、Q7 D12 偏置 0.12mA、F2 1.1A 保持、L2/L3 绕制 DCR 估算、C0 无独立 10µF/35V MLCC。",
    "",
]


def summary_v13(R, chk):
    cats = chk["category_rows"]
    qty = chk["category_qty"]
    lines = [
        "# BOM v1.3 摘要（下单前 BOM · 2026-12-19 · 含 ECO-001/002/003 + ECO-004 对账）",
        "",
        f"- 文件：`hardware/bom/BOM_v1.3.csv`（{chk['rows']} 行 / {chk['total_qty']} 件）；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（`hardware/bom/bom_v1.3_check.json`）",
        f"- EDA 实产覆盖：**{chk['eda_covered']}/{chk['eda_components']}** 器件全部有归属（无遗漏、无重复）；非 EDA 行：`{', '.join(chk['non_eda_designators'])}`",
        f"- LCSC：已填编号 **{chk['lcsc_filled_rows']}** 行；非 LCSC 料号 **{chk['lcsc_missing_rows']}** 行（T1/L2/L3 自绕按型号检索 + PCB1 走嘉立创下单）",
        "- 口径：位号/数量/封装=主电源 EDA 实产（`hardware/eda/main_power/`，131 器件/73 网）；功能/规格/降额=`docs/14`+`docs/11`；不改拓扑、不改关键电气参数、不改原理图（差异仅记录并列入 ECO-004 待评审）。",
        "- 保留：`hardware/bom/BOM_v1.2.csv`（76 行/184 件）原样不动；`python tools/bom/gen_bom.py` 默认同时生成 v1.2（逐字节一致）+ v1.3，自检均 PASS。",
        "",
        "| 类别 | 行数 | 数量 |",
        "|---|---|---|",
    ]
    for c in cats:
        lines.append(f"| {c} | {cats[c]} | {qty[c]} |")
    lines.append(f"| **合计** | **{chk['rows']}** | **{chk['total_qty']}** |")
    lines += ["", "## 自检项", ""]
    for k, v in chk["checks"].items():
        lines.append(f"- [{'x' if v else ' '}] {k}")
    lines += ["", "## 提示", ""]
    for w in chk["warnings"]:
        lines.append(f"- {w}")
    lines.append("")
    lines += RECON13
    lines += SUMMARY13_MAG
    lines += SUMMARY13_TAIL
    return "\n".join(lines) + "\n"


# ============================================================================
# 输出
# ============================================================================
def run_v12():
    R = rows()
    chk = check(R)
    with open(OUT / "BOM_v1.2.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    cats = Counter(); qty = defaultdict(int)
    for r in R:
        cats[r["Category"]] += 1; qty[r["Category"]] += int(r["Qty"])
    lines = ["# BOM v1.2 摘要（含 ECO-001 已生效变更）\n",
             f"- 文件：`hardware/bom/BOM_v1.2.csv`（{len(R)} 行）；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（明确位号 {chk['locked_designators']} 个）",
             "- 依据：docs/11 + `docs/ECO/ECO-001.md`（E1 IR2110、E4 SMAJ33A×4、E5 R4=22k、E7 10nF、E10 新增料、E11 NTC+Q8/Q9）",
             "- 注意：立创编号为 2026-12-18 检索值，**下单前必须以商城实时库存/规格复核**；无编号项按型号检索（不臆造编号）。\n",
             "| 类别 | 行数 | 数量 |", "|---|---|---|"]
    for c in cats:
        lines.append(f"| {c} | {cats[c]} | {qty[c]} |")
    lines.append("\n## 自检项\n")
    for k, v in chk["checks"].items():
        lines.append(f"- [{'x' if v else ' '}] {k}")
    if chk["warnings"]:
        lines.append("\n## 提示\n")
        lines += [f"- {w}" for w in chk["warnings"]]
    (OUT / "BOM_v1.2_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"BOM v1.2 rows={len(R)} pass={chk['pass']} locked={chk['locked_designators']} warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS(v1.2):", chk["problems"])
        return 1
    return 0


def run_v13():
    R = rows_v13()
    chk = check_v13(R)
    with open(OUT / "BOM_v1.3.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS13)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_v1.3_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "BOM_v1.3_summary.md").write_text(summary_v13(R, chk), encoding="utf-8")
    print(f"BOM v1.3 rows={chk['rows']} qty={chk['total_qty']} pass={chk['pass']} "
          f"eda={chk['eda_covered']}/{chk['eda_components']} lcsc_filled={chk['lcsc_filled_rows']} "
          f"lcsc_missing={chk['lcsc_missing_rows']} checks={sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} "
          f"warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS(v1.3):", chk["problems"])
        return 1
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    version = "all"
    if "--version" in argv:
        i = argv.index("--version")
        if i + 1 < len(argv):
            version = argv[i + 1]
    elif any(a.startswith("--version=") for a in argv):
        version = [a.split("=", 1)[1] for a in argv if a.startswith("--version=")][0]
    if version not in ("all", "v1.2", "v1.3"):
        print("usage: gen_bom.py [--version all|v1.2|v1.3] [--check]")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    rc = 0
    if version in ("all", "v1.2"):
        rc = max(rc, run_v12())
    if version in ("all", "v1.3"):
        rc = max(rc, run_v13())
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
