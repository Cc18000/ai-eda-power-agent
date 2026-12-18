#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_bom.py -- 生成 v1.2 样机 BOM（含 ECO-001 / ECO-002 已生效变更）

输出：
  hardware/bom/BOM_v1.2.csv      可导入表格/下单核对
  hardware/bom/BOM_v1.2_summary.md
  hardware/bom/bom_check.json   自检结果（--check 返回非 0 表示失败）

说明：
  - 明确位号的器件逐行列出；通用阻容/结构件用 KIT 行（RefLocked=N），
    "具体位号在原理图阶段落位"，避免现在编造位号冲突。
  - 立创编号只写已检索确认的；未写编号的标"按型号检索（下单前核对）"，不臆造。
用法：python gen_bom.py [--check]
"""
from __future__ import annotations
import csv, json, os, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "hardware" / "bom"
FIELDS = ["Category", "Designators", "Qty", "Function", "Part_or_Spec", "Package", "LCSC_Ref", "Alternate", "RefLocked", "Notes"]

TBD = "按型号检索（下单前核对）"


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


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    OUT.mkdir(parents=True, exist_ok=True)
    R = rows()
    chk = check(R)
    with open(OUT / "BOM_v1.2.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader(); w.writerows(R)
    (OUT / "bom_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=2), encoding="utf-8")
    # summary by category + qty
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
    print(f"BOM rows={len(R)} pass={chk['pass']} locked={chk['locked_designators']} warnings={len(chk['warnings'])}")
    if chk["problems"]:
        print("PROBLEMS:", chk["problems"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
