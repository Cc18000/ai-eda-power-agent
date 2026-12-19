#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_fullchain.py - v4.0 downstream full chain (Boost 65V + Buck 0.5-55V) LTspice netlist generator.

Switching-level power stages (IRF540N VDMOS, SS310, L2 1mH, L3 2mH, caps) at 50 kHz.
Controllers: continuous-time equivalent of the frozen 10 kHz Type III discrete compensators
(loop_params.json zeros/poles/K, same gain scheduling K_eff), dff feed-forward, smooth CV/CC min-select.

Two start-up models:
  prebias=True  : steady-state shorthand - Vbus source + Vboost=65V/Vout=Vset pre-charged (steady, step, protection cases).
  seq=True      : firmware-like sequencing (app_logic.c APP_ST_BOOST_SOFT -> hand-off -> APP_ST_BUCK_SOFT -> RUN):
     (a) BOOST_SOFT: vbref starts at Vbus+1V, ramps 0.4 V/ms to 65V with soft gain k_eff = K_sched*18 (x65V-schedule);
         Buck disabled (buck_en=0, vref=0). At |Vboost-65|<0.3V for 10 ms -> soft gain off (k_eff = K_sched);
         Vboost >= 65-1.5V for another 10 ms -> BUCK_SOFT.
     (b) BUCK_SOFT: Vboost held at 65V; Buck vref ramps 0.5 V/ms from 0 to Vset; Ilim=min(Iset,0.8A,16W/Vref).
     RUN behaviour modelled: Buck overshoot guard (duty forced 0 when Vout > vref+300 mV, released
     when Vout < vref+100 mV, integrators frozen while suspended), software Vout OVP
     min(Vset+2V, 58V) sustained ~200us (2 consecutive 10 kHz ticks) and HW OVP 57.9V.
Fault latch BKIN: OCP I(Rsh)>1.16A, HW OVP Vout>57.9V, Vboost>72V (+ software OVP in seq/ovs mode).
The flyback stage is represented by an ideal Vbus source (default 21.2V) + C1 470uF (flyback verified separately).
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

TMPL = r"""* v4.0 downstream full chain (Boost -> Buck) - {name}  mode={mode}
* VSET={vset}V, Ilimit={ilim}A, Ibus={vbus}V, load {i0}A -> {i1}A at t={tstep}s, tstop={tstop}s
* switching-level power stages 50kHz + continuous-time equivalent of frozen Type III (10kHz discrete)
.include "{lib}"
.options plotwinsize=0
.options reltol={reltol} abstol=1e-8 vntol=1e-4 method=gear

.param VSET={vset} VBSET=65 ILIM={ilim} ILIM_SOFT={ilim_soft} I0={i0} I1={i1} TSTEP={tstep} RL0={RL0} RL1={RL1} VBUS={vbus}

* ---------------- bus (flyback verified separately: 21.2V nominal) ----------------
Vbus vbus 0 {{VBUS}}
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
* optional Vboost OVP injection (current pulse into vboost)
B_inj vboost 0 I={inj_expr}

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
Bload vout_j 0 I={load_expr}

* ---------------- fault latch (BKIN): HW OCP 1.16A, HW OVP Vout 57.9V, Vboost 72V, SW OVP ----------------
Bf 0 flt I=10m*0.5*(1+tanh((I(Rsh)-1.16)/0.005))+10m*0.5*(1+tanh((V(vout)-57.9)/0.02))+10m*0.5*(1+tanh((V(vboost)-72)/0.05)){sw_ovp_flt}
Cf flt 0 100p
Rf flt 0 1G

* ---------------- software Vout OVP: Vout > min(Vset+2V,58V) for ~200us (2 consecutive ticks) ----------------
B_swo 0 swo I=10u*0.5*(1+tanh((V(vout)-{swov_thr})/0.005))*(1-V(swo))-50u*0.5*(1+tanh(({swov_thr}-V(vout))/0.005))*V(swo)
Cswo swo 0 2n
Rswo swo 0 1G

* ---------------- Buck overshoot guard latch (E7-10): set Vout>vref+300mV, clear Vout<vref+100mV ----------------
B_ovs 0 ovs I={ovs_gain}*(0.5*(1+tanh((V(vout)-V(refb)-0.30)/0.01))*(1-V(ovs))-0.5*(1+tanh((V(refb)+0.10-V(vout))/0.01))*V(ovs))
Covs ovs 0 1n
Rovs ovs 0 1G

* ---------------- Boost OVP guard (firmware D4): set Vboost > vbbase+1.5V, release < vbbase+1.3V (0.2V hysteresis) ----------------
B_gd 0 gd I=20m*(0.5*(1+tanh((V(vboost)-{gd_hi})/0.01))*(1-V(gd))-0.5*(1+tanh(({gd_lo}-V(vboost))/0.01))*V(gd))
Cgd gd 0 1n
Rgd gd 0 1G

* ---------------- Boost controller (Type III equivalent, K_eff=K*(Vbus/21.5)*(65/Vref)^2, x18 soft) ----------------
{ref5_line}
{kf_line}
Be5 e5 0 V=(1-V(gd))*(V(ref5)-V(vboost))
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
* buck enable gate (seq mode: 0 before BUCK_SOFT)
{ben_line}
Bev ev 0 V=V(refb)-V(vout)
Bei ei 0 V=10*(ILIM_eff-I(Rsh))
Beb eb 0 V=0.5*(V(ev)+V(ei)-sqrt((V(ev)-V(ei))*(V(ev)-V(ei))+0.0004))*V(ben)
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
* duty = limit(dff + Ktot*Kfac*q6, 0, dmax)
Bd6 duty6 0 V=if(V(ovs)>0.5,0,limit(V(refb)/V(vboost)+{KT6}*(65/V(vboost))*V(q6),0,0.95))*V(ben)

* ---------------- PWM + gate drives ----------------
Bpwm5 pwm5 0 V=if((V(saw)<V(duty5))&(V(flt)<2.5)&(V(gd)<0.5),1,0)
Bpwm6 pwm6 0 V=if((V(saw)<V(duty6))&(V(flt)<2.5)&(V(ben)>0.5),1,0)
Bg5 g5d 0 V=12*V(pwm5)
Rg5 g5d g5b 10
Bg6 g6d sw_k V=12*V(pwm6)
Rg6 g6d g6b 10

.save V(vbus) V(vboost) V(vout) V(vout_f) V(sw_b) V(sw_k) V(g5b) V(g6b) V(duty5) V(duty6) V(ref5) V(refb) V(flt) V(opto_k) V(ovs) V(swo) V(ben) V(gd) I(L2) I(L3) I(Rsh) I(Vbus)
{ic_line}
.tran 0 {tstop} 0 {maxstep} uic
{meas}
.end
"""


def _meas(vset, tstop, i0, i1, tstep, win=0.010, seq=False, t_buck=None):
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
    m.append(".meas tran ovs_max MAX V(ovs) FROM 0 TO %.4g" % t1)
    m.append(".meas tran swo_max MAX V(swo) FROM 0 TO %.4g" % t1)
    m.append(".meas tran duty5_avg AVG V(duty5) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran duty6_avg AVG V(duty6) FROM %.4g TO %.4g" % (a, t1))
    m.append(".meas tran duty6_max MAX V(duty6) FROM 0 TO %.4g" % t1)
    m.append(".meas tran gd_max MAX V(gd) FROM 0 TO %.4g" % t1)
    m.append(".meas tran gd_end FIND V(gd) AT=%.6g" % (t1 * (1 - 1e-6)))
    m.append(".meas tran flt_end2 FIND V(flt) AT=%.6g" % (t1 * (1 - 1e-6)))
    m.append(".meas tran vout_end2 FIND V(vout) AT=%.6g" % (t1 * (1 - 1e-6)))
    # 90% / 99% rise time of vout
    m.append(".meas tran t_vout_90 WHEN V(vout)=%.5g RISE=1" % (0.9 * vset) if vset > 0.2 else ".meas tran t_vout_90 FIND time AT=0")
    m.append(".meas tran t_vout_99 WHEN V(vout)=%.5g RISE=1" % (0.99 * vset) if vset > 0.2 else ".meas tran t_vout_99 FIND time AT=0")
    if seq and t_buck is not None:
        # settle / overshoot window after the Buck soft-start ramp completes
        m.append(".meas tran vout_max_run MAX V(vout) FROM %.6g TO %.4g" % (t_buck, t1))
        m.append(".meas tran vboost_max_run MAX V(vboost) FROM %.6g TO %.4g" % (t_buck - 0.005, t1))
    # load-step window metrics (from tstep to tend and final)
    if abs(i1 - i0) > 1e-9:
        m.append(".meas tran vout_pre FIND V(vout) AT=%.6g" % (tstep - 1e-5))
        m.append(".meas tran step_vmax MAX V(vout) FROM %.6g TO %.4g" % (tstep, t1))
        m.append(".meas tran step_vmin MIN V(vout) FROM %.6g TO %.4g" % (tstep, t1))
        m.append(".meas tran step_v5ms AVG V(vout) FROM %.6g TO %.6g" % (tstep + 5e-3, tstep + 5.05e-3))
        m.append(".meas tran step_il3max MAX I(L3) FROM %.6g TO %.4g" % (tstep, t1))
        m.append(".meas tran step_il3min MIN I(L3) FROM %.6g TO %.4g" % (tstep, t1))
    return "\n".join(m)


def seq_times(vset, vbus=21.2, hand_dt=0.010, vbref=65.0):
    """firmware-like state timings (seconds)."""
    t_b = (vbref - (vbus + 1.0)) / 0.4e3         # BOOST_SOFT ramp end (0.4 V/ms from Vbus+1V)
    t_hand = t_b + hand_dt                        # |Vboost-65|<0.3V for 10 ms -> soft gain off
    t_buck = t_hand + 0.010                       # Vboost>=64.7V 10 ms more -> BUCK_SOFT
    t_buck_end = t_buck + vset / 0.5e3            # Buck vref 0.5 V/ms
    return t_b, t_hand, t_buck, t_buck_end


def build(name, vset=12.0, ilim=1.0, i0=1.0, i1=None, tstep=None, tstop=0.25, lib=None, extra_meas="", prebias=False,
          maxstep="50n", vbus=21.2, seq=False, ovs=True, sw_ovp=True, inj=None, rstep="50u", hand_dt=0.010, reltol="3e-3", vbref=65.0, cc_load=False,
          ilim_soft=0.8, buckseq=False, t0=0.002, guard=True):
    lib = lib or os.path.join(HERE, "models_v40.lib")
    if i1 is None:
        i1 = i0
    if tstep is None:
        tstep = tstop * 0.8
    ovs_gain = "20m" if ovs else "0"
    # software Vout OVP threshold: min(Vset+2V, 58V)
    swov_thr = min(vset + 2.0, 58.0)
    sw_ovp_flt = "+10m*0.5*(1+tanh((V(swo)-0.8)/0.05))" if sw_ovp else ""
    t_buck = None
    if seq:
        t_b, t_hand, t_buck, t_buck_end = seq_times(vset, vbus, hand_dt, vbref)
        ref5_line = "Vref5 ref5 0 PWL(0 %.4f %.5f %g)" % (vbus + 1.0, t_b, vbref)
        # soft gain x18 until hand-off (10 ms after the ramp reaches 65V), then scheduled K
        kf_line = "Bkf kf 0 V=1+17*0.5*(1-tanh((time-%.5f)/0.1m))" % t_hand
        refb_line = "Vrefb refb 0 PWL(0 0 %.5f 0 %.5f %.4f)" % (t_buck, t_buck_end, vset)
        ben_line = "Bben ben 0 V=0.5*(1+tanh((time-%.5f)/2u))" % t_buck
        ic_line = (".ic V(vbus)=%g V(vboost)=%g V(vout)=0 V(vout_f)=0 V(vout_j)=0 V(flt)=0 V(ovs)=0 V(swo)=0"
                   % (vbus, vbus))
        if tstop is None or tstop < t_buck_end + 0.04:
            tstop = t_buck_end + 0.06
        # ILIM during BUCK_SOFT: min(Iset, 0.8A, 16W/Vref_effective); model uses min(ilim, 0.8, 16/max(vref,0.5))
        ilim_expr = "min(%.4f,min(%.4f,16/max(V(refb),0.5)))" % (ilim, ilim_soft)
        mode = "seq(BOOST_SOFT->handoff->BUCK_SOFT, ovs=%s, sw_ovp=%s, ilim_soft=%.3g)" % (ovs, sw_ovp, ilim_soft)
    elif buckseq:
        # Boost pre-charged at vbref=65 V in steady state (boost loop at its operating point), Buck from 0 V:
        # BUCK_SOFT vref 0 -> vset at 0.5 V/ms starting at t0; Ilim=min(Iset, ilim_soft, 16W/Vref); guard/SW-OVP/HW-OVP active
        t_buck = t0
        t_buck_end = t0 + vset / 0.5e3
        ref5_line = "Vref5 ref5 0 %g" % vbref
        refb_line = "Vrefb refb 0 PWL(0 0 %.6g 0 %.6g %.4f)" % (t_buck, t_buck_end, vset)
        ben_line = "Vben ben 0 1"
        ic_line = (".ic V(vbus)=%g V(vboost)=%g V(vout)=0 V(vout_f)=0 V(vout_j)=0 V(flt)=0 V(ovs)=0 V(swo)=0 V(gd)=0"
                   % (vbus, vbref))
        if tstop is None or tstop < t_buck_end + 0.04:
            tstop = t_buck_end + 0.06
        ilim_expr = "min(%.4f,min(%.4f,16/max(V(refb),0.5)))" % (ilim, ilim_soft)
        mode = "buckseq(Boost prebias %gV -> BUCK_SOFT 0.5V/ms, ovs=%s, ilim_soft=%.3g)" % (vbref, ovs, ilim_soft)
    else:
        ilim_expr = "%.4f" % ilim
        ben_line = "Vben ben 0 1"
        mode = "prebias/steady (ovs=%s, sw_ovp=%s)" % (ovs, sw_ovp)
        if prebias:
            ref5_line = "Vref5 ref5 0 %g" % vbref
            refb_line = "Vrefb refb 0 %g" % vset
            ic_line = ".ic V(vbus)=%g V(vboost)=65 V(vout)=%g V(vout_f)=%g V(vout_j)=%g V(flt)=0 V(ovs)=0 V(swo)=0" % (vbus, vset, vset, vset)
        else:
            tbs5 = (65.0 - (vbus + 1.0)) / 0.4e3
            tbs6 = vset / 0.5e3
            ref5_line = "Vref5 ref5 0 PWL(0 %.4f %g 65)" % (vbus + 1.0, tbs5)
            refb_line = "Vrefb refb 0 PWL(0 0 %g %g)" % (tbs6, vset)
            ic_line = ".ic V(vbus)=%g V(vboost)=%g V(vout)=0 V(vout_f)=0 V(vout_j)=0 V(flt)=0 V(ovs)=0 V(swo)=0" % (vbus, vbus)
    if inj is not None:
        amp, t0, dur = inj
        inj_expr = "%.4f*0.5*(1+tanh((time-%.5f)/20u))*(1-0.5*(1+tanh((time-%.5f)/20u)))" % (amp, t0, t0 + dur)
    else:
        inj_expr = "0"
    R0 = (vset / i0) if i0 > 1e-6 else 1e6
    R1 = (vset / i1) if i1 > 1e-6 else 1e6
    if cc_load:
        # electronic-load style constant current (enabled above ~0.5V), optional step i0->i1 at tstep
        load_expr = "(%.4f+(%.4f)*0.5*(1+tanh((time-TSTEP)/%.4g)))*0.5*(1+tanh((V(vout_j)-0.5)/0.25))" % (i0, i1 - i0, 400e-6)
    else:
        load_expr = "V(vout_j)/(RL0+(RL1-RL0)*0.5*(1+tanh((time-TSTEP)/%s)))" % rstep
    kw = dict(
        name=name, mode=mode, RL0=R0, RL1=R1, ref5_line=ref5_line, refb_line=refb_line, ic_line=ic_line, maxstep=maxstep,
        vset=vset, ilim=ilim, i0=i0, i1=i1, tstep=tstep, tstop=tstop, vbus=vbus, ben_line=ben_line, ovs_gain=ovs_gain, load_expr=load_expr,
        sw_ovp_flt=sw_ovp_flt, swov_thr=swov_thr, inj_expr=inj_expr, rstep=rstep, reltol=reltol, kf_line=kf_line if seq else "Vkf kf 0 1",
        lib=lib.replace("\\", "/"),
        KT5=KT5, KT6=KT6,
        wp1_5=W5P1, wp2_5=W5P2, r1_5=W5P1 / W5Z1, r1m_5=W5P1 / W5Z1 - 1, r2_5=W5P2 / W5Z2, r2m_5=W5P2 / W5Z2 - 1,
        wp1_6=W6P1, wp2_6=W6P2, r1_6=W6P1 / W6Z1, r1m_6=W6P1 / W6Z1 - 1, r2_6=W6P2 / W6Z2, r2m_6=W6P2 / W6Z2 - 1,
        meas=_meas(vset, tstop, i0, i1, tstep, seq=seq, t_buck=t_buck) + ("\n" + extra_meas if extra_meas else ""),
        gd_hi=(vbref + 1.5) if guard else 999.0, gd_lo=(vbref + 1.3) if guard else 999.0, ilim_soft=ilim_soft,
    )
    txt = TMPL.format(**kw)
    txt = txt.replace("ILIM_eff", ilim_expr)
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
    ap.add_argument("--seq", action="store_true")
    ap.add_argument("--no-ovs", action="store_true")
    ap.add_argument("--vbus", type=float, default=21.2)
    ap.add_argument("--maxstep", default="50n")
    a = ap.parse_args()
    print(build(a.name, a.vset, a.ilim, a.i0, a.i1, a.tstep, a.tstop, prebias=a.prebias, maxstep=a.maxstep, vbus=a.vbus,
                seq=a.seq, ovs=not a.no_ovs))
