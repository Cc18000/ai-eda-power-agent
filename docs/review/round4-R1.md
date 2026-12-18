# Round 4 终审评审 · R4-1（电气 / 应力 / 闭环签核）

| 项 | 内容 |
|---|---|
| 评审员 | Round 4 终审评审员 R4-1（电气/应力/闭环签核） |
| 日期 | 2026-12-19 |
| 被审基线 | HEAD `1bef751`（v1.6，ECO-007 生效，含 §1.1 追加 E7-10 / E7-03 修订、§1.2 负责人裁定） |
| 评审对象 | `hardware/eda/main_power/Netlist_main_power.net`、`verify_main.json`、`drc_summary.json`、`lcsc_sync_report.json`、`netlist_diff_v15_v16.json`、`BOM_main_power.csv`、4×SVG；`hardware/bom/BOM_v1.6.csv`、`LCSC_MAP_v1.6.json`、`ORDER_CHECKLIST_v1.6.md`、`bom_v1.6_check.json`；`firmware/app/app_logic.c/.h`、`app_ctrl_params.h`、`tools/test/test_app_logic.c`；`tools/sim/sim_eco007.py`、`out/eco007_report.md`、`eco007_results.json`；`docs/ECO/ECO-007.md`、`docs/review/round3-R1.md`、`docs/20`、`docs/14/15/11/19`、`docs/验收表.md`、`README.md`、`firmware/README.md`、`SKILL.md` |
| 约束 | 只读项目文件；未改代码/文档/网表/BOM、未 commit、未提问；仅写本文件、`.workbuddy/overnight/reviewer-R4-1.md`、`.workbuddy/overnight/tmp_R4_1/` 下脚本/产物，并更新心跳 |
| 目标 | 对“元器件方案 + 原理图 + BOM v1.6 可交甲方下单元器件”签核；**PCB 打板仍为待办（R-07），不在本次评价内** |

---

## 1. 终审结论（先行摘要）

> **结论：SIGN-OFF WITH CONDITIONS（电气/闭环视角：v1.6 可交甲方下单元器件；条件为文档口径订正与低设定 F2 开路验证补强，均不涉及换料/改原理图）。**
>
> - **R3-1-01（TVS6 钳位）→ ✅ 关闭**：网表 TVS6=SMAJ26A（C283898，DOWO，真实库件），1=K→`VIN_U9`、2=A→`PGND`；自洽复算 45.4V 浪涌下 `VIN_U9` = 29.83–**32.65V**（含 20mA 负载；ECO/sim 无载口径 32.679V），**余量 ≥2.32V ≤35V**；P_R9 6.88–10.41W、P_TVS6 18.3–20.5W（脉冲）；正常 26.0V→25.34–25.67V、26.4V→25.74–26.07V（<Vbr_min 28.9V 不导通）；R-09 已如实改述（持续过压故障）。
> - **R3-1-02（F2/LOFC/过冲封波）→ ✅ 关闭**：`VOUT_F`（C3*/L3-2/Rsh-1/U7-8）、`VOUT`（Rsh-2/F2-1/R1/R5/U7-1）、`VOUT_TERM`（F2-2/J2-1）、无 `VOUT_PRE`；F2 脱扣时反馈环经 Rsh 0.05Ω 仍闭合；LOFC 2 tick=0.2ms、`(duty≥0.90‖burst)&&Vout<0.25×Vref` 仅后备；过冲封波 300/100mV 仅 CV 路径；独立重跑 `sim_eco007` 复现 **12.758V(+0.758)/55.426V(+0.426)、不触 OVP/FAULT/LOFC**，与 §1.2 裁定（≤Vset+0.8V）一致；旧拓扑反事实 101.8V/15.1A（0.1V 模型差，已说明）记录在案；R-12/R-13/R-14 如实。
> - **R1-13（硬件 Vout OVP）→ ✅ 关闭**：`OVP_REF`=2.811V、阈值 57.9V（±1% 最坏 **56.67–59.21V**，ECO 写 56.8–59.1V 差 ≤0.14V）；55V 正常 2.669V < 2.811V 不误触；U8-7 与 U8-1 开漏线与 BKIN，固件 `Vout>56V`→0x0D；比较器偏置/滤波延迟 ≈0.02–0.19ms（τ=49.5µs），可接受。
> - **E7-03**：`vref_comp=vref+min(Iout×0.10Ω,150mV)` 仅用于 CV（前馈/误差/burst 中心/封波阈值），保护/OVP/CC/LOFC 用原 vref/vset（源码核实）；残差 1A **+80/+30/−20mV**（R=0.02/0.07/0.12Ω）、0.45A +36/+13.5/−9mV；精度口径已改 ±(1%+80mV)/±(1%+100mV)；合理。
> - **全图回归**：139 器件/74 网/361 连接、0 单脚网、NC **28** 脚（独立枚举 U1 16+U5 4+U6 3+U7 1+T1 2+J3 2）、隔离 25/49 网无交集、仅 T1/U4/PS1 跨侧；`verify_main` 64/64、DRC 0 error/5 warn（96+28）；`BOM_main`↔`BOM_v1.6` LCSC **139/139**（135+4 自绕）、C99=0、无旧料；v1.5→v1.6 独立 diff 精确等于 ECO-007；主机测试自编译 **25+318+88=431 checks, 0 failed（-Werror）**；`eco007` 结果与仿真报告一致。
> - **新发现**：MINOR×2（R4-1-01 低设定 F2 开路/卸载过冲与软 OVP 边界未覆盖；R4-1-02 BOM v1.6 家族仍写“残差 ±0.05V@1A”与 §1.1 不一致）、NIT/记录×3（R4-1-03 数字口径；R4-1-04 硬件 OVP 阈值/时序与脉冲应力记录项；R4-1-05 Q6 短路残余登记项）。无 BLOCKER/MAJOR。

---

## 2. 方法、自建证据链与已执行命令

全部从零自建（不复用 `verify_main.py`/`tmp_RR*` 结论；仅把 `verify_main.json` 作为被审对象交叉比对）。脚本/产物在 `.workbuddy/overnight/tmp_R4_1/`：

| 脚本/产物 | 作用与自检结果 |
|---|---|
| `parse_r41.py` → `r41_parsed.json` | 独立 Protel2 解析（`[`/`]` 器件块、`(`/`)` 网络块）。自检：**139 器件 / 74 网 / 361 引脚连接；重复归属 0；单脚网 0；空网 0；无引脚器件 0** |
| `cmp_r41.py` | `verify_main.json` 的 74 网成员 vs 自解析 **完全相等**；`BOM_main_power.csv`（61 行/139 位号）↔ 网表 ↔ `BOM_v1.6.csv` LCSC 三方 **0 差异**；网表文本扫描（C99=0，无 1SMA4752A/C49242706/C48580927/GOODWORK/VOUT_PRE/MF-R110/C356769/C208481/C3767651） |
| `calc_r41.py` → `calc_out.txt` | TVS6/R9 自洽钳位表；硬件 OVP 阈值最坏/偏置/滤波时序；PTC 残差；隔离洪泛；关键网成员；应力算术 |
| 自解析 v1.5→v1.6 diff（`git show HEAD~1:…net` → `v15.net`） | 器件 137→139、网 73→74、连接 356→361；仅 +R10/R11；+OVP_REF/+VOUT_TERM、−VOUT_PRE；**pin→net 变化 15 脚**（C3-1,C3B-1,C3C-1,C3D-1,F2-1,F2-2,J2-1,L3-2,R10-1,R10-2,R11-1,R11-2,U8-5,U8-6,U8-7）；LCSC/PARTTYPE 仅 TVS6（C49242706→C283898）；66 网逐脚不变 |
| 主机测试自编译（gcc 输出到 `tmp_R4_1`，未动 `build/`） | core **25**、app_logic **318**、bsp_logic **88** = **431 checks，0 failed**，`-std=c99 -Wall -Wextra -Werror`；源码 CHECK 计数：LOFC 16+21=37、slew 12、PTC 9、HW OVP 21、过冲封波 29（与文档一致） |
| `sim/sim_eco007.py`（复制到 tmp，仅写 tmp/out） | 独立重跑：`tvs6 pass=True VIN_U9_max=32.679 margin=2.32`；`F2 safety=True strict(+0.6V)=False`；12V 12.758/+0.758、duty 0.1954、iL 1.045、OVP/LOFC 否；55V 55.426/+0.426、duty 0.8836、iL 0.483、OVP/LOFC 否；相位扫描 +0.4865…+0.7575；200mV 备选 12.3675/55.2973；旧拓扑 5ms 101.8V/15.1A、0.2ms 14.5V/5.3A；LOFC 0.2ms iL 5.3/5.9/6.3/1.0A；PTC 最坏 [−20,+80]mV |
| `f2_low_vset.py`、`load_release_low_vset.py` | 同一模型外推低设定（0.5–24V/1A）F2 开路与 1A→0.2/0.05A 卸载（见 §3.4，R4-1-01） |
| 只读工具 | `power_calc.py`（7/7，η 0.790、Iin 1.32/1.44A）、`rule_check.py` 23/23 PASS、`test_skill.py` 8 tests OK |

运行前后 `git status --short`：仅多出同行评审员 `docs/review/round4-R2.md`、`round4-R3.md`（未跟踪，非本评审产物）；本评审未改任何跟踪文件。

---

## 3. 必查 1：Round 3 三项关闭验证

### 3.1 R3-1-01 → E7-01（TVS6=SMAJ26A，C283898）

**网表核实（独立解析）**：`TVS6`：`PARTTYPE=SMAJ26A_C283898`、`Supplier Part=C283898`、`Manufacturer=DOWO(东沃)`、`Value=SMAJ26A 26V TVS`、`Supplier Footprint=SMA(DO-214AC)`；`VIN_U9`={C_A1-1, R9-2, **TVS6-1**, U9-1}；`PGND`(27 脚) 含 **TVS6-2**。库件引脚文本 1/2，按单向 TVS 约定 pin1=K→VIN_U9、pin2=A→PGND（与 TVS2–TVS5 同向；PCB/装配按丝印色带复核）。`R9`=22Ω ±1% 1W 2512（C175252）`VIN_PROT`→`VIN_U9`。TVS2–TVS5 仍 SMAJ33A C143131 ×4，Value 已改“×4：TVS2–TVS5 逆变钳位，ECO-006 起不含 TVS6”（R3-1-03 文案已修）。

**独立复算**（`I=(VIN_PROT−V)/22 − I_load`、`V=Vbr+Rd·I`，Rd=(42.1−28.9)/9.8=1.3469Ω，三点 Vbr=28.9/30.4/31.9V；U9 负载 20mA）：

| VIN_PROT | VIN_U9（Vbr 低→高） | I_R9/TVS6 | P_R9 | P_TVS6 | ≤35V |
|---|---|---|---|---|---|
| 26.0V（负载 15/20/30mA） | 25.67 / 25.56 / 25.34V | 0（不导通） | 4.95–19.8mW | 0 | ✅ |
| 26.4V（上限） | 26.07 / 25.96 / 25.74V | 0（不导通） | 4.95–19.8mW | 0 | ✅（26.07V 略高于 Vrwm 26V 0.07V，μA 级漏流，压降可忽略） |
| 35.0V | 29.23–32.05V | 0.114–0.242A | 0.29–1.29W | 3.65–7.09W | ✅ |
| 40.0V | 29.52–32.34V | 0.328–0.457A | 2.37–4.59W | 10.61–13.48W | ✅ |
| 45.4V（TVS1 SMBJ28A Vc） | 29.83–**32.65V** | 0.559–0.688A | 6.88–10.41W | 18.27–20.52W | ✅ **余量 2.35V** |

- 与 ECO/sim 口径（不计 20mA 负载）对照：45.4V→**32.679V**（余量 2.32V）、P_R9 7.36–10.99W、P_TVS6 18.9–21.1W；两种口径一致，负载计入后更保守（电压略低）。
- 若按规格书 Ipp=9.5A（Rd=1.3895Ω，见 R4-1-03）：45.4V→32.676V（无载）/32.65V（含载），P_R9 6.86–10.37W、P_TVS6 18.25–20.50W —— **结论不变**。
- 脉冲量级：TVS6 18.3–21.1W ≈ 400W(10/1000µs) 的 4.6–5.3%；R9 6.9–11.0W（≈10–15mJ）。量级合理；**R9 规格书脉冲曲线未附**、TVS6 按 DOWO 页面参数，列入 EVT/来料核对（R4-1-04）。
- 旧 1SMA4752A 对照（40.4–41.5V/6.6–8.4W）在 `eco007_report.md` §1.2 与文档中保留为“已作废/FAIL 对照”，如实。
- **R-09 改述核实**：`docs/验收表.md:74`、`README.md:137`、`docs/14:246`、`docs/19:376` 均改为“持续过压故障（非瞬态）下 R9/TVS6 可能过应力；瞬态浪涌按 SMAJ26A 自洽钳位 ≤32.679V（余量 2.32V）；EVT 26.4→45.4V 缓升测试”；`ECO-007.md:26` 记“R-09 改述 … 瞬态按 E7-01”。**如实**。

**判定：R3-1-01 ✅ 关闭**（仿真/网表/文档口径自洽；EVT 缓升注入仍为待做项，非签核阻塞）。

### 3.2 R3-1-02 → E7-02 / E7-04 / E7-10

**拓扑核实（独立解析，v1.6）**：

| 网络 | 成员 |
|---|---|
| `VOUT_F`(7) | C3-1, C3B-1, C3C-1, C3D-1, L3-2, Rsh-1, U7-8(IN+) |
| `VOUT`(5) | Rsh-2, U7-1(IN−), R1-1, R5-1, F2-1 |
| `VOUT_TERM`(2) | F2-2, J2-1 |
| `VOUT_PRE` | **不存在**（v1.5→v1.6 删除） |

- 电路论证：F2 在电压反馈点（`VOUT`，经 Rsh 0.05Ω 接 C3）之后。F2 脱扣时 J2 被隔离，C3 仍经 Rsh（0.05Ω）接 `VOUT`/R1/R5/U7-1，反馈环保持闭合；剩余预负载 R5 10k ∥ (R1 100k+R6 5.1k) = **9.131kΩ**；不进入开环/占空比饱和，无高压台阶。旧 5ms 环内路径（VOUT_PRE 无泄放、OCP 盲区）已不存在。
- 固件核实（`app_logic.c/.h`）：`APP_LOOP_OPEN_DUTY_Q16=58982(0.90)`、`APP_LOOP_OPEN_COUNT=2`、`APP_LOOP_OPEN_VOUT_DIV=4`（`vout×4 < vref`）、`APP_LOOP_OPEN_SOFT_VREF_PCT=90`；调用点 `BUCK_SOFT`/`RUN`；`APP_FLT_LOOP_OPEN=0x0C` 全关锁存。过冲封波 `BUCK_OVERSHOOT_GUARD_MV=300`/`BUCK_OVERSHOOT_RELEASE_MV=100`：CV 路径（`!buck_in_cc`）`vout>vref_comp+300mV`→`ovs_suspend=1` 立即 `duty=0`（冻结 biquad/不经 slew/抑制 burst）、`<vref_comp+100mV` 解除；CC 下清零不生效；`vref_comp=vref+min(Iout×0.10Ω,150mV)`。
- **独立重跑 `sim_eco007`（tmp 副本）结果**：与 `eco007_results.json`/报告一致 —— 12V/1A F2 开路峰 **12.758V（+0.758V，相位扫描 +0.4865…+0.7575V）**、duty max 0.1954、iL 峰 1.045A、不触软 OVP（14V，余量 1.24V）/FAULT/LOFC；55V/0.45A 峰 **55.426V（+0.426V）**、duty max 0.8836、iL 0.483A、不触 OVP（57V，余量 1.57V）/LOFC；长时开路稳态 12V 12.0V/55V 55.0V；恢复 F2 跌落 1.559/1.182V（既有带宽/C3 限制，记录不入判据）；旧拓扑 5ms 反事实 **101.8V/15.1A**（R3-1 为 101.7V/15.1A，0.1V 模型差已注明）、55V 设定 67.2V/2.1A；0.2ms 反事实 14.5V/5.3A。
- **§1.2 裁定自洽性**：严格目标 ≤Vset+0.6V 在 12V 为 +0.758V → 原目标 FAIL；负责人 §1.2 将判据修订为“F2 开路峰 ≤Vset+0.8V 且不触 OVP/FAULT”，+0.758V 满足（余量 0.042V），并明确“恢复 F2 跌落 1.56V/5.52ms 仅记录不入判据”。该裁定为明示的管理决策、未隐藏失败数据，判据本身与物理结果（软 OVP 14V 余量 1.24V、C3 100V、L3 Isat 1.5A）协调，可接受；须保留“E7-10 原 +0.6V 目标 FAIL”记录（文档已保留）。
- R-12（Boost 1.0–1.5W 静区 51.19V/2.203A/43.9ms、430.7ms）、R-13（LOFC 0.2ms 后备：12V/1A iL 5.3A、5V 5.9A、0.5V 6.3A、55V 1.0A；双故障，EVT 不主动注入）、R-14 在 §8 核对如实。
- **适用范围缺口见 R4-1-01**：12V/1A、55V/0.45A 两点已证；同一模型外推到 0.5–5V/1A 时过冲 +1.07…+2.08V，0.5V/1A 峰 2.575V>软 OVP 2.5V（52ms）→ 预测 FAULT 0x02。属低设定/故障工况下的验证覆盖与口径问题，不改变拓扑/器件安全结论。

**判定：R3-1-02 ✅ 关闭**（F2 开路失效模式本身消除；附条件：R4-1-01 限定判据适用设定范围并补低设定验证）。

### 3.3 R1-13 → E7-05（硬件 Vout OVP）

**网表核实**：`OVP_REF`={U8-6(2IN−), R10-2, R11-1}；`R10`=1.74kΩ ±1% 0805（C17395，1=`3V3`→2=`OVP_REF`）；`R11`=10kΩ ±1% 0805（C17414，1=`OVP_REF`→2=`GND`）；`VOUT_ADC`={RS1-2, C31-1, U8-5(2IN+), U1-25}；`VOUT_DIV`={R1-2, R6-1, RS1-1}；`BKIN`={U8-1(1OUT), U8-7(2OUT), R_OCP-2(上拉 3V3), C_BKIN-1(100pF→GND), U1-1, U1-2}；`U8` 8=5V_SEC、4=GND、2=OCP_TH、3=IOUT_ADC。U8-5/6 已移出 GND，U8-7 不再 NC（NC 29→28）。

**独立复算**：

| 项 | 结果 |
|---|---|
| `OVP_REF` 标称 | 3.3×10k/(1.74k+10k) = **2.8109V**；Vout 分压比 R6/(R1+R6)=0.048525（20.61:1）→ 阈值 **57.93V** |
| ±1%（R10/R11/R1/R6 最坏组合） | **56.67–59.21V**（ECO/文档写 56.8–59.1V，差 ≤0.14V；对 55V 额定余量 ≥1.67V，对 65V Vboost 低 ≥5.8V） |
| 若计入 3V3 容差 ±2% / ±3% | 55.53–60.40V / 54.97–60.99V（仍 <65V Vboost、≪100V C3；建议 EVT 实测 3V3 与阈值） |
| 正常 55V（含 PTC 补偿 +45mV@0.45A、+100mV@1A） | VOUT_ADC = 2.669V / 2.671–2.674V < 2.811V（余量 ≥137mV）；55.43V 卸载峰→2.690V，余量 121mV → **不误触** |
| 65V（Q6 短路） | VOUT_ADC=3.154V < ADC 满量程 3.3V(68.01V) 且 < U8 绝对最大 5.3V |
| 比较器偏置/失调 | IIB ≤250nA ×(R1∥R6+RS1=4.95kΩ)=1.24mV（折 Vout 0.026V）；Vos ≤5mV（折 0.10V）；均可忽略 |
| VICR | 25℃：VCC−1.5=3.5V，余量 0.69V；全温：VCC−2.0=3.0V，余量 **0.19V**（>0，需 EVT 复核 2.811V 全温输入合规） |
| 响应时间 | `VOUT_DIV` 源阻 R1∥R6=4.85kΩ + RS1 100Ω = 4.95kΩ；C31 10nF → **τ=49.5µs**；55→65V 阶跃过阈 17µs、12→65V 约 100µs、55→58V 临界 185µs；+LM393 1–2µs + C_BKIN/R_OCP τ=1µs → **≈0.02–0.19ms**，≤软件 OVP 200µs、远短于任何热损坏时间；**可接受** |

**固件核实**：`APP_FLT_HW_OVP=0x0D`、`APP_HW_OVP_VOUT_MV=56000`；`BKIN` 有效时 `in->vout_mv>56000 → 0x0D，否则 0x01`；锁存/全关/复位同其它 FAULT；OLED `FAULT 0D HW_OVP`。`test_hw_ovp_bkin` 21 CHECK 全过（57V→0x0D、12V→0x01、56000/56001 边界、跨 tick 不复用旧值）。因 `vout_mv` 与 `VOUT_ADC` 同分压，跳闸时读数 ≈57.9V 稳定 >56V，0x0D/0x01 分类鲁棒（3V3 容差同时作用于两者）。

**残余（R4-1-05，记录不重开）**：Q6 D-S 短路时硬件 OVP 仅封波（≈0.02–0.1ms 内），Vboost 65V 经 L3—短路 Q6—`VOUT`—F2—J2 的直流通路仍存在；Vboost（C2 220µF+C2B 10µF=230µF）经 R4 22k∥(R3+R8=104.3k)=18.13kΩ 泄放，τ≈4.17s → 65→55V 约 **0.70s**（65→60V 约 0.33s，F2 60V 额定短时超 8%）；C3 65V/100V、R5 0.42W/1W 安全。即“硬件封波独立性”缺陷已关闭，但“Q6 短路输出≈Vboost 的直流残压”未被硬件 OVP 消除，建议登记残余/EVT 记录。

**判定：R1-13 ✅ 关闭**（硬件 Vout OVP 已实现并经网表/计算/固件测试核实；原“无硬件 OVP”缺陷消除；EVT 注入 58V 待做）。

### 3.4 低设定外推（R4-1-01 证据，同一模型副本）

`ov_guard=300/100mV`（未含 PTC 补偿，真实固件 F2 断开后 `vref_comp` 由 +100mV 回 0，对峰影响 ≤0.1V）：

| Vset（1A 负载） | F2 开路峰 | 过冲 | 高于软 OVP（Vset+2V） | 开路后 60ms 尾值 | 备注 |
|---|---|---|---|---|---|
| 0.5V | 2.575V | **+2.075V** | 2.50V 以上 **52.3ms → 预测 FAULT 0x02** | 2.495V | 软 OVP 2.5V 被越；C3 安全 |
| 1.0V | 2.859V | +1.859V | 0ms（距 3.0V 仅 **0.14V**） | 2.770V | 真实固件 +100mV pre-open 时可逼近/触阈 |
| 2.0V | 3.542V | +1.542V | 0ms（4.0V） | 3.432V | |
| 3.0V | 4.330V | +1.330V | 0ms（5.0V） | 4.196V | |
| 5.0V | 6.073V | +1.073V | 0ms（7.0V） | 5.886V | 在 0.5–55V/1A 包络内 |
| 12.0V | 12.758V | +0.758V | 0ms（14V） | 12.365V | 与报告一致 |
| 24.0V | 24.621V | +0.621V | 0ms（26V） | 23.998V | |
| 55.0V/0.45A | 55.426V | +0.426V | 0ms（57V） | 54.999V | 与报告一致 |

- 物理：L3 储能 ½×2.2mH×1A²≈1.10mJ，C3 240µF、ESR 0.30Ω → ESR 台阶 0.30V 与电感储能抬升不随 Vset 成比例缩小；封波只能停止后续开关，不能吸收已储能。故 ≤Vset+0.8V / 不触 OVP 仅对 **Vset ≳ 11V** 成立（12/24/55V 满足），5V 及以下不成立；器件应力仍远低限值（峰 ≤6.1V、iL ≤1.02A < Isat 1.5A、C3 100V）。
- 卸载（负载仍在，同模型）：1A→0.2A/0.05A 在 0.5–24V 峰值 +0.48…+1.60V，均不触软 OVP；1A→空载（仅 9.13k）与 F2 开路同。残压经 9.13k×240µF 衰减 τ≈2.2s；PTC 冷却复位通常数秒以上，届时已回落。属既有 LC 特性（非 ECO-007 引入），但 0.5V/1A 下正常“卸载到空载”也可能触 0x02，建议在条件项处理。

---

## 4. 必查 2：E7-03 PTC 补偿

- 源码核实（`app_logic.c:429-436, 499-613`）：`app_logic_ptc_comp_mv(iout_ma)=min(iout_ma×100/1000, 150)`（uint64 截断，保守）；`vref_comp=vref+comp` 用于：前馈 `d_ff`、CV 误差 `err_mv`、burst 滞回带 ±33mV、burst 脉冲 `buck_burst_dp_q16`、过冲封波阈值（+300/+100mV 相对 `vref_comp`）。保护/OVP 用 `ps_protect_mask(… vout_ovp_set, …)`（由 vset/包络，非 vref_comp）；LOFC 用 `c->vref_mv`；CC 用 `ilim` 与原 vref；状态/软启 vref 斜坡不受影响。
- 独立复算残差（实阻 0.02/0.07/0.12Ω，补偿 0.10Ω）：

| 工况 | 补偿量 | 残差（R=0.02/0.07/0.12Ω） | 相对设定 |
|---|---|---|---|
| 1.0A | +100mV | **+80 / +30 / −20mV** | +0.67%/+0.25%/−0.17%（12V）；+16%/+6%/−4%（0.5V 档，受 ±100mV 口径覆盖） |
| 0.45A | +45mV | +36 / +13.5 / −9mV | +0.07%/+0.03%/−0.02%（55V 档） |
| 1.16A（OCP 边界） | +116mV | +92.8 / +34.8 / −23.2mV | — |

- 精度口径：`docs/验收表.md:25,35`、`README.md:18`、`docs/14:144`、`docs/15:50`、`firmware/README.md:90,106`、`SKILL.md:22` 均为“J2 端 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)”；R-14 如实（1A +80/−20mV、0.45A +36/−9mV）。**但与 BOM v1.6 家族不一致，见 R4-1-02**。
- 是否抵消 Rsh 后环外压降（F2 0.02–0.12Ω）：合理——F2 位于反馈点之后，固件把 VOUT 参考抬 `I×0.10Ω` 使 J2≈目标；补偿取 0.02–0.12Ω 中点 0.10Ω，最坏残差 ±80mV；150mV 上限在 I≤1.5A 内不触发（1.16A 时 116mV）；仅 DC 前馈不改环路零极点（sim_loops 仍 65/65+13/13，D3 容差不变）。
- 交互核实：55V/1A 设定（若用户设 55V/1A 超 25W 包络，固件限 0.45A）与 55V/0.45A：VOUT=55.045V，距硬件 OVP 最小阈值 56.67V 余量 1.62V；55.1V（1A 补偿 100mV）余量 1.57V；封波阈值 55.4V 仍在阈值下。正常不误触。

**判定：E7-03 实现与残差口径 ✅ 成立**（BOM 文案不一致列 R4-1-02）。

---

## 5. 必查 3：全图回归

| 项 | 独立结果 | 判定 |
|---|---|---|
| 网表规模 | **139 器件 / 74 网 / 361 引脚连接**；重复归属 0、单脚网 0、空网 0、无引脚器件 0 | ✅ |
| NC 脚 | 独立枚举未入网引脚：U1 16（4,9,10,11,12,13,16,17,21,23,24,31,32,34,35,36）+U5 4（1,4,8,14）+U6 3（1,5,8）+U7 1（4）+T1 2（2,5）+J3 2（1,2）= **28**，与 DRC `CHECKFLOATPIN` 28 一致；U8 8 脚全接 | ✅ |
| 隔离 | `PGND` 27 脚、`GND` 66 脚；洪泛（跨侧器件不传播）：PGND 侧 25 网 / GND 侧 49 网，**交集 0、未分类 0**；跨侧器件仅 **T1、U4、PS1**（T1: 1→T1_P,3→SW_B,4→SEC_A,6→SEC_B；U4: 1→3V3,2→PWM_A_MCU,3→PWM_B_MCU,4→GND,5→PGND,6→PWM_B,7→PWM_A,8→5V_PRI；PS1: 1→VIN_PROT,2→PGND,4→GND,6→12V_RAW）；其他器件无跨侧 | ✅ |
| 关键网成员 | `VOUT_F`/`VOUT`/`VOUT_TERM`/`OVP_REF`/`VOUT_ADC`/`VOUT_DIV`/`BKIN`/`OCP_TH`/`VIN_U9`/`VIN_PROT`/`SD_BUCK`/`Q8_G`/`RECT_P`/`T1_P`/`SW_A`/`SW_B`/`3V3`/`5V_SEC`/`5V_PRI` 全部与设计一致（见 §3.1/3.2/3.3；`SD_BUCK`={RSD3-2,U5-11}、`SD=GND`；`Q8_G`={Q8-1,RQ8GS-1,Q9-3,D13-2}；`RECT_P` 含 Q8-3/RQ8GS-2/D13-1） | ✅ |
| `verify_main.json` | components 139、nets 74、pin 361、key 64/64、failures {}、problems []、pass true、bom16_lcsc_match 139、mismatch []、legacy_c99_hits []；其 `nets` 与自解析 **74/74 完全相等** | ✅ |
| DRC | 0 error / 5 warn：ATTRMATCHCODE 4 组 30+30+30+6=**96**；CHECKFLOATPIN 1 组 **28** 脚；无 NETOBJECTONGRID | ✅ |
| `lcsc_sync_report.json` | pass=true；139=matched 114+replaced 16+placeholder 9（F1、C_DC1/2、C2/C3 符号占位；L1/L2/L3/T1 自绕；TVS6 已为真实库件不再占位） | ✅ |
| BOM 三方对账 | `BOM_main_power.csv` 61 行/139 位号 ↔ 网表 139/139（LCSC 0 差异）↔ `BOM_v1.6.csv` 139/139（135 真实编号 + 4 自绕）；bom_crosscheck exact 135/placeholder 4 | ✅ |
| BOM v1.6 自检 | 81 行 / 213 件 / 展开 243 位号唯一；`bom_v1.6_check.json` pass=true、43/43 checks、problems []、预算 259.59–446.35 ≤500 within_cap=true；TVS6=C283898、R10=C17395、R11=C17414 独立行；F2 降额四档（25/60/70/85℃=2.0/1.32/1.16/0.90A）；C_DC 列“下单前规格书截图核对（每只 0.74A rms@50kHz）”；v1.2–v1.5 文件在 HEAD diff 中 0 改动 | ✅ |
| v1.5→v1.6 独立 diff | 见 §2：仅 ECO-007 预期变化；C3B/C3C 值/BOM 对照 C55565695 与网表一致 | ✅ |
| 网表文本 | C99 命中 0；`1SMA4752A`/`C49242706`/`C48580927`/`GOODWORK`/`VOUT_PRE`/`MF-R110`/`C356769`/`C208481`/`C3767651` 均不存在；TVS2–5 Value 文案已改 ×4 | ✅ |
| 固件主机测试 | 自编译 core 25 + app_logic 318 + bsp_logic 88 = **431 checks, 0 failed**（`-Werror`）；新增断言计数与文档一致（LOFC 16+21=37、slew 12、PTC 9、HW OVP 21、过冲封波 29）；`last_run.log` 入库（ALL_PASS，431 checks） | ✅ |
| 仿真 | 独立重跑 `sim_eco007` 复现全部关键数（§3.2）；`eco007_report.md` 记 E7-10 严格 +0.6V 12V FAIL 与 §1.2 裁定 | ✅ |
| SVG/zip | 4 个独立 SVG（197,801/210,865/141,420/245,219 B）；页 3 含 SMAJ26A、页 4 含 OVP_REF/R10/R11、页 2 含 VOUT_TERM；无 VOUT_PRE/1SMA4752A；仓库无 `*.zip` | ✅ |

---

## 6. 必查 4：应力表关键项（独立算术/网表核对，无新超限）

| 项 | 实测/复算 | 判定 |
|---|---|---|
| Q8（AOD4185 P-MOS −40V）Vsg 钳位 | `RECT_P`→RQ8GS 10k→`Q8_G`，D13（BZT52C12）K=`RECT_P`、A=`Q8_G` → 导通时 Vsg=−12V（±20V 的 60%）；Q9 灌 1.2mA，D13 14.4mW；Vds ≤26.4V（−40V 的 66%） | ✅ |
| Q1–Q4 IRF540N | Vds 26.4V/100V；Q5/Q6 Vds=Vboost 65V/100V（1.54×） | ✅ |
| U8 LM393 | VCC=`5V_SEC`（U8-8）、5/6/7 新接；1IN±/2IN± 共模 2.811V≤VICR（全温 3.0V 余量 0.19V） | ✅（EVT 复核） |
| U4 ADuM1200 | VDD1=`3V3`（pin1）、VDD2=`5V_PRI`（pin8）；C_A5 在 3V3↔GND | ✅ |
| C_BKIN | 100pF/50V C0G，`BKIN`↔`GND`，与 R_OCP 10k τ=1µs；封波总延迟 ≈0.6–1.7µs | ✅ |
| SD_BUCK | `SD_BUCK`={RSD3-2,U5-11}，RSD3-1=GND → SD=0 使能 | ✅ |
| C8 | 10µF/50V X7R 1206 C89632（26.4V→52.8%） | ✅ |
| C_DC1/2 | 4.7µF/63V×2 并（C3775356），跨 `SW_A`↔`T1_P`；9.4µF，Xc@50k=0.34Ω | ✅（Irms 截图条件保留） |
| C0 | 220µF/50V 固态（26.4V→52.8%） | ✅ |
| Rsh | 0.05Ω ±1% 1W 2512（C5127854），`VOUT_F`↔`VOUT`；1.16A→67.3mW（6.7%），1A→50mV | ✅（Kelvin R-02） |
| F1 | 0218002.MXP 2A/250V 慢断（C142702）+座；Iin 1.20–1.44A（22–26.4V），72% 额定 | ✅ |
| F2 | 2920L200/60GR C49326266，60V/2A/4A；位于 `VOUT`→`VOUT_TERM`（反馈点后）；降额四档统一；1A 压降 20mV(max 120mV) 由固件补偿 | ✅（R-10/R-14） |
| TVS1 | SMBJ28A C178227，`VIN_F`(1=K)→`PGND`；Vrwm 28V、Vc 45.4V、Ipp 13.3A；C0 50V 对 45.4V 余量 9.2% | ✅ |
| TVS6 + R9 + U9 35V | 见 §3.1：45.4V 下 `VIN_U9`≤32.65–32.68V（余量 ≥2.32V）；R9 连续 4.95–19.8mW、脉冲 6.9–11.0W；TVS6 脉冲 18.3–21.1W（400W 的 4.6–5.3%） | ✅（EVT 缓升/脉冲核对） |
| Vboost/Vout 分压 | Vboost 100k/4.3k：FS 80.04V、65V→2.680V（81.2%）；Vout 100k/5.1k：FS 68.01V、55V→2.669V、65V→3.154V | ✅ |
| C1/C2/C3 | C1 470µF/35V（21.65V→61.9%）；C2 65/100V；C3 55/100V（F2 开路峰 55.43V；低设定 ≤6.1V） | ✅ |

---

## 7. 必查 5：残余风险 R-01…R-14 登记核对

`ECO-007.md` §2/§1.2、`docs/20`、`docs/验收表.md:74`、`README.md:125-142`、`SKILL.md`、`docs/14/15/19` 交叉核对：

| 编号 | 登记要点（v1.6） | 独立核对 | 判定 |
|---|---|---|---|
| R-01…R-08 | 沿用 ECO-005/006（PS1 稳态、Rsh Kelvin、冷启 12V/1A、4 角 fc、ISR 除法、HAL 桩、无 PCB、多模型/视频） | 文档一致；R-07 板框更新 160×110 | ✅ 如实 |
| R-09 | 改述：持续过压故障（非瞬态）R9/TVS6 过应力；瞬态按 SMAJ26A 自洽 ≤32.679V（余量 2.32V）；EVT 26.4→45.4V | 与 §3.1 一致 | ✅ 如实 |
| R-10 | F2 降额 25/60/70/85℃=2.0/1.32/1.16/0.90A；≤60℃ 环温；OCP 1.16A 先动作 | 与 BOM/清单四档一致 | ✅ 如实 |
| R-11 | L2 Isat≈2.5A、L3≈1.55–1.6A 临界；逐只 LCR/偏置筛选 | 文档在；BOM 白名单 | ✅ 如实 |
| R-12 | Boost 1.0–1.5W 静区 1.2W→25W 51.19V/2.203A/43.9ms、25W→1.2W 430.7ms | 与 `last_run.log`/sim 输出一致 | ✅ 如实 |
| R-13 | 反馈极端单点开路（Rsh/分压断）：0.2ms 内 L3 峰流 12V/1A 5.3A、5V 5.9A、0.5V 6.3A、55V 1.0A（1 拍延迟 0.3ms 达 7.3A）；双故障，EVT 不主动注入 | 与 `eco007_results.json` 一致；ECO-007 §2 写“~5.7A”为粗值（§1.2 已给 5.3A，见 R4-1-03） | ✅ 如实（数值待统一） |
| R-14 | 残差 1A +80/−20mV、0.45A +36/−9mV；精度口径 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV) | 与 §4 一致；BOM 家族文案滞后（R4-1-02） | ✅ 如实 |

---

## 8. 本轮新发现问题（编号 R4-1-xx）

### [MINOR] R4-1-01 E7-02/E7-10 结论仅对 12V/1A、55V/0.45A 成立：低设定（0.5–5V/1A）F2 开路过冲 +1.07…+2.08V，0.5V/1A 预测触软 OVP/FAULT 0x02

- 证据：`eco007_report.md` §2 仅仿真 12V/1A、55V/0.45A；`docs/验收表.md:34` 判据行写“F2 开路=负载断开时…峰 ≤Vset+0.8V 且不触 OVP/FAULT”未限定设定范围；`README.md:22` 仅列两个工况。
- 独立外推（`tmp_R4_1/f2_low_vset.py`，复制项目 `sim_system.sim_buck_eco`，ov_guard=300/100mV，rpre=9.131k）：见 §3.4 表。0.5V/1A 峰 **2.575V**，高于软 OVP `Vset+2V=2.5V` 连续 **52.3ms** → 固件（2 tick 连续）预测 **FAULT 0x02 VOUT_OVP**；1.0V/1A 峰 2.859V，距 3.0V 仅 **0.14V**（真实固件 F2 断开前 `vref_comp` +100mV，峰可再高约 0.1V）；5V/1A 峰 6.073V（+1.073V）超 ≤+0.8V；正常 1A→空载卸载在 0.5V/1A 与 F2 开路同（2.575V）。
- 影响：器件安全不受影响（峰 ≤6.1V ≪ C3 100V；iL ≤1.02A < L3 Isat 1.5A；D6/Q6 无过应力）；但低设定下“≤Vset+0.8V 且不触 OVP/FAULT”的结论不成立，0.5V/1A 会在 F2 脱扣或卸载到空载时锁存 0x02；开路后残压经 R5∥(R1+R6)=9.13k×C3 240µF 衰减 τ≈2.2s，PTC 快速复位时 J2 可能见 +1…2V 台阶（冷却数秒以上则已回落）。
- 条件：① `docs/验收表.md:34`、`docs/20`、`README.md` 将“≤Vset+0.8V 且不触 OVP/FAULT”限定为“Vset ≳ 11V（已验证 12V/1A、24V/1A、55V/0.45A：+0.76/+0.62/+0.43V）”；② 补 0.5/1/5V/1A F2 开路与 1A→空载卸载的仿真/主机测试与 EVT 录波；③ 对 0.5–1V/1A 的软 OVP 误触，可后续 ECO 调整低设定软 OVP 余量/卸载消隐或登记 R-15（本 ECO 范围外，不阻断器件下单）。不涉及换料/原理图。

### [MINOR] R4-1-02 BOM v1.6 家族仍写“PTC 残差 ±0.05V@1A”，与 ECO-007 §1.1 修订（+80/−20mV）及全部文档不一致

- 证据：`hardware/bom/BOM_v1.6.csv:27`（F2 行 Function 与 Rating_Derating_Notes）、`BOM_v1.6_summary.md:59,86,133`、`ORDER_CHECKLIST_v1.6.md:191,245`、`LCSC_MAP_v1.6.json:544`、`bom_v1.6_check.json:271,318` 均写“残差 ±0.05V@1A（R-14）”；而 `ECO-007.md` §1.1 明确“原 ±0.05 V 过于乐观 → 精度口径 ±(1%+80mV)/±(1%+100mV)”，`docs/20:73`、`docs/验收表.md:25,35`、`docs/14:144`、`docs/15:50`、`firmware/README.md:90,106`、`SKILL.md:22`、`README.md:142` 均已为 +80/−20mV。BOM v1.6 文件应为 §1.1（04:05）之前生成、未回写。
- 影响：仅文档/对外口径（采购按料号无影响）；给甲方的采购清单/BOM 备注对精度的描述偏乐观 60mV。
- 条件：订正上述 6 个文件（F2 行/汇总/清单/映射/自检镜像）为“残差 1A +80/−20mV、0.45A +36/−9mV；精度 ≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)（R-14）”；若重生成，`bom_v1.6_check` 43/43 需复跑并确认 v1.2–v1.5 字节不变。

### [NIT] R4-1-03 数字口径小项（不影响结论）

- TVS6 `Ipp`：`ECO-007.md:14` 写“Vc 42.1V@**9.8A**”，而 `BOM_v1.6.csv`、`ORDER_CHECKLIST_v1.6.md:189`、`docs/11:105`、`docs/14:41`、`docs/19:19`、`docs/20:72`、`docs/验收表.md:24`、`README.md:22`、`SKILL.md:20` 均为 **9.5A**；`LCSC_MAP_v1.6.json:1183` 已自注“Ipp 9.5A（ECO 文本 9.8A）”；`sim_eco007.py` 硬编码 9.8A。按 9.5A 复算（Rd=1.3895Ω）：45.4V 无载 32.676V（含 20mA 32.65V），余量 2.32V；P_R9 6.86–10.37W、P_TVS6 18.25–20.50W —— 结论不变。建议 ECO-007 §1/§2 与 sim 改 9.5A。
- R-13 峰流：`ECO-007.md:26` 写“~5.7A”，§1.2 与 `验收表`/`README`/仿真为 5.3A@12V/1A（5.9A@5V、6.3A@0.5V）；`eco007_report.md` 亦注“记 ~5.7A 同量级”。建议统一为 5.3–6.3A。
- 旧拓扑反事实 101.8V（sim 平均模型）vs 101.7V（R3-1 自建模型）——差 0.1V，报告已注明，无需改。

### [NIT / 记录项] R4-1-04 硬件 OVP 阈值口径、时序与脉冲应力记录项（不阻断，EVT/来料核对）

- 阈值：精确 ±1%（R10/R11/R1/R6）最坏 **56.67–59.21V**（文档 56.8–59.1V 略窄 0.15V；对 55V 余量 ≥1.67V）；若计 3V3 ±2–3%：55.0–61.0V（仍 <65V Vboost）。建议 EVT 实测 3V3 与跳闸点（注入 58V±0.2V，目标硬件封波 ≤0.2ms）。
- VICR：2.811V 在 25℃（3.5V）余量 0.69V、全温（3.0V）余量 0.19V；IIB ≤250nA×4.95kΩ=1.24mV（折 0.026V）可忽略；必要时可在 `OVP_REF` 并 1nF 改善抗扰（布局已要求 ≤3mm 小节点）。
- 响应：τ=49.5µs；55→65V 阶跃 17µs、12→65V 100µs、55→58V 临界 185µs；+比较器 1–2µs + C_BKIN/R_OCP 1µs → 0.02–0.19ms，≤软件 OVP 200µs，可接受。
- 脉冲：TVS6 18.3–21.1W（400W 额定的 4.6–5.3%）、R9 6.9–11.0W（≈10–15mJ/10×1000µs 波形）量级合理；R9（CRH2512F22R0E04Z）1W 连续额定、规格书脉冲曲线未附 → 列入 EVT（26.4→45.4V 限流源缓升+单次/重复浪涌）与来料核对。

### [INFO / 残余登记] R4-1-05 Q6 D-S 短路残余：硬件 OVP 只封波，Vboost 65V 直流直通 J2 未被消除（τ≈4.2s 泄放）

- 事实：Q6 D-S 短路时 `VOUT`≈`VBOOST`=65V 与 Buck 是否开关无关；E7-05 把开关关断延迟由 200µs 降到 ≈0.02–0.1ms（且不依赖固件），但 C2（220µF，VBOOST）+C2B（10µF）=230µF 经 R4 22k∥(R3+R8=104.3k)=18.13kΩ 泄放，τ≈4.17s：65→60V 约 0.33s（F2 60V 额定短时超 8%）、65→55V 约 0.70s、→48V 约 1.3s。C3 65V/100V、R5 0.42W/1W、Q6/D6 不超限；J2/负载短时（亚秒）承受 ≈65V。
- 处置建议：在 R-09/R-13 之外登记“Q6 短路直流直通残压（至 ~0.7s）”并在 EVT 注入记录 J2/OVP 波形；v2 可评估输出 60V 级钳位/串联隔断。**不重开 R1-13**（其“无硬件 OVP”缺陷已由 E7-05 关闭）。

---

## 9. 终审意见与条件

### 9.1 结论：**SIGN-OFF WITH CONDITIONS**

- **对“元器件方案 + 原理图 + BOM v1.6 可交甲方下单元器件”**：**可签核（有条件）**。三项 Round 3 关闭项均经独立证据链核实为真：R3-1-01 ✅、R3-1-02 ✅、R1-13 ✅；EDA 139/139 ↔ BOM v1.6 139/139、无 C99/旧料、关键网与隔离边界正确、431 项主机测试通过、`sim_eco007` 独立复现、§1.2 裁定与残余 R-12/R-13/R-14 如实。无 BLOCKER/MAJOR，不需换料或改原理图/网表。
- **对 PCB 打板**：不评（R-07 待办，160×110mm 仍需 1:1 实封摆位门禁与复评）。
- 条件（签核后、交甲方/下单前完成；均为文档/验证类）：
  1. **R4-1-01**：把 E7-02/E7-10 的“≤Vset+0.8V 且不触 OVP/FAULT”限定为已验证范围（Vset ≳ 11V：12V/1A、24V/1A、55V/0.45A），如实写明低设定（0.5–5V/1A）外推结果（+1.07…+2.08V；0.5V/1A 预测 0x02），并补低设定 F2 开路/卸载仿真/主机测试与 EVT 录波（或登记 R-15）。
  2. **R4-1-02**：订正 BOM v1.6 CSV/摘要/ORDER_CHECKLIST_v1.6/LCSC_MAP_v1.6/bom_v1.6_check 中“残差 ±0.05V@1A”为 §1.1 口径（+80/−20mV@1A、+36/−9mV@0.45A；≥5V ±(1%+80mV)、0.5–5V ±(1%+100mV)）；复跑 BOM 自检并确认 v1.2–v1.5 字节不变。
  3. **R4-1-03**（NIT）：统一 ECO-007 §1/§2 与 sim 的 TVS6 `Ipp` 为 9.5A（结论不变）；统一 R-13 峰流口径为 5.3–6.3A。
  4. **R4-1-04/R4-1-05**（记录项）：EVT 清单纳入 3V3/硬件 OVP 阈值实测（58V 注入）、TVS6/R9 26.4→45.4V 缓升与脉冲核对、Q6 短路残压（≈65V→55V 约 0.7s）录波；建议登记 Q6 短路直流残压残余。
  5. 保留既有的 EVT/签核前条件：C_DC Irms 规格书截图（每只 0.74A rms@50kHz，≥0.8A/只）；J1/J2 同品牌实插；TVS6 到料核极性（K→`VIN_U9`、A→`PGND`）；F2 环温 ≤60℃（R-10）；T1 Lm 1.4–2.1mH；L1–L3 逐只 LCR/偏置筛选（R-11）；仅按 `BOM_v1.6.csv`+`ORDER_CHECKLIST_v1.6.md` 下单（预算受约束 259.59–446.35 ≤500）。

### 9.2 已独立验证通过、无需重复整改的部分

- R3-1-01 关闭（§3.1）；R3-1-02 关闭（§3.2，附 R4-1-01 限定）；R1-13 关闭（§3.3）；E7-03（§4）；全图回归（§5）；应力项（§6）；残余（§7）。
- 固件：`app_logic.c` PTC 补偿/LOFC 0.2ms/HW OVP 0x0D/过冲封波 300/100 实现与主机测试；`app_ctrl_params.h` 77 宏含 4 个新宏；`test_app_logic` 318 checks（LOFC 37、slew 12、PTC 9、HW OVP 21、封波 29）。
- 仿真：`sim_eco007` 独立重跑与 `eco007_results.json`/报告一致；D1–D4 与 ECO-006 核心数值未受影响（`last_run.log` 与报告口径一致）。
- 文档：E7-08 勘误大部分已落地（TVS6 动态电阻口径、TVS1 备注 C178227、删 `AI_EDA_BASE` 宣称、sourcing 以 v1.4 为准、SKILL v0.5、`p_inst` 新句、LOFC/断言计数、verify_main 文案、rule_check docstring）；除 R4-1-02/03 所列残留外，未发现其他过期 v1.5 口径出现在 v1.6 有效文档中。

---

## 10. 证据文件索引

- 自建脚本/输出：`.workbuddy/overnight/tmp_R4_1/`（`parse_r41.py`、`r41_parsed.json`、`cmp_r41.py`、`calc_r41.py`、`calc_out.txt`、`v15.net`、`f2_low_vset.py`、`load_release_low_vset.py`、`sim/`（sim_eco007 副本与 out）、`test_*.exe`、`out_*.txt`）
- 摘要：`.workbuddy/overnight/reviewer-R4-1.md`
- 被审证据：`hardware/eda/main_power/Netlist_main_power.net`、`BOM_main_power.csv`、`verify_main.json`、`drc_summary.json`、`lcsc_sync_report.json`、`netlist_diff_v15_v16.json`、`Schematic_main_power_*.svg`×4；`hardware/bom/BOM_v1.6.csv`、`BOM_v1.6_summary.md`、`LCSC_MAP_v1.6.json`、`ORDER_CHECKLIST_v1.6.md`、`bom_v1.6_check.json`；`tools/test/last_run.log`、`tools/test/test_app_logic.c`；`tools/sim/sim_eco007.py`、`tools/sim/out/eco007_report.md`、`eco007_results.json`；`docs/ECO/ECO-007.md`、`docs/ECO/ECO-006.md`、`docs/review/round3-R{1,2,3}.md`、`docs/review/round1-R1.md`、`docs/20-v1.4评审关闭与下单前状态.md`、`docs/验收表.md`、`docs/14/15/11/19`、`README.md`、`firmware/README.md`、`tools/skill/power-design-skill/SKILL.md`。

（本评审未修改任何项目代码/文档/网表/BOM；未执行 git commit；仅写上述评审文件、临时脚本/输出与心跳。）
