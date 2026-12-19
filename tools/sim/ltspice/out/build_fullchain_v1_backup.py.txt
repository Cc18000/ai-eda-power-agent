#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_fullchain.py — v4.0 downstream full chain (Boost 65V + Buck 0.5-55V) LTspice netlist generator.

Switching-level power stages (IRF540N VDMOS, SS310, L2 1mH, L3 2mH, caps) at 50 kHz.
Controllers: continuous-time equivalent of the frozen 10 kHz Type III discrete compensators
(loop_params.json zeros/poles/K, same gain scheduling K_eff), dff feed-forward, smooth CV/CC min-select,
soft-start ramps (Boost 0.4V/ms, Buck 0.5V/ms), gain x18 during Boost soft-start, OVP guard (Vset+1.5V),
fault latch BKIN: OCP I(Rsh)>1.16A, OVP Vout>57.9V, Vboost>72V.
The flyback stage is represented by an ideal 21.2V bus + C1 470uF (flyback verified separately).
"""
import argparse
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CIR = os.path.join(HERE, "cir")

# frozen loop parameters (tools/sim/out/loop_params.json)
BUCK = dict(fz1=100.70038, fz2=149.94906, fp1=25000.0, fp2=80000.0, K=5.2811407)
BOOST = dict(fz1=51.72727097, fz2=206.46202455, fp1=7912.90922, fp2=22076.96353, K=1.27852136)


def ktot(p):
    wz1, wz2, wp1, wp2 = [2 * math.pi * p[k] for k in ("fz1", "fz2", "fp1", "fp2")]
    return p["K"] * wp1 * wp2 / (wz1 * wz2), wz1, wz2, wp1, wp2


KT5, W5Z1, W5Z2, W5P1, W5P2 = ktot(BOOST)
KT6, W6Z1, W6Z2, W6P1, W6P2 = ktot(BUCK)

TMPL = r"""* v4.0 downstream full chain (Boost -> Buck) — {name}
* VSET={vset}V, Ilimit={ilim}A, load I0={i0}A -> I1={i1}A at t={tstep}s, tstop={tstop}s
* switching-level power stages 50kHz + continuous-time equivalent of frozen Type III (10kHz discrete)
.include "{lib}"
.options plotwinsize=0
.options reltol=3e-3 abstol=1e-8 vntol=1e-4 method=gear

.param VSET={vset} VBSET=65 ILIM={ilim} I0={i0} I1={i1} TSTEP={tstep} RL0={RL0} RL1={RL1}

* ---------------- bus (flyback verified separately: 21.2V) ----------------
Vbus vbus 0 21.2
C1 vbus 0 470u Rser=0.03
Rbleed vbus 0 4.7k

* ---------------- 50kHz sawtooth ----------------
Vsaw saw 0 PULSE(0 1 0 19.9u 1n 1n 20u)

* ---------------- Boost power stage ----------------
L2 vbus sw_b 1m Rser=0.25
M5 sw_b g5b 0 IRF540N
D5 sw_b vboost SS310
C2 vboost 0 220u Rser=0.10
C2B vboost 0 10u Rser=0.02
R4 vboost 0 22k

* ---------------- Buck power stage ----------------
M6 vboost g6b sw_k IRF540N
D6 0 sw_k SS310
L3 sw_k vout_f 2.0m Rser=0.30
C3 vout_f 0 220u Rser=0.10
C3B vout_f 0 10u Rser=0.02
C3C vout_f 0 10u Rser=0.02
C3D vout_f 0 100n Rser=0.01
R5 vout_f 0 10k
Rsh vout_f vout 0.05
R_F2 vout vout_j 0.10
* programmable load (tanh step, enabled only when output is up)
Bload vout_j 0 I=V(vout_j)/(RL0+(RL1-RL0)*0.5*(1+tanh((time-TSTEP)/50u)))

* ---------------- fault latch (BKIN): OCP 1.16A, OVP Vout 57.9V, Vboost 72V ----------------
Bf 0 flt I=10m*0.5*(1+tanh((I(Rsh)-1.16)/0.005))+10m*0.5*(1+tanh((V(vout)-57.9)/0.02))+10m*0.5*(1+tanh((V(vboost)-72)/0.05))
Cf flt 0 100p
Rf flt 0 1G

* ---------------- Boost controller (Type III equivalent, K_eff=K*(Vbus/21.5)*(65/Vref)^2, x18 soft) ----------------
{ref5_line}
Bkf kf 0 V=1+17*0.5*(1-tanh((V(ref5)-64.7)/0.05))
Be5 e5 0 V=V(ref5)-V(vboost)
Bint5 0 x5 I=V(e5)
Cx5 x5 0 1
Rx5 x5 0 1G
Bz5 0 z5 I={wp1_5}*(V(x5)-V(z5))
Cz5 z5 0 1
Rz5 z5 0 1G
By5 y5 0 V={r1_5}*V(x5)-{r1m_5}*V(z5)
Bw5 0 w5 I={wp2_5}*(V(y5)-V(w5))
Cw5 w5 0 1
Rw5 w5 0 1G
Bq5 q5 0 V={r2_5}*V(y5)-{r2m_5}*V(w5)
* duty = limit(dff + Ktot*Kfac*(vbus/21.5)*(65/ref)^2*q5, 0, 0.88); dff = max(0, 1-vbus/ref)
Bd5 duty5 0 V=limit(if(V(ref5)>V(vbus),1-V(vbus)/V(ref5),0)+{KT5}*V(kf)*(V(vbus)/21.5)*(65/max(V(ref5),2))*(65/max(V(ref5),2))*V(q5),0,0.88)

* ---------------- Buck controller (Type III equivalent, K_eff=K*(65/Vboost), CV/CC min-select) ----------------
{refb_line}
Bev ev 0 V=V(refb)-V(vout)
Bei ei 0 V=10*(ILIM-I(Rsh))
Beb eb 0 V=0.5*(V(ev)+V(ei)-sqrt((V(ev)-V(ei))*(V(ev)-V(ei))+0.0004))
Bint6 0 x6 I=V(eb)
Cx6 x6 0 1
Rx6 x6 0 1G
Bz6 0 z6 I={wp1_6}*(V(x6)-V(z6))
Cz6 z6 0 1
Rz6 z6 0 1G
By6 y6 0 V={r1_6}*V(x6)-{r1m_6}*V(z6)
Bw6 0 w6 I={wp2_6}*(V(y6)-V(w6))
Cw6 w6 0 1
Rw6 w6 0 1G
Bq6 q6 0 V={r2_6}*V(y6)-{r2m_6}*V(w6)
Bd6 duty6 0 V=limit(V(refb)/V(vboost)+{KT6}*(65/V(vboost))*V(q6),0,0.95)

* ---------------- PWM + gate drives ----------------
Bpwm5 pwm5 0 V=if((V(saw)<V(duty5))&(V(flt)<2.5)&(V(vboost)<66.5),1,0)
Bpwm6 pwm6 0 V=if((V(saw)<V(duty6))&(V(flt)<2.5),1,0)
Bg5 g5d 0 V=12*V(pwm5)
Rg5 g5d g5b 10
Bg6 g6d sw_k V=12*V(pwm6)
Rg6 g6d g6b 10

.save V(vbus) V(vboost) V(vout) V(vout_f) V(sw_b) V(sw_k) V(g5b) V(g6b) V(duty5) V(duty6) V(ref5) V(refb) V(flt) V(opto_k) I(L2) I(L3) I(Rsh) I(Vbus)
{ic_line}
.tran 0 {tstop} 0 {maxstep} uic
{meas}
.end
"""


def _meas(vset, tstop, i0, i1, tstep, win=0.010):
    """LTspice .meas statements: steady-state window [tstop-win, tstop] unless noted."""
    t1 = float(tstop)
    a = max(0.0, t1 - win)
    m = []
    m.append(".meas tran vbus_avg AVG V(vbus) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran vboost_avg AVG V(vboost) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran vboost_max MAX V(vboost) FROM 0 TO %.4g" % t1)
    m.append(".meas tran vboost_min MIN V(vboost) FROM 0 TO %.4g" % t1)
    m.append(".meas tran vboost_pp PP V(vboost) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran vout_avg AVG V(vout) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran vout_max MAX V(vout) FROM 0 TO %.4g" % t1)
    m.append(".meas tran vout_min MIN V(vout) FROM 0 TO %.4g" % t1)
    m.append(".meas tran vout_pp PP V(vout) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran vout_end FIND V(vout) AT=%.6g" % (t1 * (1 - 1e-6)))
    m.append(".meas tran voutf_avg AVG V(vout_f) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran irsh_avg AVG I(Rsh) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran irsh_max MAX I(Rsh) FROM 0 TO %.4g" % t1)
    m.append(".meas tran il2_max MAX I(L2) FROM 0 TO %.4g" % t1)
    m.append(".meas tran il2_min MIN I(L2) FROM 0 TO %.4g" % t1)
    m.append(".meas tran il3_max MAX I(L3) FROM 0 TO %.4g" % t1)
    m.append(".meas tran il3_min MIN I(L3) FROM 0 TO %.4g" % t1)
    m.append(".meas tran il3_avg AVG I(L3) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran il3_pp PP I(L3) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran ivbus_avg AVG I(Vbus) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran swb_max MAX V(sw_b) FROM 0 TO %.4g" % t1)
    m.append(".meas tran swk_max MAX V(sw_k) FROM 0 TO %.4g" % t1)
    m.append(".meas tran swk_min MIN V(sw_k) FROM 0 TO %.4g" % t1)
    m.append(".meas tran flt_max MAX V(flt) FROM 0 TO %.4g" % t1)
    m.append(".meas tran flt_end FIND V(flt) AT=%.6g" % (t1 * (1 - 1e-6)))
    m.append(".meas tran duty5_avg AVG V(duty5) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran duty6_avg AVG V(duty6) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran duty6_max MAX V(duty6) FROM 0 TO %.4g" % t1)
    # 90% / 99% rise time of vout and vboost (time of first crossing)
    m.append(".meas tran t_vout_90 WHEN V(vout)=%.5g RISE=1" % (0.9 * vset) if vset > 0.2 else ".meas tran t_vout_90 FIND time AT=0")
    m.append(".meas tran t_vout_99 WHEN V(vout)=%.5g RISE=1" % (0.99 * vset) if vset > 0.2 else ".meas tran t_vout_99 FIND time AT=0")
    # load-step window metrics (from tstep to +5ms and final)
    if abs(i1 - i0) > 1e-9:
        m.append(".meas tran vout_pre FIND V(vout) AT=%.6g" % (tstep - 1e-5))
        m.append(".meas tran step_vmax MAX V(vout) FROM %.6g TO %.6g" % (tstep, t1))
        m.append(".meas tran step_vmin MIN V(vout) FROM %.6g TO %.6g" % (tstep, t1))
        m.append(".meas tran step_v5ms AVG V(vout) FROM %.6g TO %.6g" % (tstep + 5e-3, tstep + 5.05e-3))
        m.append(".meas tran step_il3max MAX I(L3) FROM %.6g TO %.6g" % (tstep, t1))
        m.append(".meas tran step_il3min MIN I(L3) FROM %.6g TO %.6g" % (tstep, t1))
    return "\n".join(m)


def build(name, vset=12.0, ilim=1.0, i0=1.0, i1=None, tstep=None, tstop=0.25, lib=None, extra_meas="", prebias=False, maxstep="50n"):
    lib = lib or os.path.join(HERE, "models_v40.lib")
    if i1 is None:
        i1 = i0
    if tstep is None:
        tstep = tstop * 0.8
    tbs5 = 65.0 / 0.4e3      # 0.1625 s (0.4 V/ms)
    tbs6 = vset / 0.5e3      # 0.5 V/ms
    if tstop <= 0.06 and tstep is None:
        tstep = tstop * 0.5
    if prebias:
        ref5_line = "Vref5 ref5 0 65"
        refb_line = "Vrefb refb 0 %g" % vset
        ic_line = ".ic V(vboost)=65 V(vout)=%g V(vout_f)=%g V(vout_j)=%g V(flt)=0" % (vset, vset, vset)
    else:
        ref5_line = "Vref5 ref5 0 PWL(0 0 %g 65)" % tbs5
        refb_line = "Vrefb refb 0 PWL(0 0 %g %g)" % (tbs6, vset)
        ic_line = ".ic V(vbus)=21.2 V(vboost)=21.2 V(vout)=0 V(vout_f)=0 V(vout_j)=0 V(flt)=0"
    R0 = (vset / i0) if i0 > 1e-6 else 1e6
    R1 = (vset / i1) if i1 > 1e-6 else 1e6
    kw = dict(
        name=name, RL0=R0, RL1=R1, ref5_line=ref5_line, refb_line=refb_line, ic_line=ic_line, maxstep=maxstep, vset=vset, ilim=ilim, i0=i0, i1=i1, tstep=tstep, tstop=tstop,
        lib=lib.replace("\\", "/"),
        tbs5=tbs5, tbs6=tbs6,
        KT5=KT5, KT6=KT6,
        wp1_5=W5P1, wp2_5=W5P2, r1_5=W5P1 / W5Z1, r1m_5=W5P1 / W5Z1 - 1, r2_5=W5P2 / W5Z2, r2m_5=W5P2 / W5Z2 - 1,
        wp1_6=W6P1, wp2_6=W6P2, r1_6=W6P1 / W6Z1, r1m_6=W6P1 / W6Z1 - 1, r2_6=W6P2 / W6Z2, r2m_6=W6P2 / W6Z2 - 1,
        meas=_meas(vset, tstop, i0, i1, tstep) + ("\n" + extra_meas if extra_meas else ""),
    )
    txt = TMPL.format(**kw)
    p = os.path.join(CIR, name + ".cir")
    os.makedirs(CIR, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--vset", type=float, default=12.0)
    ap.add_argument("--ilim", type=float, default=1.0)
    ap.add_argument("--i0", type=float, default=1.0)
    ap.add_argument("--i1", type=float, default=None)
    ap.add_argument("--tstep", type=float, default=None)
    ap.add_argument("--tstop", type=float, default=0.25)
    ap.add_argument("--prebias", action="store_true")
    ap.add_argument("--maxstep", default="50n")
    a = ap.parse_args()
    print(build(a.name, a.vset, a.ilim, a.i0, a.i1, a.tstep, a.tstop, prebias=a.prebias, maxstep=a.maxstep))
