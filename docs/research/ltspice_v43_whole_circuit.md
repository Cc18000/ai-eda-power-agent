> **注（2026-12-20 傍晚）**：本文为首轮 8 工况（ECO-020 基线）报告；随后补齐 26 工况完整验证并发现/修正 CC 环、轻载启动与软件 OVP 问题（ECO-021，固件/模型，不改原理图）。**最终结果以 [`v43_final_verification.md`](v43_final_verification.md) 与 `tools/sim/ltspice/v42/cir/final_v43/final_v43_summary.md` 为准**（25 PASS / 1 边缘 FAIL）。

# v4.3 整机开关级 LTspice 仿真报告（按 v4.3 原理图，Boost/Buck/反激全链路耦合）

- 日期：2026-12-20
- 工具：LTspice 26.0.2（Windows），批处理 `-b` 后台运行；本机另装有 MATLAB/Simulink（未选用：整机开关级模型已在 LTspice 中可运行且可生成用户可直接打开的 `.asc`）。
- 依据原理图：`hardware/eda/main_power_v43/`（v4.2 + ECO-019 U8 LM393 输入极性修正；8 页 / 129 器件 / 65 网 / 325 脚 / 33 NC，DRC 0/0，verify PASS）。
- 相关 ECO：[`docs/ECO/ECO-019.md`](../ECO/ECO-019.md)（原理图 U8 修正）、[`docs/ECO/ECO-020.md`](../ECO/ECO-020.md)（整机仿真发现的固件问题及修复）。
- 演示工程（用户可打开）：`hardware/sim_v43/MainPower_v43_demo.asc`（操作说明见 `hardware/sim_v43/README.md`）。

## 1. 仿真模型（网表驱动，非手绘）

| 项 | 实现 |
|---|---|
| 拓扑与连接 | `build_v42_full.py` 读取 `netlist_v43_u8fix.json`（由 v4.2 网表 + U8-2/3/5/6 交换生成，与 v4.3 EDA 导出网表逐脚一致）：129 器件、65 网全部按网表连接；R/C/L/D/Q 为物理器件（含 ESR/ESR 并联电阻、DCR、T1 双耦合电感 Lm=27.8µH/Lk=0.14µH、F1/F2 串联电阻） |
| 有源器件 | U2 UC3843（反激 PWM+峰值电流）、U3 TL431、U4 PC817、U5 IR2110、U6 TC4427、U7 INA240（2.5V/A）、U8 LM393（开漏，比较器极性按 v4.3）、U9/U11 78M12/78M05、PS1 B2412S；均为行为/开关级子电路（`v42_models.lib`） |
| U1 STM32 固件等价块 | `mcu_block()`：3V3 LDO；4 路 ADC 缩放+两级 RC 抗混叠(τ=30µs)；上电状态机（BOOT 分支，跳过不适配反激的旧预充状态机）；软启斜坡（Boost 0.4V/ms 至 65V，Buck 0.5V/ms 至 Vset）；**与 `firmware/app/app_ctrl_params.h` 同参数的连续时间 Type III**（Buck K=5.2811·65/Vboost，fz 100.70/149.95Hz，fp 25k/80k；Boost K=1.2785·Vbus/21.5·(65/Vbref)²，软启 ×18，fz 51.73/206.46Hz，fp 7913/22077Hz）；前馈、DCM 感知前馈（ECO-020）、条件抗饱和、CC/CV 无扰切换（Kp=0.15/A，Ki·Ts=0.03/A）、E7-03 F2 压降补偿、E7-10 过冲封波、Boost 守卫（66.5/66.3V）、Buck/Boost 轻载 burst、硬件 BKIN→FAULT 锁存、软件 OVP、Vboost 72V 锁存 |
| 与固件离散实现的差异 | 连续时间等效（不含 10kHz 采样/1 拍延迟的位精确）；主开关 50kHz PWM 为锯齿比较（与 TIM1 等效）；隔离仅以公共地（`V_SGND`）近似，不含隔离寄生/共模；不含热/EMI/磁饱和 |
| 测试台 | V_J1 24V PWL 上电（200µs）；J2 恒阻负载（R=Vset/Iload）；`V_SGND SGND 0 0`；`.tran 0 <tstop> 0 300n uic`，reltol=5e-3，trtol=15 |

### 本轮对模型的两处修正（均为"按固件"而非"迁就结果"）

1. **控制环改为固件同构**：此前临时"前馈+PI"在 24V/13W（轻载高 Q 的 Buck LC）出现 ~100Hz 极限环，Vout 冲到 26.3V 误触软件 OVP；改用与固件 Q31 biquad 系数一致的连续 Type III（经 `tools/sim/sim_loops.py` 同一零极点/K 核对：标称 fc≈337–365Hz、PM≈57–65°；加 100µs 延迟 PM≈44–48°）后环路稳定。
2. **CC 进入条件改为固件语义**：CC 仅在 `iout > ilim`（e_i<0）时接管并冻结 CV；此前用"5×(ilim−iout) 与电压误差取小"的平滑选择，在 59V/0.09A（ilim=0.1A）时误把电流裕量当误差，输出停在 56.4V 无法到达硬件 OVP 点。
3. 模型标签 `1N4148`/`IRF540N` 改为 `1N4148_V42`/`IRF540N_V42`，避免 GUI 打开时与 LTspice 自带 standard.dio/standard.mos 模型重名（`ALLOW_AMBIGUOUS_MODELS` 不需要）。

## 2. 原理图缺陷（仿真发现 → ECO-019 → v4.3）

v4.2 中 U8（LM393）两对输入接反：IN+ 接采样、IN− 接基准，开漏输出在**正常**工况即拉低 `BKIN`（TIM1 刹车），过流/过压时反而释放。v4.3 交换 U8-2↔3、U8-5↔6（其余 64 网/128 器件不变）。修正后：
- `cold_*` 工况 `BKIN` 稳态 ≈3.30V（`bkin_min` 仅上电瞬间 ~0V 的 1µs 级毛刺）、`m_flt=0`；
- `ocp_5v_2ohm`：`I(Rsh)` 峰值 1.16A 时 U8-1 拉低 `BKIN` → 封波并锁存 FAULT，输出塌陷（`irsh_avg→0.1mA`）；
- `ovp_59v_hw`（软件 OVP 关闭）：`Vout` 升至 57.86V 时 U8-7 拉低 `BKIN` → 锁存（`m_flt=1`），输出经负载泄放。

## 3. 整机仿真发现的固件问题（ECO-020，不改原理图/BOM）

详见 `docs/ECO/ECO-020.md`，摘要：
1. **Boost 前馈按 CCM 满载设计**：空载 DCM 下积分器卷到 −0.5 duty；24V/55V 13W 冷启带载时 Vboost 崩塌至 41.7V，恢复时 Vout 过冲 26.3V 误触软件 OVP。修复：交接后前馈 `min(d_ff_CCM, √(p_inst/kp))`（DCM 感知）+ 交接瞬间/入 BUCK_SOFT 复位 Boost 环路。
2. **Boost 负载功率估计忽略 Buck 损耗**：0.5V/1A 时 `p_inst` 低估约 1W，误留在轻载 burst 且脉冲功率不足，Vboost 缓降（61.5V）或（旧版）停在 66.4V 守卫点。修复：`p_inst += Iout·(0.5V + 0.55Ω·Iout)`。
3. **BUCK_SOFT 斜坡期漏算输出电容充电功率**：`C3≈240µF × 0.5V/ms = 0.12A`，在 55V/59V 软启中段造成急増的 2–7W 负载，Boost 欠供 → Vboost 下陷 → 积分器把占空比推过 CCM 平衡点 → L2 电流尖峰 5.0A（超过 5A 额定/磁饱和余量）并激起 67.8V 守卫尖峰。修复：`APP_ST_BUCK_SOFT` 状态 `p_inst += Vout_mV×120/1000` mW。

三项修复仅改 `firmware/app/app_logic.c`；`tools/test/test_app_logic.c` 同步更新（318 checks 全过，检查数不变）。

## 4. 门禁（8 工况，最终模型）

命令：`python tools/sim/ltspice/v42/run_gate_v43.py`（8 个 LTspice 进程并行，整套 wall≈12–13 min）；结果：`tools/sim/ltspice/v42/cir/gate_v43/gate_v43_summary.md` / `.json`。

| 工况 | 结果 | Vbus avg (V) | Vboost avg (V) | Vboost max (V) | Vboost pp (V) | Vout_term avg (V) | Vout max (V) | Iload avg (A) | IL2 max (A) | BKIN min (V) | flt_max | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cold_0p5v_R | PASS | 21.209 | 64.748 | 65.472 | 0.462 | 0.495 | 0.613 | 0.940 | 0.58 | 3.300 | 0.00 | ok |
| cold_5v_R | PASS | 21.207 | 65.001 | 65.472 | 0.299 | 5.000 | 5.203 | 0.951 | 0.57 | 3.300 | 0.00 | ok |
| cold_24v_R | PASS | 21.208 | 65.002 | 65.470 | 0.312 | 23.999 | 24.250 | 0.553 | 0.97 | 3.300 | 0.00 | ok |
| cold_55v_R | PASS | 21.212 | 65.008 | 65.605 | 0.285 | 55.003 | 55.246 | 0.241 | 1.10 | 3.300 | 0.00 | ok |
| cold_22v_24v_R | PASS | 21.207 | 64.993 | 65.474 | 0.287 | 24.003 | 24.232 | 0.553 | 0.94 | 3.300 | 0.00 | ok |
| cold_26v_24v_R | PASS | 21.207 | 65.017 | 65.471 | 0.298 | 24.002 | 24.254 | 0.553 | 0.95 | 3.300 | 0.00 | ok |
| ocp_5v_2ohm | PASS | 21.248 | 63.839 | 65.472 | 0.153 | 0.000 | 2.442 | 0.000 | 0.58 | 0.038 | 1.00 | ok |
| ovp_59v_hw | PASS | 21.134 | 64.177 | 65.851 | 0.154 | 41.573 | 57.855 | 0.068 | 0.71 | 1.121 | 1.00 | ok |
- cold_0p5v_R：t_ben=191.6 ms, t_hoff=181.6 ms, t_run=214.0 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_5v_R：t_ben=191.6 ms, t_hoff=181.6 ms, t_run=222.9 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_24v_R：t_ben=191.4 ms, t_hoff=181.4 ms, t_run=261.9 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_55v_R：t_ben=191.4 ms, t_hoff=181.4 ms, t_run=329.2 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_22v_24v_R：t_ben=192.0 ms, t_hoff=182.0 ms, t_run=262.6 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- cold_26v_24v_R：t_ben=191.3 ms, t_hoff=181.3 ms, t_run=261.8 ms, t_flt=- ms, ovs 触发 0 次, guard 触发 0 次
- ocp_5v_2ohm：t_ben=191.5 ms, t_hoff=181.6 ms, t_run=- ms, t_flt=196.7 ms, ovs 触发 0 次, guard 触发 0 次
- ovp_59v_hw：t_ben=191.3 ms, t_hoff=181.4 ms, t_run=- ms, t_flt=316.6 ms, ovs 触发 0 次, guard 触发 0 次

判据说明：
- `cold_*`：`m_flt_max<0.1`；`Vbus` 19.5–23.8V；`Vboost` 稳态均值 63.3–66.2V；`Vboost` 瞬态峰值 ≤69V（软件守卫 66.5V、硬件 100V 器件/80% 降额 80V、绝对锁存 72V）；`Vout_term` 均值/末值与设定误差 ≤ 容差（0.5V/5V/24V/55V 分别 0.06/0.10/0.30/0.80V，按 1%+80mV 量级）；`I(Rsh)` 均值与负载电流一致；`L2` 峰值电流 ≤2.5A（避免接近饱和/额定 5A 的 50%）；`BKIN` 稳态高。
- `ocp_5v_2ohm`：硬件 OCP 在 1.02–1.30A 动作、`BKIN` 被 U8 拉低、`m_flt` 锁存、输出塌陷。
- `ovp_59v_hw`：软件 OVP 禁用，Vout 达 57.0–59.0V 时硬件 OVP 经 U8-7 拉低 `BKIN`、锁存；锁存后输出经 655 Ω 负载泄放（t_flt=316.6 ms，至 370 ms 末 Vout 已由峰值 57.86 V 降到 40.2 V，末 10 ms 均值 41.6 V < 0.85×峰值）。

## 5. 演示工程（LTspice GUI）

`hardware/sim_v43/MainPower_v43_demo.asc`：由同一 `build_case()` 生成的 24V→12V/0.98A 阻性负载冷启（tstop 300ms），并反解析成 LTspice 原理图（125 个可视图元 + 命名的网络标签；行为控制器与时变元件在 `v43_extra.inc` 中，随工程一起 include）。LTspice 26 直接 `File → Open` 该 asc 并 `Run` 即可看到完整上电/软启/稳态过程；随工程提供 `MainPower_v43_demo.plt`（6 个预置波形窗格：Vout/Vout_term、Vboost/Vbus/Vin_prot、Boost/Buck 占空比、状态机 m_bst/m_hoff/m_ben/m_run/m_flt、保护 BKIN/OCP/OVP、电流 I(L2)/I(L3)/I(Rsh)），点 Run 即自动出图，无需手动加探针；也可直接 `File → Open` 同目录 `MainPower_v43_demo.raw` 离线查看。详细探针与预期波形见 `hardware/sim_v43/README.md`；波形解读见 `hardware/sim_v43/figures/00_phases_annotated.png`；逐项需求符合性与差距见同目录 `v43_sim_vs_requirements.md`。

演示工程实测（24 V → 12 V / 0.98 A 阻性负载，`.tran 0 0.30`，`MainPower_v43_demo.raw`）：

| 指标 | 值 |
|---|---|
| `V(vout_term)` 稳态 | **11.998 V**（0.29–0.30 s 平均 11.99795 V，末值 11.99796 V） |
| `V(vout)`（F2 前，含 0.10 V 补偿） | 12.096 V，纹波 0.029 Vpp，启动峰值 12.28 V |
| `V(vboost)` | 65.01 V（0.29–0.30 s 平均），纹波 0.385 Vpp，最大 65.47 V |
| `V(vbus)` | 21.21 V，纹波 0.09 Vpp |
| `I(Rsh)` | 0.981 A（0.29–0.30 s 平均），`I(L3)` 峰值 1.15 A，`I(L2)` 峰值 0.86 A |
| 辅源 | `12V_PRI`=12.00、`12V_SEC`=11.97、`5V_SEC`=5.00、`5V_MCU`=4.51、`3V3`=3.30 V |
| 保护 | `V(bkin)` 末值 3.30 V（仅 0 ms 瞬间 −2 µV 级）、`m_flt_max=0`；`m_ovs` 触发 0 次（峰值 0.019 为噪声级） |
| 时序 | `V(vboost)` 到 64.5 V @ **131.3 ms**；Boost 交接 `m_hoff=1` @ ≈181.4 ms；`m_ben=1` @ ≈191.4 ms；`V(vout)` 90%/99% @ **212.9 / 215.1 ms**；`m_run=1` @ ≈234 ms（稳态建立） |
| 运行耗时 | 批处理 `LTspice.exe -b MainPower_v43_demo.asc` 单独运行约 7–10 分钟（本次与 8 工况并行时 12 分钟） |

> 演示工程与门禁工况的 `.cir` 来自同一 `build_case()`：`build_asc_v43.py` 把 `_demo_tmp` 的网表按网表驱动画成 asc，其余行为块放入 `v43_extra.inc`，LTspice GUI 打开即可 Run。

