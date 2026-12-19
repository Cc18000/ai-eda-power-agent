#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""flyback_v41_poe40q.py — ECO-015：T1=Coilcraft POE40Q-24ED (C39327599) 单管反激核算
Lm=27.8uH±15% @250kHz, Lk<=0.14uH, Isat=3.7A typ, 1:1:0.5, 40W, 36-57V PoE 应用;
本设计 Vbus=20.4V (D<0.5 @22-26V), f=250kHz, Rcs=0.30Ω(2×0.15Ω串), RCD 4×4.7k/1W+22nF.
"""
import math
Lm=27.8e-6; n=1.0; f=250e3; Vbus=20.42; Vf=0.5; eta=0.88
Lm_min=Lm*0.85; Lk_max=0.14e-6; Isat=3.7; Rds=0.077; Rcs=0.30; Rcl=1.0/(4/4.7e3); Vf_sec=0.6
print(f'T1 POE40Q-24ED: Lm {Lm*1e6:.1f}uH ±15% (min {Lm_min*1e6:.1f}), Lk≤{Lk_max*1e6:.2f}uH, Isat {Isat}A, 1:1:0.5, DCR pri 35mΩ sec 69mΩ(每路)')
print(f'Vbus set = 2.495*(1+15.8k/2.2k) = {2.495*(1+15.8/2.2):.2f}V ; Boost D=1-Vbus/65 = {1-(2.495*(1+15.8/2.2))/65:.3f}')
for Pfinal in (16.0, 15.0):
    Pfly=Pfinal/0.92/0.92
    print(f'\n=== 最终连续 {Pfinal:.0f}W -> 反激输出 {Pfly:.1f}W (η0.88, 输入 {Pfly/eta:.1f}W) ===')
    for vin in (22.0,24.0,26.0):
      for Lmn,Lmuse in (('typ',Lm),('min',Lm_min)):
        D=(Vbus+Vf)/(vin+Vbus+Vf)
        Iin=Pfly/(eta*vin)
        dI=vin*D/(Lmuse*f)
        Ipk=Iin/D+dI/2; Imin=Ipk-dI
        Irms=math.sqrt(D*(Imin**2+Imin*Ipk+Ipk**2)/3)
        Is_pk=Ipk/n; Is_min=Imin/n
        Is_rms=math.sqrt((1-D)*(Is_pk**2+Is_pk*Is_min+Is_min**2)/3)
        Pq=Irms**2*Rds; Pcs=Irms**2*Rcs
        Pl=0.5*Lk_max*Ipk**2*f; Vr=math.sqrt(Pl*Rcl); Vds=vin+(Vbus+Vf)+Vr
        print(f'Vin{vin:.0f} {Lmn}: D={D:.3f} ΔI={dI:.2f}A Ipk={Ipk:.2f}A Imin={Imin:.2f}A ({100*Ipk/Isat:.0f}% Isat) Irms={Irms:.2f}A')
        print(f'          Is_pk={Is_pk:.2f}A Is_rms={Is_rms:.2f}A/总(并联每路{Is_rms/2:.2f}A) P_Q={Pq:.2f}W P_Rcs={Pcs:.2f}W')
        print(f'          Lk={Lk_max*1e6:.2f}uH: P_leak={Pl*1000:.0f}mW V_R={Vr:.1f}V Vds≈{Vds:.0f}V (IRF540N 100V)')
    vin=22.0; D=(Vbus+Vf)/(vin+Vbus+Vf)
    print(f'  限流: Rcs={Rcs}Ω -> Ipk_lim=1.0/{Rcs}={1/Rcs:.2f}A; 最坏 Ipk(min L)={((Pfly/(eta*vin))/D + vin*D/(Lm_min*f)/2):.2f}A')
print(f'\nRCD: Rcl={Rcl:.0f}Ω (4×4.7k 1W 2512); C=22nF/100V τ={Rcl*22e-9*1e6:.1f}us; P_leak~{0.5*Lk_max*(2.9**2)*f*1000:.0f}mW -> 每颗 {0.5*Lk_max*2.9**2*f/4*1000:.0f}mW')
print(f'副边反向电压(26V)=26+{Vbus:.1f}+Vf = {26+Vbus+0.5:.1f}V -> SS310 100V ×2 并联')
print(f'反馈: Ru=15.8k, Rl=2.2k -> {2.495*(1+15.8/2.2):.2f}V; I_LED=(Vbus-1.2-2.5)/4.7k={1000*(2.495*(1+15.8/2.2)-3.7)/4700:.2f}mA; 分压分流={1000*(2.495*(1+15.8/2.2))/18000:.2f}mA')
print(f'UC3843: RT=6.8k CT=1nF -> f={1.72/(6.8e3*1e-9)/1e3:.1f}kHz; Dmax input 22V={100*(Vbus+0.5)/(22+Vbus+0.5):.1f}% (<50% 无需斜率补偿)')
print('L2/L3/后级: Vbus 20.4V 落在 v3.0 仿真容差范围 19.2–21.5V 内; 增益调度用 VBUS_MEAS 自适应')
