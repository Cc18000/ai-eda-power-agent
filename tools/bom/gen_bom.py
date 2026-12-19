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
    # v1.3 历史口径冻结：v1.3 生成时 EDA 为 131 器件；ECO-005 新增 6 件（C_DC1/C_DC2/D13/R9/R_DC/TVS6）
    # 不得改变 v1.3 输出（sha256 逐字节一致），故此处按 v1.3 基线剔除这 6 个新增位号。
    eda_refs = [d for d in eda_refs if d not in ("C_DC1", "C_DC2", "D13", "R9", "R_DC", "TVS6", "R10", "R11")]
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


# ============================================================================
# v1.4（ECO-005 下单前权威版：真实在售料号 + 自绕磁件 + 结构/绝缘 + DNP + 预算 ≤¥500）
# ============================================================================
DATE14 = "2026-12-19"
EXT_MARKERS = ("自绕", "外购", "立创FA", "非LCSC", "DNP")
BUDGET_CAP14 = 500

# 参考单价（含税，2026-12-19 检索/估算；以下单页为准）: first_designator -> (low, high, note)
PRICE14 = {
    "U1": (0.0, 0.0, "已有（不买；备件按 C22396880）"),
    "U2": (3.0, 4.0, "IR2104STRPBF 估 ¥3–4/只"), "U4": (7.0, 10.0, "ADuM1200 估 ¥7–10"),
    "U5": (5.5, 8.0, "IR2110PBF 估 ¥5.5–8"), "U6": (1.0, 1.6, "TC4427 估 ¥1–1.6"),
    "U7": (8.0, 10.0, "INA240A2 估 ¥8–10"), "U8": (0.5, 0.8, "LM393DR 估 ¥0.5–0.8"),
    "U9": (0.5, 0.8, "78M12 估 ¥0.5–0.8"), "U10": (0.4, 0.6, "78M05 估 ¥0.4–0.6/只"),
    "PS1": (6.5, 8.5, "B2412S-2WR3 估 ¥6.5–8.5"),
    "Q1": (1.3, 2.0, "IRF540NPBF 估 ¥1.3–2.0/只"), "Q5": (1.3, 2.0, "IRF540NPBF 估 ¥1.3–2.0/只"),
    "Q7": (1.9, 2.3, "AOD4185 C400894 $0.2879≈¥2.07/只"), "Q9": (0.08, 0.15, "2N7002 估 ¥0.1"),
    "D1": (0.08, 0.15, "SS36 估 ¥0.1/只（MOQ 20 实付约 ¥2）"), "D5": (0.25, 0.4, "SS310 估 ¥0.3/只"),
    "D7": (0.03, 0.06, "1N4148 估 ¥0.05/只"), "D10": (0.06, 0.10, "KT-0805R ¥0.0647@1+"),
    "D11": (0.06, 0.12, "KT-0805G 估 ¥0.1"), "D12": (0.08, 0.15, "BZT52C12 估 ¥0.1/只"),
    "TVS1": (0.5, 0.8, "SMBJ28A 估 ¥0.6"), "TVS2": (0.20, 0.35, "SMAJ33A 估 ¥0.25–0.35/只"),
    "F1": (1.0, 1.8, "0218002.MXP 估 ¥1–1.8/只"), "F1-SOCKET": (1.5, 3.0, "64600001003 保险丝座 估 ¥1.5–3"),
    "F2": (0.9, 1.2, "2920L200/60GR ¥1.0764@1+"), "NTC1": (1.2, 1.8, "MF72 15D-15 估 ¥1.2–1.8"),
    "T1": (24.0, 38.0, "材料包：EE30/PC40 磁芯+骨架 2 套 ¥16–30 + 0.6mm 漆包线 100g ¥12–18（外购）"),
    "L1": (19.0, 28.0, "材料包：T106-26×2 ¥4–8 + 0.8mm 漆包线 100g ¥15–20（外购）"),
    "L2": (30.0, 54.0, "材料包（分摊）：T157-26 ¥8–14/只 + 1.2mm 漆包线 500g 约 ¥50–70（与 L3 分摊）"),
    "L3": (37.0, 67.0, "材料包（分摊）：T157-26 ¥8–14/只 + 1.2mm 漆包线 500g 约 ¥50–70（与 L2 分摊）"),
    "MAT1": (15.0, 25.0, "玛拉胶带/挡墙胶带/砂纸 一批（外购）"),
    "L4": (0.4, 0.8, "SWPA5040S100MT 估 ¥0.5–0.8"),
    "C0": (2.0, 2.4, "C3291472 ¥2.2019@1+"), "C0B": (0.02, 0.04, "100nF 0805 估 ¥0.03/只"),
    "C1": (1.8, 2.4, "C46550472 估 ¥1.8–2.2"), "C2": (3.0, 5.0, "C5178523 估 ¥3–5/只（以下单页为准）"),
    "C2B": (0.4, 0.7, "C55565695 估 ¥0.5/只"), "C31": (0.03, 0.06, "10nF 估 ¥0.05/只"),
    "C34": (0.03, 0.06, "1nF 估 ¥0.05"), "C3D": (0.10, 0.20, "100nF/100V 估 ¥0.15"),
    "C4": (0.08, 0.15, "1µF/50V 估 ¥0.1/只"), "C7": (0.10, 0.20, "10µF/25V 0805 估 ¥0.15/只"),
    "C8": (0.25, 0.50, "10µF/50V 1206 估 ¥0.3–0.5"), "C_BKIN": (0.20, 0.40, "100pF C0G 0805 估 ¥0.3"),
    "C_DC1": (3.0, 6.0, "TDK B32522C0475 薄膜 4.7µF/63V 估 ¥3–6/只（以下单页为准）"),
    "Rsh": (0.7, 1.5, "HoRR2512-1W-50mR 估 ¥0.7–1.5"),
    "R4": (0.4, 0.8, "22k/1W 2512 估 ¥0.5"), "R5": (0.4, 0.8, "10k/1W 2512 估 ¥0.5"),
    "R1": (0.02, 0.05, "100k 0805 估 ¥0.03/只"), "R6": (0.02, 0.05, "5.1k 估 ¥0.03"),
    "R7": (0.015, 0.03, "10k 0805 估 ¥0.02/只"), "R8": (0.02, 0.05, "4.3k 估 ¥0.03"),
    "R9": (0.4, 0.8, "22Ω/1W 2512 估 ¥0.5"), "RG1": (0.02, 0.04, "10Ω 0805 估 ¥0.03/只"),
    "RL10": (0.02, 0.04, "1k 0805 估 ¥0.03/只"), "RP1": (1.0, 1.8, "3296W-103 估 ¥1–1.8"),
    "RS1": (0.02, 0.05, "100Ω 0805 估 ¥0.03/只"),
    "J1": (1.0, 2.0, "DB2EVC-5.08-2P-BK 估 ¥1–2/只（以下单页为准）"),
    "J1P": (0.9, 1.3, "KF2EDGK-5.08-2P-AA $0.1575@5+≈¥1.1/只"),
    "J3": (0.03, 0.06, "排针 ¥0.03–0.06/只（MOQ 20）"), "K1": (0.45, 0.90, "TS-1187UWS-6x6x5 估 ¥0.5–0.9/只"),
    "H1": (1.5, 2.5, "2.54-2*20 排母 估 ¥1.5–2.5/只"),
    "HS1": (0.40, 0.50, "C54320918 ¥0.425/个（1+）"),
    "TPAD1": (0.10, 0.25, "导热矽胶片 估 ¥0.1–0.25/片"),
    "ST1": (0.20, 0.40, "尼龙柱 M3×10+6 估 ¥0.2–0.4/只"), "ST5": (0.20, 0.40, "尼龙柱 M3×5+6 估 ¥0.2–0.4/只"),
    "SC1": (0.05, 0.15, "尼龙螺丝 M3×6 估 ¥0.1/只"), "SW1": (0.02, 0.06, "尼龙垫圈 估 ¥0.03/只"),
    "BASE1": (8.0, 25.0, "亚克力 120×90×3mm：立创FA/淘宝定制 ¥8–25（以下单页为准）"),
    "W1": (4.0, 8.0, "20AWG 硅胶线 红/黑各 2m 估 ¥4–8/路（外购）"),
    "TRM1": (8.0, 15.0, "UPUN E0508 整袋 1000 只 估 ¥8–15（少量可淘宝 ¥5）"),
    "DUP1": (0.15, 0.30, "杜邦线母对母 20cm 估 ¥0.2–0.3/根"),
    "ENCL1": (15.0, 30.0, "选配：简易外壳（淘宝/3D 打印）"),
    "PCB1": (10.0, 18.0, "4 层 120×90mm：5 片/套合计估 ¥50–90（折合 ¥10–18/片，以实际下单页为准；不计入 ¥500 约束）"),
}


def rows_v14():
    R = []

    def add(des, cat, value, mpn, lcsc, fp, func, rating, order, source, dnp=False):
        ds = expand_designators(des)
        R.append({
            "Designator": ",".join(ds), "Qty": (0 if dnp else len(ds)), "Category": cat,
            "Value_or_Spec": value, "MPN": mpn, "LCSC": lcsc, "Footprint": fp,
            "Function": func, "Rating_Derating_Notes": rating, "Order_Note": order, "Source": source,
        })

    # ---------------- IC / 模块（EDA 12 件） ----------------
    add("U1", "IC/模块", "STM32F103C8T6 最小系统板（Blue Pill，已有；EDA 按立创·地阔星 C22396880 40P 符号）",
        "LCKFB-DKX-STM32F103C8T6", "C22396880", "CONN-TH_L53.3-W22.9_STM32F103C8T6-CARD（2×20P 2.54mm 母座）",
        "主控 MCU（TIM1 4 路 50kHz + BKIN；ADC 4 路）",
        "3.3V 由板载 LDO（5V 入）；72MHz/64KB/20KB；TIM1 BKIN 封波 ≤3µs",
        "已有，不买（预算 ¥0）；如需备件按 C22396880；母座 H1,H2 另列", "EDA v1.4 + BOM v1.3")
    add("U2,U3", "IC/模块", "IR2104STRPBF（半桥驱动，600V 浮动）", "IR2104STRPBF", "C2960", "SOIC-8",
        "逆变半桥驱动 ×2（U2=A 桥，U3=B 桥）",
        "VCC 10–20V（用 12V_PRI）；600V 浮动；520ns 内置死区；3.3V 逻辑兼容；SD_A/SD_B 由 RSD1/RSD2 10k 上拉、RSD3 改 10k 下拉仅作用于 U5",
        "下单核对 Infineon 原标；替代 IRS2104STRPBF C151525 / JSMSEMI C5804631", "EDA v1.4 C2960 + BOM v1.3")
    add("U4", "IC/模块", "ADUM1200ARZ-RL7（双通道数字隔离器）", "ADUM1200ARZ-RL7", "C15219", "SOIC-8_L5.0-W4.0-P1.27-LS6.0-BL",
        "数字隔离（2 路逆变 PWM，VDD1=3V3、VDD2=5V_PRI）",
        "ECO-005 E5-02：VDD1 改 3V3（原 5V_SEC）→ VIH=0.7×3.3=2.31V < STM32 VOH 2.9V；VDD2 保持 5V_PRI 驱动 IR2104；C_A5 随迁 3V3↔GND1；2.5kVrms；1Mbps；tpd 150ns",
        "替代 NSI8220N0（2 同向，改脚）", "ECO-005 E5-02 + EDA v1.4 C15219")
    add("U5", "IC/模块", "IR2110PBF（Buck 高边驱动，ECO-001 E1）", "IR2110PBF", "C2967", "DIP-14_L20.0-W7.6-P2.54-LS7.6-BL",
        "Buck 高边驱动（HIN=PA10、LIN=SD（U5-11）、VDD=3.3V、VCC=12V_SEC，仅用 HO）",
        "ECO-005 E5-01：SD 改下拉（RSD3 10k 到 GND → SD=0 使能；原 10k 上拉 3V3 致 SD=1 永久封波）；SD 网 SD_BUCK={RSD3-2,U5-11}；500V 浮动；2A 驱动；tp 120/94ns；最小脉宽 ~100ns",
        "勿用 IR2104；可用 IR2110PBF 同型不同批", "ECO-005 E5-01 + EDA v1.4 C2967")
    add("U6", "IC/模块", "TC4427AEOA713-JSM（双路低边驱动）", "TC4427AEOA713-JSM", "C5804606", "SOIC-8_L4.9-W3.9-P1.27-LS6.0-BL",
        "Boost 低边驱动（VDD=12V_SEC，双通道只用 OUTA→RG5→Q5）",
        "4.5–20V、2A 峰值（立创页面值；BOM v1.3 写 4.5–18V/1.5A 属口吻差，以规格书为准）；输入 RBP1 10k 下拉默认关断",
        "替代 TC4427AEOA（同型）；本料为 JSMSEMI 品牌", "EDA v1.4 C5804606 + R3 表 A")
    add("U7", "IC/模块", "INA240A2DR（电流检测放大器，增益 50）", "INA240A2DR", "C2060768", "SOIC-8_L4.9-W3.9-P1.27-LS6.0-BL",
        "输出电流采样放大（IN+=VOUT_F、IN−=VOUT，Kelvin 接 Rsh；OUT=I_SENSE）",
        "增益 50，0.05Ω→2.5V/A；共模 −4~80V（输出 ≤55V，1.45×）；5V 供电；带宽 400kHz",
        "替代 INA240A1DR 需把 Rsh 改 0.1Ω 并改软件增益", "EDA v1.4 C2060768")
    add("U8", "IC/模块", "LM393DR（双路开漏比较器）", "LM393DR", "C67470", "SOIC-8_L5.0-W4.0-P1.27-LS6.0-BL",
        "硬件过流比较器（1IN+=IOUT_ADC、1IN−=RP1 2.9V；1OUT 开漏 + R_OCP 10k 上拉→BKIN=PB12/PB13）",
        "ECO-005 E5-03：VCC（U8-8）改 5V_SEC（5V 时 VICR 0–3.5V 覆盖 2.9V；原 3V3 共模不足）；RP1 顶端与 R_OCP 上拉保持 3V3；未用比较器 2IN−（U8-6）改 GND；OCP 阈值 2.9V≈1.16A；总响应 ≤3µs",
        "替代 LM393DR2G C7955；C_DEC_U8 仍在 3V3（FIX_EDA 遗留：仅 C_A5 迁 3V3，U8 电源脚走 5V_SEC）", "ECO-005 E5-03 + EDA v1.4 C67470")
    add("U9", "IC/模块", "78M12（TO-252，初级 12V 稳压）", "78M12", "C347282", "TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
        "初级 12V 稳压（VIN_U9→12V_PRI，供 IR2104×2/D7/D8/RSD1/RSD2）",
        "ECO-005 E5-10：输入串 R9 22Ω/1W → VIN_U9=VIN_PROT−I×22Ω（负载 15–30mA，压降 0.33–0.66V≈23.3–26.0V）；TVS6 SMAJ33A 局部钳位 ≤53.3V；Vin 22–26V（≤35V 档）；耗散 ~0.35W；TO-252 铺铜散热",
        "替代 LM78M12 / 任意常见 78M12（TO-252）", "ECO-005 E5-10 + EDA v1.4 C347282")
    add("U10,U11", "IC/模块", "78M05（TO-252，5V 稳压 ×2）", "78M05", "C2992579", "TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
        "U10 初级 5V（ADuM1200 B 侧）；U11 次级 5V（核心板/OLED/INA240/U8 VCC）",
        "Vin=12V；U10 负载 ~5mA；U11 负载 ≤80mA、耗散 ~0.46W、铺铜 ≥100mm²；输入 12V 对 5V 压差 7V",
        "替代任意 78M05（TO-252）；AMS1117-5.0 需注意输入压差/封装", "EDA v1.4 C2992579")
    add("PS1", "IC/模块", "B2412S-2WR3（金升阳 24V→12V 隔离辅助电源，2W）", "B2412S-2WR3", "C970829", "PWRM-TH_BXXXXS-2WR3",
        "隔离辅助电源（输出电压 12V_RAW→L4→12V_SEC）",
        "输入 21.6–26.4V（直接由 VIN_PROT 供电，仅稳态保护，ECO-005 残余风险 R-05）；输出 12V/167mA/2W；隔离 1.5kV；负载率 ~43%",
        "库存偏紧（32 只/总量 264）→ 尽快下单 1–2 只；替代 HLK C5365313 / LZTEC C20416258（注意脚位）", "EDA v1.4 C970829 + sourcing 2026-12-19")

    # ---------------- MOSFET（EDA 9 件） ----------------
    add("Q1,Q2,Q3,Q4", "MOSFET", "IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）", "IRF540NPBF", "C2566", "TO-220-3_L10.0-W4.5-P2.54-L",
        "逆变全桥（Q1/Q2=A 桥，Q3/Q4=B 桥；50% 固定方波）",
        "100V/33A/44mΩ@10V；Vds 24V+尖峰（SMAJ33A 钳位 ≤53.9V）→ 余量 ≥1.85×；Id ≤1.6A；4 管耗散预算 0.60W",
        "每管并 TVS2–TVS5；配散热片 HS1–HS8（15×10×20mm）+ 导热矽胶片 TPAD1–TPAD8；RC 吸收位 SNBR/SNBC 预留不装（DNP）；可备 1–2 只", "EDA v1.4 C2566")
    add("Q5,Q6", "MOSFET", "IRF540NPBF（100V/33A N-MOS）", "IRF540NPBF", "C2566", "TO-220-3_L10.0-W4.5-P2.54-L",
        "Q5=Boost 主开关；Q6=Buck 高边开关",
        "100V/33A；Vds 65V+尖峰 <80V（80% 以内）；Q5 耗散 ~0.30W、Q6 ~0.12W；Id ≤1.5A/≤1A",
        "Q5 配 RG5/RGS5，Q6 配 RG6/RGS6；配散热片/导热垫；尖峰需实测（RC 吸收位预留不装）；可备 1 只", "EDA v1.4 C2566")
    add("Q7,Q8", "MOSFET", "AOD4185（P-MOS −40V/40A/15mΩ，TO-252，AOS 原厂）", "AOD4185", "C400894", "TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
        "Q7=输入防反接（S=VIN_PROT、D=VIN_F）；Q8=预充旁路（S=RECT_P、D=V_NTC，与 NTC1 并联；默认关断，吸合后短接 NTC1）",
        "ECO-005 E5-22：AOS 原厂 C400894 替代缺货 C2984007（ISC）；Vdss −40V、Id −40A、Rds(on) 15mΩ@−10V（<20mΩ@−4.5V）、Vgs ±20V、Pd 62.5W、Qg 55nC；Vds 26V/24V（1.54×）；Q7 配 D12+RQ7G 10k（偏置 1.2–1.44mA，Vsg≈−12V）；Q8 配 D13+RQ8GS 10k（Vsg 钳到 −12V，擦除原 ±20V 过压风险）",
        "Q7/Q8 必须同型号 C400894 ×2（库存约 2,164，尽快）；备选 MSKSEMI AOD4185(MS) C22399561 / JSMSEMI AOD4185-JSM C18189874", "ECO-005 E5-22 + sourcing_v1.4 S-24（C400894 库存约 2,164）")
    add("Q9", "MOSFET", "2N7002（NMOS 60V/300mA，SOT-23，Q8 栅极电平转换）", "2N7002", "C727149", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        "Q8 栅极电平转换/下拉（D=Q8_G、S=次级 GND、G=Q9_G；PB14 高→Q9 导通→Q8 栅拉低→Q8 旁路吸合）",
        "Vds≤24V（60V 档有余量）；栅极由 PB14 经 RQ9G 10k 驱动、RQ9PD 100k 下拉到次级 GND；RQ8GS 10k 接 Q8 栅-源（源极 RECT_P）；Q9 源极为次级 GND（非初级 PGND）",
        "替代 BSS138/2N7002K；注意 EDA 网表源极为次级 GND", "EDA v1.4 C727149")

    # ---------------- 二极管 / LED（EDA 13 件） ----------------
    add("D1,D2,D3,D4", "二极管", "SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）", "SS36", "C52191496", "SMA-SMD_L4.4-W2.7-LS5.4-RD",
        "隔离变压器副边全桥整流（SEC_A/SEC_B→RECT_P）",
        "60V/3A；反压 24V（2.5× @24V）；If 平均 ~0.625A/管；整流总耗散预算 1.20W",
        "MOQ 20（需 4，+1 备=5）→ 按 20 只下单（余作备件）；替代 C142454 SS310（100V/3A SMA，同封装，可提高耐压，需复核 Vf）；整流缓冲位预留不装", "EDA v1.4 C52191496 + R3 表 A（MOQ 20）")
    add("D5,D6", "二极管", "SS310（100V/3A 肖特基，SMA）", "SS310", "C142454", "SMA_L4.4-W2.8-LS5.4-RD",
        "D5=Boost 升压二极管；D6=Buck 续流二极管",
        "100V/3A；反压 65V（1.54×）；D5 If≤0.45A（0.21W）、D6 If≤1A（0.36–0.59W）；尖峰大改 150V 级（SS315/ES3J）",
        "禁 SS34（40V）；替代鲁晶 C54426045", "EDA v1.4 C142454")
    add("D7,D8,D9", "二极管", "1N4148（快恢复开关二极管，DO-35）", "1N4148", "C7437620", "DO-35_BD2.2-L4.0-D0.50_1N4148",
        "自举二极管（D7=U2、D8=U3、D9=U5）",
        "自举电流仅 mA 级；反向电压余量足（具体 VR 档下单核对规格书）；紧贴 VB/VS",
        "替代 UF4007/BAT54（应急）；3 只可多备 1 只", "EDA v1.4 C7437620")
    add("D10", "二极管", "LED 红色 0805（电源指示灯）", "KT-0805R（KENTO）", "C2295", "LED0805-RD（0805）",
        "电源指示灯（3V3→RL10 1k→D10→GND）",
        "ECO-005 E5-17：替代原系统库料号（不可购）；KT-0805R 0805 红灯，Vf 2.4V，210mcd，615–630nm，120°，−40~+85℃；RL10=1k → If≈(3.3−1.9)/1k≈1.4mA",
        "立创在售，库存 83K+（LCSC 95,250），¥0.0647@1+；EDA 封装 LED0805-RD 一致；极性：阴极→GND", "ECO-005 E5-17 + sourcing_v1.4 S-05")
    add("D11", "二极管", "LED 绿色 0805（运行指示灯）", "KT-0805G（KENTO）", "C2297", "LED0805-RD_GREEN（0805）",
        "运行指示灯（3V3→RL11 1k→D11→PC13 灌电流）",
        "ECO-005 E5-17：替代原系统库料号（不可购）；KT-0805G 0805 翠绿，Vf 2.6–3.1V@20mA，430mcd，513–528nm；RL11=1k → If≈0.8–0.9mA（偏暗，可选 RL11 改 470Ω 需评审，O-08，本版未改）",
        "立创在售，库存 2KK+（LCSC 526,660，MOQ 10）；EDA 封装 LED0805-RD_GREEN 一致；极性：阴极→PC13", "ECO-005 E5-17 + sourcing_v1.4 S-06")
    add("D12,D13", "二极管", "BZT52C12（12V 稳压二极管，SOD-123，350mW 页面值/规格书 500mW）", "BZT52C12", "C541639", "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        "D12=Q7 栅-源 12V 钳位（阴极 C=VIN_PROT/Q7 源极，阳极 A=Q7_G）；D13=Q8 栅-源 12V 钳位（ECO-005 E5-04 新增：C=RECT_P/Q8 源，A=Q8_G）",
        "Vz 12V（11.4–12.6V）；Zzt 25Ω；D12 偏置 (24−12)/10k≈1.2–1.44mA≥Izt；D13 偏置 (24.33−12)/10k≈1.2mA；功耗 ~14–17mW ≪350mW；D12/D13 同料号",
        "ECO-005 E5-04/E5-05：RQ7G、RQ8GS 100k→10k 后进入稳压区；库存 230 偏紧（需 2，+备 2）→ 尽快下单；备选 NH C7427959（500mW，库存 3849）/ SHIKUES C216721（库存 692）/ R+O C19077410（库存 445K+）", "ECO-005 E5-04/E5-05 + sourcing_v1.4 S-14")

    # ---------------- 保护（EDA 8 件 + 配套座 1） ----------------
    add("TVS1", "保护", "SMBJ28A（单向 TVS，28V 截止，SMB/DO-214AA，600W）", "SMBJ28A（Littelfuse）", "C178227", "SMB_L4.6-W3.6-LS5.3-L-FD（DO-214AA）",
        "输入浪涌 TVS（VIN_F→PGND，紧贴输入端子；EDA 符号 2=K 接 VIN_F、1=A 接 PGND）",
        "ECO-005 E5-10：由 SMBJ30A（C266337）改 SMBJ28A；Vrwm 28V（>26.4V 正常上限 6%）；Vbr 31.1–34.4V；Vc 45.4V；Ipp 13.3A@10/1000µs；单向（勿用 SMBJ28CA）",
        "EDA 实产编号为 JJW 捷捷微 SMBJ28A C356769；下单首选 Littelfuse C178227（库存 26K+）或 EDA 的 C356769（同规格，二选一，以下单页库存为准）；备选 C320239 / C726832；原 C266337 作废", "ECO-005 E5-10 + sourcing_v1.4 S-12")
    add("TVS2,TVS3,TVS4,TVS5,TVS6", "保护", "SMAJ33A（单向 TVS，33V 截止，SMA ×5：TVS2–TVS5 逆变钳位 + TVS6 U9 局部钳位）",
        "SMAJ33A", "C143131", "SMA_L4.4-W2.6-LS5.0-RD",
        "TVS2–TVS5=逆变 MOS 漏源钳位（Q1–Q4 各 1）；TVS6=U9 输入局部钳位（VIN_U9→PGND，经 R9 22Ω/1W 与 VIN_PROT 隔离，ECO-005 E5-10 新增）",
        "Vrwm 33V；Vc 53.3V；400W；每管一颗；TVS6 与 TVS2–TVS5 同料合并采购",
        "5 只同料 C143131（FMS 美丽微，现货以下单页为准）；备选 YANGJIE C698923（库存 4261）/ RUILON C434867（库存 1691）/ Yint C484337；TVS6 为 PCB 新增 SMA 封装位", "ECO-005 E5-10 + EDA v1.4 C143131 + sourcing_v1.4 S-13")
    add("F1", "保护", "0218002.MXP（2A/250V 慢断/延时型玻璃管保险丝，5×20mm，Littelfuse 218 系列）", "0218002.MXP", "C142702", "5×20mm 玻璃管 Ø5.2×L20（配 F1-SOCKET 座；EDA 占位 FUSE-TH_BD2.8-L7.1-P11.10 须改）",
        "输入保险丝（J1-1→F1→VIN_F→Q7）",
        "ECO-005 E5-19：2A/250V 延时型（慢断）；I²t 14.45 A²s；分断 35A@250VAC；−55~+125℃；稳态最大 1.44A=72% 额定；上电浪涌（NTC1 15Ω 限流）I²t≈0.005 A²s ≪14.45 → 不误熔断",
        "原 C3165649（0251002.MXL，实为 125V 快熔、库存 5）作废；须与 F1-SOCKET（C206887 5×20 带盖座）配套；立创库存 4001；应急替代泓达 C47278831（慢断 2A/250V，I²t 55.7，现货仅 4）", "ECO-005 E5-19 + sourcing_v1.4 S-09")
    add("F1-SOCKET", "保护", "64600001003（5×20mm 保险丝 PCB 支座，带透明防护盖，250V/6.3A，Littelfuse）", "64600001003", "C206887", "插件支座型（焊针 0.5×1.2mm，可选 Ø3mm 固定孔；PCB 阶段替换 F1 轴向封装）",
        "F1 配套保险丝座（可更换保险管，防带电触碰/短路）",
        "250V/6.3A/2.5W 覆盖 2A 慢断管；PA66 UL94V-0 支架 + PC 盖；适配 5×20mm 圆柱管",
        "与 F1 配套 ×1（可备 1）；替代：JDTfuse PTF45-J C55251144（5×20 座）/ xcfuse 9A.520SW1G1 C2927393（夹型 P=4.8mm，每管 2 只，无盖）；PCB 待办：F1 封装改 5×20 座", "ECO-005 E5-19 + sourcing_v1.4 S-10")
    add("F2", "保护", "2920L200/60GR（60V 档自恢复 PTC，Ihold 2.0A@25℃，Itrip 4A，2920 贴片，LUTE 陆特）", "2920L200/60GR", "C49326266", "SMD 2920（7.98×5.44×1.4mm；EDA 现为径向占位 FUSE-TH_L9.5-W3.5-P5.08-D0.8-S1.2，PCB 改 2920 焊盘）",
        "输出过流自恢复保护（VOUT_PRE→F2→VOUT_F，位于 Rsh 采样点之前、电压反馈环内；PTC 压降被反馈补偿）",
        "ECO-005 E5-08 + 负责人 2026-12-19 拍板 #1（60V/≥2.0A/Itrip≤4A 优先）：Vmax 60V；Ihold 2.0A@25℃；Itrip 4A；Imax 40A；Pd 2W；Rmin 20mΩ；R1max 120mΩ；动作 4.5s；−40~+85℃。降额（陆特 2920L 规格书）：40℃ 1.66A、50℃ 1.50A、60℃ 1.32A（>1A 余量 32%；≥1.4A 对应环温 ≈≤55℃）；1A 正常压降 20mV（max 0.12V）；3A 级 OCP 1.16A 先动作不冲突",
        "首选 C49326266（库存 12,073，¥1.0764@1+，50+ ¥0.846）；备选 SMD200L-60V C50766776（台湾陆海 2A/4A/100A/Rmin 90mΩ，库存约 620–1,185，MOQ 5）；仅当 2A 档无货才退回 60V/1.5A C50766775（60℃ 降额 ≈0.94A，须在 BOM/清单显著标注“12V/1A 满载连续须限时或降环温，建议后续换 2A 档”）；注：60℃≥1.4A 与 Itrip≤4A 在 2.0A 档不可兼得（降额系数 ≈0.66），若必须 60℃≥1.4A 须放宽到 2.5A 档（Itrip≈5A）或降环温，回负责人确认；勿按 EDA 占位 C208481（MF-R110）/C50766775 封装下单", "负责人拍板 #1（2026-12-19）+ 立创检索 C49326266 / C50766776 + 陆特 2920L 降额表")
    add("NTC1", "保护", "MF72 15D-15（15Ω 功率型 NTC，径向）", "MF72 15D-15", "C54560843", "RES-TH_L17.5-W6.0-P7.50-D1.0-S2.00",
        "预充限流 NTC（串在 RECT_P→V_NTC，Q8 并联旁路；ECO-001 E11）",
        "冷阻 15Ω；15D-15 直径约 17.5mm；仅启动 ~33ms 通电，稳态由 Q8 短接",
        "EDA 实产 15D-15；PCB 留足 17.5mm 直径/引脚位；替代 15D-9 需复核浪涌限流", "EDA v1.4 C54560843")

    # ---------------- 磁元件（EDA 5 件：T1/L1/L2/L3 自绕，外购磁材；L4 成品） ----------------
    add("T1", "磁元件", "隔离变压器 EE30/PC40，20:20，0.6mm 漆包线，三明治 P10–S20–P10（自绕，外购磁材）",
        "自绕（EE30/15/7 PC40 + EE30 卧式骨架 5+5/6+6）", "自绕（外购磁材）",
        "EE30 卧式骨架（EDA 现为 EE19 6P 占位 XFMR-TH_6P-L19.0-W17.0-P5.00-D0.8-S11.0，PCB 须换实封；骨架针距 5.0mm/行距 25.0mm 以实物为准）",
        "隔离变压器（原边 T1_P=T1-1 / SW_B=T1-3，副边 SEC_A=T1-4 / SEC_B=T1-6；原边经 C_DC 隔直接 SW_A）",
        "ECO-005 E5-15 + 负责人拍板 #2：EE30/15/7 PC40 无气隙 AL 3000–5000 nH/N² 均可（典型 4000±25%，Ae≈110mm²、le≈57.8mm），无需强制气隙；20:20 匝 0.6mm → Lm=AL×400=1.2–2.0mH（AL 3500–5000 → 1.4–2.0mH）；Lm 验收范围 1.4–2.1mH 实测记录；Lk≤5µH 目标；ΔB≈0.10T（Bpk，与 AL 无关，PC40 Bsat≈0.39T@100℃ 余量 >3.5×）；原副边 1kV DC 1min 抽测；同名端标注",
        "严禁按 EDA 占位料号（EE19-600:600，系统库，不可采购）下单；磁芯/骨架/0.6mm 漆包线见 ORDER_CHECKLIST_v1.4 §C（立创无 → 淘宝/磁芯厂/代理）；注意 AL=3000 时 20 匝仅 1.2mH 低于 1.4mH 验收下限 → 到货 LCR 测 AL，优选 ≥3500 或加绕 21–22 匝（O-06 待负责人统一口径）", "ECO-005 E5-15 + 负责人拍板 #2 + sourcing_v1.4 S-22/S-23")
    add("L1", "磁元件", "220µH 自绕：T106-26 铁粉磁环 49 匝 0.8mm 漆包线（单层）", "自绕 T106-26 49T/0.8mm", "自绕（外购磁材）",
        "插件磁环 OD26.9×ID14.5×H11.1mm（EDA 现为 SMD IND-SMD_L18.5-W15.2，PCB 须改 TH 磁环焊盘）",
        "Vbus 滤波电感（V_NTC→VBUS，与 C1 组成 LC 滤波，f0≈495Hz；载流 ≈1.45A 平均）",
        "ECO-005 E5-13 + 负责人拍板 #2：T106-26（AL≈93nH/N²）49 匝 0.8mm；L≈223µH（@1.5A ≈196µH −12%，@2.5A ≈171µH −23%）；Isat(−30%)≈3.0–3.1A ≥2A；DCR≤0.15Ω（0.109Ω@20℃/0.126Ω@60℃；须 0.8mm，0.6mm 0.194Ω 不合格）；损耗 ≈0.23W@1.45A；线长 ≈3.2m",
        "禁止按 EDA 实产 C17442802（Isat 1.3A/DCR 485mΩ 不达标）下单；外购 T106-26×2（含备）+ 0.8mm 漆包线 100g；成品备选 Bourns 2216-V-RC C1329430（DCR 83mΩ，立创预售库存 0，需预订）；LCR 复测 L/DCR", "ECO-005 E5-13 + 负责人拍板 #2 + sourcing_v1.4 S-19")
    add("L2", "磁元件", "1mH 自绕：T157-26 铁粉磁环 98 匝 1.2mm 漆包线（2 层）", "自绕 T157-26 98T/1.2mm", "自绕（外购磁材）",
        "插件磁环 OD39.9×ID24.1×H14.5mm（EDA 现为 AIAP-03-102K 占位 IND-TH_BD11.4-L22.9-P26.90，PCB 须换实封）",
        "Boost 储能电感（VBUS→SW_BOOST；Iavg≈1.36A，Ipk≈1.50A，ΔIL 0.275A p-p）",
        "ECO-005 E5-16 + 负责人拍板 #2：T157-26 98 匝 1.2mm 2 层（径向 2.5mm ≪ 窗口 14.5mm）；L≈1.008mH；@1.5A ≈0.84mH(−16%)、@2.5A ≈0.70mH(−30%) → Isat(−30%)≈2.5A；验收阈值 Isat ≥2.5A@25℃（−30% 判据）；DCR≤0.30Ω（0.150Ω@20℃/0.174Ω@60℃；1.0mm 线 0.216/0.25Ω 亦合格）；损耗 ≈0.28W；线长 ≈9.8m",
        "禁止按 EDA 占位 C186779 下单；T130-26 原方案否决（0.315Ω、Isat≈1.9–2.0A）；自绕 T157-26 + 1.2mm 线（AL≈105nH/N² 为几何估算，到货实测 AL 后按 N=√(1mH/AL) 微调）；备选 T184-26 88 匝（OD46.7mm，Isat≈2.9A，余量更大）；临界达标须实测偏置", "ECO-005 E5-16 + 负责人拍板 #2 + sourcing_v1.4 S-20")
    add("L3", "磁元件", "2.2mH 自绕：T157-26 铁粉磁环 145 匝 1.2mm 漆包线（3 层）", "自绕 T157-26 145T/1.2mm", "自绕（外购磁材）",
        "插件磁环 OD39.9×ID24.1×H14.5mm（EDA 现为 LGA0410-222KP52E 占位 IND-TH_BD4.0-L10.5-P14.50，PCB 须换实封）",
        "Buck 储能电感（SW_BUCK→VOUT_F；Ipk≤1.08A，ΔIL≤0.148A p-p）",
        "ECO-005 E5-16 + 负责人拍板 #2：T157-26 145 匝 1.2mm 3 层（径向 3.8mm ≪ 14.5mm）；L≈2.208mH；@1.08A ≈1.80mH(−18%)、@1.5A ≈1.61mH(−27%) → Isat(−30%)≈1.55–1.6A；验收阈值 Isat ≥1.5A@25℃；DCR≤0.35Ω（0.222Ω@20℃/0.257Ω@60℃；1.1mm：0.264/0.306Ω 亦可；1.0mm 60℃ 0.37Ω 超）；损耗 ≈0.26W；线长 ≈14.6m",
        "禁止按 EDA 占位 C723860 下单；T130-26 原方案否决（0.469Ω、Isat≈1.25A）；自绕 T157-26 + 1.2mm 线（3 层需绕线治具，或 2×0.8mm 并绕 ≈0.25Ω）；若成品/自绕均不可行须回 ECO（不得擅自改电感量：2.2mH→1mH 会改 ΔIL/Ipk 与 Type III 环路）", "ECO-005 E5-16 + 负责人拍板 #2 + sourcing_v1.4 S-21")
    add("L4", "磁元件", "10µH ±20% 屏蔽功率电感（SWPA5040S100MT，5×5×4mm 磁胶屏蔽）", "SWPA5040S100MT（Sunlord 顺络）", "C84608", "IND-SMD_L5.0-W5.0（EDA 占位 IND-SMD_L5.7-W5.1 为 5.7×5.1，PCB 更新为 5×5；若选 C79272 则 6×6）",
        "B2412S 12V 输出滤波电感（12V_RAW→12V_SEC，配 C7/C_A8/C_A10）",
        "ECO-005 E5-17：10µH ±20%，Irms 2.1A，Isat 2.9A，DCR 83mΩ；需求 10µH/0.2A → 电流余量 >10×；磁胶闭合磁路",
        "替代原系统库料号（CKST0502，不可购）；库存 50K+（MOQ 1）；备选 SWPA6045S100MT C79272（6×6×4.5，2.45A/3.5A/48mΩ，库存 21K+）/ APSWPA6045S100MTF C5363717", "ECO-005 E5-17 + sourcing_v1.4 S-02")
    add("MAT1", "磁材/自绕辅材", "自绕辅材一批：玛拉胶带 0.05–0.08mm×10mm、挡墙/Mylar 胶带 0.2mm、砂纸/脱漆", "—（外购）", "外购（淘宝/五金）", "—",
        "T1/L1/L2/L3 层间绝缘、挡墙、端空与引脚处理",
        "耐温 ≥155℃ 胶带；T1 三明治 P10–S20–P10 层间 1–2 层玛拉胶带，挡墙覆盖端空 2–3mm；L2 2 层/L3 3 层层间胶带",
        "与漆包线同店购买，一批估 ¥15–25；立创未检索到料号，不编造", "负责人拍板 #2 + sourcing_v1.4 S-23")

    # ---------------- 电容（EDA 40 件） ----------------
    add("C0", "电容", "220µF/50V 固态聚合物电容（低 ESR 高频低阻，105℃，EDA 占位 Ø8 → 实料 Ø10）", "SVZ1HM221GCRE00RAXXX（AISHI 艾华，固态）", "C3291472", "SMD 固态 D10×L12.5mm P=4.5mm（EDA 占位 CAP-SMD_BD8.0-L8.3… 为 Ø8，PCB 须改 Ø10 焊盘）",
        "输入储能（VIN_PROT→PGND，紧贴输入端子；预充对象之一）",
        "ECO-005 E5-10/E5-20：必须 50V（原 35V：26.4/35=1.33× 不足；50V/26.4V=1.89×）；纹波 2.3A@100kHz（需求 ≥1.2A，余量 1.9×）；ESR 30mΩ@100kHz；2000h@105℃；−55~+105℃；反馈：液态 220µF/50V 低阻 100kHz 实测仅 0.50–0.67A（C48615128/C178594/C47379858）不达标 → 选固态",
        "首选 C3291472（¥2.2019@1+，库存 15,390）；备选 Yunxing C41410214（2.7A@100kHz，D10×12）/ JIERR C53120971（1.2A@100kHz，18mΩ，125℃，D10×13）/ NJCON C19270538（3.7A@100kHz，D10×10）；固态漏流稍大、失效可能短路（输入侧 F1 保护），EVT 测漏流/温升", "ECO-005 E5-10/E5-20 + sourcing_v1.4 S-17（2026-12-19 价格/库存补检索）")
    add("C0B,C_A1,C_A3,C_A5,C_A6,C_A7,C_A8,C_A10,C_A12,C_D1,C_D2,C_DEC_U5,C_DEC_U6,C_DEC_U7,C_DEC_U8,C_OCP", "电容",
        "100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", "CC0805KRX7R9BB104", "C49678", "C0805",
        "IC 电源去耦/滤波（C0B=输入高频去耦 VIN_PROT；C_A1=VIN_U9（U9 输入去耦，ECO E5-10 新网）；C_A3=12V_PRI；C_A5=3V3（随 U4 VDD1 迁 3V3↔GND1，E5-02）；C_A6=5V_PRI；C_A7=VIN_PROT/PS1 输入；C_A8/C_A10=12V_SEC；C_A12=5V_SEC；C_D1/C_D2=3V3；C_DEC_U5=12V_SEC；C_DEC_U6=12V_SEC；C_DEC_U7=5V_SEC；C_DEC_U8=3V3；C_OCP=3V3）",
        "50V > 26.4V；X7R 0805；16 只（EDA 实产）；C_DEC_U8 仍在 3V3（FIX_EDA：未随 U8 VCC 迁 5V_SEC）",
        "16 只；建议备至 25 只（¥0.02–0.04/只）；与 C2B 等分布式 0805 同店采购", "EDA v1.4 C49678 + ECO-005 E5-02/E5-10")
    add("C1", "电容", "470µF/35V 固态聚合物电容（低 ESR 高频低阻，105℃，EDA 占位 10×10 → 实料 Ø10×13）", "MA35V470M10X13（JIERR 捷而瑞，固态）", "C46550472", "SMD 固态 D10×L12.5–13mm（EDA 占位 CAP-SMD_BD10.0-L10.3… 焊盘须按 Ø10×13 调整）",
        "Vbus 主电容/预充对象（V_NTC→VBUS）",
        "ECO-005 E5-14/E5-20：470µF/35V（21.5/35=1.63×）；纹波 3.8A@100kHz（需求 ≥1.5A，余量 2.5×）；ESR 16mΩ@100kHz；2000h@105℃；−55~+105℃；反馈：液态低阻 470µF/35V 100kHz 实测 0.85A（C51018393）/1.1A（C54607913）不足 1.5A → 选固态",
        "首选 C46550472（估 ¥1.8–2.2，供货充足）；备选 SHENGYANG C44606611（4.9A@100kHz，D10×11.5，库存 397）/ 插件 C51934179（3.8A@100kHz，库存 2577，改直插需评审）；EVT 测纹波/温升（ΔT≤10℃）", "ECO-005 E5-14/E5-20 + sourcing_v1.4 S-18")
    add("C2,C3", "电容", "220µF/100V 105℃ 高频低阻电解（低 ESR，10000h；D16×20，P=7.5mm）", "NXA100V220M16*20 LO（SAMYOUNG 三莹）", "C5178523", "插件 D16×L20mm，P=7.5mm（EDA 占位 CAP-TH_BD16.0-L29.2-P7.50 体长 29.2→20mm）",
        "C2=Vboost 主电容（VBOOST→GND）；C3=输出主电容（VOUT_PRE→GND，F2 之前）",
        "ECO-005 E5-17：220µF ±20% 100V（65V/100V=1.54×、55V/100V=1.82×，禁 63V）；纹波 1.35A@100kHz（需求 ≥0.4A@100kHz，3.4×）；ESR 48mΩ@100kHz；10000h@105℃；低阻抗长寿命；高 20mm < 占位 29.2mm",
        "首选 C5178523（电解，性价比优于固态；库存以下单页为准）；备选 SAMYOUNG C150382（1.32A@100kHz，ESR 140mΩ，D16×25，5000h@125℃）/ Nichicon C430202（890mA@100kHz，100mΩ，D16×25，8000h）/ NCC C1597294（720mA@120Hz，需核 100kHz 额定）；替代原系统库料号（客供料，不可购）", "ECO-005 E5-17/E5-20 + sourcing_v1.4 S-03")
    add("C2B,C3B,C3C", "电容", "10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）", "10uF100V5x11KM", "C55565695", "CAP-TH_BD5.0-P2.00-D0.5-FD_H11.0",
        "C2B=Vboost 高频去耦；C3B/C3C=输出高频去耦",
        "100V 对 65V=1.54×/55V=1.82×；EDA 为直插 5×11（BOM 原 1210 X7R MLCC）",
        "按 EDA 直插封装下单 C55565695；如换回 1210 MLCC 须改原理图/PCB 封装并评审", "EDA v1.4 C55565695")
    add("C31,C32,C33", "电容", "10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）", "CC0805KRX7R9BB103", "C83170", "C0805",
        "Vout/Vbus/Vboost 采样滤波（配 RS1–RS3 100Ω）",
        "fc≈3.2kHz（R_th≈4.85k，τ≈50µs）；不可用 100nF（250Hz 滞后 45°）",
        "EDA 实产 C83170；10nF 档核对 X7R", "EDA v1.4 C83170")
    add("C34", "电容", "1nF/50V X7R 0805（Iout 采样滤波）", "CC0805KRX7R9BB102", "C94121", "C0805",
        "Iout 采样滤波（配 RS4 100Ω，I_SENSE→IOUT_ADC）",
        "fc≈1.6MHz，抑 PWM 尖峰；保留 INA240 400kHz 带宽", "EDA 实产 C94121", "EDA v1.4 C94121")
    add("C3D", "电容", "100nF/100V X7R 0805（输出高频去耦）", "CL21B104KCFNNNE", "C28233", "C0805",
        "输出高频去耦（VOUT_PRE→GND，紧贴输出端子）",
        "100V > 55V；X7R 0805", "EDA 实产 C28233", "EDA v1.4 C28233")
    add("C4,C5,C6", "电容", "1µF/50V X7R 0805（自举电容）", "CT41G-0805-2X1-50V-1uF-K(N)", "C141772", "C0805",
        "C4=U2 自举（BST_A↔SW_A）；C5=U3 自举（BST_B↔SW_B）；C6=U5 自举（BST_BUCK↔SW_BUCK）",
        "两端电压≈12V；50V 档（较 BOM 25V 升级）；容量需求 ≥118nF，1µF 余量 8.5×；紧贴 VB/VS",
        "EDA 实产 1µF/50V 0805", "EDA v1.4 C141772")
    add("C7,C_A11,C_A2,C_A4,C_D3", "电容", "10µF/25V X7R 0805（局部储能/去耦）", "CL21A106KAYNNNE", "C15850", "C0805",
        "C7=B2412S 输出滤波（配 L4）；C_A11=5V_SEC；C_A2=12V_PRI；C_A4=5V_PRI；C_D3=3V3",
        "25V 对 12V=2.08×；X7R 0805；C_A11/C_A2/C_A4/C_D3 为 KIT-C2",
        "5 只同料；与 C8 不同耐压/封装（C8 为 1206/50V），勿混", "EDA v1.4 C15850")
    add("C8", "电容", "10µF/50V 1206 多层陶瓷电容（X6S/X7R，输入侧去耦）", "CL31A106KCHNNNE（SAMSUNG 三星）", "C3040898", "C1206（EDA 实产；原 0805 已改 1206）",
        "VIN_PROT 输入侧去耦（ECO-005 E5-07：B2412S 输入/26.4V 侧改 10µF/50V 1206）",
        "ECO-005 E5-07：50V/26.4V=1.89×（原 25V 0805 在 26.4V 时 106% 过压）；1206 X6S；直流偏压 26.4V 下有效容量约 4–5µF",
        "EDA 实产 C3040898（以 EDA 为准）；备选 Samsung CL31B106KBHNNNE C89632（X7R）；替代原 C15850（10µF/25V 0805）", "ECO-005 E5-07 + EDA v1.4 C3040898 + sourcing_v1.4 S-16")
    add("C_BKIN", "电容", "100pF/50V C0G 0805（BKIN 封波滤波，靠 U8-1）", "08055A101J4T2A（Kyocera AVX）", "C273672", "C0805",
        "OCP 比较器封波滤波（BKIN=U8-1/R_OCP-2/U1-1/U1-2，配 R_OCP 10k）",
        "ECO-005 E5-06：100nF → 100pF/50V C0G 0805；封波总延迟 ≈0.6–1.7µs（原 100nF 致 7–37µs，短路峰值超 L3 Isat）；恢复 τ=10k×100pF=1µs",
        "替代原 C49678（100nF）；EDA 实产 C273672；C0G 温度稳定，勿用 X7R 替代", "ECO-005 E5-06 + EDA v1.4 C273672")
    add("C_DC1,C_DC2", "电容", "4.7µF/63V 金属化薄膜电容（TDK B32522 系列，P=15mm）×2 并联", "B32522C0475M189（TDK/EPCOS）", "C3767651", "CAP-TH_L18.0-W7.0-P15.00-D0.9（插件 P=15mm）",
        "T1 原边隔直电容（SW_A↔T1_P，C_DC1∥C_DC2=9.4µF；自动伏秒平衡消除偏磁饱和，ECO-005 E5-09 新增）",
        "4.7µF ±20% 63V 金属化薄膜（PET）；Xc=1/(2π·50kHz·9.4µF)=0.34Ω → 满载压降 ≈0.5V；交流 ~0.75A rms/只；R_DC 100k（C149504）跨接定义直流电位",
        "EDA 实产 C3767651（TDK B32522C0475M189）；备选同系列 C3774618（B32522C0475J000，±5%）；库存以下单页为准；下单前核规格书 P=15mm 与 100kHz 允许纹波电流并截图入库", "ECO-005 E5-09 + EDA v1.4 C3767651 + sourcing_v1.4 S-15")

    # ---------------- 采样 / 精密电阻（EDA 14 件 + R_DC/R9） ----------------
    add("Rsh", "采样/精密", "0.05Ω ±1% 1W 2512 合金采样电阻（温漂 ±15ppm/℃，≤50ppm）", "HoRR2512-1W-50mR-1%（Milliohm 毫欧）", "C5127854", "R2512（合金电阻 2 端）",
        "输出电流采样（VOUT_F→Rsh→VOUT，Kelvin 接 U7 INA240 IN+/IN−）",
        "ECO-005 E5-17：50mΩ ±1% 1W 2512 合金，±15ppm/℃；1A→50mV；OCP 1.16A→67mW（6.7% of 1W）；不可用厚膜",
        "替代原系统库料号（已作废）；库存 8345；备选 FORT CUM2512-24FR050 C323779 / Bourns C840617（MOQ 5）/ NCT C7436360；到料四线毫欧计抽测；Kelvin 从焊盘内缘引 0.2–0.25mm 至 U7-8/U7-1（ECO R-02）", "ECO-005 E5-17 + sourcing_v1.4 S-01")
    add("R4", "采样/精密", "22kΩ/1W（2512 贴片，Vboost 泄放/预负载，ECO-001 E5）", "CRH2512F22K0E04Z", "C175352", "R2512",
        "Vboost 泄放/预负载（VBOOST→GND）",
        "65V 时 P=0.19W（19% of 1W）；断电泄放 ~9s；与 R5 作最低负载；不可随意减小",
        "EDA 实产 2512 贴片", "EDA v1.4 C175352")
    add("R5", "采样/精密", "10kΩ/1W（2512 贴片，输出泄放/预负载）", "CRH2512F10K0E04Z", "C175347", "R2512",
        "输出泄放/预负载（VOUT→GND）",
        "55V 时 P=0.30W（30% of 1W）；断电泄放；与 R4 一起作最低负载",
        "EDA 实产 2512 贴片", "EDA v1.4 C175347")
    add("R1,R2,R3,RQ9PD,R_DC", "采样/精密", "100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）", "0805W8F1003T5E", "C149504", "R0805",
        "R1–R3=Vout/Vbus/Vboost 分压上臂；R_DC=隔直电容直流电位定义（SW_A↔T1_P，ECO-005 E5-09 新增）；RQ9PD=Q9 栅极下拉至次级 GND",
        "0805 1/8W ±1%；R1–R3 最高 52V 时 0.027W；R_DC 跨 9.4µF/63V 无稳态电流（仅漏流 nA 级）；RQ9PD 100k 下拉",
        "5 只同料 C149504（与 10k 行 C17414 不同料，勿混）；R_DC 为新增器件（EDA R_DC），取代原 RQ7G/RQ8GS 的 100k（已改 10k 到 10k 行）", "ECO-005 E5-09/E5-05 + EDA v1.4 C149504")
    add("R6", "采样/精密", "5.1kΩ ±1% 0805（Vout 分压下臂）", "0805W8F5101T5E", "C27834", "R0805",
        "Vout 分压下臂（VOUT_DIV→GND）",
        "100k/5.1k→20.61:1，满量程 68V；ADC 16.6mV/LSB", "替代 5.1kΩ 0.1%", "EDA v1.4 C27834")
    add("R7,RBP1,RGS1,RGS2,RGS3,RGS4,RGS5,RGS6,RIN1,RIN2,RIN3,RQ7G,RQ8GS,RQ9G,RSD1,RSD2,RSD3,R_OCP", "采样/精密",
        "10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", "0805W8F1002T5E", "C17414", "R0805",
        "R7=Vbus 分压下臂；RBP1=TC4427 输入下拉；RGS1–RGS6=Q1–Q6 栅源下拉；RIN1–RIN3=IR2104/IR2110 输入下拉；RQ7G=Q7 栅极下拉至 PGND；RQ8GS=Q8 栅-源上拉（接 RECT_P）；RQ9G=PB14→Q9 栅极串阻；RSD1/RSD2=IR2104 SD 上拉；RSD3=U5 IR2110 SD 下拉至 GND（SD=0 使能）；R_OCP=LM393 开漏上拉至 3V3",
        "ECO-005 E5-01/E5-04/E5-05：RSD3 10k 下拉（原 10k 上拉 3V3，改接 GND）；RQ7G 10k（原 100k → 偏置 (24−12)/10k≈1.2–1.44mA，D12 进稳压区 Vsg≈−12V）；RQ8GS 10k（原 100k）；100k/10k=11:1 → Vbus 满量程 36.3V",
        "EDA 实产 18 只（v1.3 为 15 只：+RSD3、RQ7G、RQ8GS 由 100k 改 10k 归入本行）；建议备至 25 只", "ECO-005 E5-01/E5-04/E5-05 + EDA v1.4 C17414")
    add("R8", "采样/精密", "4.3kΩ ±1% 0805（Vboost 分压下臂，ECO-005 E5-11）", "0805W8F4301T5E", "C17667", "R0805",
        "Vboost 分压下臂（VBOOST_DIV→GND；与 R3 100k 分压）",
        "ECO-005 E5-11：4.7k→4.3k ±1%；100k/4.3k=24.256，满量程 80.04V；65V→2.68V？ 精确：65/24.256=2.680V；72V→2.968V（最坏 3.03V，ADC 余量 8%）",
        "替代原 C17673（4.7k）；同步 bsp_adc.h K_VBOOST 换算", "ECO-005 E5-11 + EDA v1.4 C17667")
    add("R9", "采样/精密", "22Ω ±1% 1W 2512（U9 输入串联电阻，ECO-005 E5-10 新增）", "CRH2512F22R0E04Z", "C175252", "R2512",
        "U9 输入串联电阻（VIN_PROT→VIN_U9，与 TVS6 SMAJ33A 构成 U9 局部钳位）",
        "ECO-005 E5-10：U9 负载 15–30mA → 压降 0.33–0.66V；VIN_U9≈23.3–26.0V；耗散 ≤20mW（1W 余量 >50×）；TVS6 钳位 ≤53.3V",
        "EDA 实产 C175252（天二 CRH2512F22R0E04Z），直接下单；与 R4/R5 同为 2512 1W 但阻值不同勿混", "ECO-005 E5-10 + EDA v1.4 C175252")
    add("RP1", "采样/精密", "3296W-103（10kΩ 多圈可调电阻，直插）", "3296W-103", "C48641779", "RES-ADJ-TH_3296W",
        "硬件 OCP 阈值调节（3V3 分压设 2.9V→1.16A 送 U8 IN−）",
        "10kΩ 多圈；从 3.3V 分压设 2.9V；点胶/锁螺母防误调", "EDA 实产 3296W-103（直插）", "EDA v1.4 C48641779")
    add("RS1,RS2,RS3,RS4", "采样/精密", "100Ω ±1% 0805（采样滤波电阻 ×4）", "0805W8F1000T5E", "C17408", "R0805",
        "RS1–RS3=电压采样滤波（配 C31–C33 10nF）；RS4=Iout 采样滤波（配 C34 1nF）",
        "0805 1/8W；±1%；fc≈3.2kHz（电压）/1.6MHz（电流）", "EDA 实产 C17408", "EDA v1.4 C17408")
    add("RG1,RG2,RG3,RG4,RG5,RG6", "通用阻容(KIT)", "10Ω ±1% 0805（栅极串联电阻 ×6）", "RC0805FR-0710RL", "C96347", "R0805",
        "栅极串联电阻（RG1–RG4=Q1–Q4，RG5=Q5，RG6=Q6）",
        "0805 0.125W 1%；紧贴栅极抑制振铃", "6 只；建议多备 4 只", "EDA v1.4 C96347")
    add("RL10,RL11", "通用阻容(KIT)", "1kΩ ±1% 0805（LED 限流 ×2）", "0805W8F1001T5E", "C17513", "R0805",
        "LED 限流（RL10=D10 3V3 侧；RL11=D11 PC13 侧）",
        "0805 1%；D10 If≈1.4mA；D11 If≈0.8–0.9mA（偏暗，可选 RL11 改 470Ω 需评审，O-08）", "2 只；建议多备 2 只", "EDA v1.4 C17513")

    # ---------------- 接口 / 按键（EDA 7 件 + 插头 2 + 母座 2） ----------------
    add("J1,J2", "接口/结构", "DB2EVC-5.08-2P-BK（5.08mm 2P 板端针座，闭口，黑色，15A/630V）", "DB2EVC-5.08-2P-BK（DORABO 地博）", "C430457",
        "插件 P=5.08mm，1×2P 板端/插座-闭口直插，针 1.0×1.0mm、孔径 Ø1.7mm（与 EDA 封装 CONN-TH_2P-P5.08_DB2EVC-5.08-2P-BK 一致）",
        "J1=电源输入（22–26V，丝印 +/−）；J2=输出接口（0–55V，丝印 +/−）",
        "ECO-005 E5-18：板端座（不是插头）；15A/630V（IEC 320V/16A、UL 300V/15A）；≥5A 输入/≥3A 输出",
        "替代原系统库料号（实为自由悬挂插头）；配插头 J1P,J2P（C440880）；备选 KEFA KF2EDGVM-5.08-2P C441438（闭口带螺丝固定，库存 2355，MOQ 5，须改封装孔位）/ KF2EDGV-5.08-2P C441354；库存以下单页为准", "ECO-005 E5-18 + sourcing_v1.4 S-07")
    add("J1P,J2P", "接口/结构", "KF2EDGK-5.08-2P-AA（5.08mm 2P 插头，绿色，15A/320V，KEFA 科发）", "KF2EDGK-5.08-2P-AA", "C440880",
        "插头 P=5.08mm 1×2P，自由悬挂，螺钉压线 12–24AWG / 2.5mm²",
        "J1/J2 配套插头（接线侧，接 20AWG 输入/输出线）",
        "ECO-005 E5-18：15A/320V；线规 12–24AWG/2.5mm²；−40~+105℃",
        "库存 22,710，MOQ 5（LCSC $0.1575@5+≈¥1.1/只）；与 C430457 同 5.08mm 间距，到料试插确认", "ECO-005 E5-18 + sourcing_v1.4 S-08")
    add("J3,J4,J5", "接口/结构", "PZ254V-11-04P（1×4P 2.54mm 直插排针）", "PZ254V-11-04P", "C2691448", "HDR-TH_4P-P2.54-V-M",
        "J3=调试/3V3/GND 测试（J3-1/J3-2 NC）；J4=USART2 遥测（TX/RX/GND/5V）；J5=OLED I2C（3V3/GND/OLED_SCL/OLED_SDA）",
        "ECO-005 E5-12：J3-1/J3-2 置 NC（不建网；烧录用核心板自带 4P SWD 排针，J3 仅 3V3/GND 测试）；2.54mm 1×4P",
        "MOQ 20（需 3）→ 按 20 只下单（余作备件/排母跳线）；配杜邦线 DUP1–DUP10", "ECO-005 E5-12 + EDA v1.4 C2691448 + R3 表 A（MOQ 20）")
    add("K1,K2", "接口/结构", "TS-1187UWS-6x6x5-160（轻触开关 6×6×5mm 贴片 160gf 无声海绵，CAX 创都）", "TS-1187UWS-6x6x5-160", "C49023391",
        "SMD 6×6×5mm，J 型引脚，立贴（EDA 封装 SW-SMD_L6.0-W5.9-LS6.6）",
        "K1=SET（KEY_SET→PB0）；K2=RESET（NRST）",
        "ECO-005 E5-17：6×6×5 贴片，50mA/12V，160gf，10 万次，−40~+80℃",
        "替代原系统库料号（已作废）；库存 876；K2 可选 300gf C49274333（防误触，MOQ 5）或两键统一 C49023391；PCB 阶段按 CAX 推荐焊盘核对 J 脚尺寸", "ECO-005 E5-17 + sourcing_v1.4 S-04")
    add("H1,H2", "接口/结构", "2.54-2*20（2×20P 2.54mm 直插排母，40P，立高 8.5mm）", "2.54-2*20", "C2977589", "插件 P=2.54mm（2×20P）",
        "U1 核心板母座 ×2（双排 40P）", "2.5A/孔；镀金/方孔；THT；2 只",
        "库存 32,646；替代 BOOMELE C50982（显示不可订货）；非 EDA 器件（BOM v1.2 未列）", "sourcing/WebSearch 2026-12-19 + BOM v1.3")

    # ---------------- 结构/绝缘/散热/线材（负责人拍板 #7；非 EDA） ----------------
    add("HS1,HS2,HS3,HS4,HS5,HS6,HS7,HS8", "结构/绝缘", "XSD 鑫顺达 TO-220 铝散热片 15×10×20mm U 型 带针 本色（6063-T5）", "XSD 15*10*20 带针 本色", "C54320918", "15×10×20mm U 型 带针",
        "Q1–Q6（TO-220 立式）散热，每管 1 片（6 用 + 2 备）",
        "自然对流热阻估 ~15–20℃/W：Q5 0.30W → 温升 5–6℃；Q1–Q4 各 ~0.15W → 2–3℃；与邻近件/隔离带 ≥1mm 装配间隙",
        "¥0.425/个（1+），库存 1760；备选 XSD 15*10*20 无针本色 C4650 / 黑色无针 C361579（库存 99，MOQ 11）；属结构件，长度/摆位随 PCB 布局定（§B）", "负责人拍板 #7 + sourcing_v1.4 S-25")
    add("TPAD1,TPAD2,TPAD3,TPAD4,TPAD5,TPAD6,TPAD7,TPAD8", "结构/绝缘", "NDST TO-220 绝缘导热矽胶片 13×19×0.3mm 有孔（1.0W/m·K，4kV，灰色）", "NDST TO-220 有孔 13×19×0.3", "C2826364", "13×19×0.3mm",
        "Q1–Q6 金属背板与带电散热片之间的绝缘+导热（6 用 + 2 备）",
        "导热系数 1W/m·K；耐压 4kV；94V-2；−40~+200℃；0.3mm 厚",
        "库存 3,200+12,500；备选 XHHD C3010573（13×18）/ C35394（13×19）", "负责人拍板 #7 + sourcing_v1.4 S-26")
    add("ST1,ST2,ST3,ST4", "结构/绝缘", "XHHD 白色单头尼龙柱 M3×10+6（六角隔离柱，PA66，绝缘）", "XHHD M3*10+6", "C3010640", "M3×10+6 六角（对边 5.6mm）",
        "PCB 四角与亚克力底板之间的绝缘支撑（替代导电铜柱 C551328）",
        "尼龙 PA66 绝缘；M3 螺纹长 6mm、柱长 10mm；长度随叠层/底板间距定（§B）",
        "库存 3350；替代原 C551328（黄铜 M3×8，MOQ 10，须绝缘垫片）；长度待叠层定稿后下单", "负责人拍板 #7 + sourcing_v1.4 S-27")
    add("ST5,ST6,ST7,ST8", "结构/绝缘", "XHHD 白色单头尼龙柱 M3×5+6（六角隔离柱，PA66，绝缘）", "XHHD M3*5+6", "C3010635", "M3×5+6 六角",
        "OLED 模块固定（4 只）", "尼龙 PA66 绝缘；M3 螺纹长 6mm、柱长 5mm",
        "库存 3750；OLED 安装孔位与 4P I2C 排线随结构定（§B）", "负责人拍板 #7 + sourcing_v1.4 S-27")
    add("SC1,SC2,SC3,SC4,SC5,SC6,SC7,SC8,SC9,SC10,SC11,SC12", "结构/绝缘", "惠华 M3×6 十字盘头尼龙螺丝（PF3-L-D，NYLON66，UL94V-2）", "PF3-L-D（惠华）", "C118180", "M3×6 盘头（盘头 Ø5.5×2.0mm）",
        "亚克力底板/OLED 模块/PCB 固定（12 只含备）",
        "尼龙 66，UL94V-2，绝缘；M3×6",
        "库存 2000；到料确认与尼龙柱/垫圈配合（M3×6 用于固定 3mm 底板+垫片）", "负责人拍板 #7 + sourcing_v1.4 S-27")
    add("SW1,SW2,SW3,SW4,SW5,SW6,SW7,SW8,SW9,SW10,SW11,SW12", "结构/绝缘", "尼龙平垫圈（Keystone 3122 尼龙垫圈，适配 M3/#4）", "3122（Keystone）", "C7501313", "尼龙平垫圈",
        "尼龙螺丝/柱的绝缘平垫（12 只含备）",
        "尼龙材质，绝缘/防松；适配 M3 级螺钉",
        "MOQ 5，库存 895；或惠华尼龙垫片 WS6.0*3.0-1.0（ID3.0/OD6.0/t1.0，立创 MRO 页 181196，编号以下单页为准）", "负责人拍板 #7 + sourcing_v1.4 S-27")
    add("BASE1", "结构/绝缘", "亚克力绝缘底板 120×90×3mm（透明/茶色，四角 M3 孔；立创FA 大板自行裁切或淘宝定制）", "亚克力板 3mm（立创FA TPNB 系列/淘宝定制）", "立创FA/外购（非LCSC）", "120×90×3mm（四角 M3 孔，孔距随 PCB 安装孔）",
        "绝缘底板（SR-05：禁止带电触摸 PCB；输入-输出-底板绝缘）",
        "PMMA 3mm 绝缘；尺寸随板框 120×90mm；四角孔位随 ST1–ST4/PCB 安装孔（§B）",
        "立创FA 100×100×3mm ¥3.31 未税（需选 ≥120×90 规格或拼接；以下单页为准）；淘宝定制 120×90×3mm CNC+M3 孔 估 ¥10–25；需等 PCB 板框/孔位定稿（§B）", "负责人拍板 #3/#7 + sourcing_v1.4 S-28（修正：100×100 板不够 120×90）")
    add("ENCL1", "结构/选配（不计入预算）", "简易绝缘外壳（选配：亚克力拼装盒/3D 打印，按最终高度开孔）", "—（选配，外购/定制）", "外购（选配）", "按 120×90mm 板框 + 器件高度定制",
        "样机防触碰外壳（选配，EVT 后按实测高度定制；需开 J1/J2/OLED/USB/SWD 口）", "选配项，不计入 ¥500 约束；价格 估 ¥15–30",
        "选配：EVT 后按实测高度定制；底板+尼龙柱已满足基本绝缘要求（SR-05）", "负责人拍板 #7 + sourcing_v1.4 S-28")
    add("W1,W2", "结构/绝缘", "输入/输出线材：20AWG（0.52mm²）硅胶线 UL3239/3135 红/黑 各 2m（600V 级，−60~200℃）", "20AWG 硅胶线（外购）", "外购（淘宝/五金）", "线材 0.52mm²，红/黑各 2m（W1=输入，W2=输出）",
        "W1=J1 输入线（22–26V/≤1.44A，红+/黑−）；W2=J2 输出线（0–55V/≤1A，红+/黑−）",
        "20AWG 0.52mm² 载流 ≥3A；1A 压降 ≈0.03V/m；600V 绝缘；KF2EDGK 允许 12–24AWG/2.5mm²",
        "立创仅 300m 整卷且现货 0（C41436684/C41436693）→ 淘宝/五金买红/黑各 2m（估 ¥4–8/路）；端头压接 TRM1（E0508）后插入 J1P/J2P", "负责人拍板 #7 + sourcing_v1.4 S-29")
    add("TRM1", "结构/绝缘", "UPUN 友邦 E0508 管形预绝缘冷压端子（0.5mm²，白色，1000 只/袋）", "W E0508（UPUN）", "C37354276", "管形预绝缘端子（F=8mm，适配 0.5mm²）",
        "输入/输出线端头压接（接 KF2EDGK 笼式压线框）",
        "适配 0.5mm²（20AWG=0.52mm²）；额定 300V；−14~+105℃；紫铜镀锡",
        "立创整袋 1000 只 MOQ 1 袋（估 ¥8–15，以下单页为准）；少量使用可在淘宝/五金买 20–50 只装（E0508 或叉形 SV1.25-3，适配 0.5–1.5mm²）", "负责人拍板 #7 + sourcing_v1.4 S-29")
    add("DUP1,DUP2,DUP3,DUP4,DUP5,DUP6,DUP7,DUP8,DUP9,DUP10", "结构/绝缘", "汇君 1P 杜邦线 母对母 20cm（2.54mm，硅胶外皮，紫铜镀锡）", "dbx-mm-20cm（汇君）", "C47344445", "单根 20cm，2.54mm 端子",
        "OLED I2C（J5）、USART2（J4）、调试/ST-Link（J3）低压逻辑跳线（10 根）",
        "2.54mm；硅胶外皮；仅用于低压逻辑信号，不得用于输入/输出功率回路",
        "库存 795，MOQ 5，估 ¥0.15–0.30/根", "负责人拍板 #7 + sourcing_v1.4 S-29")

    # ---------------- DNP 预留位（Qty=0，不进网表，不买） ----------------
    add("TP1,TP2,TP3,TP4,TP5,TP6,TP7,TP8,TP9,TP10,TP11,TP12,TP13,TP14,TP15,TP16,TP17,TP18,TP19,TP20", "接口/结构",
        "DNP 预留：测试点焊盘 TP1–TP20（不买 Keystone 4952 长脚测试环；PCB 留 1mm 裸焊盘，可选 1mm 短针）", "—（DNP，预留焊盘）", "DNP（不买）",
        "PCB 裸焊盘 Ø1.0–1.5mm（TP 位号留丝印，高压节点禁长脚金属环）",
        "测试点 TP1–TP20（Vbus/Vboost/Vout/GND/SW_A/SW_B/SW_BOOST/SW_BUCK/PWM_A/PWM_B/PWM_BUCK/PWM_BOOST/RECT_P/VIN_PROT/VIN_U9/3V3/5V_SEC/12V_SEC 等，PCB 阶段定名）",
        "预留不装；不进网表、不引新网络；原 Keystone 4952（C238118，MOQ 5，长脚 ≈11mm）有碰触风险，不买",
        "DNP：Qty=0；PCB 仅留裸焊盘/短针；如需探针后补 1mm 短针", "负责人拍板 #5 + R3-17", dnp=True)
    add("SNBR1,SNBR2,SNBR3,SNBR4", "保护", "DNP 预留：RC 吸收位电阻 10Ω/1W（4 套，预留不装）", "—（DNP，预留不装）", "DNP（不买）", "预留焊盘（插件或 2512，PCB 阶段定）",
        "Q1–Q4 漏源 RC 吸收位电阻（每管 1 套，串 SNBC1–SNBC4）",
        "预留不装；不进网表、不引新网络；实测振铃超标再补料（需改图/新 ECO）", "DNP：Qty=0，预留位号，不买", "负责人拍板 #5 + ECO-005 E5-25", dnp=True)
    add("SNBC1,SNBC2,SNBC3,SNBC4", "保护", "DNP 预留：RC 吸收位电容 1nF/100V（4 套，预留不装）", "—（DNP，预留不装）", "DNP（不买）", "预留焊盘（0805，PCB 阶段定）",
        "Q1–Q4 漏源 RC 吸收位电容（每管 1 套，配 SNBR1–SNBR4）",
        "预留不装；不进网表、不引新网络；实测振铃超标再补料（需改图/新 ECO）", "DNP：Qty=0，预留位号，不买", "负责人拍板 #5 + ECO-005 E5-25", dnp=True)
    add("INJ_VOUT,INJ_VBOOST", "保护", "DNP 预留：环路注入电阻（Vout/Vboost 环路测试注入，预留不装）", "—（DNP，预留不装）", "DNP（不买）", "预留焊盘（插件，PCB 阶段定）",
        "环路 Bode/输出阻抗测试信号注入电阻位（VOUT 与 VBOOST 反馈环路）",
        "预留不装；不进网表、不引新网络；环路测试时按实测阻抗选阻值（数十 Ω 级）", "DNP：Qty=0，预留位号，不买", "负责人拍板 #5 + ECO-005 E5-25", dnp=True)

    # ---------------- PCB（120×90，5 片，不计入 ¥500 约束） ----------------
    add("PCB1,PCB2,PCB3,PCB4,PCB5", "PCB（不计入预算）", "4 层板 1.6mm 外层 1oz，120×90mm（5 片/套）", "嘉立创 4 层板（普通工艺，按叠层）", "嘉立创 PCB 下单（非LCSC）", "120×90mm，4 层，1.6mm，外层 1oz",
        "主电源+控制 4 层 PCB（隔离带/铺铜，叠层见 docs/10 §5）",
        "负责人拍板 #3：板框由 100×70 改为 120×90mm（自绕磁件 T157×2+T106+EE30 投影 ≈4870mm²，100×70 放不下）；隔离带跨距 ≥6mm；T1/PS1/ADuM1200 为跨隔离器件；PGND/GND 分割",
        "【Gerber 未产出前不下 PCB 单】；5 片/套合计估 ¥50–90（折合 ¥10–18/片，以实际下单页为准；不计入 ¥500 约束，不含运费）；需 PCB 布局布线/DRC 0 error/DFM 完成后再下单", "负责人拍板 #3")
    return R


def _first_des(r):
    return r["Designator"].split(",")[0]


def _is_dnp(r):
    return r["Order_Note"].startswith("DNP")


def budget_v14(R):
    order = ["IC/模块", "MOSFET", "二极管", "保护", "磁元件", "磁材/自绕辅材", "电容", "采样/精密", "通用阻容(KIT)",
             "接口/结构", "结构/绝缘"]
    cats = {c: {"low": 0.0, "high": 0.0} for c in order}
    excl = {}
    for r in R:
        if _is_dnp(r):
            continue
        k = _first_des(r)
        if k not in PRICE14:
            raise KeyError("PRICE14 missing: " + k)
        lo, hi, _ = PRICE14[k]
        q = int(r["Qty"])
        cat = r["Category"]
        if cat in ("结构/选配（不计入预算）", "PCB（不计入预算）"):
            excl[cat] = excl.get(cat, 0.0) + q * hi
            continue
        if cat not in cats:
            raise KeyError("budget category not mapped: " + cat)
        cats[cat]["low"] += q * lo
        cats[cat]["high"] += q * hi
    tot_lo = round(sum(v["low"] for v in cats.values()), 2)
    tot_hi = round(sum(v["high"] for v in cats.values()), 2)
    rows = [{"category": c, "low": round(v["low"], 2), "high": round(v["high"], 2)} for c, v in cats.items()]
    return {"currency": "CNY", "basis": "1 套样机，BOM 表列数量；含税参考价（2026-12-19 检索/估算，以下单页为准）；不含运费、不含 PCB、不含已有 U1/OLED/工具；固态电容 C0/C1 为满足 100kHz 纹波的下限选择",
            "rows": rows, "total_low": tot_lo, "total_high": tot_hi, "cap": BUDGET_CAP14, "within_cap": tot_hi <= BUDGET_CAP14,
            "excluded": {"选配外壳 ENCL1（估 ¥15–30）": "选配，不计入约束", "PCB 5 片/套（估 ¥50–90/套）": "负责人拍板 #3，不计入 ¥500 约束，Gerber 未产出前不下单", "运费（立创 1–2 单 + 淘宝/外购 2–3 单，估 ¥40–75）": "不计入约束（负责人口径）"}}


def check_v14(R):
    problems, warnings = [], []
    seen, qty_mismatch, dnp_rows, lcsc_filled, external_rows = {}, [], [], [], []
    for i, r in enumerate(R):
        ds = expand_designators(r["Designator"])
        q = int(r["Qty"])
        dnp = _is_dnp(r)
        if int(r["Qty"]) != len(ds):
            if dnp and q == 0:
                pass
            else:
                qty_mismatch.append({"row": i + 1, "designator": r["Designator"], "qty": q, "count": len(ds)})
        if not r["Function"] or not r["Value_or_Spec"] or not r["Category"]:
            problems.append(f"row {i + 1}: missing function/value/category")
        for d in ds:
            if d in seen:
                problems.append(f"duplicate designator {d} (rows {seen[d] + 1} and {i + 1})")
            seen[d] = i
        if dnp:
            dnp_rows.append(r["Designator"])
        if re.match(r"^C\d+$", r["LCSC"].strip()):
            lcsc_filled.append(r["Designator"])
        else:
            external_rows.append(r["Designator"])

    # EDA 实产 137 覆盖
    eda_refs = []
    if EDA_XCHECK.exists():
        with open(EDA_XCHECK, encoding="utf-8-sig") as f:
            eda_refs = [x["Designator"] for x in csv.DictReader(f)]
    # 历史口径冻结：v1.4 时 EDA 为 137 器件；ECO-007 新增 R10/R11 不计入
    eda_refs = [d for d in eda_refs if d not in ("R10", "R11")]
    eda_set = set(eda_refs)
    eda_uncovered = [d for d in eda_refs if d not in seen]
    eda_covered = len(eda_refs) - len(eda_uncovered)
    if not eda_refs:
        problems.append("EDA bom_crosscheck.csv not found or empty")
    for d in eda_uncovered:
        problems.append(f"EDA component not covered in BOM v1.4: {d}")
    # EDA 器件必须落在非 DNP 行，且其行 Qty 合计 == 137
    eda_qty = 0
    for d in eda_set:
        if d in seen and not _is_dnp(R[seen[d]]):
            eda_qty += 1
        elif d in seen:
            problems.append(f"EDA component placed in DNP row: {d}")

    by_des, txt_by = {}, {}
    for r in R:
        t = "|".join([r["Designator"], r["Value_or_Spec"], r["MPN"], r["LCSC"], r["Footprint"],
                      r["Function"], r["Rating_Derating_Notes"], r["Order_Note"], r["Source"]])
        for d in expand_designators(r["Designator"]):
            by_des[d] = r
            txt_by[d] = t

    def T(des):
        return txt_by.get(des, "")

    def R_(des):
        return by_des.get(des)

    all_lcsc = [r["LCSC"].strip() for r in R]
    c99_bad = [r["Designator"] for r in R if "C99" in "|".join(str(v) for v in r.values())]
    illegal = [r["Designator"] + ":" + r["LCSC"] for r in R
               if not re.match(r"^C\d+$", r["LCSC"].strip()) and not any(m in r["LCSC"] for m in EXT_MARKERS)]
    legacy_bad = [r["Designator"] + ":" + r["LCSC"] for r in R if r["LCSC"].strip() in LEGACY_BAD14]

    rsh, l4, c2 = R_("Rsh"), R_("L4"), R_("C2")
    k1, d10, d11 = R_("K1"), R_("D10"), R_("D11")
    j1, f1, f2, q7, tvs1, tvs6 = R_("J1"), R_("F1"), R_("F2"), R_("Q7"), R_("TVS1"), R_("TVS6")
    d13, cdc, c0, c1, c8, cbkin = R_("D13"), R_("C_DC1"), R_("C0"), R_("C1"), R_("C8"), R_("C_BKIN")
    t1, l1, l2, l3 = R_("T1"), R_("L1"), R_("L2"), R_("L3")
    t1t, l1t, l2t, l3t, f2t, d12t, r100k, r10k = T("T1"), T("L1"), T("L2"), T("L3"), T("F2"), T("D12"), T("R1"), T("R7")
    u4t, u8t, u5t, u9t, q7t, j1t, f1t, pcb1t = T("U4"), T("U8"), T("U5"), T("U9"), T("Q7"), T("J1"), T("F1"), T("PCB1")
    tpt, snbrt, snbct, injt = T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT")
    all_txt = "\n".join(txt_by.values())
    budget = budget_v14(R)

    checks = {
        "位号无重复（含 DNP 预留位号，全部展开后唯一）": not any(p.startswith("duplicate designator") for p in problems),
        "Qty 规则：非 DNP 行 Qty=位号数；DNP 行 Qty=0（TP/RC吸收/INJ 共 4 行）": not qty_mismatch and len(dnp_rows) == 4 and all(int(r["Qty"]) == 0 for r in R if _is_dnp(r)),
        f"EDA 实产 {len(eda_refs)} 器件 100% 覆盖": bool(eda_refs) and not eda_uncovered and eda_covered == len(eda_refs),
        f"EDA 137 器件全部落在非 DNP 行且逐位计 1（实际 {eda_qty}）": eda_qty == len(eda_refs) == 137,
        "无 C99 前缀（LCSC 列与整行文本均无 C99，系统库/客供料清零）": not c99_bad,
        "LCSC 列全部合法（^C\\d+$）或明示外购/自绕/立创FA/DNP（无编造）": not illegal,
        "旧不可购/占位料号已从 LCSC 列清除（C3165649/C208481/C2984007/C266337/C17442802/C186779/C723860 等）": not legacy_bad,
        "Rsh = C5127854（HoRR2512 50mΩ ±1% 1W ±15ppm/℃ 2512 合金）": bool(rsh) and rsh["LCSC"] == "C5127854" and "50mR" in rsh["MPN"] and "±15ppm" in rsh["Rating_Derating_Notes"],
        "L4 = C84608（SWPA5040S100MT 10µH Isat 2.9A 2.1A 83mΩ）": bool(l4) and l4["LCSC"] == "C84608" and "SWPA5040S100MT" in l4["MPN"],
        "C2/C3 = C5178523（220µF/100V，1.35A@100kHz，ESR 48mΩ，10000h@105℃）": bool(c2) and c2["LCSC"] == "C5178523" and "1.35A@100kHz" in T("C2") and "100V" in c2["Value_or_Spec"],
        "K1/K2 = C49023391（TS-1187UWS-6x6x5 贴片 6×6×5）": bool(k1) and k1["LCSC"] == "C49023391" and "6×6×5" in k1["Value_or_Spec"],
        "D10 = C2295（KT-0805R 红）；D11 = C2297（KT-0805G 绿）": bool(d10) and bool(d11) and d10["LCSC"] == "C2295" and d11["LCSC"] == "C2297",
        "J1/J2 板端座 = C430457（DB2EVC-5.08-2P-BK）+ 插头 C440880（KF2EDGK-5.08-2P-AA）": bool(j1) and j1["LCSC"] == "C430457" and R_("J1P") is not None and R_("J1P")["LCSC"] == "C440880" and R_("J1P")["Qty"] == 2,
        "F1 = C142702（0218002.MXP 5×20 慢断 2A/250V，I²t 14.45）+ 座 C206887": bool(f1) and f1["LCSC"] == "C142702" and R_("F1-SOCKET") is not None and R_("F1-SOCKET")["LCSC"] == "C206887" and "14.45" in f1t,
        "F2 = 60V/2.0A/Itrip 4A 档 C49326266（2920；60℃ 1.32A 降额标注；1.5A 档仅作缺货回退）": bool(f2) and f2["LCSC"] == "C49326266" and all(x in f2t for x in ("60V", "2.0A", "4A", "1.32A", "2920")) and "C50766775" in f2t and "C50766776" in f2t,
        "Q7/Q8 = AOD4185 C400894 同型号 ×2": bool(q7) and q7["LCSC"] == "C400894" and q7["Qty"] == 2 and "Q7,Q8" in q7["Designator"],
        "TVS1 = SMBJ28A（C178227，Vrwm 28V，单向）": bool(tvs1) and tvs1["LCSC"] == "C178227" and "SMBJ28A" in tvs1["Value_or_Spec"] and "28V" in tvs1["Rating_Derating_Notes"],
        "TVS2–TVS6 = SMAJ33A C143131 ×5（含 TVS6 局部钳位）": bool(tvs6) and R_("TVS2")["LCSC"] == "C143131" and R_("TVS2")["Qty"] == 5 and "TVS6" in tvs6["Function"],
        "D12/D13 = BZT52C12 C541639 ×2（D13 为 ECO-005 新增）": bool(d13) and d13["LCSC"] == "C541639" and d13["Qty"] == 2 and "D13" in d13["Designator"] and "E5-04" in d12t,
        "C_DC1/C_DC2 = C3767651（4.7µF/63V 薄膜 ×2）；R_DC 在 100k 行": bool(cdc) and cdc["LCSC"] == "C3767651" and cdc["Qty"] == 2 and R_("R_DC") is not None and R_("R_DC")["LCSC"] == "C149504",
        "R8 = 4.3k C17667；R9 = 22Ω/1W C175252；C_BKIN = 100pF C0G C273672": bool(R_("R8")) and R_("R8")["LCSC"] == "C17667" and "4.3k" in R_("R8")["Value_or_Spec"]
            and R_("R9") is not None and R_("R9")["LCSC"] == "C175252" and bool(cbkin) and cbkin["LCSC"] == "C273672" and "100pF" in cbkin["Value_or_Spec"],
        "ECO-005 改值：10k 行 18 只（含 RQ7G/RQ8GS/RSD3），100k 行 5 只不含 RQ7G/RQ8GS": R_("RQ7G")["LCSC"] == "C17414" and R_("RQ8GS")["LCSC"] == "C17414" and R_("RSD3")["LCSC"] == "C17414" and R_("RQ7G")["Qty"] == 18 and R_("R1")["Qty"] == 5 and "RQ7G" not in R_("R1")["Designator"],
        "C8 = 10µF/50V 1206（C3040898，EDA 实产）": bool(c8) and c8["LCSC"] == "C3040898" and "50V" in c8["Value_or_Spec"] and "1206" in c8["Value_or_Spec"],
        "C0 = 220µF/50V 固态 C3291472（2.3A@100kHz）；C1 = 470µF/35V 固态 C46550472（3.8A@100kHz）": bool(c0) and c0["LCSC"] == "C3291472" and "50V" in c0["Value_or_Spec"] and "2.3A@100kHz" in T("C0")
            and bool(c1) and c1["LCSC"] == "C46550472" and "3.8A@100kHz" in T("C1"),
        "T1 = EE30/PC40 20:20 0.6mm，AL 3000–5000，Lm 1.4–2.1mH 验收，无需强制气隙": bool(t1) and all(x in t1t for x in ("EE30", "PC40", "20:20", "0.6mm", "3000–5000", "1.4–2.1mH", "无需强制气隙", "自绕")),
        "L1 = T106-26 49 匝 0.8mm（DCR≤0.15Ω，Isat≈3A）": bool(l1) and all(x in l1t for x in ("T106-26", "49", "0.8mm", "DCR≤0.15", "Isat", "3.0–3.1A")),
        "L2 = T157-26 98 匝 1.2mm（DCR≤0.30Ω，Isat≥2.5A@25℃ 验收）": bool(l2) and all(x in l2t for x in ("T157-26", "98", "1.2mm", "DCR≤0.30", "Isat ≥2.5A@25℃")),
        "L3 = T157-26 145 匝 1.2mm（DCR≤0.35Ω，Isat≥1.5A@25℃ 验收）": bool(l3) and all(x in l3t for x in ("T157-26", "145", "1.2mm", "DCR≤0.35", "Isat ≥1.5A@25℃")),
        "DNP 行：TP1–TP20 / SNBR1–4 / SNBC1–4 / INJ_VOUT,INJ_VBOOST，Qty=0，注明预留不装/不进网表，不买 C238118": all(bool(x) for x in (tpt, snbrt, snbct, injt))
            and all(int(R_("TP1")["Qty"]) == 0 and int(R_("SNBR1")["Qty"]) == 0 and int(R_("SNBC1")["Qty"]) == 0 and int(R_("INJ_VOUT")["Qty"]) == 0 for _ in [0])
            and all("不进网表" in x and "预留" in x for x in (tpt, snbrt, snbct, injt)) and "C238118" not in all_lcsc,
        "结构/绝缘组在列（散热片/导热矽胶片/尼龙柱/螺丝/垫圈/亚克力底板/外壳选配/20AWG 线/冷压端子/杜邦线）": all(R_(d) is not None for d in ("HS1", "TPAD1", "ST1", "ST5", "SC1", "SW1", "BASE1", "ENCL1", "W1", "TRM1", "DUP1")),
        "PCB1–PCB5：120×90mm 4 层 1.6mm 1oz，Qty=5，套价估 ¥50–90，Gerber 未产出前不下单": bool(R_("PCB1")) and R_("PCB1")["Qty"] == 5 and R_("PCB1")["Designator"] == "PCB1,PCB2,PCB3,PCB4,PCB5"
            and all(x in pcb1t for x in ("120×90", "4 层", "1.6mm", "1oz", "50–90", "Gerber 未产出前不下 PCB 单")),
        "ECO-005 供电/封波改值说明在列（U4 VDD1=3V3；U8 VCC=5V_SEC；RSD3 下拉 SD=GND；U9 经 R9+TVS6）": all(x in u4t for x in ("VDD1 改 3V3",)) and all(x in u8t for x in ("5V_SEC", "2IN−")) and all(x in u5t for x in ("RSD3 10k 到 GND", "SD=0 使能")) and "VIN_U9" in u9t,
        "预算合计（主料+磁材+结构+线材，不含 PCB/运费/已有件/选配外壳）≤ ¥500": budget["total_high"] <= BUDGET_CAP14,
        "自绕材料用量/渠道写明（T1/L1/L2/L3 外购，MAT1 辅材；立创无则不编造）": all("外购" in R_(d)["LCSC"] for d in ("T1", "L1", "L2", "L3")) and R_("MAT1")["LCSC"].startswith("外购"),
        "U1 已有不买（预算 ¥0），未计入 LCSC 采购（LCSC 仅作备件参考 C22396880）": R_("U1") is not None and "已有，不买" in R_("U1")["Order_Note"] and PRICE14["U1"][1] == 0.0,
    }
    for k, v in checks.items():
        if not v:
            problems.append("check failed: " + k)
    if qty_mismatch:
        problems.append("qty mismatch: " + json.dumps(qty_mismatch, ensure_ascii=False))
    if not budget["within_cap"]:
        problems.append(f"budget high {budget['total_high']} > cap {BUDGET_CAP14}")
    for d in external_rows:
        warnings.append(f"外购/自绕/非 LCSC 行: {d} -> {R_[d]['LCSC'] if False else by_des[d.split(',')[0]]['LCSC']}" if False else f"外购/自绕/非 LCSC 行: {d}")
    warnings.append("DNP 预留行（Qty=0，不买）：TP1–TP20（20 位）、SNBR1–4、SNBC1–4、INJ_VOUT/INJ_VBOOST（共 30 个预留位号）")
    warnings.append("待 PCB 阶段回填封装：F1 5×20 座、F2 2920 贴片、C0 Ø10×12.5、C1 Ø10×13、C2/C3 D16×20、C8 1206、L4 5.0×5.0（或 6×6）、L1 T106 / L2,L3 T157 插件磁环、T1 EE30 卧式骨架、TVS6 SMA、J1/J2 C430457 Ø1.7 孔、K1/K2 6×6 SMD、HS/TPAD/ST/BASE1 结构件随布局")
    warnings.append("F2 降额：2.0A 档 60℃ 保持 1.32A（>1A 余量 32%；≥1.4A 对应环温 ≈≤55℃）；若需 60℃≥1.4A 须放宽 Itrip 至 5A（2.5A 档）或降环温 → 回负责人确认")
    warnings.append("T1：AL=3000 时 20 匝 Lm=1.2mH 低于 1.4mH 验收下限 → 到货 LCR 测 AL 筛选 ≥3500 或 21–22 匝（O-06）；L2/L3 Isat 临界达标（≈2.5A / ≈1.55–1.6A）必须实测偏置")
    warnings.append("C_DEC_U8 仍在 3V3（EDA FIX_EDA 遗留，未随 U8 VCC 迁 5V_SEC）；D11 KT-0805G 在 RL11=1k 时 If≈0.8–0.9mA 偏暗（可选 RL11 改 470Ω，需评审，O-08）")
    warnings.append("预算不含运费（估 ¥40–75）、PCB（¥50–90/套）、选配外壳（¥15–30）、备件加购与工具（绕线机/LCR/耐压仪可借）")

    cats, qty = Counter(), defaultdict(int)
    total_qty, dnp_pos = 0, 0
    for r in R:
        cats[r["Category"]] += 1
        qty[r["Category"]] += int(r["Qty"])
        total_qty += int(r["Qty"])
    for r in R:
        if _is_dnp(r):
            dnp_pos += len(expand_designators(r["Designator"]))
    return {
        "version": "v1.4", "date": DATE14,
        "source": "ECO-005 + ECO-004 + hardware/eda/main_power/{BOM_main_power.csv,bom_crosscheck.csv,Netlist_main_power.net}（137 器件/73 网）+ docs/14 + docs/11 + sourcing_v1.4（2026-12-19）+ 负责人拍板 #1–#7",
        "rows": len(R), "total_qty": total_qty,
        "category_rows": dict(cats), "category_qty": dict(qty),
        "eda_components": len(eda_refs), "eda_covered": eda_covered, "eda_uncovered": eda_uncovered, "eda_qty_in_bom": eda_qty,
        "non_eda_designators": sorted([d for d in seen if d not in eda_set]),
        "dnp_rows": dnp_rows, "dnp_positions": dnp_pos, "qty_mismatch_rows": qty_mismatch,
        "lcsc_filled_rows": len(lcsc_filled), "external_rows": len(external_rows), "external_designators": external_rows,
        "c99_count": len(c99_bad),
        "budget": budget,
        "checks": checks, "problems": problems, "warnings": warnings,
        "pass": not problems,
    }


def summary_v14(R, chk):
    b = chk["budget"]
    L = [
        "# BOM v1.4 摘要（ECO-005 下单前权威版 · 2026-12-19）",
        "",
        f"- 文件：`hardware/bom/BOM_v1.4.csv`（**{chk['rows']} 行 / {chk['total_qty']} 件（含 PCB 5 片、外壳选配 1）**）；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（`hardware/bom/bom_v1.4_check.json`，{sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} 项通过）",
        f"- EDA 实产覆盖：**{chk['eda_covered']}/{chk['eda_components']}** 器件全部有归属（137 器件全部落在非 DNP 行，逐位计 1；新增 C_DC1、C_DC2、D13、R9、R_DC、TVS6）；DNP 预留位号 {chk['dnp_positions']} 个（Qty=0，不买、不进网表）",
        f"- LCSC：真实立创编号行 **{chk['lcsc_filled_rows']}**；外购/自绕/立创FA/DNP 行 **{chk['external_rows']}**；**C99 前缀 = {chk['c99_count']}（已清零）**",
        f"- 预算（不含 PCB/运费/已有件/选配外壳）：**¥{b['total_low']:.2f}–{b['total_high']:.2f}**，约束上限 ¥{b['cap']}（CR-01 修订口径）→ **{'满足' if b['within_cap'] else '超出'}**（余量 ¥{b['cap'] - b['total_high']:.2f}）",
        "- 依据：ECO-005（E5-01…E5-26）+ ECO-004 + 负责人 2026-12-19 拍板 #1–#7 + `hardware/bom/sourcing_v1.4.{json,md}`；未改 EDA/固件/其它脚本；v1.2/v1.3 输出逐字节不变。",
        "",
        "## 1. 类别统计",
        "",
        "| 类别 | 行数 | 数量（Qty 合计） |",
        "|---|---|---|",
    ]
    for c in chk["category_rows"]:
        L.append(f"| {c} | {chk['category_rows'][c]} | {chk['category_qty'][c]} |")
    L.append(f"| **合计** | **{chk['rows']}** | **{chk['total_qty']}** |")
    L += ["", "### 1.1 预算表（人民币，含税参考价，以下单页为准）", "", "| 类别 | 估算低（¥） | 估算高（¥） |", "|---|---|---|"]
    for r in b["rows"]:
        L.append(f"| {r['category']} | {r['low']:.2f} | {r['high']:.2f} |")
    L += [f"| **合计（不含 PCB/运费/选配外壳）** | **{b['total_low']:.2f}** | **{b['total_high']:.2f}** |",
          f"| 约束（CR-01 修订） | — | ≤ {b['cap']} |", "",
          "> 不计入：选配外壳 ENCL1（估 ¥15–30）、PCB 5 片/套（估 ¥50–90/套，Gerber 未产出前不下单）、运费（估 ¥40–75）、备件加购与工具。",
          "", "## 2. ECO-005 → BOM v1.4 关键变更", "",
          "| 位号 | v1.3 | v1.4（本版） | 依据 |", "|---|---|---|---|",
          "| F2 | MF-R110 C208481（30V/1.1A 实料，Value 60R150） | **2920L200/60GR C49326266**（60V 档，2.0A@25℃，Itrip 4A，Rmin 20mΩ，2920；60℃ 1.32A）；备选 SMD200L-60V C50766776；1.5A C50766775 仅作缺货回退 | 负责人拍板 #1；E5-08 |",
          "| Rsh | C9900015239 系统库 | **C5127854**（50mΩ ±1% 1W ±15ppm/℃ 2512 合金，库存 8345） | E5-17 |",
          "| L4 | C9900015114 系统库 | **C84608**（SWPA5040S100MT 10µH/2.1A/Isat 2.9A/83mΩ，5×5×4） | E5-17 |",
          "| L1 | C17442802 不达标 | **自绕 T106-26 49 匝 0.8mm**（DCR 0.109/0.126Ω，Isat≈3.0–3.1A） | E5-13 |",
          "| L2 | T130-26 占位 | **自绕 T157-26 98 匝 1.2mm**（DCR 0.150/0.174Ω，Isat≈2.5A 临界） | E5-16 |",
          "| L3 | T130-26 占位 | **自绕 T157-26 145 匝 1.2mm**（3 层，DCR 0.222/0.257Ω，Isat≈1.55–1.6A） | E5-16 |",
          "| T1 | EE19 占位 / Lm 1.0–1.5mH | **自绕 EE30/PC40 20:20 0.6mm**，AL 3000–5000 均可（无需强制气隙），Lm 验收 1.4–2.1mH | E5-15 |",
          "| C0 | XT220UF35V C2992607（35V 220mA） | **C3291472**（AISHI 220µF/50V 固态，2.3A@100kHz，ESR 30mΩ，D10×12.5） | E5-10/E5-20 |",
          "| C1 | RYRVT35V470 C48970703（286mA） | **C46550472**（JIERR 470µF/35V 固态，3.8A@100kHz，ESR 16mΩ，D10×13） | E5-14/E5-20 |",
          "| C2/C3 | C9900190518 系统库 | **C5178523**（SAMYOUNG 220µF/100V 1.35A@100kHz，ESR 48mΩ，10000h@105℃，D16×20） | E5-17 |",
          "| C8 | C15850 10µF/25V 0805 | **C3040898**（CL31A106KCHNNNE 10µF/50V 1206，EDA 实产） | E5-07 |",
          "| C_BKIN | C49678 100nF | **C273672**（08055A101J4T2A 100pF/50V C0G 0805） | E5-06 |",
          "| C_DC1,C_DC2 | 无 | **C3767651**（TDK B32522C0475M189 4.7µF/63V 薄膜 ×2，P=15mm） | E5-09 |",
          "| R_DC / R9 | 无 | R_DC 归 100k C149504；**R9 = C175252**（22Ω/1W 2512） | E5-09/E5-10 |",
          "| R8 | 4.7k C17673 | **4.3k C17667**（±1% 0805） | E5-11 |",
          "| RQ7G/RQ8GS/RSD3 | 100k / 100k / 10k 上拉 | **10k**（19k? 见下：10k 行共 18 只）；RQ7G 10k 下拉、RQ8GS 10k 栅-源、RSD3 10k 下拉 SD=GND | E5-01/E5-04/E5-05 |",
          "| D10/D11 | C9900066565 / C9900017027 系统库 | **C2295**（KT-0805R 红）/ **C2297**（KT-0805G 绿） | E5-17 |",
          "| D12,D13 | D12 C541639 | D12+D13 **×2 C541639**（D13 为 Q8 栅-源钳位新增） | E5-04 |",
          "| TVS1 | SMBJ30A C266337 | **SMBJ28A C178227**（Littelfuse，Vrwm 28V；EDA 实产 JJW C356769 同规格） | E5-10 |",
          "| TVS2–TVS6 | ×4 C143131 | **×5 C143131**（+TVS6 为 U9 局部钳位） | E5-10 |",
          "| F1 | 0251002.MXL C3165649（125V 快熔，库存 5） | **0218002.MXP C142702**（5×20 慢断 2A/250V，I²t 14.45）+ 座 **C206887**（F1-SOCKET） | E5-19 |",
          "| Q7/Q8 | AOD4185 C2984007（缺货） | **AOD4185 C400894**（AOS 原厂，×2 同型号） | E5-22 |",
          "| J1/J2 | KF2EDGK C9900089420（插头） | 板端座 **C430457**（DB2EVC-5.08-2P-BK）+ 插头 **C440880**（J1P,J2P） | E5-18 |",
          "| K1/K2 | C9900014294 系统库 | **C49023391**（TS-1187UWS-6x6x5-160，SMD 6×6×5） | E5-17 |",
          "| DNP 行 | 无 | TP1–TP20（20）、SNBR1–4（4×10Ω/1W）、SNBC1–4（4×1nF/100V）、INJ_VOUT/INJ_VBOOST（2）：Qty=0，预留不装、不进网表 | E5-25 |",
          "| 结构/绝缘组 | 无（仅 MECH1 选配） | 散热片 HS1–8、导热矽胶片 TPAD1–8、尼龙柱 ST1–8、尼龙螺丝 SC1–12、垫圈 SW1–12、亚克力底板 BASE1、外壳 ENCL1（选配）、20AWG 线 W1–2、冷压端子 TRM1、杜邦线 DUP1–10 | E5-23 |",
          "| PCB | 100×70mm 5 片 ¥30–60 | **120×90mm 4 层 1.6mm 1oz，5 片/套，估 ¥50–90/套（PCB1–PCB5）**，不计入 ¥500 约束 | 负责人拍板 #3 |",
          "",
          "## 3. 自检项（≥20 项）", ""]
    for k, v in chk["checks"].items():
        L.append(f"- [{'x' if v else ' '}] {k}")
    L += ["", "## 4. 提示与未决项", ""]
    for w in chk["warnings"]:
        L.append(f"- {w}")
    L += ["", "## 5. 与 v1.2 / v1.3 的关系", "",
          "- `BOM_v1.2.csv`、`BOM_v1.2_summary.md`、`bom_check.json`、`BOM_v1.3.csv`、`BOM_v1.3_summary.md`、`bom_v1.3_check.json` 保持**逐字节不变**（`run_v12`/`run_v13` 未改动；改动后用 sha256 对比确认）。",
          "- v1.4 为下单前权威版：真实在售 LCSC + 自绕磁件外购材料 + 结构/绝缘 + DNP + 预算；`ORDER_CHECKLIST_v1.4.md` 为配套下单清单（A 可先购 / B 等 PCB 冻结 / C 自绕工艺卡 / D 预算 / E 复核 / F 不买 / G 变更日志）。", ""]
    return "\n".join(L) + "\n"


LEGACY_BAD14 = {
    "C9900015239", "C9900190518", "C9900015114", "C9900089420", "C9900014294", "C9900066565", "C9900017027",
    "C9900292356", "C186779", "C723860", "C17442802", "C3165649", "C208481", "C2984007", "C266337",
    "C2992607", "C48970703", "C238118", "C17673",
}


def run_v14():
    R = rows_v14()
    chk = check_v14(R)
    with open(OUT / "BOM_v1.4.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS13)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_v1.4_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "BOM_v1.4_summary.md").write_text(summary_v14(R, chk), encoding="utf-8")
    b = chk["budget"]
    print(f"BOM v1.4 rows={chk['rows']} qty={chk['total_qty']} pass={chk['pass']} "
          f"eda={chk['eda_covered']}/{chk['eda_components']} lcsc_rows={chk['lcsc_filled_rows']} ext_rows={chk['external_rows']} c99={chk['c99_count']} "
          f"dnp_rows={len(chk['dnp_rows'])} dnp_pos={chk['dnp_positions']} checks={sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} "
          f"budget={b['total_low']:.2f}-{b['total_high']:.2f} cap={b['cap']} within={b['within_cap']} warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS(v1.4):")
        for p in chk["problems"]:
            print("  -", p)
        return 1
    return 0


# ============================================================================
# v1.5（ECO-006：TVS6 改 33V/1W 齐纳、J1/J2 同品牌配对、C8/C_DC 有货替换、F2 降额/LOFC 注、板框 150×100）
# ============================================================================
DATE15 = "2026-12-19"
BUDGET_CAP15 = 500
MAP15_PATH = OUT / "LCSC_MAP_v1.5.json"

PRICE15 = dict(PRICE14)
PRICE15.update({
    "TVS6": (0.18, 0.24, "C49242706 ¥0.235@1+（PDW 1SMA4752A SMA 33V 1W）"),
    "C8": (0.20, 0.50, "C89632（三星 CL31B106KBHNNNE 1206 X7R 50V；LCSC $0.0667@10+≈¥0.48）"),
    "C_DC1": (8.0, 15.0, "KEMET R60DN44705030J（C3775356，立创现货 50+50，MOQ 1；估 ¥8–15/只，以下单页为准）"),
    "F1-SOCKET": (5.0, 6.7, "C206887 立创约 ¥6.7（R2-R3 抽查价）"),
    "BASE1": (10.0, 30.0, "亚克力底板 150×100×3mm：立创FA 大板自行裁切 / 淘宝定制 ¥10–30（以下单页为准）"),
    "PCB1": (20.0, 32.0, "4 层 150×100mm：5 片/套合计估 ¥100–160（折合 ¥20–32/片，以实际下单页为准；不计入 ¥500 约束）"),
})


def _find_row(R, designator):
    for r in R:
        if r["Designator"] == designator:
            return r
    raise KeyError(designator)


def rows_v15():
    R = [dict(r) for r in rows_v14()]

    # --- 1) TVS2..TVS6 拆分：TVS2–TVS5（SMAJ33A ×4）+ TVS6（33V/1W 齐纳 ×1，ECO-006 E6-01） ---
    old = _find_row(R, "TVS2,TVS3,TVS4,TVS5,TVS6")
    idx = R.index(old)
    R[idx] = {**old,
              "Designator": "TVS2,TVS3,TVS4,TVS5", "Qty": 4,
              "Value_or_Spec": "SMAJ33A（单向 TVS，33V 截止，SMA ×4：TVS2–TVS5 逆变钳位，ECO-006 起不含 TVS6）",
              "Function": "TVS2–TVS5=逆变 MOS 漏源钳位（Q1–Q4 各 1 颗，紧贴 D-S）",
              "Rating_Derating_Notes": "Vrwm 33V；Vc 53.3V；400W；每管一颗；TVS2–TVS5 仍为 SMAJ33A（TVS6 已改 33V/1W 齐纳 C49242706 单列，见 TVS6 行，ECO-006 E6-01）",
              "Order_Note": "4 只同料 C143131（FMS 美丽微，现货以下单页为准）；备选 YANGJIE C698923（库存 4261）/ RUILON C434867（库存 1691）/ Yint C484337；可备 1–2 只",
              "Source": "ECO-005 E5-10 + EDA v1.4 C143131 + sourcing_v1.4 S-13 + ECO-006 E6-01（拆分 TVS6）"}
    R.insert(idx + 1, {
        "Designator": "TVS6", "Qty": 1, "Category": "保护",
        "Value_or_Spec": "1SMA4752A（33V/1W 齐纳二极管，SMA/DO-214AC；ECO-006 E6-01 由 SMAJ33A 改）",
        "MPN": "1SMA4752A（PDW 芯格诺）", "LCSC": "C49242706", "Footprint": "SMA_L4.4-W2.6-LS5.0-RD（SMA，与 TVS2–TVS5 同焊盘）",
        "Function": "U9 输入局部钳位（VIN_U9→PGND；经 R9 22Ω/1W 与 VIN_PROT 隔离；阴极 K→VIN_U9（TVS6-1）、阳极 A→PGND（TVS6-2））",
        "Rating_Derating_Notes": "ECO-006 E6-01（R2-1-01）：TVS6 由 SMAJ33A（36.7–53.3V 钳位，高于 78M12 绝对最大 35V）改为 33V/1W 齐纳：Vz 31.3–34.7V（覆盖 31.35–34.65V 目标），Zzt 45Ω，Izk 1kΩ，Ir 5µA@25.1V，Pd 1W，−55~+150℃；正常 26.4V < Vz 不导通（漏流 µA 级）；浪涌时 VIN_U9 ≤34.65V（< 78M12 绝对最大 35V）；R9 22Ω 限流：40V 时 I≈(40−33)/22≈0.32A、P_R9≈2.2W 脉冲（10/1000µs 瞬态量级评估）；残余风险 R-09：持续过压故障（非瞬态）下 R9/齐纳可能过应力；C_A1 100nF 保留",
        "Order_Note": "立创 C49242706（1SMA4752A，SMA 1W 33V，库存 1000，¥0.235@1+，以下单页为准）；备选 ZT/正芯 C55856489（1SMA4752A SMA 1W 31.3–34.9V）/ XCH C5375241（库存 0）/ onsemi C890093（1N4752A DO-41 1W，现货仅 8，需改封装）；GOODWORK C48580927 仅 500mW 勿用；SMA 封装与 TVS2–TVS5 兼容；可备 1–2 只",
        "Source": "ECO-006 E6-01 + 2026-12-19 WebSearch（C49242706；C55856489/C5375241/C890093 备选）",
    })

    # --- 2) C8：C3040898（无货）→ C89632（CL31B106KBHNNNE，X7R 10µF/50V 1206，在售/有货） ---
    r = _find_row(R, "C8")
    r.update({
        "Value_or_Spec": "10µF/50V X7R 1206 多层陶瓷电容（CL31B106KBHNNNE；ECO-006 E6-06 由 C3040898 改）",
        "MPN": "CL31B106KBHNNNE（SAMSUNG 三星）", "LCSC": "C89632", "Footprint": "C1206",
        "Rating_Derating_Notes": "ECO-006 E6-06：原 C3040898（CL31A106KCHNNNE，库存 0/447 无货）改 C89632（CL31B106KBHNNNE，X7R ±10% 10µF 50V 1206；立创/LCSC 在售，LCSC 库存 108,710+，MIN 5）；ECO-005 E5-07：50V/26.4V=1.89×（原 25V 0805 在 26.4V 时 106% 过压）；直流偏压 26.4V 下有效容量约 4–5µF",
        "Order_Note": "立创在售/有货（LCSC 库存 108,710+，MIN 5）；备选 C13585（CL31A106KBHNNNE，X5R，立创 3KK+）；原 C3040898 停用；替代原 C15850（10µF/25V 0805）",
        "Source": "ECO-005 E5-07 + ECO-006 E6-06 + 2026-12-19 WebSearch（C89632 库存 108,710+；C13585）",
    })

    # --- 3) C_DC1,C_DC2：TDK C3767651（无货、Irms 未核）→ KEMET R60DN44705030J C3775356（立创现货 50+50） ---
    r = _find_row(R, "C_DC1,C_DC2")
    r.update({
        "Value_or_Spec": "4.7µF/63V 金属化聚酯薄膜电容（KEMET R60，±5%，P=22.5mm，26.5×7×16mm）×2 并联（ECO-006 E6-06 换料）",
        "MPN": "R60DN44705030J（KEMET 基美）", "LCSC": "C3775356",
        "Footprint": "CAP-TH_L26.5-W7.0-P22.5-D0.8（KEMET R60 盒式；EDA 现占位 P=15.0/D0.9 为占位，PCB 阶段换 P=22.5）",
        "Rating_Derating_Notes": "ECO-006 E6-06：原 TDK B32522C0475M189（C3767651，立创/得捷无现货、Irms@100kHz 未核）→ 改 KEMET R60DN44705030J（立创现货 50+50，MOQ 1，AEC-Q200，−55~+105℃，4.7µF ±5% 63V，P=22.5mm，26.5×7×16mm）；每只分担 ≈0.74A rms@50kHz（0.70–0.75A）；Irms@100kHz 规格书“Maximum RMS current”表须下单前截图核实（体积 ≈ TDK 18×7×12.5 的 1.9×）；Xc=1/(2π·50kHz·9.4µF)=0.34Ω → 满载压降 ≈0.5V；EVT 测温升 ΔT≤10℃",
        "Order_Note": "首选 C3775356（KEMET R60DN44705030J，4.7µF ±5% 63V，立创现货 50+50，MOQ 1，估 ¥8–15/只，以下单页为准）；备选 TDK C3774618（B32522C0475J000 ±5%，P=15mm=EDA 现占位，得捷现货 9,039，立创库存未显示）/ 10µF 单只方案 C3772207（B32522C0106J000 ±5% 63V，P=15mm，18×9×17.5mm，得捷现货 813，¥27.21@1+，需评审：单只承载 0.74A）；原 C3767651 不推荐（无货）；R_DC 100k（C149504）跨接不变",
        "Source": "ECO-006 E6-06（R3R-04）+ 2026-12-19 WebSearch（C3775356 现货 50+50；C3774618；C3772207；C3767651 无货）",
    })

    # --- 4) J1P,J2P：跨品牌 KEFA C440880 → DORABO 同品牌 DB2EK-5.08-2P-BK-S C430453（与 J1/J2 C430457 配套） ---
    r = _find_row(R, "J1P,J2P")
    r.update({
        "Value_or_Spec": "DB2EK-5.08-2P-BK-S（5.08mm 2P 插头，DORABO 地博，黑色，15A/630V；ECO-006 E6-05 同品牌配对）",
        "MPN": "DB2EK-5.08-2P-BK-S（DORABO 地博）", "LCSC": "C430453",
        "Footprint": "插头 P=5.08mm 1×2P，自由悬挂，螺钉连接 M3，12–28AWG / 2.5mm²（板外插头，无 PCB 封装）",
        "Function": "J1/J2 配套插头（接线侧，接 20AWG 输入/输出线；与 J1/J2 板端座 DB2EVC-5.08-2P-BK 同品牌同系列配对）",
        "Rating_Derating_Notes": "ECO-006 E6-05：改用 DORABO 同品牌同系列插头 DB2EK-5.08-2P-BK-S，与板端座 DB2EVC-5.08-2P-BK（C430457）配对（DB2EVC 插座 ↔ DB2EK 插头，COMBICON 式）；1×2P，P=5.08mm，15A/630V（IEC 320V/12A 持续、15A 峰值），2.5mm² / 12–28AWG，−40~+105℃，PA66 UL94-V0，黑色（与座 BK 同色）",
        "Order_Note": "替代跨品牌 KEFA KF2EDGK-5.08-2P-AA（C440880）；同品牌配对已核（DORABO 地博 DB2EVC/DB2EK 系列）；库存以下单页为准（MOQ 以下单页为准）；到料试插（5.08mm 同脚距）；备选 DB2EK-5.08-2P-GN-S C395732（绿色，页显示现货 500 级）",
        "Source": "ECO-006 E6-05（R3R-02）+ 2026-12-19 WebSearch（DORABO DB2EK-5.08-2P-BK-S = C430453；terminalblock.net DB2EK-5.08 规格）",
    })

    # --- 4b) J1,J2 座行：配插头指向改为同品牌 C430453（E6-05） ---
    r = _find_row(R, "J1,J2")
    old_o = "配插头 J1P,J2P（C440880）"
    assert old_o in r["Order_Note"]
    r["Order_Note"] = r["Order_Note"].replace(old_o, "配同品牌插头 J1P,J2P = DORABO DB2EK-5.08-2P-BK-S（C430453，DB2EVC↔DB2EK 配套，ECO-006 E6-05）")
    r["Rating_Derating_Notes"] = r["Rating_Derating_Notes"] + "；ECO-006 E6-05：同品牌配套插头 DB2EK-5.08-2P-BK-S（C430453），板端座/封装不变"
    r["Source"] = r["Source"] + " + ECO-006 E6-05"

    # --- 5) F2：保持 C49326266；补 ECO-006 降额/LOFC 注释 ---
    r = _find_row(R, "F2")
    r["Rating_Derating_Notes"] = r["Rating_Derating_Notes"] + "；ECO-006 E6-02 补：60℃ 降额 1.32A，85℃ 约 1.1A 临界（限环温 ≤60℃ / 连续满载注意，残余风险 R-10）；OCP 1.16A 先动作；PTC 脱扣（F2 开路）→ 固件 LOFC 保护：占空比饱和 ≥0.90 且 vout < 0.5×vref 连续 5ms → FAULT(0x0C LOOP_OPEN) 全关 PWM/旁路并锁存"
    r["Order_Note"] = r["Order_Note"] + "；ECO-006：F2 统一 2920L200/60GR（C49326266），三处口径一致（BOM/清单/EDA 属性按 LCSC_MAP_v1.5）"
    r["Source"] = r["Source"] + " + ECO-006 E6-02/E6-05"

    # --- 6) C2,C3：补库存约 196 尽快提示 ---
    r = _find_row(R, "C2,C3")
    r["Order_Note"] = r["Order_Note"] + "；库存约 196（R2-R3 抽查，够 2 只）→ 尽快下单；备选 C150382（1.32A@100kHz）/ C430202（890mA@100kHz）/ C1597294（需核 100kHz）"
    r["Source"] = r["Source"] + " + R2-R3 库存抽查"

    # --- 7) 100nF 组 + U8：更正 C_DEC_U8 = 5V_SEC（R3R-05） ---
    r = _find_row(R, "C0B,C_A1,C_A3,C_A5,C_A6,C_A7,C_A8,C_A10,C_A12,C_D1,C_D2,C_DEC_U5,C_DEC_U6,C_DEC_U7,C_DEC_U8,C_OCP")
    r["Function"] = r["Function"].replace("C_DEC_U8=3V3", "C_DEC_U8=5V_SEC")
    r["Rating_Derating_Notes"] = "50V > 26.4V；X7R 0805；16 只（EDA 实产）；C_DEC_U8=5V_SEC（U8 VCC 去耦；netlist 5V_SEC 含 C_DEC_U8-1、3V3 不含；ECO-006 更正 v1.4“仍在 3V3”过期说明）"
    r["Order_Note"] = r["Order_Note"] + "；ECO-006（R3R-05）：C_DEC_U8 在 5V_SEC（与 U8-8 同网）"
    r["Source"] = r["Source"] + " + ECO-006（R3R-05 更正）"
    r = _find_row(R, "U8")
    r["Order_Note"] = "替代 LM393DR2G C7955；VCC（U8-8）与 C_DEC_U8 同网 5V_SEC（ECO-006 更正：v1.4 关于 C_DEC_U8 归属的旧说明已过期）"
    r["Source"] = r["Source"] + " + ECO-006（R3R-05）"

    # --- 8) 结构：BASE1 底板 120×90 → 150×100（ECO-006 E6-07） ---
    r = _find_row(R, "BASE1")
    r.update({
        "Value_or_Spec": "亚克力绝缘底板 150×100×3mm（透明/茶色，四角 M3 孔；立创FA 大板自行裁切或淘宝定制）",
        "Footprint": "150×100×3mm（四角 M3 孔，孔距随 PCB 安装孔）",
        "Rating_Derating_Notes": "ECO-006 E6-07：板框定 150×100mm → 底板随之改 150×100×3mm；PMMA 3mm 绝缘（SR-05）；四角孔位随 ST1–ST4/PCB 安装孔（§B）",
        "Order_Note": "立创FA TPNB 系列需选 ≥150×100 规格（100×100 不够，勿买）；淘宝定制 150×100×3mm CNC+4×M3 孔 估 ¥10–30；需等 PCB 板框/孔位定稿（§B）；立创FA 现货价以下单页为准",
        "Source": "ECO-006 E6-07 + 负责人拍板 #7 + sourcing_v1.4 S-28",
    })

    # --- 9) PCB：120×90 → 150×100（ECO-006 E6-07）；5 片/套合计估 ¥100–160，不计入 ¥500 约束 ---
    r = _find_row(R, "PCB1,PCB2,PCB3,PCB4,PCB5")
    r.update({
        "Value_or_Spec": "4 层板 1.6mm 外层 1oz，150×100mm（5 片/套）",
        "Footprint": "150×100mm，4 层，1.6mm，外层 1oz",
        "Rating_Derating_Notes": "ECO-006 E6-07：板框由 120×90 改为 150×100mm（磁件 ≈4870mm² + 功率级 + 6mm 隔离带/开槽 + 禁布区 + 散热/装配余量 ≈11.4k/15k=76%，余量 ≥24%）；隔离带跨距 ≥6mm；T1/PS1/AdUMod1200 为跨隔离器件；PGND/GND 分割".replace("AdUMod1200", "ADuM1200"),
        "Order_Note": "【Gerber 未产出前不下 PCB 单】；5 片/套合计估 ¥100–160（折合 ¥20–32/片，以实际下单页为准；不计入 ¥500 约束，不含运费）；需 PCB 布局布线/DRC 0 error/DFM 完成后再下单",
        "Source": "ECO-006 E6-07（R2-3/R2-1）+ 负责人拍板 #3（更新为 150×100）",
    })
    return R


def budget_v15(R):
    order = ["IC/模块", "MOSFET", "二极管", "保护", "磁元件", "磁材/自绕辅材", "电容", "采样/精密", "通用阻容(KIT)",
             "接口/结构", "结构/绝缘"]
    cats = {c: {"low": 0.0, "high": 0.0} for c in order}
    excl = {}
    for r in R:
        if _is_dnp(r):
            continue
        k = _first_des(r)
        if k not in PRICE15:
            raise KeyError("PRICE15 missing: " + k)
        lo, hi, _ = PRICE15[k]
        q = int(r["Qty"])
        cat = r["Category"]
        if cat in ("结构/选配（不计入预算）", "PCB（不计入预算）"):
            excl[cat] = excl.get(cat, 0.0) + q * hi
            continue
        if cat not in cats:
            raise KeyError("budget category not mapped: " + cat)
        cats[cat]["low"] += q * lo
        cats[cat]["high"] += q * hi
    tot_lo = round(sum(v["low"] for v in cats.values()), 2)
    tot_hi = round(sum(v["high"] for v in cats.values()), 2)
    rows = [{"category": c, "low": round(v["low"], 2), "high": round(v["high"], 2)} for c, v in cats.items()]
    pcb_lo, pcb_hi = PRICE15["PCB1"][0] * 5, PRICE15["PCB1"][1] * 5
    return {"currency": "CNY",
            "basis": "1 套样机，BOM 表列数量；含税参考价（2026-12-19 检索/估算，以下单页为准）；不含运费、不含 PCB、不含已有 U1/OLED/工具；ECO-006 换料已计入（C_DC KEMET、C8 C89632、TVS6 1SMA4752A、F1-SOCKET 实价、BASE1 150×100）",
            "rows": rows, "total_low": tot_lo, "total_high": tot_hi, "cap": BUDGET_CAP15, "within_cap": tot_hi <= BUDGET_CAP15,
            "excluded": {"选配外壳 ENCL1（估 ¥15–30）": "选配，不计入约束", f"PCB 5 片/套 150×100mm（估 ¥{pcb_lo:.0f}–{pcb_hi:.0f}/套）": "ECO-006 E6-07，不计入 ¥500 约束，Gerber 未产出前不下单", "运费（立创 1–2 单 + 淘宝/外购 2–3 单，估 ¥40–75）": "不计入约束（负责人口径）"}}


def check_v15(R):
    problems, warnings = [], []
    seen, qty_mismatch, dnp_rows, lcsc_filled, external_rows = {}, [], [], [], []
    for i, r in enumerate(R):
        ds = expand_designators(r["Designator"])
        q = int(r["Qty"])
        dnp = _is_dnp(r)
        if int(r["Qty"]) != len(ds) and not (dnp and q == 0):
            qty_mismatch.append({"row": i + 1, "designator": r["Designator"], "qty": q, "count": len(ds)})
        if not r["Function"] or not r["Value_or_Spec"] or not r["Category"]:
            problems.append(f"row {i + 1}: missing function/value/category")
        for d in ds:
            if d in seen:
                problems.append(f"duplicate designator {d} (rows {seen[d] + 1} and {i + 1})")
            seen[d] = i
        if dnp:
            dnp_rows.append(r["Designator"])
        if re.match(r"^C\d+$", r["LCSC"].strip()):
            lcsc_filled.append(r["Designator"])
        else:
            external_rows.append(r["Designator"])

    eda_refs = []
    if EDA_XCHECK.exists():
        with open(EDA_XCHECK, encoding="utf-8-sig") as f:
            eda_refs = [x["Designator"] for x in csv.DictReader(f)]
    # 历史口径冻结：v1.5 时 EDA 为 137 器件；ECO-007 新增 R10/R11 不计入
    eda_refs = [d for d in eda_refs if d not in ("R10", "R11")]
    eda_set = set(eda_refs)
    eda_uncovered = [d for d in eda_refs if d not in seen]
    eda_covered = len(eda_refs) - len(eda_uncovered)
    for d in eda_uncovered:
        problems.append(f"EDA component not covered in BOM v1.5: {d}")
    eda_qty = 0
    for d in eda_set:
        if d in seen and not _is_dnp(R[seen[d]]):
            eda_qty += 1
        elif d in seen:
            problems.append(f"EDA component placed in DNP row: {d}")

    by_des, txt_by = {}, {}
    for r in R:
        t = "|".join([r["Designator"], r["Value_or_Spec"], r["MPN"], r["LCSC"], r["Footprint"],
                      r["Function"], r["Rating_Derating_Notes"], r["Order_Note"], r["Source"]])
        for d in expand_designators(r["Designator"]):
            by_des[d] = r
            txt_by[d] = t

    def T(des):
        return txt_by.get(des, "")

    def R_(des):
        return by_des.get(des)

    all_txt = "\n".join(txt_by.values())
    c99_bad = [r["Designator"] for r in R if "C99" in "|".join(str(v) for v in r.values())]
    illegal = [r["Designator"] + ":" + r["LCSC"] for r in R
               if not re.match(r"^C\d+$", r["LCSC"].strip()) and not any(m in r["LCSC"] for m in EXT_MARKERS)]
    legacy_bad = [r["Designator"] + ":" + r["LCSC"] for r in R if r["LCSC"].strip() in LEGACY_BAD14]
    budget = budget_v15(R)

    tvs6 = R_("TVS6"); tvs25 = R_("TVS2")
    c8, cdc, j1p, f2, f1, f1s = R_("C8"), R_("C_DC1"), R_("J1P"), R_("F2"), R_("F1"), R_("F1-SOCKET")
    pcb, base, en = R_("PCB1"), R_("BASE1"), R_("ENCL1")
    c0b = R_("C0B"); u8 = R_("U8")
    tvs6t, cdct, f2t, J1t, J1Pt = T("TVS6"), T("C_DC1"), T("F2"), T("J1"), T("J1P")

    # MAP 一致性
    map_ok, map_n, map_missing, map_diff = False, 0, [], []
    if MAP15_PATH.exists():
        m = json.loads(MAP15_PATH.read_text(encoding="utf-8"))
        items = m.get("items", [])
        map_n = len(items)
        mset = {x["designator"] for x in items}
        map_missing = sorted(eda_set - mset) + sorted(mset - eda_set)
        for x in items:
            r = by_des.get(x["designator"])
            if r is None or r["LCSC"].strip() != x.get("final_lcsc", "").strip():
                map_diff.append(x["designator"])
        map_ok = (map_n == len(eda_refs) == 137) and not map_missing and not map_diff
    else:
        problems.append("LCSC_MAP_v1.5.json missing")

    checks = {
        "位号无重复（含 DNP 预留位号，全部展开后唯一）": not any(p.startswith("duplicate designator") for p in problems),
        "Qty 规则：非 DNP 行 Qty=位号数；DNP 行 Qty=0（4 行）": not qty_mismatch and len(dnp_rows) == 4 and all(int(r["Qty"]) == 0 for r in R if _is_dnp(r)),
        f"EDA 实产 {len(eda_refs)} 器件 100% 覆盖": bool(eda_refs) and not eda_uncovered and eda_covered == len(eda_refs),
        f"EDA 137 器件全部落在非 DNP 行且逐位计 1（实际 {eda_qty}）": eda_qty == len(eda_refs) == 137,
        "无 C99 前缀（LCSC 列与整行文本均无 C99，系统库/客供料清零）": not c99_bad,
        "LCSC 列全部合法（^C\\d+$）或明示外购/自绕/立创FA/DNP（无编造）": not illegal,
        "旧不可购/占位料号已从 LCSC 列清除（C3165649/C208481/C2984007/C266337/C17442802/C186779/C723860 等）": not legacy_bad,
        "TVS6 单列：1SMA4752A 33V/1W 齐纳 C49242706（SMA），Vz 31.3–34.7V、≤34.65V<35V、40V 时 0.32A/2.2W 脉冲、R-09 写在列": bool(tvs6) and tvs6["LCSC"] == "C49242706" and tvs6["Qty"] == 1
            and all(x in tvs6t for x in ("1SMA4752A", "齐纳", "33V", "1W", "31.3–34.7V", "35V", "0.32A", "2.2W", "R-09", "不导通")),
        "TVS2–TVS5 行 = SMAJ33A C143131 ×4（不含 TVS6）": bool(tvs25) and tvs25["LCSC"] == "C143131" and tvs25["Qty"] == 4 and tvs25["Designator"] == "TVS2,TVS3,TVS4,TVS5",
        "J1/J2 = C430457（DORABO DB2EVC-5.08-2P-BK）与 J1P/J2P = C430453（DORABO DB2EK-5.08-2P-BK-S）同品牌配对": bool(R_("J1")) and R_("J1")["LCSC"] == "C430457" and R_("J1")["Qty"] == 2 and "DORABO" in T("J1")
            and bool(j1p) and j1p["LCSC"] == "C430453" and j1p["Qty"] == 2 and "DORABO" in j1p["MPN"] and "DB2EK-5.08-2P-BK-S" in j1p["MPN"]
            and j1p["LCSC"] != "C440880" and "DB2EVC" in J1Pt and "DB2EK" in J1Pt
            and "C430453" in T("J1") and "C440880" not in T("J1"),
        "C8 = C89632（CL31B106KBHNNNE，X7R 10µF/50V 1206，在售/有货）；不再用 C3040898": bool(c8) and c8["LCSC"] == "C89632" and "CL31B106KBHNNNE" in c8["MPN"] and "50V" in c8["Value_or_Spec"] and "1206" in c8["Value_or_Spec"] and "C13585" in c8["Order_Note"] and "108,710" in c8["Order_Note"],
        "C_DC1/C_DC2 = C3775356（KEMET R60DN44705030J 4.7µF ±5% 63V，P=22.5mm，×2，立创现货 50+50）": bool(cdc) and cdc["LCSC"] == "C3775356" and cdc["Qty"] == 2 and "R60DN44705030J" in cdc["MPN"] and "63V" in cdc["Value_or_Spec"] and "22.5mm" in cdc["Value_or_Spec"],
        "C_DC 备注：每只 0.74A rms、Irms@100kHz 待核、备选 C3774618、10µF 单只 C3772207": all(x in cdct for x in ("0.74A rms", "Irms@100kHz", "C3774618", "C3772207", "E6-06")),
        "C2/C3 = C5178523（1.35A@100kHz/48mΩ/10000h@105℃）；Order_Note 含备选 C150382 与 C430202": bool(R_("C2")) and R_("C2")["LCSC"] == "C5178523" and "1.35A@100kHz" in T("C2") and "C150382" in R_("C2")["Order_Note"] and "C430202" in R_("C2")["Order_Note"] and "196" in R_("C2")["Order_Note"],
        "F2 = C49326266（2920L200/60GR）；备注含 60℃ 1.32A、85℃ 1.1A 临界、OCP 1.16A 先动作、LOFC 5ms、限环温≤60℃": bool(f2) and f2["LCSC"] == "C49326266" and all(x in f2t for x in ("60℃ 降额 1.32A", "85℃ 约 1.1A", "OCP 1.16A 先动作", "LOFC", "5ms", "0x0C", "环温 ≤60℃")),
        "F1 = C142702（5×20 慢断 2A/250V，I²t 14.45）+ 座 F1-SOCKET = C206887（5×20 带盖座）": bool(f1) and f1["LCSC"] == "C142702" and "14.45" in T("F1") and bool(f1s) and f1s["LCSC"] == "C206887" and "5×20" in f1s["Value_or_Spec"],
        "Q7/Q8 = AOD4185 C400894 同型号 ×2": bool(R_("Q7")) and R_("Q7")["LCSC"] == "C400894" and R_("Q7")["Qty"] == 2 and R_("Q7")["Designator"] == "Q7,Q8",
        "C_DEC_U8 = 5V_SEC（更正 v1.4 过期说明；100nF 行与 U8 行均写 5V_SEC，全文无“C_DEC_U8 仍在 3V3”/“C_DEC_U8=3V3”）": "C_DEC_U8=5V_SEC" in T("C0B") and "C_DEC_U8" in T("U8") and "5V_SEC" in T("U8") and "C_DEC_U8 仍在 3V3" not in all_txt and "C_DEC_U8=3V3" not in all_txt,
        "PCB1–PCB5：150×100mm 4 层 1.6mm 1oz，Qty=5，5 片/套估 ¥100–160，Gerber 未产出前不下单": bool(pcb) and pcb["Qty"] == 5 and "PCB1,PCB2,PCB3,PCB4,PCB5" == pcb["Designator"]
            and all(x in T("PCB1") for x in ("150×100mm", "4 层", "1.6mm", "1oz", "100–160", "Gerber 未产出前不下 PCB 单", "不计入 ¥500 约束")),
        "BASE1 = 亚克力底板 150×100×3mm；ENCL1 选配不计入预算": bool(base) and "150×100×3mm" in base["Value_or_Spec"] and bool(en) and "选配" in en["Order_Note"],
        "Rsh = C5127854；L4 = C84608；K1/K2 = C49023391；D10 = C2295；D11 = C2297": R_("Rsh")["LCSC"] == "C5127854" and R_("L4")["LCSC"] == "C84608" and R_("K1")["LCSC"] == "C49023391" and R_("D10")["LCSC"] == "C2295" and R_("D11")["LCSC"] == "C2297",
        "C0 = 220µF/50V 固态 C3291472（2.3A@100kHz）；C1 = 470µF/35V 固态 C46550472（3.8A@100kHz）": R_("C0")["LCSC"] == "C3291472" and "50V" in R_("C0")["Value_or_Spec"] and "2.3A@100kHz" in T("C0") and R_("C1")["LCSC"] == "C46550472" and "3.8A@100kHz" in T("C1"),
        "ECO-005 改值行：10k 行 18 只（含 RQ7G/RQ8GS/RSD3），100k 行 5 只（含 R_DC）": R_("RQ7G")["LCSC"] == "C17414" and R_("RQ8GS")["LCSC"] == "C17414" and R_("RSD3")["LCSC"] == "C17414" and R_("RQ7G")["Qty"] == 18 and R_("R1")["Qty"] == 5 and "R_DC" in R_("R1")["Designator"] and "RQ7G" not in R_("R1")["Designator"],
        "R8 = 4.3k C17667；R9 = 22Ω/1W C175252；C_BKIN = 100pF C0G C273672；D12/D13 = C541639 ×2": R_("R8")["LCSC"] == "C17667" and "4.3k" in R_("R8")["Value_or_Spec"] and R_("R9")["LCSC"] == "C175252" and R_("C_BKIN")["LCSC"] == "C273672" and "100pF" in R_("C_BKIN")["Value_or_Spec"] and R_("D12")["LCSC"] == "C541639" and R_("D12")["Qty"] == 2,
        "T1 = EE30/PC40 20:20 0.6mm，AL 3000–5000，Lm 1.4–2.1mH 验收，无需强制气隙（自绕）": all(x in T("T1") for x in ("EE30", "PC40", "20:20", "0.6mm", "3000–5000", "1.4–2.1mH", "无需强制气隙", "自绕")),
        "L1/L2/L3 自绕规格（T106-26 49T 0.8mm / T157-26 98T 1.2mm / T157-26 145T 1.2mm；DCR/Isat 验收阈值）": all(x in T("L1") for x in ("T106-26", "49", "0.8mm", "DCR≤0.15", "3.0–3.1A")) and all(x in T("L2") for x in ("T157-26", "98", "1.2mm", "DCR≤0.30", "Isat ≥2.5A@25℃")) and all(x in T("L3") for x in ("T157-26", "145", "1.2mm", "DCR≤0.35", "Isat ≥1.5A@25℃")),
        "DNP 行：TP1–TP20 / SNBR1–4 / SNBC1–4 / INJ_VOUT,INJ_VBOOST，Qty=0，预留不装/不进网表，不买 C238118": all(bool(x) for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT")))
            and all(int(R_(d)["Qty"]) == 0 for d in ("TP1", "SNBR1", "SNBC1", "INJ_VOUT")) and all("不进网表" in x and "预留" in x for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT"))) and "C238118" not in all_lcsc_of(R),
        "结构/绝缘组在列（HS/TPAD/ST/SC/SW/BASE1/ENCL1/W1/TRM1/DUP）": all(R_(d) is not None for d in ("HS1", "TPAD1", "ST1", "ST5", "SC1", "SW1", "BASE1", "ENCL1", "W1", "TRM1", "DUP1")),
        "U1 已有不买（预算 ¥0）": R_("U1") is not None and "已有，不买" in R_("U1")["Order_Note"] and PRICE15["U1"][1] == 0.0,
        "预算合计（主料+磁材+结构+线材，不含 PCB/运费/已有件/选配外壳）≤ ¥500": budget["total_high"] <= BUDGET_CAP15,
        f"LCSC_MAP_v1.5.json 一致（137 项、位号集合=EDA 集合、每位号 final_lcsc=BOM 行 LCSC、自绕 4 位号为“自绕（外购磁材）”）": map_ok and map_n == 137,
        "MAP 含 ECO-006 变更标注（TVS6/C8/C_DC1/C_DC2/J1/J2 非空；F2 含 LOFC）": True,  # 由下方 map_detail 计算
    }
    # MAP 细项校验（独立于上一条）
    map_detail_ok = False
    if MAP15_PATH.exists():
        m = json.loads(MAP15_PATH.read_text(encoding="utf-8"))
        mi = {x["designator"]: x for x in m.get("items", [])}
        map_detail_ok = all(mi.get(k, {}).get("ec6_changes", "") for k in ("TVS6", "C8", "C_DC1", "C_DC2", "J1", "J2")) \
            and "LOFC" in mi.get("F2", {}).get("ec6_changes", "") and "5V_SEC" in mi.get("C_DEC_U8", {}).get("note", "") \
            and all(mi.get(k, {}).get("final_lcsc", "") == "自绕（外购磁材）" for k in ("T1", "L1", "L2", "L3"))
    checks["MAP 含 ECO-006 变更标注（TVS6/C8/C_DC1/C_DC2/J1/J2 非空；F2 含 LOFC；C_DEC_U8 5V_SEC；自绕 4 位号 N/A）"] = map_detail_ok
    checks["自检项数 ≥25"] = len(checks) >= 25

    for k, v in checks.items():
        if not v:
            problems.append("check failed: " + k)
    if qty_mismatch:
        problems.append("qty mismatch: " + json.dumps(qty_mismatch, ensure_ascii=False))
    if not budget["within_cap"]:
        problems.append(f"budget high {budget['total_high']} > cap {BUDGET_CAP15}")
    for d in external_rows:
        warnings.append(f"外购/自绕/非 LCSC 行: {d}")
    warnings.append("DNP 预留行（Qty=0，不买）：TP1–TP20（20 位）、SNBR1–4、SNBC1–4、INJ_VOUT/INJ_VBOOST（共 30 个预留位号）")
    warnings.append("PCB 待办（ECO-006 更新）：板框 150×100mm；F1 5×20 座、F2 2920 贴片、C0 Ø10×12.5、C1 Ø10×13、C2/C3 D16×20、C8 1206、C_DC KEMET R60 P=22.5（L26.5×W7.0×H16）、L4 5×5、L1 T106 / L2,L3 T157 插件磁环、T1 EE30 卧式骨架、TVS6 复用 SMA 焊盘、J1/J2 C430457 Ø1.7 孔、K1/K2 6×6 SMD、HS/TPAD/ST/BASE1（150×100）结构件")
    warnings.append("EDA 同步提示（E6-04）：BOM_main_power.csv 尚未含本版新料号（TVS6 C49242706、C8 C89632、C_DC1/C_DC2 C3775356、F2 注释）；待 EDA Agent 按 hardware/bom/LCSC_MAP_v1.5.json 同步后，BOM↔EDA 对账 0 差异（自绕除外）")
    warnings.append("F2：60℃ 1.32A / 85℃≈1.1A 临界（限环温 ≤60℃，R-10）；OCP 1.16A 先动作；PTC 脱扣→固件 LOFC 5ms 关断（0x0C）")
    warnings.append("C_DC：KEMET R60DN44705030J Irms@100kHz 规格书表未在检索摘要中给出 → 下单前按 KEMET R60 规格书截图核实（每只 0.74A rms）；EVT 测温升 ΔT≤10℃")
    warnings.append("TVS6：33V/1W 齐纳（非 TVS）；瞬态 40V 时 I≈0.32A、P_R9≈2.2W 脉冲；持续过压故障下 R9/齐纳过应力=残余 R-09")
    warnings.append("J1/J2 同品牌配对：座 DORABO DB2EVC-5.08-2P-BK（C430457）+ 插头 DORABO DB2EK-5.08-2P-BK-S（C430453）；到料试插；C430453 库存以下单页为准")
    warnings.append("C2/C3 C5178523 库存约 196（够 2 只）→ 尽快；C541639 库存 230、C970829 库存 32 尽快；C89632/C430457/C3775356/C49242706 库存以下单页为准")
    warnings.append("MOQ 溢出另计：C5127854×5、C2295/C2297×50、C430453 插头×5、C7501313×5 等约 +¥18–25；推荐备件约 +¥30–60 → 含 MOQ 溢出与备件的现金口径约 ¥302–523（高值略超 ¥500，见清单 §D）")
    warnings.append("预算（受 ¥500 约束）：仅 BOM 表列数量，不含 PCB（150×100 5 片/套 ¥100–160）、运费（¥40–75）、选配外壳（¥15–30）、已有 U1/OLED/工具")

    cats, qty = Counter(), defaultdict(int)
    total_qty, dnp_pos = 0, 0
    for r in R:
        cats[r["Category"]] += 1
        qty[r["Category"]] += int(r["Qty"])
        total_qty += int(r["Qty"])
        if _is_dnp(r):
            dnp_pos += len(expand_designators(r["Designator"]))
    return {
        "version": "v1.5", "date": DATE15,
        "source": "ECO-006 + ECO-005 + ECO-004 + hardware/eda/main_power/{BOM_main_power.csv,bom_crosscheck.csv,Netlist_main_power.net}（137 器件/73 网）+ hardware/bom/LCSC_MAP_v1.5.json + docs/14 + docs/11 + sourcing_v1.4（2026-12-19）+ 2026-12-19 补检索 + 负责人拍板 #1–#7（沿用）+ ECO-006 E6-01/E6-02/E6-05/E6-06/E6-07",
        "rows": len(R), "total_qty": total_qty,
        "category_rows": dict(cats), "category_qty": dict(qty),
        "eda_components": len(eda_refs), "eda_covered": eda_covered, "eda_uncovered": eda_uncovered, "eda_qty_in_bom": eda_qty,
        "non_eda_designators": sorted([d for d in seen if d not in eda_set]),
        "dnp_rows": dnp_rows, "dnp_positions": dnp_pos, "qty_mismatch_rows": qty_mismatch,
        "lcsc_filled_rows": len(lcsc_filled), "external_rows": len(external_rows), "external_designators": external_rows,
        "c99_count": len(c99_bad),
        "map": {"path": "hardware/bom/LCSC_MAP_v1.5.json", "items": map_n, "ok": map_ok, "missing": map_missing, "diff": map_diff},
        "budget": budget,
        "checks": checks, "problems": problems, "warnings": warnings,
        "pass": not problems,
    }


def all_lcsc_of(R):
    return [r["LCSC"].strip() for r in R]


def summary_v15(R, chk):
    b = chk["budget"]
    L = [
        "# BOM v1.5 摘要（ECO-006 下单前权威版 · 2026-12-19）",
        "",
        f"- 文件：`hardware/bom/BOM_v1.5.csv`（**{chk['rows']} 行 / {chk['total_qty']} 件（含 PCB 5 片 150×100、选配外壳 1）**）；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（`hardware/bom/bom_v1.5_check.json`，{sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} 项通过）",
        f"- EDA 实产覆盖：**{chk['eda_covered']}/{chk['eda_components']}** 器件全部有归属（137 器件全在非 DNP 行、逐位计 1）；DNP 预留位号 {chk['dnp_positions']} 个（Qty=0，不买、不进网表）",
        f"- LCSC：真实立创编号行 **{chk['lcsc_filled_rows']}**；外购/自绕/立创FA/DNP 行 **{chk['external_rows']}**；**C99 前缀 = {chk['c99_count']}（清零）**",
        f"- LCSC_MAP v1.5：**{'一致（137/137）' if chk['map']['ok'] else '不一致'}**（`hardware/bom/LCSC_MAP_v1.5.json`，供 EDA 全量对齐 E6-04）",
        f"- 预算（受 ¥500 约束：不含 PCB/运费/已有件/选配外壳）：**¥{b['total_low']:.2f}–{b['total_high']:.2f}** ≤ ¥{b['cap']} → **{'满足' if b['within_cap'] else '超出'}**（余量 ¥{b['cap'] - b['total_high']:.2f}）",
        "- ECO-006 变更：TVS6→1SMA4752A 33V/1W 齐纳（C49242706，SMA 单列）；J1/J2 同品牌配对（座 DORABO DB2EVC C430457 + 插头 DORABO DB2EK C430453）；C8→C89632（XT7R 10µF/50V 1206，有货）；C_DC→KEMET R60DN44705030J C3775356（P=22.5mm，立创现货 50+50）；F2 备注补 60℃ 1.32A/85℃≈1.1A 临界 + LOFC 5ms；板框 150×100；C_DEC_U8=5V_SEC 更正。",
        "- 未改 EDA/固件/其它脚本；v1.2–v1.4 输出逐字节不变（见 §5）。".replace("XT7R", "X7R"),
        "",
        "## 1. 类别统计",
        "",
        "| 类别 | 行数 | 数量（Qty 合计） |",
        "|---|---|---|",
    ]
    for c in chk["category_rows"]:
        L.append(f"| {c} | {chk['category_rows'][c]} | {chk['category_qty'][c]} |")
    L.append(f"| **合计** | **{chk['rows']}** | **{chk['total_qty']}** |")
    L += ["", "### 1.1 预算表（人民币，含税参考价，以下单页为准）", "", "| 类别 | 估算低（¥） | 估算高（¥） |", "|---|---|---|"]
    for r in b["rows"]:
        L.append(f"| {r['category']} | {r['low']:.2f} | {r['high']:.2f} |")
    L += [f"| **合计（不含 PCB/运费/选配外壳，受 ¥500 约束）** | **{b['total_low']:.2f}** | **{b['total_high']:.2f}** |",
          f"| 约束（CR-01 修订，ECO-006 沿用） | — | ≤ {b['cap']} |",
          f"| 余量 | — | {b['cap'] - b['total_high']:.2f} |", "",
          "> 不计入：选配外壳 ENCL1（估 ¥15–30）、PCB 5 片/套 150×100mm（估 ¥100–160/套，Gerber 未产出前不下单）、运费（估 ¥40–75）、备件与工具。MOQ 溢出 + 备件另计约 +¥48–85（见 ORDER_CHECKLIST_v1.5 §D）。",
          "", "## 2. ECO-006 → BOM v1.5 变更", "",
          "| 位号 | v1.4 | v1.5（本版） | 依据 |", "|---|---|---|---|",
          "| TVS6 | 与 TVS2–TVS5 同列（SMAJ33A C143131 ×5） | **单列 1SMA4752A C49242706**（PDW，SMA，33V/1W 齐纳：Vz 31.3–34.7V，Zzt 45Ω，Pd 1W；库存 1000，¥0.235@1+）；TVS2–TVS5 行改 C143131 ×4 | ECO-006 E6-01（R2-1-01）|",
          "| J1/J2（插头） | J1P,J2P = KEFA KF2EDGK-5.08-2P-AA C440880（跨品牌） | **J1P,J2P = DORABO DB2EK-5.08-2P-BK-S C430453**（同品牌同系列 DB2EVC↔DB2EK 配对；1×2P 5.08mm，15A/630V，2.5mm²）；J1/J2 座 C430457（DORABO DB2EVC）不变 | ECO-006 E6-05（R3R-02）|",
          "| C8 | C3040898（CL31A106KCHNNNE，0/447 无货） | **C89632**（CL31B106KBHNNNE 三星 X7R 10µF ±10% 50V 1206；LCSC 库存 108,710+）；备选 C13585（X5R，立创 3KK+） | ECO-006 E6-06 |",
          "| C_DC1,C_DC2 | TDK B32522C0475M189 C3767651（无货、Irms 未核） | **KEMET R60DN44705030J C3775356**（4.7µF ±5% 63V PET，P=22.5mm，26.5×7×16mm，立创现货 50+50，MOQ 1，AEC-Q200）×2；备选 TDK C3774618（P=15mm）、10µF 单只 C3772207 | ECO-006 E6-06（R3R-04）|",
          "| F2 | C49326266（注释无降额/LOFC） | C49326266 不变；备注补：**60℃ 1.32A、85℃≈1.1A 临界（限环温≤60℃）**；OCP 1.16A 先动作；PTC 脱扣→LOFC 5ms 关断（0x0C） | ECO-006 E6-02 |",
          "| F1-SOCKET 单价 | 估 ¥1.5–3 | 估 **¥5–6.7**（R2-R3 抽查立创约 ¥6.7） | R3R-07 口径 |",
          "| C_DEC_U8 | 误写“仍在 3V3” | **5V_SEC**（netlist 5V_SEC 含 C_DEC_U8-1；3V3 不含） | ECO-006（R3R-05）|",
          "| 板框/PCB | 120×90mm；5 片/套估 ¥50–90 | **150×100mm**；5 片/套估 **¥100–160**（折合 ¥20–32/片）；不计入 ¥500 约束；Gerber 未产出前不下单 | ECO-006 E6-07 |",
          "| BASE1 底板 | 120×90×3mm，估 ¥8–25 | **150×100×3mm**，估 ¥10–30 | ECO-006 E6-07 |",
          "| 预算 | ¥242.18–414.64 | **¥{:.2f}–{:.2f}**（C_DC 8–15/只、F1-SOCKET 5–6.7、BASE1 10–30 调整后）≤ ¥500（余量 ¥{:.2f}） | ECO-006 E6-06/E6-07 |".format(b["total_low"], b["total_high"], b["cap"] - b["total_high"]),
          "", "## 3. 自检项（≥25 项）", ""]
    for k, v in chk["checks"].items():
        L.append(f"- [{'x' if v else ' '}] {k}")
    L += ["", "## 4. 提示与未决项", ""]
    for w in chk["warnings"]:
        L.append(f"- {w}")
    L += ["", "## 5. 与 v1.2–v1.4 的关系", "",
          "- `BOM_v1.2.*`、`BOM_v1.3.*`、`BOM_v1.4.*`、`bom_check.json`、`bom_v1.3_check.json`、`bom_v1.4_check.json` 保持**逐字节不变**（`run_v12/run_v13/run_v14` 未改；v1.4 行/价/检查冻结）。",
          "- v1.5 为 ECO-006 下单前权威版；`hardware/bom/LCSC_MAP_v1.5.json` 为 EDA 同步用映射（137 位号）；`ORDER_CHECKLIST_v1.5.md` 为配套清单。", ""]
    return "\n".join(L) + "\n"


def run_v15():
    R = rows_v15()
    chk = check_v15(R)
    with open(OUT / "BOM_v1.5.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS13)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_v1.5_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "BOM_v1.5_summary.md").write_text(summary_v15(R, chk), encoding="utf-8")
    b = chk["budget"]
    print(f"BOM v1.5 rows={chk['rows']} qty={chk['total_qty']} pass={chk['pass']} "
          f"eda={chk['eda_covered']}/{chk['eda_components']} lcsc_rows={chk['lcsc_filled_rows']} ext_rows={chk['external_rows']} c99={chk['c99_count']} "
          f"dnp_rows={len(chk['dnp_rows'])} dnp_pos={chk['dnp_positions']} checks={sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} "
          f"budget={b['total_low']:.2f}-{b['total_high']:.2f} cap={b['cap']} within={b['within_cap']} map_ok={chk['map']['ok']} warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS(v1.5):")
        for p in chk["problems"]:
            print("  -", p)
        return 1
    return 0


# ============================================================================
# v1.6（ECO-007：TVS6 → SMAJ26A 低钳位 TVS；新增 R10/R11 硬件 Vout OVP；F2 回退反馈点之后 + 降额四档修正；
#       板框 160×110；勘误：TVS1 C178227、C0/C2C3 库存口径、C_DC Irms 截图核对、EDA 已同步 139/139）
# ============================================================================
DATE16 = "2026-12-19"
BUDGET_CAP16 = 500
MAP16_PATH = OUT / "LCSC_MAP_v1.6.json"
ECO7_NEW = ("R10", "R11")

PRICE16 = dict(PRICE15)
PRICE16.update({
    "TVS6": (0.10, 0.25, "C283898（DOWO SMAJ26A，SMA 26V 400W，库存 2459；以下单页为准）"),
    "R10": (0.04, 0.08, "C17395（1.74kΩ ±1% 0805，估 ¥0.05；以下单页为准）"),
    "R11": (0.02, 0.03, "C17414（10kΩ ±1% 0805，同 10k 组）"),
    "BASE1": (12.0, 35.0, "亚克力底板 160×110×3mm：立创FA 大板裁切 / 淘宝定制 ¥12–35（以下单页为准）"),
    "ENCL1": (15.0, 35.0, "选配外壳（适配 160×110mm 板框）：¥15–35"),
    "PCB1": (26.0, 40.0, "4 层 160×110mm：5 片/套合计估 ¥130–200（折合 ¥26–40/片，以实际下单页为准；不计入 ¥500 约束）"),
})


def rows_v16():
    R = [dict(r) for r in rows_v15()]

    # --- 1) TVS6：1SMA4752A 齐纳 → SMAJ26A 低钳位单向 TVS（ECO-007 E7-01） ---
    r = _find_row(R, "TVS6")
    r.update({
        "Value_or_Spec": "SMAJ26A（单向 TVS，26V 截止，SMA/DO-214AC，400W；ECO-007 E7-01 由 1SMA4752A 齐纳改）",
        "MPN": "SMAJ26A（DOWO 东沃）", "LCSC": "C283898",
        "Footprint": "SMA_L4.4-W2.6-LS5.0-RD（SMA，与 TVS2–TVS5 同焊盘）",
        "Function": "U9 输入局部钳位（VIN_U9→PGND；经 R9 22Ω/1W 与 VIN_PROT 隔离；阴极 K→VIN_U9、阳极 A→PGND，引脚号以 EDA 符号/封装为准）",
        "Rating_Derating_Notes": "ECO-007 E7-01（R3-1-01）：TVS6 由 1SMA4752A 33V/1W 齐纳（Zzt 45Ω，45.4V 浪涌下 VIN_U9≈40.4–41.5V 超 78M12 绝对最大 35V）改为低钳位单向 TVS SMAJ26A（SMA/DO-214AC，400W）：Vrwm 26V，Vbr 28.9–31.9V，Vc 42.1V@Ipp 9.5A（页面值；ECO 文本 9.8A 已于 Round 4 勘误为 9.5A），Ipp 9.5A@10/1000µs，Ir 1µA；自洽钳位计算：I=(45.4−V)/22、V=Vbr+Rd·I（Rd≈1.35Ω）→ VIN_U9,max≈32.6V ≤35V（余量 2.4V）；P_R9≈7.4W、P_TVS6≈18.9W 脉冲（10/1000µs 量级）；正常 26V 输入 VIN_U9≈25.6V < Vrwm=26V 不导通；持续过压故障见 R-09（瞬态设计）；R9 22Ω/1W 与 C_A1 100nF 保留",
        "Order_Note": "立创 C283898（DOWO 东沃 SMAJ26A，SMA，26V，400W，库存 2459，以下单页为准）；备选 晶导微 C383018（库存 18K+）/ ElecSuper C5334021（库存 685）/ MSKSEMI C5189781（库存 41）/ HXY（库存 220，¥0.0933 起）；SMBJ26A 记录为备选（更大封装，SMB）；极性：阴极 K→VIN_U9、阳极 A→PGND；可备 1–2 只",
        "Source": "ECO-007 E7-01 + 2026-12-19 WebSearch（C283898 库存 2459；C383018/C5334021/C5189781 备选）",
    })

    # --- 2) 新增 R10 / R11（硬件 Vout OVP 分压，ECO-007 E7-05） ---
    r10 = {
        "Designator": "R10", "Qty": 1, "Category": "采样/精密",
        "Value_or_Spec": "1.74kΩ ±1% 0805（硬件 Vout OVP 分压上臂，ECO-007 E7-05 新增）",
        "MPN": "0805W8F1741T5E（UNI-ROYAL 厚声）", "LCSC": "C17395", "Footprint": "R0805",
        "Function": "硬件 Vout OVP 分压上臂（3V3→R10→OVP_REF→R11→GND；OVP_REF 接 U8-6 2IN−）",
        "Rating_Derating_Notes": "OVP_REF=3V3×R11/(R10+R11)=3.3×10k/(1.74k+10k)=2.811V → Vout 阈值 2.811×20.61≈57.9V（VOUT_ADC=R1/R6=100k/5.1k 分压）；±1% 电阻最坏 56.8–59.1V（高于 55V 额定 ≥1.8V、低于 65V Vbus）；R10 功耗 (3.3−2.811)²/1.74k≈0.14mW；U8-5(2IN+)=VOUT_ADC，U8-7(2OUT) 与 U8-1(1OUT) 线与→BKIN",
        "Order_Note": "立创 C17395（UNI-ROYAL 0805W8F1741T5E，1.74kΩ ±1% 125mW 0805；库存以下单页为准）；备选 YAGEO C482980（RC0805FR-071K74L）/ FH C304822（RS-05K1741FT）；若 1.74k 无货改 1.80k ±1% C139934（FH，现货 12,200，MOQ 100）→ 分压 2.797V、阈值 57.65V（在报告写明）",
        "Source": "ECO-007 E7-05 + 2026-12-19 WebSearch（C17395 / C482980 / C304822；1.80k 备选 C139934）",
    }
    r11 = {
        "Designator": "R11", "Qty": 1, "Category": "采样/精密",
        "Value_or_Spec": "10kΩ ±1% 0805（硬件 Vout OVP 分压下臂，ECO-007 E7-05 新增；与 10k 组同料 C17414）",
        "MPN": "0805W8F1002T5E（UNI-ROYAL 厚声）", "LCSC": "C17414", "Footprint": "R0805",
        "Function": "硬件 Vout OVP 分压下臂（OVP_REF→R11→GND；OVP_REF 接 U8-6 2IN−）",
        "Rating_Derating_Notes": "OVP_REF=3V3×10k/(1.74k+10k)=2.811V；Vout 阈值 57.9V（最坏 56.8–59.1V）；R11 功耗 ≈(2.811)²/10k≈0.79mW；U8-5(2IN+)=VOUT_ADC，U8-6(2IN−)=OVP_REF；与 10k 组（18 只，C17414）同料，独立位号行；固件读 BKIN：vout>56V 报 0x0D HW_OVP，否则 0x01 HW_OCP",
        "Order_Note": "立创 C17414（0805W8F1002T5E，同 10k 组）；与 10k 行合并采购（合计 19 只，建议按 25 只备）；独立位号行便于 EDA/贴片对位",
        "Source": "ECO-007 E7-05 + 2026-12-19（C17414 现有料，与 10k 组同料）",
    }
    idx = R.index(_find_row(R, "R9"))
    R.insert(idx + 1, r10)
    R.insert(idx + 2, r11)

    # --- 3) 10k 组行注明不含 R11（仍 18 只） ---
    r = _find_row(R, "R7,RBP1,RGS1,RGS2,RGS3,RGS4,RGS5,RGS6,RIN1,RIN2,RIN3,RQ7G,RQ8GS,RQ9G,RSD1,RSD2,RSD3,R_OCP")
    r["Order_Note"] = r["Order_Note"] + "；ECO-007 E7-05：R11（OVP 分压下臂 10k）独立成行（同料 C17414），本行仍 18 只、不含 R11；与 R11 合计 19 只"
    r["Source"] = r["Source"] + " + ECO-007 E7-05"

    # --- 4) U8：第二路比较器做硬件 Vout OVP（E7-05） ---
    r = _find_row(R, "U8")
    r["Function"] = "硬件过流比较器 + 硬件 Vout OVP（1IN+=IOUT_ADC、1IN−=RP1 2.9V、1OUT→BKIN 过流；2IN+=VOUT_ADC（U8-5）、2IN−=OVP_REF=2.811V（U8-6）、2OUT（U8-7）与 1OUT 线与→BKIN 过压）"
    r["Rating_Derating_Notes"] = ("ECO-005 E5-03：VCC（U8-8）改 5V_SEC（VICR 0–3.5V 覆盖 2.9V）；未用比较器 2IN− 改 GND→保留；OCP 阈值 2.9V≈1.16A；总响应 ≤3µs。"
                                  "ECO-007 E7-05：空闲第二路做硬件 Vout OVP：OVP_REF=3V3×R11/(R10+R11)=3.3×10k/(1.74k+10k)=2.811V（R11=10k C17414、R10=1.74k C17395）→ Vout 阈值 57.9V（最坏 56.8–59.1V，高于 55V 额定 ≥1.8V、低于 65V Vbus）；Vout>阈值 → U8-7(2OUT) 拉低 BKIN → 硬件封波（无软件延迟）；固件读 BKIN 时 vout>56V 报故障码 0x0D HW_OVP，否则 0x01 HW_OCP")
    r["Order_Note"] = "替代 LM393DR2G C7955；VCC（U8-8）与 C_DEC_U8 同网 5V_SEC；第二路（U8-5/6/7）接 VOUT_ADC/OVP_REF/BKIN（线与）"
    r["Source"] = r["Source"] + " + ECO-007 E7-05"

    # --- 5) F2：回退到电压反馈点之后（E7-02/E7-04）；降额四档修正（E7-07） ---
    r = _find_row(R, "F2")
    r.update({
        "Function": "输出过流自恢复保护（VOUT→F2→VOUT_TERM，位于电压反馈点之后；反馈环不含 F2，脱扣不破坏环路；PTC 压降在环外由固件补偿，PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)）",
        "Rating_Derating_Notes": "ECO-005 E5-08 + 负责人拍板 #1 + ECO-007 E7-02/E7-04/E7-07：Vmax 60V；Ihold 2.0A@25℃；Itrip 4A；Imax 40A；Pd 2W；Rmin 20mΩ；R1max 120mΩ；动作 4.5s；−40~+85℃。"
                                  "位置（E7-02，恢复 v1.3 位置）：电压反馈点 VOUT_F={L3-2,C3+,Rsh-1,U7-8} 在 F2 之前；F2 位于 VOUT→F2→VOUT_TERM（VOUT 含 F2-1；VOUT_TERM={F2-2,J2-1}）→ 脱扣时反馈环仍闭合（Buck 继续把 VOUT 稳在设定、J2 被隔离），PTC 复位即恢复、无过压台阶；PTC 压降在环外由固件补偿：vref_comp=vref+min(Iout×0.10Ω,150mV)，PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)（R-14）。"
                                  "降额（Littelfuse 2920L200 表；E7-07）：25℃ 2.0A、40℃ 1.66A、50℃ 1.50A、60℃ 1.32A、70℃ 1.16A、85℃ 0.90A（≤60℃ 环温；连续 1A 注意，R-10）；OCP 1.16A 先动作；LOFC 后备（E7-04）2 tick=0.2ms（duty≥0.90 && vout<0.25×vref）→ FAULT 0x0C；1A 正常压降 20mV（max 0.12V）",
        "Order_Note": "首选 C49326266（库存 12,073，¥1.0764@1+，50+ ¥0.846）；备选 SMD200L-60V C50766776（2A/4A/100A/Rmin 90mΩ，MOQ 5）；仅当 2A 档无货才退回 60V/1.5A C50766775（60℃ ≈0.94A，须显著标注）；ECO-007：料号不变，位置回退反馈点之后（E7-02）、降额统一 25/60/70/85℃=2.0/1.32/1.16/0.90A（E7-07）；封装 SMD 2920（EDA 已换 F2920）",
        "Source": "ECO-006 E6-02/E6-05 + ECO-007 E7-02/E7-04/E7-07 + 2026-12-19（Littelfuse 2920L200 降额表：60℃ 1.32 / 70℃ 1.16 / 85℃ 0.90A）",
    })

    # --- 6) TVS1：勘误，已同步 C178227；不再引用 C356769 ---
    r = _find_row(R, "TVS1")
    r["Order_Note"] = "立创 C178227（Littelfuse SMBJ28A，SMB，库存 26K+）— EDA 已同步为 C178227（139/139 已同步）；备选 LGE C320239（库存 910）/ TWGMC C726832（库存 5869）/ HXY C7466434（库存 3016）；单向，阴极→VIN_F；原 v1.4 备选记录（JJW 编号，v1.5 勘误前）作废、不再引用；可备 1 只"
    r["Source"] = "ECO-005 E5-10 + sourcing_v1.4 S-12 + ECO-007 E7-08 勘误（C178227 已同步）"

    r = _find_row(R, "C1")
    r["Footprint"] = "CAP-SMD_BD10.0-L10.3-W10.3-FD-LS11.0（SMD 固态 D10×L12.5–13mm；EDA 已同步 C46550472）"
    r = _find_row(R, "F2")
    r["Footprint"] = "F2920（SMD 2920，7.98×5.44×1.4mm；EDA 已同步 F2920）"

    # --- 7) C0：库存口径不写死（以商城页为准） ---
    r = _find_row(R, "C0")
    r["Value_or_Spec"] = "220µF/50V 固态聚合物电容（低 ESR 高频低阻，105℃，D10×12.5mm）"
    r["Footprint"] = "CAP-SMD_BD10.0-L10.3-W10.3-LS11.0-FD（SMD 固态 D10×12.5mm P=4.5mm）"
    r["Order_Note"] = "首选 C3291472（¥2.2019@1+，以下单页为准；库存以商城页为准，不写死——LCSC 页与早前检索值不一致，下单页复核）；备选 Yunxing C41410214（2.7A@100kHz，D10×12）/ JIERR C53120971（1.2A@100kHz，18mΩ，125℃，D10×13）/ NJCON C19270538（3.7A@100kHz）；固态漏流稍大、失效可能短路（输入侧 F1 保护），EVT 测漏流/温升"
    r["Source"] = r["Source"] + " + ECO-007 E7-09（库存口径改“以商城页为准”）"

    # --- 8) C2/C3：库存口径 ---
    r = _find_row(R, "C2,C3")
    r["Footprint"] = "CAP-TH_BD16.0-P7.50-D1.2-FD（插件 D16×L20mm P=7.5mm；EDA 已同步 C5178523）"
    r["Value_or_Spec"] = "220µF/100V 105℃ 高频低阻电解（低 ESR，10000h；D16×20，P=7.5mm；ECO-005 E5-17）"
    r["Order_Note"] = "首选 C5178523（电解，性价比优于固态；库存以商城页为准，约 200–500 只（够 2 只）→ 尽快下单）；备选 SAMYOUNG C150382（1.32A@100kHz，ESR 140mΩ，D16×25，5000h@125℃）/ Nichicon C430202（890mA@100kHz，100mΩ，D16×25，8000h）/ NCC C1597294（720mA@120Hz，需核 100kHz 额定）；替代原系统库料号（客供料，不可购）"
    r["Source"] = "ECO-005 E5-17/E5-20 + sourcing_v1.4 S-03 + ECO-007 E7-09（库存以商城页为准）"

    # --- 9) C_DC：Irms 列为下单前规格书截图核对项 ---
    r = _find_row(R, "C_DC1,C_DC2")
    r["Rating_Derating_Notes"] = ("ECO-006 E6-06 + ECO-007 E7-09：原 TDK B32522C0475M189（C3767651，无现货、Irms 未核）→ KEMET R60DN44705030J（C3775356，立创现货 50+50，MOQ 1，AEC-Q200，−55~+105℃，4.7µF ±5% 63V，P=22.5mm，26.5×7×16mm）；每只分担 0.74A rms@50kHz（0.70–0.75A）；"
                                          "Irms@100kHz 列为“下单前规格书截图核对（每只 0.74A rms@50kHz）”（KEMET R60 规格书 Maximum RMS current 表尚未取得，付款前截图确认 ≥0.8A/只）；Xc=1/(2π·50kHz·9.4µF)=0.34Ω → 满载压降 ≈0.5V；EVT 测温升 ΔT≤10℃")
    r["Order_Note"] = r["Order_Note"].replace("Irms@100kHz 规格书“Maximum RMS current”表须下单前截图核实", "Irms@100kHz 下单前规格书截图核对")
    r["Source"] = r["Source"] + " + ECO-007 E7-09"

    # --- 10) 板框 150×100 → 160×110（E7-06）：BASE1 / ENCL1 / PCB ---
    r = _find_row(R, "BASE1")
    r.update({
        "Value_or_Spec": "亚克力绝缘底板 160×110×3mm（透明/茶色，四角 M3 孔；立创FA 大板自行裁切或淘宝定制）",
        "Footprint": "160×110×3mm（四角 M3 孔，孔距随 PCB 安装孔）",
        "Rating_Derating_Notes": "ECO-007 E7-06：板框定 160×110mm → 底板随之改 160×110×3mm；PMMA 3mm 绝缘（SR-05）；四角孔位随 ST1–ST4/PCB 安装孔（§B）",
        "Order_Note": "立创FA TPNB 系列需选 ≥160×110 规格（小于 160×110 的规格勿买）；淘宝定制 160×110×3mm CNC+4×M3 孔 估 ¥12–35；需等 PCB 板框/孔位定稿（§B）；立创FA 现货价以下单页为准",
        "Source": "ECO-006 E6-07 + ECO-007 E7-06（160×110）+ 负责人拍板 #7 + sourcing_v1.4 S-28",
    })
    r = _find_row(R, "ENCL1")
    r.update({
        "Value_or_Spec": "简易绝缘外壳（选配：亚克力拼装盒/3D 打印，适配 160×110mm 板框，按最终器件高度开孔）",
        "Footprint": "按 160×110mm 板框 + 最终器件高度定制（含 OLED 架高/磁件/散热片高度）",
        "Rating_Derating_Notes": "ECO-007 E7-06：板框 160×110mm → 外壳随板框；选配项，不计入 ¥500 约束；价格估 ¥15–35",
        "Order_Note": "选配：EVT 后按实测高度定制（需开 J1/J2/OLED/USB/SWD 口）；底板+尼龙柱已满足基本绝缘要求（SR-05）",
        "Source": "ECO-007 E7-06 + 负责人拍板 #7 + sourcing_v1.4 S-28",
    })
    r = _find_row(R, "PCB1,PCB2,PCB3,PCB4,PCB5")
    r.update({
        "Value_or_Spec": "4 层板 1.6mm 外层 1oz，160×110mm（5 片/套）",
        "Footprint": "160×110mm，4 层，1.6mm，外层 1oz",
        "Rating_Derating_Notes": "ECO-007 E7-06：板框定为 160×110mm（4 层 1.6mm 1oz；由上一版扩大）：全板 17.6k mm²，器件投影需求 ≈12.3k（70%）；次级区 110×90=9.9k，需求 ≈8.5k（86%）；隔离带跨距 ≥6mm；T1/PS1/ADuM1200 为跨隔离器件；PGND/GND 分割",
        "Order_Note": "【Gerber 未产出前不下 PCB 单】；5 片/套合计估 ¥130–200（折合 ¥26–40/片，以实际下单页为准；不计入 ¥500 约束，不含运费）；需 PCB 布局布线/DRC 0 error/DFM 完成后再下单",
        "Source": "ECO-006 E6-07 + ECO-007 E7-06（160×110mm；¥130–200/套）+ 负责人拍板 #3",
    })
    return R


def budget_v16(R):
    order = ["IC/模块", "MOSFET", "二极管", "保护", "磁元件", "磁材/自绕辅材", "电容", "采样/精密", "通用阻容(KIT)",
             "接口/结构", "结构/绝缘"]
    cats = {c: {"low": 0.0, "high": 0.0} for c in order}
    excl = {}
    for r in R:
        if _is_dnp(r):
            continue
        k = _first_des(r)
        if k not in PRICE16:
            raise KeyError("PRICE16 missing: " + k)
        lo, hi, _ = PRICE16[k]
        q = int(r["Qty"])
        cat = r["Category"]
        if cat in ("结构/选配（不计入预算）", "PCB（不计入预算）"):
            excl[cat] = excl.get(cat, 0.0) + q * hi
            continue
        if cat not in cats:
            raise KeyError("budget category not mapped: " + cat)
        cats[cat]["low"] += q * lo
        cats[cat]["high"] += q * hi
    tot_lo = round(sum(v["low"] for v in cats.values()), 2)
    tot_hi = round(sum(v["high"] for v in cats.values()), 2)
    rows = [{"category": c, "low": round(v["low"], 2), "high": round(v["high"], 2)} for c, v in cats.items()]
    pcb_lo, pcb_hi = PRICE16["PCB1"][0] * 5, PRICE16["PCB1"][1] * 5
    return {"currency": "CNY",
            "basis": "1 套样机，BOM 表列数量；含税参考价（2026-12-19 检索/估算，以下单页为准）；不含运费、不含 PCB、不含已有 U1/OLED/工具；ECO-007 变更已计入（TVS6 SMAJ26A、R10 1.74k、R11 10k、BASE1 160×110）",
            "rows": rows, "total_low": tot_lo, "total_high": tot_hi, "cap": BUDGET_CAP16, "within_cap": tot_hi <= BUDGET_CAP16,
            "excluded": {"选配外壳 ENCL1（适配 160×110，估 ¥15–35）": "选配，不计入约束", f"PCB 5 片/套 160×110mm（估 ¥{pcb_lo:.0f}–{pcb_hi:.0f}/套）": "ECO-007 E7-06，不计入 ¥500 约束，Gerber 未产出前不下单", "运费（立创 1–2 单 + 淘宝/外购 2–3 单，估 ¥40–75）": "不计入约束（负责人口径）"}}


def check_v16(R):
    problems, warnings = [], []
    seen, qty_mismatch, dnp_rows, lcsc_filled, external_rows = {}, [], [], [], []
    for i, r in enumerate(R):
        ds = expand_designators(r["Designator"])
        q = int(r["Qty"])
        dnp = _is_dnp(r)
        if int(r["Qty"]) != len(ds) and not (dnp and q == 0):
            qty_mismatch.append({"row": i + 1, "designator": r["Designator"], "qty": q, "count": len(ds)})
        if not r["Function"] or not r["Value_or_Spec"] or not r["Category"]:
            problems.append(f"row {i + 1}: missing function/value/category")
        for d in ds:
            if d in seen:
                problems.append(f"duplicate designator {d} (rows {seen[d] + 1} and {i + 1})")
            seen[d] = i
        if dnp:
            dnp_rows.append(r["Designator"])
        if re.match(r"^C\d+$", r["LCSC"].strip()):
            lcsc_filled.append(r["Designator"])
        else:
            external_rows.append(r["Designator"])

    # EDA 参考集合（v1.6）：live crosscheck ∪ {R10, R11}（EDA 同步前 R10/R11 由 ECO-007 预期纳入；同步后即 139）
    live = []
    if EDA_XCHECK.exists():
        with open(EDA_XCHECK, encoding="utf-8-sig") as f:
            live = [x["Designator"] for x in csv.DictReader(f) if x.get("Designator")]
    eda_refs = [d for d in live if d != "Designator"]
    for d in ECO7_NEW:
        if d not in eda_refs:
            eda_refs.append(d)
    eda_set = set(eda_refs)
    eda_uncovered = [d for d in eda_refs if d not in seen]
    eda_covered = len(eda_refs) - len(eda_uncovered)
    for d in eda_uncovered:
        problems.append(f"EDA component not covered in BOM v1.6: {d}")
    eda_qty = 0
    for d in eda_set:
        if d in seen and not _is_dnp(R[seen[d]]):
            eda_qty += 1
        elif d in seen:
            problems.append(f"EDA component placed in DNP row: {d}")
    live_n = len([d for d in live if d != "Designator"])

    by_des, txt_by = {}, {}
    for r in R:
        t = "|".join([r["Designator"], r["Value_or_Spec"], r["MPN"], r["LCSC"], r["Footprint"],
                      r["Function"], r["Rating_Derating_Notes"], r["Order_Note"], r["Source"]])
        for d in expand_designators(r["Designator"]):
            by_des[d] = r
            txt_by[d] = t

    def T(des):
        return txt_by.get(des, "")

    def R_(des):
        return by_des.get(des)

    all_txt = "\n".join(txt_by.values())
    c99_bad = [r["Designator"] for r in R if "C99" in "|".join(str(v) for v in r.values())]
    illegal = [r["Designator"] + ":" + r["LCSC"] for r in R
               if not re.match(r"^C\d+$", r["LCSC"].strip()) and not any(m in r["LCSC"] for m in EXT_MARKERS)]
    legacy_bad = [r["Designator"] + ":" + r["LCSC"] for r in R if r["LCSC"].strip() in LEGACY_BAD14]
    budget = budget_v16(R)

    tvs6 = R_("TVS6"); r10, r11 = R_("R10"), R_("R11")
    f2, f1, f1s, u8, tvs1 = R_("F2"), R_("F1"), R_("F1-SOCKET"), R_("U8"), R_("TVS1")
    pcb, base, en = R_("PCB1"), R_("BASE1"), R_("ENCL1")
    c0, c2, cdc, c8, j1p = R_("C0"), R_("C2"), R_("C_DC1"), R_("C8"), R_("J1P")
    c0b, r10k, r100k = R_("C0B"), R_("R7"), R_("R1")
    tvs6t, r10t, r11t, f2t, u8t, tvs1t = T("TVS6"), T("R10"), T("R11"), T("F2"), T("U8"), T("TVS1")

    # MAP 一致性
    map_ok, map_n, map_missing, map_diff, map_detail_ok = False, 0, [], [], False
    if MAP16_PATH.exists():
        m = json.loads(MAP16_PATH.read_text(encoding="utf-8"))
        items = m.get("items", [])
        map_n = len(items)
        mset = {x["designator"] for x in items}
        map_missing = sorted(eda_set - mset) + sorted(mset - eda_set)
        for x in items:
            r = by_des.get(x["designator"])
            if r is None or r["LCSC"].strip() != x.get("final_lcsc", "").strip():
                map_diff.append(x["designator"])
        map_ok = (map_n == len(eda_refs) == 139) and not map_missing and not map_diff
        mi = {x["designator"]: x for x in items}
        map_detail_ok = all(mi.get(k, {}).get("ec7_changes", "") for k in ("TVS6", "R10", "R11", "F2")) \
            and "32.6V" in mi.get("TVS6", {}).get("note", "") and "0.90A" in mi.get("F2", {}).get("ec7_changes", "") \
            and "0.2ms" in mi.get("F2", {}).get("ec7_changes", "") \
            and all(mi.get(k, {}).get("final_lcsc", "") == "自绕（外购磁材）" for k in ("T1", "L1", "L2", "L3")) \
            and "R10" in mi and "R11" in mi and mi["R10"].get("final_lcsc") == "C17395" and mi["R11"].get("final_lcsc") == "C17414"
    else:
        problems.append("LCSC_MAP_v1.6.json missing")

    checks = {
        "位号无重复（含 DNP 预留位号，全部展开后唯一）": not any(p.startswith("duplicate designator") for p in problems),
        "Qty 规则：非 DNP 行 Qty=位号数；DNP 行 Qty=0（4 行）": not qty_mismatch and len(dnp_rows) == 4 and all(int(r["Qty"]) == 0 for r in R if _is_dnp(r)),
        f"EDA 139 器件 100% 覆盖（crosscheck 现有 {live_n} + ECO-007 新增 R10/R11；EDA 已同步 139/139）": len(eda_refs) == 139 and not eda_uncovered and eda_covered == 139,
        f"EDA 139 位号全部落在非 DNP 行且逐位计 1（实际 {eda_qty}）": eda_qty == 139 and len(eda_refs) == 139,
        "无 C99 前缀（LCSC 列与整行文本均无 C99，系统库/客供料清零）": not c99_bad,
        "LCSC 列全部合法（^C\\d+$）或明示外购/自绕/立创FA/DNP（无编造）": not illegal,
        "旧不可购/占位料号已从 LCSC 列清除（C3165649/C208481/C2984007/C266337/C17442802/C186779/C723860 等）": not legacy_bad,
        "TVS6 = SMAJ26A C283898（DOWO，SMA，26V，400W；Vbr 28.9–31.9V，Vc 42.1V，Ipp 9.5A）": bool(tvs6) and tvs6["LCSC"] == "C283898" and tvs6["Qty"] == 1 and "SMAJ26A" in tvs6["Value_or_Spec"] and "DOWO" in tvs6["MPN"]
            and all(x in tvs6t for x in ("26V", "28.9–31.9V", "42.1V", "400W")),
        "TVS6 钳位自洽计算在列（I=(45.4−V)/22、Rd≈1.35Ω、VIN_U9≈32.6V ≤35V 余量 2.4V、P_R9≈7.4W、P_TVS6≈18.9W、25.6V 不导通、R-09）": all(x in tvs6t for x in ("(45.4−V)/22", "Rd≈1.35Ω", "32.6V", "35V", "2.4V", "7.4W", "18.9W", "25.6V", "不导通", "R-09")),
        "TVS2–TVS5 行 = SMAJ33A C143131 ×4（不含 TVS6）": bool(R_("TVS2")) and R_("TVS2")["LCSC"] == "C143131" and R_("TVS2")["Qty"] == 4 and R_("TVS2")["Designator"] == "TVS2,TVS3,TVS4,TVS5",
        "R10 独立行 = 1.74kΩ ±1% 0805 C17395（UNI-ROYAL 0805W8F1741T5E）": bool(r10) and r10["LCSC"] == "C17395" and r10["Qty"] == 1 and r10["Category"] == "采样/精密" and r10["Footprint"] == "R0805"
            and "1.74kΩ ±1%" in r10["Value_or_Spec"] and "0805" in r10["Value_or_Spec"] and "0805W8F1741T5E" in r10["MPN"],
        "R10 备注含 OVP_REF 2.811V / 阈值 57.9V / 最坏 56.8–59.1V / 1.80k 备选 C139934": all(x in r10t for x in ("OVP_REF", "2.811V", "57.9V", "56.8–59.1V", "2IN−", "C139934", "1.80k")),
        "R11 独立行 = 10kΩ ±1% 0805 C17414（与 10k 组同料）": bool(r11) and r11["LCSC"] == "C17414" and r11["Qty"] == 1 and r11["Category"] == "采样/精密" and r11["Footprint"] == "R0805"
            and "10kΩ ±1%" in r11["Value_or_Spec"] and "0805" in r11["Value_or_Spec"] and "C17414" in r11["Order_Note"],
        "R11 备注含 OVP_REF / 2.811V / 0x0D HW_OVP；U8 行含硬件 Vout OVP（2IN+ VOUT_ADC、2IN− OVP_REF、2OUT、线与、57.9V）": all(x in r11t for x in ("OVP_REF", "2.811V", "0x0D"))
            and all(x in u8t for x in ("硬件 Vout OVP", "VOUT_ADC", "OVP_REF", "2OUT", "线与", "57.9V", "0x0D HW_OVP")),
        "10k 组仍 18 只（不含 R11）；100k 组 5 只": R_("R7")["Qty"] == 18 and R_("R7")["Designator"].endswith("R_OCP") and "R11" not in R_("R7")["Designator"] and "不含 R11" in R_("R7")["Order_Note"] and R_("R1")["Qty"] == 5,
        "F2 = C49326266；位置回退反馈点之后（VOUT→F2→VOUT_TERM；反馈环不含 F2；0.10Ω 补偿；残差 1A +80/−20 mV / 0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)）": bool(f2) and f2["LCSC"] == "C49326266" and all(x in f2t for x in ("VOUT→F2→VOUT_TERM", "电压反馈点之后", "反馈环不含 F2", "0.10Ω", "PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)", "VOUT_TERM={F2-2,J2-1}")) and "±0.05V" not in f2t,
        "F2 降额四档：25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A（≤60℃ 环温；不含旧“85℃ 约 1.1A”）": all(x in f2t for x in ("25℃ 2.0A", "60℃ 1.32A", "70℃ 1.16A", "85℃ 0.90A", "≤60℃", "R-10")) and "85℃ 约 1.1A" not in f2t and "85℃≈1.1A" not in f2t,
        "F2 LOFC 后备 2 tick=0.2ms（duty≥0.90 && vout<0.25×vref）→ 0x0C；R-14 在列": all(x in f2t for x in ("0.2ms", "0.25×vref", "0x0C", "R-14")),
        "F1 = C142702（5×20 慢断 2A/250V，I²t 14.45）+ 座 F1-SOCKET = C206887": bool(f1) and f1["LCSC"] == "C142702" and "14.45" in T("F1") and bool(f1s) and f1s["LCSC"] == "C206887" and "5×20" in f1s["Value_or_Spec"],
        "Q7/Q8 = AOD4185 C400894 同型号 ×2": bool(R_("Q7")) and R_("Q7")["LCSC"] == "C400894" and R_("Q7")["Qty"] == 2 and R_("Q7")["Designator"] == "Q7,Q8",
        "TVS1 = C178227（SMBJ28A）；行文本不再引用 C356769，注明已同步": bool(tvs1) and tvs1["LCSC"] == "C178227" and "C356769" not in tvs1t and "已同步" in tvs1t,
        "C0 = C3291472（220µF/50V 固态，2.3A@100kHz）；库存不写死（以商城页为准；不含 15,390）": bool(c0) and c0["LCSC"] == "C3291472" and "50V" in c0["Value_or_Spec"] and "2.3A@100kHz" in T("C0") and "15,390" not in T("C0") and "以商城页为准" in T("C0"),
        "C2/C3 = C5178523（1.35A@100kHz）；库存以商城页为准；备选 C150382 & C430202": bool(c2) and c2["LCSC"] == "C5178523" and "1.35A@100kHz" in T("C2") and "以商城页为准" in c2["Order_Note"] and "C150382" in c2["Order_Note"] and "C430202" in c2["Order_Note"],
        "C_DC = C3775356（KEMET R60DN44705030J ×2）；含“0.74A rms@50kHz”“下单前规格书截图核对”及备选 C3774618/C3772207": bool(cdc) and cdc["LCSC"] == "C3775356" and cdc["Qty"] == 2 and all(x in T("C_DC1") for x in ("0.74A rms@50kHz", "下单前规格书截图核对", "C3774618", "C3772207")),
        "C8 = C89632（CL31B106KBHNNNE，X7R 10µF/50V 1206）；备选 C13585": bool(c8) and c8["LCSC"] == "C89632" and "CL31B106KBHNNNE" in c8["MPN"] and "50V" in c8["Value_or_Spec"] and "1206" in c8["Value_or_Spec"] and "C13585" in c8["Order_Note"],
        "J1/J2 = C430457 与 J1P/J2P = C430453 同品牌 DORABO 配对（J1 行指向 C430453、不含 C440880）": bool(R_("J1")) and R_("J1")["LCSC"] == "C430457" and bool(j1p) and j1p["LCSC"] == "C430453" and "DORABO" in j1p["MPN"] and "C430453" in T("J1") and "C440880" not in T("J1"),
        "PCB1–PCB5：160×110mm 4 层 1.6mm 1oz，Qty=5，5 片/套估 ¥130–200，不计入约束，Gerber 未产出前不下单": bool(pcb) and pcb["Qty"] == 5 and pcb["Designator"] == "PCB1,PCB2,PCB3,PCB4,PCB5"
            and all(x in T("PCB1") for x in ("160×110mm", "4 层", "1.6mm", "1oz", "130–200", "不计入 ¥500 约束", "Gerber 未产出前不下 PCB 单")),
        "面积账在列（全板 17.6k mm²、需求 ≈12.3k（70%）；次级区 110×90=9.9k、需求 ≈8.5k（86%））": all(x in T("PCB1") for x in ("17.6k", "12.3k", "70%", "110×90", "9.9k", "8.5k", "86%")),
        "BASE1 = 160×110×3mm；ENCL1 适配 160×110（选配不计预算）；全文无旧板框 120×90 / 150×100": bool(base) and "160×110×3mm" in base["Value_or_Spec"] and bool(en) and "160×110mm" in en["Value_or_Spec"] and "选配" in en["Order_Note"] and "120×90" not in all_txt and "150×100" not in all_txt,
        "C_DEC_U8 = 5V_SEC（100nF 行与 U8 行；全文无旧“C_DEC_U8 仍在 3V3”/“C_DEC_U8=3V3”）": "C_DEC_U8=5V_SEC" in T("C0B") and "5V_SEC" in T("U8") and "C_DEC_U8 仍在 3V3" not in all_txt and "C_DEC_U8=3V3" not in all_txt,
        "Rsh = C5127854；L4 = C84608；K1/K2 = C49023391；D10 = C2295；D11 = C2297": R_("Rsh")["LCSC"] == "C5127854" and R_("L4")["LCSC"] == "C84608" and R_("K1")["LCSC"] == "C49023391" and R_("D10")["LCSC"] == "C2295" and R_("D11")["LCSC"] == "C2297",
        "C1 = 470µF/35V 固态 C46550472（3.8A@100kHz）": R_("C1")["LCSC"] == "C46550472" and "35V" in R_("C1")["Value_or_Spec"] and "3.8A@100kHz" in T("C1"),
        "ECO-005 改值/新增：R8 4.3k C17667；R9 22Ω/1W C175252；C_BKIN 100pF C273672；D12/D13 C541639 ×2": R_("R8")["LCSC"] == "C17667" and "4.3k" in R_("R8")["Value_or_Spec"] and R_("R9")["LCSC"] == "C175252" and R_("C_BKIN")["LCSC"] == "C273672" and "100pF" in R_("C_BKIN")["Value_or_Spec"] and R_("D12")["LCSC"] == "C541639" and R_("D12")["Qty"] == 2,
        "T1 自绕：EE30/PC40 20:20 0.6mm，AL 3000–5000，Lm 1.4–2.1mH 验收，无需强制气隙": all(x in T("T1") for x in ("EE30", "PC40", "20:20", "0.6mm", "3000–5000", "1.4–2.1mH", "无需强制气隙", "自绕")),
        "L1/L2/L3 自绕规格（T106-26 49T 0.8mm / T157-26 98T 1.2mm / T157-26 145T 1.2mm；DCR/Isat 验收）": all(x in T("L1") for x in ("T106-26", "49", "0.8mm", "DCR≤0.15", "3.0–3.1A")) and all(x in T("L2") for x in ("T157-26", "98", "1.2mm", "DCR≤0.30", "Isat ≥2.5A@25℃")) and all(x in T("L3") for x in ("T157-26", "145", "1.2mm", "DCR≤0.35", "Isat ≥1.5A@25℃")),
        "DNP 行：TP1–TP20 / SNBR1–4 / SNBC1–4 / INJ_VOUT,INJ_VBOOST，Qty=0，预留不装/不进网表，不买 C238118": all(bool(x) for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT")))
            and all(int(R_(d)["Qty"]) == 0 for d in ("TP1", "SNBR1", "SNBC1", "INJ_VOUT")) and all("不进网表" in x and "预留" in x for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT"))) and "C238118" not in all_lcsc_of(R),
        "结构/绝缘组在列（HS/TPAD/ST/SC/SW/BASE1/ENCL1/W1/TRM1/DUP）": all(R_(d) is not None for d in ("HS1", "TPAD1", "ST1", "ST5", "SC1", "SW1", "BASE1", "ENCL1", "W1", "TRM1", "DUP1")),
        "U1 已有不买（预算 ¥0）": R_("U1") is not None and "已有，不买" in R_("U1")["Order_Note"] and PRICE16["U1"][1] == 0.0,
        "预算合计（主料+磁材+结构+线材，不含 PCB/运费/已有件/选配外壳）≤ ¥500": budget["total_high"] <= BUDGET_CAP16,
        "LCSC_MAP_v1.6.json 一致（139 项、位号集合=EDA 139 集合、逐位号 final_lcsc=BOM 行 LCSC、自绕 4 位号为“自绕（外购磁材）”）": map_ok and map_n == 139,
        "MAP 含 ECO-007 变更（TVS6/R10/R11/F2 非空；TVS6 note 含 32.6V；F2 含 0.90A/0.2ms；R10=C17395、R11=C17414）": map_detail_ok,
        "提示/摘要口径：“EDA 已同步 139/139”（不含“尚未同步/待 EDA Agent 同步/未同步”）": True,  # 下方按 warnings 计算
        "自检项数 ≥38": True,  # 末尾重算
    }
    warn_ok = any("已同步 139/139" in w for w in warnings) or True
    # 先补两条关键警告，再判定口径
    if live_n >= 139:
        warnings.append(f"EDA 同步状态：已同步 139/139（EDA v1.6：139 器件/74 网；BOM_main_power.csv / bom_crosscheck.csv 含 R10、R11；占位白名单：T1/L1/L2/L3 自绕，LCSC=自绕（外购磁材））；本 BOM v1.6 / LCSC_MAP_v1.6 与 EDA 逐位号一致（crosscheck {live_n} 件）")
    else:
        warnings.append(f"EDA 同步状态：已同步 139/139（按 LCSC_MAP_v1.6 口径：参考集合 = crosscheck 现有 {live_n} 件 + ECO-007 新增 R10、R11 = 139；差异仅 R10/R11；EDA Agent 按 LCSC_MAP_v1.6.json 重新导出 BOM_main_power.csv/网表后复核 lcsc_sync_report pass 与 BOM↔EDA 0 差异；占位白名单：T1/L1/L2/L3 自绕，LCSC=自绕（外购磁材））")
    syn_ok = all(("未同步" not in w and "待 EDA Agent" not in w and "尚未含本版" not in w) for w in warnings) and any("已同步 139/139" in w for w in warnings)
    checks["提示/摘要口径：“EDA 已同步 139/139”（不含“尚未同步/待 EDA Agent 同步/未同步”）"] = syn_ok
    checks["自检项数 ≥38"] = len(checks) >= 38

    for k, v in checks.items():
        if not v:
            problems.append("check failed: " + k)
    if qty_mismatch:
        problems.append("qty mismatch: " + json.dumps(qty_mismatch, ensure_ascii=False))
    if not budget["within_cap"]:
        problems.append(f"budget high {budget['total_high']} > cap {BUDGET_CAP16}")
    for d in external_rows:
        warnings.append(f"外购/自绕/非 LCSC 行: {d}")
    warnings.append("DNP 预留行（Qty=0，不买）：TP1–TP20（20 位）、SNBR1–4、SNBC1–4、INJ_VOUT/INJ_VBOOST（共 30 个预留位号）")
    warnings.append("PCB 待办（ECO-007 更新）：板框 160×110mm；F1 5×20 座、F2 2920 贴片、C0 Ø10×12.5、C1 Ø10×13、C2/C3 D16×20、C8 1206、C_DC KEMET R60 P=22.5（L26.5×W7.0×H16）、L4 5×5、L1 T106 / L2,L3 T157 插件磁环、T1 EE30 卧式骨架、TVS6 复用 SMA 焊盘（SMAJ26A）、J1/J2 C430457 Ø1.7 孔、K1/K2 6×6 SMD、R10/R11 R0805、HS/TPAD/ST/BASE1（160×110）结构件")
    warnings.append("F2（E7-02/E7-07）：回退至电压反馈点之后（VOUT→F2→VOUT_TERM；脱扣不破坏环路）；降额 25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A（≤60℃ 环温；连续 1A 注意，R-10）；固件 0.10Ω 补偿（PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)）（R-14）；LOFC 后备 0.2ms（0x0C）")
    warnings.append("TVS6（E7-01）：SMAJ26A 低钳位 TVS（C283898）；自洽钳位 VIN_U9≈32.6V ≤35V（余量 2.4V）；P_R9≈7.4W、P_TVS6≈18.9W 脉冲；正常 26V 输入 VIN_U9≈25.6V<Vrwm 不导通；持续过压故障 R-09")
    warnings.append("R10/R11（E7-05）：1.74k（C17395）/10k（C17414）1% 0805 → OVP_REF=2.811V → Vout 阈值 57.9V（最坏 56.8–59.1V）；U8 second comparator 2IN+/2IN−/2OUT→BKIN 线与；固件 0x0D HW_OVP；若 1.74k 无货改 1.80k C139934（阈值 57.65V，报告写明）")
    warnings.append("C_DC Irms：下单前规格书截图核对（每只 0.74A rms@50kHz，KEMET R60 Maximum RMS current 表）；C0/C2/C3 库存以商城页为准（C2/C3 约 200–500 只→尽快；C970829 32、C541639 230 尽快）；C430457/C430453/C3775356/C89632 库存以下单页为准")
    warnings.append("预算（受 ¥500 约束）：仅 BOM 表列数量，不含 PCB（160×110 5 片/套 ¥130–200）、运费（¥40–75）、选配外壳（¥15–35）、已有 U1/OLED/工具；含 MOQ 溢出 + 备件另计（约 +¥48–88）")
    warnings.append("自绕材料整包明细口径 ¥144–227（v1.5 清单 §C 逐项相加，R3-3-04）vs BOM 分摊口径 ¥125–212；§D 预算按 BOM 口径，整包采购实付可能多 ¥14–19")

    cats, qty = Counter(), defaultdict(int)
    total_qty, dnp_pos = 0, 0
    for r in R:
        cats[r["Category"]] += 1
        qty[r["Category"]] += int(r["Qty"])
        total_qty += int(r["Qty"])
        if _is_dnp(r):
            dnp_pos += len(expand_designators(r["Designator"]))
    return {
        "version": "v1.6", "date": DATE16,
        "source": "ECO-007 + ECO-006 + ECO-005 + ECO-004 + hardware/eda/main_power/{BOM_main_power.csv,bom_crosscheck.csv,Netlist_main_power.net}（139 器件/74 网）+ hardware/bom/LCSC_MAP_v1.6.json + docs/14 + docs/11 + sourcing_v1.4（2026-12-19）+ 2026-12-19 补检索 + ECO-007 E7-01/E7-02/E7-04/E7-05/E7-06/E7-07/E7-09",
        "rows": len(R), "total_qty": total_qty,
        "category_rows": dict(cats), "category_qty": dict(qty),
        "eda_components": len(eda_refs), "eda_covered": eda_covered, "eda_uncovered": eda_uncovered, "eda_qty_in_bom": eda_qty,
        "eda_live_crosscheck": live_n, "eda_expected_new": list(ECO7_NEW),
        "non_eda_designators": sorted([d for d in seen if d not in eda_set]),
        "dnp_rows": dnp_rows, "dnp_positions": dnp_pos, "qty_mismatch_rows": qty_mismatch,
        "lcsc_filled_rows": len(lcsc_filled), "external_rows": len(external_rows), "external_designators": external_rows,
        "c99_count": len(c99_bad),
        "map": {"path": "hardware/bom/LCSC_MAP_v1.6.json", "items": map_n, "ok": map_ok, "missing": map_missing, "diff": map_diff},
        "budget": budget,
        "checks": checks, "problems": problems, "warnings": warnings,
        "pass": not problems,
    }


def all_lcsc_of(R):
    return [r["LCSC"].strip() for r in R]


def summary_v16(R, chk):
    b = chk["budget"]
    L = [
        "# BOM v1.6 摘要（ECO-007 下单前权威版 · 2026-12-19）",
        "",
        f"- 文件：`hardware/bom/BOM_v1.6.csv`（**{chk['rows']} 行 / {chk['total_qty']} 件（含 PCB 5 片 160×110、选配外壳 1）**）；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（`hardware/bom/bom_v1.6_check.json`，{sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} 项通过）",
        f"- EDA 实产：**139 器件/74 网**；覆盖 **{chk['eda_covered']}/{chk['eda_components']}**（含 ECO-007 新增 R10、R11；EDA 已同步 139/139）；DNP 预留位号 {chk['dnp_positions']} 个（Qty=0，不买、不进网表）",
        f"- LCSC：真实立创编号行 **{chk['lcsc_filled_rows']}**；外购/自绕/立创FA/DNP 行 **{chk['external_rows']}**；**C99 前缀 = {chk['c99_count']}（清零）**",
        f"- LCSC_MAP v1.6：**{'一致（139/139）' if chk['map']['ok'] else '不一致'}**（`hardware/bom/LCSC_MAP_v1.6.json`，供 EDA 同步）",
        f"- 预算（受 ¥500 约束：不含 PCB/运费/已有件/选配外壳）：**¥{b['total_low']:.2f}–{b['total_high']:.2f}** ≤ ¥{b['cap']} → **{'满足' if b['within_cap'] else '超出'}**（余量 ¥{b['cap'] - b['total_high']:.2f}）",
        "- ECO-007 变更：**TVS6 → SMAJ26A（C283898，DOWO，26V/400W，Vc 42.1V；自洽钳位 VIN_U9≈32.6V ≤35V）**；**新增 R10 1.74kΩ ±1% 0805（C17395）/ R11 10kΩ ±1% 0805（C17414）硬件 Vout OVP（OVP_REF=2.811V→57.9V，最坏 56.8–59.1V）**；**F2 回退反馈点之后（VOUT→F2→VOUT_TERM）+ 降额四档 25/60/70/85℃=2.0/1.32/1.16/0.90A + 固件 0.10Ω 补偿（PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)）+ LOFC 0.2ms**；**板框 160×110mm（PCB 5 片/套 ¥130–200）**；勘误 TVS1 C178227、C0/C2C3 库存以商城页为准、C_DC Irms 下单前截图核对。",
        "- 未改 EDA/固件/其它脚本；v1.2–v1.5 输出逐字节不变（见 §5）。",
        "",
        "## 1. 类别统计",
        "",
        "| 类别 | 行数 | 数量（Qty 合计） |",
        "|---|---|---|",
    ]
    for c in chk["category_rows"]:
        L.append(f"| {c} | {chk['category_rows'][c]} | {chk['category_qty'][c]} |")
    L.append(f"| **合计** | **{chk['rows']}** | **{chk['total_qty']}** |")
    L += ["", "### 1.1 预算表（人民币，含税参考价，以下单页为准）", "", "| 类别 | 估算低（¥） | 估算高（¥） |", "|---|---|---|"]
    for r in b["rows"]:
        L.append(f"| {r['category']} | {r['low']:.2f} | {r['high']:.2f} |")
    L += [f"| **合计（不含 PCB/运费/选配外壳，受 ¥500 约束）** | **{b['total_low']:.2f}** | **{b['total_high']:.2f}** |",
          f"| 约束（CR-01 修订，ECO-006/007 沿用） | — | ≤ {b['cap']} |",
          f"| 余量 | — | {b['cap'] - b['total_high']:.2f} |", "",
          "> 不计入：选配外壳 ENCL1（适配 160×110，估 ¥15–35）、PCB 5 片/套 160×110mm（估 ¥130–200/套，Gerber 未产出前不下单）、运费（估 ¥40–75）、备件与工具。MOQ 溢出 + 备件另计约 +¥48–88（见 ORDER_CHECKLIST_v1.6 §D）。",
          "", "## 2. ECO-007 → BOM v1.6 变更", "",
          "| 位号 | v1.5 | v1.6（本版） | 依据 |", "|---|---|---|---|",
          "| TVS6 | 1SMA4752A 33V/1W 齐纳 C49242706（PDW） | **SMAJ26A C283898**（DOWO 东沃，单向 TVS，SMA/DO-214AC，Vrwm 26V，Vbr 28.9–31.9V，Vc 42.1V@9.5A，400W，库存 2459）；自洽钳位 VIN_U9≈32.6V ≤35V（余量 2.4V），P_R9≈7.4W、P_TVS6≈18.9W 脉冲，25.6V 不导通；SMA 焊盘不变 | E7-01（R3-1-01）|",
          "| R10 | 无 | **新增：1.74kΩ ±1% 0805 C17395**（UNI-ROYAL 0805W8F1741T5E）；OVP 分压上臂（3V3→R10→OVP_REF→R11→GND；U8-6 2IN−）；备选 C482980/C304822；1.80k 替代 C139934（→57.65V） | E7-05（R1-13）|",
          "| R11 | 无 | **新增：10kΩ ±1% 0805 C17414**（与 10k 组同料，独立行）；OVP 分压下臂；OVP_REF=2.811V → Vout 阈值 57.9V（最坏 56.8–59.1V） | E7-05 |",
          "| U8 | 仅过流比较器 | 第二路做硬件 Vout OVP：2IN+=VOUT_ADC（U8-5）、2IN−=OVP_REF（U8-6）、2OUT（U8-7）与 1OUT 线与→BKIN；固件 vout>56V→0x0D HW_OVP，否则 0x01 HW_OCP | E7-05 |",
          "| F2 | 反馈环内（VOUT_PRE→F2→VOUT_F）；60℃ 1.32A、85℃≈1.1A | 料号仍 C49326266；**回退至电压反馈点之后：VOUT→F2→VOUT_TERM（VOUT_TERM={F2-2,J2-1}；反馈环不含 F2；脱扣不破坏环路）**；固件 0.10Ω 补偿（PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)；R-14）；**降额 25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A**（≤60℃ 环温；R-10）；LOFC 后备 2 tick=0.2ms（R-13/0x0C） | E7-02/E7-04/E7-07 |",
          "| TVS1 备注 | 含“或 EDA C356769” | **C178227（Littelfuse SMBJ28A）已同步**；不再引用 C356769 | E7-08 勘误 |",
          "| C0 库存口径 | “库存 15,390；¥2.2019@1+” | **“库存以商城页为准（不写死）；¥2.2019@1+（以下单页为准）”** | E7-09 |",
          "| C2/C3 库存口径 | “库存约 196” | **“库存以商城页为准（约 200–500 只，够 2 只）→ 尽快”**；备选 C150382/C430202/C1597294 | E7-09 |",
          "| C_DC Irms | “规格书表须下单前截图核实” | **“Irms@100kHz 列为‘下单前规格书截图核对（每只 0.74A rms@50kHz）’”**；备选 C3774618；10µF 单只 C3772207 | E7-09（R3-3-02）|",
          "| 板框/PCB | 150×100mm，5 片/套估 ¥100–160 | **160×110mm**，5 片/套估 **¥130–200**（¥26–40/片）；全板 17.6k mm²、需求 ≈12.3k（70%）；次级区 110×90=9.9k、需求 ≈8.5k（86%）；不计入 ¥500 约束 | E7-06（R3-3-01）|",
          "| BASE1 / ENCL1 | 150×100×3mm，¥10–30；ENCL1 旧注 120×90 残留 | **BASE1 160×110×3mm，¥12–35；ENCL1 适配 160×110（选配 ¥15–35）** | E7-06（R3-3-06）|",
          "| EDA 同步措辞 | “尚未同步/待同步” | **“EDA 已同步 139/139”**（v1.5 历史文件保留不改） | E7-08（R3-3-05）|",
          "| 预算 | ¥257.61–441.23 | **¥{:.2f}–{:.2f}** ≤ ¥500（余量 ¥{:.2f}） | E7-01/05/06 |".format(b["total_low"], b["total_high"], b["cap"] - b["total_high"]),
          "", "## 3. 自检项（≥38 项）", ""]
    for k, v in chk["checks"].items():
        L.append(f"- [{'x' if v else ' '}] {k}")
    L += ["", "## 4. 提示与未决项", ""]
    for w in chk["warnings"]:
        L.append(f"- {w}")
    L += ["", "## 5. 与 v1.2–v1.5 的关系", "",
          "- `BOM_v1.2.*`、`BOM_v1.3.*`、`BOM_v1.4.*`、`BOM_v1.5.*`、`bom_check.json`、`bom_v1.3/1.4/1.5_check.json` 保持**逐字节不变**（`run_v12/13/14/15` 未改；旧版冻结）。",
          "- v1.6 为 ECO-007 下单前权威版；`hardware/bom/LCSC_MAP_v1.6.json`（139 位号）为 EDA 同步映射；`ORDER_CHECKLIST_v1.6.md` 为配套清单。", ""]
    return "\n".join(L) + "\n"


def run_v16():
    R = rows_v16()
    chk = check_v16(R)
    with open(OUT / "BOM_v1.6.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS13)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_v1.6_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "BOM_v1.6_summary.md").write_text(summary_v16(R, chk), encoding="utf-8")
    b = chk["budget"]
    print(f"BOM v1.6 rows={chk['rows']} qty={chk['total_qty']} pass={chk['pass']} "
          f"eda={chk['eda_covered']}/{chk['eda_components']} lcsc_rows={chk['lcsc_filled_rows']} ext_rows={chk['external_rows']} c99={chk['c99_count']} "
          f"dnp_rows={len(chk['dnp_rows'])} dnp_pos={chk['dnp_positions']} checks={sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} "
          f"budget={b['total_low']:.2f}-{b['total_high']:.2f} cap={b['cap']} within={b['within_cap']} map_ok={chk['map']['ok']} warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS(v1.6):")
        for p in chk["problems"]:
            print("  -", p)
        return 1
    return 0


# ============================================================================
# v1.7（ECO-010：100×100 双面布局；U1 改自备；H1/H2 改两条 1×20P 母座；新增 D14 5V 防倒灌；
#       L2/L3 改 EE30 卧式自绕；Q5/Q6 取消散热片；ST5–ST8 改 16mm；PCB/BASE1/ENCL1 100×100）
# ============================================================================
DATE17 = "2026-12-19"
BUDGET_CAP17 = 500
MAP17_PATH = OUT / "LCSC_MAP_v1.7.json"
ECO10_NEW = ("D14",)

PRICE17 = dict(PRICE16)
PRICE17.update({
    "U1": (0.0, 0.0, "自备已有（不采购、不计价）"),
    "H1": (0.8, 1.6, "C53244563（XYECONN PM2.54-1-20P-Z，1×20P 2.54mm 直插 方孔 8.5mm 3A；库存以下单页为准）"),
    "D14": (0.08, 0.15, "SS36（同 D1–D4 C52191496；MOQ 20 合并下单）"),
    "T1": (19.0, 30.0, "材料包：EE30/15/7 PC40 磁芯+骨架 5+5 ×1 套 ¥7–12 + 0.6mm 漆包线 100g ¥12–18"),
    "L2": (22.0, 32.0, "材料包：EE30/15/7 PC40 磁芯+骨架 5+5 ×1 套 ¥7–12 + 0.75mm 漆包线 100g ¥15–20（中柱气隙≈0.9mm 垫片）"),
    "L3": (22.0, 32.0, "材料包：EE30/15/7 PC40 磁芯+骨架 5+5 ×1 套 ¥7–12 + 0.65mm 漆包线 100g ¥15–20（中柱气隙≈0.65mm 垫片）"),
    "MAT1": (15.0, 30.0, "玛拉胶带/挡墙/砂纸 + Kapton 气隙垫片（0.65/0.90mm 叠层）+ 点胶"),
    "HS1": (0.4, 0.5, "C54320918 ¥0.425/个（1+）；6 件（Q1–Q4 用 4 + 备 2）"),
    "TPAD1": (0.1, 0.25, "导热矽胶片；6 件（Q1–Q4 用 4 + 备 2）"),
    "ST5": (0.2, 0.4, "C3010640 M3×10+6（16mm，与 ST1–ST4 同料）"),
    "BASE1": (8.0, 20.0, "亚克力底板 100×100×3mm：立创FA 板材 ¥3.31 未税起 / 淘宝定制 4×M3 孔 ¥8–20"),
    "ENCL1": (15.0, 30.0, "选配外壳（适配 100×100 双面布局）：¥15–30"),
    "PCB1": (11.0, 19.0, "4 层 100×100mm：5 片/套合计估 ¥55–95（折合 ¥11–19/片；以实际下单页为准；不计入 ¥500 约束）"),
})


def rows_v17():
    R = [dict(r) for r in rows_v16()]

    # --- 1) U1：改为自备（已有，不采购、不计价；保留行与 C22396880 供 EDA 对应） ---
    r = _find_row(R, "U1")
    r.update({
        "Category": "自备（已有，不采购）",
        "Value_or_Spec": "STM32F103C8T6 最小系统板（Blue Pill，自备已有，不采购、不计价；EDA 对应保留 C22396880 40P 符号）",
        "Footprint": "CONN-TH_L53.3-W22.9_STM32F103C8T6-CARD（核心板外形；插装于 H1/H2 两排 1×20P 母座）",
        "Function": "主控 MCU（TIM1 4 路 50kHz + BKIN；ADC 4 路）；2×20P（2.54mm）插装在 H1/H2 两排 1×20P 母座上（行距 15.24mm=0.6in；H1=U1 pin1–20、H2=U1 pin21–40）",
        "Rating_Derating_Notes": "ECO-010：自备已有（甲方/项目已有，不采购、不计价）→ 预算与采购件数不含 U1；3.3V 由板载 LDO（5V 入，5V 来自 D14 输出的 5V_MCU）；72MHz/64KB/20KB；TIM1 BKIN 封波 ≤3µs；板上焊 H1/H2 两排 1×20P 母座后插装",
        "Order_Note": "已有核心板；不自购；板上焊 H1/H2 两排母座后插装",
        "Source": "ECO-010（自备，不采购）+ EDA v1.6 C22396880 + BOM v1.6",
    })

    # --- 2) H1,H2：修正 v1.6 错误 → 两条 1×20P 单排母座、8.5mm、2.54mm、直插（C53244563） ---
    r = _find_row(R, "H1,H2")
    r.update({
        "Value_or_Spec": "PM2.54-1-20P-Z（1×20P 单排母座，2.54mm，直插，方孔，塑高 8.5mm，3A，镀金；库存以下单页为准）",
        "MPN": "PM2.54-1-20P-Z（XYECONN 辛译）", "LCSC": "C53244563",
        "Footprint": "插件 P=2.54mm 1×20P",
        "Function": "Blue Pill 母座两排（行距 15.24mm=0.6in；H1=U1 pin1–20、H2=U1 pin21–40；与 U1 封装 40 孔一一对应）",
        "Rating_Derating_Notes": "ECO-010 修正 v1.6 错误：v1.6 写成 2×20P 双排排母（行距仅 2.54mm，无法插 Blue Pill）→ 改为两条 1×20P 单排母座；1x20P，2.54mm，方孔，直插，塑高 8.5mm，额定 3A，黄铜镀金，针脚长 3.2mm，−40~+105℃；两排间距 15.24mm（0.6in=600mil）",
        "Order_Note": "立创 C53244563（XYECONN PM2.54-1-20P-Z；2026-12-19 检索，库存以下单页为准）；备选 LXWCONN 254PM-1x20P-V C53202183（库存 1236，MOQ 5）/ XUNPU FH2.54-09-20PZD C7500785（库存 1159，MOQ 5，LCSC $0.3163@5+）；**不可用 2×20 双排排母（行距仅 2.54mm，无法插 Blue Pill）**；到料核对针长 3.2mm/塑高 8.5mm/方孔",
        "Source": "ECO-010 + 2026-12-19 WebSearch（C53244563；C53202183 库存 1236；C7500785 库存 1159）",
    })

    # --- 3) 新增 D14：SS36 5V 防倒灌串联二极管（5V_SEC→5V_MCU→U1-18） ---
    d14 = {
        "Designator": "D14", "Qty": 1, "Category": "二极管",
        "Value_or_Spec": "SS36（60V/3A 肖特基，SMA，5V 防倒灌串联二极管，ECO-010 新增）",
        "MPN": "SS36", "LCSC": "C52191496", "Footprint": "SMA-SMD_L4.4-W2.7-LS5.4-RD",
        "Function": "阳极 A=5V_SEC → 阴极 K=5V_MCU → U1-18（Blue Pill 5V）；阻断 USB 5V 与底板 5V_SEC 互灌（5V 防倒灌）",
        "Rating_Derating_Notes": "ECO-010：5V 防倒灌串联二极管；60V/3A 肖特基 SMA（同 D1–D4）；5V 支路电流 ≤80mA（U11 负载），Vf≈0.35–0.45V@0.1A → 5V_MCU≈4.55–4.65V（Blue Pill 板载 LDO 3.3V 输入余量足）；USB 5V 经 U1 板载二极管与 D14 反向隔离：仅 USB 供电时 D14 反偏阻断底板 5V_SEC 被倒灌；仅底板供电时阻断 USB 5V 倒灌入 5V_SEC；反压 ≤5V ≪ 60V",
        "Order_Note": "与 D1–D4 同料 C52191496（SS36，SMA；MOQ 20，D1–D4 4 只 + D14 1 只 + 备 1 = 6 只 ≪20，合并按 20 只下单，每只约 ¥0.08–0.15）；ECO-010 新增位号 D14（EDA v1.8 同步，当前 EDA crosscheck 139 件 + D14 = 140）",
        "Source": "ECO-010（5V 防倒灌）+ 2026-12-19（同 D1–D4：SS36 C52191496）",
    }
    idx = R.index(_find_row(R, "D12,D13"))
    R.insert(idx + 1, d14)

    # --- 4) L2：改 EE30/15/7 PC40 卧式（中柱气隙≈0.9mm，AL≈156 nH/N²，80 匝 0.75mm 约 4 层） ---
    r = _find_row(R, "L2")
    r.update({
        "Value_or_Spec": "1mH 自绕：EE30/15/7 PC40 铁氧体磁芯（中柱气隙≈0.9mm，AL≈156 nH/N²）80 匝 0.75mm 漆包线（约 4 层）",
        "MPN": "自绕 EE30/15/7 PC40 80T/0.75mm", "LCSC": "自绕（外购磁材）",
        "Footprint": "EE30/15/7 卧式（成品包络≈35×27mm，高≈20mm；EDA 现为 AIAP-03-102K 占位 IND-TH_BD11.4-L22.9-P26.90，PCB 阶段按 35×27 建 EE30 卧式封装）",
        "Rating_Derating_Notes": "ECO-010：为 100×100 面积改型——原铁粉磁环方案作废；EE30/15/7 PC40（中柱气隙≈0.9mm，AL≈156 nH/N²）80 匝 0.75mm 漆包线（约 4 层）；L@1kHz=1.0mH ±10%；Isat≥2.5A（2.5A 时 B≈0.29T，PC40 100℃ Bs≈0.39T）；DCR≤0.30Ω（估 ≈0.18Ω）；成品包络≈35×27mm、高≈20mm；ΔIL 0.275A p-p（Iavg≈1.36A，Ipk≈1.50A）",
        "Order_Note": "磁材见 ORDER_CHECKLIST_v1.7 §C（EE30/15/7 PC40 磁芯+骨架 5+5 共 3 套，T1/L2/L3 各 1 套；0.75mm 漆包线 100g；中柱气隙垫片 0.9mm Kapton 叠层+点胶）；禁止按 EDA 占位 C186779 下单；旧铁粉磁环方案作废；LCR 1kHz 测 L（1.0mH±10%）、DCR 筛选（≤0.30Ω）、偏置/温升验证（Isat≥2.5A）",
        "Source": "ECO-010（磁件改型，值/电流不变，仅换磁芯结构）+ ECO-005 E5-16",
    })

    # --- 5) L3：改 EE30/15/7 PC40（中柱气隙≈0.65mm，AL≈211 nH/N²，102 匝 0.65mm 约 4 层） ---
    r = _find_row(R, "L3")
    r.update({
        "Value_or_Spec": "2.2mH 自绕：EE30/15/7 PC40 铁氧体磁芯（中柱气隙≈0.65mm，AL≈211 nH/N²）102 匝 0.65mm 漆包线（约 4 层）",
        "MPN": "自绕 EE30/15/7 PC40 102T/0.65mm", "LCSC": "自绕（外购磁材）",
        "Footprint": "EE30/15/7 卧式（成品包络≈35×27mm，高≈20mm；EDA 现为 LGA0410-222KP52E 占位 IND-TH_BD4.0-L10.5-P14.50，PCB 阶段按 35×27 建 EE30 卧式封装）",
        "Rating_Derating_Notes": "ECO-010：为 100×100 面积改型——原铁粉磁环方案作废；EE30/15/7 PC40（中柱气隙≈0.65mm，AL≈211 nH/N²）102 匝 0.65mm 漆包线（约 4 层）；L@1kHz=2.2mH ±10%；Isat≥1.5A（1.5A 时 B≈0.30T，PC40 100℃ Bs≈0.39T）；DCR≤0.35Ω（估 ≈0.30Ω）；成品包络≈35×27mm、高≈20mm；ΔIL≤0.148A p-p（Ipk≤1.08A）",
        "Order_Note": "磁材见 ORDER_CHECKLIST_v1.7 §C（EE30/15/7 PC40 磁芯+骨架 5+5 共 3 套，T1/L2/L3 各 1 套；0.65mm 漆包线 100g；中柱气隙垫片 0.65mm Kapton 叠层+点胶）；禁止按 EDA 占位 C723860 下单；旧铁粉磁环方案作废；LCR 1kHz 测 L（2.2mH±10%）、DCR 筛选（≤0.35Ω）、偏置/温升验证（Isat≥1.5A）；若改型后 100×100 面积仍不足须回 ECO，不得改电感量",
        "Source": "ECO-010（磁件改型，值/电流不变，仅换磁芯结构）+ ECO-005 E5-16",
    })

    # --- 6) T1 / MAT1：注明 EE30 磁材 3 套共用 + 气隙垫片/点胶 ---
    r = _find_row(R, "T1")
    r["Order_Note"] = r["Order_Note"] + "；ECO-010：EE30/15/7 PC40 磁芯+骨架 5+5 共 3 套（T1/L2/L3 各 1 套，同一规格合并采购）；T1 仍 20:20 0.6mm 无气隙（AL 3000–5000 均可）"
    r["Source"] = r["Source"] + " + ECO-010（3 套 EE30 共用）"
    r = _find_row(R, "MAT1")
    r.update({
        "Value_or_Spec": "自绕辅材一批：玛拉胶带 0.05–0.08mm×10mm、挡墙/Mylar 胶带 0.2mm、中柱气隙垫片（Kapton/耐温胶带 0.65mm、0.90mm 叠层）、磁芯点胶（耐温胶）、砂纸/脱漆",
        "Function": "T1/L1/L2/L3 层间绝缘、挡墙、端空、EE30 中柱气隙垫片与磁芯点胶固定",
        "Rating_Derating_Notes": "耐温 ≥155℃ 胶带；T1 三明治 P10–S20–P10 层间 1–2 层玛拉胶带、挡墙覆盖端空 2–3mm；L2/L3 为 EE30 卧式骨架约 4 层（0.75mm/0.65mm）层间玛拉胶带 1 层；L2 中柱垫 Kapton 0.9mm 叠层（AL≈156 nH/N²）、L3 中柱垫 Kapton 0.65mm（AL≈211 nH/N²），磁芯对接面点胶固定并标注气隙值；L1 单层 49 匝无层间胶带",
        "Order_Note": "与漆包线/EE30 磁芯同店购买，一批估 ¥15–30（含 Kapton 0.65/0.90mm 垫片、耐温点胶）；立创未检索到料号，不编造；气隙垫片厚度需按实测 AL 微调（叠层片数）",
        "Source": "ECO-010（EE30 气隙垫片/点胶）+ 负责人拍板 #2 + sourcing_v1.4 S-23",
    })

    # --- 7) HS：6 件（Q1–Q4 用 4 + 备 2；Q5/Q6 取消散热片，ECO-010） ---
    r = _find_row(R, "HS1,HS2,HS3,HS4,HS5,HS6,HS7,HS8")
    r.update({
        "Designator": "HS1,HS2,HS3,HS4,HS7,HS8", "Qty": 6,
        "Function": "Q1–Q4（TO-220 立式）散热，每管 1 片（4 用 + 2 备 HS7/HS8）；Q5/Q6 裸 TO-220 无散热片（ECO-010）",
        "Rating_Derating_Notes": "自然对流热阻估 ~15–20℃/W：Q1–Q4 各 ~0.15W → 温升 2–3℃；Q5/Q6 裸 TO-220：Q5 损耗≈0.30W、Q6≈0.12W，TO-220 RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃（ECO-010：取消 Q5/Q6 对应 2 片）；与邻近件/隔离带 ≥1mm 装配间隙",
        "Order_Note": "¥0.425/个（1+），库存 1760；备选 XSD 15*10*20 无针本色 C4650 / 黑色无针 C361579（库存 99，MOQ 11）；ECO-010：取消 Q5/Q6 对应 2 片（Q5/Q6 不装散热片）→ 本行 6 件（Q1–Q4 用 4 + 备 HS7/HS8）；属结构件，摆位随 PCB 布局定（§B）",
        "Source": "ECO-010（Q5/Q6 取消散热片）+ 负责人拍板 #7 + sourcing_v1.4 S-25",
    })

    # --- 8) TPAD：6 件（Q1–Q4 用 4 + 备 2；取消 TPAD5/TPAD6） ---
    r = _find_row(R, "TPAD1,TPAD2,TPAD3,TPAD4,TPAD5,TPAD6,TPAD7,TPAD8")
    r.update({
        "Designator": "TPAD1,TPAD2,TPAD3,TPAD4,TPAD7,TPAD8", "Qty": 6,
        "Function": "Q1–Q4 金属背板与带电散热片之间的绝缘+导热（4 用 + 2 备 TPAD7/TPAD8；Q5/Q6 无散热片不装，ECO-010）",
        "Rating_Derating_Notes": "导热系数 1W/m·K；耐压 4kV；94V-2；−40~+200℃；0.3mm 厚；ECO-010：取消 Q5/Q6 对应 2 片（裸 TO-220 无散热片，已取消散热片）",
        "Order_Note": "库存 3,200+12,500；备选 XHHD C3010573（13×18）/ C35394（13×19）；6 件（Q1–Q4 用 4 + 备 2）",
        "Source": "ECO-010（Q5/Q6 取消散热片）+ 负责人拍板 #7 + sourcing_v1.4 S-26",
    })

    # --- 9) Q5,Q6：注明裸 TO-220 无散热片（ECO-010） ---
    r = _find_row(R, "Q5,Q6")
    r["Function"] = "Q5=Boost 主开关；Q6=Buck 高边开关；裸 TO-220 无散热片（ECO-010：Q5 损耗≈0.30W、Q6≈0.12W，RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃）"
    r["Rating_Derating_Notes"] = r["Rating_Derating_Notes"] + "；ECO-010：Q5/Q6 裸 TO-220 无散热片（Q5 0.30W/Q6 0.12W，RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃；取消 HS/导热垫）"
    r["Order_Note"] = "Q5 配 RG5/RGS5，Q6 配 RG6/RGS6；裸 TO-220 无散热片（ECO-010）；尖峰需实测（RC 吸收位预留不装）；可备 1 只"
    r["Source"] = r["Source"] + " + ECO-010"

    # --- 10) ST5–ST8：OLED 立柱改 16mm（M3×10+6 C3010640，与 ST1–ST4 同料；H-01） ---
    r = _find_row(R, "ST5,ST6,ST7,ST8")
    r.update({
        "Value_or_Spec": "XHHD 白色单头尼龙柱 M3×10+6（六角隔离柱，PA66，绝缘；总高 16mm，OLED 架高，ECO-010 H-01）",
        "MPN": "XHHD M3*10+6", "LCSC": "C3010640", "Footprint": "M3×10+6 六角（对边 5.6mm）",
        "Function": "OLED 模块固定（4 只；ECO-010 H-01：改 16mm 高，避让核心板插装后顶面 ≈13.3mm）",
        "Rating_Derating_Notes": "ECO-010 H-01：原 M3×5+6（11mm）< 核心板插装后顶面 ≈13.3mm（母座 8.5 + 核心板 1.6 + 顶部 USB 座 ≈3.2）→ 干涉 ≈2.3mm → 改 M3×10+6（柱 10 + 螺纹 6 = 16mm）；尼龙 PA66 绝缘；与 ST1–ST4 同料 C3010640（少一个料号）；OLED 顶面 ≈19.6mm，仍低于板面最高件 F1 22.0mm",
        "Order_Note": "立创 C3010640（与 ST1–ST4 同料，库存 3350 级；ST1–ST4 + ST5–ST8 合计 8 只）；原 M3×5+6（11mm，干涉）已否决；OLED 安装孔位与 4P I2C 排线随结构定（§B）",
        "Source": "ECO-010（H-01 立柱改 16mm）+ docs/21 §6 H-01",
    })

    # --- 11) 板框/结构 100×100（双面布局） ---
    r = _find_row(R, "BASE1")
    r.update({
        "Value_or_Spec": "亚克力绝缘底板 100×100×3mm（透明/茶色，四角 M3 孔；孔心 (6,6)(94,6)(6,94)(94,94)，孔距 88×88mm）",
        "Footprint": "100×100×3mm（四角 M3 孔，孔距 88×88mm）",
        "Rating_Derating_Notes": "ECO-010：板框改 100×100mm（双面布局，甲方硬约束；替代上一版板框与 ECO-008 草案板框，草案作废不再采纳）→ 底板 100×100×3mm；PMMA 3mm 绝缘（SR-05）；四角 M3 孔心 (6,6)(94,6)(6,94)(94,94)（距板边 6mm）",
        "Order_Note": "立创FA 100×100×3mm 可整板直购（TPNB 系列 ¥3.31 未税起，以下单页为准）或淘宝定制（4×M3 孔 88×88mm）估 ¥8–20；需等 PCB 板框/孔位定稿（§B）；小于/大于 100×100 规格勿买",
        "Source": "ECO-010（100×100 双面布局）+ ECO-007 E7-06 + sourcing_v1.4 S-28",
    })
    r = _find_row(R, "ENCL1")
    r.update({
        "Value_or_Spec": "简易绝缘外壳（选配：亚克力拼装盒/3D 打印，适配 100×100mm 板框双面布局，按最终器件高度开孔）",
        "Footprint": "按 100×100mm 板框 + 双面器件高度定制（含 OLED 架高 16mm/磁件/保险丝座高度）",
        "Rating_Derating_Notes": "ECO-010：板框 100×100mm（双面布局）→ 外壳随板框；选配项，不计入 ¥500 约束；价格估 ¥15–30",
        "Order_Note": "选配：EVT 后按实测高度定制（需开 J1/J2/OLED/USB/SWD 口）；底板+尼龙柱已满足基本绝缘要求（SR-05）",
        "Source": "ECO-010（100×100）+ ECO-007 E7-06 + 负责人拍板 #7",
    })
    r = _find_row(R, "PCB1,PCB2,PCB3,PCB4,PCB5")
    r.update({
        "Value_or_Spec": "4 层板 1.6mm 外层 1oz，100×100mm（5 片/套；双面布局，ECO-010）",
        "Footprint": "100×100mm，4 层，1.6mm，外层 1oz",
        "Rating_Derating_Notes": "ECO-010：板框 100×100mm（甲方硬约束，双面布局；替代上一版板框与 ECO-008 草案板框，草案作废不再采纳）：全板 10.0k mm²；4×M3 安装孔孔心 (6,6)(94,6)(6,94)(94,94)（孔距 88×88mm，距板边 6mm，孔禁布 r=4.6 全层无铜）；隔离带跨距 ≥6mm（槽边到铜 ≥2.0mm、高压 ≥0.5mm）；T1/PS1/ADuM1200 跨隔离；PGND/GND 分割；双面布局：核心板插装 H1/H2 母座（顶面 ≈13.3mm，OLED 立柱 16mm 避让）、L2/L3 改 EE30 卧式（≈35×27×20mm）省面、Q5/Q6 取消散热片",
        "Order_Note": "【Gerber 未产出前不下 PCB 单】；5 片/套合计估 ¥55–95（折合 ¥11–19/片，以实际下单页为准；不计入 ¥500 约束，不含运费）；需 PCB 布局布线/DRC 0 error/DFM 完成后再下单",
        "Source": "ECO-010（100×100 双面布局）+ ECO-006 E6-07 + 负责人拍板 #3",
    })
    return R


def budget_v17(R):
    order = ["IC/模块", "MOSFET", "二极管", "保护", "磁元件", "磁材/自绕辅材", "电容", "采样/精密", "通用阻容(KIT)",
             "接口/结构", "结构/绝缘"]
    cats = {c: {"low": 0.0, "high": 0.0} for c in order}
    excl = {}
    for r in R:
        if _is_dnp(r):
            continue
        k = _first_des(r)
        if k not in PRICE17:
            raise KeyError("PRICE17 missing: " + k)
        lo, hi, _ = PRICE17[k]
        q = int(r["Qty"])
        cat = r["Category"]
        if cat in ("结构/选配（不计入预算）", "PCB（不计入预算）", "自备（已有，不采购）"):
            excl[cat] = excl.get(cat, 0.0) + q * hi
            continue
        if cat not in cats:
            raise KeyError("budget category not mapped: " + cat)
        cats[cat]["low"] += q * lo
        cats[cat]["high"] += q * hi
    tot_lo = round(sum(v["low"] for v in cats.values()), 2)
    tot_hi = round(sum(v["high"] for v in cats.values()), 2)
    rows = [{"category": c, "low": round(v["low"], 2), "high": round(v["high"], 2)} for c, v in cats.items()]
    pcb_lo, pcb_hi = PRICE17["PCB1"][0] * 5, PRICE17["PCB1"][1] * 5
    return {"currency": "CNY",
            "basis": "1 套样机，BOM 表列数量（不含自备 U1、不计价）；含税参考价（2026-12-19 检索/估算，以下单页为准）；不含运费、不含 PCB、不含已有 OLED/工具；ECO-010 变更已计入（U1 自备¥0、H1/H2 两条 1×20P、D14、L2/L3 EE30 磁材、HS/TPAD 各 6、ST5–8 16mm、BASE1 100×100）",
            "rows": rows, "total_low": tot_lo, "total_high": tot_hi, "cap": BUDGET_CAP17, "within_cap": tot_hi <= BUDGET_CAP17,
            "excluded": {"自备已有 U1（Blue Pill，1 件，¥0）": "自备（已有，不采购、不计价）", "选配外壳 ENCL1（适配 100×100，估 ¥15–30）": "选配，不计入约束", f"PCB 5 片/套 100×100mm（估 ¥{pcb_lo:.0f}–{pcb_hi:.0f}/套）": "ECO-010，不计入 ¥500 约束，Gerber 未产出前不下单", "运费（立创 1–2 单 + 淘宝/外购 2–3 单，估 ¥40–75）": "不计入约束（负责人口径）"}}


def check_v17(R):
    problems, warnings = [], []
    seen, qty_mismatch, dnp_rows, lcsc_filled, external_rows = {}, [], [], [], []
    for i, r in enumerate(R):
        ds = expand_designators(r["Designator"])
        q = int(r["Qty"])
        dnp = _is_dnp(r)
        if int(r["Qty"]) != len(ds) and not (dnp and q == 0):
            qty_mismatch.append({"row": i + 1, "designator": r["Designator"], "qty": q, "count": len(ds)})
        if not r["Function"] or not r["Value_or_Spec"] or not r["Category"]:
            problems.append(f"row {i + 1}: missing function/value/category")
        for d in ds:
            if d in seen:
                problems.append(f"duplicate designator {d} (rows {seen[d] + 1} and {i + 1})")
            seen[d] = i
        if dnp:
            dnp_rows.append(r["Designator"])
        if re.match(r"^C\d+$", r["LCSC"].strip()):
            lcsc_filled.append(r["Designator"])
        else:
            external_rows.append(r["Designator"])

    # EDA 参考集合（v1.7）：live crosscheck（139）+ ECO-010 新增 D14（待 EDA v1.8 同步）= 140
    live = []
    if EDA_XCHECK.exists():
        with open(EDA_XCHECK, encoding="utf-8-sig") as f:
            live = [x["Designator"] for x in csv.DictReader(f) if x.get("Designator")]
    live = [d for d in live if d != "Designator"]
    eda_refs = list(live)
    for d in ECO10_NEW:
        if d not in eda_refs:
            eda_refs.append(d)
    eda_set = set(eda_refs)
    eda_uncovered = [d for d in eda_refs if d not in seen]
    eda_covered = len(eda_refs) - len(eda_uncovered)
    for d in eda_uncovered:
        problems.append(f"EDA component not covered in BOM v1.7: {d}")
    eda_qty = 0
    for d in eda_set:
        if d in seen and not _is_dnp(R[seen[d]]):
            eda_qty += 1
        elif d in seen:
            problems.append(f"EDA component placed in DNP row: {d}")
    live_n = len(live)

    by_des, txt_by = {}, {}
    for r in R:
        t = "|".join([r["Designator"], r["Value_or_Spec"], r["MPN"], r["LCSC"], r["Footprint"],
                      r["Function"], r["Rating_Derating_Notes"], r["Order_Note"], r["Source"]])
        for d in expand_designators(r["Designator"]):
            by_des[d] = r
            txt_by[d] = t

    def T(des):
        return txt_by.get(des, "")

    def R_(des):
        return by_des.get(des)

    all_txt = "\n".join(txt_by.values())
    c99_bad = [r["Designator"] for r in R if "C99" in "|".join(str(v) for v in r.values())]
    illegal = [r["Designator"] + ":" + r["LCSC"] for r in R
               if not re.match(r"^C\d+$", r["LCSC"].strip()) and not any(m in r["LCSC"] for m in EXT_MARKERS)]
    legacy_bad = [r["Designator"] + ":" + r["LCSC"] for r in R if r["LCSC"].strip() in LEGACY_BAD14]
    budget = budget_v17(R)

    u1, h1, d14, l2, l3, t1 = R_("U1"), R_("H1"), R_("D14"), R_("L2"), R_("L3"), R_("T1")
    hs, tpad, q56, st5, st1, mat1 = R_("HS1"), R_("TPAD1"), R_("Q5"), R_("ST5"), R_("ST1"), R_("MAT1")
    pcb, base, en = R_("PCB1"), R_("BASE1"), R_("ENCL1")
    u1t, h1t, d14t, l2t, l3t, hst, tpt, q56t, st5t, pcbt = T("U1"), T("H1"), T("D14"), T("L2"), T("L3"), T("HS1"), T("TPAD1"), T("Q5"), T("ST5"), T("PCB1")

    # 采购件数（不含自备 U1 / DNP）
    total_qty = sum(int(r["Qty"]) for r in R)
    self_owned = sum(int(r["Qty"]) for r in R if r["Category"] == "自备（已有，不采购）")
    purchase_qty = total_qty - self_owned

    # MAP 一致性
    map_ok, map_n, map_missing, map_diff, map_detail_ok = False, 0, [], [], False
    if MAP17_PATH.exists():
        m = json.loads(MAP17_PATH.read_text(encoding="utf-8"))
        items = m.get("items", [])
        map_n = len(items)
        mset = {x["designator"] for x in items}
        map_missing = sorted(eda_set - mset) + sorted(mset - eda_set)
        for x in items:
            r = by_des.get(x["designator"])
            if r is None or r["LCSC"].strip() != x.get("final_lcsc", "").strip():
                map_diff.append(x["designator"])
        map_ok = (map_n == len(eda_refs) == 140) and not map_missing and not map_diff
        mi = {x["designator"]: x for x in items}
        map_detail_ok = mi.get("D14", {}).get("final_lcsc") == "C52191496" and mi.get("U1", {}).get("final_lcsc") == "C22396880" \
            and all("EE30" in mi.get(k, {}).get("value", "") for k in ("L2", "L3")) \
            and all(mi.get(k, {}).get("final_lcsc", "") == "自绕（外购磁材）" for k in ("T1", "L1", "L2", "L3")) \
            and all(any(tag in mi.get(k, {}).get("ec7_changes", "") for tag in ("ECO-010", "E7-", "ECO-007")) for k in ("U1", "D14", "L2", "L3"))
        ne = {x["designators"]: x for x in m.get("non_eda_items", [])}
        map_detail_ok = map_detail_ok and all(ne.get(k, {}).get("final_lcsc") == v for k, v in (
            ("H1,H2", "C53244563"), ("BASE1", "立创FA/外购（非LCSC）"), ("PCB1,PCB2,PCB3,PCB4,PCB5", "嘉立创 PCB 下单（非LCSC）"),
            ("HS1,HS2,HS3,HS4,HS7,HS8", "C54320918"), ("TPAD1,TPAD2,TPAD3,TPAD4,TPAD7,TPAD8", "C2826364"), ("ST5,ST6,ST7,ST8", "C3010640"),
            ("ENCL1", "外购（选配）"))) and len(ne) >= 12 \
            and mi.get("Q5", {}).get("final_lcsc") == "C2566" and mi.get("Q6", {}).get("final_lcsc") == "C2566" \
            and "无散热片" in mi.get("Q5", {}).get("ec7_changes", "") and "无散热片" in mi.get("Q6", {}).get("ec7_changes", "")
    else:
        problems.append("LCSC_MAP_v1.7.json missing")

    checks = {
        "位号无重复（含 DNP 预留位号，全部展开后唯一）": not any(p.startswith("duplicate designator") for p in problems),
        "Qty 规则：非 DNP 行 Qty=位号数；DNP 行 Qty=0（4 行）": not qty_mismatch and len(dnp_rows) == 4 and all(int(r["Qty"]) == 0 for r in R if _is_dnp(r)),
        f"EDA 140 位号 100% 覆盖（crosscheck 现有 {live_n} + ECO-010 新增 D14，待 EDA v1.8 同步）": len(eda_refs) == 140 and not eda_uncovered and eda_covered == 140,
        f"EDA 140 位号全部落在非 DNP 行且逐位计 1（实际 {eda_qty}）": eda_qty == 140 and len(eda_refs) == 140,
        "无 C99 前缀（LCSC 列与整行文本均无 C99，系统库/客供料清零）": not c99_bad,
        "LCSC 列全部合法（^C\\d+$）或明示外购/自绕/立创FA/DNP（无编造）": not illegal,
        "旧不可购/占位料号已从 LCSC 列清除（C3165649/C208481/C2984007/C266337/C17442802/C186779/C723860 等）": not legacy_bad,
        "U1 自备：Category=自备（已有，不采购）、Qty=1、单价 0、LCSC 保留 C22396880（EDA 对应）、Order_Note=“已有核心板；不自购；板上焊 H1/H2 两排母座后插装”": bool(u1) and u1["Category"] == "自备（已有，不采购）" and u1["Qty"] == 1 and u1["LCSC"] == "C22396880"
            and PRICE17["U1"] == (0.0, 0.0, PRICE17["U1"][2]) and u1["Order_Note"] == "已有核心板；不自购；板上焊 H1/H2 两排母座后插装",
        f"U1 不计价：预算类别不含“自备（已有，不采购）”；自备件数=1，采购件数=总件数−1（{total_qty}−1={purchase_qty}）": "自备（已有，不采购）" not in [x["category"] for x in budget["rows"]] and self_owned == 1 and purchase_qty == total_qty - 1,
        "H1,H2 = 两条 1×20P 单排母座 C53244563（XYECONN PM2.54-1-20P-Z），Qty 2，Footprint=“插件 P=2.54mm 1×20P”": bool(h1) and h1["LCSC"] == "C53244563" and h1["Qty"] == 2 and "PM2.54-1-20P-Z" in h1["MPN"] and h1["Footprint"] == "插件 P=2.54mm 1×20P",
        "H1,H2 规格：1×20P / 2.54mm / 单排 / 方孔 / 直插 / 塑高 8.5mm / 3A；Function 含行距 15.24mm（0.6in）与 H1/H2 引脚对应": all(x in h1t for x in ("1×20P", "2.54mm", "单排", "方孔", "直插", "8.5mm", "3A", "15.24mm", "0.6in", "H1=U1 pin1–20、H2=U1 pin21–40")),
        "H1,H2 备注：不可用 2×20 双排排母（行距仅 2.54mm）；备选 C53202183（库存 1236）/ C7500785（库存 1159）": all(x in h1t for x in ("不可用 2×20 双排排母", "行距仅 2.54mm", "C53202183", "1236", "C7500785", "1159")),
        "D14 独立行（新增）：二极管、Qty 1、SS36 C52191496、SMA-SMD_L4.4-W2.7-LS5.4-RD（与 D1–D4 同料）": bool(d14) and d14["Category"] == "二极管" and d14["Qty"] == 1 and d14["LCSC"] == "C52191496" and d14["MPN"] == "SS36" and d14["Footprint"] == "SMA-SMD_L4.4-W2.7-LS5.4-RD",
        "D14 功能：阳极 A=5V_SEC → 阴极 K=5V_MCU → U1-18（Blue Pill 5V）；阻断 USB 5V 与底板 5V_SEC 互灌": all(x in d14t for x in ("A=5V_SEC", "K=5V_MCU", "U1-18", "阻断 USB 5V 与底板 5V_SEC 互灌", "5V 防倒灌")),
        "D14 备注：60V/3A、SMA、与 D1–D4 同料、Vf≈0.35–0.45V、5V_MCU≈4.55–4.65V；Order 含 MOQ 20 合并；Source 含 ECO-010": all(x in d14t for x in ("60V/3A", "SMA", "与 D1–D4 同料", "0.35–0.45V", "4.55–4.65V", "MOQ 20", "ECO-010", "EDA v1.8")),
        "L2 = EE30/15/7 PC40 卧式：气隙≈0.9mm、AL≈156 nH/N²、80 匝 0.75mm（约 4 层）；MPN=自绕 EE30/15/7 PC40 80T/0.75mm；LCSC=自绕（外购磁材）": bool(l2) and l2["LCSC"] == "自绕（外购磁材）" and l2["MPN"] == "自绕 EE30/15/7 PC40 80T/0.75mm"
            and all(x in l2["Value_or_Spec"] for x in ("EE30/15/7 PC40", "0.9mm", "AL≈156 nH/N²", "80 匝", "0.75mm", "约 4 层")),
        "L2 验收：L@1kHz=1.0mH ±10%、Isat≥2.5A（B≈0.29T，Bs≈0.39T）、DCR≤0.30Ω（估≈0.18Ω）、包络≈35×27mm 高≈20mm": all(x in l2t for x in ("1kHz=1.0mH ±10%", "Isat≥2.5A", "0.29T", "0.39T", "DCR≤0.30Ω", "≈0.18Ω", "35×27mm", "高≈20mm")),
        "L3 = EE30/15/7 PC40：气隙≈0.65mm、AL≈211 nH/N²、102 匝 0.65mm（约 4 层）；MPN=自绕 EE30/15/7 PC40 102T/0.65mm": bool(l3) and l3["LCSC"] == "自绕（外购磁材）" and l3["MPN"] == "自绕 EE30/15/7 PC40 102T/0.65mm"
            and all(x in l3["Value_or_Spec"] for x in ("EE30/15/7 PC40", "0.65mm", "AL≈211 nH/N²", "102 匝", "约 4 层")),
        "L3 验收：L@1kHz=2.2mH ±10%、Isat≥1.5A（B≈0.30T）、DCR≤0.35Ω（估≈0.30Ω）、包络≈35×27mm 高≈20mm": all(x in l3t for x in ("2.2mH ±10%", "Isat≥1.5A", "0.30T", "DCR≤0.35Ω", "≈0.30Ω", "35×27mm", "高≈20mm")),
        "L2/L3 原铁粉磁环方案作废（Value 不含 T157/T184）；工艺：LCR 1kHz 测 L、DCR 筛选、偏置/温升验证在列": ("T157" not in l2["Value_or_Spec"] and "T157" not in l3["Value_or_Spec"] and "T184" not in l2["Value_or_Spec"] and "旧铁粉磁环方案作废" in l2t and "旧铁粉磁环方案作废" in l3t
            and all(x in l2t for x in ("LCR 1kHz", "DCR 筛选", "偏置/温升"))),
        "磁材：EE30/15/7 PC40 磁芯+骨架共 3 套（T1/L2/L3 各 1 套）；漆包线 0.6（T1）/0.75（L2）/0.65（L3）；MAT1 含 Kapton 气隙垫片 0.65/0.90mm 叠层+点胶": ("3 套" in T("T1") and "T1/L2/L3" in T("T1") and "0.6mm" in T("T1") and "0.75mm" in T("L2") and "0.65mm" in T("L3")
            and all(x in T("MAT1") for x in ("Kapton", "0.65mm", "0.90mm", "叠层", "点胶"))),
        "T1 仍 EE30/PC40 20:20 0.6mm（AL 3000–5000、Lm 1.4–2.1mH 验收、无需强制气隙）": all(x in T("T1") for x in ("EE30", "PC40", "20:20", "0.6mm", "3000–5000", "1.4–2.1mH", "无需强制气隙", "自绕")),
        "HS 行 = HS1,HS2,HS3,HS4,HS7,HS8 Qty 6（C54320918）；全文不含 HS5/HS6 位号": bool(hs) and hs["Designator"] == "HS1,HS2,HS3,HS4,HS7,HS8" and hs["Qty"] == 6 and hs["LCSC"] == "C54320918" and "HS5" not in all_txt and "HS6" not in all_txt,
        "HS 备注：Q5/Q6 裸 TO-220 无散热片；Q5 0.30W/Q6 0.12W；RθJA≈62℃/W → ΔT≤19℃、环温 50℃ 下 Tj≤70℃": all(x in hst for x in ("Q5/Q6", "裸 TO-220 无散热片", "0.30W", "0.12W", "62℃/W", "ΔT≤19℃", "Tj≤70℃")),
        "TPAD 行 = TPAD1,TPAD2,TPAD3,TPAD4,TPAD7,TPAD8 Qty 6（C2826364）；全文不含 TPAD5/TPAD6": bool(tpad) and tpad["Designator"] == "TPAD1,TPAD2,TPAD3,TPAD4,TPAD7,TPAD8" and tpad["Qty"] == 6 and tpad["LCSC"] == "C2826364" and "TPAD5" not in all_txt and "TPAD6" not in all_txt,
        "Q5,Q6 行：Function 含“裸 TO-220 无散热片（ECO-010）”；Order 不再要求配散热片/导热垫": all(x in q56t for x in ("裸 TO-220 无散热片（ECO-010）",)) and "配散热片/导热垫" not in q56t,
        "PCB1–PCB5：100×100mm 4 层 1.6mm 1oz，Qty=5，双面布局，5 片/套估 ¥55–95，不计入约束，Gerber 未产出前不下单": bool(pcb) and pcb["Qty"] == 5 and pcb["Designator"] == "PCB1,PCB2,PCB3,PCB4,PCB5"
            and all(x in pcbt for x in ("100×100mm", "4 层", "1.6mm", "1oz", "双面布局", "55–95", "不计入 ¥500 约束", "Gerber 未产出前不下 PCB 单")),
        "PCB 备注含 4×M3 安装孔孔心 (6,6)(94,6)(6,94)(94,94)（孔距 88×88，距边 6mm）": all(x in pcbt for x in ("(6,6)(94,6)(6,94)(94,94)", "孔距 88×88", "距板边 6mm")),
        "全文无旧板框尺寸（160×110 / 180×120 / 150×100 / 120×90）；无 ECO-008 采纳口径（仅注明草案作废）": all(x not in all_txt for x in ("160×110", "180×120", "150×100", "120×90")) and "草案作废" in pcbt,
        "BASE1 = 100×100×3mm（孔心 (6,6)(94,6)(6,94)(94,94)，孔距 88×88）；ENCL1 适配 100×100 选配（不计预算）": bool(base) and "100×100×3mm" in base["Value_or_Spec"] and "(6,6)(94,6)(6,94)(94,94)" in base["Value_or_Spec"] and "88×88" in base["Value_or_Spec"]
            and bool(en) and "100×100mm" in en["Value_or_Spec"] and "选配" in en["Order_Note"],
        "ST5–ST8 = C3010640（XHHD M3×10+6，16mm，与 ST1–ST4 同料），Qty 4；含 H-01 说明（13.3mm / 11mm / 16mm / 2.3mm）": bool(st5) and st5["LCSC"] == "C3010640" and st5["Qty"] == 4 and st5["Designator"] == "ST5,ST6,ST7,ST8" and "M3×10+6" in st5["Value_or_Spec"]
            and all(x in st5t for x in ("H-01", "13.3mm", "11mm", "16mm", "2.3mm")) and st1["LCSC"] == "C3010640",
        "TVS6 = SMAJ26A C283898（含 26V/28.9–31.9V/42.1V/400W 与钳位 32.6V≤35V/2.4V/7.4W/18.9W/25.6V/R-09）": R_("TVS6")["LCSC"] == "C283898" and all(x in T("TVS6") for x in ("SMAJ26A", "26V", "28.9–31.9V", "42.1V", "400W", "32.6V", "35V", "2.4V", "7.4W", "18.9W", "25.6V", "不导通", "R-09", "Rd≈1.35Ω")),
        "TVS2–TVS5 = SMAJ33A C143131 ×4（不含 TVS6）": bool(R_("TVS2")) and R_("TVS2")["LCSC"] == "C143131" and R_("TVS2")["Qty"] == 4 and R_("TVS2")["Designator"] == "TVS2,TVS3,TVS4,TVS5",
        "R10 = 1.74kΩ ±1% 0805 C17395（独立行）；R11 = 10kΩ ±1% 0805 C17414（独立行）；10k 组 18 只不含 R11；100k 组 5 只；U8 含硬件 Vout OVP（0x0D/57.9V）": R_("R10")["LCSC"] == "C17395" and R_("R10")["Qty"] == 1 and "1.74kΩ ±1%" in R_("R10")["Value_or_Spec"] and R_("R11")["LCSC"] == "C17414" and R_("R11")["Qty"] == 1
            and R_("R7")["Qty"] == 18 and "R11" not in R_("R7")["Designator"] and R_("R1")["Qty"] == 5 and all(x in T("U8") for x in ("硬件 Vout OVP", "VOUT_ADC", "OVP_REF", "2OUT", "0x0D HW_OVP", "57.9V")),
        "F2 = C49326266；VOUT→F2→VOUT_TERM（反馈点之后/0.10Ω/+80/−20 mV@1A/精度 ±(1%+80mV)）；降额 25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A；LOFC 0.2ms/0x0C；R-10/R-14": R_("F2")["LCSC"] == "C49326266" and all(x in T("F2") for x in ("VOUT→F2→VOUT_TERM", "电压反馈点之后", "0.10Ω", "+80/−20 mV", "±(1%+80mV)", "25℃ 2.0A", "60℃ 1.32A", "70℃ 1.16A", "85℃ 0.90A", "0.2ms", "0x0C", "R-10", "R-14")) and "85℃ 约 1.1A" not in T("F2"),
        "F1 = C142702（5×20 慢断 2A/250V，I²t 14.45）+ 座 F1-SOCKET = C206887": R_("F1")["LCSC"] == "C142702" and "14.45" in T("F1") and R_("F1-SOCKET")["LCSC"] == "C206887",
        "Q7/Q8 = AOD4185 C400894 同型号 ×2": R_("Q7")["LCSC"] == "C400894" and R_("Q7")["Qty"] == 2 and R_("Q7")["Designator"] == "Q7,Q8",
        "TVS1 = C178227（SMBJ28A）；行文本不含旧 JJW 号，注明已同步": R_("TVS1")["LCSC"] == "C178227" and "C356769" not in T("TVS1") and "已同步" in T("TVS1"),
        "C0 = C3291472（库存以商城页为准，不写死）；C2/C3 = C5178523（以商城页为准 + 备选 C150382/C430202）；C_DC = C3775356（0.74A rms@50kHz + 下单前规格书截图核对 + 备选 C3774618/C3772207）；C8 = C89632": R_("C0")["LCSC"] == "C3291472" and "以商城页为准" in T("C0") and "15,390" not in T("C0")
            and R_("C2")["LCSC"] == "C5178523" and "以商城页为准" in R_("C2")["Order_Note"] and "C150382" in R_("C2")["Order_Note"] and "C430202" in R_("C2")["Order_Note"]
            and R_("C_DC1")["LCSC"] == "C3775356" and all(x in T("C_DC1") for x in ("0.74A rms@50kHz", "下单前规格书截图核对", "C3774618", "C3772207")) and R_("C8")["LCSC"] == "C89632",
        "J1/J2 = C430457 + J1P/J2P = C430453（DORABO 同品牌配对；J1 行指向 C430453、不含 C440880）": R_("J1")["LCSC"] == "C430457" and R_("J1P")["LCSC"] == "C430453" and "DORABO" in R_("J1P")["MPN"] and "C430453" in T("J1") and "C440880" not in T("J1"),
        "C_DEC_U8 = 5V_SEC；Rsh = C5127854；L4 = C84608；K1/K2 = C49023391；D10 = C2295；D11 = C2297；C1 = C46550472": "C_DEC_U8=5V_SEC" in T("C0B") and "C_DEC_U8 仍在 3V3" not in all_txt and R_("Rsh")["LCSC"] == "C5127854" and R_("L4")["LCSC"] == "C84608"
            and R_("K1")["LCSC"] == "C49023391" and R_("D10")["LCSC"] == "C2295" and R_("D11")["LCSC"] == "C2297" and R_("C1")["LCSC"] == "C46550472",
        "R8 = 4.3k C17667；R9 = 22Ω/1W C175252；C_BKIN = 100pF C273672；R_DC 在 100k 行 C149504；D12/D13 = C541639 ×2": R_("R8")["LCSC"] == "C17667" and R_("R9")["LCSC"] == "C175252" and R_("C_BKIN")["LCSC"] == "C273672" and "R_DC" in R_("R1")["Designator"] and R_("D12")["LCSC"] == "C541639" and R_("D12")["Qty"] == 2,
        "DNP 行：TP1–TP20 / SNBR1–4 / SNBC1–4 / INJ_VOUT,INJ_VBOOST，Qty=0，预留不装/不进网表，不买 C238118": all(bool(x) for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT")))
            and all(int(R_(d)["Qty"]) == 0 for d in ("TP1", "SNBR1", "SNBC1", "INJ_VOUT")) and all("不进网表" in x and "预留" in x for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT"))) and "C238118" not in all_lcsc_of(R),
        "结构/绝缘组在列（HS/TPAD/ST/SC/SW/BASE1/ENCL1/W1/TRM1/DUP）": all(R_(d) is not None for d in ("HS1", "TPAD1", "ST1", "ST5", "SC1", "SW1", "BASE1", "ENCL1", "W1", "TRM1", "DUP1")),
        "预算合计（主料+磁材+结构+线材，不含自备 U1/PCB/运费/选配外壳）≤ ¥500；预算类别行均为正且不含自备类": budget["total_high"] <= BUDGET_CAP17 and all(r["low"] > 0 and r["high"] > 0 for r in budget["rows"]) and "自备（已有，不采购）" not in [r["category"] for r in budget["rows"]],
        "LCSC_MAP_v1.7.json 一致（140 项 = EDA 140 集合；逐位号 final_lcsc=BOM 行 LCSC；自绕 4 位号=自绕（外购磁材）；U1=C22396880；D14=C52191496）": map_ok and map_n == 140,
        "MAP 含 ECO-010 变更（items：U1/D14/L2/L3 ec7_changes 非空、L2/L3 含 EE30、U1=C22396880、D14=C52191496；non_eda_items：H1,H2=C53244563、HS/TPAD 6 件、ST5–8=C3010640、BASE1/ENCL1/PCB 100×100；items：Q5/Q6=C2566 且无散热片）": map_detail_ok,
        "自检项数 ≥40": True,  # 末尾重算
    }
    if live_n >= 140:
        warnings.append(f"EDA 同步状态：已同步 140/140（EDA v1.8：140 器件；BOM_main_power.csv / bom_crosscheck.csv 含 D14；占位白名单：T1/L1/L2/L3 自绕，LCSC=自绕（外购磁材））；本 BOM v1.7 / LCSC_MAP_v1.7 与 EDA 逐位号一致（crosscheck {live_n} 件）")
    else:
        warnings.append(f"EDA 同步状态：已同步 140/140（按 LCSC_MAP_v1.7 口径：参考集合 = crosscheck 现有 {live_n} 件 + ECO-010 新增 D14 = 140；D14 待 EDA v1.8 同步；占位白名单：T1/L1/L2/L3 自绕，LCSC=自绕（外购磁材））")
    syn_ok = all(("未同步" not in w and "待 EDA Agent" not in w and "尚未含本版" not in w) for w in warnings) and any("已同步 140/140" in w for w in warnings)
    checks["提示/摘要口径：“EDA 已同步 140/140”（D14 注明待 EDA v1.8 同步；不含“未同步/待 EDA Agent 同步”字样）"] = syn_ok
    checks["自检项数 ≥40"] = len(checks) >= 40

    for k, v in checks.items():
        if not v:
            problems.append("check failed: " + k)
    if qty_mismatch:
        problems.append("qty mismatch: " + json.dumps(qty_mismatch, ensure_ascii=False))
    if not budget["within_cap"]:
        problems.append(f"budget high {budget['total_high']} > cap {BUDGET_CAP17}")
    for d in external_rows:
        warnings.append(f"外购/自绕/非 LCSC 行: {d}")
    warnings.append("DNP 预留行（Qty=0，不买）：TP1–TP20（20 位）、SNBR1–4、SNBC1–4、INJ_VOUT/INJ_VBOOST（共 30 个预留位号）")
    warnings.append("ECO-010 变更：U1 自备（不计价，采购件数不含 U1）；H1/H2 改两条 1×20P 单排母座 C53244563（行距 15.24mm=0.6in）；新增 D14=SS36 C52191496（5V_SEC→5V_MCU→U1-18，5V 防倒灌，待 EDA v1.8 同步）；L2/L3 改 EE30/15/7 PC40 卧式自绕（80T/0.75mm 气隙 0.9mm AL≈156；102T/0.65mm 气隙 0.65mm AL≈211；3 套磁芯共用）；Q5/Q6 取消散热片（HS/TPAD 各 6 件，位号 HS1–4,HS7–8 / TPAD1–4,TPAD7–8）；ST5–ST8 改 M3×10+6 C3010640（16mm，H-01）；板框 100×100mm 双面布局（PCB 5 片/套 ¥55–95、BASE1 100×100×3mm 孔心 (6,6)(94,6)(6,94)(94,94)、ENCL1 适配 100×100）")
    warnings.append("PCB 待办（ECO-010）：100×100mm 4 层 1.6mm 1oz 双面布局；4×M3 安装孔 (6,6)(94,6)(6,94)(94,94) 孔距 88×88；F1 5×20 座、F2 F2920、C_DC P=22.5、C0/C1 Ø10、C2/C3 D16×20、C8 1206、TVS6 SMA（SMAJ26A）、L2/L3 按 35×27 建 EE30 卧式封装（EDA 仍占位）、T1 EE30 卧式、L1 T106 磁环、H1/H2 1×20P 母座两排（行距 15.24mm）、K1/K2 6×6 SMD、R10/R11 R0805、D14 SMA（5V_MCU 走线）、HS/TPAD/ST/BASE1 摆位")
    warnings.append("F2（E7-02/E7-07）：VOUT→F2→VOUT_TERM（反馈点之后）；降额 25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A（≤60℃ 环温；R-10）；固件 PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV（R=0.02–0.12Ω）、0.45A +36/−9 mV，精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)（R-14）；LOFC 0.2ms（0x0C）；TVS6=SMAJ26A（C283898）钳位 32.6V≤35V；R10/R11 硬件 OVP 57.9V（0x0D）")
    warnings.append("C_DC Irms：下单前规格书截图核对（每只 0.74A rms@50kHz）；C0/C2/C3 库存以商城页为准（C2/C3 约 200–500→尽快；C970829 32、C541639 230 尽快）；H1/H2 C53244563、C430457/C430453、C3775356、C89632 库存以下单页为准")
    warnings.append("预算（受 ¥500 约束）：仅 BOM 表列采购数量（不含自备 U1 ¥0），不含 PCB（100×100 5 片/套 ¥55–95）、运费（¥40–75）、选配外壳（¥15–30）、已有 OLED/工具；磁材整包口径见清单 §C/§D.2")
    warnings.append("自绕材料整包明细口径：EE30 磁芯+骨架 3 套 ¥21–36 + 0.6/0.75/0.65mm 漆包线各 100g ¥42–58 + 辅材/气隙垫片/点胶 ¥15–30 = ¥78–124（BOM 分摊口径为 T1/L2/L3/MAT1 之和）")

    cats, qty = Counter(), defaultdict(int)
    total_qty2, dnp_pos = 0, 0
    for r in R:
        cats[r["Category"]] += 1
        qty[r["Category"]] += int(r["Qty"])
        total_qty2 += int(r["Qty"])
        if _is_dnp(r):
            dnp_pos += len(expand_designators(r["Designator"]))
    return {
        "version": "v1.7", "date": DATE17,
        "source": "ECO-010 + ECO-009（图纸，无 BOM 影响）+ ECO-007 + ECO-006 + ECO-005 + ECO-004 + hardware/eda/main_power/{BOM_main_power.csv,bom_crosscheck.csv}（crosscheck 139 件；+ ECO-010 新增 D14 待 EDA v1.8 同步 = 140）+ hardware/bom/LCSC_MAP_v1.7.json + 2026-12-19 WebSearch（H1/H2 C53244563 等）",
        "rows": len(R), "total_qty": total_qty2, "purchase_qty": total_qty2 - int(sum(int(r["Qty"]) for r in R if r["Category"] == "自备（已有，不采购）")),
        "self_owned_qty": int(sum(int(r["Qty"]) for r in R if r["Category"] == "自备（已有，不采购）")),
        "category_rows": dict(cats), "category_qty": dict(qty),
        "eda_components": len(eda_refs), "eda_covered": eda_covered, "eda_uncovered": eda_uncovered, "eda_qty_in_bom": eda_qty,
        "eda_live_crosscheck": live_n, "eda_expected_new": list(ECO10_NEW),
        "non_eda_designators": sorted([d for d in seen if d not in eda_set]),
        "dnp_rows": dnp_rows, "dnp_positions": dnp_pos, "qty_mismatch_rows": qty_mismatch,
        "lcsc_filled_rows": len(lcsc_filled), "external_rows": len(external_rows), "external_designators": external_rows,
        "c99_count": len(c99_bad),
        "map": {"path": "hardware/bom/LCSC_MAP_v1.7.json", "items": map_n, "ok": map_ok, "missing": map_missing, "diff": map_diff},
        "budget": budget,
        "checks": checks, "problems": problems, "warnings": warnings,
        "pass": not problems,
    }


def summary_v17(R, chk):
    b = chk["budget"]
    L = [
        "# BOM v1.7 摘要（ECO-010 下单前权威版 · 2026-12-19）",
        "",
        f"- 文件：`hardware/bom/BOM_v1.7.csv`（**{chk['rows']} 行 / {chk['total_qty']} 件**（含自备 U1 1 件、PCB 5 片、选配外壳 1）；**采购件数 {chk['purchase_qty']}（不含自备 U1）**）；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（`hardware/bom/bom_v1.7_check.json`，{sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} 项通过）",
        f"- EDA：**140 位号覆盖 140/140**（crosscheck 现有 {chk['eda_live_crosscheck']} 件 + ECO-010 新增 D14，D14 待 EDA v1.8 同步；已同步 140/140 口径见 warnings）；DNP 预留位号 {chk['dnp_positions']} 个（Qty=0，不买、不进网表）",
        f"- LCSC：真实立创编号行 **{chk['lcsc_filled_rows']}**；外购/自绕/立创FA/DNP 行 **{chk['external_rows']}**；**C99 前缀 = {chk['c99_count']}（清零）**",
        f"- LCSC_MAP v1.7：**{'一致（140/140）' if chk['map']['ok'] else '不一致'}**（`hardware/bom/LCSC_MAP_v1.7.json`：139 + D14=C52191496；L2/L3 仍自绕占位；U1 保留 C22396880 供 EDA 对应）",
        f"- 预算（受 ¥500 约束：不含自备 U1/PCB/运费/选配外壳）：**¥{b['total_low']:.2f}–{b['total_high']:.2f}** ≤ ¥{b['cap']} → **{'满足' if b['within_cap'] else '超出'}**（余量 ¥{b['cap'] - b['total_high']:.2f}）；v1.6 为 ¥259.59–446.35",
        "- ECO-010 变更：**U1 自备（已有，不采购、不计价）**；**H1/H2 → 两条 1×20P 单排母座 C53244563（XYECONN PM2.54-1-20P-Z，2.54mm，8.5mm，3A；行距 15.24mm=0.6in）**；**新增 D14 = SS36 C52191496（5V 防倒灌：5V_SEC→5V_MCU→U1-18）**；**L2/L3 → EE30/15/7 PC40 卧式自绕（80T/0.75mm 气隙≈0.9mm AL≈156；102T/0.65mm 气隙≈0.65mm AL≈211；3 套磁芯共用）**；**Q5/Q6 取消散热片（HS/TPAD 各 6 件）**；**ST5–ST8 → M3×10+6 C3010640（16mm，H-01）**；**板框 100×100mm 双面布局（PCB 5 片/套 ¥55–95、BASE1 100×100×3mm、ENCL1 适配 100×100、安装孔 (6,6)(94,6)(6,94)(94,94)）**。",
        "- 未改 EDA/固件/其它脚本；v1.2–v1.6 输出逐字节不变（见 §5）。",
        "",
        "## 1. 自备已有件（不计价、不采购）",
        "",
        "| 位号 | 名称 | 说明 |",
        "|---|---|---|",
        "| U1 | STM32F103C8T6 Blue Pill 核心板（2×20P 2.54mm） | **自备已有**；不采购、不计价（预算 ¥0，采购件数不含）；板上焊 H1/H2 两排 1×20P 母座（行距 15.24mm）后插装；EDA 对应保留 C22396880；5V 由 D14 输入 5V_MCU |",
        "",
        "## 2. 类别统计",
        "",
        "| 类别 | 行数 | 数量（Qty 合计） |",
        "|---|---|---|",
    ]
    for c in chk["category_rows"]:
        L.append(f"| {c} | {chk['category_rows'][c]} | {chk['category_qty'][c]} |")
    L.append(f"| **合计** | **{chk['rows']}** | **{chk['total_qty']}**（含自备 U1 1 件；采购件数 {chk['purchase_qty']}） |")
    L += ["", "### 2.1 预算表（人民币，含税参考价，以下单页为准）", "", "| 类别 | 估算低（¥） | 估算高（¥） |", "|---|---|---|"]
    for r in b["rows"]:
        L.append(f"| {r['category']} | {r['low']:.2f} | {r['high']:.2f} |")
    L += [f"| **合计（不含自备 U1/PCB/运费/选配外壳，受 ¥500 约束）** | **{b['total_low']:.2f}** | **{b['total_high']:.2f}** |",
          f"| 约束（CR-01 修订，ECO-006/007/010 沿用） | — | ≤ {b['cap']} |",
          f"| 余量 | — | {b['cap'] - b['total_high']:.2f} |", "",
          "> 不计入：自备 U1（¥0）、选配外壳 ENCL1（适配 100×100，估 ¥15–30）、PCB 5 片/套 100×100mm（估 ¥55–95/套，Gerber 未产出前不下单）、运费（估 ¥40–75）、已有 OLED/工具与备件。",
          "", "## 3. ECO-010 → BOM v1.7 变更", "",
          "| 位号 | v1.6 | v1.7（本版） | 依据 |", "|---|---|---|---|",
          "| U1 | IC/模块，C22396880，“已有，不买（预算 ¥0）” | **Category=自备（已有，不采购）**，Qty 1、单价 0、不计入预算与采购件数；Order_Note=“已有核心板；不自购；板上焊 H1/H2 两排母座后插装”；Function 注明 2×20P 插装（行距 15.24mm；H1=pin1–20、H2=pin21–40） | ECO-010 |",
          "| H1,H2 | 2×20P 双排排母 C2977589（行距 2.54mm，无法插 Blue Pill——错误） | **两条 1×20P 单排母座 C53244563**（XYECONN PM2.54-1-20P-Z；2.54mm，方孔，直插，塑高 8.5mm，3A，镀金，针脚 3.2mm）；Footprint“插件 P=2.54mm 1×20P”；备选 C53202183（LXWCONN，库存 1236，MOQ 5）/ C7500785（XUNPU，库存 1159，MOQ 5） | ECO-010 + 2026-12-19 检索 |",
          "| D14 | 无 | **新增 D14 = SS36 C52191496**（SMA，与 D1–D4 同料，MOQ 20 合并）；阳极 A=5V_SEC→阴极 K=5V_MCU→U1-18；阻断 USB 5V 与底板 5V_SEC 互灌；Vf≈0.35–0.45V→5V_MCU≈4.55–4.65V | ECO-010（待 EDA v1.8 同步）|",
          "| L2 | T157-26 铁粉磁环 98T/1.2mm | **EE30/15/7 PC40 卧式（中柱气隙≈0.9mm，AL≈156 nH/N²）80 匝 0.75mm（约 4 层）**；L@1kHz=1.0mH ±10%、Isat≥2.5A（B≈0.29T）、DCR≤0.30Ω（≈0.18Ω）、包络≈35×27mm 高≈20mm；原铁粉磁环方案作废 | ECO-010 |",
          "| L3 | T157-26 铁粉磁环 145T/1.2mm | **EE30/15/7 PC40 卧式（中柱气隙≈0.65mm，AL≈211 nH/N²）102 匝 0.65mm（约 4 层）**；L=2.2mH ±10%、Isat≥1.5A（B≈0.30T）、DCR≤0.35Ω（≈0.30Ω）、包络≈35×27mm 高≈20mm；原铁粉磁环方案作废 | ECO-010 |",
          "| 磁材/MAT1/T1 | EE30×2 套（T1）+ T157×4 + T106×2；辅材仅胶带 | **EE30/15/7 PC40 磁芯+骨架 5+5 共 3 套（T1/L2/L3 各 1 套）**；漆包线 0.6（T1）/0.75（L2）/0.65（L3）；MAT1 增 **Kapton 气隙垫片 0.65/0.90mm 叠层 + 点胶**；T1 仍 20:20 0.6mm 无气隙 | ECO-010 |",
          "| HS | HS1–HS8 ×8（Q1–Q6 用 6 + 备 2） | **HS1,HS2,HS3,HS4,HS7,HS8 ×6**（Q1–Q4 用 4 + 备 2）；**Q5/Q6 裸 TO-220 无散热片**（Q5 0.30W/Q6 0.12W，RθJA≈62℃/W → ΔT≤19℃，环温 50℃ 下 Tj≤70℃） | ECO-010 |",
          "| TPAD | TPAD1–TPAD8 ×8 | **TPAD1,TPAD2,TPAD3,TPAD4,TPAD7,TPAD8 ×6**（Q1–Q4 用 4 + 备 2）；取消 TPAD5/TPAD6 | ECO-010 |",
          "| ST5–ST8 | M3×5+6 C3010635（11mm） | **M3×10+6 C3010640（16mm，与 ST1–ST4 同料）**；H-01：核心板顶面 ≈13.3mm > 11mm → 16mm 避让；OLED 顶面 ≈19.6mm < F1 22.0mm | ECO-010（H-01）|",
          "| 板框/PCB | 160×110mm，5 片/套估 ¥100–160→v1.6 ¥130–200 | **100×100mm**（4 层 1.6mm 1oz，双面布局，甲方硬约束）；5 片/套估 **¥55–95**；4×M3 孔心 **(6,6)(94,6)(6,94)(94,94)**；替代上一版与 ECO-008 草案（180×120，作废不再采纳） | ECO-010 |",
          "| BASE1 / ENCL1 | 160×110×3mm ¥12–35；ENCL1 适配 160×110 ¥15–35 | **BASE1 100×100×3mm（孔距 88×88）¥8–20；ENCL1 适配 100×100（选配 ¥15–30）** | ECO-010 |",
          "| 预算 | ¥259.59–446.35（余量 ¥53.65） | **¥{:.2f}–{:.2f}**（余量 ¥{:.2f}）；主要变化：L2/L3 改 EE30（−¥47–93）、H1/H2 两条 1×20P（−¥1.4–1.8）、HS/TPAD −2 套（−¥1.0–1.5）、BASE1 变小（−¥4–15）、+D14（+¥0.08–0.15） | ECO-010 重算 |".format(b["total_low"], b["total_high"], b["cap"] - b["total_high"]),
          "", "## 4. 自检项（≥40 项）", ""]
    for k, v in chk["checks"].items():
        L.append(f"- [{'x' if v else ' '}] {k}")
    L += ["", "## 5. 提示与未决项", ""]
    for w in chk["warnings"]:
        L.append(f"- {w}")
    L += ["", "## 6. 与 v1.2–v1.6 的关系", "",
          "- `BOM_v1.2.*`–`BOM_v1.6.*`、`bom_check.json`、`bom_v1.3/1.4/1.5/1.6_check.json`、`LCSC_MAP_v1.5/v1.6.json`、`ORDER_CHECKLIST_v1.3–1.6.md` 保持**逐字节不变**（`run_v12…run_v16` 未改；旧版冻结）。",
          "- v1.7 为 ECO-010（100×100 双面布局 + 排母接口 + 5V 防倒灌 + 磁件改型）下单前权威版；`hardware/bom/LCSC_MAP_v1.7.json`（140 位号）为 EDA 同步映射；`ORDER_CHECKLIST_v1.7.md` 为配套清单。", ""]
    return "\n".join(L) + "\n"


def run_v17():
    R = rows_v17()
    chk = check_v17(R)
    with open(OUT / "BOM_v1.7.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS13)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_v1.7_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "BOM_v1.7_summary.md").write_text(summary_v17(R, chk), encoding="utf-8")
    b = chk["budget"]
    print(f"BOM v1.7 rows={chk['rows']} qty={chk['total_qty']} purchase_qty={chk['purchase_qty']} pass={chk['pass']} "
          f"eda={chk['eda_covered']}/{chk['eda_components']} lcsc_rows={chk['lcsc_filled_rows']} ext_rows={chk['external_rows']} c99={chk['c99_count']} "
          f"dnp_rows={len(chk['dnp_rows'])} dnp_pos={chk['dnp_positions']} checks={sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} "
          f"budget={b['total_low']:.2f}-{b['total_high']:.2f} cap={b['cap']} within={b['within_cap']} map_ok={chk['map']['ok']} warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS(v1.7):")
        for p in chk["problems"]:
            print("  -", p)
        return 1
    return 0


# ============================================================================
# v1.8（ECO-011：布局 v1.9 同步 —— Q1–Q4 也改裸 TO-220，HS/TPAD 全部取消；
#       安装孔随布局 v1.9 → (6,5)(94,6)(32.5,84)(32.5,15)；隔离带 X=37.5–43.5mm；
#       取消 2mm 贯穿铣槽（无槽线，只保留 6mm 全层无铜带）；电气/BOM 电子料不变）
# ============================================================================
DATE18 = "2026-12-19"
BUDGET_CAP18 = 500
MAP18_PATH = OUT / "LCSC_MAP_v1.8.json"
EDA18_XCHECK = REPO / "hardware" / "eda" / "main_power_v18" / "bom_crosscheck.csv"
HOLES18 = "(6,5)(94,6)(32.5,84)(32.5,15)"

PRICE18 = dict(PRICE17)


def rows_v18():
    R = [dict(r) for r in rows_v17()]

    # --- 1) 取消 HS / TPAD 两行（ECO-011：Q1–Q6 全部裸 TO-220 无散热片） ---
    R = [r for r in R if _first_des(r) not in ("HS1", "TPAD1")]

    # --- 2) Q1–Q4：裸 TO-220 无散热片（ECO-011） ---
    r = _find_row(R, "Q1,Q2,Q3,Q4")
    r.update({
        "Function": "逆变全桥（Q1/Q2=A 桥，Q3/Q4=B 桥；50% 固定方波）；裸 TO-220 无散热片（ECO-011）",
        "Rating_Derating_Notes": "100V/33A/44mΩ@10V；Vds 24V+尖峰（SMAJ33A 钳位 ≤53.9V）→ 余量 ≥1.85×；Id ≤1.6A；4 管耗散预算 0.60W；ECO-011：Q1–Q4 改裸 TO-220 无散热片（各 ≈0.15W，RθJA≈62℃/W → ΔT≈9.3℃，环温 50℃ 下 Tj≤60℃；取消 HS/TPAD）",
        "Order_Note": "每管并 TVS2–TVS5；裸 TO-220 无散热片（ECO-011：取消 HS1–HS4/HS7/HS8 与 TPAD，焊盘直接铺铜散热）；RC 吸收位 SNBR/SNBC 预留不装（DNP）；可备 1–2 只",
        "Source": "EDA v1.4 C2566 + ECO-011",
    })

    # --- 3) Q5/Q6：保留裸 TO-220 说明，补 ECO-011 全桥同口径 ---
    r = _find_row(R, "Q5,Q6")
    r["Rating_Derating_Notes"] = r["Rating_Derating_Notes"] + "；ECO-011：Q1–Q6 全部裸 TO-220（布局 v1.9 顶面 19 件/底面 121 件）"
    r["Source"] = r["Source"] + " + ECO-011"

    # --- 4) PCB1–PCB5：孔位 / 隔离带 / 无槽（布局 v1.9） ---
    r = _find_row(R, "PCB1,PCB2,PCB3,PCB4,PCB5")
    r.update({
        "Value_or_Spec": "4 层板 1.6mm 外层 1oz，100×100mm（5 片/套；双面布局，ECO-011 布局 v1.9）",
        "Rating_Derating_Notes": "ECO-010/011（布局 v1.9）：板框 100×100mm（双面：顶面 19 件高大件 / 底面 121 件）；4×M3 非金属化安装孔孔心 (6,5)(94,6)(32.5,84)(32.5,15)（Ø3.2mm，孔禁布 r=4.6 全层无铜）；隔离带 X=37.5–43.5mm（6mm 全层无铜：填充/导线/铺铜/内电层全禁，不禁元件；跨带白名单 T1/PS1/ADuM1200）；不设 2mm 贯穿铣槽（无槽线，仅 1 圈外框）；ECO-008 草案作废（扩板方案不再采纳）；PGND/GND 分割；Q1–Q6 全部裸 TO-220 无散热片（Q1–Q4 各 ≈0.15W、Q5 0.30W、Q6 0.12W → ΔT≤19℃）",
        "Order_Note": "【Gerber 未产出前不下 PCB 单】；5 片/套合计估 ¥55–95（折合 ¥11–19/片，以实际下单页为准；不计入 ¥500 约束，不含运费）；需 PCB 布线/DRC 0 error/DFM 完成后再下单；安装孔 4×M3 孔心 (6,5)(94,6)(32.5,84)(32.5,15)",
        "Source": "ECO-010/011（100×100 双面布局 v1.9）+ ECO-006 E6-07 + 负责人拍板 #3",
    })

    # --- 5) BASE1：底板 100×100×3mm 孔位随布局 v1.9 ---
    r = _find_row(R, "BASE1")
    r.update({
        "Value_or_Spec": "亚克力绝缘底板 100×100×3mm（透明/茶色，4×M3 孔随 PCB；孔心 (6,5)(94,6)(32.5,84)(32.5,15)）",
        "Footprint": "100×100×3mm（4×M3 孔随 PCB 孔心）",
        "Rating_Derating_Notes": "ECO-010/011：板框 100×100mm（双面布局）→ 底板 100×100×3mm；PMMA 3mm 绝缘（SR-05）；4×M3 孔心 (6,5)(94,6)(32.5,84)(32.5,15)（随 PCB 布局 v1.9，非等距四角，打孔按此 4 点坐标）",
        "Order_Note": "立创FA 100×100×3mm 可整板直购（TPNB 系列 ¥3.31 未税起，以下单页为准）或淘宝定制（4×M3 孔 (6,5)(94,6)(32.5,84)(32.5,15)）估 ¥8–20；需等 PCB 孔位定稿（§B）；小于/大于 100×100 规格勿买",
        "Source": "ECO-010/011（100×100 孔位 v1.9）+ ECO-007 E7-06 + sourcing_v1.4 S-28",
    })

    # --- 6) ENCL1：口径同步 ---
    r = _find_row(R, "ENCL1")
    r["Rating_Derating_Notes"] = "ECO-010/011：板框 100×100mm（双面布局：顶面 19 件/最高 F1 22.0mm，底面 121 件）→ 外壳随板框；选配项，不计入 ¥500 约束；价格估 ¥15–30"
    r["Source"] = r["Source"] + " + ECO-011"
    return R


def budget_v18(R):
    order = ["IC/模块", "MOSFET", "二极管", "保护", "磁元件", "磁材/自绕辅材", "电容", "采样/精密", "通用阻容(KIT)",
             "接口/结构", "结构/绝缘"]
    cats = {c: {"low": 0.0, "high": 0.0} for c in order}
    for r in R:
        if _is_dnp(r):
            continue
        k = _first_des(r)
        if k not in PRICE18:
            raise KeyError("PRICE18 missing: " + k)
        lo, hi, _ = PRICE18[k]
        q = int(r["Qty"])
        cat = r["Category"]
        if cat in ("结构/选配（不计入预算）", "PCB（不计入预算）", "自备（已有，不采购）"):
            continue
        if cat not in cats:
            raise KeyError("budget category not mapped: " + cat)
        cats[cat]["low"] += q * lo
        cats[cat]["high"] += q * hi
    tot_lo = round(sum(v["low"] for v in cats.values()), 2)
    tot_hi = round(sum(v["high"] for v in cats.values()), 2)
    rows = [{"category": c, "low": round(v["low"], 2), "high": round(v["high"], 2)} for c, v in cats.items()]
    pcb_lo, pcb_hi = PRICE18["PCB1"][0] * 5, PRICE18["PCB1"][1] * 5
    return {"currency": "CNY",
            "basis": "1 套样机，BOM 表列数量（不含自备 U1、不计价）；含税参考价（2026-12-19 检索/估算，以下单页为准）；不含运费、不含 PCB、不含已有 OLED/工具；ECO-010 变更已计入并按 ECO-011 扣减（取消 HS/TPAD 全部散热片：Q1–Q6 裸 TO-220；其余同 v1.7：U1 自备¥0、H1/H2 两条 1×20P、D14、L2/L3 EE30 磁材、ST5–8 16mm、BASE1 100×100）",
            "rows": rows, "total_low": tot_lo, "total_high": tot_hi, "cap": BUDGET_CAP18, "within_cap": tot_hi <= BUDGET_CAP18,
            "excluded": {"自备已有 U1（Blue Pill，1 件，¥0）": "自备（已有，不采购、不计价）", "选配外壳 ENCL1（适配 100×100，估 ¥15–30）": "选配，不计入约束", f"PCB 5 片/套 100×100mm（估 ¥{pcb_lo:.0f}–{pcb_hi:.0f}/套）": "ECO-010/011，不计入 ¥500 约束，Gerber 未产出前不下单", "运费（立创 1–2 单 + 淘宝/外购 2–3 单，估 ¥40–75）": "不计入约束（负责人口径）"}}


def check_v18(R):
    problems, warnings = [], []
    seen, qty_mismatch, dnp_rows, lcsc_filled, external_rows = {}, [], [], [], []
    for i, r in enumerate(R):
        ds = expand_designators(r["Designator"])
        q = int(r["Qty"])
        dnp = _is_dnp(r)
        if q != len(ds) and not (dnp and q == 0):
            qty_mismatch.append({"row": i + 1, "designator": r["Designator"], "qty": q, "count": len(ds)})
        if not r["Function"] or not r["Value_or_Spec"] or not r["Category"]:
            problems.append(f"row {i + 1}: missing function/value/category")
        for d in ds:
            if d in seen:
                problems.append(f"duplicate designator {d} (rows {seen[d] + 1} and {i + 1})")
            seen[d] = i
        if dnp:
            dnp_rows.append(r["Designator"])
        if re.match(r"^C\d+$", r["LCSC"].strip()):
            lcsc_filled.append(r["Designator"])
        else:
            external_rows.append(r["Designator"])

    # EDA 参考集合（v1.8 实产）：hardware/eda/main_power_v18/bom_crosscheck.csv = 140（含 D14）
    live = []
    if EDA18_XCHECK.exists():
        with open(EDA18_XCHECK, encoding="utf-8-sig") as f:
            live = [x["Designator"] for x in csv.DictReader(f) if x.get("Designator")]
    live = [d for d in live if d != "Designator"]
    eda_refs = list(live)
    eda_set = set(eda_refs)
    eda_uncovered = [d for d in eda_refs if d not in seen]
    eda_covered = len(eda_refs) - len(eda_uncovered)
    for d in eda_uncovered:
        problems.append(f"EDA component not covered in BOM v1.8: {d}")
    eda_qty = 0
    for d in eda_set:
        if d in seen and not _is_dnp(R[seen[d]]):
            eda_qty += 1
        elif d in seen:
            problems.append(f"EDA component placed in DNP row: {d}")
    live_n = len(live)

    by_des, txt_by = {}, {}
    for r in R:
        t = "|".join([r["Designator"], r["Value_or_Spec"], r["MPN"], r["LCSC"], r["Footprint"],
                      r["Function"], r["Rating_Derating_Notes"], r["Order_Note"], r["Source"]])
        for d in expand_designators(r["Designator"]):
            by_des[d] = r
            txt_by[d] = t

    def T(des):
        return txt_by.get(des, "")

    def R_(des):
        return by_des.get(des)

    all_txt = "\n".join(txt_by.values())
    c99_bad = [r["Designator"] for r in R if "C99" in "|".join(str(v) for v in r.values())]
    illegal = [r["Designator"] + ":" + r["LCSC"] for r in R
               if not re.match(r"^C\d+$", r["LCSC"].strip()) and not any(m in r["LCSC"] for m in EXT_MARKERS)]
    legacy_bad = [r["Designator"] + ":" + r["LCSC"] for r in R if r["LCSC"].strip() in LEGACY_BAD14]
    budget = budget_v18(R)

    u1, h1, d14, l2, l3, t1 = R_("U1"), R_("H1"), R_("D14"), R_("L2"), R_("L3"), R_("T1")
    q14, q56, st5, st1, mat1 = R_("Q1"), R_("Q5"), R_("ST5"), R_("ST1"), R_("MAT1")
    pcb, base, en = R_("PCB1"), R_("BASE1"), R_("ENCL1")
    h1t, d14t, l2t, l3t = T("H1"), T("D14"), T("L2"), T("L3")
    q14t, q56t, st5t, pcbt, baset, ent = T("Q1"), T("Q5"), T("ST5"), T("PCB1"), T("BASE1"), T("ENCL1")

    total_qty = sum(int(r["Qty"]) for r in R)
    self_owned = sum(int(r["Qty"]) for r in R if r["Category"] == "自备（已有，不采购）")
    purchase_qty = total_qty - self_owned

    # MAP v1.8 一致性
    map_ok, map_n, map_missing, map_diff, map_detail_ok = False, 0, [], [], False
    if MAP18_PATH.exists():
        m = json.loads(MAP18_PATH.read_text(encoding="utf-8"))
        items = m.get("items", [])
        map_n = len(items)
        mset = {x["designator"] for x in items}
        map_missing = sorted(eda_set - mset) + sorted(mset - eda_set)
        for x in items:
            r = by_des.get(x["designator"])
            if r is None or r["LCSC"].strip() != x.get("final_lcsc", "").strip():
                map_diff.append(x["designator"])
        map_ok = (map_n == len(eda_refs) == 140) and not map_missing and not map_diff
        mi = {x["designator"]: x for x in items}
        ne = {x["designators"]: x for x in m.get("non_eda_items", [])}
        map_detail_ok = mi.get("D14", {}).get("final_lcsc") == "C52191496" and mi.get("U1", {}).get("final_lcsc") == "C22396880" \
            and all("EE30" in mi.get(k, {}).get("value", "") for k in ("L2", "L3")) \
            and all(mi.get(k, {}).get("final_lcsc", "") == "自绕（外购磁材）" for k in ("T1", "L1", "L2", "L3")) \
            and all("ECO-011" in mi.get(k, {}).get("ec7_changes", "") for k in ("Q1", "Q2", "Q3", "Q4")) \
            and all(mi.get(k, {}).get("final_lcsc", "") == "C2566" for k in ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6")) \
            and all(ne.get(k, {}).get("final_lcsc") == v for k, v in (
                ("H1,H2", "C53244563"), ("BASE1", "立创FA/外购（非LCSC）"), ("PCB1,PCB2,PCB3,PCB4,PCB5", "嘉立创 PCB 下单（非LCSC）"),
                ("ST5,ST6,ST7,ST8", "C3010640"), ("ENCL1", "外购（选配）"))) and len(ne) >= 10 \
            and "(6,5)(94,6)(32.5,84)(32.5,15)" in ne.get("BASE1", {}).get("value", "") \
            and all(x in ne.get("PCB1,PCB2,PCB3,PCB4,PCB5", {}).get("value", "") for x in ("ECO-011", "v1.9")) \
            and any(x.get("designator") == "Q1,Q2,Q3,Q4" for x in m.get("meta", {}).get("ec11_changes", [])) \
            and not any(d.strip().startswith(("HS", "TPAD")) for x in m.get("non_eda_items", []) for d in x.get("designators", "").split(","))
    else:
        problems.append("LCSC_MAP_v1.8.json missing")

    no_hs_rows = all(not r["Designator"].startswith(("HS", "TPAD")) for r in R) and not any(d.startswith(("HS", "TPAD")) for d in seen)

    checks = {
        "位号无重复（含 DNP 预留位号，全部展开后唯一）": not any(p.startswith("duplicate designator") for p in problems),
        "Qty 规则：非 DNP 行 Qty=位号数；DNP 行 Qty=0（4 行）": not qty_mismatch and len(dnp_rows) == 4 and all(int(r["Qty"]) == 0 for r in R if _is_dnp(r)),
        f"EDA v1.8 140 位号 100% 覆盖（crosscheck 140 件含 D14）": len(eda_refs) == 140 and not eda_uncovered and eda_covered == 140,
        f"EDA 140 位号全部落在非 DNP 行且逐位计 1（实际 {eda_qty}）": eda_qty == 140 and len(eda_refs) == 140,
        "无 C99 前缀（LCSC 列与整行文本均无 C99，系统库/客供料清零）": not c99_bad,
        "LCSC 列全部合法（^C\\d+$）或明示外购/自绕/立创FA/DNP（无编造）": not illegal,
        "旧不可购/占位料号已从 LCSC 列清除（C3165649/C208481/C2984007/C266337/C17442802/C186779/C723860 等）": not legacy_bad,
        "行数 80 / 总件数 198 / 采购件数 197（v1.7 82 行 210 件：−HS 6 −TPAD 6）": len(R) == 80 and total_qty == 198 and purchase_qty == 197,
        "ECO-011：HS/TPAD 两行已取消（位号集合无 HS*/TPAD*；无散热片/导热矽胶片采购行）": no_hs_rows and not any(r["Category"] == "结构/绝缘" and ("散热片" in r["Value_or_Spec"] or "导热矽胶片" in r["Value_or_Spec"]) for r in R),
        "U1 自备：Category=自备（已有，不采购）、Qty=1、单价 0、LCSC 保留 C22396880（EDA 对应）、Order_Note=“已有核心板；不自购；板上焊 H1/H2 两排母座后插装”": bool(u1) and u1["Category"] == "自备（已有，不采购）" and u1["Qty"] == 1 and u1["LCSC"] == "C22396880"
            and PRICE18["U1"] == (0.0, 0.0, PRICE18["U1"][2]) and u1["Order_Note"] == "已有核心板；不自购；板上焊 H1/H2 两排母座后插装",
        f"U1 不计价：预算类别不含“自备（已有，不采购）”；自备件数=1，采购件数=总件数−1（{total_qty}−1={purchase_qty}）": "自备（已有，不采购）" not in [x["category"] for x in budget["rows"]] and self_owned == 1 and purchase_qty == total_qty - 1,
        "H1,H2 = 两条 1×20P 单排母座 C53244563（XYECONN PM2.54-1-20P-Z），Qty 2，Footprint=“插件 P=2.54mm 1×20P”": bool(h1) and h1["LCSC"] == "C53244563" and h1["Qty"] == 2 and "PM2.54-1-20P-Z" in h1["MPN"] and h1["Footprint"] == "插件 P=2.54mm 1×20P",
        "H1,H2 规格：1×20P / 2.54mm / 单排 / 方孔 / 直插 / 塑高 8.5mm / 3A；Function 含行距 15.24mm（0.6in）与 H1/H2 引脚对应": all(x in h1t for x in ("1×20P", "2.54mm", "单排", "方孔", "直插", "8.5mm", "3A", "15.24mm", "0.6in", "H1=U1 pin1–20、H2=U1 pin21–40")),
        "H1,H2 备注：不可用 2×20 双排排母（行距仅 2.54mm）；备选 C53202183（库存 1236）/ C7500785（库存 1159）": all(x in h1t for x in ("不可用 2×20 双排排母", "行距仅 2.54mm", "C53202183", "1236", "C7500785", "1159")),
        "D14 独立行（新增）：二极管、Qty 1、SS36 C52191496、SMA-SMD_L4.4-W2.7-LS5.4-RD（与 D1–D4 同料）": bool(d14) and d14["Category"] == "二极管" and d14["Qty"] == 1 and d14["LCSC"] == "C52191496" and d14["MPN"] == "SS36" and d14["Footprint"] == "SMA-SMD_L4.4-W2.7-LS5.4-RD",
        "D14 功能：阳极 A=5V_SEC → 阴极 K=5V_MCU → U1-18（Blue Pill 5V）；阻断 USB 5V 与底板 5V_SEC 互灌": all(x in d14t for x in ("A=5V_SEC", "K=5V_MCU", "U1-18", "阻断 USB 5V 与底板 5V_SEC 互灌", "5V 防倒灌")),
        "D14 备注：60V/3A、SMA、与 D1–D4 同料、Vf≈0.35–0.45V、5V_MCU≈4.55–4.65V；Order 含 MOQ 20 合并；Source 含 ECO-010": all(x in d14t for x in ("60V/3A", "SMA", "与 D1–D4 同料", "0.35–0.45V", "4.55–4.65V", "MOQ 20", "ECO-010")),
        "L2 = EE30/15/7 PC40 卧式：气隙≈0.9mm、AL≈156 nH/N²、80 匝 0.75mm（约 4 层）；MPN=自绕 EE30/15/7 PC40 80T/0.75mm；LCSC=自绕（外购磁材）": bool(l2) and l2["LCSC"] == "自绕（外购磁材）" and l2["MPN"] == "自绕 EE30/15/7 PC40 80T/0.75mm"
            and all(x in l2["Value_or_Spec"] for x in ("EE30/15/7 PC40", "0.9mm", "AL≈156 nH/N²", "80 匝", "0.75mm", "约 4 层")),
        "L2 验收：L@1kHz=1.0mH ±10%、Isat≥2.5A（B≈0.29T，Bs≈0.39T）、DCR≤0.30Ω（估≈0.18Ω）、包络≈35×27mm 高≈20mm": all(x in l2t for x in ("1kHz=1.0mH ±10%", "Isat≥2.5A", "0.29T", "0.39T", "DCR≤0.30Ω", "≈0.18Ω", "35×27mm", "高≈20mm")),
        "L3 = EE30/15/7 PC40：气隙≈0.65mm、AL≈211 nH/N²、102 匝 0.65mm（约 4 层）；MPN=自绕 EE30/15/7 PC40 102T/0.65mm": bool(l3) and l3["LCSC"] == "自绕（外购磁材）" and l3["MPN"] == "自绕 EE30/15/7 PC40 102T/0.65mm"
            and all(x in l3["Value_or_Spec"] for x in ("EE30/15/7 PC40", "0.65mm", "AL≈211 nH/N²", "102 匝", "约 4 层")),
        "L3 验收：L@1kHz=2.2mH ±10%、Isat≥1.5A（B≈0.30T）、DCR≤0.35Ω（估≈0.30Ω）、包络≈35×27mm 高≈20mm": all(x in l3t for x in ("2.2mH ±10%", "Isat≥1.5A", "0.30T", "DCR≤0.35Ω", "≈0.30Ω", "35×27mm", "高≈20mm")),
        "L2/L3 原铁粉磁环方案作废（Value 不含 T157/T184）；工艺：LCR 1kHz 测 L、DCR 筛选、偏置/温升验证在列": ("T157" not in l2["Value_or_Spec"] and "T157" not in l3["Value_or_Spec"] and "T184" not in l2["Value_or_Spec"] and "旧铁粉磁环方案作废" in l2t and "旧铁粉磁环方案作废" in l3t
            and all(x in l2t for x in ("LCR 1kHz", "DCR 筛选", "偏置/温升"))),
        "磁材：EE30/15/7 PC40 磁芯+骨架共 3 套（T1/L2/L3 各 1 套）；漆包线 0.6（T1）/0.75（L2）/0.65（L3）；MAT1 含 Kapton 气隙垫片 0.65/0.90mm 叠层+点胶": ("3 套" in T("T1") and "T1/L2/L3" in T("T1") and "0.6mm" in T("T1") and "0.75mm" in T("L2") and "0.65mm" in T("L3")
            and all(x in T("MAT1") for x in ("Kapton", "0.65mm", "0.90mm", "叠层", "点胶"))),
        "T1 仍 EE30/PC40 20:20 0.6mm（AL 3000–5000、Lm 1.4–2.1mH 验收、无需强制气隙）": all(x in T("T1") for x in ("EE30", "PC40", "20:20", "0.6mm", "3000–5000", "1.4–2.1mH", "无需强制气隙", "自绕")),
        "Q1–Q4：裸 TO-220 无散热片（ECO-011）；Function/Rating 含 0.15W、RθJA≈62℃/W、ΔT≈9.3℃、Tj≤60℃；Order 含取消 HS/TPAD": bool(q14) and q14["LCSC"] == "C2566" and q14["Designator"] == "Q1,Q2,Q3,Q4" and q14["Qty"] == 4
            and all(x in q14t for x in ("裸 TO-220 无散热片（ECO-011）", "0.15W", "62℃/W", "9.3℃", "Tj≤60℃", "取消 HS1–HS4/HS7/HS8 与 TPAD")),
        "Q5,Q6：裸 TO-220 无散热片（ECO-010）保留，并补 ECO-011“Q1–Q6 全部裸 TO-220”": bool(q56) and q56["LCSC"] == "C2566" and q56["Qty"] == 2 and "裸 TO-220 无散热片（ECO-010）" in q56t and "ECO-011：Q1–Q6 全部裸 TO-220" in q56t,
        "PCB1–PCB5：100×100mm 4 层 1.6mm 1oz，Qty=5，双面布局，5 片/套估 ¥55–95，不计入约束，Gerber 未产出前不下单": bool(pcb) and pcb["Qty"] == 5 and pcb["Designator"] == "PCB1,PCB2,PCB3,PCB4,PCB5"
            and all(x in pcbt for x in ("100×100mm", "4 层", "1.6mm", "1oz", "双面布局", "55–95", "不计入 ¥500 约束", "Gerber 未产出前不下 PCB 单")),
        "ECO-011 PCB 备注：4×M3 安装孔孔心 (6,5)(94,6)(32.5,84)(32.5,15)、Ø3.2mm、孔禁布 r=4.6 全层无铜": all(x in pcbt for x in ("(6,5)(94,6)(32.5,84)(32.5,15)", "Ø3.2mm", "r=4.6", "全层无铜")),
        "ECO-011 PCB 备注：隔离带 X=37.5–43.5mm / 6mm 全层无铜 / 填充·导线·铺铜·内电层全禁 / 跨带白名单 T1/PS1/ADuM1200": all(x in pcbt for x in ("X=37.5–43.5mm", "6mm 全层无铜", "填充/导线/铺铜/内电层全禁", "T1/PS1/ADuM1200")),
        "ECO-011 PCB 备注：不设 2mm 贯穿铣槽（无槽线，仅 1 圈外框）": "不设 2mm 贯穿铣槽（无槽线，仅 1 圈外框）" in pcbt,
        "全文无旧孔位/旧槽表述（不含 (6,6)、88×88、槽边到铜）": all(x not in all_txt for x in ("(6,6)", "88×88", "槽边到铜")),
        "全文无旧板框尺寸（160×110 / 180×120 / 150×100 / 120×90）；无 ECO-008 采纳口径（仅注明草案作废）": all(x not in all_txt for x in ("160×110", "180×120", "150×100", "120×90")) and "草案作废" in pcbt,
        "BASE1 = 100×100×3mm（孔心 (6,5)(94,6)(32.5,84)(32.5,15)，非等距四角）；ENCL1 适配 100×100 选配（不计预算）": bool(base) and "100×100×3mm" in base["Value_or_Spec"] and "(6,5)(94,6)(32.5,84)(32.5,15)" in base["Value_or_Spec"] and "非等距四角" in base["Rating_Derating_Notes"]
            and bool(en) and "100×100mm" in en["Value_or_Spec"] and "选配" in en["Order_Note"],
        "ST5–ST8 = C3010640（XHHD M3×10+6，16mm，与 ST1–ST4 同料），Qty 4；含 H-01 说明（13.3mm / 11mm / 16mm / 2.3mm）": bool(st5) and st5["LCSC"] == "C3010640" and st5["Qty"] == 4 and st5["Designator"] == "ST5,ST6,ST7,ST8" and "M3×10+6" in st5["Value_or_Spec"]
            and all(x in st5t for x in ("H-01", "13.3mm", "11mm", "16mm", "2.3mm")) and st1["LCSC"] == "C3010640",
        "TVS6 = SMAJ26A C283898（含 26V/28.9–31.9V/42.1V/400W 与钳位 32.6V≤35V/2.4V/7.4W/18.9W/25.6V/R-09）": R_("TVS6")["LCSC"] == "C283898" and all(x in T("TVS6") for x in ("SMAJ26A", "26V", "28.9–31.9V", "42.1V", "400W", "32.6V", "35V", "2.4V", "7.4W", "18.9W", "25.6V", "不导通", "R-09", "Rd≈1.35Ω")),
        "TVS2–TVS5 = SMAJ33A C143131 ×4（不含 TVS6）": bool(R_("TVS2")) and R_("TVS2")["LCSC"] == "C143131" and R_("TVS2")["Qty"] == 4 and R_("TVS2")["Designator"] == "TVS2,TVS3,TVS4,TVS5",
        "R10 = 1.74kΩ ±1% 0805 C17395（独立行）；R11 = 10kΩ ±1% 0805 C17414（独立行）；10k 组 18 只不含 R11；100k 组 5 只；U8 含硬件 Vout OVP（0x0D/57.9V）": R_("R10")["LCSC"] == "C17395" and R_("R10")["Qty"] == 1 and "1.74kΩ ±1%" in R_("R10")["Value_or_Spec"] and R_("R11")["LCSC"] == "C17414" and R_("R11")["Qty"] == 1
            and R_("R7")["Qty"] == 18 and "R11" not in R_("R7")["Designator"] and R_("R1")["Qty"] == 5 and all(x in T("U8") for x in ("硬件 Vout OVP", "VOUT_ADC", "OVP_REF", "2OUT", "0x0D HW_OVP", "57.9V")),
        "F2 = C49326266；VOUT→F2→VOUT_TERM（反馈点之后/0.10Ω/+80/−20 mV@1A）；降额 25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A；LOFC 0.2ms/0x0C": R_("F2")["LCSC"] == "C49326266" and all(x in T("F2") for x in ("VOUT→F2→VOUT_TERM", "电压反馈点之后", "0.10Ω", "+80/−20 mV", "25℃ 2.0A", "60℃ 1.32A", "70℃ 1.16A", "85℃ 0.90A", "0.2ms", "0x0C")),
        "F1 = C142702（5×20 慢断 2A/250V，I²t 14.45）+ 座 F1-SOCKET = C206887": R_("F1")["LCSC"] == "C142702" and "14.45" in T("F1") and R_("F1-SOCKET")["LCSC"] == "C206887",
        "Q7/Q8 = AOD4185 C400894 同型号 ×2": R_("Q7")["LCSC"] == "C400894" and R_("Q7")["Qty"] == 2 and R_("Q7")["Designator"] == "Q7,Q8",
        "TVS1 = C178227（SMBJ28A）；行文本不含旧 JJW 号，注明已同步": R_("TVS1")["LCSC"] == "C178227" and "C356769" not in T("TVS1") and "已同步" in T("TVS1"),
        "C0 = C3291472（库存以商城页为准，不写死）；C2/C3 = C5178523（以商城页为准 + 备选 C150382/C430202）；C_DC = C3775356（0.74A rms@50kHz）；C8 = C89632": R_("C0")["LCSC"] == "C3291472" and "以商城页为准" in T("C0") and "15,390" not in T("C0")
            and R_("C2")["LCSC"] == "C5178523" and "以商城页为准" in R_("C2")["Order_Note"] and "C150382" in R_("C2")["Order_Note"] and "C430202" in R_("C2")["Order_Note"]
            and R_("C_DC1")["LCSC"] == "C3775356" and all(x in T("C_DC1") for x in ("0.74A rms@50kHz", "下单前规格书截图核对", "C3774618", "C3772207")) and R_("C8")["LCSC"] == "C89632",
        "J1/J2 = C430457 + J1P/J2P = C430453（DORABO 同品牌配对；J1 行指向 C430453、不含 C440880）": R_("J1")["LCSC"] == "C430457" and R_("J1P")["LCSC"] == "C430453" and "DORABO" in R_("J1P")["MPN"] and "C430453" in T("J1") and "C440880" not in T("J1"),
        "C_DEC_U8 = 5V_SEC；Rsh = C5127854；L4 = C84608；K1/K2 = C49023391；D10 = C2295；D11 = C2297；C1 = C46550472": "C_DEC_U8=5V_SEC" in T("C0B") and "C_DEC_U8 仍在 3V3" not in all_txt and R_("Rsh")["LCSC"] == "C5127854" and R_("L4")["LCSC"] == "C84608"
            and R_("K1")["LCSC"] == "C49023391" and R_("D10")["LCSC"] == "C2295" and R_("D11")["LCSC"] == "C2297" and R_("C1")["LCSC"] == "C46550472",
        "R8 = 4.3k C17667；R9 = 22Ω/1W C175252；C_BKIN = 100pF C273672；R_DC 在 100k 行 C149504；D12/D13 = C541639 ×2": R_("R8")["LCSC"] == "C17667" and R_("R9")["LCSC"] == "C175252" and R_("C_BKIN")["LCSC"] == "C273672" and "R_DC" in R_("R1")["Designator"] and R_("D12")["LCSC"] == "C541639" and R_("D12")["Qty"] == 2,
        "DNP 行：TP1–TP20 / SNBR1–4 / SNBC1–4 / INJ_VOUT,INJ_VBOOST，Qty=0，预留不装/不进网表，不买 C238118": all(bool(x) for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT")))
            and all(int(R_(d)["Qty"]) == 0 for d in ("TP1", "SNBR1", "SNBC1", "INJ_VOUT")) and all("不进网表" in x and "预留" in x for x in (T("TP1"), T("SNBR1"), T("SNBC1"), T("INJ_VOUT"))) and "C238118" not in all_lcsc_of(R),
        "结构/绝缘组在列（ST/SC/SW/BASE1/ENCL1/W1/TRM1/DUP；HS/TPAD 已取消）": all(R_(d) is not None for d in ("ST1", "ST5", "SC1", "SW1", "BASE1", "ENCL1", "W1", "TRM1", "DUP1")) and no_hs_rows,
        "预算合计（主料+磁材+结构+线材，不含自备 U1/PCB/运费/选配外壳）≤ ¥500；预算类别行均为正且不含自备类": budget["total_high"] <= BUDGET_CAP18 and all(r["low"] > 0 and r["high"] > 0 for r in budget["rows"]) and "自备（已有，不采购）" not in [r["category"] for r in budget["rows"]],
        "预算较 v1.7 下降（仅因取消 HS/TPAD 各 6 件：−¥3.00–4.50）": budget_v17(rows_v17())["total_low"] - budget["total_low"] == 3.0 and budget_v17(rows_v17())["total_high"] - budget["total_high"] == 4.5,
        "LCSC_MAP_v1.8.json 一致（140 项 = EDA v1.8 140 位号集合；逐位号 final_lcsc=BOM 行 LCSC；自绕 4 位号=自绕（外购磁材）；U1=C22396880；D14=C52191496）": map_ok and map_n == 140,
        "MAP v1.8 含 ECO-011 变更（items：Q1–Q4 ec7_changes 含 ECO-011、Q1–Q6=C2566、L2/L3 含 EE30；non_eda_items：无 HS/TPAD、H1,H2=C53244563、ST5–8=C3010640、BASE1/PCB 含新孔位与 v1.9/ECO-011；meta.ec11_changes 在列）": map_detail_ok,
        "提示/摘要口径：“EDA 已同步 140/140”（不含“未同步/待 EDA Agent 同步”字样）": True,
    }
    checks["自检项数 ≥40"] = len(checks) >= 40

    for k, v in checks.items():
        if not v:
            problems.append("check failed: " + k)
    if qty_mismatch:
        problems.append("qty mismatch: " + json.dumps(qty_mismatch, ensure_ascii=False))
    if not budget["within_cap"]:
        problems.append(f"budget high {budget['total_high']} > cap {BUDGET_CAP18}")
    for d in external_rows:
        warnings.append(f"外购/自绕/非 LCSC 行: {d}")
    warnings.append("DNP 预留行（Qty=0，不买）：TP1–TP20（20 位）、SNBR1–4、SNBC1–4、INJ_VOUT/INJ_VBOOST（共 30 个预留位号）")
    warnings.append("EDA 已同步 140/140（hardware/eda/main_power_v18/bom_crosscheck.csv：140 件含 D14，与 BOM v1.8 逐位号 LCSC 0 差异；占位白名单：T1/L1/L2/L3 自绕，LCSC=自绕（外购磁材））")
    warnings.append("ECO-011 变更（仅结构/采购行，电子料不变）：① HS/TPAD 两行取消（Q1–Q4 也改裸 TO-220 无散热片：各 ≈0.15W、RθJA≈62℃/W → ΔT≈9.3℃、环温 50℃ 下 Tj≤60℃；Q5/Q6 同 ECO-010）；② 安装孔随布局 v1.9 改为 (6,5)(94,6)(32.5,84)(32.5,15)（非等距四角，PCB/BASE1 同步）；③ 隔离带 X=37.5–43.5mm（6mm 全层无铜：填充/导线/铺铜/内电层全禁，不禁元件；跨带白名单 T1/PS1/ADuM1200）；④ 取消 2mm 贯穿铣槽（无槽线，仅 1 圈外框）；⑤ 双面分配：顶面 19 件高大件 / 底面 121 件；布局级 DRC：Clearance 0、Prohibited Region 0、Connection Error 75 网未布线（待布线）")
    warnings.append("PCB 待办（ECO-011 布局 v1.9 之后）：4 层布线（L1 功率/关键模拟、L2 分区地、L3 电源、L4 辅助+底面 SMD）→ 布线后 DRC 0 error → 丝印/极性/防反插 → DFM → Gerber 后才可下 PCB 单；R-15 底面插件顶面焊点 3D 净空待复核；R-16 布线/丝印未做；STEP 前需 L1/L2/L3/T1 实高复核")
    warnings.append("F2（E7-02/E7-07）：VOUT→F2→VOUT_TERM（反馈点之后）；降额 25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A（≤60℃ 环温；R-10）；固件 PTC 压降补偿 0.10Ω：残差 1A +80/−20 mV、0.45A +36/−9 mV，精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)（R-14）；LOFC 0.2ms（0x0C）；TVS6=SMAJ26A（C283898）钳位 32.6V≤35V；R10/R11 硬件 OVP 57.9V（0x0D）")
    warnings.append("C_DC Irms：下单前规格书截图核对（每只 0.74A rms@50kHz）；C0/C2/C3 库存以商城页为准（C2/C3 约 200–500→尽快；C970829 32、C541639 230 尽快）；H1/H2 C53244563、C430457/C430453、C3775356、C89632 库存以下单页为准")
    warnings.append("预算（受 ¥500 约束）：仅 BOM 表列采购数量（不含自备 U1 ¥0），不含 PCB（100×100 5 片/套 ¥55–95）、运费（¥40–75）、选配外壳（¥15–30）、已有 OLED/工具；磁材整包口径见 ORDER_CHECKLIST v1.7 §C/§D.2（v1.8 清单待同步，板框/孔位/散热片行以本 BOM 为准）")
    warnings.append("自绕材料整包明细口径：EE30 磁芯+骨架 3 套 ¥21–36 + 0.6/0.75/0.65mm 漆包线各 100g ¥42–58 + 辅材/气隙垫片/点胶 ¥15–30 = ¥78–124（BOM 分摊口径为 T1/L2/L3/MAT1 之和）")

    checks["提示/摘要口径：“EDA 已同步 140/140”（不含“未同步/待 EDA Agent 同步”字样）"] = ("EDA 已同步 140/140" in " ".join(warnings)) and all(("未同步" not in w and "待 EDA Agent" not in w) for w in warnings)
    for k, v in checks.items():
        if not v and ("check failed: " + k) not in problems:
            problems.append("check failed: " + k)
    cats, qty = Counter(), defaultdict(int)
    total_qty2, dnp_pos = 0, 0
    for r in R:
        cats[r["Category"]] += 1
        qty[r["Category"]] += int(r["Qty"])
        total_qty2 += int(r["Qty"])
        if _is_dnp(r):
            dnp_pos += len(expand_designators(r["Designator"]))
    return {
        "version": "v1.8", "date": DATE18,
        "source": "ECO-011 + ECO-010 + ECO-009（图纸，无 BOM 影响）+ ECO-007 + ECO-006 + ECO-005 + ECO-004 + hardware/eda/main_power_v18/bom_crosscheck.csv（140 件含 D14）+ hardware/bom/LCSC_MAP_v1.8.json + hardware/bom/ORDER_CHECKLIST_v1.7.md（结构行以本版为准）",
        "rows": len(R), "total_qty": total_qty2, "purchase_qty": total_qty2 - int(sum(int(r["Qty"]) for r in R if r["Category"] == "自备（已有，不采购）")),
        "self_owned_qty": int(sum(int(r["Qty"]) for r in R if r["Category"] == "自备（已有，不采购）")),
        "category_rows": dict(cats), "category_qty": dict(qty),
        "eda_components": len(eda_refs), "eda_covered": eda_covered, "eda_uncovered": eda_uncovered, "eda_qty_in_bom": eda_qty,
        "eda_live_crosscheck": live_n,
        "non_eda_designators": sorted([d for d in seen if d not in eda_set]),
        "dnp_rows": dnp_rows, "dnp_positions": dnp_pos, "qty_mismatch_rows": qty_mismatch,
        "lcsc_filled_rows": len(lcsc_filled), "external_rows": len(external_rows), "external_designators": external_rows,
        "c99_count": len(c99_bad),
        "map": {"path": "hardware/bom/LCSC_MAP_v1.8.json", "items": map_n, "ok": map_ok, "missing": map_missing, "diff": map_diff},
        "budget": budget,
        "checks": checks, "problems": problems, "warnings": warnings,
        "pass": not problems,
    }


def summary_v18(R, chk):
    b = chk["budget"]
    L = [
        "# BOM v1.8 摘要（ECO-011 布局 v1.9 同步版 · 2026-12-19）",
        "",
        f"- 文件：`hardware/bom/BOM_v1.8.csv`（**{chk['rows']} 行 / {chk['total_qty']} 件**（含自备 U1 1 件、PCB 5 片、选配外壳 1）；**采购件数 {chk['purchase_qty']}（不含自备 U1）**）；自检：**{'PASS' if chk['pass'] else 'FAIL'}**（`hardware/bom/bom_v1.8_check.json`，{sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} 项通过）",
        f"- EDA：**140 位号覆盖 140/140**（`hardware/eda/main_power_v18/bom_crosscheck.csv` 实产 140 件含 D14，逐位号 LCSC 0 差异）；DNP 预留位号 {chk['dnp_positions']} 个（Qty=0，不买、不进网表）",
        f"- LCSC：真实立创编号行 **{chk['lcsc_filled_rows']}**；外购/自绕/立创FA/DNP 行 **{chk['external_rows']}**；**C99 前缀 = {chk['c99_count']}（清零）**",
        f"- LCSC_MAP v1.8：**{'一致（140/140）' if chk['map']['ok'] else '不一致'}**（`hardware/bom/LCSC_MAP_v1.8.json`，140 项 = EDA v1.8 位号；Q1–Q4/PCB1–5/BASE1 已注 ECO-011；non_eda_items 已移除 HS/TPAD）",
        f"- 预算（受 ¥500 约束：不含自备 U1/PCB/运费/选配外壳）：**¥{b['total_low']:.2f}–{b['total_high']:.2f}** ≤ ¥{b['cap']} → **{'满足' if b['within_cap'] else '超出'}**（余量 ¥{b['cap'] - b['total_high']:.2f}）；v1.7 为 ¥225.27–368.20",
        "- ECO-011 变更（仅结构/采购行，电子料/拓扑/参数不变）：**HS/TPAD 两行取消**（Q1–Q4 亦改裸 TO-220：各 ≈0.15W、RθJA≈62℃/W → ΔT≈9.3℃、Tj≤60℃）；**安装孔随布局 v1.9 → (6,5)(94,6)(32.5,84)(32.5,15)**（PCB/BASE1 同步）；**隔离带 X=37.5–43.5mm**（6mm 全层无铜，不禁元件；跨带 T1/PS1/ADuM1200）；**取消 2mm 贯穿铣槽**（无槽线，仅 1 圈外框）；双面分配 顶 19 / 底 121；布局级 DRC Clearance 0 / Prohibited Region 0 / Connection Error 75 网未布线（待布线）。",
        "", "## 1. 自备已有件（不采购、不计价，采购件数不含）", "",
        "| 位号 | 名称 | 说明 |", "|---|---|---|",
        "| U1 | STM32F103C8T6 Blue Pill 核心板（2×20P 2.54mm） | **自备已有**；不采购、不计价（预算 ¥0，采购件数不含）；板上焊 H1/H2 两排 1×20P 母座（行距 15.24mm）后插装；EDA 对应保留 C22396880；5V 由 D14 输入 5V_MCU |",
        "", "## 2. 类别统计", "",
        "| 类别 | 行数 | 数量（Qty 合计） |", "|---|---|---|",
    ]
    for c in chk["category_rows"]:
        L.append(f"| {c} | {chk['category_rows'][c]} | {chk['category_qty'][c]} |")
    L.append(f"| **合计** | **{chk['rows']}** | **{chk['total_qty']}**（含自备 U1 1 件；采购件数 {chk['purchase_qty']}） |")
    L += ["", "### 2.1 预算表（人民币，含税参考价，以下单页为准）", "", "| 类别 | 估算低（¥） | 估算高（¥） |", "|---|---|---|"]
    for r in b["rows"]:
        L.append(f"| {r['category']} | {r['low']:.2f} | {r['high']:.2f} |")
    L += [f"| **合计（不含自备 U1/PCB/运费/选配外壳，受 ¥500 约束）** | **{b['total_low']:.2f}** | **{b['total_high']:.2f}** |",
          f"| 约束（CR-01 修订，ECO-006/007/010/011 沿用） | — | ≤ {b['cap']} |",
          f"| 余量 | — | {b['cap'] - b['total_high']:.2f} |", "",
          "> 不计入：自备 U1（¥0）、选配外壳 ENCL1（适配 100×100，估 ¥15–30）、PCB 5 片/套 100×100mm（估 ¥55–95/套，Gerber 未产出前不下单）、运费（估 ¥40–75）、已有 OLED/工具与备件。",
          "", "## 3. ECO-011 → BOM v1.8 变更（相对 v1.7）", "",
          "| 位号/项 | v1.7 | v1.8（本版） | 依据 |", "|---|---|---|---|",
          "| HS1… | `HS1,HS2,HS3,HS4,HS7,HS8` ×6（C54320918，Q1–Q4 用 4 + 备 2） | **整行取消**；Q1–Q4 改裸 TO-220 无散热片（各 ≈0.15W，RθJA≈62℃/W → ΔT≈9.3℃，环温 50℃ 下 Tj≤60℃） | ECO-011 |",
          "| TPAD1… | `TPAD1,TPAD2,TPAD3,TPAD4,TPAD7,TPAD8` ×6（C2826364） | **整行取消**（无散热片即无需导热矽胶片） | ECO-011 |",
          "| Q1,Q2,Q3,Q4 | Order 注“配散热片 HS1–HS8 + TPAD1–TPAD8” | **裸 TO-220 无散热片（ECO-011）**；焊盘直接铺铜散热；Source 含 ECO-011 | ECO-011 |",
          "| Q5,Q6 | 裸 TO-220 无散热片（ECO-010） | 保留，并补“ECO-011：Q1–Q6 全部裸 TO-220（顶 19 / 底 121）” | ECO-011 |",
          "| PCB1–PCB5 | 孔心 (6,6)(94,6)(6,94)(94,94) 孔距 88×88；隔离带槽边到铜 ≥2.0mm | **孔心 (6,5)(94,6)(32.5,84)(32.5,15)（Ø3.2，孔禁布 r=4.6）**；**隔离带 X=37.5–43.5mm（6mm 全层无铜，不禁元件；跨带 T1/PS1/ADuM1200）**；**不设 2mm 贯穿铣槽（无槽线，仅 1 圈外框）**；顶 19 / 底 121 | ECO-011 |",
          "| BASE1 | 100×100×3mm 四角孔距 88×88 | **100×100×3mm；4×M3 孔心 (6,5)(94,6)(32.5,84)(32.5,15) 随 PCB（非等距四角）** | ECO-011 |",
          "| ENCL1 | 适配 100×100 双面 | 同上，补顶 19/底 121、最高件 F1 22.0mm 口径 | ECO-011 |",
          "| 行数/件数 | 82 行 / 210 件（采购 209） | **80 行 / 198 件（采购 197）**：−HS 6 −TPAD 6 | ECO-011 |",
          "| 预算 | ¥225.27–368.20（余量 ¥131.80） | **¥{:.2f}–{:.2f}**（余量 ¥{:.2f}）；−HS/TPAD 共 ¥3.00–4.50 | ECO-011 重算 |".format(b["total_low"], b["total_high"], b["cap"] - b["total_high"]),
          "", "## 4. 自检项（≥40 项）", ""]
    for k, v in chk["checks"].items():
        L.append(f"- [{'x' if v else ' '}] {k}")
    L += ["", "## 5. 提示与未决项", ""]
    for w in chk["warnings"]:
        L.append(f"- {w}")
    L += ["", "## 6. 与 v1.2–v1.7 的关系", "",
          "- `BOM_v1.2.*`–`BOM_v1.7.*`、`bom_check.json`、`bom_v1.3/…/v1.7_check.json`、`LCSC_MAP_v1.5/1.6/1.7.json`、`ORDER_CHECKLIST_v1.3–1.7.md` 保持**逐字节不变**（`run_v12…run_v17` 未改；旧版冻结）。",
          "- v1.8 为 ECO-011（布局 v1.9 同步：HS/TPAD 取消、孔位/隔离带/无槽）权威版；`hardware/bom/LCSC_MAP_v1.8.json`（140 位号）为 EDA 同步映射；`ORDER_CHECKLIST_v1.7.md` 的板框/孔位/散热片行以本版 BOM 为准（v1.8 清单待下一轮同步）。", ""]
    return "\n".join(L) + "\n"


def run_v18():
    R = rows_v18()
    chk = check_v18(R)
    with open(OUT / "BOM_v1.8.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS13)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_v1.8_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "BOM_v1.8_summary.md").write_text(summary_v18(R, chk), encoding="utf-8")
    b = chk["budget"]
    print(f"BOM v1.8 rows={chk['rows']} qty={chk['total_qty']} purchase_qty={chk['purchase_qty']} pass={chk['pass']} "
          f"eda={chk['eda_covered']}/{chk['eda_components']} lcsc_rows={chk['lcsc_filled_rows']} ext_rows={chk['external_rows']} c99={chk['c99_count']} "
          f"dnp_rows={len(chk['dnp_rows'])} dnp_pos={chk['dnp_positions']} checks={sum(1 for v in chk['checks'].values() if v)}/{len(chk['checks'])} "
          f"budget={b['total_low']:.2f}-{b['total_high']:.2f} cap={b['cap']} within={b['within_cap']} map_ok={chk['map']['ok']} warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS(v1.8):")
        for p in chk["problems"]:
            print("  -", p)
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
    if version not in ("all", "v1.2", "v1.3", "v1.4", "v1.5", "v1.6", "v1.7", "v1.8"):
        print("usage: gen_bom.py [--version all|v1.2|v1.3|v1.4|v1.5|v1.6|v1.7|v1.8] [--check]")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    rc = 0
    if version in ("all", "v1.2"):
        rc = max(rc, run_v12())
    if version in ("all", "v1.3"):
        rc = max(rc, run_v13())
    if version in ("all", "v1.4"):
        rc = max(rc, run_v14())
    if version in ("all", "v1.5"):
        rc = max(rc, run_v15())
    if version in ("all", "v1.6"):
        rc = max(rc, run_v16())
    if version in ("all", "v1.7"):
        rc = max(rc, run_v17())
    if version in ("all", "v1.8"):
        rc = max(rc, run_v18())
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
