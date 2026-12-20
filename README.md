# AI EDA — 电源设计 AI 助手（Power Supply Design Agent）

> 嘉立创 EDA「AI 驱动硬件开发工具生态热身赛」参赛项目 · **AI Agent 赛道（Skill + Workflow）**
> 启动日期：2026-12-18 ｜ 赛期：2026-12-03 ~ 2027-02-12
> 公开仓库：<https://github.com/Cc18000/ai-eda-power-agent>

**一句话**：做一个面向硬件开发者的「电源设计 AI 助手」——用户用自然语言给出电源规格，Agent 按“需求冻结 → 参数计算脚本 → 选型/BOM → 真实调用嘉立创 EDA CLI 生成可编辑 `.eprj3` 工程 → ERC/DRC 与规则校验 → 固件骨架 → 需求变更增量改版”的闭环给出可验证的硬件设计；并用一块真实打样、手工焊接、实测数据回流的 **24V 隔离宽输出数控电源** 作为端到端主案例。

## 最新进展（2026-12-20 深夜）：14 W 交付基线冻结 + 原理讲解包（动画/手册/术语）+ 26 工况新基线 26/26 PASS

> 状态（甲方 2026-12-20 21:20 决定）：**输出功率当前无要求 → 按 14 W 连续（ECO-017）交付，25 W（ECO-023）挂起；PR-09 硬件 OCP ≤1 µs 不做硬件更改、作为已知偏差接受；流程终点 = 仿真 + 演示工程 + 原理讲解包；布局/PCB/打样全部暂停。** 无需再做技术确认。

| 项 | 内容 |
| --- | --- |
| 原理讲解包（甲方重点） | `docs/learn_v43/`：**`index.html`**（离线动画讲解页：9 章、电流路径动画、真实波形、点击/←→翻章）、`manual.md`（约 8.1k 字通俗手册）、`glossary.md`（60 术语白话+类比）、`ltspice_readcard.md`（6 窗格读图卡）、`img/`（11 张真实波形/保护图）、`data.json`（全部数值可追溯）、`README.md`（导读） |
| 最终仿真基线（新模型） | `tools/sim/ltspice/v42/cir/final_v43/final_v43_summary.md`：模型补 INA240（400 kHz / 2 V/µs）+ LM393（tpd 1.3 µs）真实动态后重跑 **26/26 PASS**：冷启 8 档（0.5–55 V）误差 ≤5.4 mV、纹波 ≤71 mVpp、过冲 ≤+106 mV；22/24/26 V 与 22→26 V 阶跃；Boost 30/45/60/65 V；CC 4 点误差 ≤3.3 mA；空载 12.014 V/76.5 mVpp；PR-07 阶跃 1.113 V / 1.44 ms / **2.73 ms**（卸载 0.606 V/0.15 ms/3.15 ms）；效率 12 V **75.5%**、24 V **81.4%**、55 V **82.0%** |
| PR-09 已知偏差 | `docs/research/pr09_hardware_ocp_delay.md`：实测 OCP 封波 **1.56 µs（过载）/ 1.97 µs（短路）**，最坏 ~2.6–3 µs（INA240A2 2 V/µs + LM393 1.3 µs）> 1 µs；功能正常（1.162 A 锁存 + 全封波）；软件 OVP 0.17 ms、Vboost 72 V OVP 0.15 ms 满足；25 W 与 PR-09 改法存档 `docs/ECO/ECO-023.md`（挂起） |
| 演示工程 | `hardware/sim_v43/` 已用新模型重跑 0–300 ms：`V(vout_term)=12.002 V`、`V(vout)=12.100 V`、`V(vboost)=65.00 V`（0.34 Vpp）、`V(vbus)=21.21 V`、`I(Rsh)=0.981 A`、`BKIN=3.30 V`、`m_flt=0`；Vout 90% @235.2 ms、RUN @261.5 ms；`.plt` 6 窗格不变 |
| 范围/口径文档 | `docs/09-甲方需求书.md` §16（v1.10 范围冻结）、`docs/验收表.md` 附录（Final 复核）、`docs/research/v43_requirement_gap_analysis.md` 顶部范围横幅、`docs/ECO/ECO-023.md` §7 挂起记录、`docs/ECO/ECO-022.md` 注记 |
| 交付基线 | 原理图 v4.3（ECO-019，129 件/65 网/325 脚/33 NC，DRC 0/0，verify PASS）+ BOM v4.2（75 料号全立创现货，T1 10 只）+ 固件 ECO-020/021/022（14 W）+ 26 工况仿真 + 演示工程 + 讲解包 |

## 前序进展（2026-12-20 傍晚）：需求差距裁定 + ECO-022（PR-07 全过）+ ECO-023（25 W / OCP 硬件差距，现已挂起）

> 状态：**整机仿真可覆盖项除 2 项硬件差距外全部满足**；ECO-022（仅固件）已修复 PR-07 限流边界恢复并全矩阵复跑；25 W 包络与硬件 OCP ≤1 µs 两项需执行 ECO-023（改隔离级/比较器，布局仍暂缓）。甲方无需再做技术确认——所有口径已按需求书与既有 ECO 裁定，见下表。

| 项 | 结论 |
| --- | --- |
| 甲方截图核对 | 截图（0–254 ms）与交付 `hardware/sim_v43/MainPower_v43_demo.raw` 逐信号一致（Vbus 21.2 V、Vboost 65.0 V @131 ms、m_d5 0.67→≈0→0.674、m_d6 0→0.192、Vout_term 12.0 V @240 ms、I(Rsh) 0.98 A、BKIN 3.30 V）；曲线止于 254 ms 是运行中截取，跑到 300 ms 会出现 `m_run=1`（261.6 ms） |
| 需求符合性 | [`docs/research/v43_requirement_gap_analysis.md`](docs/research/v43_requirement_gap_analysis.md)：25 项仿真可覆盖需求中 ✅ 23 项、❌ 2 项硬件差距（25 W 包络、PR-09 硬件 OCP ≤1 µs）；PR-07 已由 ECO-022 修复 |
| ECO-022（固件，已完成） | [`docs/ECO/ECO-022.md`](docs/ECO/ECO-022.md)：CC 进入/退出门槛改比例门槛 `max(2 mA, 1.5%×Ilim)` / `2/3`（`cc_hyst_ma`）。修复负载恰为 1.0 A（=Iset）时 CC/CV 每拍切换、CV 环冻结导致 LC（Q≈4.2）振铃：±0.2 V 恢复 **5.40 → 2.65 ms**（2.65 ms 为矩阵复测、单独复跑 2.57 ms）；1.0→0.2 A 3.25 ms；主机测试 315/315 |
| 25 W 包络（ECO-023 A，待实施） | [`docs/ECO/ECO-023.md`](docs/ECO/ECO-023.md)：现硬件 14 W（ECO-017 降额）；放开 25 W 后 24/36/55 V 更出现**次谐波**（峰值 1.9↔3.35 A 交替），22 V/1 A 时 **Vbus 跌到 20.07 V**（R_CS 0.30 Ω 限流 3.33 A + 无斜率补偿 + T1 Isat 3.7 A）。改动：UC3843 加斜率补偿、T1 换 30 W 级立创现货（Isat≥4.5 A、Lm 20–27 µH）、R_CS 2×0.10 Ω、固件 `POUT_MAX 14→25 W` + 测试回退、原理图 v4.4/BOM v4.3/EVT。后级 25 W 仿真 η 80.9–82.3%、Vboost 65.0 V、L2/L3 电流有裕量 → 唯一瓶颈在隔离级 |
| 硬件 OCP ≤1 µs（ECO-023 B，待实施） | LM393（1.3 µs）+ INA240A2（400 kHz、2 V/µs）≈2–3 µs（现模型未含两者延时，仿真偏乐观）；U8 改 **LMV393**（SOIC-8 同脚位、开漏、0.2 µs），模型加延时复验，EVT 实测 |
| 口径裁定（无需甲方确认） | PR-07 按 ECO-002 v1.2（0.2↔1.0 A；±1.3 V；±0.5 V≤3 ms；±0.2 V≤5 ms）；**25 W 为准**（不保留 ECO-017 的 14 W）；PR-01 的 1.3 A 按 24 V 标称考核（25 W 时 1.27–1.30 A；22 V 满载 ≤1.4 A）；PR-11 输入浪涌按 1.5 A 限流适配器考核（仿真 37 A 为理想源假象）；FR-02/03/04 已按 ECO-013/014 单管反激改写 |
| 最终 26 工况矩阵（ECO-022 后） | `tools/sim/ltspice/v42/cir/final_v43/final_v43_summary.md`：**26/26 PASS**（12 V/0.98 A η 73.9%、55 V η 80.1%、`step_up` ±0.2 V 2.65 ms、`step_down` 3.25 ms、SW OVP 0.171 ms、Vboost 72 V OVP 0.145 ms、OCP 1.16 A、`cc_55v_env` 0.2579 A） |
| 演示工程 | `hardware/sim_v43/` 已用 ECO-022 模型重建 asc/inc 并重跑 0–300 ms `MainPower_v43_demo.raw`；`.plt` 6 窗格不变 |

## 前序进展：v4.3 整机 26 工况完整验证（2026-12-20 傍晚；ECO-021 固件/模型修正）

> 状态：`docs/ECO/ECO-021.md` 已落地（**仅固件/模型，不改原理图/BOM**）；最终 26 工况整机 LTspice 矩阵 **25 PASS / 1 边缘 FAIL**（仅 PR-07 `0.2→1.0 A` 阶跃恢复到 ±0.2 V 为 5.40 ms，目标 ≤5 ms）；`tools/test/run_all.sh` → ALL_PASS（app_logic 315 checks）；演示工程已用最终模型重跑（0–300 ms）。

| 项 | 内容 |
| --- | --- |
| 最终验证 | 报告 [docs/research/v43_final_verification.md](docs/research/v43_final_verification.md)；汇总 `tools/sim/ltspice/v42/cir/final_v43/final_v43_summary.md`；26 工况全覆盖：输入 22/24/26 V + 22→26 阶跃、输出 0.5/1/5/12/24/36/48/55 V、Boost 30/45/60/65 V、CC 4 点 + 14 W 包络、空载、0.2↔1 A 负载阶跃、OCP/HW OVP/SW OVP/Vboost 72 V OVP/短路；均含 ADC 四路回读误差（Vout ≤3 mV、Iout ≤0.32 mA） |
| ECO-021 修正（固件） | ① CC 环 Kp 0.15→0.03、Ki 300→25 /s（原在 6–32 Ω PM<0；现 4 点误差 ≤3.3 mA）；② BUCK_SOFT 0.5→0.25 V/ms（上电过冲最大 +117 mV，满足 PR-11 ≤0.2 V）；③ DCM 感知 Buck 前馈 `min(vref/Vboost, D_dcm)`（空载启动不再过冲/OVS 死锁，末 100 ms 12.003 V、包络 77 mVpp）；④ OVS 封波复位 Type-III 且解除阈值 +100→+20 mV（卸负载 1→0.2 A：0.657 V / ±0.5 V 0.20 ms / ±0.2 V 3.27 ms PASS）；⑤ 软件 Vout OVP 2→1 tick（响应 0.170 ms≤0.2 ms，PR-09）；⑥ `p_cap` 0.12→0.06 A |
| 模型保真 | INA240 输出下限 0.02→0.001 V（修零流回读 8 mA）；OVS/Boost 守卫模拟锁存器阈值锐化；CC 退出/OVS 复位与固件语义一致；支持输入阶跃与任意节点注入；测试台 `V_J1` 200 µs 理想上电使输入浪涌 37 A 属源未限流假象，需按实际 1.5 A 限流源实测 |
| 残差（待裁定） | ① PR-07 加载恢复 ±0.2 V 5.40 ms（超 0.4 ms）；原 0→1 A ≤0.5 V 口径物理上不满足（需 C3≥680 µF 或更高带宽）；② 1→0.1 A 卸负载 60 ms 内仍有 ~0.25 Vpp 慢波动（0.2↔1 A 口径通过）；③ 1–5 V 轻载效率低（5 V 56.8%、1 V 26.3%、0.5 V 11.4%，不考核）；④ 硬件项（隔离/热/EMI/校准/实测效率）未验证；⑤ docs/09 FR-02/03/04 仍是旧全桥拓扑文字，需与 ECO-014 反激方案同步 |
| 演示工程 | `hardware/sim_v43/MainPower_v43_demo.asc`（ECO-021 最终模型重跑）：Vout_term=12.0036 V、Vboost=65.016 V（0.359 Vpp）、Vbus=21.21 V、I(Rsh)=0.982 A、BKIN=3.30 V、flt=0；Buck 软启 0.25 V/ms → Vout 90% @235.1 ms、RUN @261.6 ms；`figures/00_phases_annotated.png` 已更新 |

## 前序进展：按 v4.3 原理图完成整机开关级仿真并 8/8 门禁通过（2026-12-20 中午；ECO-019 + ECO-020）

> 状态：**v4.3 原理图（v4.2 + U8 LM393 输入极性修正）DRC 0/0、verify PASS；整机 LTspice 开关级仿真（Boost/Buck/反激全耦合）8/8 工况 PASS；LTspice GUI 演示工程 `hardware/sim_v43/MainPower_v43_demo.asc` 可直接打开运行；`tools/test/run_all.sh` → ALL_PASS**。布局 v5.1 保持已摆位未布线状态，按甲方要求"先不考虑布局"。
>
> 用户当前可做：用 LTspice 26 打开 `hardware/sim_v43/MainPower_v43_demo.asc` 点 **Run**，已预置的 `MainPower_v43_demo.plt` 会自动显示 6 个波形窗格（Vout/Vout_term、Vboost/Vbus、占空比、状态机、保护、电流），运行中随时可看；也可直接 `File → Open` 同目录 `MainPower_v43_demo.raw` 离线查看（详见 `hardware/sim_v43/README.md`，另附 `figures/*.png`）。

| 项 | 内容 |
| --- | --- |
| 变更权威 | [docs/ECO/ECO-019.md](docs/ECO/ECO-019.md)（U8 极性修正 → v4.3）、[docs/ECO/ECO-020.md](docs/ECO/ECO-020.md)（整机仿真发现并修复的固件 3 项）、[docs/38-原理图v4.3导读.md](docs/38-原理图v4.3导读.md)、[docs/research/ltspice_v43_whole_circuit.md](docs/research/ltspice_v43_whole_circuit.md)（仿真报告）、[docs/research/v43_sim_vs_requirements.md](docs/research/v43_sim_vs_requirements.md)（仿真 vs 设计要求逐项符合性/差距清单） |
| 原理图 v4.3 | `hardware/eda/main_power_v43/`：**129 器件 / 65 网 / 325 脚 / 33 NC**，DRC 0/0，verify PASS（65/65 关键网、BOM v4.2 129/129）；相对 v4.2 **仅 U8-2↔3、U8-5↔6 交换**（OCP/OVP 正常时释放、过流/过压拉低 BKIN），其余 64 网逐脚不变；BOM 沿用 v4.2（U8 料号不变） |
| 整机仿真（v4.3） | `tools/sim/ltspice/v42/`：网表驱动（`netlist_v43_u8fix.json`），T1 双耦合电感、UC3843/TL431/PC817/IR2110/INA240/LM393/78Mxx/PS1 行为级；U1 为与 `app_ctrl_params.h` 同参数的连续时间 Type III（Buck K=5.2811·65/Vboost，Boost K=1.2785·Vbus/21.5·(65/Vbref)²，软启 ×18）+ 增益调度/前馈/DCM 感知前馈/CC-CV/守卫/burst/ECO-020 三项 |
| 8 工况门禁（全 PASS） | `cold_0p5v_R` 0.495 V/0.940 A；`cold_5v_R` 5.000 V/0.951 A；`cold_24v_R` 24.00 V/0.553 A；`cold_55v_R` 55.00 V/0.241 A；`cold_22v_24v_R`/`cold_26v_24v_R` 24.0 V；`ocp_5v_2ohm` I(Rsh) 峰 1.164 A 时 U8 拉低 BKIN 并锁存；`ovp_59v_hw` Vout 57.86 V 时 U8-7 动作锁存。全部 `m_flt=0`（保护工况除外）、`BKIN` 稳态 3.30 V、Vboost 稳态 ≈65.0 V（峰 ≤65.9 V）、L2 峰值 ≤1.10 A；结果 `tools/sim/ltspice/v42/cir/gate_v43/gate_v43_summary.md` |
| 演示工程 | `hardware/sim_v43/`：`MainPower_v43_demo.asc`（125 可视元件 + 同名网络标签）+ 9 个 `.asy` + `v42_models.lib`（模型名 `_V42` 避免与 LTspice 标准库重名）+ `v43_extra.inc` + 完整 0–300 ms 的 `MainPower_v43_demo.raw/.log`（1.7 GB）+ `MainPower_v43_demo.plt`（6 窗格：自上而下 Vout→Vboost/Vbus→占空比→状态机→保护→电流）+ `figures/` 5 图（含 `00_phases_annotated.png` 中文阶段标注）+ `README.md` 操作与探针表；演示 12 V 稳态：`V(vout_term)=11.998 V`、`V(vboost)=65.01 V`（0.385 Vpp）、`V(vbus)=21.21 V`、`I(Rsh)=0.981 A`、`V(bkin)=3.30 V`、`flt=0`；`V(vout)` 90% @ 212.9 ms |
| 固件 ECO-020（3 项，不改硬件） | ① Boost 交接后前馈 `min(d_ff_CCM, √(p_inst/kp))` + 交接/入 BUCK_SOFT 复位 Boost 环路（修大功率冷启 Vboost 崩塌/误触 SW OVP）；② `p_inst` 加 Buck 损耗 `Iout·(0.5+0.55·Iout)`（修 0.5 V/1 A 误留 burst）；③ BUCK_SOFT 计入输出电容充电功率 `Vout·0.12 A`（修 55 V/59 V 软启 L2 电流尖峰 5.0 A→1.1 A）；`test_app_logic` 318 checks 全过，`run_all.sh` ALL_PASS |
| 未做/后续 | 布局按甲方要求暂缓；上板/打样/EVT 未做；整机模型不含磁饱和/热/EMI/隔离寄生（共地近似）；仿真耗时：8 工况并行约 13 min，演示单独运行约 6–10 min |

## 前序进展：全立创现货化（ECO-018 → 原理图/BOM v4.2）+ 布局 v5.1 隔离域纠正（2026-12-20 凌晨）

> 状态：**原理图 v4.2 / BOM v4.2 / STOCK v4.2 自检通过（DRC 0 error 0 warning、verify PASS、75/75 料号在库）；100×100 4 层布局 v5.1 已摆位、未布线**（走线 0 / 过孔 0 / 铺铜 0，无 Gerber；未采购未付款）。
> **当前阻塞在甲方**：① 审阅 `hardware/pcb/layout_v51_top.png` / `layout_v51_bottom.png` 与 [docs/37](docs/37-布局v5.1隔离域纠正.md)；② 确认 **E1 例外**（22 件次级小 SMD 改贴底面）；③ 确认后才进入布线 / 铺铜 / 内电层平面 / DRC 清零 / DFM / Gerber（仍严禁下单）；④ T1 C39327599 仅 10 只，下单前锁定/跟催补货。

| 项 | 内容 |
| --- | --- |
| 变更权威 | [docs/ECO/ECO-018.md](docs/ECO/ECO-018.md)（库存缺口补救 → 料号替换）、[docs/ECO/ECO-017.md](docs/ECO/ECO-017.md)（仿真门禁）、[docs/35-原理图v4.2导读.md](docs/35-原理图v4.2导读.md)、[docs/37-布局v5.1隔离域纠正.md](docs/37-布局v5.1隔离域纠正.md)（布局）、[docs/research/l2_tolerance_check.md](docs/research/l2_tolerance_check.md) |
| 原理图 v4.2（8 页） | `hardware/eda/main_power_v42/`：**129 器件 / 65 网 / 325 脚 / 33 NC**，DRC **0 error / 0 warning**，verify PASS（BOM 对账 129/129）；相对 v4.1 仅换料号/封装（D1/D2/D5/D6/D_RCD→C15874、R_RT→C23212、C31–C33→C1589、L4→C167967、PS1→C2992384、U7→C544529 TSSOP-8 脚号重排、L2→C53190548 改 D=13mm 插件、H1/H2→C46595982、TRM1→C125331），拓扑/取值/网络不变 |
| BOM v4.2 / 库存 v4.2 | BOM 95 行：129 EDA 位号 + 接口/结构/线材配件 8 行 47 件；采购件 **177 件/套**、**75 个唯一 LCSC 全部有货**（零库存 0、查询失败 0）；`STOCK_v4.2.md` 标注 T1 C39327599 **10 只（D 级，=10 板最低线）**、L3 C52128410 20 只、U7 C544529 193 只、L2 C53190548 440 只 |
| 仿真 / 固件 | ECO-016/017 门禁 PASS（14W 连续/15W 短时包络、冷启限流 1.0A）；ECO-018 §3 遗留项 **L2 ±20%（0.8–1.2 mH）Boost 环路复核**：0.8–1.1 mH 64/64 PASS（PM_min 56.0→45.8°），**1.2 mH 仅 32/64**（60/65 V 档 PM 42.5–44.6°，破内部 45° 判据，GM ≥15.4 dB、阶跃全 PASS）→ 条件 PASS，EVT 实测感值；固件 **433 项**（core 27 + app_logic 318 + bsp 88）ALL_PASS |
| 布局 v5.1（未布线） | [docs/37](docs/37-布局v5.1隔离域纠正.md)：100×100 4 层、4 孔 Ø3.2 非金属化、隔离带 X 37.5–43.5 全层禁布、无铣槽；**129/129 落位（Top 43 / Bottom 86）**；顶面次级 84.0% ≤ 85% 门禁；网表级隔离域审计 **role_mismatch 0 / pad_violations 1**（仅 PS1 pin4 GND 焊盘在带内，5.08 mm 脚距 < 6 mm 带几何必然，EVT 核爬电或改版换脚距）/ stranded 1；真实 EDA 回读 129 件 65 网 0 mismatch，DRC **Clearance 0 / Prohibited 0**，325 条全部为未布线的 Connection Error |
| 作废记录 | **v5.0（docs/36）不可布线**：7 件次级件（R_BLEED 顶面初级区、底面 C_HF/D1/D2/L4/R2/R_LED）错放在隔离带左侧 → 15 颗焊盘越界、10 个次级网络必须穿带；v5.0 的 DRC 0/0 因区域规则只禁布线/铺铜不拦焊盘，只能靠网表级审计发现。v5.0 仅保留作审计对照，坐标以 `hardware/pcb/placement_v51.json` 为准 |
| 未做 | 布线 / 铺铜 / 内电层平面 / PCB DRC 清零 / DFM / Gerber / 下单（严禁虚假 Gerber）；ARM 真 HAL 编译；打样与 EVT 实测 |

---

## 最新进展：ECO-017 仿真门禁闭环 + 固件 14W 包络 / 软启 1.0A 回归（2026-12-20）

> 依据 **[docs/ECO/ECO-017.md](docs/ECO/ECO-017.md)**（ECO-016 §5 / LTspice §11 最终门禁结论）：**P1（C_RECP 470µF）、P2（TL431/COMP 补偿）、55V 时序启动、Vboost 72V OVP、R-03 冷启限流均 PASS；P5 通过连续输出包络 16W→14W（15W 短时）关闭**（22V/Lm_min 峰流 2.86A=77% Isat；原 16W 为 3.68A=99%）。仿真门禁阻塞项全部关闭；下一步按 ECO-017 §2 落原理图 v4.1/BOM v4.1（R_BIAS 3.3k、R_TL 47k+C_TL 100nF+C_HF 4.7nF、R_COMP 1k+C_COMP 4.7µF、新增 C_RECP 470µF）→ 立创库存核对 → 布局（甲方确认后才布线）。

| 项 | 内容 |
| --- | --- |
| **固件 14W 包络（ECO-017 §2.2 ✅）** | `POUT_MAX_MW 16000→14000`（`tools/sim/gen_fw_params.py` → `firmware/app/app_ctrl_params.h`）、`ps_ilimit_ma()=min(Iset,1A,14W/Vout)`：≤14V 由 1A 封顶、24V→583、30V→466、36V→388、48V→291、55V→254 mA（14W 连续 / 15W 短时） |
| **Buck 软启限流 1.0A（ECO-017，R-03 关闭）** | `BUCK_SOFT_ILIM_MA 800→1000u`（`gen_fw_params.py` 生成；`app_logic.h` 缺省回退值同步 1000u）：软启限流 `min(Iset,1.0A,14W/Vref,BUCK_SOFT_ILIM_MA)`，12V/1A、5V/1A 冷启可达设定（仍受 Iset 与 14W/Vref 约束）；`eco003_params.json` 仍按 ECO-003 记 800mA，生成器以 ECO-017 常量覆盖 |
| **主机测试回归（433 项）** | `test_ps_ctrl_core.c` **27** + `test_app_logic.c` **318** + `test_bsp_logic.c` **88** = **433 checks 全过**（期望按 14W 包络 / 1.0A 软启更新，检查数不变；含 55V/0.25A CV 稳态、55V 软启 254mA、30V RUN 466mA、BUCK_SOFT 1.0A 上限）；`bash tools/test/run_all.sh` → **ALL_PASS**（含 sim_loops / sim_system / 语法检查） |
| 未改 | 环路 Q31 系数/增益调度、保护阈值/连续计数、D1–D4 策略参数不变；Vbus 参考 21.5V（实际 21.2V）不变；`tools/sim/sim_system.py` 仍按 25W 包络建模（R-21 保留） |

---

## 最新进展：ECO-013 原理图 v3.0 → ECO-014 方案 A 单管反激定稿（2026-12-19 夜）

> 甲方两轮决策：先「保留自建逆变/变压器学习链路，该 0805 的用 0805、可 0603 的用 0603」→ **ECO-013 原理图 v3.0**（10 页 / 140 器件 / 75 网 / 363 脚，DRC 0 error 0 warning，T1 EE30 为唯一自绕件，`hardware/eda/main_power_v30/`）；随后「不允许任何自绕/定制、全部立创现货」→ **ECO-014 方案 A：单管反激 PER1405-20W**（T1=C54443287，Q1=IRF540N，UC3843 C75526 253kHz，TL431+PC817 隔离反馈，RCD 钳位，副边 SS310×2 + L1 220µH + C1 470µF，Vbus 24.16V；全料立创现货、EDA 库可解析）。规格调整为 **0.5–55V / 0–1A / 16W 连续（17W 短时）**，`I_limit=min(1A,16W/Vout)`（**后由 ECO-017 调整为 0.5–55V / 0–1A / 14W 连续（15W 短时）**，`I_limit=min(1A,14W/Vout)`；顶层最新进展见上）。

| 项 | 内容 |
|---|---|
| 变更权威 | [docs/ECO/ECO-013.md](docs/ECO/ECO-013.md)、[docs/ECO/ECO-014.md](docs/ECO/ECO-014.md)、[docs/31-方案A反激隔离级设计与v4.0改动清单.md](docs/31-方案A反激隔离级设计与v4.0改动清单.md)、核算脚本 `tools/calc/flyback_v40.py` |
| **固件包络（ECO-017：14W 连续/15W 短时；原 ECO-014 R-23 为 16W）** | `POUT_MAX_MW 14000u`（`gen_fw_params.py` → `app_ctrl_params.h`）、`ps_ilimit_ma()=min(Iset,1A,14W/Vout)`：≤14V 1A 封顶、24V→583、30V→466、36V→388、48V→291、55V→254 mA；`BUCK_SOFT_ILIM_MA=1000`（1.0A 软启限流）；主机测试 core **27** + app_logic 318 + bsp 88 = **433 项全过**；sim_loops Bode 65/65 + Step 13/13、sim_system D1/D2/D4 + Buck 48/48 + Boost 192/192（Vbus=24.0V、L3=2.0mH） |
| 保留与备选 | v2.0（M1 30W 模块版，88 件/7 页，`hardware/eda/main_power_v20/`）作备选；v3.0（自建逆变+EE30，`hardware/eda/main_power_v30/`）作学习对照；历史 v1.2–v1.8 文件不改 |
| 风险（未闭环） | **R-18**：PER1405 规格书 Lm 7.5µH 与 Lk 25µH 矛盾 → **投板前先买 2–3 只样品实测 Lm/Lk**（Lk≤0.5µH 可直上，>1.5µH 退回 v2.0 模块）；R-19 16W 包络温升 EVT；R-20 TL431/PC817 补偿 EVT 调；R-21 反激环路未入小信号仿真、sim 仍按 25W 包络建模 |
| 下一步 | **原理图 v4.0**（8 页：00 Block / 01 Input / 02 Flyback_Primary / 03 Flyback_Secondary / 04 Boost / 05 Buck / 06 Sense / 07 Aux_MCU_HMI）→ BOM v4.0 → 布局 v4（100×100 4 层、隔离带 X 37.5–43.5、4 孔、无铣槽）→ 布线/DRC → DFM/Gerber。未采购/未付款/未产 Gerber |

---

## 最新进展：布局 v1（2026-12-19 下午，ECO-010 布局阶段）

> 100×100 双面布局第一版已完成并写入真实 EDA 工程副本（140/140 器件、89 顶/51 底，75 网）。**仅布局，未布线**；DRC 仍有 37 条焊盘投影净空冲突待下一轮修正。

- 布局方案/结果/已知问题/下一轮：**[docs/23-100x100双面布局方案.md](docs/23-100x100双面布局方案.md)**；决策追加：`docs/ECO/ECO-010.md` §5
- 图：`hardware/pcb/layout_v18_top.png` / `layout_v18_bottom.png`（+ SVG）
- 数据：`hardware/pcb/placement_v18.json`、`footprint_lock_v18.json`、`layout_v18_report.json`
- 脚本：`tools/pcb/build_layout_v18.py`、`tools/pcb/render_layout_v18.py`、`tools/eda/main_power/layout_v18_apply.py`
- EDA 布局工程（副本）：`hardware/eda/main_power_pcb_v18/MainPower_PCB_v18_l2/MainPower_PCB_v18_l2.eprj3`（**不覆盖** `hardware/eda/main_power_v18` 原理图工程）
- 关键调整：隔离带 X 37.5–43.5（槽 39.5–41.5）；安装孔 (7,94)(32.8,84)(6,6)(94,6)；U1 横置 180° USB→右板边；Q1–Q6 全裸 TO-220（无散热片）；C_DC 顶左，U9/U10/C0 等底面初级；L1/L3/C2/C3 底面次级纵列。
- 待办：修 37 条 Clearance（`docs/23` §6）→ 布线/DRC 清零 → BOM v1.8（去 HS/TPAD、孔位）→ Gerber。

---

## 最新进展：ECO-012 全立创现货化（2026-12-19 晚）— BOM v2.0 完成

> 甲方决策（`docs/ECO/ECO-012.md`）：隔离级改立创现货 **30W 隔离 DC-DC 模块 M1**，删 53 项逆变/自绕磁件，阻容 0805→0603，布局 v3（顶面全件/底面仅 0603 阻容）。**设计定稿、执行中：§7.1 L2/L3 锁型 ✅ → §7.2 BOM v2.0 ✅ → 原理图 v2.0/网表（下一步）→ 仿真/固件回归 → 布局 v3**。未采购/未付款/未产 Gerber；v1.6–v1.8 已签核电路/BOM/参数未动。

| 项 | 内容 |
|---|---|
| 变更权威 | [docs/ECO/ECO-012.md](docs/ECO/ECO-012.md)（§3 锁型 / §7 待办 / §8 执行记录）；磁件选型报告 [docs/25-ECO-012磁件锁型-L2L3.md](docs/25-ECO-012磁件锁型-L2L3.md) + `hardware/bom/ECO012_magnetics_lock.json` |
| **BOM v2.0（当前，ECO-012）** | `hardware/bom/BOM_v2.0.csv`（**66 行 / 145 件**，采购 144、自备 U1 1；**电子器件 88 位号 = 140 − 53 + M1**）+ `BOM_v2.0_summary.md` + `bom_v2.0_check.json`（自检 **21/21 PASS**）+ `LCSC_MAP_v2.0.json`（88 项）；预算 **¥177.04–264.50**（≤¥500；M1 单价为估算 ¥35–55）；生成器 `tools/bom/gen_bom_v20.py`，测试 `tools/test/test_bom_v20.py`（24 项）；**v1.2–v1.8 历史文件逐字节不变** |
| 关键料号（ECO-012） | **M1 = TVRB2424YMD-30WR3（C5441760）** 30W 隔离模块 18–36V→24V/1.25A 1.5kVrms 1″×1″ DIP；**L2 = C51484194**（XR106125T102MV1L 1.0mH 7.8A）；**L3 = C52128410**（XR106125T202MV1L-2S 2.0mH 5A/Isat 8A，**现货仅 20**）；**F1 → C2997153**（SGT520-2A T2AL250V 5×20 玻璃管慢断 2A/250V，原 C142702 库缺）；**C2/C3 → C150382**（220µF/100V **D16×25** ESR 140mΩ，原 C5178523 库缺）；0603 阻容 8 电阻组 + 6 电容组（C25804/C25803/C23186/C23159/C22848/C22775/C22859/C21190；C14663/C15849/C57112/C1588/C14858/C96446） |
| 勘误 E12-01 | ECO-012 §4 原指定 10µF/25V 0603 = C19702，但 EDA 库实测 C19702 = **10µF/10V** X5R（低于 C7 所在 12V_SEC）→ 改 **C96446**（10µF/25V X5R 0603，库可解析）；C_M1O（可选）不计入 88 器件 |
| 风险/待办 | ① M1 单价估算；② L3 库存仅 20 无第二货源；③ C2/C3 高 25mm（+5mm）/ESR 140mΩ → 布局 v3 高度与 EVT 温升复测；④ F1 上电浪涌 I²t 待 EVT；⑤ 原理图 v2.0（7 页）/网表、仿真/固件（Vbus 24V、L3 2.0mH）、布局 v3 未做 |
| 全量回归 | `bash tools/test/run_all.sh` → **ALL_PASS**（19:20 复跑，含 BOM v2.0 校验 24 项；日志 `.workbuddy/overnight/last_test.log`） |

---

## 最新变更：v1.8 / ECO-010 + ECO-011（2026-12-19，100×100 单板适配 + 布局 v1.9 同步）

> 甲方确定 **100×100mm 4 层板框 + 双面布局**；核心板改为 **两排 1×20P 2.54mm 排母（H1/H2）插装**；5V 加 **D14 SS36 防倒灌**；并因面积核算做了磁件/散热迭代（**不改电路拓扑/L 值/环路/固件**）。**ECO-011** 按甲方反馈修订禁布区/铣槽并出 **布局 v1.9**（顶 19 高大件 / 底 121；真实 EDA DRC Clearance 0、Prohibited Region 0；75 网待布线）。

| 项 | v1.8 / ECO-010 + ECO-011 内容 |
|---|---|
| 变更权威 | [docs/ECO/ECO-010.md](docs/ECO/ECO-010.md) · [docs/ECO/ECO-011.md](docs/ECO/ECO-011.md) |
| 布局方案（PCB 输入） | [docs/23-100x100双面布局方案.md](docs/23-100x100双面布局方案.md) · [docs/24-布局v19与禁布区答复.md](docs/24-布局v19与禁布区答复.md) |
| 原理图 v1.8 | `hardware/eda/main_power_v18/`（**另存**，不覆盖甲方 GUI 打开的旧 v1.7 工程）：**140 器件 / 75 网络 / 363 引脚 / 28 NC**；verify **65/65**；DRC **0 error / 5 warn**（ATTRMATCHCODE 4 组 97 件 + CHECKFLOATPIN 28 脚）；vs v1.7 仅 D14+5V_MCU+5V_SEC 变化（`netlist_diff_v17_v18.json` pass） |
| PCB 布局 v1.9 | `hardware/eda/main_power_pcb_v19/MainPower_PCB_v19c/` + `hardware/pcb/placement_v19.json` / `footprint_lock_v19.json` / `layout_v19_{top,bottom}.png`：**140/140** 摆位（顶 19 / 底 121）；安装孔 **(6,5)(94,6)(32.5,84)(32.5,15)**；隔离带 X=37.5–43.5mm 多层禁铜（不禁元件；跨带 T1/PS1/ADuM1200）；**取消 2mm 铣槽**；DRC Clearance 0 / Prohibited 0 / Connection 75 网未布线（待布线，不下 PCB 单） |
| BOM v1.7 | `hardware/bom/BOM_v1.7.csv`（82 行 / 210 件，U1 自备不计价，采购 209 件）+ `ORDER_CHECKLIST_v1.7.md` + `LCSC_MAP_v1.7.json`；自检 49/49；预算 ¥225.27–368.20（≤¥500） |
| **BOM v1.8（ECO-011，上一版；当前为 BOM v2.0）** | `hardware/bom/BOM_v1.8.csv`（**80 行 / 198 件**，U1 自备不计价，采购 **197** 件）+ `BOM_v1.8_summary.md` + `bom_v1.8_check.json`（自检 **53/53 PASS**）+ `LCSC_MAP_v1.8.json`（140 项与 EDA v1.8 crosscheck 0 差异）；预算 **¥222.27–363.70**（≤¥500）；ECO-011 仅结构行变化：**HS/TPAD 两行取消**（Q1–Q6 全裸 TO-220）、Q1–Q4 散热注、PCB/BASE1 新孔位与无槽/隔离带口径；**电子料不变**；v1.2–v1.7 冻结字节不变 |
| 关键 BOM 变化 | U1 → 自备；**H1,H2 = 2×1×20P 2.54mm 排母 8.5mm（C53244563）**（修正 v1.6 的 2×20P 错误）；**D14 SS36（C52191496）**；**L2/L3 → EE30/15/7 PC40 带气隙自绕**（1mH 80T/0.75mm、2.2mH 102T/0.65mm；包络 35×27，替代 T157-26）；**Q1–Q6 全裸 TO-220 无散热片**（ΔT≤19℃）；**PCB 100×100mm / BASE1 100×100（新 4 孔） / ST5–8 16mm（C3010640）** |
| 面积证明 | 100×100 次级区双面可用 8,347 mm²，需求 **6,117 mm² → 73.3%**（未改前 9,636 = 115% 放不下）；布局 v1.9 实际占比：PRI 顶 37.6% / 底 27.3%，SEC 顶 72.5% / 底 58.1%（全部 ≤85%） |
| 状态/下一步 | 旧 v1.7 工程与 PCB2 保持原样未动；**PCB 布线下一次**（4 层布线 → 布线后 DRC 0 → 丝印/极性/防反插 → DFM/Gerber → 复评才下 PCB 单）；残余 R-15…R-17 见 ECO-011 §6（R-17 BOM v1.8 已闭环） |
| 全量回归 | `bash tools/test/run_all.sh` → **ALL_PASS**（17:42 复跑，日志 `.workbuddy/overnight/last_test.log`）；4 个 PCB 探针的签核守卫已对齐 v1.8 基线占位（`hardware/eda/main_power_v18/.../pcb/PCB1.epcb2`），旧 `hardware/eda/main_power/`（v1.7+甲方 GUI 的 PCB2）不再作占位断言 |

---

## 当前基线（**v1.6**，ECO-007 生效 2026-12-19）

> 版本链：v1.0 → v1.1（ECO-001）→ v1.2（ECO-002）→ v1.3（ECO-003）→ v1.3+ECO-004（BOM v1.3 对账）→ v1.4（ECO-005，Round 1 评审闭环）→ v1.5（ECO-006，Round 2 复审闭环）→ **v1.6（ECO-007，Round 3 终审问题闭环）**。
> 变更权威：[docs/ECO/ECO-007.md](docs/ECO/ECO-007.md)（E7-01…E7-10 + 残余风险 R-13/R-14；含 §1.1 追加 E7-10/§1.2 负责人裁定）；ECO-006 未被 ECO-007 修改的条目继续有效（[docs/ECO/ECO-006.md](docs/ECO/ECO-006.md)）；重叠见 [docs/20-v1.4评审关闭与下单前状态.md](docs/20-v1.4评审关闭与下单前状态.md)（已更新为 v1.6 内容，文件名沿用历史链接）。
> **Round 4 条件签核已完成**（R4-1/R4-2 `SIGN-OFF WITH CONDITIONS`；R4-3 器件 CONDITIONAL/PCB NO；条件项已闭环于 POLISH 批次，不改电路/逻辑/参数值；tag `order-ready-v1.6` 由负责人打；详见 docs/20 当前状态）。

| 项 | 定稿内容（v1.6） |
| --- | --- |
| 输入 | **22–26V DC（标称 24V）**，LRS-50-24 / 24V 适配器；不支持 12V（宽输入留 v2） |
| 输出 | **0.5–55V 可调（步进 0.1V；0.3–0.5V 仅轻载极限、不保证）、0–1A，功率包络 `Iout ≤ min(1A, 14W/Vout)`（ECO-017；原 25W/16W）**；J2 端精度口径：**≥5V 档 ±(1%+80mV)、0.5–5V 档 ±(1%+100mV)**（含 PTC 补偿残差，R-14） |
| 主功率链 | 全桥逆变 50kHz（D=0.5）→ EE30/PC40 1:1 隔离变压器（20:20，0.6mm 自绕）→ 全桥整流 → NTC1(15Ω)/Q8 预充旁路 → LC（Vbus 空载≈21.5V；隔直电容后满载≈21.1V@24V、≈19.2V@22V）→ Boost（默认 65V，串口可设 30–65V，带联锁）→ 非同步 Buck（50kHz）→ 输出；泄放/预负载：**R4 22k/1W（`VBOOST` 泄放，65V 时 0.19W）+ R5 10k/1W（`VOUT` 输出泄放/预负载，25V 时 0.06W、55V 时 0.30W）**（无“10k 预负载”单一口径）；输出链：**`VOUT_F`（L3-2/C3*/Rsh-1/U7-8 为电压反馈点）→ Rsh 0.05Ω → `VOUT`（Rsh-2/U7-1/R1-1/R5-1/F2-1）→ F2 → `VOUT_TERM`（F2-2/J2-1）**（ECO-007 F2 在反馈点之后；`VOUT_PRE` 已删除） |
| ECO-005 电气变更（v1.4） | U5 IR2110 **SD 经 RSD3 10k 下拉到 GND（使能）**；U4 ADuM1200 **VDD1=3V3**（C_A5 随迁 3V3↔GND）；U8 LM393 **VCC=5V_SEC**（RP1 顶端仍 3V3；C_DEC_U8 在 5V_SEC）；Q8 新增 **D13 BZT52C12 栅源钳位 + RQ8GS 10k**；RQ7G 改 **10k**；C_BKIN 改 **100pF/50V C0G**（硬件封波总延迟 ≈0.6–1.7 µs ≤3µs）；C8 改 **10µF/50V X7R 1206**；T1 原边串 **C_DC1∥C_DC2（2×4.7µF/63V 薄膜）+ R_DC 100k**（`T1_P` 自动伏秒平衡）；TVS1 改 **SMBJ28A**、C0 改 **220µF/50V 固态**、U9 输入串 **R9 22Ω/1W**（`VIN_U9`）；R8 改 **4.3k**（`K_VBOOST=1281020`，满量程 80.04V）；J3-1/J3-2 置 **NC**（0 单脚网，SWD 用核心板自带 4P 排针） |
| ECO-006 变更（v1.5） | **TVS6 33V/1W 齐纳 1SMA4752A（C49242706）已被 ECO-007 E7-01 取代**；C8→**C89632**（10µF/50V X7R 1206）；C_DC→**KEMET R60DN44705030J C3775356（P=22.5mm）**；J1/J2 插头→同品牌 **DORABO C430453**；F1/F2 统一 C142702+座 C206887 / C49326266；**slew 仅软启期、RUN 直通**；LOFC 0x0C（v1.5 为 5 ms/0.5×vref，**已由 ECO-007 E7-04 收紧为 0.2 ms/0.25×vref**）；BOM v1.5 已被 v1.6 取代 |
| **ECO-007 变更（v1.6）** | **E7-01** TVS6 改 **低钳位单向 TVS SMAJ26A（C283898，DOWO，SMA，Vrwm 26V，Vbr 28.9–31.9V，Vc 42.1V@9.5A，400W）**：自洽钳位 `VIN_U9`（浪涌 45.4V 下）**29.85–32.68V（余量 2.32V ≤35V）**；正常 26.0V→25.34–25.67V、26.4V 上限→25.74–26.07V（<Vbr_min 28.9V 不导通，μA 级漏流）；P_R9 7.36–10.99W、P_TVS6 18.9–21.1W 脉冲；持续过压故障 → R-09。**E7-02** **F2 回退到电压反馈点之后**：`VOUT_F`={C3*,L3-2,Rsh-1,U7-8}、`VOUT`={F2-1,R1-1,R5-1,Rsh-2,U7-1}、`VOUT_TERM`={F2-2,J2-1}（删除 `VOUT_PRE`）——PTC 脱扣只隔离 J2、反馈环仍闭合，不破坏环路/无高压台阶。**E7-03** 固件 **PTC 压降补偿** `vref_comp = vref + min(Iout×0.10Ω, 150mV)`（宏 `BUCK_PTC_COMP_MOHM=100`/`BUCK_PTC_COMP_MAX_MV=150`，仅 CV 路径；残差 1A **+80/−20mV**、0.45A +36/−9mV，R-14）。**E7-04** **LOFC 收紧为 2 tick=0.2ms**，条件 `(duty≥0.90 || burst) && Vout<0.25×Vref`（BUCK_SOFT 另需 `Vref≥90%×Vset`）——仅作 Rsh/分压开路后备（R-13），F2 脱扣不触发。**E7-05** **U8 第二路比较器做硬件 Vout OVP**：`U8-5(2IN+)=VOUT_ADC`、`U8-6(2IN−)=OVP_REF`（3V3 经新增 **R10 1.74k C17395 / R11 10k C17414** 分压 2.811V → 阈值 **57.9V**，最坏 56.8–59.1V；备选 1.80k C139934→57.65V）、`U8-7(2OUT)` 与 `U8-1(1OUT)` 线与→`BKIN`；固件读 BKIN 且 `Vout>56V` → **FAULT 0x0D `HW_OVP`**，否则 0x01 `HW_OCP`。**E7-06** 板框 **160×110mm**（全板 17.6k mm²、需求 ≈12.3k（70%）；次级区 9.9k、需求 ≈8.5k（86%）；PCB ¥130–200/套；U3 面积账提示以 PCB 阶段 1:1 实封摆位为准）。**E7-07** F2 降额四档 **25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A**。**E7-10（§1.1/§1.2）** 固件 **Buck CV 过冲封波**：`Vout>vref_comp+300mV` → 立即 `duty=0`、`<+100mV` 释放（回差 200mV，仅 CV 路径；CC 不生效）；F2 开路 12V/1A 峰 **12.758V（+0.758V）**、55V/0.45A 峰 **55.426V（+0.426V）**，不触 OVP/FAULT，duty max 0.1954/0.8836，iL 1.045/0.483A；**负责人裁定判据“F2 开路峰 ≤Vset+0.8V 且不触 OVP/FAULT”**（严格 +0.6V 目标 12V 超 0.158V 已如实记录；旧拓扑 5ms 反事实 101.8V/15.1A）。**E7-08/09** 文档勘误（TVS6 用动态电阻自洽口径、F2 85℃ 0.90A、删除未实现的 `AI_EDA_BASE` 宣称、sourcing 以 v1.4 为准） |
| 隔离 | 只做一次：变压器 T1 + ADuM1200（2 路 PWM）+ B2412S（次级辅助电源）；Boost/Buck 在次级同地 |
| 主控/显示 | STM32F103C8T6 装板；正点原子战舰（F103ZET6）做开发平台；OLED SSD1306；USART2 遥测/设参 |
| 保护 | INA240（0.05Ω，2.5V/A）→ LM393（5V_SEC）→ TIM1 BKIN 硬件封全部 PWM（≈1.16A，总延迟 ≈0.6–1.7µs）；**硬件 Vout OVP（第二路 LM393：VOUT_ADC vs OVP_REF 2.811V→57.9V；0x0D/0x01 由固件按 vout>56V 分类）**；Vout/Vboost/Vbus 软件 OVP/UVLO（相对阈值带 τ≈3.2s 衰减包络）；Buck 驱动 IR2110（SD=GND 使能）；**CV 过冲封波 +300/−100mV**；**LOFC 0x0C（0.2 ms，Rsh/分压开路后备）**；TVS6 SMAJ26A 低钳位；F2 60V/2.0A PTC（25/60/70/85℃=2.0/1.32/1.16/0.90A，R-10） |
| 控制（固件 v1.6） | TIM1 4 路 50kHz；TIM2 10kHz 控制中断；ADC 触发口径 **TIM1_CC1≈100kHz（CNT=360 固定相位，非中点）/5 组 50µs 窗** + DMA（`__HAL_LINKDMA` 已补）；Buck/Boost Type III + 增益调度（ECO-003 系数沿用，ECO-007 不改）。Buck 轻载纯固件 burst（HYS=33mV，`i_load_est` EMA τ=5ms，Iout<40mA 进/>60mA 出，自适应脉冲 `dp=sqrt(i_tgt/kc)`）；Buck 软启 `Ilim=min(Iset,1.0A,14W/Vout)`（ECO-017 由 0.8A/25W 更新）、0.5V/ms；Boost 软启 **K×18（冻结 65V 参考）** + 守卫（基准 `max(Vbref,Vbset)`+1.5V，回差 0.2V，72V 锁存）+ 交接 `<300mV` 连续 10ms → K_nom、再 `Vboost≥Vset−1.5V` 稳定 10ms 进 BUCK_SOFT；Boost 轻载 burst ±300mV（`p_est` EMA τ=2ms，1.0/1.5W 回差）；**slew 仅软启期、RUN 直通**；**PTC 补偿 0.10Ω/150mV**；**CV 过冲封波 300/100mV**；**故障码 0x00–0x08、0x0B、0x0C `LOOP_OPEN`、0x0D `HW_OVP`**；`SAVE`→`ERR NOT_SUPPORTED`（Flash 未实现）；`app_ctrl_params.h` **77 宏**（旧 75 值不变） |
| 验证状态 | 计算 7/7；`sim_loops` Bode **65/65** + 时域 **13/13**；ECO-003 D1–D4 + ECO-005 Vbus 复核 + ECO-006 切换复核（核心 4/4 PASS、反事实 2/4 FAIL、静区 R-12）数值 **IDENTICAL**；容差 Buck **48/48**（8 角 `pass_fc460`；PMmin 40.6°/GMmin 12.53dB）、Boost **192/192**（PMmin 41.9°/GMmin 9.61dB）；**ECO-007 仿真（`eco007_report.md`）**：TVS6 钳位复算 **PASS**（自洽 max 32.679V ≤35V，余量 2.32V；旧 1SMA4752A 40.38–41.46V FAIL 对照）；F2 开路安全目标 **PASS**（12V/1A 峰 12.758V/+0.758V、55V/0.45A 峰 55.426V/+0.426V，不触 OVP/FAULT/LOFC，duty max 0.1954/0.8836，iL 1.045/0.483A，C3 12.758/55.426V；旧拓扑 5ms 反事实 101.8V/15.1A）；E7-10 目标（严格 ≤+0.6V）**12V FAIL（+0.758V）→ 负责人 §1.2 裁定改为 ≤Vset+0.8V 判据**；恢复 F2（0→1A 满阶跃）跌落 1.559V/12V、1.182V/55V（既有带宽限制，记录不入判据）；固件主机测试 core 25 + app_logic **318** + bsp_logic 88 = **431 项全过**（`tools/test/last_run.log`）；EDA 主电源 **139 器件 / 74 网 / 361 引脚连接**，`verify_main.json` **64/64** 关键网 pass，DRC **0 error / 5 warn**（ATTRMATCHCODE 4 组 30+30+30+6=96 件、CHECKFLOATPIN 1 组 28 脚 [NC]；NETOBJECTONGRID=0，0 单脚网）；`BOM_main_power.csv` ↔ `BOM_v1.6.csv` LCSC **139/139** 一致（135 exact + 4 自绕占位；`lcsc_sync` 114/16/9）；`run_all.sh` → **ALL_PASS** |
| 采购/BOM | **BOM v1.6**：**81 行 / 213 件**（含 PCB 5 片、选配外壳 1；DNP 4 行/30 预留位号）；EDA 139/139 覆盖；LCSC 真实编号 **68** 行 + 13 行外购/自绕/DNP；C99=0；自检 **43/43** PASS；预算（受约束：不含 PCB/运费/已有件/选配外壳）**¥259.59–446.35** ≤ ¥500（余量 ¥53.65）；含 MOQ 溢出/备件约 ¥307.59–534.35（高值略超，需控备件）；全口径含 PCB（160×110 5 片/套 **¥130–200**）+运费（¥40–75）**¥429.59–721.35**（外壳选配 +¥15–35 → ¥444.59–756.35）；`ORDER_CHECKLIST_v1.6.md`：§A 可先购 177 件 **¥116.99–190.15**、§B 25 件 ¥17.60–44.20、§C 自绕（分摊 ¥125–212；整包明细 ¥144–227，差 +14–19 已在 §D.2 列明） |
| **限制（如实）** | 12V/1.0A 冷启已由 ECO-017（`BUCK_SOFT_ILIM_MA=1000` 1.0A）支持（R-03 关闭，EVT 实测峰流）；Buck 8 角 fc 455–460Hz `pass_fc460`（R-04）；Boost 25W 均值 −0.22V + 26V/30V/25W 观察项；**R-12 Boost 1.0–1.5W 静区（CV/DCM；仅影响 Vboost 母线，Vout 由 Buck 维持，除非 Vout≥48V 且从静区直接阶跃到重载）**；**R-13 反馈极端单点开路（Rsh 断）0.2ms LOFC 内 L3 峰流 5.3A（12V/1A；5V 5.9A、0.5V 6.3A），双故障、EVT 不主动注入**；**R-14 F2 环外压降补偿残差 +80/−20mV@1A、+36/−9mV@0.45A**；**无 PCB 布局布线/Gerber/DFM**（板框 **160×110mm** 4 层，R-07）；**HAL 未经 ARM 工具链编译**（R-06）；**未打样、未实测**；多模型对比未运行（无 API key）；演示视频未做；案例 3 `Iout 0.5A` 规则回归 **22/23**（OCP 1.16A 不在 [1.05,1.35]×0.5A 窗口，须重定 RP1/Rsh/INA240 或 ECO 豁免）；**Round 4 条件签核（条件项已闭环于 POLISH 批次；tag 由负责人打）** |

> **口径说明**：`docs/01–06` 为归档初稿（0–30V/60W 两级/分析稿）；`docs/07–11` 为 v1.0/v1.1 立项文件，与 [docs/14](docs/14-硬件详细设计计算书.md)、[docs/15](docs/15-控制与固件详细设计.md)、[docs/ECO/ECO-007.md](docs/ECO/ECO-007.md) 冲突处以后者为准；`docs/13` 立项申报稿已同步到 v1.6；`docs/18` 为 v1.3 时点历史交付记录。来源文件为 `sourcing_v1.4.*`（无 v1.5/v1.6 寻源文件；ECO-006/007 的检索依据与库存/MOQ 口径在 BOM 摘要与清单 §E）。

## 仓库导航

| 想了解 | 看这里 |
| --- | --- |
| **v1.6 评审关闭与下单前状态（Round 1→ECO-005→Round 2→ECO-006→Round 3→ECO-007→回归；Round 4 条件签核，条件项闭环于 POLISH 批次）** | [docs/20-v1.4评审关闭与下单前状态.md](docs/20-v1.4评审关闭与下单前状态.md)（已更新为 v1.6 内容） |
| 独立评审报告（Round 1 / Round 2 / Round 3） | [Round 1 汇总](docs/review/round1_SUMMARY.md) · [R1](docs/review/round1-R1.md) · [R2](docs/review/round1-R2.md) · [R3](docs/review/round1-R3.md) · [Round 2 R1](docs/review/round2-R1.md) · [R2](docs/review/round2-R2.md) · [R3](docs/review/round2-R3.md) · **[Round 3 R1](docs/review/round3-R1.md) · [R2](docs/review/round3-R2.md) · [R3](docs/review/round3-R3.md)** |
| 变更记录（**ECO-007 为 v1.6 变更权威**） | **[ECO-007](docs/ECO/ECO-007.md)（v1.5→v1.6）** · [ECO-006](docs/ECO/ECO-006.md)（v1.4→v1.5）· [ECO-005](docs/ECO/ECO-005.md) · [ECO-004](docs/ECO/ECO-004.md) · [ECO-003](docs/ECO/ECO-003.md) · [ECO-002](docs/ECO/ECO-002.md) · [ECO-001](docs/ECO/ECO-001.md) |
| 赛事解读与作品定位（为什么不是只交一块板） | [docs/00-赛事解读与参赛定位.md](docs/00-赛事解读与参赛定位.md) |
| 甲方需求书（PRD/SRS：FR/PR/SR/IR/CR 与验收判据） | [docs/09-甲方需求书.md](docs/09-甲方需求书.md)（含 v1.4/v1.5/v1.6 变更记录：CR-01 ≤¥500 口径不变、板框 160×110） |
| 乙方总体设计方案（v1.x 历史设计稿） | [docs/10-乙方总体设计方案.md](docs/10-乙方总体设计方案.md) |
| 元器件选型与 BOM（选型理由存档 + ECO-005/006/007 变更摘要） | [docs/11-元器件选型与BOM.md](docs/11-元器件选型与BOM.md) |
| 项目全生命周期与 8 周里程碑（S0–S6 / G0–G6 / ECO 流程） | [docs/12-项目全生命周期与里程碑计划.md](docs/12-项目全生命周期与里程碑计划.md) |
| **赛事立项申报材料（报名表可直接粘贴，v1.6 同步）** | [docs/13-赛事立项申报材料.md](docs/13-赛事立项申报材料.md) |
| **硬件详细设计计算书（逐模块公式/数值/选型理由/损耗，v1.6）** | [docs/14-硬件详细设计计算书.md](docs/14-硬件详细设计计算书.md) |
| **控制与固件详细设计（时序/换算/状态机/环路/保护/协议，v1.6）** | [docs/15-控制与固件详细设计.md](docs/15-控制与固件详细设计.md)（实施现状以 [firmware/README.md](firmware/README.md) 为准） |
| **PCB 布局约束与器件摆放计划（160×110mm 4 层，v1.6 对齐）** | [docs/19-PCB布局约束与器件摆放计划.md](docs/19-PCB布局约束与器件摆放计划.md) |
| **PCB 摆位与封装锁实（1:1 courtyard 核算 / 隔离带骑跨 / 限高，v1.6；门禁结论 → ECO-008 草案；§11 EDA 建板探针跑通：板框/粗摆/安装孔/禁布/槽/单网络走线·过孔·覆铜能力/跨层换线整网络布通）** | [docs/21-PCB摆位与封装锁实.md](docs/21-PCB摆位与封装锁实.md)（§11 探针：`hardware/eda/main_power_pcb/` 副本 139 件/74 网/4 层/180×120 板框/4×M3 孔/孔与隔离带禁布/槽引导线/粗摆/铜层能力（LED10_A 2 段走线 + GND 过孔 + 底层 GND 覆铜）/跨层能力（NRST 顶层 1 段→过孔→底层 3 段，Connection Error 73→72 网清零）/ **Step 2.8 官方极速自动布线器（ULTRA_FAST 作业模型，skipNets 8 难网后 10.7 s completed：铜走线 6→1261、过孔 2→188，Connection Error 72 网/358 叶→16 网/56 叶，Clearance 5→5 不新增；粗摆基线能力量测、非正式布线）** / **Step 2.9 极速引擎网络类线宽+内电层平面（classes 分档 30/20/12/8 mil、只布 L1/L2、L15 自动新建 GND 整层铺铜 AUTO_GND_L15，10.1 s completed：走线 6→1475、过孔 2→383、覆铜 1→2，Connection 72/358→16/56、Clearance 5→5；不改叠层类型，PLANE 类型/层16=plane 触发引擎 top/bottom 校验缺陷见踩坑 21）** / **Step 2.10 极速引擎层方向偏好 `layers[].dir`/`bias` 量化（三组对照仅改 dir/bias：H/V/H 默认 bias → L1 水平 52.8%/L2 垂直 63.4%；无 dir → 近各向同性 21.8/29.2% 与 32.9/29.9%；bias 1.5 → 89.2%/95.4% 但仍留斜线 D 9.1%/4.4%，过孔 383→341 而总铜长 +9.5%；三组 DRC 一致 16 网/56 叶、Clearance 5→5；pitch 4/3 探索反而 open 更多不收敛见踩坑 24）**，非最终布局、无 Gerber） · 数据 `hardware/pcb/`（probe / lock / place_check / placement）· `tools/pcb/` + `tools/eda/main_power/pcb_probe.py` + `pcb_auto_probe.py` + `pcb_28_autoroute.tmpl.js` + `pcb_plane_probe.py` + `pcb_29_plane_class.tmpl.js` + `pcb_dir_probe.py` + `pcb_210_dir_pref.tmpl.js` · 测试 `tools/test/test_pcb_place.py`（14 项）+ `test_pcb_probe.py`（29 项）+ `test_pcb_autoroute.py`（8 项）+ `test_pcb_plane_class.py`（10 项）+ `test_pcb_dir_pref.py`（13 项） |
| 项目执行总纲（授权/迭代环/验证判据/回退阶梯） | [docs/16-项目执行总纲与设计迭代框架.md](docs/16-项目执行总纲与设计迭代框架.md) |
| v1 小模型定义 / 方案定稿 / 60V 量程与升降压分析 | [docs/07](docs/07-v1小模型定义.md) · [docs/08](docs/08-v1方案定稿.md) · [docs/06](docs/06-输出量程扩展到60V与升降压方案分析.md)（历史稿，已被 ECO-001/003/005/006/007 取代） |
| **BOM v1.6（下单前权威版）** | [BOM_v1.6_summary.md](hardware/bom/BOM_v1.6_summary.md) · [BOM_v1.6.csv](hardware/bom/BOM_v1.6.csv) · 自检 [bom_v1.6_check.json](hardware/bom/bom_v1.6_check.json)（43/43） |
| **EDA↔BOM 料号映射（139 位号，LCSC_MAP v1.6）** | [LCSC_MAP_v1.6.json](hardware/bom/LCSC_MAP_v1.6.json) · [lcsc_sync_report.json](hardware/eda/main_power/lcsc_sync_report.json) · [netlist_diff_v15_v16.json](hardware/eda/main_power/netlist_diff_v15_v16.json) |
| **下单前采购清单（A 可先购 / B 等 PCB 冻结 / C 自绕工艺卡 / D 预算 / E 复核 / F 不买 / G 变更日志）** | [ORDER_CHECKLIST_v1.6.md](hardware/bom/ORDER_CHECKLIST_v1.6.md)（§A 可先购 177 件 ¥116.99–190.15；PCB 160×110 5 片/套估 ¥130–200，Gerber 前不下单） |
| **寻源与料号依据** | [sourcing_v1.4.md](hardware/bom/sourcing_v1.4.md) · [sourcing_v1.4.json](hardware/bom/sourcing_v1.4.json)（ECO-006/007 检索依据见 BOM v1.6 摘要/清单 §E） |
| 历史 BOM（保留，逐字节不改） | [BOM_v1.5_summary.md](hardware/bom/BOM_v1.5_summary.md) · [BOM_v1.4_summary.md](hardware/bom/BOM_v1.4_summary.md) · [BOM_v1.3_summary.md](hardware/bom/BOM_v1.3_summary.md) · [BOM_v1.2_summary.md](hardware/bom/BOM_v1.2_summary.md) |
| 计算内核（纯标准库，7/7 单测通过） | [tools/calc/power_calc.py](tools/calc/power_calc.py) · 输出 [summary.md](tools/calc/out/summary.md) |
| 环路仿真（Bode 65/65、时域 13/13）；系统仿真（预充/软启/包络/容差/DCM） | [sim_loops.py](tools/sim/sim_loops.py) · [sim_report.md](tools/sim/out/sim_report.md) · [sim_system.py](tools/sim/sim_system.py) · [eco003_report.md](tools/sim/out/eco003_report.md) · [eco005_vbus_recheck.md](tools/sim/out/eco005_vbus_recheck.md) |
| ECO-006 切换复核 / **ECO-007 复核（TVS6 钳位、F2 开路、PTC 残差、LOFC/R-13）** | [eco006_report.md](tools/sim/out/eco006_report.md) · [eco006_results.json](tools/sim/out/eco006_results.json) · [sim_eco007.py](tools/sim/sim_eco007.py) · [eco007_report.md](tools/sim/out/eco007_report.md) · [eco007_results.json](tools/sim/out/eco007_results.json) |
| **主电源 EDA 工程（真实 CLI：4 页 / 139 器件 / 74 网 / 361 连接，verify 64/64，DRC 0 error/5 warn，LCSC 139/139）** | [hardware/eda/main_power/README.md](hardware/eda/main_power/README.md) |
| **固件工程（v1.6：主机测试 431 项 + LOFC 0.2ms/PTC 补偿/过冲封波/HW OVP + HAL/BSP 源码；未 ARM 编译）** | [firmware/README.md](firmware/README.md) · `firmware/app/` · `firmware/bsp/` · `firmware/core/` |
| **全量回归入口与最近一次日志** | [tools/test/run_all.sh](tools/test/run_all.sh) · [tools/test/last_run.log](tools/test/last_run.log)（`RESULT: ALL_PASS`，431 checks）· [syntax_check.sh](tools/test/syntax_check.sh) · `tools/test/hal_stub/`（非真实 HAL 桩） |
| **Skill v0.5（23 条规则 / 改规格影响面 + 规则回归 / 案例 3）** | [tools/skill/power-design-skill/SKILL.md](tools/skill/power-design-skill/SKILL.md) · [cases/README.md](tools/skill/power-design-skill/cases/README.md) |
| **EDA CLI 案例 1：555 呼吸灯（实测跑通）** | [hardware/eda/case1_555/README.md](hardware/eda/case1_555/README.md) · 工程 `.eprj3` 同目录 |
| **赛事目标验收表（判据/方法/证据/状态，v1.6）** | [docs/验收表.md](docs/验收表.md) |
| v1.3 落地与主电源 EDA/固件交付（历史时点记录） | [docs/18-v1.3落地与主电源EDA交付.md](docs/18-v1.3落地与主电源EDA交付.md) |
| 夜间工作成果（v1.2 时点历史记录） | [docs/17-夜间工作成果.md](docs/17-夜间工作成果.md) |
| 多模型对比模板（空表，未运行） | [docs/多模型对比模板.md](docs/多模型对比模板.md) |
| 自动监督/续跑计划与状态 | [.workbuddy/overnight/PLAN.md](.workbuddy/overnight/PLAN.md) · [STATE.md](.workbuddy/overnight/STATE.md) |

## 目录结构

```
AI_EDA/
├── README.md          总览、基线、导航
├── LICENSE            MIT（代码） + 文档 CC-BY-4.0（见文件头）
├── docs/              需求、方案、计算书、固件设计、ECO、评审、验收表
│   ├── ECO/           ECO-001..007（ECO-007 为 v1.6 变更权威）
│   └── review/        Round 1 / Round 2 / Round 3 独立评审（R1/R2/R3，只读）
├── tools/
│   ├── calc/          参数计算内核（power_calc.py + 单测 + 输出 JSON/依赖图）
│   ├── sim/           环路/系统/ECO-006/ECO-007 仿真（sim_loops.py、sim_system.py、sim_eco006.py、sim_eco007.py、gen_fw_params.py + 报告）
│   ├── bom/           BOM 生成器 gen_bom.py（v1.2–v1.6）+ LCSC_MAP/清单生成脚本
│   ├── eda/           case1_555 / main_power 生成与校验脚本（sync_lcsc_from_map.py、diff_eco007.py 等）
│   ├── skill/         power-design-skill（SKILL.md v0.5、rule_check、change_spec、cases、tests）
│   └── test/          run_all.sh、syntax_check.sh、hal_stub（非真实 HAL）、3 个主机测试（431 checks）、last_run.log
├── hardware/
│   ├── eda/           case1_555、main_power（.eprj3 4 页/139 器件/74 网/361 连接、网表、4 个独立 SVG、DRC 0 error/5 warn、verify 64/64、lcsc_sync_report）
│   └── bom/           BOM_v1.6.csv/summary/check、LCSC_MAP_v1.6.json、ORDER_CHECKLIST_v1.6.md；sourcing_v1.4.*；v1.2–v1.5 历史保留
├── firmware/          STM32F103 固件工程（core/ app/ bsp/ main.c；未 ARM 编译；PC 主机测试 431 项；PTC 补偿/过冲封波/HW OVP/LOFC 0.2ms）
└── references/        手册、应用笔记、规则存档（待补充）
```

## 三个可运行测试案例（参赛要求 ≥3）

| # | 案例 | 考什么 | 状态（v1.6） |
| --- | --- | --- | --- |
| 1 | 555 呼吸灯 | 打通嘉立创 EDA CLI 全链路（原理图/网表/ERC/DRC/SVG/BOM） | ✅ 原理图/网表/DRC/SVG/BOM 已跑通（`hardware/eda/case1_555/`；11 器件/8 网/28 引脚一致，DRC 0 error/1 warn） |
| 2 | **24V 隔离宽输出数控电源（主案例）** | 全工作流：计算→选型→EDA 生成→校验→固件→实测回流 | ✅ 计算 7/7、仿真（Bode 65/65 + 时域 13/13 + D1–D4 + Vbus 复核 + ECO-006 切换复核 + ECO-007 复核）、规则 23/23、BOM v1.6、主电源 `.eprj3`（4 页/139 器件/74 网/361 连接，verify 64/64 pass，DRC 0 error/5 warn，EDA↔BOM LCSC 139/139）、固件主机测试 431 项；🟡 设计满足待实测；⬜ **PCB 布局（160×110）/ARM 编译/打样实测待做**；**Round 4 条件签核（条件项已闭环于 POLISH 批次；tag 由负责人打）** |
| 3 | 改规格增量改版 | 锁约束、依赖图增量重算、只改受影响子图/BOM、规则回归并输出 ECO | ✅ 影响面/规则回归已跑：`Vout 55→36V` **23/23**；`Iout 1.0→0.5A` **22/23**（`OCP in [1.05,1.35]*Iout: 1.16A` FAIL → 须重定 RP1/Rsh/INA240 或 ECO 豁免）；⬜ EDA 子图增量改版待办 |

## 里程碑（详见 docs/12）

```
S0 立项(G0 12/21) → S1 方案冻结(G1 12/28) → S2 详细设计+投板批准(G2 01/02)
→ S3 EVT(G3 01/11, G4 01/18) → S4 DVT(G5 01/25) → S5 发布/参赛提交(G6 02/08，截止 02/12)
```

## 状态与下一步

- [ ] **PCB 阶段（当前，2026-12-20 凌晨）**：原理图/BOM v4.2 全现货化完成 → **布局 v5.1 已摆位待甲方确认 E1**（见上「最新进展」与 [docs/37](docs/37-布局v5.1隔离域纠正.md)，129/129、未布线、无 Gerber）→ 确认后布线 → 铺铜/内电层平面 → PCB DRC 清零 → DFM/Gerber（**仍禁下单**）；T1 C39327599 库存 10 只，下单前锁定。下方 v1.6 的 160×110 / ECO-008「180×120 草案」条目为历史记录，已由 ECO-010（100×100）与 v4.2 取代
- [x] 赛事解读与定位、v1 方案定稿、招投标式文件包、详细设计计算书、固件详细设计、执行总纲
- [x] ECO-001（v1.1）、ECO-002（v1.2）、ECO-003（v1.3）、ECO-004（EDA/BOM 对账，BOM v1.3）
- [x] GitHub 公开仓库（<https://github.com/Cc18000/ai-eda-power-agent>）与连续提交；报名立项材料已提交（审核中）
- [x] 夜间工作（docs/17，v1.2 时点）：EDA CLI 案例 1、系统仿真、Skill、案例 3、BOM、固件控制核心
- [x] （历史）主电源原理图 v1.3（131 器件/73 网，DRC 0 error/6 warn，`e716c55`/`dcce809`）与固件 200 项（v1.3）
- [x] （历史）**Round 1 独立评审（3 份报告，NOT READY）→ ECO-005 生效（v1.4）→ 集成回归（`d1d6fd1`）**：EDA 137 器件/73 网/356 连接（当时 verify 61/61，DRC 0 error/4 warn）；BOM v1.4（78 行/211 件，C99=0，35/35）；固件 321 项；Skill v0.3（均已被 ECO-006/007 更新）
- [x] （历史）**Round 2 独立复审（新 MAJOR 3+3+4）→ ECO-006 生效（v1.5，`06e23b8`）→ 集成回归 ALL_PASS**：TVS6 齐纳、LOFC 0x0C（当时 5ms）、RUN 无限 slew（eco006 修复后 4/4 PASS）、EDA↔BOM LCSC 137/137、BOM v1.5（79 行/211 件，34/34，¥257.61–441.23）、板框 150×100、固件 368 项、verify 63/63、DRC 0 error/5 warn（TVS6/F2/LOFC/板框已由 ECO-007 更新）
- [x] **Round 3 终审（R3-1 REJECT：TVS6 1SMA4752A 动态电阻钳位失效 R3-1-01、F2 环内 LOFC 5ms 窗口过压 R3-1-02、R1-13 未决；R3-2 SIGN-OFF WITH CONDITIONS 文档勘误；R3-3 器件 CONDITIONAL/PCB NO：面积账/F2 降额/C_DC Irms）→ ECO-007 生效（v1.6）→ 实施（EDA/FW/SIM/BOM）→ 集成回归 ALL_PASS**：TVS6 SMAJ26A（≤32.68V）、F2 回退反馈点后 + 固件 0.10Ω 补偿、LOFC 0.2ms/0.25×、硬件 Vout OVP 0x0D（57.9V）、CV 过冲封波 300/100mV（E7-10，§1.2 判据修订）、板框 160×110、BOM v1.6（81 行/213 件，43/43，¥259.59–446.35）、EDA 139 器件/74 网/361 连接（verify 64/64，DRC 0 error/5 warn）、固件 431 项、Skill v0.5
- [x] **Round 4 独立终审（已完成）→ 条件签核**：R4-1/R4-2 `SIGN-OFF WITH CONDITIONS`、R4-3 器件 CONDITIONAL / PCB NO；条件项已闭环于 POLISH 批次（文档/BOM 文案勘误与记录，不改电路/逻辑/参数值）；tag `order-ready-v1.6` 由负责人打（仅代表器件可条件下单 + 设计可进 PCB 阶段）
- [ ] **4 层 PCB 布局布线/DRC/Gerber/DFM**——**1:1 封装锁实/courtyard 核算已完成（docs/21）**：160×110 平面摆位次级区 **95.09% > 85% 门禁（FAIL）**；跨带 U4/PS1 铜距实测 3.46/3.28 mm（D-01/D-02）；OLED 立柱干涉（H-01）；**建议 ECO-008 草案：板框 180×120 → 72.79%（PASS）**，待签核；**EDA 建板探针已跑通（docs/21 §11：副本 139 器件/74 网/4 层/180×120 板框/1:1 包络粗摆，`hardware/eda/main_power_pcb/`，非最终布局、无 Gerber）**；**Step 2.8 官方极速自动布线器能力量测**：粗摆基线上 skipNets 8 难网后 10.7 s 布完、Connection Error 72→16 网（358→56 叶）、Clearance 不新增；**Step 2.9 极速引擎规则化能力量测**：网络类分档线宽 30/20/12/8 mil 生效、只布 L1/L2、L15 自动新建 GND 整层平面铺铜（走线 6→1475、过孔 2→383、覆铜 1→2，DRC 同 Step 2.8），残余 16 网/PGND 平面/隔离带 3 件例外未收口（非正式布线）；正式布局/布线/铺铜/DRC 清零/Gerber 仍等 ECO-008 签核 + Round 5；打板需负责人/甲方确认（PCB 打板仍 NO，R-07）
- [ ] **固件 ARM 编译**（安装 `arm-none-eabi-gcc` + STM32CubeF1 HAL，真 HAL 下核对 API 名并上板）
- [ ] 打样焊接、分级上电、实测记录（`hardware/test/`；含 ISR ≤35µs、ADC 相位校准、Rsh Kelvin 四线、T1/L1–L3 LCR/偏置、TVS6/R9 缓升过压 26.4→45.4V、硬件 OVP 注入 58V、F2 热脱扣/开路/复位、PTC 补偿 J2 端校准、1.2W 静区与 F2 恢复阶跃录波）
- [ ] 多模型对比（需 API key）、演示视频、Skill/参赛材料终稿
- [ ] 案例 3 `Iout 0.5A` OCP 规则失败处置（重定 RP1/Rsh/INA240 或 ECO 豁免）＋ EDA 子图增量改版

## 残余风险（R-01…R-08 见 ECO-005 §3；R-09…R-12 见 ECO-006 §2；R-13、R-14 见 ECO-007 §2/§1.2）

| 编号 | 项 | 处置 |
| --- | --- | --- |
| R-01 | PS1 B2412S 输入仅靠稳态保护，强浪涌下仍可能过压 | 接受（实验室 24V 适配器）；v2 改宽压隔离模块；EVT 记录 |
| R-02 | Rsh 为 2 脚 2512，无独立 Kelvin 网络 | 强制 PCB Kelvin 规则 + EVT 四线毫欧计验收（<1 mΩ，±1.5%） |
| R-03 | 12V/1.0A 冷启动不支持 | 维持；先空载/轻载启动再接满载 |
| R-04 | Buck 8 个极端容差角 fc 455–460Hz（`pass_fc460`），Boost 25W 稳态均值 −0.22V | 维持 ECO-003 豁免记录，EVT 用实际 L/C/ESR 复核 |
| R-05 | 10kHz ISR（约 6–8 次 64 位除法，估算 25–55µs）未经 ARM 实测 | EVT 必测（GPIO 翻转 ≤35µs），超标按 docs/15 §7 优化 |
| R-06 | HAL 未用真实 STM32CubeF1 编译 | hal_stub 语法检查（非真实 HAL）；上板前须真实 HAL 编译 |
| R-07 | 4 层 PCB 布局布线/Gerber 未做 | 下一阶段（PCB 阶段，160×110mm），R-07 闭环后方可打板 |
| R-08 | 多模型对比、演示视频、实测数据未产生 | 无 API key/实机，不编造；模板已备 |
| R-09 | TVS6/R9 持续过压故障（非瞬态）过应力；瞬态浪涌按 SMAJ26A 自洽钳位 ≤32.68V（≤35V） | 输入故障工况；EVT 限流源 26.4→45.4V 缓升测 VIN_U9/电流；SMAJ26A 400W 脉冲对照（P_TVS6 18.9–21.1W、P_R9 7.36–10.99W） |
| R-10 | F2 60V/2.0A PTC 高温降额：**25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A** | ≤60℃ 环温、远离热源 ≥8mm；OCP 1.16A 先动作；EVT 测温升；>55℃ 且需 ≥1.4A 回负责人改 2.5A 档 |
| R-11 | L2 Isat≈2.5A、L3≈1.55–1.6A 临界（自绕磁环，AL ±8% 可能下移） | 逐只 LCR/直流偏置抽测筛选；不达标改 T184-26 或回 ECO，不得擅自改电感量 |
| R-12 | Boost 1.0–1.5W 静区（CV/DCM）：1.2W→25W 最低 51.19V/iL 2.203A/恢复 43.9ms；25W→1.2W 恢复 430.7ms；**仅影响 Vboost 母线，Vout 由 Buck 维持，除非 Vout≥48V 且从静区直接阶跃到重载** | v1.6 不改（与 slew/封波无关）；操作限制“避免 1.0–1.5W 长时间稳态后直接 ≥5W 阶跃”；EVT 录波；需 v1.7 无扰复位或 ECO 决策 |
| **R-13** | 反馈极端单点开路（Rsh 断/分压断线）0.2ms LOFC 内 L3 峰流：12V/1A **5.3A**（0.3ms 含 1 拍 7.3A）、5V/1A 5.9A、0.5V/1A 6.3A、55V/0.45A 1.0A（超 L3 Isat 短暂） | 双故障（反馈断 + 保护窗）；EVT 不主动注入；F2 脱扣不触发 LOFC（环外） |
| **R-14** | F2 环外压降补偿残差（固件 0.10Ω/150mV）：实阻 0.02–0.12Ω → 1A **+80/−20mV**（0.45A +36/−9mV） | 精度口径 J2 端 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)；EVT 实测校准 `BUCK_PTC_COMP_MOHM`（偏正可选 0.07Ω） |

## 许可

- 代码（`tools/`、`firmware/` 等）：MIT License（根目录 `LICENSE`）
- 文档（`docs/`、`README.md`）：CC-BY-4.0（见 [docs/LICENSE.md](docs/LICENSE.md)）
