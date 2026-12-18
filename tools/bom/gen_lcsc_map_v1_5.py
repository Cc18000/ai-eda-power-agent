#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_lcsc_map_v1_5.py -- 生成 hardware/bom/LCSC_MAP_v1.5.json
137 个 EDA 位号 -> {designator, final_lcsc, mpn, value, footprint_bom, ec6_changes, note}
依据：BOM v1.5（ECO-006 v1.4->v1.5 变更）+ sourcing_v1.4 + 2026-12-19 检索。
用法：python tools/bom/gen_lcsc_map_v1_5.py
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_bom as g  # noqa: E402

OUT = REPO / "hardware" / "bom" / "LCSC_MAP_v1.5.json"
EDA_XCHECK = REPO / "hardware" / "eda" / "main_power" / "bom_crosscheck.csv"
DATE = "2026-12-19"

SELF_WIND = {
    "T1": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：EE30/15/7 PC40 + 卧式骨架 5+5/6+6，20:20 0.6mm）",
               value="EE30/PC40 20:20 0.6mm（自绕）", footprint_bom="XFMR-TH_6P-L19.0-W17.0-P5.00-D0.8-S11.0（占位；PCB 阶段改 EE30 卧式骨架 P5.0/行距 25.0）",
               ec6_changes="", note="自绕/占位：保留占位符号（LCSC 属性标“占位/自绕”）；AL 3000–5000 均可、Lm 验收 1.4–2.1mH、Lk≤5µH、1kV 1min；严禁按占位料号采购"),
    "L1": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：T106-26 49T/0.8mm）",
               value="220µH/Isat≥2A/DCR≤0.15Ω（自绕 T106-26 49T 0.8mm）", footprint_bom="IND-SMD_L18.5-W15.2（占位；PCB 阶段改 TH 磁环 T106-26 OD26.9）",
               ec6_changes="", note="自绕/占位：DCR 0.109–0.126Ω、Isat(−30%)≈3.0–3.1A；保留占位符号"),
    "L2": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：T157-26 98T/1.2mm）",
               value="1mH/Isat≥2.5A/DCR≤0.30Ω（自绕 T157-26 98T 1.2mm）", footprint_bom="IND-TH_BD11.4-L22.9-P26.90-D0.8（占位；PCB 阶段改 TH 磁环 T157-26 OD39.9）",
               ec6_changes="", note="自绕/占位：DCR 0.150–0.174Ω、Isat(−30%)≈2.5A（临界，验收 ≥2.5A@25℃ 实测）；保留占位符号"),
    "L3": dict(final_lcsc="自绕（外购磁材）", mpn="占位（自绕：T157-26 145T/1.2mm）",
               value="2.2mH/Isat≥1.5A/DCR≤0.35Ω（自绕 T157-26 145T 1.2mm）", footprint_bom="IND-TH_BD4.0-L10.5-P14.50-D0.6（占位；PCB 阶段改 TH 磁环 T157-26 OD39.9）",
               ec6_changes="", note="自绕/占位：DCR 0.222–0.257Ω、Isat(−30%)≈1.55–1.6A（临界，验收 ≥1.5A@25℃ 实测）；保留占位符号"),
}

OVERRIDES = {
    "TVS6": dict(final_lcsc="C49242706", mpn="1SMA4752A（PDW 芯格诺）", value="33V/1W zener",
                 footprint_bom="SMA_L4.4-W2.6-LS5.0-RD（SMA/DO-214AC，与 TVS2–TVS5 同封装）",
                 ec6_changes="E6-01: TVS6 由 SMAJ33A（C143131）改为 33V/1W 齐纳二极管 1SMA4752A（Vz 31.3–34.7V，Zzt 45Ω，Pd 1W，SMA）；阴极→VIN_U9、阳极→PGND；R9 22Ω/1W 与 C_A1 100nF 保留",
                 note="33V 齐纳（非 TVS）：正常 26.4V < Vz 不导通；浪涌钳位 VIN_U9 ≤34.7V < 78M12 绝对最大 35V；40V 时 I≈(40−33)/22≈0.32A、P_R9≈2.2W 脉冲（瞬态）；持续过压过应力=残余 R-09；立创库存 1000，¥0.235@1+；SMA 封装与 TVS2–TVS5 相同，EDA 可复用 SMA 焊盘"),
    "C8": dict(final_lcsc="C89632", mpn="CL31B106KBHNNNE（SAMSUNG 三星）", value="10µF/50V X7R 1206",
               footprint_bom="C1206",
               ec6_changes="E6-06: C8 由 C3040898（CL31A106KCHNNNE，库存 0/447 无货）改为 C89632（CL31B106KBHNNNE，X7R ±10% 10µF 50V 1206，在售/库存充足）",
               note="立创/LCSC 在售（LCSC 库存 108,710+，MIN 5）；备选 C13585（CL31A106KBHNNNE，X5R，立创 3KK+）；原 C3040898 停用"),
    "C_DC1": dict(final_lcsc="C3775356", mpn="R60DN44705030J（KEMET 基美）", value="4.7µF/63V film（±5%，P=22.5mm）",
                  footprint_bom="CAP-TH_L26.5-W7.0-P22.5-D0.8（KEMET R60 盒式 26.5×7×16mm；EDA 现占位 P15.0/D0.9 为占位，PCB 阶段换 P22.5）",
                  ec6_changes="E6-06: C_DC 由 TDK B32522C0475M189（C3767651，立创/得捷无现货、Irms@100kHz 未核）改为 KEMET R60DN44705030J（C3775356，4.7µF ±5% 63V，P=22.5mm，立创现货 50+50，MOQ 1，AEC-Q200）",
                  note="每只分担 ≈0.74A rms@50kHz；Irms@100kHz 规格书“Maximum RMS current”表须下单前截图核实（体积 26.5×7×16mm ≈ TDK 18×7×12.5 的 1.9×）；备选 TDK C3774618（B32522C0475J000 ±5%，P=15mm，得捷现货）、10µF 单只 C3772207（P=15mm，需评审）"),
    "F2": dict(final_lcsc="C49326266", mpn="2920L200/60GR（LUTE 陆特）", value="2920L200/60GR（60V/2.0A/4A trip，2920）",
               footprint_bom="SMD 2920（EDA 径向占位 FUSE-TH_L9.5-W3.5-P5.08-D0.8-S1.2 为占位，PCB 阶段换 2920 焊盘）",
               ec6_changes="E6-02: F2 统一 2920L200/60GR（C49326266）；备注补“60℃ 降额 1.32A、85℃ 约 1.1A 临界（限环温≤60℃/连续满载注意）；OCP 1.16A 先动作；PTC 脱扣→固件 LOFC 5ms 关断（ECO-006）”",
               note="60V/2.0A hold/4A trip/40A/Pd 2W/Rmin 20mΩ/R1max 120mΩ/2920；立创库存 12,073，¥1.0764@1+；备选 C50766776（SMD200L-60V，MOQ 5）"),
    "L4": dict(final_lcsc="C84608", mpn="SWPA5040S100MT（Sunlord 顺络）", value="10µH ±20% 屏蔽功率电感（5×5×4mm）",
               footprint_bom="IND-SMD_L5.0-W5.0（EDA 现占位 IND-SMD_L5.7-W5.1，PCB 阶段改 5×5；备选 C79272 为 6×6）",
               ec6_changes="", note="10µH ±20%，Irms 2.1A，Isat 2.9A，DCR 83mΩ；库存 50K+"),
    "C0": dict(final_lcsc="C3291472", mpn="SVZ1HM221GCRE00RAXXX（AISHI 艾华，固态）", value="220µF/50V 固态聚合物",
               footprint_bom="SMD 固态 D10×12.5mm P=4.5mm（EDA 现占位 Ø8 CAP-SMD_BD8.0…，PCB 阶段改 Ø10）",
               ec6_changes="", note="2.3A@100kHz，ESR 30mΩ，2000h@105℃；立创库存 15,390，¥2.2019@1+"),
    "C1": dict(final_lcsc="C46550472", mpn="MA35V470M10X13（JIERR 捷而瑞，固态）", value="470µF/35V 固态聚合物",
               footprint_bom="SMD 固态 D10×L12.5–13mm（EDA 现占位 CAP-SMD_BD10.0-L10.3…，PCB 阶段按 Ø10×13 调整）",
               ec6_changes="", note="3.8A@100kHz，ESR 16mΩ，2000h@105℃"),
    "C2": dict(final_lcsc="C5178523", mpn="NXA100V220M16*20 LO（SAMYOUNG 三莹）", value="220µF/100V 105℃ 高频低阻电解",
               footprint_bom="插件 D16×L20mm P=7.5mm（EDA 占位 L29.2 为占位）",
               ec6_changes="", note="1.35A@100kHz，ESR 48mΩ，10000h@105℃；库存约 196（紧→尽快）；备选 C150382 / C430202"),
    "C3": dict(final_lcsc="C5178523", mpn="NXA100V220M16*20 LO（SAMYOUNG 三莹）", value="220µF/100V 105℃ 高频低阻电解",
               footprint_bom="插件 D16×L20mm P=7.5mm（EDA 占位 L29.2 为占位）",
               ec6_changes="", note="1.35A@100kHz，ESR 48mΩ，10000h@105℃；库存约 196（紧→尽快）；备选 C150382 / C430202"),
    "F1": dict(final_lcsc="C142702", mpn="0218002.MXP（Littelfuse）", value="2A/250V slow（5×20 慢断）",
               footprint_bom="5×20mm 玻璃管 Ø5.2×L20（配 F1-SOCKET C206887 座；EDA 轴向占位 PCB 阶段换）",
               ec6_changes="", note="5×20 慢断 2A/250V，I²t 14.45 A²s，分断 35A@250VAC；库存 4001；须配 F1-SOCKET（C206887，MOQ 1，≈¥6.7）"),
    "D13": dict(final_lcsc="C541639", mpn="BZT52C12（AnBon 安邦）", value="BZT52C12",
                footprint_bom="SOD-123_L2.7-W1.6-LS3.7-RD-1", ec6_changes="", note="D13=Q8 栅-源 12V 钳位（与 D12 同料 ×2）；库存 230 紧→尽快"),
    "D12": dict(final_lcsc="C541639", mpn="BZT52C12（AnBon 安邦）", value="BZT52C12",
                footprint_bom="SOD-123_L2.7-W1.6-LS3.7-RD-1", ec6_changes="", note="D12=Q7 栅-源 12V 钳位（与 D13 同料 ×2）；库存 230 紧→尽快"),
    "Q7": dict(final_lcsc="C400894", mpn="AOD4185（AOS 原厂）", value="AOD4185", footprint_bom="TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
               ec6_changes="", note="Q7/Q8 同型号 ×2；库存约 2,164 尽快"),
    "Q8": dict(final_lcsc="C400894", mpn="AOD4185（AOS 原厂）", value="AOD4185", footprint_bom="TO-252-2_L6.6-W6.1-P4.57-LS9.9-BR-CW",
               ec6_changes="", note="Q7/Q8 同型号 ×2；库存约 2,164 尽快"),
    "J1": dict(final_lcsc="C430457", mpn="DB2EVC-5.08-2P-BK（DORABO 地博）", value="DB2EVC-5.08-2P-BK", footprint_bom="CONN-TH_2P-P5.08_DB2EVC-5.08-2P-BK",
               ec6_changes="E6-05: J1/J2 保持 DORABO DB2EVC-5.08-2P-BK（C430457）；配对插头改为同品牌 DORABO DB2EK-5.08-2P-BK-S（C430453，板外插头不占 PCB 封装）",
               note="板端座/闭口 1×2P 5.08mm，15A/630V，Ø1.7 孔；与同品牌插头 DB2EK-5.08-2P-BK-S（C430453）配套（同系列 DB2EVC↔DB2EK）；EDA 封装不变"),
    "J2": dict(final_lcsc="C430457", mpn="DB2EVC-5.08-2P-BK（DORABO 地博）", value="DB2EVC-5.08-2P-BK", footprint_bom="CONN-TH_2P-P5.08_DB2EVC-5.08-2P-BK",
               ec6_changes="E6-05: J1/J2 保持 DORABO DB2EVC-5.08-2P-BK（C430457）；配对插头改为同品牌 DORABO DB2EK-5.08-2P-BK-S（C430453，板外插头不占 PCB 封装）",
               note="板端座/闭口 1×2P 5.08mm，15A/630V，Ø1.7 孔；与同品牌插头 DB2EK-5.08-2P-BK-S（C430453）配套（同系列 DB2EVC↔DB2EK）；EDA 封装不变"),
}

OVERRIDES["C_DC2"] = dict(OVERRIDES["C_DC1"])

NOTES = {
    "C_DEC_U8": "5V_SEC（U8 VCC 去耦；netlist 5V_SEC 含 C_DEC_U8-1，3V3 不含；v1.4 写“仍在 3V3”已过期，v1.5 更正）",
    "U8": "VCC 脚（U8-8）=5V_SEC；2IN−（U8-6）=GND；C_DEC_U8 在 5V_SEC；OCP 2.9V≈1.16A",
    "C_A5": "3V3↔GND1（随 U4 VDD1=3V3 迁，ECO-005 E5-02）",
    "C_A1": "VIN_U9 去耦（R9 之后；ECO-005 E5-10）",
    "TVS1": "SMBJ28A 单向：EDA 为 JJW C356769（同规格）或 BOM 首选 C178227（Littelfuse）；Vrwm 28V/VC 45.4V",
    "Rsh": "HoRR2512-1W-50mR-1% 50mΩ ±1% 1W ±15ppm/℃ 2512 合金；库存 8345",
    "D10": "KT-0805R 红 0805；Vf 2.4V，210mcd",
    "D11": "KT-0805G 翠绿 0805；RL11=1k 时 If≈0.8–0.9mA 偏暗",
    "K1": "TS-1187UWS-6x6x5-160 贴片 6×6×5；库存 876",
    "K2": "TS-1187UWS-6x6x5-160 贴片 6×6×5；库存 876",
    "R8": "4.3k ±1% 0805（ECO-005 E5-11）",
    "R9": "22Ω ±1% 1W 2512（配 TVS6 1SMA4752A 齐纳限流）",
    "R_DC": "100k ±1% 0805（C_DC1/C_DC2 隔直直流电位定义；C149504 组）",
    "R1": "100k 0805（分压上臂；C149504 组）",
    "R2": "100k 0805（分压上臂；C149504 组）",
    "R3": "100k 0805（分压上臂；C149504 组）",
    "RQ9PD": "100k 0805（Q9 栅极下拉；C149504 组）",
    "RQ7G": "10k 0805（Q7 栅极下拉；C17414 组，18 只）",
    "RQ8GS": "10k 0805（Q8 栅-源上拉；C17414 组）",
    "RSD3": "10k 0805（U5 IR2110 SD 下拉至 GND，SD=0 使能；C17414 组）",
    "C_BKIN": "100pF/50V C0G 0805（08055A101J4T2A）；封波延迟 ≈0.6–1.7µs",
    "C2B": "10µF/100V 直插 5×11（EDA 实产）", "C3B": "10µF/100V 直插 5×11（EDA 实产）", "C3C": "10µF/100V 直插 5×11（EDA 实产）",
}


def main():
    rows = g.rows_v14()
    by_des = {}
    for r in rows:
        if g._is_dnp(r):
            continue
        for d in g.expand_designators(r["Designator"]):
            by_des[d] = r
    eda = []
    with open(EDA_XCHECK, encoding="utf-8-sig") as f:
        for x in csv.DictReader(f):
            eda.append(x["Designator"])
    eda = [d for d in eda if d != "Designator"]
    # 去重保序（bom_crosscheck.csv 每器件一行）
    seen, eda_sorted = set(), []
    for d in eda:
        if d not in seen:
            seen.add(d); eda_sorted.append(d)
    items = []
    for d in eda_sorted:
        r = by_des.get(d)
        if r is None:
            raise SystemExit("designator not in BOM rows: " + d)
        it = {
            "designator": d,
            "final_lcsc": r["LCSC"],
            "mpn": r["MPN"],
            "value": r["Value_or_Spec"],
            "footprint_bom": r["Footprint"],
            "ec6_changes": "",
            "note": NOTES.get(d, ""),
        }
        if d in SELF_WIND:
            it.update(SELF_WIND[d])
        if d in OVERRIDES:
            it.update(OVERRIDES[d])
        # footprint_bom 归一化为“纯封装/焊盘名”；括号内说明移入 note
        fp = it["footprint_bom"]
        if "（" in fp:
            clean, ann = fp.split("（", 1)
            it["footprint_bom"] = clean.strip()
            ann = ann.rstrip("）").strip()
            it["note"] = (ann + "；" + it["note"]) if it["note"] else ann
        items.append(it)
    doc = {
        "meta": {
            "version": "v1.5", "eco": "ECO-006", "date": DATE,
            "purpose": "137 个 EDA 位号 → BOM v1.5 最终采购身份（供 EDA 器件库/属性全量对齐；E6-04）",
            "source": "hardware/bom/BOM_v1.5.csv + sourcing_v1.4（2026-12-19 检索）+ ECO-006 + 2026-12-19 补检索（TVS6 1SMA4752A C49242706、DORABO 插头 DB2EK-5.08-2P-BK-S C430453、C8 C89632、C_DC KEMET C3775356）",
            "count": len(items),
            "eda_components": len(eda_sorted),
            "self_wind_designators": ["T1", "L1", "L2", "L3"],
            "self_wind_policy": "自绕磁件保留 EDA 占位符号，Value/属性标 BOM 规格并注明“占位/自绕”；final_lcsc = 自绕（外购磁材）；严禁按占位料号采购",
            "ec6_eda_changes": [
                {"designator": "TVS6", "change": "SMAJ33A(C143131) → 1SMA4752A(C49242706) 33V/1W 齐纳，SMA 封装不变"},
                {"designator": "C8", "change": "C3040898 → C89632（CL31B106KBHNNNE 10µF/50V X7R 1206）"},
                {"designator": "C_DC1,C_DC2", "change": "C3767651(TDK P15) → C3775356（KEMET R60DN44705030J 4.7µF/63V ±5% P22.5；EDA 封装占位 P15 待 PCB 阶段改）"},
                {"designator": "J1,J2", "change": "保持 C430457（DB2EVC-5.08-2P-BK）；配套插头（板外 J1P/J2P）改为 DORABO 同品牌 DB2EK-5.08-2P-BK-S C430453；EDA 封装不变"},
                {"designator": "F2", "change": "统一 2920L200/60GR（C49326266）；备注补 60℃ 1.32A / 85℃≈1.1A 临界 + LOFC 5ms"},
                {"designator": "C_DEC_U8", "change": "说明更正：在 5V_SEC（非 3V3）"},
            ],
            "not_in_eda": {"J1P,J2P": "DORABO DB2EK-5.08-2P-BK-S C430453（板外配套插头，无 PCB 封装）", "F1-SOCKET": "C206887", "MAT1/HS/TPAD/ST/SC/SW/BASE1/W/TRM1/DUP": "结构/辅材（非 EDA）"},
        },
        "items": items,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"LCSC_MAP_v1.5.json written: {len(items)} items -> {OUT}")
    from collections import Counter
    c = Counter(i["final_lcsc"] for i in items)
    print("top lcsc:", c.most_common(8))
    print("overrides:", sorted(set(list(SELF_WIND) + list(OVERRIDES))))


if __name__ == "__main__":
    main()
