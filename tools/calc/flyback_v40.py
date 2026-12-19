#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""flyback_v40.py — 方案A（ECO-014）单管反激隔离级设计点与器件应力（确定性输出）"""
import math

Lm = 7.5e-6          # PER1405 primary inductance (typ)
n = 1.76             # series secondary: 0.88 + 0.88
f = 250e3            # target 253 kHz (RT 6.8k, CT 1nF)
Vout = 24.0          # Vbus regulated by TL431/opto -> UC3843
Pfly = 20.0          # PER1405 rating
eta_fly = 0.88
eta_post = 0.92 * 0.92
Rs = 0.15            # current sense
Rds = 0.077
Vf_sec = 0.75        # SS310 parallel (~0.4A each)
print('=== 1. 输出包络 ===')
print(f'PER1405 20W × 后级 η {eta_post:.3f} -> 连续输出 {Pfly*eta_post:.1f}W（取 16W 连续 / 17W 短时；I_limit=min(1A,16W/Vout)）')
for vo in (0.5, 5, 12, 24, 36, 48, 55):
    print(f'  Vout {vo:4.1f}V: I_limit {min(1.0, 16.0/vo):.3f}A, P {min(vo,16):.1f}W')
print('\n=== 2. 反激工作点（20W/η0.88） ===')
for vin in (22.0, 24.0, 26.0):
    D = Vout / (Vout + vin * n)
    Iin = Pfly / (eta_fly * vin)
    dI = vin * D / (Lm * f)
    Ipk = Iin / D + dI / 2
    Imin = Ipk - dI
    Irms_pri = math.sqrt(D * (Imin**2 + Imin * Ipk + Ipk**2) / 3)
    Ipk_sec = Ipk / n
    Imin_sec = Imin / n
    Isec_avg = (Ipk_sec + Imin_sec) / 2 * (1 - D)
    Irms_sec = math.sqrt((1 - D) * (Ipk_sec**2 + Ipk_sec * Imin_sec + Imin_sec**2) / 3)
    Pq = Irms_pri**2 * Rds
    Pcs = Irms_pri**2 * Rs
    Pd = Isec_avg * Vf_sec
    print(f'Vin {vin:.0f}V: D={D:.3f} ton={D/f*1e6:.2f}us Iin={Iin:.2f}A dIpp={dI:.2f}A Ipk={Ipk:.2f}A Imin={Imin:.2f}A')
    print(f'         Ipri_rms={Irms_pri:.2f}A P_Q={Pq:.2f}W P_Rcs={Pcs:.2f}W | Isec_pk={Ipk_sec:.2f}A Isec_avg={Isec_avg:.2f}A Isec_rms={Irms_sec:.2f}A P_D={Pd:.2f}W')
print('\n=== 3. 电流保护 / 驱动 / 频率 ===')
print(f'CS: Vth=1.0V, Rs={Rs}Ω -> Ipk_limit={1.0/Rs:.2f}A (峰值设计 ~5.0A, 余量 {100*(1.0/Rs/5.0-1):.0f}%)')
print(f'OCP 最小导通时间(blanking) ~100ns: 理论 min Ipk = Vin*100ns/Lm = {24*100e-9/Lm:.2f}A')
print(f'f = 1.72/(RT*CT): RT 6.8k, CT 1nF -> {1.72/(6.8e3*1e-9):.1f}kHz; Dmax(UC3843)=96% -> soft-start 由 COMP 限制')
print(f'Gate: Qg(IRF540N)~70nC, f=250k -> Ig_avg={70e-9*f*1e6:.1f}uA, P_gate={70e-9*12*f*1000:.0f}mW; UC3843 OUT 1A 推挽可直接驱动(串 10Ω)')
print('\n=== 4. RCD 钳位（漏感 Lk 敏感） ===')
Rcl = 1.0 / (4 / 4.7e3)  # 4x 4.7k 1W parallel
Ccl = 22e-9
for Lk_uH in (0.3, 0.5, 1.0, 1.5):
    Lk = Lk_uH * 1e-6
    Pl = 0.5 * Lk * (5.0**2) * f
    Vr = math.sqrt(Pl * Rcl)
    print(f'Lk {Lk_uH:.1f}uH: P_leak={Pl:.2f}W -> V_R={Vr:.1f}V, Vds~{24+Vr:.0f}V (+spike), 每颗4.7k耗散={Pl/4:.2f}W/1W')
print(f'R_cl = 4×4.7kΩ/1W 2512 并联 = {Rcl:.0f}Ω (4W); C_cl=22nF/100V; τ={Rcl*Ccl*1e6:.1f}us={Rcl*Ccl*f:.1f}周期')
print(f'! 规格书标 Lk=25uH 时 P_leak={0.5*25e-6*25*f:.0f}W -> 不可行；必须实测/原厂书面确认（R-18）')
print('\n=== 5. 反馈（TL431+PC817） ===')
Ru, Rl, Vref = 19.1e3, 2.2e3, 2.495
Vbus_set = Vref * (1 + Ru / Rl)
Rled = 4.7e3
If = (Vbus_set - 1.2 - 2.5) / Rled
print(f'Vbus_set = {Vref}*(1+{Ru/1e3:.1f}/{Rl/1e3:.1f}) = {Vbus_set:.2f}V; R_LED={Rled/1e3:.1f}k -> I_LED={If*1e3:.2f}mA')
print(f'TL431 分压电流 {(Vbus_set/(Ru+Rl))*1e3:.2f}mA; 总阴极电流 {(If+Vbus_set/(Ru+Rl))*1e3:.2f}mA (>1mA 最小维持)')
print('CTR 200–400% -> Ic 8.7–17mA 拉低 COMP；C_COMP 10nF(COMP-PGND)、C_TL 10nF(K-REF)')
print('\n=== 6. 次级整流/电容/纹波 ===')
print(f'副边二极管反向电压 = Vbus + Vin*n = 24 + 24*1.76 = {24+24*n:.1f}V -> SS310 (100V/3A) ×2 并联，余量 {100-(24+24*n):.0f}V')
print(f'Vbus 纹波 ΔV ≈ Iout*D/(C*f) = {20/24*0.362/(470e-6*f)*1e3:.1f}mV (C1 470µF/35V, ESR 主导 <30mV)')
print(f'L1 220µH 后级 LC: fc = 1/(2π√(LC)) = {1/(2*math.pi*math.sqrt(220e-6*470e-6)):.0f}Hz，对 250kHz 衰减 >50dB')
print('\n=== 7. 输入/辅助 ===')
for vin in (22, 24, 26):
    print(f'Vin {vin}V: Pin_fly={Pfly/eta_fly:.1f}W -> Iin={Pfly/eta_fly/vin:.2f}A (F1 2A 的 {100*Pfly/eta_fly/vin/2:.0f}%)')
print('U9 78M12: 24V->12V, 负载 UC3843 ~40mA + Q1 栅极 17.5mA -> 耗散 ≈0.69W (TO-252 需铺铜)')
