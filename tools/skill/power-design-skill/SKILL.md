---
name: power-design-skill
description: >-
  电源设计 AI 助手（24V 隔离宽输出数控电源 v1.6 基线）。给自然语言/结构化规格，
  用可测试脚本完成参数计算、依赖图与改规格影响面、23 条规则校核（含改规格规则回归）、环路/系统/ECO-007 复算仿真；
  通过嘉立创 EDA CLI 真实生成/修改可编辑 .eprj3 工程并导出网表/DRC；输出 ECO 草案与复验清单。
  触发：电源设计、改规格、隔离 DC-DC、BOM/规则校验、嘉立创 EDA 工程生成。
version: "0.5.0"
---

# 电源设计 AI 助手 Skill（v0.5）

> 版本说明：**v0.5**（ECO-007 同步，2026-12-19）；前版 Skill（v0.4）（ECO-006 同步）、Skill（v0.3）（ECO-005 同步）。frontmatter `version: "0.5.0"` 与标题/正文/测试断言（`tests/test_skill.py`）一致。
> 对应赛项：嘉立创 EDA「AI 驱动硬件开发工具生态热身赛」· AI Agent 赛道。
> 基线：**v1.6**（ECO-001/002/003/004/005/006/007 均已生效；**ECO-007 见 `docs/ECO/ECO-007.md`（v1.5→v1.6 权威，含 §1.1 追加 E7-10 / §1.2 负责人裁定）**；前版 `ECO-006.md`（v1.4→v1.5）、`ECO-005.md`；评审关闭与下单前状态见 `docs/20-v1.4评审关闭与下单前状态.md`（v1.6 内容）；BOM v1.6 见 `hardware/bom/`）。
> 验收口径：`docs/验收表.md`（v1.6）——本文件所有"已通过/已完成"均可在其中找到证据路径；未完成项在 §已知限制 如实列出。**Round 4 条件签核**（R4-1/R4-2 SIGN-OFF WITH CONDITIONS；R4-3 器件 CONDITIONAL/PCB NO；条件项已闭环于 POLISH 批次；tag `order-ready-v1.6` 由负责人打）。

## v0.5 变更（ECO-007 同步，2026-12-19）

- **E7-01 TVS6**：由 33V/1W 齐纳 1SMA4752A（45.4V 浪涌下 VIN_U9 40.38–41.46V、Pz 6.6–8.4W，FAIL）改 **低钳位单向 TVS `SMAJ26A`（C283898，DOWO 东沃，SMA/DO-214AC；Vrwm 26V、Vbr 28.9–31.9V、Vc 42.1V@9.5A、400W；真实库件 `SMAJ26A_C283898`，1=K→`VIN_U9`、2=A→`PGND`）**；自洽钳位 `I=(45.4−V)/22Ω`、`V=Vbr+Rd·I`（Rd≈1.347Ω）→ 45.4V 时 **VIN_U9=29.852–32.679V ≤35V（余量 2.32V）**，P_R9 7.36–10.99W、P_TVS6 18.9–21.1W 脉冲；正常 26.4V 不导通（VIN_U9 25.74–26.07V < Vbr_min 28.9V）；持续过压故障仍归 R-09（瞬态设计）。
- **E7-02 F2 回退反馈点之后**：恢复 `VOUT_TERM`、删除 `VOUT_PRE`：`VOUT_F`={L3-2,C3-1,C3B-1,C3C-1,C3D-1,Rsh-1,U7-8}（电压反馈点）、`VOUT`={Rsh-2,U7-1,R1-1,R5-1,**F2-1**}、`VOUT_TERM`={**F2-2**,J2-1}；F2 料号不变 **2920L200/60GR（C49326266）**；脱扣只隔离 J2、反馈环仍闭合、Buck 维持 VOUT 设定、无高压台阶（旧 v1.5 在环内：脱扣→占空比 0.95→5ms 内 `VOUT_PRE` 充至 101.8V/15.1A，反事实见 `eco007_report.md` §2.4）。
- **E7-03 PTC 压降补偿**：固件 `vref_comp = vref + min(Iout×0.10Ω, 150mV)`（`BUCK_PTC_COMP_MOHM=100`、`BUCK_PTC_COMP_MAX_MV=150`，仅 CV 电压环：误差/前馈/burst 中心/过冲封波阈值；保护/OVP/CC/状态仍用原 vref/vset）；残差（实阻 0.02–0.12Ω 相对 0.10Ω）**1A +80/−20mV、0.45A +36/−9mV（R-14）**；精度口径（J2 端）**≥5V 档 ±(1%+80mV)、0.5–5V 档 ±(1%+100mV)**。
- **E7-04 LOFC 收紧**：**0x0C `LOOP_OPEN`**：`BUCK_SOFT`（`Vref≥90%×Vset`）或 `RUN` 中，Buck 占空比 ≥0.90（`APP_LOOP_OPEN_DUTY_Q16=58982`）或 burst 激活，且 **`Vout<0.25×Vref`（`APP_LOOP_OPEN_VOUT_DIV=4`）连续 2 tick（`APP_LOOP_OPEN_COUNT=2`，0.2 ms）** → 全关锁存；**仅作反馈开路后备（Rsh 开路/反馈分压断线；R-13：0.2ms 内 L3 峰流 12V/1A 5.3A、5V/1A 5.9A、0.5V/1A 6.3A、55V/0.45A 1.0A，双故障，EVT 不主动注入）；F2 脱扣（环外）不触发 LOFC**。
- **E7-05 硬件 Vout OVP + 0x0D**：新增 **R10=1.74kΩ ±1% 0805（C17395）/ R11=10kΩ ±1% 0805（C17414）**，新网 **`OVP_REF`={R10-2,R11-1,U8-6}**（2.811V → 阈值 **57.9V**，±1% 最坏 **56.8–59.1V**）；**`U8-5(2IN+)=VOUT_ADC`、`U8-7(2OUT)=BKIN`**（与 U8-1 开漏线与）；U8-5/6 移出 GND，U8-7 不再 NC（NC 29→28）；固件 BKIN 分支：最近 tick `Vout>56V`（`APP_HW_OVP_VOUT_MV=56000`）→ **`FAULT 0x0D HW_OVP`**，否则 `0x01 HW_OCP`。
- **E7-06/E7-07**：板框 **160×110mm**（4 层 1.6mm 1oz；全板 17.6k mm²、需求 ≈12.3k=**70%**；次级区 110×90=9.9k、需求 ≈8.5k=**86%**；PCB 5 片/套估 **¥130–200** 另计；BASE1 160×110×3mm ¥12–35；ENCL1 适配 160×110 ¥15–35）；F2 降额四档 **25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A**（旧“85℃≈1.1A”作废；≤60℃ 环温/连续 1A 需注意，R-10）。
- **E7-08/E7-09/E7-10 + §1.1/§1.2**：文档勘误（TVS6 用动态电阻自洽口径不再写“≤34.65V”；TVS1 备注 C178227；C0/C2C3 库存以商城页为准；C_DC Irms 下单前规格书截图核对 0.74A rms@50kHz）；**CV 过冲封波**：`Vout>vref_comp+300mV`（`BUCK_OVERSHOOT_GUARD_MV`）立即 duty=0、`<+100mV`（`BUCK_OVERSHOOT_RELEASE_MV`）释放（回差 200mV；CC 不生效）；`eco007_report.md`：F2 开路 12V/1A 峰 **12.758V（+0.758V）**、55V/0.45A 峰 **55.426V（+0.426V）**，duty max 0.1954/0.8836、iL 1.045/0.483A、不触软 OVP（14V/57V）/FAULT/LOFC；严格 +0.6V 目标 12V FAIL → **§1.2 负责人裁定判据修订为“F2 开路峰 ≤Vset+0.8V 且不触 OVP/FAULT”**（阈值保持 300/100mV；200mV 灵敏度 12V +0.3675V 仅记录）；恢复 F2 0→1A 跌落 1.559/1.182V 属既有带宽限制（记录不入判据）。
- **v1.6 权威数字**：EDA **139 器件 / 74 网 / 361 引脚连接**，verify **64/64** 关键网 pass，DRC **0 error / 5 warn**（ATTRMATCHCODE 4 组 30+30+30+6=**96 件** + CHECKFLOATPIN **28 脚** NC；NETOBJECTONGRID=0；0 单脚网；`netlist_diff_v15_v16.json` pass / `eco007_connectivity_proof=true`）；**BOM v1.6：81 行 / 213 件**（LCSC 真实编号 68 行 + 13 行外购/自绕/DNP；C99=0；DNP 4 行/30 位；自检 **43/43 PASS**；预算 **¥259.59–446.35** ≤¥500，余量 ¥53.65；含 MOQ+备件 ¥307.59–534.35；全口径含 PCB（160×110 ¥130–200）/运费（¥40–75）**¥429.59–721.35**，含选配外壳 ¥444.59–756.35；A 可先购 177 件 ¥116.99–190.15；B 25 件 ¥17.60–44.20；C 自绕 ¥125–212，整包明细 ¥144–227；EDA↔BOM LCSC **139/139**；`lcsc_sync={total:139,matched:114,replaced_from_lib:16,placeholder:9}`）；**`app_ctrl_params.h` 77 宏**（旧 73 值不变 + E7-03/E7-10 四宏）；**固件主机测试 431 项**（core 25 + app_logic 318 + bsp_logic 88）；`sim_loops` Bode 65/65 + 时域 13/13；容差 Buck 48/48（8 角 `pass_fc460`）、Boost 192/192；`eco007_report.md`（TVS6/F2 开路/PTC/LOFC 复算 + 旧拓扑反事实）；D1–D4/ECO-005/ECO-006 数值逐项不变；**Skill 版本 v0.5**（`test_skill.py` 8 项断言含版本 `0.5.0`/`Skill（v0.5）`、规则数 23、规则回归）。
- **v0.4 摘要（ECO-006）**：E6-01…E6-10（TVS6 齐纳 1SMA4752A —— 已由 E7-01 取代；LOFC 0x0C 5ms —— 已由 E7-04 收紧；RUN 无限 slew 沿用；EDA↔BOM 137/137；J1/J2 插头 DORABO C430453；C8 C89632；C_DC KEMET C3775356；板框 150×100 —— 已由 E7-06 取代；`last_run.log` 入仓、SVG 4 个独立文件）。
- **v0.3 摘要（ECO-005）**：E5-01…E5-46（IR2110 SD=GND、U4 VDD1=3V3、U8 VCC=5V_SEC、D13+RQ8GS 10k、RQ7G 10k、C_BKIN 100pF、C8 10µF/50V 1206、T1 隔直 C_DC+R_DC、TVS1 SMBJ28A、R8 4.3k、J3 NC、DMA 链接、K×18 冻结 65V、burst EMA、守卫 `max(Vbref,Vbset)`、案例 3 规则回归）；详见 `docs/ECO/ECO-005.md`。

## 什么时候用

- 用户给出电源规格（Vin / Vout / Iout / 隔离 / 保护 / 显示）要出方案、参数、BOM、工程；
- 已有设计要**改规格**（例：`Iout_max 1.0→0.5A`、`Vout_max 55→36V`），需要只改受影响部分并出 ECO；
- 需要校验设计规则（变压器饱和、耐压降额、电感电流、ADC 量程、OCP 窗口，共 23 条）；
- 需要核对环路/启动/轻载/保护策略（Type III 系数、增益调度、burst/软启/守卫/LOFC/slew/PTC 补偿/过冲封波/硬件 OVP 参数）；
- 需要用嘉立创 EDA CLI 真实生成/检查 `.eprj3` 工程与网表（器件库按 `LCSC_MAP` 对齐，确保 EDA 导出 BOM 与 BOM v1.6 一致）。

## 硬规则（不可绕过）

1. **关键数字必须由脚本算**（`tools/calc/power_calc.py`），模型不得口算/编造参数。
2. **工程必须真实调用嘉立创 EDA CLI**（`lceda-pro`）读写 `.eprj3`，保留命令/日志/导出物；不得用预设结果冒充。
3. **改规格先锁约束**：改 `spec` 后先跑 `change_spec.py` 出依赖图影响面与 ECO 草案；**“约束校验 PASS”只表示规格范围/联锁合法，是否可放行以 `rule_check.run_rules` 对变更后 spec 的规则回归为准**（`rule_failures` 必须修复或经 ECO 豁免），再动工程/BOM。
4. **风险如实标注**：§已知限制 中的条目（12V/1.0A 冷启不支持、Buck 8 容差角 `pass_fc460` 豁免、Boost 25W 均值 −0.22V、**R-12 Boost 1.0–1.5W 静区**、**R-13 反馈极端单点开路峰流**、**R-14 PTC 补偿残差**、案例 3 iout 变体 OCP 规则失败、HAL 未 ARM 编译、EDA 9 位占位符号、R-09/R-10/R-11）不得声称已解决；改参数/策略一律走 ECO。
5. 下单/付款/打板由人确认；Skill 只生成清单与检查（当前**无 PCB 布局/Gerber**，只有 `docs/19` 摆放约束；板框已定 **160×110mm**）。
6. **不编造实测/对比结果**：打样实测、多模型对比未运行前，只能写"未运行/待做"（见 `docs/多模型对比模板.md`）；**Round 4 条件签核（条件项已闭环于 POLISH 批次，tag 由负责人打）；未实测/对比项仍只能写未运行/待做**。

## 环境

- Python 3.13（numpy/scipy/matplotlib 仅 `tools/sim` 需要；calc/skill/bom 脚本纯标准库）
- 嘉立创 EDA 专业版客户端 v4.1.70+（本机实测 v4.1.128，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`）；
  CLI 通过本地 bridge 与编辑器会话通信；无头会话：`lceda-pro open --path <.eprj3> --headless true`。
- `lceda-pro --search <kw>` / `doc api --class-name ... --method-name ...` 是权威接口说明。
- 固件主机测试：MinGW gcc（`tools/test/run_all.sh` 相对仓库根定位，`AI_EDA_PY`/`AI_EDA_GCC` 可覆盖；默认值为本机示例路径）。**ARM 工具链（`arm-none-eabi-gcc` + STM32CubeF1 HAL）本机缺失**。

## 工作流与命令

```
规格
  ├─ 1) 参数计算      python tools/calc/power_calc.py --check && python tools/calc/power_calc.py
  │                   python -m unittest discover -s tools/calc -p "test_*.py"      （7 项）
  ├─ 2) 规则校验      python tools/skill/power-design-skill/scripts/rule_check.py    （23 条，基线 23/23 PASS）
  │                   python -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"（8 项）
  ├─ 3) 改规格影响面  python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=36 --tag case3_vout_36V
  │                   （同时调用 rule_check.run_rules 做规则回归 → impact.json 的 rule_pass/rule_failures）
  ├─ 4) 仿真/系数     python tools/sim/sim_loops.py ; python tools/sim/sim_system.py ; python tools/sim/sim_eco006.py ; python tools/sim/sim_eco007.py ; python tools/sim/gen_fw_params.py
  ├─ 5) EDA 工程      lceda-pro open --path ... ; invoke --code-file ... （Source API；器件库按 LCSC_MAP v1.6 对齐）
  ├─ 6) ECO / 报告    docs/ECO/、tools/sim/out/{eco003_report.md,eco005_vbus_recheck.md,eco006_report.md,eco007_report.md,system_report.md}、cases/<tag>/impact.md
  └─ 7) 全量回归      bash tools/test/run_all.sh        （期望输出 RESULT: ALL_PASS；日志 tools/test/last_run.log，431 checks）
```

## v1.6 控制策略与环路参数（ECO-003 生效值；ECO-005/006/007 未改环路零极点/增益调度）

**来源**：`docs/ECO/ECO-003.md`、`ECO-005.md`、`ECO-006.md`、`ECO-007.md`；系数落盘 `tools/sim/out/loop_params.json`、`loop_params_discrete.json` → 生成 `firmware/app/app_ctrl_params.h`（`tools/sim/gen_fw_params.py`，勿手改；状态注“v1.6 基线”；共 **77 个宏**——旧 73 值不变 + ECO-007 四宏 `BUCK_PTC_COMP_MOHM=100`/`BUCK_PTC_COMP_MAX_MV=150`/`BUCK_OVERSHOOT_GUARD_MV=300`/`BUCK_OVERSHOOT_RELEASE_MV=100`；含未被引用的保留/信息性宏，修改前核对引用）。验证报告 `tools/sim/out/{eco003_report.md, eco005_vbus_recheck.md, eco006_report.md, eco007_report.md}`。

**ECO-005 隔直电容复核（v1.4）**：T1 原边串 `C_DC1∥C_DC2`（2×4.7µF/63V 薄膜并，9.4µF，Xc≈0.34Ω@50kHz；实料 KEMET R60DN44705030J C3775356，P=22.5mm）+`R_DC` 100k → Vbus 满载 ≈21.1V@24V / 19.2V@22V / 23.1V@26V；复核 PASS（Dmax 0.675/0.705/0.645<0.88；UVLO 余量 ≥1.7V；25W iL 峰值最差 1.87A<2.0A；Boost 轻载软启峰值 66.347V、回稳 167.6ms）。D1–D4 历史结论对 v1.6 仍有效。

### 1) Type III 环路系数（10kHz 控制，Ts=100µs）

| 环 | fz1 / fz2 (Hz) | fp1 / fp2 (Hz) | K_nom | 标称表现 |
|---|---|---|---|---|
| Buck 电压环 | **100.70 / 149.95** | **25000 / 80000** | **5.2811** | fc 336.7Hz（R=25Ω），PM 53.7°，GM 17.5dB |
| Boost 电压环 | **51.73 / 206.46** | **7913 / 22077** | **1.2785** | fc 144.2Hz，PM 50.6°，GM 27.68dB |

**增益调度公式**（误差先乘 `K_eff` 再进单位增益离散 biquad）：
- Buck：`K_eff = K_nom × (65.0 / Vboost_meas)`
- Boost：`K_eff = K_nom × (Vbus_meas / 21.5) × (65.0 / Vboost_ref)^2`

**容差矩阵**（±20% L/C、ESR/DCR +50%、延迟 +30%）：
- Buck 48 工况：单穿越 **48/48**、PM≥40° 48/48、PMmin **40.6°**、GMmin **12.53dB**、fc 235.6–459.9Hz。**豁免**：8 个角（L−20%/C−20%/延迟+30%，Vg 35/65V × R 25/121Ω）fc 455–460Hz（超 450Hz 目标 ≤2.2%，PM≥45.5°）记 `pass_fc460`，R-04。
- Boost **192 工况**（Vbus 19.76/21.5/21.1/19.2V × Vout 30/45/65V × 25/6.25W × 8 角；21.1/19.2 为 ECO-005 新增行）：单穿越 **192/192**、PMmin **41.9°**、GMmin **9.61dB**、fc 104.1–519.5Hz。
- `sim_loops.py`：**65/65 Bode + 13/13 时域 PASS**（Buck 17 Bode + 6 阶跃；Boost 48 Bode（Vbus 21.5/19.76/21.1/19.2V）+ 7 阶跃）。
- ECO-007 的 PTC 补偿（环外 DC 前馈）与过冲封波（非线性外挂）不改零极点/K/调度，复跑数值不变。
- 观察项：26V 输入（Vbus 23.1V）在 30V/25W 全最坏角有 3 处低漂移小穿越（PM≥55°、GM 8.61dB 合格），EVT/后续 ECO 复核。

### 2) 启动 / 轻载 / 保护策略（ECO-003 D1–D4 + ECO-005 + ECO-006 + ECO-007）

| 项 | 生效策略（宏名见 `app_ctrl_params.h`/`app_logic.h`） | 仿真/测试结果 |
|---|---|---|
| **D1 Buck 轻载/空载 burst** | 纯固件滞回，**HYS=33mV**（±2.0LSB）；`i_load_est`（Iout 采样 EMA τ=5ms）`<40mA` 进 burst、`>60mA` 回 Type III；进入先暂停；自适应脉冲 `dp=min(dff, sqrt(i_tgt/kc))`，`i_tgt=max(2·i_load_est, 5mA)`，L=2.2mH/TSW=20µs→220Ω 系数；整数 `isqrt_u64`；v1.6：中心/滞回比较用 `vref_comp`，`buck_ovs_suspend=1` 时抑制脉冲 | 空载过冲 39.5–45.6mV、回稳 2.8–108ms、稳态纹波 **69.5–84.2mVpp**（≤100mVpp）；12V 空载→0.1A 最大偏差 0.548V；过冲封波默认启用后数值不变 |
| **D2 Buck 满载启动** | 软启限流 **`min(Iset, 0.8A, 25W/Vout)`**（`BUCK_SOFT_ILIM_MA=800`）、Vref 斜坡 **0.5V/ms**、超时 500ms；CC 增量 PI（Kp=0.15、Ki=300/s）+ 冻结电压环 + 退出无扰 | 55V/0.45A：过冲 −0.097V、回稳 153.6ms、iLpk 0.59A；**边界：12V/1.0A 冷启动不可达（停在 9.58V，走 `BUCK_FAIL` 0x08，不误触 LOFC，R-03）** |
| **D3 容差重构** | 上表系数写入 `loop_params*.json` 与 `app_ctrl_params.h` | Buck 48/48、Boost 192/192、`sim_loops` 65+13 全过 |
| **D4 Boost 软启/轻载** | 软启增益 **`K×18`（冻结 65V 参考 `ps_boost_k_q16(Vbus,65000)`）**；`|Vboost−Vset|<300mV` 连续 **10ms** → 切回 `K_nom`（仍 BOOST_SOFT）；再 `Vboost≥Vset−1.5V` 稳定 10ms → BUCK_SOFT；守卫基准 `max(Vbref,Vbset)` +1.5V 立即封 Boost 脉冲（回差 0.2V；绝对 72V 仍锁存 FAULT）；轻载 burst：`p_est<1.0W` 进 / `>1.5W` 出，滞回 ±300mV，`p_tgt=clamp(2·p_est, 0.35, 2.0)W`，`p_inst ≈ Vboost²/22kΩ（R4 泄放）+Vout×Iout`，`p_est` EMA τ=2ms | 空载峰值 66.339V、回稳 158.3ms；burst 64.705–65.326V（621mVpp，≈22.4Hz）；25W iLpk 1.61A（Vbus 19.2V 复核 1.87A）；guard-on 峰值 66.577V（过冲 +77mV）；ECO-005 复核 21.1/19.2V 峰值 66.340/66.347V |
| **E6-03 slew（v1.5，沿用）** | **slew 仅软启期**：Boost `BOOST_DUTY_SLEW_Q16=328`（0.005/100µs，仅 BOOST_SOFT 交接前 `soft_gain=1`）；Buck `BUCK_DUTY_SLEW_Q16=1311`（0.02/100µs，仅 BUCK_SOFT）；**RUN 直接跟随目标**（与 sim `if not soft: d=d_cmd` 一致） | **`eco006_report.md`（同开关级模型）**：修复后核心 light↔25W **4/4 PASS**（@21.5V 63.281V/iL 1.699A/恢复 11.3ms；@19.2V 63.006V/1.944A/13.2ms；25W→轻 iL 1.311/1.473A，守卫封波 4.14/4.45ms）；反事实（恒 slew）**2/4 FAIL**（light→25W 56.048V/6.585A @21.5V、55.943V/6.911A @19.2V，≡R2R-02）；固件 `test_slew_soft_only` 10 断言；**残余 R-12**（1.0–1.5W 静区：1.2W→25W 51.19V/2.203A/43.9ms、25W→1.2W 430.7ms，v1.6 不改） |
| **E7-04 LOFC（v1.6）** | `APP_FLT_LOOP_OPEN=0x0C LOOP_OPEN`：`BUCK_SOFT`（`Vref≥90%×Vset`）或 `RUN` 中，Buck 占空比 ≥0.90（`APP_LOOP_OPEN_DUTY_Q16=58982`）或 burst 激活，且 **`Vout<0.25×Vref`（`APP_LOOP_OPEN_VOUT_DIV=4`）连续 2 tick（`APP_LOOP_OPEN_COUNT=2`，0.2ms）** → 全关 Buck/Boost/逆变/PB14/MOE 并锁存；条件解除清零；`BUCK_SOFT` 优先于 500ms `BUCK_FAIL`；**仅反馈开路后备；F2 脱扣不触发** | 固件 `test_app_logic.c` 更新 16+21 条 LOFC 断言 + 边界（12V/1A、55V/0.45A、空载 burst 均第 1 tick 不触、第 2 tick 触发；`0.25×Vref` 3000mV 不触/2999mV 触；冷启 9.58V 走 BUCK_FAIL；正常软启/加载/下调/CC 不误报；OLED `FAULT 0C LOOP_OPEN`）；`eco007_report.md` §4：R-13 峰流 5.3/5.9/6.3/1.0A@0.2ms（C3 ≤14.5V） |
| **E7-03 PTC 补偿（v1.6）** | `vref_comp = vref + min(Iout_mA×BUCK_PTC_COMP_MOHM/1000, BUCK_PTC_COMP_MAX_MV)` = `vref+min(Iout×0.10Ω,150mV)`；仅 CV 电压环（误差/前馈/burst 中心与滞回/过冲封波阈值）；保护/OVP/CC/状态/OLED 仍用原 vref/vset 与实测 vout | `eco007_report.md` §3：残差 1A **+80/−20mV**（+0.67%/−0.17%）、0.45A **+36/−9mV**（+0.07%/−0.02%）；`test_ptc_comp`（0/0.5/1/1.5/2/5A→0/50/100/150/150/150mV；12V RUN 0A→12.00V、0.5A→12.05V、1A→12.10V；vout=0+Iout=1A 饱和） |
| **E7-10 CV 过冲封波（v1.6）** | `RUN`/`BUCK_SOFT` 的 CV 路径：`Vout>vref_comp+BUCK_OVERSHOOT_GUARD_MV(300mV)` → 立即 `duty=0`、`buck_ovs_suspend=1`（不经 slew、抑制 burst、冻结 biquad）；`Vout<vref_comp+BUCK_OVERSHOOT_RELEASE_MV(100mV)` → 解除（回差 200mV）；CC 不生效 | `eco007_report.md` §2：F2 开路 12V/1A 峰 **12.758V（+0.758V）**、55V/0.45A 峰 **55.426V（+0.426V）**；duty max 0.1954/0.8836；iL 1.045/0.483A；不触软 OVP（14V/57V 余量 1.24/1.57V）/FAULT/LOFC；**严格 +0.6V 12V FAIL → §1.2 裁定 ≤Vset+0.8V 且不触 OVP/FAULT**；旧拓扑 5ms 反事实 101.8V/15.1A；`test_overshoot_guard` 29 断言 |
| **E7-05 硬件 Vout OVP（v1.6）** | U8 第二路：`2IN+=VOUT_ADC`、`2IN−=OVP_REF`（R10 1.74k/R11 10k → 2.811V → 阈值 57.9V，最坏 56.8–59.1V）、`2OUT=BKIN`（与 1OUT 开漏线与）；固件读 BKIN：`Vout>APP_HW_OVP_VOUT_MV(56000)` → `0x0D HW_OVP`，否则 `0x01 HW_OCP` | `verify_main.json` pass/DRC 0 error；`test_hw_ovp_bkin` 21 断言（57V→0x0D、12V→0x01、56000→0x01/56001→0x0D、跨 tick 不复用旧值、OLED `FAULT 0D HW_OVP`） |

> 实现备注（固件 v1.6）：Boost 前馈 `1−Vbus/Vbref` 已启用（`APP_BOOST_FEEDFORWARD_ENABLE=1`）；ADC 触发用 `TIM1_CC1` 固定相位≈100kHz（非中点）/5 组 50µs 窗；`SAVE` 写 Flash 未实现（回 `ERR NOT_SUPPORTED`）；故障码 **0x00–0x08、0x0B、0x0C、0x0D**（0x09/0x0A 保留未编码）；**R-12**（1.0–1.5W 静区 CV/DCM：1.2W→25W 最低 51.19V/iL 2.203A/恢复 43.9ms；25W→1.2W 恢复 430.7ms）v1.6 不改，操作限制“避免 1.0–1.5W 长时间稳态后直接 ≥5W 阶跃”+ EVT 录波。

## 案例运行命令（全部为本仓库已核对的脚本/路径；相对仓库根 `<repo>`）

> 输入/输出/证据文件逐项说明见 `tools/skill/power-design-skill/cases/README.md`（v1.6 同步）。

### 案例 1：555 呼吸灯（CLI 能力基线，2026-12-18 实测）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例
"$CLI" --help                                                            # JLCEDA Pro 4.1.128
"$CLI" mode query                                                        # HALF_OFFLINE
"$CLI" open --path "<...>/Case1_555_Breathing_LED.eprj3" --headless true
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/gen_case1.js
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/export_case1.js
python tools/eda/case1_555/parse_netlist.py
```

产出在 `hardware/eda/case1_555/`：`.eprj3`、`sch/555_Breathing_LED/P1.esch2`、`Netlist_case1_555.net`、`Schematic_case1_555.svg`、`BOM_case1_555.csv`、`verify_case1.json`。实测记录：网表 11 器件/8 网络/28 引脚与设计一致；DRC 仅 1 条 `warn/ATTRMATCHCODE`（0 error）；EDA 客户端 BOM API 在 headless 下抛内部错误，BOM 由真实导出网表解析生成（`parse_netlist.py`）。

### 案例 2：24V 隔离宽输出数控电源（主案例）

```bash
# 计算 / 规则 / Skill 自测（纯标准库）
python tools/calc/power_calc.py --check
python tools/calc/power_calc.py                               # 写 tools/calc/out/{params.json,dependency_graph.json,summary.md}
python tools/skill/power-design-skill/scripts/rule_check.py   # 23 条规则，基线 23/23
python -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"   # 8 项（版本断言 0.5.0 / Skill（v0.5））

# BOM v1.6 / LCSC_MAP / 清单（v1.2–v1.5 输出逐字节不变）
python tools/bom/gen_bom.py                                   # BOM v1.6: rows=81 qty=213 pass=True eda=139/139 lcsc_rows=68 ext_rows=13 c99=0 dnp_rows=4 dnp_pos=30 checks=43/43 budget=259.59-446.35 cap=500 within=True map_ok=True

# 仿真（需 numpy/scipy/matplotlib）
python tools/sim/sim_loops.py            # 65 Bode + 13 时域（含 ECO-005 Vbus 21.1/19.2V）
python tools/sim/sim_system.py           # D1–D4 + ECO-005 复核 + ECO-006 切换复核 + ECO-007 复算 → out/{eco003_report.md,eco005_vbus_recheck.md,eco006_report.md,eco007_report.md}
python tools/sim/sim_eco006.py           # 可独立运行（生成 eco006_report.md/eco006_results.json）
python tools/sim/sim_eco007.py           # 可独立运行（生成 eco007_report.md/eco007_results.json：TVS6/F2 开路/PTC/LOFC/反事实）
python tools/sim/gen_fw_params.py        # 生成 firmware/app/app_ctrl_params.h（状态 v1.6 基线，77 宏）

# 主电源原理图（真实 lceda-pro CLI；命令与参数见 hardware/eda/main_power/README.md §5 与 tools/eda/main_power/README.md）
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
"$CLI" open --path "<workspace>/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
python tools/eda/main_power/extract_svgs.py   # 解出 4 个独立 SVG，删除临时 zip
python tools/eda/main_power/verify_main.py    # 64/64 关键网 → verify_main.json / BOM_main_power.csv / bom_crosscheck.csv / drc_summary.json
python tools/eda/main_power/sync_lcsc_from_map.py   # EDA↔LCSC_MAP v1.6 对账（pass=true）→ lcsc_sync_report.json
python tools/eda/main_power/diff_eco007.py 06e23b8  # → netlist_diff_v15_v16.json（pass / eco007_connectivity_proof=true）

# 全量回归（calc 7 + 规则 23 + Skill 8 + BOM v1.2–v1.6 + 固件 431 + 语法检查 + sim_loops + sim_system/eco006/eco007）
bash tools/test/run_all.sh
```

主电源已交付证据（`hardware/eda/main_power/`）：4 页原理图 `.eprj3`（`Input_Inv_T1`/`Rect_Boost_Buck_Out`/`Aux_Isolated_Power`/`Sense_Protect_MCU`）、**139 器件 / 74 网络 / 361 引脚连接**、`verify_main.json` pass（**64/64** 关键网精确匹配，意图 74 网 0 差异，problems=[]）、DRC **0 error / 5 warn**（v1.6：ATTRMATCHCODE 4 组 30+30+30+6=**96 件**、CHECKFLOATPIN 1 组 **28 脚** [NC：T1-2/5、U5/U6/U7 未用脚 8、U1 未用 IO 16、J3-1/J3-2]，NETOBJECTONGRID=0、SHOWDANDLING=0；0 单脚网）；`BOM_main_power.csv` ↔ `BOM_v1.6.csv` LCSC **139/139** 一致（`lcsc_sync_report.json`：matched 114 / replaced_from_lib 16 / placeholder 9；占位 9 位 = F1、C_DC1/2、C2/C3 符号占位 + L1/L2/L3/T1 自绕，属性/LCSC 已按 MAP 对齐但封装待 PCB 锁实；TVS6 已为真实库件 `SMAJ26A_C283898`）；4 个独立 SVG（`Schematic_main_power_*.svg`，zip 已删除）；v1.5→v1.6 语义网表 diff pass（`netlist_diff_v15_v16.json`：+R10/+R11、−`VOUT_PRE`、+`OVP_REF`、+`VOUT_TERM`，`eco007_connectivity_proof=true`）。**BOM v1.6**：81 行/213 件（EDA 139/139 覆盖；LCSC 真实编号 68 行 + 13 行外购/自绕/DNP；C99=0；DNP 4 行/30 位；自检 **43/43 PASS**；预算 **¥259.59–446.35** ≤¥500，余量 ¥53.65；含 MOQ/备件 ¥307.59–534.35；全口径含 PCB（160×110 ¥130–200）/运费（¥40–75）¥429.59–721.35；`ORDER_CHECKLIST_v1.6.md` §A 可先购 177 件 ¥116.99–190.15 / §B 25 件 ¥17.60–44.20 / §C 自绕 ¥125–212（整包明细 ¥144–227））。PCB 约束见 `docs/19-PCB布局约束与器件摆放计划.md`（**160×110mm 4 层，尚未布局/未出 Gerber**；面积账全板 70%/次级区 ≈86%（≤85% 门禁边缘，PCB 阶段需 1:1 courtyard 复核））。固件主机测试 **431 项**（core 25 + app_logic 318 + bsp_logic 88；`tools/test/last_run.log` 已入库）。

### 案例 3：改规格增量改版（已跑）

```bash
python tools/skill/power-design-skill/scripts/change_spec.py --change Iout_max=0.5 --tag case3_iout_0p5A
python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=36  --tag case3_vout_36V
# 产物：cases/<tag>/impact.json + impact.md；多变更可重复 --change（如 --change Vout_max=36 --change Iout_max=0.5）
```

- 输出内容：受影响节点（依赖闭包 + 数值差）、**规则回归（`rule_check.run_rules` 对“变更后的 spec”重算：`impact.json` 的 `rule_pass`/`rule_total`/`rule_failures` + `impact.md` 失败表，失败项 → 必须修复或 ECO 豁免）**、必须改/可选优化/不受影响清单、新功率包络表、ECO 草案、复验清单；越界变更（如 Vout_max>65、Iout_max>1）会被 spec 约束校验拒绝（**spec 约束校验 PASS ≠ 规则全过**）。
- 设计含义：`Vout_max 55→36` 仅改 Buck 最大占空比（0.846→0.554）与固件上限，功率级/磁性件/PCB 不动，规则回归 **23/23 PASS**（`rule_failures=[]`）；`Iout_max 1→0.5A` 改固件限流与包络表（热/应力内核以 Pout_max=25W 为保守最坏值，数值不变），规则回归 **22/23**：`OCP in [1.05,1.35]*Iout` 失败（OCP 实测 1.16A，要求 [0.525,0.675]A）→ **必须重定 RP1（2.9V→1.31–1.70V）或 Rsh/INA240 增益（采样链 4.30–5.52V/A），或经 ECO 明确豁免**；不得再称“保护阈值不需改”。

## 目录

```
power-design-skill/
├── SKILL.md                 本文件（v0.5，基线 v1.6；frontmatter version "0.5.0"）
├── scripts/rule_check.py    23 条设计规则校验（读 tools/calc/out/params.json）
├── scripts/change_spec.py   改规格影响面 + spec 约束校验 + 规则回归（rule_check）+ ECO 草案生成
├── cases/
│   ├── README.md                  案例 1/2/3 输入/输出/复现命令/证据文件（v1.6 同步）
│   ├── case2_power_spec.json      主案例规格快照（v1.2 基线；权威 SPEC 在 tools/calc/power_calc.py）
│   ├── case3_iout_0p5A/           Iout 1.0→0.5A 输出（impact.json/md；规则回归 22/23，OCP 失败）
│   ├── case3_vout_36V/            Vout_max 55→36V 输出（impact.json/md；规则回归 23/23）
│   └── ut_*/                      tests/test_skill.py 运行时生成的测试夹具目录（非案例）
└── tests/test_skill.py      unittest（8 项）：规则校验（基线+违例注入）/变更影响面/spec 约束/规则回归/规则数 23/SKILL 版本（v0.5：断言 `version: "0.5.0"` + `Skill（v0.5）`，并断言不含旧版标题串）
```

## 已知限制（如实声明，勿在报告/宣传中省略）

1. **12V/1.0A 冷启动不支持（R-03）**：ECO-003 D2 软启限流 0.8A 下停在 ≈9.58V（走 `BUCK_FAIL` 0x08，不误触 LOFC）；额定 1A 负载需先空载/轻载启动再接负载，或提高软启限流（须复核 OCP 1.16A 与 L3 饱和，属下一 ECO）。
2. **Buck 容差 8 个角 fc 455–460Hz（R-04）**：超 450Hz 目标 ≤2.2%（PM≥45.5°），记 `pass_fc460` 豁免；EVT 用实际 L/C/ESR 实测复核。Boost 容差 192 工况（含 Vbus 21.1/19.2V）全过；26V 输入（Vbus 23.1V）在 30V/25W 全最坏角有 3 穿越低漂小环（PM≥55°、GM 8.61dB 合格），列为残余观察项。
3. **Boost 25W 稳态均值 64.78V（−0.22V）**：固定相位采样采入 ESR 纹波峰值；guard 反应过冲 +77mV；ECO-005 后 Vbus 19.2V 时 25W 均值 64.70V、iL 峰值 1.87A（<2.0A）。
4. **Boost 1.0–1.5W 静区（R-12，v1.6 不改）**：CV/DCM 下 `1.2W→25W` 最低 51.19V / iL 2.203A / 恢复 43.9ms、`25W→1.2W` 恢复 430.7ms（修复前后一致，与 slew/ECO-007 无关）；操作限制“避免 1.0–1.5W 长时间稳态后直接 ≥5W 阶跃”；EVT 录波；需后续 ECO 无扰复位或决策。
5. **F2 位置/降额/补偿（R-10、R-14）**：F2 位于电压反馈点之后（`VOUT`→F2→`VOUT_TERM`→J2；脱扣只隔离 J2、反馈环闭合、输出保持设定）；降额四档 **25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A**（≤60℃ 环温/连续 1A 注意；OCP 1.16A 先动作）；PTC 压降由固件 0.10Ω 补偿，残差 1A +80/−20mV、0.45A +36/−9mV；精度口径 J2 端 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)；EVT 实测校准 `R_PTC_COMP`（偏正可选 0.07Ω）。
6. **TVS6 持续过压（R-09）/反馈极端单点开路（R-13）/自绕磁件（R-11）**：TVS6=SMAJ26A（45.4V 自洽钳位 VIN_U9 最坏 32.679V ≤35V，余量 2.32V；正常 26.4V 不导通；持续过压故障下 R9/TVS6 可能过应力，EVT 26.4→45.4V 缓升评估）；LOFC 0.2ms 内反馈开路 L3 峰流 12V/1A 5.3A、5V/1A 5.9A、0.5V/1A 6.3A、55V/0.45A 1.0A（双故障，EVT 不主动注入）；L2 Isat≈2.5A / L3≈1.55–1.6A 临界，逐只 LCR/直流偏置实测筛选。
7. **模型局限**：仿真为开关级平均化模型（无 PCB 寄生/磁芯饱和/噪声/容差分布）；隔直电容压降按容抗/电流保守估算，EVT/DVT 必须实测复验 Vbus 满载压降/纹波与切换阶跃（`eco006_report.md` 的 iL 峰/Vboost 谷）、F2 开路/复位与过冲封波、TVS6 钳位。
8. **固件 HAL/BSP 未在 ARM 工具链编译（R-06）**：缺 `arm-none-eabi-gcc` 与 STM32CubeF1 HAL；已通过的是 PC gcc 主机测试（`app_logic` **318 项** + `core` **25 项** + `bsp_logic` **88 项** = **431**）与临时 HAL 桩语法检查（不等价于真实编译）；真实 HAL 字段/API 名需上板前核对；`SAVE` 未实现（`ERR NOT_SUPPORTED`）；ISR 估算 25–55µs（约 6–8 次 64 位除法，按 6–8 次约 30–70µs 上修，R-05；ECO-007 新增 PTC 补偿/LOFC/过冲封波/HW OVP 判定为乘加比较无除法，增量很小）未经 ARM 实测。
9. **案例 3 iout 0.5A 变体规则未闭环**：规则回归 22/23，`OCP in [1.05,1.35]*Iout` 失败（1.16A vs [0.525,0.675]A）；须重定 RP1/Rsh/INA240 增益或经 ECO 豁免，当前**不得**作为“规则通过”的已交付变体。
10. **EDA 为原理图级，9 位占位符号**：F1（5×20 座 C206887）、C_DC1/C_DC2（KEMET R60 P=22.5mm，符号仍 TDK P=15 占位）、C2/C3（D16×20 P=7.5，符号占位 C150382）、L1（T106-26 49T/0.8mm）、L2/L3（T157-26 98T/145T 1.2mm）、T1（EE30/PC40 20:20 0.6mm，EE19 符号占位）——**严禁按占位符号/料号采购，采购唯一依据为 BOM v1.6 + ORDER_CHECKLIST_v1.6**；`BOM_main_power.csv` 中 4 自绕行标“自绕（外购磁材）”；TVS6/R10/R11 已为真实库件。
11. **无 PCB / 无 Gerber / 未打样实测**：PCB 只有约束与摆放计划（`docs/19` v1.6，板框 **160×110mm** 4 层；面积账全板 70%/次级区 ≈86%（≤85% 门禁边缘，PCB 阶段需 1:1 courtyard 复核），PCB 阶段 1:1 实封摆位门禁）；BOM v1.6 可先购子集（§A 177 件 ¥116.99–190.15 / §C 自绕 ¥125–212）带 §E 条件（库存/MOQ、C_DC Irms 规格书截图、R10 无货改 1.80k C139934→57.65V、TVS6 SMAJ26A 极性、J1/J2 同品牌试插、T1 Lm 口径、F2 四档限环温；R10/R11 MOQ 100、C8 MOQ 5）；**Round 4 条件签核（条件项已闭环于 POLISH 批次；tag 由负责人打）**。
12. **多模型对比、演示视频未做**：无 API key，不预填/不编造结果；`export_*.js` 仍含本机示例路径（R2R-09 MINOR 未修）；`ECO-006` 宣称的 `export AI_EDA_BASE` / `sourcing_v1.5` 未交付（E7-08 已从文档删除该宣称，sourcing 以 v1.4 为准）。
13. 本 Skill 版本 **v0.5**（ECO-007 同步，夜间任务产出），负责人：项目组（Cc18000）。
