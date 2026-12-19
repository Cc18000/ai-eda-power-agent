# v4.0 全电路 LTspice 仿真报告（布局前必过门）

- 日期：2026-12-19 / 20
- 仿真器：LTspice 26.0.2，批处理 CLI `"D:/tool/soft/LTspice/LTspice/LTspice.exe" -b <netlist>.cir`（实测可用，输出 `.log/.raw`，`.meas` 结果写入 `.log`）
- 基线：ECO-015（T1 = Coilcraft POE40Q-24ED，n=1:1，Lm=27.8µH，Lk≤0.14µH，Isat 3.7A；Rcs 0.30Ω；RCD 22nF+1.175k；TL431 16.5k/2.2k；C1 470µF；后级 Boost 65V + Buck 0.5–55V，50kHz，环路系数取 `tools/sim/out/loop_params.json`）
- 产物：`tools/sim/ltspice/`（生成器、模型、网表、日志、结果 JSON）；机器可读结果 `tools/sim/ltspice/results_v40.json`
- **未改动**任何原理图/固件/PCB/冻结设计文件；未 git commit。所有“建议修改”只在本报告 §6 与 `results_v40.json.proposed_changes` 中列出，仿真中为验证机理单独以 `fixA/fixC` 变体跑过，并在表中标注。

## 1. 结论摘要（先看这里）

| 级别 | 结论 |
|---|---|
| **阻塞 1（FAIL）** | **v4.0 冻结输出级接法（D1/D2 → L1 → C1，整流节点 REC_P 无电容）不能工作**：反激关断瞬间副边电流突变无法进入 L1，多余电流只能给节点寄生电容充电并经变压器反射到原边 RCD 钳位，能量全进钳位：2ms 满载仿真 Vbus 仅 0.8V、P_RCD=6.05W、**Vds(Q1) 峰值 159.1V > IRF540N 100V（也超 80V 降额）**。建议在 REC_P 加电容（或把 C1 移到 REC_P、VBUS 加陶瓷电容）。 |
| **阻塞 2（FAIL）** | **TL431+C_TL / PC817 / UC3843 COMP 反馈网络按冻结值构成双积分环**：加 C_RECP 后功率级可正常转换（253kHz、Vbus 到 21.2V），但闭环 CV 出现持续低频极限环（24V/18.9W：Vbus 20.37–21.63V、COMP 0.18–4.39V 满摆）。尝试的补偿（C_TL 串 47k、C_COMP 串 10k）仍振荡；空载稳定（21.17V，pp 69mV）。需重新补偿后再谈布局。 |
| 反激功率级（加 C_RECP 后） | 基本 PASS：fsw 252.8kHz、D 0.445、Ipk 3.40A（限流 3.33A 的 102%，Isat 3.7A 的 92%）、Vds 61.1V（≤80V）、效率 81.3%。RCD 实测耗散 0.71W（设计估算 0.15W）需核对热。22V/Lm=23.6µH 角落运行结果能量不守恒（eff 104.6%），判为**该次运行无效**，不作通过结论。 |
| 下游全链路（Boost+Buck 开关级） | **6 个稳态工作点 6/6 PASS**（0.5/5/12/24/36/55V，Vout 误差 ≤0.06%，Vboost 65.00±0.01V，Vout 纹波 2.4–8.8mV，Vboost 纹波 82–340mVpp，效率 0.5V 29%／5V 79.6%／12V 88.5%／24V 93.1%／36V 93.3%／55V 93.1%）；**软启动 12V/0.9A、5V/1A PASS**（过冲 17mV/11mV）；**24V 0.2→0.65A 负载阶跃 PASS**（±9mV）；**5V 启动到 55V FAIL**：Vout 过冲到 57.84V 触发 57.9V OVP 锁存、输出跌回 11.7V（余量仅 ~60mV）。 |
| 保护 | HW OCP 1.16A 锁存 PASS（故障注入：I(Rsh) 峰值 2.32A，flt 锁存，PWM 关断，Vout→0）；Vout OVP 57.9V 锁存 PASS（Vset=59V 探针：峰值 58.99V，锁存后 40ms 内跌到 43.7V；过冲 1.09V 来自电感剩余能量）；Vboost 72V 锁存与 12V 轻载→满载阶跃（step12）未完成/未验证（见 §5）。 |

**总判定：反激隔离级（阻塞 1、2）不通过，暂不具备进入 PCB 布局的条件；下游 Boost+Buck 级功能与保护在开关级仿真中基本通过。**

## 2. 仿真文件与复现

| 文件 | 说明 |
|---|---|
| `models_v40.lib` | SS310（Is 2e-8, N 1.06, Rs 0.05Ω, Cjo 220pF, Bv 100V）、IRF540N VDMOS（Vto 3.3, Kp 22, Rd 45m, Rs 25m, Rb 5m → Rds(on)≈75mΩ@12V）、PC817 LED、DSET（锁存置位二极管） |
| `build_flyback.py` | 反激级网表生成器（参数：vin/iload/lm/tstop/cfg=frozen\|fixA\|fixB/rz/rztl/crecp） |
| `build_fullchain.py` | 下游 Boost+Buck 网表生成器（prebias 稳态/阶跃/保护工况；`prebias=False` 为完整软启） |
| `raw_reader.py` | LTspice 二进制 .raw 读取器（`plotwinsize=0`，UTF-16 头） |
| `run_fullchain.py` / `run_extra.py` / `run_startup.py` / `collect_results.py` | 批量运行、解析 `.meas`、汇总 `results_v40.json` |
| `cir/*.cir`, `cir/*.log` | 生成的网表与 LTspice 日志（原始 `.raw` 每例数百 MB，取完指标后删除；重跑脚本可再生成） |
| `results_v40.json`, `out/*.json` | 机器可读结果（flyback / fullchain / startup / verdicts / proposed_changes） |

复现：`python build_flyback.py --vin 24 --iload 0.892 --tstop 45m --name x --cfg fixA --rz 10000 --rztl 47000` 后 `LTspice.exe -b cir/x.cir`；全链路 `python run_fullchain.py`；反激/启动 `python run_extra.py`、`python run_startup.py`、`python collect_results.py`。

## 3. 模型与保真度（明确区分开关级 / 行为级）

**开关级（真实开关波形）**
- T1：耦合电感 Lp=Ls=Lm+Lk（k=Lm/(Lm+Lk)），Lm=27.8µH、Lk=0.14µH，Rser 35mΩ/34.5mΩ（副边两路并联）；辅助绕组未用（NC，未建模）。
- Q1/Q5/Q6：IRF540N VDMOS（含体二极管、Coss/Ciss/Cgd、Rd/Rs/Rb）；D1–D6、D_RCD：SS310；L1 220µH/0.32Ω、L2 1.0mH/0.25Ω（文中 0.15–0.3Ω 取中值）、L3 2.0mH/0.30Ω；C1 470µF/30mΩ、C2 220µF/0.10Ω+10µF、C3 220µF/0.10Ω+2×10µF+100nF；Rsh 0.05Ω、F2 0.10Ω、R_BLEED/R4/R5 等。
- 开关频率：反激 253kHz（UC3843 行为模型），下游 50kHz 锯齿 PWM。

**行为级（不是晶体管级 IC）**
- UC3843：时钟 50ns 脉冲 + 二极管/电容置位、CS 比较（tanh 平滑）复位、前沿消隐 150ns、CS RC 滤波 1k/100p（随冻结设计）、COMP→阈值 `Vth=clamp((Vcomp−1.4)/3,0,1.0)`、COMP 上拉 1mA 电流源（饱和 4.4V，误差放大器 VFB 接地）。**不含** UC3843 内部误差放大器频率响应、欠压锁定细节、驱动级图腾柱压降；Dmax 由最大 on 时间/周期决定（近 100%，无 96% 显式钳位）。
- TL431：行为跨导 `0.05·tanh(5·softplus(Vfb−2.495))`（平滑开启，0.5A/V，Ik≤50mA；无 1mA 最小阴极电流限制、无 2.5V 最小 V_KA 限制、无内部频响）；PC817：LED 二极管 + 光敏管 `I=CTR·I_LED·tanh(Vce/0.15)`，CTR=250%；C_TL 10n、C_COMP 10n、R_LED 4.7k、Rk 10MEG/Ck 47p（数值用极小漏电/杂散）。
- 下游控制器：**连续时间等效的 Type III**（零点/极点/K 与 `loop_params.json` 完全相同，K_eff 增益调度同固件公式，dff 前馈，CV/CC 平滑 min 选择，I_limit=min(Iset,1A,16W/Vout)，软启 0.4/0.5 V/ms，Boost 软启 ×18，Boost 守卫 Vboost<Vset+1.5V）；**不是** 10kHz 离散 IIR 位精确实现（在 fc≈1kHz 以下与双线性离散补偿器相差几个百分点，未含 1 拍延迟、DCM/burst 模式、轻载跳脉冲）。
- 故障锁存：二极管/电容置位节点 `flt`（OCP I(Rsh)>1.16A、OVP Vout>57.9V、Vboost>72V），BKIN=flt<2.5V 时同时封锁 Boost/Buck PWM。
- 隔离：原副边共用 SPICE 地（0）以便测量，T1 的 1500Vrms 隔离与安规未仿真；78M12 偏置用理想 12V 源，未计其耗散（实测 12V 电流≈0，行为门驱动电流小，真实 Qg 70nC×253kHz≈18mA→78M12 约 0.3W，需另行核算）。

## 4. 反激隔离级结果（`out/extra_results.json`、`results_v40.json`）

| 工况 | 配置 | Vbus 均值/范围 | fsw | D | Ipk 原边 | Vds 峰 | P_RCD | 效率 | 判定 |
|---|---|---|---|---|---|---|---|---|---|
| 24V, 0.892A, 2ms | **frozen**（REC_P 无电容） | 0.81V（0.54–1.09V，不上升） | 253.0k | 0.449 | 3.44A | **159.1V** | **6.05W** | 2.1% | **FAIL** |
| 24V, 0.892A, 2ms | fixA（仅加 C_RECP 100µF） | 上升中（2ms 时 6.86V） | 252.0k | 0.334 | 3.40A | 49.3V | 0.42W | — | 启动正常 |
| 24V, 0A, 30ms | fixA + C_RECP + Rztl 47k + Rz 10k（fixC） | **21.170V**（21.137–21.205，pp 69mV） | 252.8k | 0.233 | 0.40A | 58.6V | 0.208W | —（空载） | 闭环稳定 PASS（仅空载） |
| 24V, 0.892A（18.9W）, 45ms | fixC | 均值 21.00V，**20.37–21.63V（pp 1.26V）**，COMP 0.18–4.39V 满摆（持续极限环） | 252.8k | 0.445 | 3.40A | 61.1V | 0.712W | 81.3% | **FAIL（闭环振荡）** |
| 22V, Lm=23.6µH, 0.892A, 45ms | fixC | 21.2097V（pp 0.6mV） | 252.8k | 0.450 | **3.91A** | 58.9V | 0.895W | 104.6%（不物理） | **FAIL/无效** |

说明：
1. **frozen 的机理已用 `C_RECP` 对照验证**：加 100µF 到 REC_P（π 型滤波）后同一网表立即正常转换（开关波形、Vds、Vbus 上升均正常）。物理原因是副边整流电流必须等于 L1 电流（KCL），关断瞬间的电流差无可去之处，只能抬高 REC_P 电压并经变压器反射，由原边 RCD 吸收。
2. **Ipk 3.40A vs 3.33A 限流**：+2%，来自 CS 滤波（1k/100p，τ=100ns）与锁存/栅极延迟，属正常量级，但已占 Isat(3.7A) 的 92%（设计文档按 2.91A/79% 估算偏乐观，因为未计 CS 滤波与 CCM 谷值）。18.9W 时 CCM 谷值约 1.7A，需注意磁饱和余量。
3. **RCD 耗散 0.71W**（设计估算 0.15W，约 4.7 倍）；4×4.7k/1W 总额定 4W，单颗 0.18W，热上可行，但应实测钳位波形/温度。
4. **22V/Lm_min 角落运行**出现 Ipk 3.91A 且输入功率 < 输出功率（eff 104.6%），物理上不可能，说明该次运行未进入正确稳态或存在模型/数值问题，**不采信该次结果**，22V 角落的限流与磁饱和余量**未验证**（需重新跑并检查 CS 波形与输入功率）。
5. 混合反馈的振荡：不加补偿时（fixA，C_COMP 直接接地）在 24V/0.892A 出现约 200Hz、Vbus 20.45–21.72V、COMP 0.13–4.39V 的极限环；加 Rz=4.7k 仍振荡；加 Rztl=47k+Rz=10k 后仍为持续极限环（周期数 ms）。线性化环路分析（本文档分析脚本未入库，结论供参考）显示未补偿时穿越≈1.15kHz、相位裕度≈−80°，C_TL/COMP 双积分是根因；Rztl=47k/Rz=10k 在线性模型下预测 fc≈3.4kHz/PM≈85°，但开关级仿真仍振荡，说明小信号线性模型遗漏了非线性（COMP 电流源在 4.2–4.4V 的饱和电阻、TL431 软开启、DCM/CCM 切换等），**必须实测迭代补偿**。

## 5. 下游 Boost+Buck 全链路（开关级，50kHz；`fullchain_results.json`、`startup_results.json`）

**稳态（REC_P 修正后的等效母线 21.2V；预置 Vboost=65V/Vout 后跑 40ms，取最后 10ms 统计）**

| 工况 | Vset | Vout 均值 | Vboost 均值 | Iload | Vout 纹波(pp) | Vboost 纹波(pp) | I(L3) 峰 | I(L2) 峰 | Vsw 峰(Buck/Boost) | 效率 | 判定 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| st_0p5 | 0.5V | 0.500V | 65.001V | 0.833A | 3.2mV | 82mV | 0.89A | 0.64A | 65.0V | 29.1% | PASS（F2 0.1Ω 在环外，负载 0.833A@0.42V；29% 为 0.5V 低压输出固有） |
| st_5 | 5V | 4.9995V | 65.004V | 0.980A | 2.4mV | 169mV | 1.04A | 1.17A | 65.0V | 79.6% | PASS |
| st_12 | 12V | 11.9986V | 65.001V | 0.992A | 7.8mV | 340mV | 1.09A | 1.68A | 65.07V | 88.5% | PASS |
| st_24 | 24V | 23.9949V | 65.000V | 0.665A | 3.9mV | 257mV | 0.76A | 1.78A | 65.07V | 93.1% | PASS（16W） |
| st_36 | 36V | 35.9867V | 64.999V | 0.444A | 4.3mV | 259mV | 0.50A | 1.76A | 65.10V | 93.3% | PASS（16W） |
| st_55 | 55V | 54.9688V | 65.001V | 0.291A | 8.8mV | 251mV | 0.33A | 1.82A | 65.13V | 93.1% | PASS（16W） |

- Vsw 峰值 65.1V：Boost SW=Vout+Vf≈65.6V（在 100V MOSFET 的 80% 降额 80V 以内）；Buck SW 谷值 −0.55V（D6 导通）。
- 0.5V 工况 V_out=0.5V 调压在采样点成立；F2 压降使 J2 端仅约 0.42V（固件 ECO-007 的 0.10Ω 压降前馈补偿未在本次仿真中实现）。
- 效率为 Vbus(21.2V) 输入到 Vout（Rsh 前）输出，不含反激；Boost+Buck 合计 88–93% 合理。

**启动（无预置，完整软启斜坡：Boost 0.4V/ms 到 65V、Buck 0.5V/ms；VBUS 预充 21.2V；250ms）**

| 工况 | Vout 终值(末10ms) | Vboost 终值 | Vout 峰值 | 90% 建立时间 | 故障锁存 | 判定 |
|---|---|---|---|---|---|---|
| start_5v_1A | 4.999V | 64.99V | 5.011V（+11mV） | 9.0ms | 无 | PASS |
| start_12v_0p9A | 12.000V | 65.00V | 12.017V（+17mV） | 21.6ms | 无 | PASS |
| start_55v_0p27A | **13.04V（跌回）** | 64.16V | **57.84V** | 130.2ms | **flt=10.1V（锁存，flt_end 4.7V）** | **FAIL** |

55V 启动失败：Vout 追踪斜坡到 55V 过程中过冲到 57.84V（+2.84V，因 Vboost 软启滞后/Buck 饱和后追赶），触发 57.9V OVP 比较器锁存（tanh 阈值实际约 57.86V 起跳），PWM 封锁，Vout 在剩余时间内经负载跌到 11.7V。**55V 设定点的启动过冲与 57.9V 硬件 OVP 阈值无有效余量**（仅 ~60mV）。建议：55V 启动改用更慢的 Buck 参考斜坡/降低软启末段斜率或在 RUN 内限制 Buck 占空比斜率，或把 Vout OVP 门槛/滤波按固件“min(Vset+2V,58V)+连续2次”实现（本仿真用瞬时 57.9V 比较器，比固件的 2 次计数更严）。

**负载阶跃**（预置稳态，t=20ms 阶跃）
- step24（24V，0.2→0.65A）：阶跃前 24.000V，阶跃后窗口最小 23.992V、最大 24.001V（偏差 ≤8mV），末值 23.998V；I(L3) 0.299→0.690A；效率 92.5%。**PASS**
- step12（12V，0.1→0.95A）：**未完成**。0.1A 轻载时 Buck 处于 DCM/断续，连续补偿器模型出现数值刚性（LTspice 日志为空/运行挂起>2.5 分钟）；另 Ilim=1.0A 与 12V/1A 满载重合，CV/CC 选择在边界上。该工况**未验证**（需改用电阻负载+更小步长或实现固件 burst/DCM 行为后重跑）。

## 6. 保护工况

| 测试 | 方法 | 结果 | 判定 |
|---|---|---|---|
| HW OCP 1.16A → BKIN 锁存 | 5V 设定，R=2Ω，把 CC 限流强制为 3A（模拟 CC 失效） | I(Rsh) 峰值 2.32A；`flt` 锁存（flt_end 23.7kV，远>2.5V）；Buck/Boost PWM 封锁；Vout 终值 0V；Boost 输出由 22k 缓慢泄放（64.55V） | PASS |
| Vout OVP 57.9V → BKIN 锁存 | Vset=59V（高于 OVP），R=590Ω | Vout 峰 58.99V（超过 57.9V 1.09V 来自 L3 剩余能量）；flt 锁存；40ms 时 Vout 跌至 43.75V（经负载泄放，C3 230µF×0.1A 约 1.4V/ms 量级，实际较慢）；PWM 已封锁 | PASS（注意过冲 1.09V，Vds 峰值 65.7V 仍 <80V） |
| Vboost OVP 72V 锁存 | 未单独运行（同一 flt 比较器已包含 72V 支路） | — | 未验证 |
| 反激逐周期限流 3.33A | 反激满载/启动 | Ipk 3.40A（+2%，CS 滤波/锁存延迟所致），22V 角落出现 3.91A（该次运行无效） | 部分通过 |
| Vds ≤80V（全工况） | 反激 Vds/Boost SW/Buck SW | 修正 REC_P 后：反激 49–61V；Boost SW≤65.7V；Buck SW≤65.7V；**冻结输出级 159V 超限** | 冻结 FAIL；修正后 PASS |

## 7. 偏差、局限与未验证项

1. **模型局限**：TL431/PC817/UC3843 为行为模型（参数、频响、最小电流/电压限制未全建模；CTR 250% 为假设，实测 50–600% 会明显改变环路增益）；下游控制器为连续时间 Type III 等效而非 10kHz 位精确离散实现，无 1 拍延迟、无轻载 burst/FCCM、DCM 未专门处理。
2. **反激环路**：仅验证了 24V 空载与满载（18.9W）、22V/Lm_min 一个角落；未跑 26V、5W/10W/16.7W 等其余负载点（因闭环振荡，先解决补偿再扫）。极限环的精确频率/幅度对模型（CTR、COMP 源电流、TL431 gm）敏感，但“双积分结构→需要重新补偿”的机理是拓扑性的。
3. **反激限流**：Ipk 3.40A 已接近 Isat 3.7A（92%），比设计文档的 2.91A（79%）高；建议复核 CS 滤波时间常数（1k/100p）与最小 on 时间/前沿消隐，或接受并实测温升。
4. **效率**：反激 81.3%（24V/18.9W）不含 78M12 偏置与门极驱动（本模型门极电流远小于真实 Qg 70nC，真实驱动损耗约 0.2–0.3W，应计入总效率）；全链路效率未含反激级。
5. **未完成**：step12 阶跃、Vboost 72V OVP、26V 输入与其余反激负载点、Boost 软启 handoff（×18→×1）瞬态细节、burst/轻载模式。
6. 由于转换器行为模型含有理想比较器/平滑 tanh 切换，个别工况（轻载 DCM、CV/CC 边界）出现 LTspice 步长刚性问题；这些均如实标为“未验证/无效”，未用结果替代。

## 8. 建议修改（不静默改动冻结值；均需 ECO + 复跑本仿真）

| # | 位置 | 建议 | 依据 |
|---|---|---|---|
| **P1（阻塞）** | 反激副边输出滤波 | 在 REC_P 增加 100µF/35V 电容（π 滤波：C_RECP→L1→C1），或把 C1 470µF 移至 REC_P、VBUS 端增加 ≥22µF/50V 陶瓷电容 | frozen：Vbus 0.8V、P_RCD 6.05W、Vds 159V；加 C_RECP 后 Vds 49–61V、可正常转换、效率 81.3% |
| **P2（阻塞）** | TL431/PC817/COMP 补偿 | 重新设计隔离反馈补偿（不是单加一个电阻即可）：例如 C_TL 串电阻 + C_COMP 串电阻构成零极点、或 COMP 加外接上拉电阻网络把 COMP 积分器改成比例+积分；需在 22–26V、0–18.9W 全范围复跑并留 ≥45° 相位裕度 | 未补偿：fc≈1.15kHz、PM≈−80°，实测 200Hz 极限环 Vbus 20.45–21.72V；Rz=4.7k 仍振荡；Rztl=47k+Rz=10k 仍振荡（空载稳定） |
| **P3（检查）** | RCD 钳位 | 核对 R_RCD 4×4.7k/1W 热：实测耗散 0.71W@18.9W（设计估算 0.15W）；确认 Vds 峰值 61V 与钳位波形 | `P_RCD=mean((V(clamp)-VIN)^2/1175)` |
| **P4（重要）** | 55V 启动 vs OVP | 55V 启动过冲到 57.84V，紧贴 57.9V 硬件 OVP：降低 55V 软启斜率/限制 Buck 占空比变化率，或按固件“Vset+2V（≤58V）连续 2 次 + 2V 过冲封波”实现硬件阈值并留 ≥1V 余量 | start_55v：flt 锁存、Vout 崩回 11.7V；10 个稳态点全部通过说明稳态无问题 |
| **P5（复核）** | 反激限流/Isat 余量 | 复核 CS 滤波（1k/100p）与锁存延迟导致的 Ipk 过冲（3.33→3.40A，+2%），及 22V/Lm_min 角落（本次运行无效）；确保 Ipk ≤80% Isat（2.96A）需要重新评估 Rcs（0.30Ω→n 更大）或减小 CS 滤波时间常数 | Ipk 3.40A=102% 限流、92% Isat |
| **P6（低）** | 0.5V 输出 | 0.5V/1A 点实际 J2 端为 0.42V/0.83A（F2 0.1Ω 在反馈环外且固件压降补偿未建模），效率 29%；属预期但需在固件/指标上确认 | st_0p5 |

## 9. 结果文件索引

- `tools/sim/ltspice/results_v40.json`：合并结果（`flyback`、`fullchain`、`startup`、`fullchain_steady_table`、`startup_table`、`verdicts`、`proposed_changes`）
- `tools/sim/ltspice/out/fullchain_results.json`、`extra_results.json`、`startup_results.json`：分项原始数据
- `tools/sim/ltspice/cir/*.log`：每例的 LTspice 日志与 `.meas` 数值
- `tools/sim/ltspice/cir/*.cir`：生成的网表（可单独用 LTspice 打开复跑）
