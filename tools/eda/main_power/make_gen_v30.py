#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_gen_v30.py — build tools/eda/main_power/gen_main_power_v30.js.

v3.0 / ECO-013: restore the self-built isolated link (full-bridge inverter Q1–Q4 +
IR2104 drivers + EE30 transformer T1 + diode rectifier D1–D4 + L1/C1 LC + NTC/Q8 precharge)
from v1.8, while keeping the ECO-012 improvements that do not hurt the learning goal:
  - 0603 R/C for all low-voltage passives; high-voltage divider top arms R1/R3 (and R_DC) stay 0805;
  - L1/L2/L3 become real LCSC in-stock inductors (C5273828 / C51484194 / C52128410);
  - F1 becomes the LCSC fuse holder C206887 (glass fuse C142702 listed as accessory);
  - C_DC1/2 = C3767651 (TDK B32522 4.7µF/63V), C2/C3 = C150382 (220µF/100V);
  - properties like v2.0: library attributes inherited, long text in Spec_Note, Name fixed,
    all NC pins marked with sch_SourcePin.setNoConnect -> DRC 0 error / 0 warning.
T1 remains the ONLY non-stock item (EE30/PC40 20:20 hand-wound) — unavoidable if the
inverter/transformer/rectifier chain must stay visible.
"""
from __future__ import annotations
import json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "tools/eda/main_power/gen_main_power.js"
MAP = {it["designator"]: it for it in json.loads((ROOT / "hardware/bom/LCSC_MAP_v1.7.json").read_text(encoding="utf-8"))["items"]}
PROBE = json.loads((ROOT / "hardware/bom/probe_v30_lib.json").read_text(encoding="utf-8"))
EXTRA_DEV = {
    "C96446": {"other": {"Value": "10uF", "Supplier Part": "C96446", "Manufacturer Part": "CL10A106MA8NRNC"}},
    "C5273828": {"other": {"Supplier Part": "C5273828", "Manufacturer Part": "PSPMAA1270H-221M-CBF"}},
}

# ---- 0603 groups: designators -> (lcsc, value, mpn) ----
G_10K   = "RQ7G RGS1 RGS2 RGS3 RGS4 RGS5 RGS6 RIN1 RIN2 RIN3 RSD1 RSD2 RSD3 RQ8GS RQ9G RBP1 R7 R11 R_OCP".split()
G_100K  = "R2 RQ9PD".split()
G_5K1   = "R6".split()
G_4K3   = "R8".split()
G_1K74  = "R10".split()
G_100R  = "RS1 RS2 RS3 RS4".split()
G_10R   = "RG1 RG2 RG3 RG4 RG5 RG6".split()
G_1K    = "RL10 RL11".split()
G_100N  = "C0B C_A1 C_A3 C_A5 C_A6 C_A7 C_A8 C_A10 C_A12 C_D1 C_D2 C_DEC_U5 C_DEC_U6 C_DEC_U7 C_DEC_U8 C_OCP".split()
G_10N   = "C31 C32 C33".split()
G_1N    = "C34".split()
G_100P  = "C_BKIN".split()
G_1U    = "C4 C5 C6".split()
G_10U   = "C7 C_A2 C_A4 C_A11 C_D3".split()

OV = {}
def add(dess, lcsc, value, mpn):
    for d in dess:
        OV[d] = (lcsc, value, mpn)

add(G_10K,  "C25804", "10kΩ ±1% 0603", "0603WAF1002T5E")
add(G_100K, "C25803", "100kΩ ±1% 0603", "0603WAF1003T5E")
add(G_5K1,  "C23186", "5.1kΩ ±1% 0603", "0603WAF5101T5E")
add(G_4K3,  "C23159", "4.3kΩ ±1% 0603", "0603WAF4301T5E")
add(G_1K74, "C22848", "1.74kΩ ±1% 0603", "0603WAF1741T5E")
add(G_100R, "C22775", "100Ω ±1% 0603", "0603WAF1000T5E")
add(G_10R,  "C22859", "10Ω ±1% 0603", "0603WAF100JT5E")
add(G_1K,   "C21190", "1kΩ ±1% 0603", "0603WAF1001T5E")
add(G_100N, "C14663", "100nF/50V X7R 0603", "CC0603KRX7R9BB104")
add(G_10N,  "C57112", "10nF/50V X7R 0603", "0603B103K500NT")
add(G_1N,   "C1588",  "1nF/50V X7R 0603", "CL10B102KB8NNNC")
add(G_100P, "C14858", "100pF/50V C0G 0603", "CL10C101JB8NNNC")
add(G_1U,   "C15849", "1µF/50V X5R 0603（自举）", "CL10A105KB8NNNC")
add(G_10U,  "C96446", "10µF/25V X5R 0603（局部去耦）", "CL10A106MA8NRNC")

OV.update({
    # high-voltage divider arms stay 0805
    "R1":        ("C149504", "100kΩ ±1% 0805（Vout 分压上臂，55V 时承受 52.3V，保持 0805）", "0805W8F1003T5E"),
    "R3":        ("C149504", "100kΩ ±1% 0805（Vboost 分压上臂，65V 时承受 62.3V，保持 0805）", "0805W8F1003T5E"),
    "R_DC":      ("C149504", "100kΩ ±1% 0805（隔直电容泄放/均压，跨接 SW_A–T1_P，保持 0805）", "0805W8F1003T5E"),
    "R2":        ("C25803", "100kΩ ±1% 0603（Vbus 分压上臂，≤26V）", "0603WAF1003T5E"),
    # F1 -> fuse holder (RV-02 fix), glass fuse listed separately in BOM as F1-FUSE
    "F1":        ("C206887", "5×20mm 保险丝座（配 0218002.MXP 2A/250V 慢断保险管）", "64600001003（Littelfuse）"),
    # DC-blocking film caps -> real LCSC part TDK B32522 P=15mm 63V
    "C_DC1":     ("C3767651", "4.7µF/63V ±20% 薄膜电容（TDK B32522，P=15mm，隔直并联 ×2）", "B32522C0475M189（TDK）"),
    "C_DC2":     ("C3767651", "4.7µF/63V ±20% 薄膜电容（TDK B32522，P=15mm，隔直并联 ×2）", "B32522C0475M189（TDK）"),
    # 220µF/100V electrolytics -> LCSC-resolvable C150382
    "C2":        ("C150382", "220µF/100V 105℃ 高频低阻电解（16×25mm，P=7.5）", "PXB100V220UF16*25"),
    "C3":        ("C150382", "220µF/100V 105℃ 高频低阻电解（16×25mm，P=7.5）", "PXB100V220UF16*25"),
    # power inductors -> real LCSC stock parts (no self-winding)
    "L1":        ("C5273828", "220µH ±20% 3A（Isat 5A，DCR 0.32Ω）屏蔽贴片功率电感 13.2×12.8mm", "PSPMAA1270H-221M-CBF（PROD 谱罗德）"),
    "L2":        ("C51484194", "1.0mH ±20% 7.8A 插件功率电感 33×15.6mm（Boost）", "XR106125T102MV1L"),
    "L3":        ("C52128410", "2.0mH ±20% 插件功率电感 32×28mm（Buck）", "XR106125T202MV1L-2S"),
    # T1 remains hand-wound (the only non-catalog item)
    "T1":        ("C9900292356", "EE30/PC40 20:20 0.6mm 自绕隔离变压器（原边 1–3、副边 4–6；唯一自制件）", "自绕 EE30/15/7 PC40 + 卧式骨架 5+5/6+6"),
})
# sanity: every group only touches existing designators
for d in OV:
    assert d in MAP, d

# ---- extract base PARTS from gen_main_power.js with node ----
js_parse = """
const fs=require('fs');
let s=fs.readFileSync(process.argv[1],'utf8');
let a=s.indexOf('const PARTS = ['); let b=s.indexOf('];',a)+2;
const PARTS=new Function(s.slice(a,b)+'; return PARTS;')();
process.stdout.write(JSON.stringify(PARTS));
"""
base_parts = json.loads(subprocess.check_output(["node", "-e", js_parse, str(BASE)], text=True, encoding="utf-8"))
assert len(base_parts) == 140, len(base_parts)

def dev_other(cid):
    if cid in EXTRA_DEV:
        return EXTRA_DEV[cid]["other"]
    dev = (PROBE.get("devices") or {}).get(cid)
    return (dev or {}).get("other") or {} if dev else {}

parts_out = []
changed = []
for bp in base_parts:
    p = dict(bp)
    des = p["d"]
    if des in OV:
        lcsc, value, mpn = OV[des]
        p["id"] = lcsc
        p["lcsc"] = lcsc
        p["v"] = value
        p["mpn"] = mpn
        changed.append(des)
    else:
        # keep original library id; use clean map value/mpn (fixes mojibake in base file)
        it = MAP[des]
        p["v"] = it["value"]
        p["mpn"] = it.get("mpn") or p.get("mpn", "")
        p["lcsc"] = p["id"]
    p.pop("ph", None)
    p.pop("old", None)
    # DRC attribute policy (same as v2.0)
    cid = p["id"]
    other = dev_other(cid)
    props = {}
    if des == "T1":
        props = {"Value": p["v"], "Manufacturer Part": p["mpn"], "Supplier Part": "自绕（外购磁材）", "Name": "={Value}"}
    elif des in ("D1", "D2", "D3", "D4", "D14"):
        props = {"Value": "SS36", "Name": "={Value}"}
    elif des in ("D7", "D8", "D9"):
        props = {"Name": "1N4148"}
    elif other.get("Value") not in (None, ""):
        props = {"Name": "={Value}"}
    if props:
        p["props"] = props
    parts_out.append(p)

print("changed", len(changed), "parts", len(parts_out), "unique lib ids", len({p['id'] for p in parts_out}))

# ---- patch generator JS ----
s = BASE.read_text(encoding="utf-8")
# ---- transplant robust schematic/page setup from v2.0 generator ----
V20 = (ROOT / "tools/eda/main_power/gen_main_power_v20.js").read_text(encoding="utf-8")
a20 = V20.index("await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);\nlet proj = null;")
b20 = V20.index("report.stages.push({ pages: pageNames });") + len("report.stages.push({ pages: pageNames });")
setup20 = V20[a20:b20]
a18 = s.index("await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);\nlet schs = await eda.dmt_Schematic.getAllSchematicsInfo();")
b18 = s.index("report.stages.push({ pages: pageNames });") + len("report.stages.push({ pages: pageNames });")
s = s[:a18] + setup20 + s[b18:]

# 1) header
s = s.replace("// AI_EDA Main Power — 24V isolated wide-output CNC supply\n// v1.8 / ECO-010 (on top of v1.7/ECO-009 SCHEMA-V17 10-page layout):",
              "// AI_EDA Main Power — 24V isolated wide-output CNC supply\n// v3.0 / ECO-013 (restores v1.8 self-built inverter + EE30 transformer + rectifier chain,\n// 0603 R/C + real LCSC inductors + fuse holder; generated by make_gen_v30.py):")
# 2) report fields
s = s.replace("const report = { stages: [], warnings: [], errors: [], pages: [], placed: [], ncPins: [], collisions: []",
              "const report = { stages: [], warnings: [], errors: [], pages: [], placed: [], ncPins: [], noConnectMarked: [], collisions: []")
# 3) PARTS block
parts_js = "const PARTS = [\n" + "".join("  " + json.dumps(p, ensure_ascii=False) + ",\n" for p in parts_out) + "];"
a = s.index("const PARTS = [")
b = s.index("];", a) + 2
s = s[:a] + parts_js + s[b:]
# 4) component property add -> inherit library attrs + Spec_Note / fixed Name
old_prop = "properties: { Value: part.v, 'Manufacturer Part': part.mpn || dev.mpn, 'Supplier Part': part.lcsc || part.id, 'LCSC': part.lcsc || part.id }"
new_prop = "properties: Object.assign({ 'Spec_Note': part.v }, part.props || {})"
assert old_prop in s
s = s.replace(old_prop, new_prop)
# 5) NC pin marking
old_nc = "    if (!net) { report.ncPins.push(part.d + '.' + g.pinNumber + '(' + g.pinName + ')'); pinLog.push(g.pinNumber + ':' + g.pinName + '=NC'); continue; }"
new_nc = """    if (!net) {
      try {
        const nc = await eda.sch_SourcePin.setNoConnect({ ...identity, primitiveId: pid, pinId: g.pinId });
        if (nc && nc.ok !== false) report.noConnectMarked.push(part.d + '.' + g.pinNumber);
        else report.warnings.push('noConnect ' + part.d + '.' + g.pinNumber + ':' + JSON.stringify(nc && nc.error || nc));
      } catch (e) { report.warnings.push('noConnect ' + part.d + '.' + g.pinNumber + ':' + (e && e.message || e)); }
      report.ncPins.push(part.d + '.' + g.pinNumber + '(' + g.pinName + ')'); pinLog.push(g.pinNumber + ':' + g.pinName + '=NC'); continue;
    }"""
assert old_nc in s
s = s.replace(old_nc, new_nc)
# 6) hide loop: tolerate missing attribute keys
old_hide = "      if (u && u.ok) report.attrHidden++;\n      else report.warnings.push('attrHide ' + part.d + '.' + key + ':' + JSON.stringify(u && u.error));"
new_hide = "      if (u && u.ok) report.attrHidden++;\n      else if (!(u && u.error && u.error.code === 'ATTRIBUTE_KEY_NOT_FOUND')) report.warnings.push('attrHide ' + part.d + '.' + key + ':' + JSON.stringify(u && u.error));"
assert old_hide in s
s = s.replace(old_hide, new_hide)
# 7) version / text updates (display only)
reps = [
    ("v1.8（ECO-010：D14 防倒灌 + U1 排母接口；电气同 v1.7 仅此 2 处）",
     "v3.0（ECO-013：恢复自建全桥逆变+EE30 变压器+整流滤波链路；阻容 0603 化，高压 R1/R3 保持 0805；F1 用座）"),
    ("v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）",
     "v3.0/ECO-013：恢复 Q1–Q4 全桥逆变 + T1 EE30 + D1–D4 整流 + L1/C1 滤波；阻容 0603 化；140 器件 / 75 网 / 363 引脚"),
    ("详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/",
     "详细导读见 docs/22-原理图导读v1.7.md（v3.0 差异见 docs/29-原理图v3.0与全链路说明.md），预览见 hardware/eda/main_power_v30/preview/"),
    ("自绕（T157-26 98T 1.2mm）", "立创 XR106125T102MV1L 1.0mH 7.8A（C51484194）"),
    ("自绕（T157-26 145T 1.2mm）", "立创 XR106125T202MV1L-2S 2.0mH（C52128410）"),
    ("自绕（T106-26 49T 0.8mm）", "立创 PSPMAA1270H-221M-CBF 220µH 3A（C5273828）"),
    ("2.2mH 自绕", "2.0mH 立创 C52128410"),
    ("L2 1mH 自绕", "L2 1.0mH 立创 C51484194"),
    ("L3 2.2mH", "L3 2.0mH"),
    ("F1 2A/250V 慢断玻璃管（0218002.MXP）", "F1 5×20mm 保险丝座 C206887 + 2A/250V 慢断保险管 0218002.MXP（F1-FUSE）"),
    ("C_DC1/C_DC2 2×4.7µF/63V film 并联隔直", "C_DC1/C_DC2 2×4.7µF/63V 薄膜（TDK B32522，C3767651）并联隔直"),
    ("C2 220µF/100V（C5178523）", "C2 220µF/100V（C150382）"),
]
for a_, b_ in reps:
    s = s.replace(a_, b_)
(ROOT / "tools/eda/main_power/gen_main_power_v30.js").write_text(s, encoding="utf-8", newline="\n")
print("written gen_main_power_v30.js", len(s), "bytes")
