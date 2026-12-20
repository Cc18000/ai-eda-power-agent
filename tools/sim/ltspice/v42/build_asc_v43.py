#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_asc_v43.py - build an LTspice GUI-viewable whole-circuit schematic (.asc) for v4.3 (U8 fix),
netlist-driven from netlist_v43_u8fix.json (same JSON used by build_v42_full.py), plus demo include files.

Outputs to hardware/sim_v43/:
  MainPower_v43_demo.asc       (129-part schematic with net labels, testbench V_J1, MCU block note)
  <Subckt>.asy                 (symbols for behavioural ICs)
  v42_models.lib               (device + behavioural subcircuit library)
  v43_extra.inc                (params, T1 coupling, V_SGND, B_LOAD, MCU behavioural block, options, save, meas)
The .asc runs the 24V -> 12V/1A cold-start whole-circuit simulation (same as v43_cold12_R.cir).
"""
from __future__ import annotations
import json, math, os, re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SIM = REPO / "hardware" / "sim_v43"
sys.path.insert(0, str(HERE))
import build_v42_full as B

NETJSON = HERE / "netlist_v43_u8fix.json"
LIB = HERE / "v42_models.lib"

DEMO_CFG = dict(vin=24.0, vset=12.0, iset=1.0, iload=0.98, mode="cold", tstop=0.300, maxstep="300n",
                reltol="5e-3", trtol=15, netjson=str(NETJSON), save_set="demo", tboot_ms=2.0,
                load_resistive=True)


PLT_TMPL = """[Transient Analysis]
{
   Npanes: 6
   {
      traces: 2 {524290,0,"V(vout)"} {524291,0,"V(vout_term)"}
      X: ('m',0,0,__TSTEP__,__TEND__)
      Y[0]: (' ',1,0,2,14)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Volts: (' ',0,0,1,0,2,14)
      Log: 0 0 0
      GridStyle: 1
   },
   {
      traces: 3 {524290,0,"V(vboost)"} {524291,0,"V(vbus)"} {524292,0,"V(vin_prot)"}
      X: ('m',0,0,__TSTEP__,__TEND__)
      Y[0]: (' ',1,0,10,70)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Volts: (' ',0,0,1,0,10,70)
      Log: 0 0 0
      GridStyle: 1
   },
   {
      traces: 2 {524290,0,"V(m_d5)"} {524291,0,"V(m_d6)"}
      X: ('m',0,0,__TSTEP__,__TEND__)
      Y[0]: (' ',1,0,0.1,0.8)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Volts: (' ',0,0,1,0,0.1,0.8)
      Log: 0 0 0
      GridStyle: 1
   },
   {
      traces: 5 {524290,0,"V(m_bst)"} {524291,0,"V(m_hoff)"} {524292,0,"V(m_ben)"} {524293,0,"V(m_run)"} {524294,0,"V(m_flt)"}
      X: ('m',0,0,__TSTEP__,__TEND__)
      Y[0]: (' ',1,-0.1,0.2,1.1)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Volts: (' ',0,0,1,-0.1,0.2,1.1)
      Log: 0 0 0
      GridStyle: 1
   },
   {
      traces: 3 {524290,0,"V(bkin)"} {524291,0,"V(ocp_th)"} {524292,0,"V(ovp_ref)"}
      X: ('m',0,0,__TSTEP__,__TEND__)
      Y[0]: (' ',1,0,0.5,3.6)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Volts: (' ',0,0,1,0,0.5,3.6)
      Log: 0 0 0
      GridStyle: 1
   },
   {
      traces: 3 {34603010,0,"I(L2)"} {34603011,0,"I(L3)"} {34603012,0,"I(Rsh)"}
      X: ('m',0,0,__TSTEP__,__TEND__)
      Y[0]: (' ',1,-0.2,0.2,1.2)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Amps: (' ',0,0,1,-0.2,0.2,1.2)
      Log: 0 0 0
      GridStyle: 1
   }
}
"""


def eng(x):
    ax = abs(x)
    if ax == 0:
        return "0"
    if ax >= 1e6:
        return "%.6g" % x
    for mult, suf in ((1e3, "k"), (1.0, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if ax >= mult * 0.999999:
            return ("%.6g" % (x / mult)) + suf
    return "%.6g" % x


SYM_PINS = {
    "res": [("A", 16, 16), ("B", 16, 96)],
    "cap": [("A", 16, 0), ("B", 16, 64)],
    "ind": [("A", 16, 16), ("B", 16, 96)],
    "diode": [("+", 16, 0), ("-", 16, 64)],
    "nmos": [("D", 48, 0), ("G", 0, 80), ("S", 48, 96)],
    "sw": [("A", 0, 16), ("B", 0, 96), ("NC+", -48, 80), ("NC-", -48, 32)],
    "voltage": [("+", 0, 16), ("-", 0, 96)],
}

SUBCKT_SYMS = {
    "UC3843_V42": ["COMP", "VFB", "ISENSE", "RTCT", "GND", "OUT", "VCC", "VREF"],
    "TL431_V42": ["K", "REF", "A"],
    "PC817_V42": ["AN", "CAT", "EMI", "COL"],
    "IR2110_V42": ["VDD", "VCC", "COM", "VSS", "HIN", "SD", "LIN", "VB", "VS", "HO"],
    "TC4427_V42": ["INA", "INB", "VDD", "GND", "OUTA"],
    "INA240_V42": ["INP", "INN", "GND", "VS", "REF2", "REF1", "OUT"],
    "LM393_V42": ["OUT1", "IN1M", "IN1P", "GND", "IN2P", "IN2M", "OUT2", "VCC"],
    "REG78_V42": ["IN", "GND", "OUT"],
    "B2412S_V42": ["VIN", "PGND", "SGND", "VO"],
}

GROUPS = [
    ("01 Input protection / U9 78M12 bias",
     ["F1", "TVS1", "Q7", "D_Q7B", "D12", "RQ7G", "C0", "C0B", "C8", "C_A7", "R9", "TVS6", "C_A1", "C_A3", "U9", "C_A2", "C_VCC", "C_VCC2"]),
    ("02 Flyback primary T1/Q1/UC3843",
     ["L_T1P", "L_T1S", "Q1", "R_G", "RGS_F", "R_CS1", "R_CS2", "R_CSF", "C_CS", "D_RCD", "C_RCD", "R_RCD1", "R_RCD2", "R_RCD3", "R_RCD4",
      "U2", "R_RT", "C_CT", "C_VREF", "R_COMP", "C_COMP"]),
    ("03 Flyback secondary / TL431 / PC817",
     ["D1", "D2", "C_RECP", "L1", "C1", "R_BLEED", "R_FBU", "R_FBL", "R_TL", "C_TL", "C_HF", "R_BIAS", "R_LED", "U3", "U4"]),
    ("04 Isolated aux PS1 / L4 / 78M05 / D14",
     ["PS1", "L4", "C7", "C_A8", "C_A10", "U11", "C_A11", "C_A12", "D14", "C_D1", "C_D2", "C_D3"]),
    ("05 Boost 65V (L2/Q5/D5/U6)",
     ["L2", "Q5", "D5", "C2", "C2B", "R4", "RG5", "RGS5", "U6", "RBP1", "C_DEC_U6"]),
    ("06 Buck 0.5-55V (Q6/L3/D6/U5)",
     ["Q6", "L3", "D6", "C3", "C3B", "C3C", "C3D", "R5", "Rsh", "F2", "RG6", "RGS6", "U5", "C6", "D9", "RIN3", "RSD3", "C_DEC_U5"]),
    ("07 Sense / protection (INA240, LM393, OCP/OVP)",
     ["U7", "C_DEC_U7", "C_DEC_U8", "RS4", "C34", "R1", "R6", "RS1", "C31", "R2", "R7", "RS2", "C32", "R3", "R8", "RS3", "C33", "U8", "R10", "R11", "RP1", "C_OCP", "R_OCP", "C_BKIN"]),
    ("08 LED indicators / misc",
     ["RL10", "RL11", "D10", "D11"]),
]


def make_asy(sym_dir: Path):
    for name, pins in SUBCKT_SYMS.items():
        n = len(pins)
        left = (n + 1) // 2
        right = n - left
        rows = max(left, right)
        ytop = -20 - (rows - 1) * 20
        ybot = 20 + (rows - 1) * 20
        lines = ["Version 4", "SymbolType CELL", "RECTANGLE Normal -90 %d 90 %d" % (ybot, ytop),
                 "TEXT 0 %d Center 2 %s" % (ytop - 20, name), "SYMATTR Prefix X", "SYMATTR Value %s" % name]
        coords = {}
        for i, pn in enumerate(pins):
            if i < left:
                px, py = -90, ytop + i * 40
            else:
                px, py = 90, ytop + (i - left) * 40
            coords[pn] = (px, py)
            lines += ["PIN %d %d NONE 0" % (px, py), "PINATTR PinName %s" % pn, "PINATTR SpiceOrder %d" % (i + 1)]
        (sym_dir / (name + ".asy")).write_text("\n".join(lines) + "\n", encoding="utf-8")
        SYM_PINS[name] = [(pn, px, py) for pn, (px, py) in coords.items()]


def emit_component(des, x, y, nl, cfg, out, drawn):
    """Emit one component (or T1/RP1 pseudo entries) at (x,y); append .asc lines and mark drawn names."""
    def flag(px, py, net):
        out.append("FLAG %d %d %s" % (int(round(px)), int(round(py)), B.node(net)))

    def sym(name, inst, value, pins_map, spiceline=None, symbol=None):
        out.append("SYMBOL %s %d %d R0" % (symbol or name, x, y))
        out.append("SYMATTR InstName %s" % inst)
        out.append("SYMATTR Value %s" % value)
        if spiceline:
            out.append("SYMATTR SpiceLine %s" % spiceline)
        pmap = {a: (b, c) for a, b, c in SYM_PINS[symbol or name]}
        for pn, net in pins_map.items():
            px, py = pmap[pn]
            flag(x + px, y + py, net)
        drawn.add(inst)

    if des == "RP1":
        rtop = 10e3 * (1.0 - 2.9 / 3.3)
        rbot = 10e3 * (2.9 / 3.3)
        sym("res", "R_RP1A", eng(rtop), {"A": nl.net("RP1", 1), "B": nl.net("RP1", 2)})
        out.append("SYMBOL res %d %d R0" % (x + 120, y))
        out.append("SYMATTR InstName R_RP1B")
        out.append("SYMATTR Value %s" % eng(rbot))
        flag(x + 120 + 16, y + 16, nl.net("RP1", 2))
        flag(x + 120 + 16, y + 96, nl.net("RP1", 3))
        drawn.add("R_RP1B")
        return
    if des in ("L_T1P", "L_T1S"):
        if des == "L_T1P":
            sym("ind", "L_T1P", "{Lw}", {"A": nl.net("T1", 1), "B": nl.net("T1", 3)}, "Rser=0.035 Rpar=1Meg")
        else:
            sym("ind", "L_T1S", "{Lw}", {"A": nl.net("T1", 9), "B": nl.net("T1", 6)}, "Rser=0.0345 Rpar=1Meg")
        return
    if des == "D_Q7B":
        sym("diode", "D_Q7B", "DBODY_PMOS", {"+": nl.net("Q7", 2), "-": nl.net("Q7", 3)})
        return
    c = nl.comps[des]
    if des.startswith("R"):
        v = B.parse_eng(nl.value(des))
        sym("res", des, eng(v), {"A": nl.net(des, 1), "B": nl.net(des, 2)})
    elif des.startswith("C"):
        v = B.parse_eng(nl.value(des))
        esr = B.C_ESR.get(des, 0.01)
        sym("cap", des, eng(v), {"A": nl.net(des, 1), "B": nl.net(des, 2)}, "Rser=%s Rpar=100Meg" % eng(esr))
    elif des in ("L1", "L2", "L3", "L4"):
        val, dcr = B.L_DATA[des]
        sym("ind", des, eng(val), {"A": nl.net(des, 1), "B": nl.net(des, 2)}, "Rser=%s Rpar=100Meg" % eng(dcr))
    elif des in ("D1", "D2", "D5", "D6", "D_RCD", "D9", "D10", "D11", "D12", "D14", "TVS1", "TVS6"):
        model, pa, pk = B.D_MAP[des]
        nm = des if des.startswith("D") else "D_" + des
        sym("diode", nm, model, {"+": nl.net(des, pa), "-": nl.net(des, pk)})
    elif des in ("Q1", "Q5", "Q6"):
        sym("nmos", "M_" + des, "IRF540N_V42", {"D": nl.net(des, 2), "G": nl.net(des, 1), "S": nl.net(des, 3)})
    elif des == "Q7":
        out.append("SYMBOL sw %d %d R0" % (x, y))
        out.append("SYMATTR InstName S_Q7")
        out.append("SYMATTR Value SW_PMOS")
        for pn, net in {"A": nl.net("Q7", 2), "B": nl.net("Q7", 3), "NC+": nl.net("Q7", 3), "NC-": nl.net("Q7", 1)}.items():
            px, py = dict((a, (b, c)) for a, b, c in SYM_PINS["sw"])[pn]
            flag(x + px, y + py, net)
        drawn.add("S_Q7")
    elif des == "F1":
        sym("res", "R_F1", "0.02", {"A": nl.net("F1", 1), "B": nl.net("F1", 2)})
    elif des == "F2":
        sym("res", "R_F2", "0.10", {"A": nl.net("F2", 1), "B": nl.net("F2", 2)})
    elif des in B.IC_PINS:
        sub, pins = B.IC_PINS[des]
        pnames = SUBCKT_SYMS[sub]
        out.append("SYMBOL %s %d %d R0" % (sub, x, y))
        out.append("SYMATTR InstName " + des)
        if des == "U11":
            out.append("SYMATTR SpiceLine VOUT=5 RPASS=0.3 IQ=4m")
        for pn, pnum in zip(pnames, pins):
            px, py = dict((a, (b, c)) for a, b, c in SYM_PINS[sub])[pn]
            flag(x + px, y + py, nl.net(des, pnum))
        drawn.add("X" + des)
    else:
        return False
    return True


def main():
    SIM.mkdir(parents=True, exist_ok=True)
    make_asy(SIM)
    nl = B.Netlist(NETJSON)
    # 1) demo .cir to derive extra include
    cir = B.build_case("_demo_tmp", dict(DEMO_CFG))
    lines = cir.read_text(encoding="utf-8").splitlines()
    drawn = set()
    # 2) asc body
    tstop = DEMO_CFG["tstop"]
    asc = ["Version 4", "SHEET 1 4400 3200"]
    # directive includes
    asc.append('TEXT 80 40 Left 2 !.include "v42_models.lib"')
    asc.append('TEXT 80 70 Left 2 !.include "v43_extra.inc"')
    asc.append('TEXT 80 100 Left 2 !.tran 0 %s 0 300n uic' % ("%g" % tstop))
    asc.append('TEXT 80 130 Left 2 ;v4.3 (ECO-019: U8 LM393 polarity fix) whole-circuit demo 24V -> 12V/0.98A. Press RUN: 6 waveform panes are pre-configured in MainPower_v43_demo.plt')
    asc.append('TEXT 80 160 Left 2 ;Mouse wheel = zoom; drag = pan. U1 STM32 firmware-equivalent controller + testbench are in the bottom-right block / v43_extra.inc (m_* nodes).')
    # regions: 3 columns x 3 rows, 5 parts per row
    reg_w, reg_h = 1360, 880
    for gi, (title, items) in enumerate(GROUPS):
        col = gi % 3
        row = gi // 3
        ox = 60 + col * reg_w
        oy = 220 + row * reg_h
        asc.append("RECTANGLE Normal %d %d %d %d" % (ox, oy, ox + reg_w - 50, oy + reg_h - 45))
        asc.append("TEXT %d %d Left 2 ;%s" % (ox + 20, oy + 18, title))
        for idx, des in enumerate(items):
            cx = ox + 60 + (idx % 5) * 252
            cy = oy + 120 + (idx // 5) * 140
            emit_component(des, cx, cy, nl, DEMO_CFG, asc, drawn)
    # testbench V_J1 (voltage source symbol) in the 3rd row / 3rd column block
    bx0, by0 = 60 + 2 * reg_w, 220 + 2 * reg_h
    asc.append("RECTANGLE Normal %d %d %d %d" % (bx0, by0, bx0 + reg_w - 50, by0 + reg_h - 45))
    asc.append("TEXT %d %d Left 2 ;09 Testbench V_J1 / U1 STM32F103C8T6 firmware-equivalent controller (behavioural, in v43_extra.inc)" % (bx0 + 20, by0 + 18))
    tx, ty = bx0 + 90, by0 + 150
    asc.append("SYMBOL voltage %d %d R0" % (tx, ty))
    asc.append("SYMATTR InstName V_J1")
    asc.append("SYMATTR Value PWL(0 0 200u 24.0)")
    asc.append("FLAG %d %d VIN" % (tx + 0, ty + 16))
    asc.append("FLAG %d %d 0" % (tx + 0, ty + 96))
    drawn.add("V_J1")
    asc.append("TEXT %d %d Left 2 ;J2 electronic load = B_LOAD in v43_extra.inc (0.98A at 12V)" % (tx - 40, ty + 170))
    # MCU block note box
    bx, by = bx0 + 220, by0 + 70
    asc.append("RECTANGLE Normal %d %d %d %d" % (bx, by, bx + 1040, by + 520))
    for k, txt in enumerate([
        "U1 STM32F103C8T6 (Blue Pill) - behavioural firmware model (v43_extra.inc)",
        "6 plot panes are pre-set in MainPower_v43_demo.plt: Vout; Vboost/Vbus; duties;",
        "state (m_bst/m_hoff/m_ben/m_run/m_flt); protection (BKIN/OCP/OVP); currents",
        "After Run you may add any node: right-click plot -> Add Traces (e.g. V(sw_fly), I(L2))",
        "PWM_BOOST=PA11, PWM_BUCK=PA10, BKIN=PB12/13 ; ADC: VOUT_ADC PA0, IOUT_ADC PA1, VBUS_ADC PA4, VBOOST_ADC PA5",
        "3V3/5V_MCU from U11 78M05 + D14; J3/J4/J5/K1/K2 are unconnected headers/keys (not in power sim)",
        "U8 LM393 inputs follow ECO-019 (OCP/OVP active-low BKIN); loops follow ECO-020 firmware",
    ]):
        asc.append("TEXT %d %d Left 2 ;%s" % (bx + 16, by + 40 + k * 56, txt))
    # save asc
    asc_path = SIM / "MainPower_v43_demo.asc"
    asc_path.write_text("\n".join(asc) + "\n", encoding="utf-8", newline="\n")
    # plot settings file: waveforms appear immediately on Run
    plt = PLT_TMPL.replace("__TEND__", "%g" % tstop).replace("__TSTEP__", "%g" % (tstop / 15.0))
    (SIM / "MainPower_v43_demo.plt").write_text(plt, encoding="utf-8", newline="\n")
    # 3) extra include = build_case lines minus drawn component elements, V_J1, .include, .tran, .end
    draw_tokens = set()
    for name in drawn:
        draw_tokens.add(name)
    extra = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if s.startswith(".include") or s.startswith(".tran") or s == ".end":
            continue
        tok = s.split()[0] if not s.startswith("*") else ""
        if tok == "V_J1" or tok in draw_tokens:
            continue
        # also drop T1/RP1 split element lines (drawn) and C_U1_LDO? keep behavioral B/C/R of MCU block!
        if tok in ("L_T1P", "L_T1S", "R_RP1A", "R_RP1B", "S_Q7", "D_Q7B", "R_F1", "R_F2"):
            continue
        # drop all drawn IC X lines
        if tok.startswith("X") and tok in draw_tokens:
            continue
        if tok.startswith("M_") and tok in draw_tokens:
            continue
        if tok.startswith("R_") and tok in draw_tokens:
            continue
        if tok.startswith("D_") or tok.startswith("D") and tok in draw_tokens:
            continue
        # drawn R/C/L/D elements (element names equal designators)
        if tok in nl.comps:
            continue
        extra.append(ln)
    # safety: remove duplicate .options/.save? keep; remove '.ic' none for cold
    (SIM / "v43_extra.inc").write_text("\n".join(extra) + "\n", encoding="utf-8", newline="\n")
    shutil.copy(LIB, SIM / "v42_models.lib")
    print("asc:", asc_path, "components drawn:", len(drawn), "extra lines:", len(extra))
    # report undrawn designators expected (connectors/keys/U1)
    undrawn = sorted(set(nl.comps) - drawn - {"U1", "J1", "J2", "J3", "J4", "J5", "K1", "K2"})
    print("undrawn (unexpected):", undrawn)


if __name__ == "__main__":
    main()
