#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""review_v20.py — 原理图 v2.0（ECO-012）链路与器件应力核算（审查用，确定性输出）"""
import math, json

ETA_M1, ETA_BOOST, ETA_BUCK = 0.91, 0.92, 0.92
POUT = 25.0
VOUT_MAX, IOUT_MAX = 55.0, 1.0

def buck_pt(vout, vboost, iout, L=2.0e-3, f=50e3, Rds=0.077, Vf=0.5, DCR=0.145, Rsh=0.05):
    D = vout / vboost
    dI = (vboost - vout) * D / (L * f)
    ipk = iout + dI / 2
    return dict(vout=vout, iout=round(iout,3), D=round(D,4), ton_ns=round(D/f*1e9,1),
                dI_L=round(dI,3), iL_pk=round(ipk,3),
                Q_rms=round(iout*math.sqrt(D),3), D_rms=round(iout*math.sqrt(1-D),3),
                P_Q_cond=round(iout*iout*D*Rds + 0.5*vboost*ipk*80e-9*f,3),
                P_D=round(iout*(1-D)*Vf,3), P_L_dcr=round(iout*iout*DCR,3), P_Rsh=round(iout*iout*Rsh,3))

def boost_pt(vbus, vboost, pout, L=1.0e-3, f=50e3, Rds=0.077, Vf=0.5, DCR=0.13, eta=0.92):
    D = 1 - vbus / vboost
    iin = pout / (eta * vbus)
    dI = vbus * D / (L * f)
    ipk = iin + dI / 2
    iout = pout / vboost
    return dict(vboost=vboost, D=round(D,4), I_in_avg=round(iin,3), dI_L=round(dI,3), iL_pk=round(ipk,3),
                I_out=round(iout,3), Q_rms=round(iin*math.sqrt(D),3), D_rms=round(iin*math.sqrt(1-D),3),
                P_Q_cond=round(iin*iin*D*Rds + 0.5*vboost*ipk*80e-9*f,3),
                P_D=round(iout*Vf,3), P_L_dcr=round(iin*iin*DCR,3))

print("=== 1. 链路功率/效率/输入电流 ===")
for vin in (22.0, 24.0, 26.0):
    pm1 = POUT / (ETA_BOOST * ETA_BUCK)
    im1 = pm1 / 24.0
    pin = pm1 / ETA_M1
    iin = pin / vin
    print(f"Vin={vin:g}V: Pout=25W -> P_M1={pm1:.1f}W ({100*pm1/30:.0f}% of 30W), I_M1={im1:.2f}A (<1.25A), Pin={pin:.1f}W, Iin={iin:.2f}A (F1 2A 的 {100*iin/2:.0f}%)")

print("\n=== 2. Boost（L2=1.0mH, f=50kHz, Vbus=24V） ===")
for vboost in (65.0, 45.0, 30.0):
    b = boost_pt(24.0, vboost, 25.0)
    print(b)
print("\n=== 3. Buck（L3=2.0mH, f=50kHz） ===")
for vout, vboost, iout in ((55.0,65.0,25/55), (25.0,65.0,1.0), (12.0,65.0,1.0), (5.0,30.0,1.0), (0.5,30.0,1.0), (0.5,65.0,1.0)):
    print(buck_pt(vout, vboost, min(iout, 25/vout)))
print("\n=== 4. 采样/保护 ===")
r_vout = (100+5.1)/5.1; r_vbus=(100+10)/10; r_vb=(100+4.3)/4.3
lsb=3.3/4095
for name, ratio in (("VOUT",r_vout),("VBUS",r_vbus),("VBOOST",r_vb)):
    print(f"{name}: ratio={ratio:.4f}, 满量程={3.3*ratio:.2f}V, LSB={lsb*ratio*1000:.1f}mV, 55V→{55/ratio:.3f}V, 65V→{65/ratio:.3f}V, 24V→{24/ratio:.3f}V")
print(f"IOUT: 2.5V/A, 满量程={3.3/2.5:.3f}A, LSB={lsb/2.5*1000:.2f}mA, 1A→2.5V, 1.16A→2.9V")
print(f"OVP: OVP_REF=3.3*10/11.74={3.3*10/11.74:.3f}V -> Vout_trip={3.3*10/11.74*r_vout:.2f}V")
print(f"OCP: th=2.9V -> I_trip={2.9/2.5:.3f}A; th max 3.3V -> {3.3/2.5:.3f}A")
print(f"OCP vs 1A 纹波: Ipk@24V/1A={buck_pt(24,65,1)['iL_pk']:.3f}A -> 采样峰值电压={buck_pt(24,65,1)['iL_pk']*2.5:.2f}V (阈值2.9V 余量 {2.9-buck_pt(24,65,1)['iL_pk']*2.5:.2f}V)")
print("\n=== 5. 电阻电压应力（0603 典型额定工作电压 50V） ===")
for name, v, top, bot in (("R1 (Vout=55V)",55.0,100e3,5.1e3),("R3 (Vboost=65V)",65.0,100e3,4.3e3),("R2 (Vbus=24V)",24.0,100e3,10e3)):
    i=v/(top+bot); print(f"{name}: I={i*1e3:.3f}mA, V_top={i*top:.1f}V, P_top={i*i*top*1e3:.2f}mW, V_bot={i*bot:.2f}V")
print("\n=== 6. 泄放/采样功耗 ===")
print(f"R4 22k @65V: {65**2/22e3*1e3:.0f}mW (2512 1W)")
print(f"R5 10k @55V: {55**2/10e3*1e3:.0f}mW (2512 1W)")
print(f"Rsh @1A: {0.05*1e3:.0f}mW (2512 1W); 2A 故障: {0.05*4*1e3:.0f}mW")
print("\n=== 7. 辅助电源 PS1 2W 预算 ===")
i5=0.08; p5=5*i5; i12_5v=i5+0.010; p12=12*i12_5v+12*0.008
print(f"假设 5V_SEC 负载 {i5*1000:.0f}mA -> 78M05 耗散={(12-5)*i5:.2f}W; 12V_SEC 总功率≈{p12:.2f}W (PS1 2W 的 {100*p12/2:.0f}%)")
print("\n=== 8. 隔离带 ===")
print(f"M1 引脚列 x = 40.5±10.16 = 30.34 / 50.66mm（带 37.5–43.5 外，间距 20.32mm）")
print(f"PS1 引脚 x = 34.15/36.69(初级) 41.77/46.85(次级)；pin4=41.77mm 在 6mm 带内（5.08 间距<6mm 不可避免）")
