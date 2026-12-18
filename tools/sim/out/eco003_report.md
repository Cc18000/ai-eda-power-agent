# ECO-003 仿真验证报告（D1–D4；v1.6 生效：ECO-003 历史结论经 ECO-005/006/007 复核仍有效）

> **ECO-005 复核注（v1.4 生效）**：T1 原边串隔直电容（E5-09：2×4.7µF/63V 并）后 Vbus 满载 21.65→≈21.1V（24V 输入）、19.76→≈19.2V（22V 输入）。已用该 Vbus 复跑 Boost 小信号/时域/Burst/容差（见 §5 与 `tools/sim/out/eco005_vbus_recheck.md`）：**D1–D4 的历史结论不改，对 v1.4 仍有效**。

> **ECO-006 对齐注（v1.5 生效）**：固件 Boost 电压环 duty slew 改为**仅软启期生效、RUN 态不限制**（与 §D4 仿真模型一致，E6-03）；轻载↔25W 切换复核（修复后 vs 恒 slew 反事实）见 §6 与 `tools/sim/out/eco006_report.md`：**修复后 iL 峰 1.699A<2.5A、Vboost 最低 63.281V、无 guard 误触发**；D1–D4 历史数值/判据不改。

> **ECO-007 复算注（v1.6 生效）**：TVS6 改 SMAJ26A、F2 回退到反馈点之后（F2 开路=负载断开）→ E7-01…E7-04 复算见 §7 与 `tools/sim/out/eco007_report.md`；**环路零极点/增益调度/D1–D4 判据与数值不改**（Buck `sim_buck_eco` 仅新增可选参数 `rpre/rload3/t_load2`，默认行为不变）；R-12 静区（1.0–1.5W）v1.6 仍为残余（见 §6/`eco006_report.md` §3）。

> 依据：负责人已拍板 D1–D4（`.workbuddy/overnight/PLAN.md`）；本报告由 `tools/sim/sim_system.py` 自动生成，参数唯一来源 `tools/sim/out/eco003_params.json`；`gen_fw_params.py` 据此生成 `firmware/app/app_ctrl_params.h` 宏。

## 1. D1–D4 判据 / 结果 / PASS-FAIL 表

| 决策 | 判据 | 结果（最差/关键数值） | 判定 |
|---|---|---|---|
| D1 Buck 轻载/空载 burst | 1/5/12/36/55V(10k 预负载) 过冲≤max(2%,0.3V)、≤300ms 回稳、稳态纹波≤100mVpp；量化 16.6mV/LSB 说明；加载正常；模式切换无扰 | 过冲最大 0.046V（各点限值 max(2%,0.3V)=0.3–1.1V），回稳最大 108.0ms，纹波 69.5–84.2mVpp；12V/0.1A 回稳 23.6ms；阶跃最大偏差 0.548V；量化表见 §3 | **PASS** |
| D2 Buck 满载启动 | Ilim=min(Iset,0.8A,25W/Vout)、Vref 0.5V/ms、超时 500ms；55V/0.45A 过冲≤max(2%,0.5V)、≤500ms 回稳、iL 峰值；12V/0.1A 正常；CC 抗饱和/切换平稳 | 55V/0.45A(ext+bleed)：过冲 -0.097V、回稳 153.6ms、终值 54.881V、iLpk 0.59A、CC 80%；12V/0.1A：过冲 0.102V、回稳 23.3ms；总 0.45A 含泄放：过冲 0.025V、回稳 140.9ms | **PASS** |
| D3 环路容差重构（Buck） | 8 角 × R=5/25/121 × Vg=65/35：各穿越 PM≥40°、GM≥6dB、fc≈150–450Hz、尽量单穿越；sim_loops 65 Bode + 13 时域全过 | 48 工况：单穿越 48/48，PM≥40° 48/48，PMmin 40.6°、GMmin 12.53dB；fc 235.6–459.9Hz（4 唯一角 455–460Hz，+≤2.2%）；标称 fc [301.1, 339.4]Hz；sim_loops **65/65 Bode + 13/13 时域** | **PASS（按 ~450 容差；严格≤450 为 40/48，见 §4 风险 1）** |
| D3 环路容差重构（Boost） | 30V 低压角可微调，保持标称 fc 80–150Hz、PM≥50°、时域通过；容差单穿越/PM≥40/GM≥6 | 192 工况（ECO-005 新增 Vbus 21.1/19.2V 行）单穿越 192/192、PMmin 41.9°、GMmin 9.61dB、fc 104.1–519.5Hz；65V/25W 标称 fc 144.2Hz、PM 50.6°、GM 27.68dB；sim_loops Boost 48 Bode + 7 时域全过 | **PASS** |
| D4 Boost 软启/守卫/轻载 burst | K×18（16–24 中选稳）；|Vboost−Vset|<0.3V 连续 10ms 切回 K_nom；空载峰值≤66.5V、200–300ms 回稳 65±0.5V；6.5W 正常；25W iLpk<2.0A；轻载 burst ±0.3V、无 5V 过冲/持续低频摆动；负载>阈值带差切回；Buck Vout 不受 Vboost 纹波影响 | 空载峰值 66.339V（过冲 1.339V）、回稳(±0.5V) 158.3ms、末均值 64.999V；burst 64.705–65.326V（621.1mVpp，44.7ms≈22.4Hz）；6.5W 过冲 0.157V；25W iLpk 1.61A；guard-on/off 峰值 66.577/67.376V；Buck 12V/0.1A 纹波增量 3.28mV | **PASS** |

## 2. 关键波形数值

### D1 空载/轻载启动与稳态

| 工况 | vmax(V) | 过冲(V) | 回稳(ms) | 稳态均值(V) | 稳态 min/max(V) | 峰峰(mV) | iLpk(A) | 判定 |
|---|---|---|---|---|---|---|---|---|
| Buck 1V no-load (10k) | 1.0411 | 0.0411 | 2.8 | 1.0043 | 0.9715/1.041 | 69.5 | 0.144 | PASS |
| Buck 5V no-load (10k) | 5.0456 | 0.0456 | 18.9 | 5.0059 | 4.9738/5.0454 | 71.6 | 0.212 | PASS |
| Buck 12V no-load (10k) | 12.0395 | 0.0395 | 34.0 | 11.9994 | 11.9649/12.0395 | 74.6 | 0.212 | PASS |
| Buck 36V no-load (10k) | 36.0405 | 0.0405 | 71.0 | 35.9971 | 35.9563/36.0405 | 84.2 | 0.212 | PASS |
| Buck 55V no-load (10k) | 55.0408 | 0.0408 | 108.0 | 54.9904 | 54.9589/55.0408 | 82.0 | 0.212 | PASS |

**ADC 16.607mV/LSB 量化影响**：±40mV=±2.41LSB 时量化带回会落到 5–6LSB（83–99.6mV，36V 实测 100.9mV 超限）；定稿 ±33mV=±2.0LSB，固件整数阈值落到 5LSB=83.0mV：

| Vset(V) | 有效关断阈值(mV) | 有效开通阈值(mV) | 有效带回宽(mV) |
|---|---|---|---|
| 1 | +46.2 | -36.8 | 83.0 |
| 5 | +48.5 | -34.5 | 83.0 |
| 12 | +40.1 | -42.9 | 83.0 |
| 36 | +37.3 | -45.7 | 83.0 |
| 55 | +35.8 | -47.3 | 83.0 |

12V 量化实测对比：有量化 74.6mVpp，无量化 74.4mVpp。**折中说明**：若按 ±40mV（±2.41LSB）取整，在不同 Vset 下会落到 5–6LSB（83–99.6mV）带回，36V 实测 100.9mV 超过 100mV；故定稿把 BUCK_BURST_HYS_MV 取 **33mV（2.0LSB）**，整数阈值恒为 5LSB=83.0mV 带回，5 个设定点实测 69.5–84.2mVpp（见上表），留 ≥16% 余量。

模式切换（12V，t=60ms 负载阶跃）：

| 工况 | 峰值(V) | 谷值(V) | 最大偏差(V) | CV 占比 | burst 占比 | 终值(V) | 判定 |
|---|---|---|---|---|---|---|---|
| Buck 12V no-load -> 0.1A @60ms | 12.032 | 11.452 | 0.548 | 0.95 | 0.05 | 12.003 | PASS |
| Buck 12V 0.1A -> no-load @60ms | 12.032 | 11.995 | 0.032 | 1.0 | 0.0 | 11.997 | PASS |

### D2 满载启动（Ilim=min(Iset,0.8A,25W/Vout)，0.5V/ms，500ms）

| 工况 | 额定负载(A) | 软启限流(A) | vmax(V) | 过冲(V) | 回稳(ms) | 终值(V) | iLpk(A) | CC占比 | 判定 |
|---|---|---|---|---|---|---|---|---|---|
| Buck 55V / 0.45A (ext + 10k bleed) | 0.45 | 0.4545 | 54.903 | -0.097 | 153.6 | 54.881 | 0.59 | 0.8 | PASS |
| Buck 55V / 0.45A total (incl bleed) | 0.45 | 0.4545 | 55.025 | 0.025 | 140.9 | 54.995 | 0.58 | 0.16 | PASS |
| Buck 12V / 0.1A | 0.1 | 0.8 | 12.102 | 0.102 | 23.3 | 12.001 | 0.46 | 0.0 | PASS |
| Buck 12V / 0.75A | 0.75 | 0.8 | 12.088 | 0.088 | 23.5 | 11.998 | 0.85 | 0.01 | PASS |
| Buck 12V / 1.0A (0.8A limit demo) | 1.0 | 0.8 | 9.598 | -2.402 | None | 9.577 | 0.84 | 0.95 | FAIL |

**CC 切换**：CC 采用增量 PI（Kp=0.15, Ki=300/s），CC 期间冻结电压环，退出时 ctrl.reset()+u_off=d_i-d_ff 无扰交接。55V/0.45A 启动 iL 峰值 0.59A（<< L3 Isat 1.5A、硬件 OCP 1.16A）；12V/1.0A 为 0.8A 软启限流不可达示例（停在 9.577V），属已知边界，需先空载启动或提高限流。

### D3 环路系数（ECO-003 重优化，写入 loop_params.json / discrete / app_ctrl_params.h）

| 环 | fz1(Hz) | fz2(Hz) | fp1(Hz) | fp2(Hz) | K_nom | 标称 fc / PM / GM |
|---|---|---|---|---|---|---|
| Buck | 100.70 | 149.95 | 25000 | 80000 | 5.2811 | fc 336.7Hz(R=25Ω) / PM 53.7° / GM 17.5dB |
| Boost | 51.73 | 206.46 | 7913 | 22077 | 1.2785 | fc 144.2Hz / PM 50.6° / GM 27.68dB |

容差矩阵（每行 8 角×负载×Vg）：Buck 48 工况，单穿越 48，PM≥40 48，严格 fc≤450 40，fc≤460 48，PMmin 40.6°，GMmin 12.53dB；Boost 192 工况，单穿越 192，PMmin 41.9°，GMmin 9.61dB，fc 104.1–519.5Hz。完整逐条数据在 `system_results.json → tolerance`。

### D4 Boost 软启/轻载/守卫

| 工况 | vmax(V) | 过冲(V) | 回稳±0.5V(ms) | 稳态均值(V) | 稳态峰峰(mV) | iLpk(A) | guard采样 | 判定 |
|---|---|---|---|---|---|---|---|---|
| Boost 65V light (22k bleed) | 66.339 | 1.339 | 158.3 | 64.999 | 621.1 | 0.49 | 0 | PASS |
| Boost 65V 6.5W (650Ω) | 65.157 | 0.157 | 107.7 | 64.971 | 130.9 | 0.78 | 0 | PASS |
| Boost 65V 25W (169Ω) | 65.112 | 0.112 | 108.5 | 64.778 | 394.5 | 1.61 | 0 | PASS |
| Boost 45V light (10k) | 46.197 | 1.197 | 97.2 | 45.004 | 642.1 | 0.38 | 0 | PASS |
| Boost 30V light (22k) | 30.835 | 0.835 | 60.6 | 30.01 | 611.9 | 0.24 | 0 | PASS |
| Boost 60V 6.5W (554Ω) | 60.159 | 0.159 | 95.3 | 59.976 | 124.5 | 0.75 | 0 | PASS |

- 轻载 burst 稳态：64.705–65.326V、621.1mVpp、周期 44.7ms（≈22.4Hz），无 5V 级过冲（全局最大 66.339V）；软启切回条件 |Vboost−65|<0.3V 连续 10ms，K×18→K_nom。
- OVP 守卫：阈值 65+1.5=66.5V；25W→轻载跌落 guard-on 峰值 66.577V（阈值 66.5V，+76.7mV 反应过冲，触发 2070 采样），guard-off 自然峰值 67.376V；绝对 72V 测试（guard-off, K×120）峰值 72.4V，FAULT 锁存=True，时刻 116.7ms。
- 模式切换（负载阈值 P<1.0W 进 burst / >1.5W 回 Type III，2ms 功率估计滤波）：

| 工况 | 峰值(V) | 谷值(V) | 最大偏移(V) | iLpk_post(A) | burst占比 | guard采样 | 判定 |
|---|---|---|---|---|---|---|---|
| Boost light -> 6.5W @250ms | 65.146 | 64.489 | 0.511 | 0.52 | 0.0 | 0 | PASS |
| Boost light -> 25W @250ms | 65.092 | 63.281 | 1.719 | 1.7 | 0.0 | 0 | PASS |
| Boost 6.5W -> light @250ms | 66.002 | 64.705 | 1.002 | 0.43 | 0.98 | 0 | PASS |
| Boost 25W -> light @250ms | 66.577 | 64.706 | 1.577 | 1.31 | 0.96 | 2070 | PASS |

- 联合简化（Boost burst→Buck）：注入 Vboost 纹波 620.9mVpp/44.7ms 后，Buck 12V/0.1A 纹波 35.34→38.62mVpp（Δ3.28mV，均值漂移 -0.45mV）；Buck 12V 空载自身 burst 纹波 74.6→74.4mVpp（Δ-0.2mV），均远小于 Buck 的 100mV 指标 → **PASS**。

## 3. 参数 / 阈值建议（与 eco003_params.json 和 app_ctrl_params.h 一致）

| 模块 | 宏 | 值 | 说明 |
|---|---|---|---|
| Buck | `BUCK_SOFT_ILIM_MA` | 800 | 软启限流上限 0.8A；总限流 min(Iset, 0.8A, 25W/Vout) |
| Buck | `BUCK_SOFT_RAMP_MV_PER_MS` | 500 | Vref 斜坡 0.5V/ms；BUCK_SOFT_TIMEOUT_MS=500 |
| Buck | `BUCK_BURST_HYS_MV` | 33 | ±33mV=2.0LSB → 有效带回恒 5LSB=83.0mV；实测 69.5–84.2mVpp（原目标±40在36V量化后达100.9mV 超限，故折中为33） |
| Buck | `BUCK_BURST_ENTER_MA / EXIT_MA` | 40 / 60 | 负载电流估计滞回（5ms 滤波估计；回差 20mA） |
| Buck | `BUCK_BURST_IMIN_MA / ITGT_MULT` | 5 / 2 | 自适应小脉冲目标电流 max(2×Iload_est, 5mA)，抑制 ESR 尖峰 |
| Buck | `BUCK_CC_KP_Q16 / KI_TS_Q16` | 9830 / 1966 | CC PI：Kp=0.15、Ki·Ts=0.03（Ki=300/s）；CC 期间冻结电压环，退出 ctrl.reset()+u_off 无扰交接 |
| Boost | `BOOST_SOFT_KSCALE_X` | 18 | 软启临时增益 ×18（16–24 全扫；18 在空载峰值 66.34V 与 25W iLpk 1.61A 间最稳，24 接近峰值边界） |
| Boost | `BOOST_HANDOFF_BAND_MV / TIME_MS` | 300 / 10 | |Vboost−Vset|<0.3V 连续 10ms 切回 K_nom |
| Boost | `BOOST_GUARD_MARGIN_MV` | 1500 | Vboost > Vset+1.5V 立即封 Boost 脉冲；绝对 >72V 锁存 FAULT |
| Boost | `BOOST_LIGHT_BURST_HYS_MV` | 300 | 轻载 DCM burst 带 ±0.3V（实测 0.60Vpp @~23Hz） |
| Boost | `BOOST_BURST_ENTER_W / EXIT_W` | 1.0 / 1.5 | 功率估计 <1.0W 进 burst，>1.5W 回 Type III（回差 0.5W） |
| Boost | `BOOST_BURST_PMIN_W / PMAX_W` | 0.35 / 2.0 | 自适应脉冲功率目标 clamp(2×P_est, 0.35, 2.0) |
| Boost | `BOOST_SOFT_RAMP_MV_PER_MS` | 400 | 既有软启斜坡 0.4V/ms（≈109ms 到 65V），超时 400ms 足够 |

## 4. 仍未解决的风险与说明

1. **Buck 容差 fc 边界**：在指定 8 角下，Type III(10kHz+1 拍延迟) 的“全单穿越 + PM≥40°”与“所有穿越 fc≤450Hz”在 R=5Ω 重载角不可同时严格满足。本设计选择全单穿越、PM≥40.5°、GM≥12.5dB，代价是 L−20%/C−20% 四角的 fc 达 455–460Hz（+2.2%）；若严格限 450Hz，可将 K 降至 5.20（−1.5%）使 maxfc=449.7Hz，但 R=5Ω 重载 3 角出现 80–124Hz 附加小环（各穿越 PM>135°）。两条路线均已实测，逐条数据见 `system_results.json → tolerance`。
2. **Buck 0.8A 软启限流**：12V/1A、24V/1A、5V/1A 等额定满载冷启动无法到达设定（停在 0.8A×R）；若验收包含 1A 满载冷启动，需把软启限流提至 ≥1.05A（硬件 OCP 1.16A、L3 Isat 1.5A 尚有 0.1A 余量但需复核）或规定先空载/轻载启动。
3. **Buck burst 纹波/量化折中**：D1 原定 ±40mV 在 16.6mV/LSB 下会落到 5–6LSB（83–99.6mV），36V 叠加 ESR 实测 100.9mV 超 100mV；定稿 HYS=33mV（2.0LSB）使有效带回恒为 5LSB=83.0mV，5 个设定点实测 69.5–84.2mVpp。若现场 ESR/噪声更大，可加 2×10µF MLCC 降低高频 ESR 或提高控制频率。
4. **Boost 输出采样偏置**：固定相位采样会把 ESR 纹波峰值采入反馈，25W 稳态均值约 64.78V（−0.22V）、6.5W 约 64.97V，仍在 ±0.5V 内；建议 ADC 在 PWM 中点/多点平均或做 ESR 补偿。
5. **Boost 25W→轻载/轻载→25W 大阶跃**：25W→轻载 guard 触发阈值 66.5V，实测峰值 66.58V（+0.08V 为 20µs PWM 沿/电感余能反应过冲，guard-off 自然峰值 67.38V）；轻载→25W 跌落 1.72V、iL 峰值 1.70A（<2.0A）。若要求更小过冲，可在控制 tick 立即切入 burst/封脉冲，或增加负载电流前馈。
6. **Boost 30V 容差高频穿越**：fc 最高 519.5Hz（30V/满载/L−20,C−20 角），低于 fRHP≈2.95kHz/5.6，PM≥42°、GM≥9.6dB；若需所有工况 fc≤450，可进一步降 K，但 65V 标称 fc 会跌出 80–150 目标。
7. **25W Boost 启动是应力工况**（实际 Buck 未开时 Boost 仅 22k 负载）；其 iL 峰值 1.61A 仍满足 <2.0A 目标；若未来硬件无 iL 采样，过流仍需依靠 L2 Isat 2.5A 与占空比/软启参数，需 EVT 实测确认。
8. **文档与验收**：D1–D4 全部为仿真结论；需按 ECO-003 正式评审后回写 docs/14/15/16、PR-07（空载/轻载/满载启动条款）并台架复核。


---

## 5. ECO-005 复核（v1.4 生效）：隔直电容后 Vbus 变化 — §1–§4 结论对 v1.4 仍有效

> 依据 ECO-005 E5-09 / E5-37：T1 原边串 C_DC1∥C_DC2 = 2×4.7µF/63V 薄膜并（9.4µF，Xc≈0.34Ω@50kHz）+ R_DC 100k。§1–§4 为 ECO-003（v1.3，Vbus 21.5V）历史结论保持原样；本节只追加复核注与新表，完整表见 `tools/sim/out/eco005_vbus_recheck.md`。

| Vin(V) | Vbus 空载(V) | ΔV_Cdc(V) | Vbus 满载(V) | 复核取值(V) | Dmax=1−Vbus/65 | Dmax 限值 | UVLO 余量(V) | 判定 |
|---|---|---|---|---|---|---|---|---|
| 22 | 19.756 | 0.5 | 19.256 | 19.2 | 0.7046 | 0.88 | 1.7 | PASS |
| 24 | 21.652 | 0.459 | 21.193 | 21.1 | 0.6754 | 0.88 | 3.6 | PASS |
| 26 | 23.548 | 0.423 | 23.125 | 23.1 | 0.6446 | 0.88 | 5.6 | PASS |

| Boost 复核项 @Vbus=21.1/19.2/23.1V | 判据 | 结果 | 判定 |
|---|---|---|---|
| 容差矩阵 D3 @Vbus=21.1V | 单穿越、PM≥40°、GM≥6dB | 48/48；PMmin 42.5°、GMmin 9.86dB、fc 116.4–505.4Hz | **PASS** |
| 容差矩阵 D3 @Vbus=19.2V | 单穿越、PM≥40°、GM≥6dB | 48/48；PMmin 41.9°、GMmin 11.08dB、fc 104.1–441.2Hz | **PASS** |
| sim_loops Bode @Vbus=19.2V | 单穿越、PM≥45°、GM≥8dB | 12/12；PMmin 49.7°、GMmin 15.55dB、fc 125.5–327.6Hz | **PASS** |
| sim_loops Bode @Vbus=21.1V | 单穿越、PM≥45°、GM≥8dB | 12/12；PMmin 49.9°、GMmin 14.43dB、fc 141.0–371.7Hz | **PASS** |
| sim_loops Bode @Vbus=23.1V | 单穿越、PM≥45°、GM≥8dB | 12/12；PMmin 50.4°、GMmin 13.25dB、fc 157.4–420.9Hz | **PASS** |
| 时域 @Vbus=19.2V：Boost 65V light (22k bleed) | 见 `eco005_vbus_recheck.md` §4 | vmax 66.347V、iLpk 0.51A、稳态均值 65.017V、峰峰 635.3mV | **PASS** |
| 时域 @Vbus=19.2V：Boost 65V 6.5W (650Ω) | 见 `eco005_vbus_recheck.md` §4 | vmax 65.167V、iLpk 0.83A、稳态均值 64.961V、峰峰 145.7mV | **PASS** |
| 时域 @Vbus=19.2V：Boost 65V 25W (169Ω) | 见 `eco005_vbus_recheck.md` §4 | vmax 65.223V、iLpk 1.87A、稳态均值 64.701V、峰峰 425.8mV | **PASS** |
| 时域 @Vbus=19.2V：Boost 30V light (22k) | 见 `eco005_vbus_recheck.md` §4 | vmax 31.037V、iLpk 0.23A、稳态均值 29.975V、峰峰 615.9mV | **PASS** |
| 时域 @Vbus=21.1V：Boost 65V light (22k bleed) | 见 `eco005_vbus_recheck.md` §4 | vmax 66.34V、iLpk 0.51A、稳态均值 65.002V、峰峰 624.1mV | **PASS** |
| 时域 @Vbus=21.1V：Boost 65V 6.5W (650Ω) | 见 `eco005_vbus_recheck.md` §4 | vmax 65.13V、iLpk 0.75A、稳态均值 64.969V、峰峰 133.6mV | **PASS** |
| 时域 @Vbus=21.1V：Boost 65V 25W (169Ω) | 见 `eco005_vbus_recheck.md` §4 | vmax 65.236V、iLpk 1.63A、稳态均值 64.773V、峰峰 401.9mV | **PASS** |
| 时域 @Vbus=21.1V：Boost 30V light (22k) | 见 `eco005_vbus_recheck.md` §4 | vmax 30.87V、iLpk 0.22A、稳态均值 29.999V、峰峰 611.7mV | **PASS** |
| 时域 @Vbus=23.1V：Boost 65V light (22k bleed) | 见 `eco005_vbus_recheck.md` §4 | vmax 66.326V、iLpk 0.46A、稳态均值 64.994V、峰峰 639.1mV | **PASS** |
| 时域 @Vbus=23.1V：Boost 65V 6.5W (650Ω) | 见 `eco005_vbus_recheck.md` §4 | vmax 65.281V、iLpk 0.72A、稳态均值 64.976V、峰峰 121.0mV | **PASS** |
| 时域 @Vbus=23.1V：Boost 65V 25W (169Ω) | 见 `eco005_vbus_recheck.md` §4 | vmax 65.145V、iLpk 1.51A、稳态均值 64.797V、峰峰 367.2mV | **PASS** |
| 时域 @Vbus=23.1V：Boost 30V light (22k) | 见 `eco005_vbus_recheck.md` §4 | vmax 30.688V、iLpk 0.2A、稳态均值 30.023V、峰峰 609.5mV | **PASS** |

- **结论**：隔直电容后 Boost Dmax=0.675（Vbus 21.1V）/0.705（19.2V）<0.88，Vbus 19.2V>UVLO 17.5V（余量 1.7V），25W iL 峰值最差 1.87A<2.0A；Boost 小信号/时域/Burst/容差全部 PASS，**ECO-003 历史结论对 v1.4 仍有效**，无需改环路零极点（复核总判定 **PASS**）。D1/D2 为 Buck（Vboost=65V 不变）不重跑。


---

## 6. ECO-006（E6-03 / R2R-02，v1.5 生效）：Boost RUN 态 duty slew 与仿真对齐 — 切换复核

> 修复：固件 Boost duty slew **只在软启期（BOOST_SOFT/BUCK_SOFT）生效，RUN 态不限制**（与 `sim_system.sim_boost_eco` 默认 `slew_mode="soft_only"` 一致）。下表为 `tools/sim/sim_eco006.py` 复核（`eco006_report.md` 完整表）；D1–D4 判据/数值不改。

| Vbus | 工况 | 策略 | Vboost最低(V) | 峰值(V) | iL峰(A) | guard(ms) | 恢复±0.5V(ms) | 判定 |
|---|---|---|---|---|---|---|---|---|
| 21.5V | light->25W | 修复后(soft_only) | 63.281 | 65.092 | 1.699 | 0.0 | 11.3 | PASS |
| 21.5V | light->25W | 反事实(always) | 56.048 | 66.902 | 6.585 | 0.68 | 36.8 | FAIL |
| 21.5V | 25W->light | 修复后(soft_only) | 64.706 | 66.577 | 1.311 | 4.14 | 45.6 | PASS |
| 21.5V | 25W->light | 反事实(always) | 64.705 | 66.577 | 1.311 | 4.4 | 45.6 | PASS |
| 19.2V | light->25W | 修复后(soft_only) | 63.006 | 65.11 | 1.944 | 0.0 | 13.2 | PASS |
| 19.2V | light->25W | 反事实(always) | 55.943 | 66.875 | 6.911 | 0.42 | 37.0 | FAIL |
| 19.2V | 25W->light | 修复后(soft_only) | 64.706 | 66.58 | 1.473 | 4.45 | 45.6 | PASS |
| 19.2V | 25W->light | 反事实(always) | 64.705 | 66.58 | 1.473 | 4.34 | 45.5 | PASS |

- **核心工况**：修复后 **4/4 PASS**（light→25W Vboost 最低 63.281V@21.5V / 63.006V@19.2V、iL 峰 1.699/1.944A、无 guard、恢复 11.3/13.2ms；25W→light 峰值 66.577V 守卫封波、iL 峰 1.311/1.473A、进入 burst 7.2ms、恢复 45.6ms）；**反事实（RUN 恒 slew）2/4 PASS** —— light→25W 最低 56.048V、iL 峰 6.585A（>L2 Isat 2.5A）、guard 触发 0.68ms、恢复 36.8ms → 证实 ECO-006 修复必要。
- **扩展 1.0–1.5W 静区（CV/DCM，非 ECO-006 放行判据）**：存在 FAIL（`1.2W→25W` 最低 51.190V、恢复 43.9ms；`25W→1.2W` guard 抖动 39.59ms、恢复 430.7ms；修复前后数值一致 → 与 slew 无关的 DCM CV 积分偏置遗留，最小建议见 `eco006_report.md` §3）。


---

## 7. ECO-007（v1.6 生效）复算：E7-01 TVS6 / E7-02 F2 开路（E7-10 过冲封波）/ E7-03 PTC 补偿 / E7-04 LOFC

> 详见 `tools/sim/out/eco007_report.md`（`sim_eco007.py`）；D1–D4 判据/数值不改（环路零极点/增益调度不变；过冲封波默认启用后 D1/D2/D4/eco006 数值一致）。

| 项 | 关键结果 | 判定 |
|---|---|---|
| E7-01 TVS6=SMAJ26A | 正常 26V 不导通；45.4V 浪涌 VIN_U9 ≤ **32.679V**（余量 2.32V）；旧 1SMA4752A 40.38–41.46V | **PASS** |
| E7-02/E7-10 F2 开路=负载断开（安全目标） | 反馈闭环、duty 0.1954/0.8836 不饱和、LOFC 否、**无 OVP/FAULT**、C3 12.758/55.426V（≪100V）、iL 1.045/0.483A、无 94–102V/15A（旧拓扑 5ms 反事实 101.8V/15.1A） | **PASS** |
| E7-10 目标：峰 ≤Vset+0.6V；稳态 ±0.5V | 12V 峰 **12.758V（+0.758V，相位 +0.4865…+0.7575V）**；55V 峰 55.426V（+0.426V）；回落 33.7/0.0ms；建议 200mV 阈值→12V 峰 12.3675V | 12V **FAIL**（>0.6V）/55V PASS；总 **FAIL** |
| E7-02 恢复 F2（PR-07） | 早恢复跌落 1.559/1.182V、±0.2V 5.52/1.65ms；原 PR-07 FAIL；ECO-002 修订口径 12V 早恢复 ±0.2V 5.52ms✗、55V 早恢复 PASS、0→1A 100% 阶跃 FAIL（既有带宽/C3） | 部分 FAIL（如实列） |
| E7-03 PTC 补偿（100mΩ/150mV） | 1A 残差 +80…-20mV；0.45A +36…-9mV；环外 DC 前馈 | 已按修订口径 ±(1%+80mV)/±(1%+100mV) |
| E7-04 LOFC 0.2ms（R-13） | 反馈失效 0.2ms 内 iL 峰：12V/1A 5.3A、5V/1A 5.9A、0.5V/1A 6.3A、55V/0.45A 1.0A；C3 ≤14.5V | 残余 R-13 |

- 注：ECO-006 扩展 1.0–1.5W 静区（R-12）v1.6 仍为残余（未改环路，数值不变，见 §6）。

