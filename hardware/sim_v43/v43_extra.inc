* v4.2 WHOLE-CIRCUIT LTspice simulation - _demo_tmp
* generated from hardware/eda/main_power_v42/Netlist_main_power.net (counts {'components': 129, 'nets': 65, 'pins': 325, 'nc': 33}) — netlist-driven, not hand-redrawn
* VIN=24.0V VSET=12.0V ISET=1.0A ILOAD=0.98A mode=cold tstop=0.3s
.options plotwinsize=0
.options reltol=5e-3 abstol=1e-9 vntol=1e-4 method=gear trtol=15
* ---------------- testbench (J1 input source, J2 electronic load, isolation reference) ----------------
B_LOAD VOUT_TERM SGND I=V(VOUT_TERM)/(12.2449+(0)*1)
* SGND (secondary GND) tied to SPICE ground 0 by 0V source (same common-ground convention as ECO-015/016/017; isolation parasitics NOT modelled)
V_SGND SGND 0 0
* ---------------- components emitted from the v4.2 netlist ----------------
* T1 Coilcraft POE40Q-24ED: Lm=27.8uH, Lk=0.14uH, 1:1, DCR pri 35m / sec 34.5m (sim overrides: Lm=27.8u Lk=0.14u pri 35m / sec 34.5m)
.param Lm=27.8u Lk=0.14u
.param Lw={Lm+Lk}
.param Kc={Lm/(Lm+Lk)}
* T1 secondary: dot pins 9/10 -> SEC_A, return pins 6/7 -> GND (secondary SGND)
K_T1 L_T1P L_T1S {Kc}
* ---------------- unconnected/non-power parts: J3/J4/J5 headers, K1/K2 keys (open), U1 HMI pins ----------------
* (J1=pins VIN/PGND, J2=pins VOUT_TERM/SGND are exercised by V_J1 / B_LOAD above)
* ================= U1 STM32F103C8T6 (Blue Pill) — firmware-equivalent behavioural controller =================
* VSET=12.0V ISET=1.0A ILIM_CAP=1.0A SW_OVP=on VBSET=65.0V legacy_start=0
* 3V3 LDO from 5V_MCU (Blue Pill onboard regulator), MCU core load 30mA
R_U1_LDO X5V_MCU X3V3 0.5
C_U1_LDO X3V3 SGND 10u Rser=0.01
B_U1_LDO X3V3 SGND V=min(3.3,max(0,V(X5V_MCU,SGND)-0.25))
B_U1_CORE X5V_MCU SGND I=30m*0.5*(1+tanh((V(X5V_MCU,SGND)-2.5)/0.3))
B_m_alive m_alive SGND V=0.5*(1+tanh((V(X5V_MCU,SGND)-4.0)/0.1))
* ADC sense chain scaling: R1/R6 100k/5.1k -> 20.6078; R2/R7 100k/10k -> 11; R3/R8 100k/4.3k -> 24.2558; INA240 2.5V/A -> 0.4A/V
* ADC scaling + 2-stage RC anti-alias (tau=30us each, ~5.3kHz) so sampling at 10kHz sees averaged values, not 50k/253k ripple
B_m_vout_f m_vout_f SGND V=20.607843*min(3.3,max(0,V(VOUT_ADC,SGND)))
R_m_vout_1 m_vout_f m_vout_1 300
C_m_vout_1 m_vout_1 SGND 100n
R_m_vout_2 m_vout_1 m_vout 300
C_m_vout_2 m_vout SGND 100n
B_m_iout_f m_iout_f SGND V=0.4*min(3.3,max(0,V(IOUT_ADC,SGND)))
R_m_iout_1 m_iout_f m_iout_1 300
C_m_iout_1 m_iout_1 SGND 100n
R_m_iout_2 m_iout_1 m_iout 300
C_m_iout_2 m_iout SGND 100n
B_m_vbus_f m_vbus_f SGND V=11.0*min(3.3,max(0,V(VBUS_ADC,SGND)))
R_m_vbus_1 m_vbus_f m_vbus_1 300
C_m_vbus_1 m_vbus_1 SGND 100n
R_m_vbus_2 m_vbus_1 m_vbus 300
C_m_vbus_2 m_vbus SGND 100n
B_m_vboost_f m_vboost_f SGND V=24.255814*min(3.3,max(0,V(VBOOST_ADC,SGND)))
R_m_vboost_1 m_vboost_f m_vboost_1 300
C_m_vboost_1 m_vboost_1 SGND 100n
R_m_vboost_2 m_vboost_1 m_vboost 300
C_m_vboost_2 m_vboost SGND 100n
* BOOT: wait Vbus in 18..25.5V for 20ms (flyback-direct startup, no inverter precharge), then BOOST_SOFT
B_m_vbwin m_vbwin SGND V=0.5*(1+tanh((V(m_vbus)-18)/0.1))*0.5*(1-tanh((V(m_vbus)-25.5)/0.1))*V(m_alive)
B_m_tboot 0 m_tboot I=1u*V(m_vbwin) - 1u*V(m_tboot)*(1-V(m_vbwin)) - 100u*max(0,V(m_tboot)-2.5)
C_m_tboot m_tboot SGND 1n
R_m_tboot m_tboot SGND 1G
B_m_bst m_bst SGND V=0.5*(1+tanh((V(m_tboot)-2)/0.1))
* BOOST_SOFT: vbref starts at Vbus+1V, ramps 0.4V/ms to VBSET; soft gain x18 until hand-off
* soft-landing reference: 0.4 V/ms up to 63.5V, then 0.05 V/ms for the last 1.5V (limits no-load inductor energy at handoff)
B_m_vbr 0 m_vbr I=(0.4u-0.35u*0.5*(1+tanh((V(m_vbr)-41.3)/0.05)))*0.5*(1+tanh((V(m_bst)-0.5)/0.05)) - 100u*max(0,V(m_vbr)-43.0)
C_m_vbr m_vbr SGND 1n
R_m_vbr m_vbr SGND 1T
B_m_vbref m_vbref SGND V=min(65, 22.2+V(m_vbr))
B_m_hcond m_hcond SGND V=V(m_bst)*0.5*(1+tanh((V(m_vbref)-65+0.05)/0.02))*0.5*(1+tanh((0.3-abs(V(m_vboost)-65))/0.02))
B_m_ht 0 m_ht I=1u*V(m_hcond) - 1u*V(m_ht)*(1-V(m_hcond)) - 100u*max(0,V(m_ht)-10.5)
C_m_ht m_ht SGND 1n
R_m_ht m_ht SGND 1G
B_m_hoff 0 m_hoff I=0.5m*0.5*(1+tanh((V(m_ht)-10.0)/0.05))*(1-V(m_hoff))
C_m_hoff m_hoff SGND 1n
R_m_hoff m_hoff SGND 1T
B_m_bcond m_bcond SGND V=V(m_hoff)*0.5*(1+tanh((V(m_vboost)-(65-1.5))/0.05))
B_m_bt 0 m_bt I=1u*V(m_bcond) - 1u*V(m_bt)*(1-V(m_bcond)) - 100u*max(0,V(m_bt)-10.5)
C_m_bt m_bt SGND 1n
R_m_bt m_bt SGND 1G
B_m_ben 0 m_ben I=0.5m*0.5*(1+tanh((V(m_bt)-10.0)/0.05))*(1-V(m_ben))
C_m_ben m_ben SGND 1n
R_m_ben m_ben SGND 1T
* ECO-021: BUCK_SOFT ramp 0.25 V/ms (was 0.5 V/ms) - halves start-up overshoot at no/light load (PR-11 <=0.2V, avoids OVS/burst limit cycle)
B_m_vr 0 m_vr I=0.25u*V(m_ben) - 100u*max(0,V(m_vr)-12.2)
C_m_vr m_vr SGND 1n
R_m_vr m_vr SGND 1G
B_m_vref m_vref SGND V=min(12, V(m_vr))
* E7-03 F2/PTC drop compensation: vref_comp = vref + min(Iout*0.10ohm, 150mV)
B_m_vrefc m_vrefc SGND V=V(m_vref)+min(0.10*max(0,V(m_iout)),0.15)
* Hardware BKIN (active low, TIM1 break) -> FAULT latch; software Vout OVP; Vboost 72V latch
B_m_bkinlow m_bkinlow SGND V=0.5*(1-tanh((V(BKIN,SGND)-1.5)/0.1))*V(m_alive)
B_m_swo_cond m_swo_cond SGND V=1*V(m_alive)*0.5*(1+tanh((V(m_vout)-14)/0.02))
* ECO-021: Vout OVP 1-tick debounce (firmware APP_VOUT_OVP_COUNT=1): ~0.02ms model state + ADC filter -> <=0.2ms response
B_m_swo 0 m_swo I=20u*V(m_swo_cond)*(1-V(m_swo)/2) - 200u*V(m_swo)*(1-V(m_swo_cond))
C_m_swo m_swo SGND 1n
R_m_swo m_swo SGND 1G
B_m_swo_trig m_swo_trig SGND V=0.5*(1+tanh((V(m_swo)-0.30)/0.02))
B_m_vbo72 m_vbo72 SGND V=0.5*(1+tanh((V(m_vboost)-72)/0.05))*V(m_alive)
B_m_flt 0 m_flt I=0.5m*max(0,min(1,V(m_bkinlow,SGND)+V(m_swo_trig,SGND)+V(m_vbo72,SGND)-0.5))*(1-V(m_flt,SGND))
C_m_flt m_flt SGND 1n
R_m_flt m_flt SGND 1T
* Boost OVP guard (D4): set Vboost>66.5V, release <66.3V
B_m_gd 0 m_gd I=0.5m*V(m_alive)*(0.5*(1+tanh((V(m_vboost)-66.5)/0.005))*(1-V(m_gd)) - 0.5*(1+tanh((66.3-V(m_vboost))/0.005))*V(m_gd))
C_m_gd m_gd SGND 1n
R_m_gd m_gd SGND 1T
* Buck overshoot guard (E7-10): set Vout>vref_comp+0.30V, release Vout<vref_comp+0.10V
* OVS latch: sharp thresholds (0.005V) so state holds in 0.10-0.30V deadband (old 0.03 slopes leaked to analog equilibrium ~0.6)
B_m_ovs 0 m_ovs I=1*0.5m*V(m_alive)*V(m_ben)*(0.5*(1+tanh((V(m_vout)-V(m_vrefc)-0.30)/0.005))*(1-V(m_ovs)) - 0.5*(1+tanh((V(m_vrefc)+0.02-V(m_vout))/0.005))*V(m_ovs))
C_m_ovs m_ovs SGND 1n
R_m_ovs m_ovs SGND 1T
* ---- Loop constants (firmware app_ctrl_params.h): Buck K=5.28114 fz=100.7004/149.9491 fp=25000/80000 Hz ; Boost K=1.27852 fz=51.7273/206.4620 fp=7913/22077 Hz ----
* 连续时间等效 Type III（与固件 Q31 双线性离散系数一致：K_eff*(1+s/wz1)(1+s/wz2)/(s(1+s/wp1)(1+s/wp2))），含增益调度/前馈/条件抗饱和/守卫/burst
* ---- BOOST: feedforward + Type III (x18 soft) + OVP guard + light-load DCM burst ----
B_m_kb5 m_kb5 SGND V=1.2785214*max(V(m_vbus),10)/21.5
B_m_ks2 m_ks2 SGND V=(65/max(V(m_vbref),30))*(65/max(V(m_vbref),30))
B_m_ke5 m_ke5 SGND V=V(m_kb5)*(1+17*(1-V(m_hoff)))*(1+(V(m_ks2)-1)*V(m_hoff))
B_m_e5 m_e5 SGND V=V(m_vbref)-V(m_vboost)
B_m_u5 m_u5 SGND V=V(m_ke5)*V(m_e5)
B_llx_5a 0 m_x5a I=1e-9*49718.27*(V(m_u5)-V(m_x5a))
C_llx_5a m_x5a SGND 1n
R_llx_5a m_x5a SGND 1T
B_lly_5a m_y5a SGND V=V(m_u5)+151.9736*(V(m_u5)-V(m_x5a))
B_llx_5b 0 m_x5b I=1e-9*138713.7*(V(m_y5a)-V(m_x5b))
C_llx_5b m_x5b SGND 1n
R_llx_5b m_x5b SGND 1T
B_lly_5b m_y5b SGND V=V(m_y5a)+105.9299*(V(m_y5a)-V(m_x5b))
B_m_dff5 m_dff5 SGND V=min(0.85,max(0,if(V(m_vbref)>V(m_vbus),1-V(m_vbus)/max(V(m_vbref),1),0)))
* ECO-020: after hand-off the feedforward is DCM-aware: min(CCM dff, sqrt(p_inst/kp)) with p_inst incl. Buck loss
B_m_dff5e m_dff5e SGND V=(1-V(m_hoff))*V(m_dff5)+V(m_hoff)*min(V(m_dff5),sqrt(max(V(m_p5i),0.02)/max(V(m_kp5),0.01)))
B_m_raw5 m_raw5 SGND V=V(m_dff5e)+V(m_y5i)
B_m_g5a m_g5a SGND V=0.5*(1+tanh((V(m_gd)-0.5)/0.05))
B_m_sat5h m_sat5h SGND V=0.5*(1+tanh((V(m_raw5)-0.88)/0.004))*0.5*(1+tanh(V(m_e5)/0.04))
B_m_sat5l m_sat5l SGND V=0.5*(1+tanh((0.002-V(m_raw5))/0.004))*0.5*(1+tanh(-V(m_e5)/0.04))
* ECO-020: load-power estimate includes Buck conduction loss (D6 Vf 0.5V + 0.55 ohm) so 0.5V/1A does not sit in Boost burst
B_m_p5i m_p5i SGND V=V(m_vboost)*V(m_vboost)/22000+V(m_vout)*V(m_iout)+max(V(m_iout),0)*(0.5+0.55*max(V(m_iout),0))+V(m_vout)*0.06*V(m_ben)*(1-V(m_run))
B_m_p5e 0 m_p5e I=5e-7*(V(m_p5i)-V(m_p5e))
C_m_p5e m_p5e SGND 1n
R_m_p5e m_p5e SGND 1T
B_m_bset5 m_bset5 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((1.0-V(m_p5e))/0.02))
B_m_bclr5 m_bclr5 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((V(m_p5e)-1.5)/0.02))
B_m_b5 0 m_b5 I=1e-9*(1000*(V(m_bset5)*(1-V(m_b5))-V(m_bclr5)*V(m_b5))-1000*V(m_b5)*(1-V(m_run)))
C_m_b5 m_b5 SGND 1n
R_m_b5 m_b5 SGND 1T
B_m_sup5 m_sup5 SGND V=0.5*(1+tanh((V(m_vboost)-65.3)/0.01))
B_m_slo5 m_slo5 SGND V=0.5*(1+tanh((64.7-V(m_vboost))/0.01))
B_m_s5 0 m_s5 I=1e-9*1000*(V(m_b5)*(V(m_sup5)*(1-V(m_s5))-V(m_slo5)*V(m_s5))+(1-V(m_b5))*(1-V(m_s5)))
C_m_s5 m_s5 SGND 1n
R_m_s5 m_s5 SGND 1T
B_m_s5a m_s5a SGND V=0.5*(1+tanh((V(m_s5)-0.5)/0.05))
B_m_vv5 m_vv5 SGND V=max(V(m_vbref),30)
B_m_vb5 m_vb5 SGND V=max(V(m_vbus),1)
B_m_kp5 m_kp5 SGND V=0.01*V(m_vv5)/max(V(m_vv5)-V(m_vb5),0.5)*V(m_vb5)*V(m_vb5)
B_m_pt5 m_pt5 SGND V=min(2.0,max(0.35,2*V(m_p5e)))
B_m_dp5 m_dp5 SGND V=min(V(m_dff5e),sqrt(V(m_pt5)/max(V(m_kp5),0.01)))
B_m_b5a m_b5a SGND V=0.5*(1+tanh((V(m_b5)-0.5)/0.05))
* ECO-020: hold Boost loop state at 0 (CCM feedforward) during hand-off -> BUCK_SOFT window; avoids DCM wind-up sag at full-power startup
B_m_y5i 0 m_y5i I=1e-9*(V(m_y5b)*(1-V(m_sat5h))*(1-V(m_sat5l))*(1-V(m_g5a))*(1-V(m_b5a))-3000*(V(m_g5a)+V(m_b5a))*V(m_y5i)-600*V(m_hoff)*(1-V(m_ben))*V(m_y5i))
C_m_y5i m_y5i SGND 1n
R_m_y5i m_y5i SGND 1T
B_m_d5c m_d5c SGND V=(1-V(m_b5))*limit(V(m_raw5),0,0.88)+V(m_b5)*(1-V(m_s5a))*V(m_dp5)
B_m_duty5 m_duty5 SGND V=V(m_d5c)*(1-V(m_g5a))*0.5*(1+tanh((V(m_bst)-0.5)/0.05))
* ---- BUCK: smooth CV/CC + Type III + E7-03 vref_comp + E7-10 overshoot guard + light-load burst ----
B_m_ilim m_ilim SGND V=min(1, min(1, 14/max(V(m_vref),0.5)))
B_m_ovs_a m_ovs_a SGND V=0.5*(1+tanh((V(m_ovs)-0.5)/0.05))
B_m_ev m_ev SGND V=V(m_vrefc)-V(m_vout)
B_m_ei m_ei SGND V=V(m_ilim)-V(m_iout)
B_m_ccset m_ccset SGND V=V(m_alive)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*0.5*(1+tanh((-V(m_ei)-max(0.002,0.015*V(m_ilim)))/0.001))
* model fix (align firmware CC exit semantics): exit CC only when e_i>=0 AND Vout has recovered to Vref-50mV; avoids CV/CC chatter on resistive/mid-R loads
B_m_ccclr m_ccclr SGND V=V(m_alive)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*0.5*(1+tanh((V(m_ei)-max(0.00133,0.010*V(m_ilim)))/0.001))*0.5*(1+tanh((V(m_vout)-V(m_vref)+0.05)/0.01))
B_m_cc 0 m_cc I=1e-9*800*(V(m_ccset)*(1-V(m_cc))-V(m_ccclr)*V(m_cc))
C_m_cc m_cc SGND 1n
R_m_cc m_cc SGND 1T
B_m_cc_a m_cc_a SGND V=0.5*(1+tanh((V(m_cc)-0.5)/0.05))
B_m_eb m_eb SGND V=V(m_ev)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*0.5*(1+tanh((V(m_alive)-0.5)/0.1))*(1-V(m_ovs_a))*(1-V(m_cc_a))
B_m_ke6 m_ke6 SGND V=343.27415/max(V(m_vboost),1)
B_m_u6 m_u6 SGND V=V(m_ke6)*V(m_eb)
B_llx_6a 0 m_x6a I=1e-9*157079.6*(V(m_u6)-V(m_x6a))
C_llx_6a m_x6a SGND 1n
R_llx_6a m_x6a SGND 1T
B_lly_6a m_y6a SGND V=V(m_u6)+247.2612*(V(m_u6)-V(m_x6a))
B_llx_6b 0 m_x6b I=1e-9*502654.8*(V(m_y6a)-V(m_x6b))
C_llx_6b m_x6b SGND 1n
R_llx_6b m_x6b SGND 1T
B_lly_6b m_y6b SGND V=V(m_y6a)+532.5145*(V(m_y6a)-V(m_x6b))
* ECO-021: OVS suspend resets whole Type-III state (x6a/x6b + y6i), matching firmware ps_biquad_reset()
B_m_rst6a 0 m_x6a I=-1e-9*30000*V(m_ovs_a)*V(m_x6a)
B_m_rst6b 0 m_x6b I=-1e-9*30000*V(m_ovs_a)*V(m_x6b)
B_m_dff6 m_dff6 SGND V=min(0.85,max(0,V(m_vrefc)/max(V(m_vboost),1)))
* ECO-021: DCM-aware Buck feedforward d_ff_loop = min(d_ff_CCM, sqrt(200*I_eff*Vout/(Vboost-Vout)^2)); I_eff = i_load_est + 0.06A cap ramp in BUCK_SOFT
B_m_ieff6 m_ieff6 SGND V=max(V(m_i6e),0)+if(V(m_vref)<11.998,0.06,0)*V(m_ben)*(1-V(m_run))
B_m_dff6l m_dff6l SGND V=min(V(m_dff6),sqrt(max(0,200*V(m_ieff6)*V(m_vout)/(max(V(m_vboost)-V(m_vout),2)*max(V(m_vboost)-V(m_vout),2)))))
B_m_raw6 m_raw6 SGND V=V(m_dff6l)+V(m_y6i)
B_m_sat6h m_sat6h SGND V=0.5*(1+tanh((V(m_raw6)-0.95)/0.004))*0.5*(1+tanh(V(m_eb)/0.04))
B_m_sat6l m_sat6l SGND V=0.5*(1+tanh((0.002-V(m_raw6))/0.004))*0.5*(1+tanh(-V(m_eb)/0.04))
B_m_i6e 0 m_i6e I=2e-7*(V(m_iout)-V(m_i6e))
C_m_i6e m_i6e SGND 1n
R_m_i6e m_i6e SGND 1T
B_m_bset6 m_bset6 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((0.04-V(m_i6e))/0.003))
B_m_bclr6 m_bclr6 SGND V=V(m_alive)*V(m_run)*0.5*(1+tanh((V(m_i6e)-0.06)/0.003))
B_m_b6 0 m_b6 I=1e-9*(800*(V(m_bset6)*(1-V(m_b6))-V(m_bclr6)*V(m_b6))-800*V(m_b6)*(1-V(m_run)))
C_m_b6 m_b6 SGND 1n
R_m_b6 m_b6 SGND 1T
B_m_b6a m_b6a SGND V=0.5*(1+tanh((V(m_b6)-0.5)/0.05))
B_m_sup6 m_sup6 SGND V=0.5*(1+tanh((V(m_vout)-(V(m_vrefc)+0.033))/0.004))
B_m_slo6 m_slo6 SGND V=0.5*(1+tanh(((V(m_vrefc)-0.033)-V(m_vout))/0.004))
B_m_s6 0 m_s6 I=1e-9*800*(V(m_b6)*(V(m_sup6)*(1-V(m_s6))-V(m_slo6)*V(m_s6))+(1-V(m_b6))*(1-V(m_s6)))
C_m_s6 m_s6 SGND 1n
R_m_s6 m_s6 SGND 1T
B_m_s6a m_s6a SGND V=0.5*(1+tanh((V(m_s6)-0.5)/0.05))
B_m_vv6 m_vv6 SGND V=max(V(m_vrefc),0.3)
B_m_itg6 m_itg6 SGND V=max(0.005,2*max(V(m_i6e),0))
B_m_kc6 m_kc6 SGND V=max((V(m_vboost)-V(m_vv6))*V(m_vboost)/(200*V(m_vv6)),0.01)
B_m_dp6 m_dp6 SGND V=if(V(m_vref)<12,V(m_dff6),min(V(m_dff6),sqrt(V(m_itg6)/V(m_kc6))))
B_m_dcv m_dcv SGND V=limit(V(m_raw6),0,0.95)
* CC gains retuned (ECO-021): Kp=0.03 /A, Ki=25 /A/s (was 0.15 / 300); output-current plant has LC peak at ~230Hz, old gains gave PM<0 on 6-32ohm loads
B_m_dcc m_dcc SGND V=limit(V(m_zcc)+0.03*V(m_ei),0,0.95)
B_m_zcc 0 m_zcc I=1e-9*(V(m_cc_a)*(25*V(m_ei)-200*max(0,V(m_zcc)-0.95)+200*max(0,-V(m_zcc)))+(1-V(m_cc_a))*1000*((V(m_dcv)-0.03*V(m_ei))-V(m_zcc)))
C_m_zcc m_zcc SGND 1n
R_m_zcc m_zcc SGND 1T
B_m_dmix m_dmix SGND V=(1-V(m_cc_a))*V(m_dcv)+V(m_cc_a)*V(m_dcc)
B_m_y6i 0 m_y6i I=1e-9*((1-V(m_sat6h))*(1-V(m_sat6l))*(1-V(m_ovs_a))*(1-V(m_b6a))*((1-V(m_cc_a))*V(m_y6b)+V(m_cc_a)*200*((V(m_dcc)-V(m_dff6))-V(m_y6i)))-30000*(V(m_ovs_a)+V(m_b6a))*V(m_y6i))
C_m_y6i m_y6i SGND 1n
R_m_y6i m_y6i SGND 1T
B_m_d6c m_d6c SGND V=(1-V(m_b6))*V(m_dmix)+V(m_b6)*(1-V(m_s6a))*V(m_dp6)
B_m_duty6 m_duty6 SGND V=V(m_d6c)*0.5*(1+tanh((V(m_ben)-0.5)/0.05))*(1-V(m_ovs_a))
* firmware duty slew: BOOST_SOFT 0.005/100us=50/s then direct; BUCK_SOFT 0.02/100us=0.2/ms then RUN direct
C_m_d5 m_d5 SGND 1u
R_m_d5 m_d5 SGND 1G
B_m_d5 0 m_d5 I=limit(100*(V(m_duty5)-V(m_d5)),-(50u+0.1*0.5*(1+tanh((V(m_hoff)-0.5)/0.05))),(50u+0.1*0.5*(1+tanh((V(m_hoff)-0.5)/0.05))))
B_m_rcond m_rcond SGND V=V(m_ben)*0.5*(1+tanh((0.15-abs(V(m_vout)-12))/0.01))
B_m_trun 0 m_trun I=1u*V(m_rcond) - 1u*V(m_trun)*(1-V(m_rcond)) - 100u*max(0,V(m_trun)-20.5)
C_m_trun m_trun SGND 1n
R_m_trun m_trun SGND 1G
B_m_run 0 m_run I=0.5m*0.5*(1+tanh((V(m_trun)-20.0)/0.05))*(1-V(m_run))
C_m_run m_run SGND 1n
R_m_run m_run SGND 1T
C_m_d6 m_d6 SGND 1u
R_m_d6 m_d6 SGND 1G
B_m_d6 0 m_d6 I=limit(100*(V(m_duty6)-V(m_d6)), -(200u+0.1*0.5*(1+tanh((V(m_run)-0.5)/0.05))), (200u+0.1*0.5*(1+tanh((V(m_run)-0.5)/0.05))))
* ---- 50kHz PWM (TIM1 center-aligned equivalent modelled as trailing-edge 0..1 saw) ----
V_m_saw m_saw SGND PULSE(0 1 0 19.9u 10n 10n 20u)
B_m_pwm5 PWM_BOOST SGND V=if((V(m_d5)>0.003)&(V(m_saw)<V(m_d5))&(V(m_alive)>0.5)&(V(m_flt)<0.5), V(X3V3,SGND), 0)
B_m_pwm6 PWM_BUCK SGND V=if((V(m_d6)>0.003)&(V(m_saw)<V(m_d6))&(V(m_alive)>0.5)&(V(m_flt)<0.5), V(X3V3,SGND), 0)
B_m_pc13 PC13 SGND V=V(X3V3,SGND)*(1-V(m_flt))*0.5*(1+tanh((V(m_alive)-0.5)/0.1))
.save V(SGND) V(VIN) V(VIN_F) V(VIN_PROT) V(VIN_U9) V(X12V_PRI) V(X12V_RAW) V(X12V_SEC) V(X5V_SEC) V(X5V_MCU) V(X3V3) V(VBUS) V(REC_P) V(SEC_A) V(SW_FLY) V(GATE_FLY) V(CLAMP) V(CS_PIN) V(UC_COMP) V(OPTO_K) V(OPTO_A) V(FB_REF) V(SW_BOOST) V(G5) V(VBOOST) V(SW_BUCK) V(G6) V(VOUT_F) V(VOUT) V(VOUT_TERM) V(BKIN) V(OCP_TH) V(OVP_REF) V(VOUT_ADC) V(IOUT_ADC) V(VBUS_ADC) V(VBOOST_ADC) V(DRV_BUCK) V(DRV_BOOST) V(PWM_BUCK) V(PWM_BOOST) V(I_SENSE) V(m_alive) V(m_flt) V(m_bst) V(m_hoff) V(m_ben) V(m_vbref) V(m_vref) V(m_d5) V(m_d6) V(m_duty5) V(m_duty6) V(m_run) V(m_gd) V(m_ovs) V(m_vout) V(m_vboost) V(m_vbus) V(m_iout) I(L_T1P) I(L_T1S) I(L2) I(L3) I(Rsh) I(R_CS1) I(R_LED) I(V_J1)
.meas tran vbus_avg AVG V(VBUS) FROM 0.29 TO 0.3
.meas tran vbus_pp PP V(VBUS) FROM 0.29 TO 0.3
.meas tran vbus_max MAX V(VBUS) FROM 0 TO 0.3
.meas tran vbus_min MIN V(VBUS) FROM 0 TO 0.3
.meas tran vboost_avg AVG V(VBOOST) FROM 0.29 TO 0.3
.meas tran vboost_pp PP V(VBOOST) FROM 0.29 TO 0.3
.meas tran vboost_max MAX V(VBOOST) FROM 0 TO 0.3
.meas tran vboost_min MIN V(VBOOST) FROM 0 TO 0.3
.meas tran vout_avg AVG V(VOUT) FROM 0.29 TO 0.3
.meas tran vout_pp PP V(VOUT) FROM 0.29 TO 0.3
.meas tran vout_max MAX V(VOUT) FROM 0 TO 0.3
.meas tran vout_min MIN V(VOUT) FROM 0 TO 0.3
.meas tran vout_term_avg AVG V(VOUT_TERM) FROM 0.29 TO 0.3
.meas tran vout_f_avg AVG V(VOUT_F) FROM 0.29 TO 0.3
.meas tran vout_end FIND V(VOUT) AT=0.2999997
.meas tran vout_term_end FIND V(VOUT_TERM) AT=0.2999997
.meas tran vboost_end FIND V(VBOOST) AT=0.2999997
.meas tran vbus_end FIND V(VBUS) AT=0.2999997
.meas tran irsh_avg AVG I(Rsh) FROM 0.29 TO 0.3
.meas tran irsh_max MAX I(Rsh) FROM 0 TO 0.3
.meas tran il2_max MAX I(L2) FROM 0 TO 0.3
.meas tran il3_max MAX I(L3) FROM 0 TO 0.3
.meas tran il3_avg AVG I(L3) FROM 0.29 TO 0.3
.meas tran ipri_max MAX I(L_T1P) FROM 0 TO 0.3
.meas tran ipri_avg AVG I(L_T1P) FROM 0.29 TO 0.3
.meas tran isec_max MAX I(L_T1S) FROM 0 TO 0.3
.meas tran swfly_max MAX V(SW_FLY) FROM 0 TO 0.3
.meas tran voutadc_end FIND V(VOUT_ADC) AT=0.2999997
.meas tran ioutadc_end FIND V(IOUT_ADC) AT=0.2999997
.meas tran bkin_end FIND V(BKIN) AT=0.2999997
.meas tran bkin_min MIN V(BKIN) FROM 0 TO 0.3
.meas tran bkin_max MAX V(BKIN) FROM 0 TO 0.3
.meas tran ocpth_end FIND V(OCP_TH) AT=0.2999997
.meas tran ovpref_end FIND V(OVP_REF) AT=0.2999997
.meas tran flt_end FIND V(m_flt) AT=0.2999997
.meas tran flt_max MAX V(m_flt) FROM 0 TO 0.3
.meas tran gd_max MAX V(m_gd) FROM 0 TO 0.3
.meas tran ovs_max MAX V(m_ovs) FROM 0 TO 0.3
.meas tran bst_end FIND V(m_bst) AT=0.2999997
.meas tran ben_end FIND V(m_ben) AT=0.2999997
.meas tran hoff_end FIND V(m_hoff) AT=0.2999997
.meas tran duty5_avg AVG V(m_d5) FROM 0.29 TO 0.3
.meas tran duty6_avg AVG V(m_d6) FROM 0.29 TO 0.3
.meas tran v12pri_avg AVG V(X12V_PRI) FROM 0.29 TO 0.3
.meas tran v12sec_avg AVG V(X12V_SEC) FROM 0.29 TO 0.3
.meas tran v5sec_avg AVG V(X5V_SEC) FROM 0.29 TO 0.3
.meas tran v5mcu_avg AVG V(X5V_MCU) FROM 0.29 TO 0.3
.meas tran v3v3_avg AVG V(X3V3) FROM 0.29 TO 0.3
.meas tran iin_avg AVG I(V_J1) FROM 0.29 TO 0.3
.meas tran vrecp_avg AVG V(REC_P) FROM 0.29 TO 0.3
.meas tran vinprot_min MIN V(VIN_PROT) FROM 0 TO 0.3
.meas tran ivin_max MAX I(V_J1) FROM 0 TO 0.3
.meas tran iled_avg AVG I(R_LED) FROM 0.29 TO 0.3
.meas tran iled_min MIN I(R_LED) FROM 0.29 TO 0.3
.meas tran vopto_k_avg AVG V(OPTO_K) FROM 0.29 TO 0.3
.meas tran vfb_avg AVG V(FB_REF) FROM 0.29 TO 0.3
.meas tran vout_pk_after FIND V(VOUT) AT=0.2997
.meas tran t_vout_90 WHEN V(VOUT)=10.8 RISE=1
.meas tran t_vout_99 WHEN V(VOUT)=11.88 RISE=1
.meas tran t_vboost65 WHEN V(VBOOST)=64.5 RISE=1
