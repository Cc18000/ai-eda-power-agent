#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_v42_full.py - netlist-driven WHOLE-CIRCUIT LTspice harness for schematic v4.2 (and later v4.x).

The circuit is generated from tools/sim/ltspice/v42/netlist_v42.json (parsed from the real JLCEDA
netlist hardware/eda/main_power_v42/Netlist_main_power.net): every resistor / capacitor / inductor /
diode / MOSFET / connector is placed on the exact v4.2 nets; active ICs use behavioural subcircuits
with pin numbers taken from the v4.2 netlist (so a schematic ECO such as swapping U8 inputs is
picked up automatically after re-parsing the new EDA netlist).

What is physical vs behavioural:
  physical (netlist-driven): all R/C/L/D/Q (Q1/Q5/Q6 VDMOS, Q7 switch+body diode), T1 coupled inductors,
      F1/F2 series R, J1 source, J2 load, PS1 isolated DC-DC subckt, U9/U11 78M12/78M05 subckts,
      U2 UC3843 behavioural switch-level, U3 TL431 behavioural, U4 PC817 behavioural,
      U5 IR2110 / U6 TC4427 gate drivers, U7 INA240, U8 LM393, U1 MCU behavioural firmware-equivalent
      controller (Type-III equivalent, 3V3 LDO, state machine, protections, F2 PTC compensation).
  not modelled: MCU digital peripherals (OLED/UART/keys), fuse I^2t, thermal/EMI/isolation (1500Vrms),
      PCB parasitics; connectors J3/J4/J5 and K1/K2 are unconnected in the power test case.
"""
from __future__ import annotations
import argparse, json, math, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETJSON = HERE / "netlist_v42.json"
LIB = HERE / "v42_models.lib"
CIR = HERE / "cir"

# ---------------------------------------------------------------- frozen loop constants (same as tools/sim/loop_params.json)
BUCK = dict(fz1=100.70038, fz2=149.94906, fp1=25000.0, fp2=80000.0, K=5.2811407)
BOOST = dict(fz1=51.72727097, fz2=206.46202455, fp1=7912.90922, fp2=22076.96353, K=1.27852136)


def ktot(p):
    wz1, wz2, wp1, wp2 = [2 * math.pi * p[k] for k in ("fz1", "fz2", "fp1", "fp2")]
    return p["K"], wz1, wz2, wp1, wp2


KT5, W5Z1, W5Z2, W5P1, W5P2 = ktot(BOOST)
KT6, W6Z1, W6Z2, W6P1, W6P2 = ktot(BUCK)

# ---------------------------------------------------------------- v4.2 component data that is not in the Value field
L_DATA = {  # henry, DCR ohm
    "L1": (220e-6, 0.32),   # PSPMAA1270H-221M-CBF 220uH 3A DCR 0.32 (Spec_Note)
    "L2": (1.0e-3, 0.08),   # C53190548 1mH 5A DCR 80mOhm
    "L3": (2.0e-3, 0.30),   # C52128410 2mH 5A Isat 8A (DCR estimate 0.30)
    "L4": (10e-6, 0.083),   # C167967 10uH 2.35A DCR 83mOhm
}
C_ESR = {  # ohm
    "C0": 0.030, "C1": 0.016, "C_RECP": 0.016,
    "C2": 0.14, "C3": 0.14,
    "C2B": 0.20, "C3B": 0.20, "C3C": 0.20,
    "C_RCD": 0.010, "C6": 0.005, "C7": 0.005, "C8": 0.005, "C_A2": 0.005, "C_A11": 0.005,
    "C_COMP": 0.005,
}
D_MAP = {  # designator: (model, anode pin, cathode pin)
    "D1": ("SS310", 2, 1), "D2": ("SS310", 2, 1), "D5": ("SS310", 2, 1), "D6": ("SS310", 2, 1),
    "D_RCD": ("SS310", 2, 1), "D9": ("1N4148_V42", 1, 2), "D10": ("LED_RED", 1, 2), "D11": ("LED_GREEN", 1, 2),
    "D12": ("BZT52C12", 2, 1), "D14": ("SS36", 2, 1),
    "TVS1": ("TVS_SMBJ28A", 2, 1), "TVS6": ("TVS_SMAJ26A", 2, 1),
}
# active IC pin lists in subckt terminal order (pin numbers from the JLCEDA symbol / netlist)
IC_PINS = {
    "U2": ("UC3843_V42", [1, 2, 3, 4, 5, 6, 7, 8]),
    "U3": ("TL431_V42", [1, 2, 3]),
    "U4": ("PC817_V42", [1, 2, 3, 4]),
    "U5": ("IR2110_V42", [9, 3, 2, 13, 10, 11, 12, 6, 5, 7]),
    "U6": ("TC4427_V42", [2, 4, 6, 3, 7]),
    "U7": ("INA240_V42", [2, 3, 4, 5, 6, 7, 8]),
    "U8": ("LM393_V42", [1, 2, 3, 4, 5, 6, 7, 8]),
    "U9": ("REG78_V42", [1, 2, 3]),
    "U11": ("REG78_V42", [1, 2, 3]),
    "PS1": ("B2412S_V42", [1, 2, 4, 6]),
}
IC_PARAMS = {
    "U5": "VDD_UV=2.6", "U7": "GAIN=50", "U9": "VOUT=12 RPASS=0.5 IQ=5m", "U11": "VOUT=5 RPASS=0.3 IQ=4m",
}
DEFAULT_IC_PARAMS = {"U3": "GM=0.5 IKB=1m", "U4": "CTR=2.5"}

# nets that must not be renamed / mapping
def node(net: str) -> str:
    if net == "PGND":
        return "0"
    if net == "GND":
        return "SGND"
    if net and net[0].isdigit():
        return "X" + net
    return net


def parse_eng(s: str) -> float:
    s = (s or "").strip().replace("Ω", "").replace("µ", "u").replace("μ", "u").replace(" ", "")
    m = re.match(r"^([0-9.]+)([pnumkKMGT]?)", s)
    if not m:
        raise ValueError("bad value %r" % s)
    v = float(m.group(1))
    mult = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "": 1.0}[m.group(2)]
    return v * mult


def fmt(x: float) -> str:
    return ("%.7g" % x)


class Netlist:
    def __init__(self, json_path=NETJSON):
        d = json.loads(Path(json_path).read_text(encoding="utf-8"))
        self.d = d
        self.comps = d["components"]
        self.nets = d["nets"]
        self.pin_net = {}
        self.pin_name = {}
        for net, members in self.nets.items():
            for key, m in members.items():
                self.pin_net[(m["des"], m["num"])] = net
                self.pin_name[(m["des"], m["num"])] = m["name"]
        self.counts = d["counts"]
        self.source = d.get("source", "")

    def n(self, des: str, pin: int) -> str:
        net = self.pin_net.get((des, pin))
        if net is None:
            raise KeyError("pin %s-%s not connected in netlist" % (des, pin))
        return node(net)

    def net(self, des: str, pin: int) -> str:
        return self.pin_net[(des, pin)]

    def value(self, des: str) -> str:
        return self.comps[des].get("Value", "")

    # ---------------- netlist-driven element emission ----------------
    def emit_passives(self, cfg):
        out, notes = [], []
        l2_scale = cfg.get("l2_scale", 1.0)
        rp_x = cfg.get("rp1_frac", 2.9 / 3.3)
        for des in sorted(self.comps):
            c = self.comps[des]
            part = (c.get("PARTTYPE") or "")
            if des.startswith("R") and des != "RP1":
                val = parse_eng(self.value(des))
                if des in ("R_CS1", "R_CS2"):
                    val *= cfg.get("rcs_scale", 1.0)
                n1, n2 = self.n(des, 1), self.n(des, 2)
                out.append(f"{des} {n1} {n2} {fmt(val)}")
            elif des.startswith("C"):
                val = parse_eng(self.value(des))
                n1, n2 = self.n(des, 1), self.n(des, 2)
                esr = C_ESR.get(des, 0.01)
                out.append(f"{des} {n1} {n2} {fmt(val)} Rser={fmt(esr)} Rpar=100Meg")
            elif des.startswith("L"):
                val, dcr = L_DATA[des]
                if des == "L2":
                    val *= l2_scale
                n1, n2 = self.n(des, 1), self.n(des, 2)
                out.append(f"{des} {n1} {n2} {fmt(val)} Rser={fmt(dcr)} Rpar=100Meg")
        # potentiometer RP1: pins 1-2-3 = 3V3 - OCP_TH - GND, total 10k, wiper at fraction rp_x from GND
        rtop = 10e3 * (1.0 - rp_x)
        rbot = 10e3 * rp_x
        out.append(f"R_RP1A {self.n('RP1',1)} {self.n('RP1',2)} {fmt(rtop)}")
        out.append(f"R_RP1B {self.n('RP1',2)} {self.n('RP1',3)} {fmt(rbot)}")
        return out

    def emit_diodes(self):
        out = []
        for des, (model, pa, pk) in D_MAP.items():
            dname = des if des.startswith("D") else "D_" + des
            out.append(f"{dname} {self.n(des, pa)} {self.n(des, pk)} {model}")
        return out

    def emit_switches(self):
        out = []
        for des in ("Q1", "Q5", "Q6"):
            # IRF540N pin1=G 2=D 3=S
            out.append(f"M_{des} {self.n(des,2)} {self.n(des,1)} {self.n(des,3)} IRF540N_V42")
        # Q7 AOD4185 P-MOS: pin1=G 2=D 3=S ; closes when V(source=VIN_PROT) - V(gate) > 2V; body diode D->S
        out.append(f"S_Q7 {self.n('Q7',2)} {self.n('Q7',3)} {self.n('Q7',3)} {self.n('Q7',1)} SW_PMOS")
        out.append(f"D_Q7B {self.n('Q7',2)} {self.n('Q7',3)} DBODY_PMOS")
        return out

    def emit_magnetics(self, cfg):
        lm = cfg.get("lm_uH", 27.8)
        lk = cfg.get("lk_uH", 0.14)
        dcr_p = cfg.get("dcr_pri_mohm", 35.0)
        dcr_s = cfg.get("dcr_sec_mohm", 34.5)
        tag = cfg.get("t1_label", "Coilcraft POE40Q-24ED: Lm=27.8uH, Lk=0.14uH, 1:1, DCR pri 35m / sec 34.5m")
        out = [
            "* T1 %s (sim overrides: Lm=%gu Lk=%gu pri %gm / sec %gm)" % (tag, lm, lk, dcr_p, dcr_s),
            ".param Lm=%gu Lk=%.4gu" % (lm, lk),
            ".param Lw={Lm+Lk}",
            ".param Kc={Lm/(Lm+Lk)}",
            f"L_T1P {self.n('T1',1)} {self.n('T1',3)} {{Lw}} Rser={fmt(dcr_p * 1e-3)} Rpar=1Meg",
            f"* T1 secondary: dot pins 9/10 -> SEC_A, return pins 6/7 -> GND (secondary SGND)",
            f"L_T1S {self.n('T1',9)} {self.n('T1',6)} {{Lw}} Rser={fmt(dcr_s * 1e-3)} Rpar=1Meg",
            "K_T1 L_T1P L_T1S {Kc}",
        ]
        return out

    def emit_ics(self, cfg):
        out = []
        ctr = cfg.get("ctr", 2.5)
        for des, (sub, pins) in IC_PINS.items():
            if des == "U7":
                sub = cfg.get("u7_model", sub)
            if des == "U8":
                sub = cfg.get("u8_model", sub)
            if des == "U2":
                sub = cfg.get("u2_model", sub)
            plist = list(pins)
            if des == "U8" and cfg.get("ocp_fast"):
                # ECO-023 D5: OCP comparator senses pre-RS4/C34 I_SENSE (pin2 = IN1-)
                plist = [("I_SENSE" if p == 2 else p) for p in plist]
            nodes = " ".join((node(p) if isinstance(p, str) else self.n(des, p)) for p in plist)
            par = IC_PARAMS.get(des, "")
            if des == "U4":
                par = f"CTR={ctr}"
            if des == "U3":
                par = DEFAULT_IC_PARAMS["U3"]
            if des == "U2" and cfg.get("slope_comp_pp"):
                par = (par + " SLPP=%g" % cfg["slope_comp_pp"]).strip()
            line = f"X{des} {nodes} {sub}"
            if par:
                line += " PARAMS: " + par
            out.append(line)
        # F1 fuse holder (+2A slow fuse, not on-board) and F2 PTC as series resistance
        out.append(f"R_F1 {self.n('F1',1)} {self.n('F1',2)} 0.02")
        out.append(f"R_F2 {self.n('F2',1)} {self.n('F2',2)} 0.10")
        return out


# ---------------------------------------------------------------- U1 MCU behavioural firmware-equivalent block
def mcu_block(cfg):
    vset = cfg["vset"]
    iset = cfg["iset"]
    ilim_cap = cfg.get("ilim_cap", 1.0)
    swovp_en = cfg.get("swovp_en", 1)
    swov_thr = min(vset + 2.0, 58.0)
    vbset = cfg.get("vbset", 65.0)
    legacy = cfg.get("legacy_start", 0)
    tboot_ms = cfg.get("tboot_ms", 20.0)

    def g(v):
        return fmt(v)

    L = []
    L.append("* ================= U1 STM32F103C8T6 (Blue Pill) — firmware-equivalent behavioural controller =================")
    L.append(f"* VSET={vset}V ISET={iset}A ILIM_CAP={ilim_cap}A SW_OVP={'on' if swovp_en else 'off'} VBSET={vbset}V legacy_start={legacy}")
    L.append("* 3V3 LDO from 5V_MCU (Blue Pill onboard regulator), MCU core load 30mA")
    L.append("R_U1_LDO X5V_MCU X3V3 0.5")
    L.append("C_U1_LDO X3V3 SGND 10u Rser=0.01")
    L.append("B_U1_LDO X3V3 SGND V=min(3.3,max(0,V(X5V_MCU,SGND)-0.25))")
    L.append("B_U1_CORE X5V_MCU SGND I=30m*0.5*(1+tanh((V(X5V_MCU,SGND)-2.5)/0.3))")
    alive_delay = cfg.get("alive_delay", 0.0)
    if alive_delay and alive_delay > 0:
        L.append("B_m_alive m_alive SGND V=0.5*(1+tanh((V(X5V_MCU,SGND)-4.0)/0.1))*0.5*(1+tanh((time-%s)/50u))" % fmt(alive_delay))
    else:
        L.append("B_m_alive m_alive SGND V=0.5*(1+tanh((V(X5V_MCU,SGND)-4.0)/0.1))")
    L.append("* ADC sense chain scaling: R1/R6 100k/5.1k -> 20.6078; R2/R7 100k/10k -> 11; R3/R8 100k/4.3k -> 24.2558; INA240 2.5V/A -> 0.4A/V")
    L.append("* ADC scaling + 2-stage RC anti-alias (tau=30us each, ~5.3kHz) so sampling at 10kHz sees averaged values, not 50k/253k ripple")
    for sig, scale, expr in [("vout", "20.607843", "V(VOUT_ADC,SGND)"), ("iout", "0.4", "V(IOUT_ADC,SGND)"),
                             ("vbus", "11.0", "V(VBUS_ADC,SGND)"), ("vboost", "24.255814", "V(VBOOST_ADC,SGND)")]:
        L.append("B_m_%s_f m_%s_f SGND V=%s*min(3.3,max(0,%s))" % (sig, sig, scale, expr))
        L.append("R_m_%s_1 m_%s_f m_%s_1 300" % (sig, sig, sig))
        L.append("C_m_%s_1 m_%s_1 SGND 100n" % (sig, sig))
        L.append("R_m_%s_2 m_%s_1 m_%s 300" % (sig, sig, sig))
        L.append("C_m_%s_2 m_%s SGND 100n" % (sig, sig))

    if legacy:
        L.append("* LEGACY v4.2 firmware startup (inverter/precharge state machine): INIT needs Vbus<3V 50ms -> INV_START Vbus 18..25.5V 20ms -> BYPASS 20ms")
        L.append("B_m_low m_low SGND V=0.5*(1-tanh((V(m_vbus)-3.0)/0.1))*V(m_alive)")
        L.append("B_m_tinit 0 m_tinit I=1u*V(m_low) - 50u*V(m_tinit)*(1-V(m_low)) - 100u*max(0,V(m_tinit)-50.5)")
        L.append("C_m_tinit m_tinit SGND 1n")
        L.append("R_m_tinit m_tinit SGND 1G")
        L.append("B_m_invok 0 m_invok I=0.5m*0.5*(1+tanh((V(m_tinit)-50)/0.2))*(1-V(m_invok))")
        L.append("C_m_invok m_invok SGND 1n")
        L.append("R_m_invok m_invok SGND 1G")
        L.append("B_m_vbwin m_vbwin SGND V=0.5*(1+tanh((V(m_vbus)-18)/0.1))*0.5*(1-tanh((V(m_vbus)-25.5)/0.1))*V(m_invok)")
        L.append("B_m_tpre 0 m_tpre I=1u*V(m_vbwin) - 50u*V(m_tpre)*(1-V(m_vbwin)) - 100u*max(0,V(m_tpre)-20.5)")
        L.append("C_m_tpre m_tpre SGND 1n")
        L.append("R_m_tpre m_tpre SGND 1G")
        L.append("B_m_byp 0 m_byp I=0.5m*0.5*(1+tanh((V(m_tpre)-20)/0.2))*(1-V(m_byp))")
        L.append("C_m_byp m_byp SGND 1n")
        L.append("R_m_byp m_byp SGND 1G")
        L.append("B_m_tbyp 0 m_tbyp I=1u*V(m_byp) - 100u*max(0,V(m_tbyp)-20.5)")
        L.append("C_m_tbyp m_tbyp SGND 1n")
        L.append("R_m_tbyp m_tbyp SGND 1G")
        L.append("B_m_bst 0 m_bst I=0.5m*0.5*(1+tanh((V(m_tbyp)-20)/0.2))*(1-V(m_bst))")
        L.append("C_m_bst m_bst SGND 1n")
        L.append("R_m_bst m_bst SGND 1G")
    else:
        L.append("* BOOT: wait Vbus in 18..25.5V for 20ms (flyback-direct startup, no inverter precharge), then BOOST_SOFT")
        L.append("B_m_vbwin m_vbwin SGND V=0.5*(1+tanh((V(m_vbus)-18)/0.1))*0.5*(1-tanh((V(m_vbus)-25.5)/0.1))*V(m_alive)")
        L.append("B_m_tboot 0 m_tboot I=1u*V(m_vbwin) - 1u*V(m_tboot)*(1-V(m_vbwin)) - 100u*max(0,V(m_tboot)-%s)" % g(tboot_ms + 0.5))
        L.append("C_m_tboot m_tboot SGND 1n")
        L.append("R_m_tboot m_tboot SGND 1G")
        L.append("B_m_bst m_bst SGND V=0.5*(1+tanh((V(m_tboot)-%s)/0.1))" % g(tboot_ms))

    # BOOST_SOFT reference ramp 0.4 V/ms from Vbus+1V to VBSET
    L.append("* BOOST_SOFT: vbref starts at Vbus+1V, ramps 0.4V/ms to VBSET; soft gain x18 until hand-off")
    L.append("* soft-landing reference: 0.4 V/ms up to 63.5V, then 0.05 V/ms for the last 1.5V (limits no-load inductor energy at handoff)")
    L.append("B_m_vbr 0 m_vbr I=(0.4u-0.35u*0.5*(1+tanh((V(m_vbr)-41.3)/0.05)))*0.5*(1+tanh((V(m_bst)-0.5)/0.05)) - 100u*max(0,V(m_vbr)-43.0)")
    L.append("C_m_vbr m_vbr SGND 1n")
    L.append("R_m_vbr m_vbr SGND 1T")
    L.append(f"B_m_vbref m_vbref SGND V=min({g(vbset)}, 22.2+V(m_vbr))")
    # hand-off: |Vboost-VBSET|<0.3V for 10ms after vbref reached
    L.append("B_m_hcond m_hcond SGND V=V(m_bst)*0.5*(1+tanh((V(m_vbref)-%s+0.05)/0.02))*0.5*(1+tanh((0.3-abs(V(m_vboost)-%s))/0.02))" % (g(vbset), g(vbset)))
    L.append("B_m_ht 0 m_ht I=1u*V(m_hcond) - 1u*V(m_ht)*(1-V(m_hcond)) - 100u*max(0,V(m_ht)-10.5)")
    L.append("C_m_ht m_ht SGND 1n")
    L.append("R_m_ht m_ht SGND 1G")
    L.append("B_m_hoff 0 m_hoff I=0.5m*0.5*(1+tanh((V(m_ht)-10.0)/0.05))*(1-V(m_hoff))")
    L.append("C_m_hoff m_hoff SGND 1n")
    L.append("R_m_hoff m_hoff SGND 1T")
    # BUCK_SOFT enable: after hand-off and Vboost >= VBSET-1.5V for 10ms
    L.append(f"B_m_bcond m_bcond SGND V=V(m_hoff)*0.5*(1+tanh((V(m_vboost)-({g(vbset)}-1.5))/0.05))")
    L.append("B_m_bt 0 m_bt I=1u*V(m_bcond) - 1u*V(m_bt)*(1-V(m_bcond)) - 100u*max(0,V(m_bt)-10.5)")
    L.append("C_m_bt m_bt SGND 1n")
    L.append("R_m_bt m_bt SGND 1G")
    L.append("B_m_ben 0 m_ben I=0.5m*0.5*(1+tanh((V(m_bt)-10.0)/0.05))*(1-V(m_ben))")
    L.append("C_m_ben m_ben SGND 1n")
    L.append("R_m_ben m_ben SGND 1T")
    # BUCK_SOFT vref ramp 0.5V/ms to VSET
    L.append("* ECO-021: BUCK_SOFT ramp 0.25 V/ms (was 0.5 V/ms) - halves start-up overshoot at no/light load (PR-11 <=0.2V, avoids OVS/burst limit cycle)")
    L.append("B_m_vr 0 m_vr I=0.25u*V(m_ben) - 100u*max(0,V(m_vr)-%s)" % g(vset + 0.2))
    L.append("C_m_vr m_vr SGND 1n")
    L.append("R_m_vr m_vr SGND 1G")
    L.append(f"B_m_vref m_vref SGND V=min({g(vset)}, V(m_vr))")
    L.append("* E7-03 F2/PTC drop compensation: vref_comp = vref + min(Iout*0.10ohm, 150mV)")
    L.append("B_m_vrefc m_vrefc SGND V=V(m_vref)+min(0.10*max(0,V(m_iout)),0.15)")

    # faults / guard
    L.append("* Hardware BKIN (active low, TIM1 break) -> FAULT latch; software Vout OVP; Vboost 72V latch")
    L.append("B_m_bkinlow m_bkinlow SGND V=0.5*(1-tanh((V(BKIN,SGND)-1.5)/0.1))*V(m_alive)")
    L.append(f"B_m_swo_cond m_swo_cond SGND V={1 if swovp_en else 0}*V(m_alive)*0.5*(1+tanh((V(m_vout)-{g(swov_thr)})/0.02))")
    L.append("* ECO-021: Vout OVP 1-tick debounce (firmware APP_VOUT_OVP_COUNT=1): ~0.02ms model state + ADC filter -> <=0.2ms response")
    L.append("B_m_swo 0 m_swo I=20u*V(m_swo_cond)*(1-V(m_swo)/2) - 200u*V(m_swo)*(1-V(m_swo_cond))")
    L.append("C_m_swo m_swo SGND 1n")
    L.append("R_m_swo m_swo SGND 1G")
    L.append("B_m_swo_trig m_swo_trig SGND V=0.5*(1+tanh((V(m_swo)-0.30)/0.02))")
    L.append("B_m_vbo72 m_vbo72 SGND V=0.5*(1+tanh((V(m_vboost)-72)/0.05))*V(m_alive)")
    L.append("B_m_flt 0 m_flt I=0.5m*max(0,min(1,V(m_bkinlow,SGND)+V(m_swo_trig,SGND)+V(m_vbo72,SGND)-0.5))*(1-V(m_flt,SGND))")
    L.append("C_m_flt m_flt SGND 1n")
    L.append("R_m_flt m_flt SGND 1T")
    L.append("* Boost OVP guard (D4): set Vboost>66.5V, release <66.3V")
    L.append("B_m_gd 0 m_gd I=0.5m*V(m_alive)*(0.5*(1+tanh((V(m_vboost)-66.5)/0.005))*(1-V(m_gd)) - 0.5*(1+tanh((66.3-V(m_vboost))/0.005))*V(m_gd))")
    L.append("C_m_gd m_gd SGND 1n")
    L.append("R_m_gd m_gd SGND 1T")
    L.append("* Buck overshoot guard (E7-10): set Vout>vref_comp+0.30V, release Vout<vref_comp+0.10V")
    L.append("* OVS latch: sharp thresholds (0.005V) so state holds in 0.10-0.30V deadband (old 0.03 slopes leaked to analog equilibrium ~0.6)")
    ovs_en = 1 if cfg.get("ovs_en", 1) else 0
    L.append("B_m_ovs 0 m_ovs I=%d*0.5m*V(m_alive)*V(m_ben)*(0.5*(1+tanh((V(m_vout)-V(m_vrefc)-0.30)/0.005))*(1-V(m_ovs)) - 0.5*(1+tanh((V(m_vrefc)+0.02-V(m_vout))/0.005))*V(m_ovs))" % ovs_en)
    L.append("C_m_ovs m_ovs SGND 1n")
    L.append("R_m_ovs m_ovs SGND 1T")

    # ------------------------------------------------------------ firmware-faithful Type III compensators
    # Continuous-time equivalent of the 10 kHz Q31 biquads in firmware/app/app_ctrl_params.h
    # (tools/sim/out/loop_params_discrete.json).  Buck: K=5.2811*(65/Vboost), fz 100.70/149.95 Hz,
    # fp 25k/80k.  Boost: K=1.2785*(Vbus/21.5)*(65/Vbref)^2 (x18 during BOOST_SOFT), fz 51.73/206.46 Hz,
    # fp 7913/22077 Hz.  Each section is a lead-lag state + integrator state, so the loop keeps the
    # firmware gain scheduling, feedforward, conditional anti-windup, guard and burst modes.
    L.append("* ---- Loop constants (firmware app_ctrl_params.h): Buck K=%.6g fz=%.4f/%.4f fp=%.0f/%.0f Hz ; Boost K=%.6g fz=%.4f/%.4f fp=%.0f/%.0f Hz ----" % (
        BUCK["K"], BUCK["fz1"], BUCK["fz2"], BUCK["fp1"], BUCK["fp2"], BOOST["K"], BOOST["fz1"], BOOST["fz2"], BOOST["fp1"], BOOST["fp2"]))
    L.append("* 连续时间等效 Type III（与固件 Q31 双线性离散系数一致：K_eff*(1+s/wz1)(1+s/wz2)/(s(1+s/wp1)(1+s/wp2))），含增益调度/前馈/条件抗饱和/守卫/burst")

    def ll(tag, u, wz, wp):
        r = wp / wz - 1.0
        x = "m_x" + tag
        y = "m_y" + tag
        L.append("B_llx_%s 0 %s I=1e-9*%.7g*(V(%s)-V(%s))" % (tag, x, wp, u, x))
        L.append("C_llx_%s %s SGND 1n" % (tag, x))
        L.append("R_llx_%s %s SGND 1T" % (tag, x))
        L.append("B_lly_%s %s SGND V=V(%s)+%.7g*(V(%s)-V(%s))" % (tag, y, u, r, u, x))
        return y

    # ================= BOOST 65V loop =================
    L.append("* ---- BOOST: feedforward + Type III (x18 soft) + OVP guard + light-load DCM burst ----")
    L.append("B_m_kb5 m_kb5 SGND V=%.8g*max(V(m_vbus),10)/21.5" % BOOST["K"])
    L.append("B_m_ks2 m_ks2 SGND V=(65/max(V(m_vbref),30))*(65/max(V(m_vbref),30))")
    L.append("B_m_ke5 m_ke5 SGND V=V(m_kb5)*(1+17*(1-V(m_hoff)))*(1+(V(m_ks2)-1)*V(m_hoff))")
    L.append("B_m_e5 m_e5 SGND V=V(m_vbref)-V(m_vboost)")
    L.append("B_m_u5 m_u5 SGND V=V(m_ke5)*V(m_e5)")
    y5a = ll("5a", "m_u5", W5Z1, W5P1)
    y5b = ll("5b", y5a, W5Z2, W5P2)
    L.append("B_m_dff5 m_dff5 SGND V=min(0.85,max(0,if(V(m_vbref)>V(m_vbus),1-V(m_vbus)/max(V(m_vbref),1),0)))")
    L.append("* ECO-020: after hand-off the feedforward is DCM-aware: min(CCM dff, sqrt(p_inst/kp)) with p_inst incl. Buck loss")
    L.append("B_m_dff5e m_dff5e SGND V=(1-V(m_hoff))*V(m_dff5)+V(m_hoff)*min(V(m_dff5),sqrt(max(V(m_p5i),0.02)/max(V(m_kp5),0.01)))")
    L.append("B_m_raw5 m_raw5 SGND V=V(m_dff5e)+V(m_y5i)")
    L.append("B_m_g5a m_g5a SGND V=0.5*(1+tanh((V(m_gd)-0.5)/0.05))")
    L.append("B_m_sat5h m_sat5h SGND V=0.5*(1+tanh((V(m_raw5)-0.88)/0.004))*0.5*(1+tanh(V(m_e5)/0.04))")
    L.append("B_m_sat5l m_sat5l SGND V=0.5*(1+tanh((0.002-V(m_raw5))/0.004))*0.5*(1+tanh(-V(m_e5)/0.04))")
    # light-load DCM burst (firmware D4): p_est EMA tau=2ms; enter <1.0W, exit >1.5W; +/-0.3V band; dp=min(dff,sqrt(p_tgt/kp))
    L.append("* ECO-020: load-power estimate includes Buck conduction loss (D6 Vf 0.5V + 0.55 ohm) so 0.5V/1A does not sit in Boost burst")
    L.append("B_m_p5i m_p5i SGND V=V(m_vboost)*V(m_vboost)/22000+V(m_vout)*V(m_iout)+max(V(m_iout),0)*(0.5+0.55*max(V(m_iout),0))+V(m_vout)*0.06*V(m_ben)*(1-V(m_run))")
    L.append("B_m_p5e 0 m_p5e I=5e-7*(V(m_p5i)-V(m_p5e))")
    L.append("C_m_p5e m_p5e SGND 1n")
    L.append("R_m_p5e m_p5e SGND 1T")
    L.append("B_m_bset5 m_bset5 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((1.0-V(m_p5e))/0.02))")
    L.append("B_m_bclr5 m_bclr5 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((V(m_p5e)-1.5)/0.02))")
    L.append("B_m_b5 0 m_b5 I=1e-9*(1000*(V(m_bset5)*(1-V(m_b5))-V(m_bclr5)*V(m_b5))-1000*V(m_b5)*(1-V(m_run)))")
    L.append("C_m_b5 m_b5 SGND 1n")
    L.append("R_m_b5 m_b5 SGND 1T")
    L.append("B_m_sup5 m_sup5 SGND V=0.5*(1+tanh((V(m_vboost)-65.3)/0.01))")
    L.append("B_m_slo5 m_slo5 SGND V=0.5*(1+tanh((64.7-V(m_vboost))/0.01))")
    L.append("B_m_s5 0 m_s5 I=1e-9*1000*(V(m_b5)*(V(m_sup5)*(1-V(m_s5))-V(m_slo5)*V(m_s5))+(1-V(m_b5))*(1-V(m_s5)))")
    L.append("C_m_s5 m_s5 SGND 1n")
    L.append("R_m_s5 m_s5 SGND 1T")
    L.append("B_m_s5a m_s5a SGND V=0.5*(1+tanh((V(m_s5)-0.5)/0.05))")
    L.append("B_m_vv5 m_vv5 SGND V=max(V(m_vbref),30)")
    L.append("B_m_vb5 m_vb5 SGND V=max(V(m_vbus),1)")
    L.append("B_m_kp5 m_kp5 SGND V=0.01*V(m_vv5)/max(V(m_vv5)-V(m_vb5),0.5)*V(m_vb5)*V(m_vb5)")
    L.append("B_m_pt5 m_pt5 SGND V=min(2.0,max(0.35,2*V(m_p5e)))")
    L.append("B_m_dp5 m_dp5 SGND V=min(V(m_dff5e),sqrt(V(m_pt5)/max(V(m_kp5),0.01)))")
    # integrator state y5i: gate = not(guard) & not(burst) & anti-windup; reset on guard/burst
    L.append("B_m_b5a m_b5a SGND V=0.5*(1+tanh((V(m_b5)-0.5)/0.05))")
    L.append("* ECO-020: hold Boost loop state at 0 (CCM feedforward) during hand-off -> BUCK_SOFT window; avoids DCM wind-up sag at full-power startup")
    L.append("B_m_y5i 0 m_y5i I=1e-9*(V(m_y5b)*(1-V(m_sat5h))*(1-V(m_sat5l))*(1-V(m_g5a))*(1-V(m_b5a))-3000*(V(m_g5a)+V(m_b5a))*V(m_y5i)-600*V(m_hoff)*(1-V(m_ben))*V(m_y5i))")
    L.append("C_m_y5i m_y5i SGND 1n")
    L.append("R_m_y5i m_y5i SGND 1T")
    L.append("B_m_d5c m_d5c SGND V=(1-V(m_b5))*limit(V(m_raw5),0,0.88)+V(m_b5)*(1-V(m_s5a))*V(m_dp5)")
    L.append("B_m_duty5 m_duty5 SGND V=V(m_d5c)*(1-V(m_g5a))*0.5*(1+tanh((V(m_bst)-0.5)/0.05))")
    # ================= BUCK 0.5-55V loop =================
    L.append("* ---- BUCK: smooth CV/CC + Type III + E7-03 vref_comp + E7-10 overshoot guard + light-load burst ----")
    pout_max = float(cfg.get("pout_max", 14.0))
    L.append("B_m_ilim m_ilim SGND V=min(%s, min(%s, %.6g/max(V(m_vref),0.5)))" % (g(iset), g(ilim_cap), pout_max))
    L.append("B_m_ovs_a m_ovs_a SGND V=0.5*(1+tanh((V(m_ovs)-0.5)/0.05))")
    L.append("B_m_ev m_ev SGND V=V(m_vrefc)-V(m_vout)")
    L.append("B_m_ei m_ei SGND V=V(m_ilim)-V(m_iout)")
    # firmware CC entry: e_i = ilim - iout < 0 (current above limit) -> CC, CV loop frozen; exit when e_i >= 0 (bumpless)
    cc_enter = cfg.get("cc_enter")
    cc_hyst = cfg.get("cc_hyst")
    if cc_enter is None:
        # ECO-022: proportional CC entry threshold = max(2mA, 1.5% * Ilim), exit = 2/3 threshold (matches firmware app_logic.c)
        e_n = "max(0.002,0.015*V(m_ilim))"
    else:
        e_n = "%.4g" % float(cc_enter)
    if cc_hyst is None:
        x_n = "max(0.00133,0.010*V(m_ilim))"
    else:
        x_n = "%.4g" % float(cc_hyst)
    L.append("B_m_ccset m_ccset SGND V=V(m_alive)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*0.5*(1+tanh((-V(m_ei)-%s)/0.001))" % e_n)
    L.append("* model fix (align firmware CC exit semantics): exit CC only when e_i>=0 AND Vout has recovered to Vref-50mV; avoids CV/CC chatter on resistive/mid-R loads")
    L.append("B_m_ccclr m_ccclr SGND V=V(m_alive)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*0.5*(1+tanh((V(m_ei)-%s)/0.001))*0.5*(1+tanh((V(m_vout)-V(m_vref)+0.05)/0.01))" % x_n)
    L.append("B_m_cc 0 m_cc I=1e-9*800*(V(m_ccset)*(1-V(m_cc))-V(m_ccclr)*V(m_cc))")
    L.append("C_m_cc m_cc SGND 1n")
    L.append("R_m_cc m_cc SGND 1T")
    L.append("B_m_cc_a m_cc_a SGND V=0.5*(1+tanh((V(m_cc)-0.5)/0.05))")
    L.append("B_m_eb m_eb SGND V=V(m_ev)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*0.5*(1+tanh((V(m_alive)-0.5)/0.1))*(1-V(m_ovs_a))*(1-V(m_cc_a))")
    k_scale = float(cfg.get("k_scale", 1.0))
    fz_scale = float(cfg.get("fz_scale", 1.0))
    L.append("B_m_ke6 m_ke6 SGND V=%.8g/max(V(m_vboost),1)" % (BUCK["K"] * k_scale * 65.0))
    L.append("B_m_u6 m_u6 SGND V=V(m_ke6)*V(m_eb)")
    y6a = ll("6a", "m_u6", W6Z1 * fz_scale, W6P1)
    y6b = ll("6b", y6a, W6Z2 * fz_scale, W6P2)
    L.append("* ECO-021: OVS suspend resets whole Type-III state (x6a/x6b + y6i), matching firmware ps_biquad_reset()")
    L.append("B_m_rst6a 0 m_x6a I=-1e-9*30000*V(m_ovs_a)*V(m_x6a)")
    L.append("B_m_rst6b 0 m_x6b I=-1e-9*30000*V(m_ovs_a)*V(m_x6b)")
    L.append("B_m_dff6 m_dff6 SGND V=min(0.85,max(0,V(m_vrefc)/max(V(m_vboost),1)))")
    L.append("* ECO-021: DCM-aware Buck feedforward d_ff_loop = min(d_ff_CCM, sqrt(200*I_eff*Vout/(Vboost-Vout)^2)); I_eff = i_load_est + 0.06A cap ramp in BUCK_SOFT")
    L.append("B_m_ieff6 m_ieff6 SGND V=max(V(m_i6e),0)+if(V(m_vref)<%s,0.06,0)*V(m_ben)*(1-V(m_run))" % g(vset - 0.002))
    L.append("B_m_dff6l m_dff6l SGND V=min(V(m_dff6),sqrt(max(0,200*V(m_ieff6)*V(m_vout)/(max(V(m_vboost)-V(m_vout),2)*max(V(m_vboost)-V(m_vout),2)))))")
    ff_i = float(cfg.get("ff_i", 0.0))
    if ff_i != 0.0:
        L.append("* transient load feedforward: k_ff*(iout - EMA(iout)) (decays with 5ms EMA)")
        L.append("B_m_ffi6 m_ffi6 SGND V=%.5g*(V(m_iout)-V(m_i6e))*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*(1-V(m_run))" % ff_i)
        L.append("B_m_raw6 m_raw6 SGND V=V(m_dff6l)+V(m_y6i)+V(m_ffi6)")
    else:
        L.append("B_m_raw6 m_raw6 SGND V=V(m_dff6l)+V(m_y6i)")
    L.append("B_m_sat6h m_sat6h SGND V=0.5*(1+tanh((V(m_raw6)-0.95)/0.004))*0.5*(1+tanh(V(m_eb)/0.04))")
    L.append("B_m_sat6l m_sat6l SGND V=0.5*(1+tanh((0.002-V(m_raw6))/0.004))*0.5*(1+tanh(-V(m_eb)/0.04))")
    # buck light-load burst (D1): i_load_est EMA tau=5ms; enter <40mA, exit >60mA; +/-33mV band; dp=sqrt(i_tgt/kc)
    L.append("B_m_i6e 0 m_i6e I=2e-7*(V(m_iout)-V(m_i6e))")
    L.append("C_m_i6e m_i6e SGND 1n")
    L.append("R_m_i6e m_i6e SGND 1T")
    L.append("B_m_bset6 m_bset6 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((0.04-V(m_i6e))/0.003))")
    L.append("B_m_bclr6 m_bclr6 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((V(m_i6e)-0.06)/0.003))")
    L.append("B_m_b6 0 m_b6 I=1e-9*(800*(V(m_bset6)*(1-V(m_b6))-V(m_bclr6)*V(m_b6))-800*V(m_b6)*(1-V(m_run)))")
    L.append("C_m_b6 m_b6 SGND 1n")
    L.append("R_m_b6 m_b6 SGND 1T")
    L.append("B_m_b6a m_b6a SGND V=0.5*(1+tanh((V(m_b6)-0.5)/0.05))")
    L.append("B_m_sup6 m_sup6 SGND V=0.5*(1+tanh((V(m_vout)-(V(m_vrefc)+0.033))/0.004))")
    L.append("B_m_slo6 m_slo6 SGND V=0.5*(1+tanh(((V(m_vrefc)-0.033)-V(m_vout))/0.004))")
    L.append("B_m_s6 0 m_s6 I=1e-9*800*(V(m_b6)*(V(m_sup6)*(1-V(m_s6))-V(m_slo6)*V(m_s6))+(1-V(m_b6))*(1-V(m_s6)))")
    L.append("C_m_s6 m_s6 SGND 1n")
    L.append("R_m_s6 m_s6 SGND 1T")
    L.append("B_m_s6a m_s6a SGND V=0.5*(1+tanh((V(m_s6)-0.5)/0.05))")
    L.append("B_m_vv6 m_vv6 SGND V=max(V(m_vrefc),0.3)")
    L.append("B_m_itg6 m_itg6 SGND V=max(0.005,2*max(V(m_i6e),0))")
    L.append("B_m_kc6 m_kc6 SGND V=max((V(m_vboost)-V(m_vv6))*V(m_vboost)/(200*V(m_vv6)),0.01)")
    L.append("B_m_dp6 m_dp6 SGND V=if(V(m_vref)<%s,V(m_dff6),min(V(m_dff6),sqrt(V(m_itg6)/V(m_kc6))))" % g(vset))
    # CC incremental PI (firmware: Kp=0.15 /A, Ki*Ts=0.03 /A per 100us -> 300 /A/s); tracks CV duty bumplessly
    L.append("B_m_dcv m_dcv SGND V=limit(V(m_raw6),0,0.95)")
    L.append("* CC gains retuned (ECO-021): Kp=0.03 /A, Ki=25 /A/s (was 0.15 / 300); output-current plant has LC peak at ~230Hz, old gains gave PM<0 on 6-32ohm loads")
    L.append("B_m_dcc m_dcc SGND V=limit(V(m_zcc)+0.03*V(m_ei),0,0.95)")
    L.append("B_m_zcc 0 m_zcc I=1e-9*(V(m_cc_a)*(25*V(m_ei)-200*max(0,V(m_zcc)-0.95)+200*max(0,-V(m_zcc)))+(1-V(m_cc_a))*1000*((V(m_dcv)-0.03*V(m_ei))-V(m_zcc)))")
    L.append("C_m_zcc m_zcc SGND 1n")
    L.append("R_m_zcc m_zcc SGND 1T")
    L.append("B_m_dmix m_dmix SGND V=(1-V(m_cc_a))*V(m_dcv)+V(m_cc_a)*V(m_dcc)")
    L.append("B_m_y6i 0 m_y6i I=1e-9*((1-V(m_sat6h))*(1-V(m_sat6l))*(1-V(m_ovs_a))*(1-V(m_b6a))*((1-V(m_cc_a))*V(m_y6b)+V(m_cc_a)*200*((V(m_dcc)-V(m_dff6))-V(m_y6i)))-30000*(V(m_ovs_a)+V(m_b6a))*V(m_y6i))")
    L.append("C_m_y6i m_y6i SGND 1n")
    L.append("R_m_y6i m_y6i SGND 1T")
    L.append("B_m_d6c m_d6c SGND V=(1-V(m_b6))*V(m_dmix)+V(m_b6)*(1-V(m_s6a))*V(m_dp6)")
    L.append("B_m_duty6 m_duty6 SGND V=V(m_d6c)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*(1-V(m_ovs_a))")
    L.append("* firmware duty slew: BOOST_SOFT 0.005/100us=50/s then direct; BUCK_SOFT 0.02/100us=0.2/ms then RUN direct")
    L.append("C_m_d5 m_d5 SGND 1u")
    L.append("R_m_d5 m_d5 SGND 1G")
    L.append("B_m_d5 0 m_d5 I=limit(100*(V(m_duty5)-V(m_d5)),-(50u+0.1*0.5*(1+tanh((V(m_hoff)-0.5)/0.05))),(50u+0.1*0.5*(1+tanh((V(m_hoff)-0.5)/0.05))))")
    L.append("B_m_rcond m_rcond SGND V=V(m_ben)*0.5*(1+tanh((0.15-abs(V(m_vout)-%s))/0.01))" % g(vset))
    L.append("B_m_trun 0 m_trun I=1u*V(m_rcond) - 1u*V(m_trun)*(1-V(m_rcond)) - 100u*max(0,V(m_trun)-20.5)")
    L.append("C_m_trun m_trun SGND 1n")
    L.append("R_m_trun m_trun SGND 1G")
    L.append("B_m_run 0 m_run I=0.5m*0.5*(1+tanh((V(m_trun)-20.0)/0.05))*(1-V(m_run))")
    L.append("C_m_run m_run SGND 1n")
    L.append("R_m_run m_run SGND 1T")
    L.append("C_m_d6 m_d6 SGND 1u")
    L.append("R_m_d6 m_d6 SGND 1G")
    L.append("B_m_d6 0 m_d6 I=limit(100*(V(m_duty6)-V(m_d6)), -(200u+0.1*0.5*(1+tanh((V(m_run)-0.5)/0.05))), (200u+0.1*0.5*(1+tanh((V(m_run)-0.5)/0.05))))")
    # PWM 50kHz sawtooth 0..1
    L.append("* ---- 50kHz PWM (TIM1 center-aligned equivalent modelled as trailing-edge 0..1 saw) ----")
    L.append("V_m_saw m_saw SGND PULSE(0 1 0 19.9u 10n 10n 20u)")
    L.append("B_m_pwm5 PWM_BOOST SGND V=if((V(m_d5)>0.003)&(V(m_saw)<V(m_d5))&(V(m_alive)>0.5)&(V(m_flt)<0.5), V(X3V3,SGND), 0)")
    L.append("B_m_pwm6 PWM_BUCK SGND V=if((V(m_d6)>0.003)&(V(m_saw)<V(m_d6))&(V(m_alive)>0.5)&(V(m_flt)<0.5), V(X3V3,SGND), 0)")
    L.append("B_m_pc13 PC13 SGND V=V(X3V3,SGND)*(1-V(m_flt))*0.5*(1+tanh((V(m_alive)-0.5)/0.1))")
    return "\n".join(L)


def save_line():
    nodes = [
        "V(SGND)", "V(VIN)", "V(VIN_F)", "V(VIN_PROT)", "V(VIN_U9)", "V(X12V_PRI)", "V(X12V_RAW)", "V(X12V_SEC)",
        "V(X5V_SEC)", "V(X5V_MCU)", "V(X3V3)", "V(VBUS)", "V(REC_P)", "V(SEC_A)", "V(SW_FLY)", "V(GATE_FLY)",
        "V(CLAMP)", "V(CS_PIN)", "V(UC_COMP)", "V(OPTO_K)", "V(OPTO_A)", "V(FB_REF)", "V(SW_BOOST)", "V(G5)",
        "V(VBOOST)", "V(SW_BUCK)", "V(G6)", "V(VOUT_F)", "V(VOUT)", "V(VOUT_TERM)", "V(BKIN)", "V(OCP_TH)",
        "V(OVP_REF)", "V(VOUT_ADC)", "V(IOUT_ADC)", "V(VBUS_ADC)", "V(VBOOST_ADC)", "V(SD_BUCK)", "V(BST_BUCK)",
        "V(DRV_BUCK)", "V(DRV_BOOST)", "V(PWM_BUCK)", "V(PWM_BOOST)", "V(I_SENSE)", "V(Q7_G)",
        "V(m_flt)", "V(m_bkinlow)", "V(m_swo)", "V(m_swo_trig)", "V(m_vbo72)", "V(m_bst)", "V(m_ben)", "V(m_hoff)", "V(m_vbref)", "V(m_vref)", "V(m_duty5)", "V(m_duty6)", "V(m_d5)", "V(m_d6)", "V(m_run)",
        "V(m_gd)", "V(m_ovs)", "V(m_vout)", "V(m_vboost)", "V(m_vbus)", "V(m_iout)", "V(m_alive)", "V(m_tboot)", "V(m_ht)", "V(m_bt)",
        "I(L_T1P)", "I(L_T1S)", "I(L2)", "I(L3)", "I(Rsh)", "I(R_CS1)", "I(R_LED)", "I(D1)", "I(D5)", "I(D6)",
        "I(V_J1)", 
    ]
    return ".save " + " ".join(nodes)


def save_line_gate():
    nodes = [
        "V(SGND)", "V(VIN_PROT)", "V(VBUS)", "V(REC_P)", "V(VBOOST)", "V(VOUT_F)", "V(VOUT)", "V(VOUT_TERM)",
        "V(SW_FLY)", "V(CS_PIN)", "V(UC_COMP)", "V(OPTO_K)", "V(FB_REF)", "V(SW_BOOST)", "V(SW_BUCK)",
        "V(BKIN)", "V(VOUT_ADC)", "V(IOUT_ADC)", "V(VBUS_ADC)", "V(VBOOST_ADC)", "V(X12V_PRI)", "V(X12V_RAW)",
        "V(X12V_SEC)", "V(X5V_SEC)", "V(X5V_MCU)", "V(X3V3)", "V(PWM_BUCK)", "V(PWM_BOOST)", "V(G6)", "V(G5)",
        "V(m_alive)", "V(m_flt)", "V(m_bst)", "V(m_ben)", "V(m_hoff)", "V(m_vbref)", "V(m_vref)", "V(m_vrefc)",
        "V(m_vout)", "V(m_vboost)", "V(m_vbus)", "V(m_iout)", "V(m_duty5)", "V(m_duty6)", "V(m_d5)", "V(m_d6)", "V(m_run)", "V(m_gd)", "V(m_ovs)",
        "V(m_bkinlow)", "V(m_swo_trig)", "V(m_vbo72)", "V(m_y5i)", "V(m_y6i)", "V(m_dff6l)", "V(m_ieff6)", "V(m_x6a)", "V(m_x6b)", "V(m_y6a)", "V(m_y6b)", "V(m_u6)", "V(m_raw6)", "V(m_cc)", "V(m_dcc)", "V(m_dcv)", "V(m_zcc)", "V(m_ovs_a)", "V(m_i6e)", "V(m_p5e)", "V(m_e5)", "V(m_eb)", "V(m_b5)", "V(m_b6)", "V(OCP_TH)", "V(OVP_REF)", "V(VIN_F)", "V(VIN_U9)", "I(L_T1P)", "I(L_T1S)", "I(L2)", "I(L3)", "I(Rsh)", "I(R_CS1)", "I(R_LED)", "I(V_J1)",
    ]
    return ".save " + " ".join(nodes)


def save_line_demo():
    nodes = [
        "V(SGND)", "V(VIN)", "V(VIN_F)", "V(VIN_PROT)", "V(VIN_U9)", "V(X12V_PRI)", "V(X12V_RAW)", "V(X12V_SEC)",
        "V(X5V_SEC)", "V(X5V_MCU)", "V(X3V3)", "V(VBUS)", "V(REC_P)", "V(SEC_A)", "V(SW_FLY)", "V(GATE_FLY)",
        "V(CLAMP)", "V(CS_PIN)", "V(UC_COMP)", "V(OPTO_K)", "V(OPTO_A)", "V(FB_REF)", "V(SW_BOOST)", "V(G5)",
        "V(VBOOST)", "V(SW_BUCK)", "V(G6)", "V(VOUT_F)", "V(VOUT)", "V(VOUT_TERM)", "V(BKIN)", "V(OCP_TH)",
        "V(OVP_REF)", "V(VOUT_ADC)", "V(IOUT_ADC)", "V(VBUS_ADC)", "V(VBOOST_ADC)", "V(DRV_BUCK)", "V(DRV_BOOST)",
        "V(PWM_BUCK)", "V(PWM_BOOST)", "V(I_SENSE)", "V(m_alive)", "V(m_flt)", "V(m_bst)", "V(m_hoff)", "V(m_ben)",
        "V(m_vbref)", "V(m_vref)", "V(m_d5)", "V(m_d6)", "V(m_duty5)", "V(m_duty6)", "V(m_run)", "V(m_gd)", "V(m_ovs)",
        "V(m_vout)", "V(m_vboost)", "V(m_vbus)", "V(m_iout)", "I(L_T1P)", "I(L_T1S)", "I(L2)", "I(L3)", "I(Rsh)", "I(R_CS1)", "I(R_LED)", "I(V_J1)",
    ]
    return ".save " + " ".join(nodes)


def build_meas(cfg, tstop, win=0.010):
    a = max(0.0, tstop - win)
    m = []
    def add(s): m.append(s)
    add(".meas tran vbus_avg AVG V(VBUS) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vbus_pp PP V(VBUS) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vbus_max MAX V(VBUS) FROM 0 TO %.6g" % tstop)
    add(".meas tran vbus_min MIN V(VBUS) FROM 0 TO %.6g" % tstop)
    add(".meas tran vboost_avg AVG V(VBOOST) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vboost_pp PP V(VBOOST) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vboost_max MAX V(VBOOST) FROM 0 TO %.6g" % tstop)
    add(".meas tran vboost_min MIN V(VBOOST) FROM 0 TO %.6g" % tstop)
    add(".meas tran vout_avg AVG V(VOUT) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vout_pp PP V(VOUT) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vout_max MAX V(VOUT) FROM 0 TO %.6g" % tstop)
    add(".meas tran vout_min MIN V(VOUT) FROM 0 TO %.6g" % tstop)
    add(".meas tran vout_term_avg AVG V(VOUT_TERM) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vout_f_avg AVG V(VOUT_F) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vout_end FIND V(VOUT) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran vout_term_end FIND V(VOUT_TERM) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran vboost_end FIND V(VBOOST) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran vbus_end FIND V(VBUS) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran irsh_avg AVG I(Rsh) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran irsh_max MAX I(Rsh) FROM 0 TO %.6g" % tstop)
    add(".meas tran il2_max MAX I(L2) FROM 0 TO %.6g" % tstop)
    add(".meas tran il3_max MAX I(L3) FROM 0 TO %.6g" % tstop)
    add(".meas tran il3_avg AVG I(L3) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran ipri_max MAX I(L_T1P) FROM 0 TO %.6g" % tstop)
    add(".meas tran ipri_avg AVG I(L_T1P) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran isec_max MAX I(L_T1S) FROM 0 TO %.6g" % tstop)
    add(".meas tran swfly_max MAX V(SW_FLY) FROM 0 TO %.6g" % tstop)
    add(".meas tran voutadc_end FIND V(VOUT_ADC) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran ioutadc_end FIND V(IOUT_ADC) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran bkin_end FIND V(BKIN) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran bkin_min MIN V(BKIN) FROM 0 TO %.6g" % tstop)
    add(".meas tran bkin_max MAX V(BKIN) FROM 0 TO %.6g" % tstop)
    add(".meas tran ocpth_end FIND V(OCP_TH) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran ovpref_end FIND V(OVP_REF) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran flt_end FIND V(m_flt) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran flt_max MAX V(m_flt) FROM 0 TO %.6g" % tstop)
    add(".meas tran gd_max MAX V(m_gd) FROM 0 TO %.6g" % tstop)
    add(".meas tran ovs_max MAX V(m_ovs) FROM 0 TO %.6g" % tstop)
    add(".meas tran bst_end FIND V(m_bst) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran ben_end FIND V(m_ben) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran hoff_end FIND V(m_hoff) AT=%.7g" % (tstop * (1 - 1e-6)))
    add(".meas tran duty5_avg AVG V(m_d5) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran duty6_avg AVG V(m_d6) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran v12pri_avg AVG V(X12V_PRI) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran v12sec_avg AVG V(X12V_SEC) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran v5sec_avg AVG V(X5V_SEC) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran v5mcu_avg AVG V(X5V_MCU) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran v3v3_avg AVG V(X3V3) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran iin_avg AVG I(V_J1) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vrecp_avg AVG V(REC_P) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vinprot_min MIN V(VIN_PROT) FROM 0 TO %.6g" % tstop)
    add(".meas tran ivin_max MAX I(V_J1) FROM 0 TO %.6g" % tstop)
    add(".meas tran iled_avg AVG I(R_LED) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran iled_min MIN I(R_LED) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vopto_k_avg AVG V(OPTO_K) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vfb_avg AVG V(FB_REF) FROM %.5g TO %.6g" % (a, tstop))
    add(".meas tran vout_pk_after FIND V(VOUT) AT=%.7g" % (tstop * 0.999))
    vset = cfg["vset"]
    if cfg.get("mode") in ("cold", "seq") and vset > 0.2:
        add(".meas tran t_vout_90 WHEN V(VOUT)=%.6g RISE=1" % (0.9 * vset))
        add(".meas tran t_vout_99 WHEN V(VOUT)=%.6g RISE=1" % (0.99 * vset))
        add(".meas tran t_vboost65 WHEN V(VBOOST)=64.5 RISE=1")
    return "\n".join(m)


def load_expr(cfg):
    i0 = cfg["iload"]
    i1 = cfg.get("iload2", i0)
    tstep = cfg.get("tstep", cfg["tstop"] + 1.0)
    step = "0.5*(1+tanh((time-%s)/200u))" % fmt(tstep) if abs(i1 - i0) > 1e-12 else "1"
    if cfg.get("load_resistive"):
        r0 = cfg["vset"] / max(i0, 1e-6)
        r1 = cfg["vset"] / max(i1, 1e-6) if i1 > 1e-9 else 1e6
        return f"V(VOUT_TERM)/({fmt(r0)}+({fmt(r1 - r0)})*{step})"
    en = cfg.get("load_en_th", 0.12)
    t_en = cfg.get("load_en_time", 0.0)
    ten = f"*0.5*(1+tanh((time-{fmt(t_en)})/50u))" if t_en and t_en > 0 else ""
    return f"({fmt(i0)}+({fmt(i1 - i0)})*{step})*0.5*(1+tanh((V(VOUT_TERM,SGND)-{fmt(en)})/0.05)){ten}"


def build_case(name, cfg, out_json=True):
    nl = Netlist(cfg.get("netjson", NETJSON))
    tstop = cfg["tstop"]
    lines = []
    lines.append(f"* v4.2 WHOLE-CIRCUIT LTspice simulation - {name}")
    lines.append(f"* generated from {nl.source} (counts {nl.counts}) — netlist-driven, not hand-redrawn")
    lines.append(f"* VIN={cfg['vin']}V VSET={cfg['vset']}V ISET={cfg['iset']}A ILOAD={cfg['iload']}A mode={cfg['mode']} tstop={tstop}s")
    lines.append(f'.include "{LIB.as_posix()}"')
    lines.append(".options plotwinsize=0")
    lines.append(".options reltol=%s abstol=1e-9 vntol=1e-4 method=gear trtol=%s" % (cfg.get("reltol", "3e-3"), cfg.get("trtol", 7)))
    lines.append("")
    lines.append("* ---------------- testbench (J1 input source, J2 electronic load, isolation reference) ----------------")
    if cfg.get("vin2") is not None and cfg.get("t_vin") is not None:
        tv = float(cfg["t_vin"]); v2 = float(cfg["vin2"])
        lines.append(f"V_J1 VIN 0 PWL(0 0 200u {cfg['vin']} {fmt(tv)} {cfg['vin']} {fmt(tv + 100e-6)} {fmt(v2)})")
    else:
        lines.append(f"V_J1 VIN 0 PWL(0 0 200u {cfg['vin']})")
    lines.append(f"B_LOAD VOUT_TERM SGND I={load_expr(cfg)}")
    inj = cfg.get("inj")
    if inj:
        amp, t0, dur = inj[0], inj[1], inj[2]
        node = inj[3] if len(inj) > 3 else "VBOOST"
        lines.append(f"B_INJ SGND {node} I={amp}*0.5*(1+tanh((time-{t0})/20u))*(1-0.5*(1+tanh((time-{t0 + dur})/20u)))")
    lines.append("* SGND (secondary GND) tied to SPICE ground 0 by 0V source (same common-ground convention as ECO-015/016/017; isolation parasitics NOT modelled)")
    lines.append("V_SGND SGND 0 0")
    if cfg.get("precharge"):
        iout = cfg.get("iload", 0.0)
        vset = cfg["vset"]
        voutf = vset + 0.15 * iout
        def pulse(node, q):
            amp = q / 0.5e-3
            return f"I_PRE_{node} SGND {node} PWL(0 0 10u {fmt(amp)} 0.5m {fmt(amp)} 0.52m 0)"
        lines.append("* steady-state precharge pulses (secondary-referenced, charge-neutral; off before t=0.52ms): REC_P/VBUS 21.2V, VBOOST 65V, VOUT_F=Vset+0.15*Iout")
        lines.append(pulse("REC_P", 20.5 * 470e-6))
        lines.append(pulse("VBUS", 20.5 * 470e-6))
        lines.append(pulse("VBOOST", 62.5 * (220e-6 + 10e-6)))
        lines.append(pulse("VOUT_F", max(0.05, voutf - 0.15) * (220e-6 + 10e-6 + 10e-6 + 0.1e-6)))
    lines.append("")
    lines.append("* ---------------- components emitted from the v4.2 netlist ----------------")
    lines += nl.emit_passives(cfg)
    lines += nl.emit_diodes()
    lines += nl.emit_switches()
    lines += nl.emit_magnetics(cfg)
    lines += nl.emit_ics(cfg)
    lines.append("")
    lines.append("* ---------------- unconnected/non-power parts: J3/J4/J5 headers, K1/K2 keys (open), U1 HMI pins ----------------")
    lines.append("* (J1=pins VIN/PGND, J2=pins VOUT_TERM/SGND are exercised by V_J1 / B_LOAD above)")
    lines.append("")
    lines += mcu_block(cfg).splitlines()
    lines.append("")
    lines.append(save_line() if cfg.get("save_set", "full") == "full" else (save_line_gate() if cfg.get("save_set") == "gate" else save_line_demo()))
    ic = cfg.get("ic") or []
    lines.append(f".tran 0 {tstop} 0 {cfg.get('maxstep', '50n')} uic")
    if ic:
        lines.append(".ic " + " ".join(ic))
    lines.append(build_meas(cfg, tstop, cfg.get("win", 0.010)))
    for em in (cfg.get("extra_meas") or []):
        lines.append(em)
    uses_legacy = cfg.get("legacy_start", 0)
    lines.append(".end")
    CIR.mkdir(parents=True, exist_ok=True)
    path = CIR / f"{name}.cir"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    if out_json:
        (CIR / f"{name}.json").write_text(json.dumps({"name": name, "cfg": cfg, "netjson": str(cfg.get("netjson", NETJSON)), "cir": str(path)}, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def steady_ic(cfg, iout):
    vset = cfg["vset"]
    voutf = vset + min(0.10 * iout, 0.15)
    ic = [
        "V(m_tboot)=21", "V(m_bst)=1", "V(m_vbr)=%s" % fmt(65 - 22.2), "V(m_vbref)=65",
        "V(m_ht)=11", "V(m_hoff)=1", "V(m_bt)=11", "V(m_ben)=1",
        "V(m_vr)=%s" % fmt(vset), "V(m_vref)=%s" % fmt(vset),
        "V(m_vrefc)=%s" % fmt(voutf),
    ]
    return ic


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="smoke")
    ap.add_argument("--vin", type=float, default=24.0)
    ap.add_argument("--vset", type=float, default=12.0)
    ap.add_argument("--iset", type=float, default=1.0)
    ap.add_argument("--iload", type=float, default=1.0)
    ap.add_argument("--mode", default="steady", choices=["steady", "cold", "step", "fault"])
    ap.add_argument("--tstop", type=float, default=0.06)
    ap.add_argument("--maxstep", default="50n")
    ap.add_argument("--steady-ic", action="store_true")
    ap.add_argument("--legacy-start", type=int, default=0)
    ap.add_argument("--ctr", type=float, default=2.5)
    ap.add_argument("--l2-scale", type=float, default=1.0)
    ap.add_argument("--lm", type=float, default=27.8)
    a = ap.parse_args()
    cfg = dict(vin=a.vin, vset=a.vset, iset=a.iset, iload=a.iload, mode=a.mode, tstop=a.tstop,
               maxstep=a.maxstep, ctr=a.ctr, l2_scale=a.l2_scale, lm_uH=a.lm, legacy_start=a.legacy_start)
    if a.steady_ic:
        cfg["ic"] = steady_ic(cfg, a.iload)
        cfg["precharge"] = True
        cfg["alive_delay"] = 0.025
        cfg["load_en_time"] = 0.025
    p = build_case(a.name, cfg)
    print(p)
