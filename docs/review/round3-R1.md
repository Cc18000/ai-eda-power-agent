# Round 3 终审评审 · R3-1（电气 / 应力 / 闭环签核）

| 项 | 内容 |
|---|---|
| 评审员 | Round 3 终审评审员 R3-1（电气/应力/闭环签核） |
| 日期 | 2026-12-19 |
| 被审基线 | HEAD `06e23b8`（v1.5，ECO-006 生效；工作区干净，除其他评审员新写入的 `docs/review/round3-R3.md`，非本评审产物） |
| 评审对象 | `hardware/eda/main_power/Netlist_main_power.net`、`BOM_main_power.csv`、`MainPower_24V_Isolated/`、SVG×4、`verify_main.json`、`drc_summary.json`、`lcsc_sync_report.json`、`netlist_diff_v14_v15.json`、`hardware/bom/BOM_v1.5.csv`、`LCSC_MAP_v1.5.json`、`ORDER_CHECKLIST_v1.5.md`、`docs/ECO/ECO-005.md`、`ECO-006.md`、`docs/14`、`docs/15`、`docs/19`、`docs/20`、`docs/验收表.md`、`firmware/app/app_logic.c/.h`、`tools/test/test_app_logic.c`、`tools/sim/out/eco006_results.json` |
| 约束 | 只读项目文件；未改代码/文档、未 commit、未提问；仅写本文件、`.workbuddy/overnight/reviewer-R3-1.md` 及 `.workbuddy/overnight/tmp_R3_1/` 下脚本/产物 |

---

## 0. 方法、自建证据链与已执行命令

全部从零自建（不复用 `verify_main.py` / `tmp_RR1` 的结论；仅把 `verify_main.json` 当作被审对象做交叉比对）：

| 脚本/产物（`.workbuddy/overnight/tmp_R3_1/`） | 作用与自检结果 |
|---|---|
| `parse_r31.py` → `r3_1_parsed.json` | 独立 Protel2 解析器（`[`/`]` 器件块、`(`/`)` 网络块）。自检：**137 器件 / 73 网 / 356 引脚连接；重复归属 0；单脚网 0；空网 0；无引脚器件 0** |
| `cmp_bom_r31.py` | 展开 `BOM_main_power.csv`（59 行→137 位号）与 `BOM_v1.5.csv`（Qty>0 行=211 位号）逐位号比对；并与网表器件属性交叉 |
| `analyze_r31.py` → `r31_analysis_out.txt` | 独立判侧洪泛（跨侧器件不参与传播）、关键网成员、全部应力算术 |
| 网表 v1.4→v1.5 语义 diff（`git show 00f5992:…net` 存为 `v14.net` 后自解析比对） | 器件 137→137、网络 73→73、引脚 356→356；raw 5 网/6 脚因换库符号脚号对调（见 §2.3） |
| 主机测试自行编译运行（gcc 输出到 `tmp_R3_1`，未动 `build/`） | `test_ps_ctrl_core` **25 checks**、`test_app_logic` **255 checks**、`test_bsp_logic` **88 checks**，均 0 failed（合计 **368**）；`-Wall -Wextra -Werror` |
| TVS6/R9 钳位求解（分段线性齐纳，`Zzt=45 Ω@Izt=7.5 mA`） | 见 §2.1 表；理想钳位（ECO-006 口径）对照另列 |
| F2 开路后 Buck 级 LC 暂态（平均开关模型 + 20 µs 开关模型，单向电流/肖特基；线性 L 与分段饱和 L 两版） | 见 §2.2 表 |
| SVG / zip / `last_run.log` 检查 | 4 个独立 SVG，仓库无 `*.zip`；`tools/test/last_run.log` 已入库、`RESULT: ALL_PASS`、368 checks |

已执行命令（摘要）：

```bash
python .workbuddy/overnight/tmp_R3_1/parse_r31.py
python .workbuddy/overnight/tmp_R3_1/cmp_bom_r31.py
python .workbuddy/overnight/tmp_R3_1/analyze_r31.py
git show 00f5992:hardware/eda/main_power/Netlist_main_power.net > .workbuddy/overnight/tmp_R3_1/v14.net   # 再自解析 diff
gcc -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
    tools/test/test_app_logic.c firmware/core/ps_ctrl_core.c firmware/app/app_logic.c -o .workbuddy/overnight/tmp_R3_1/test_app_logic.exe -lm
# 另编译运行 test_bsp_logic（hal_stub）与 test_ps_ctrl_core；结果 255/88/25 = 368 checks, 0 failed
```

---

## 1. 终审结论（先行摘要）

> **结论：REJECT（对 v1.5 / HEAD `06e23b8` 不予终审签字，不打 tag `order-ready-v1.5`）。**
>
> 理由：Round 2 的三项 MAJOR 中，**R2-1-03（EDA↔BOM 对齐）已真实关闭**；但 **R2-1-01（TVS6 局部钳位）与 R2-1-02（F2 开路/失反馈）在 v1.5 仍未真正关闭**，且各有一项独立复算可证的设计缺陷（R3-1-01、R3-1-02，均为 MAJOR，需 ECO-007 或负责人书面豁免）。两项修复分别涉及 **BOM v1.5 的 TVS6（及可能 R9/钳位网络）** 与 **VOUT_PRE 储能/限流硬件或固件**，因此“按 BOM v1.5 直接交付下单”与“进 PCB 阶段”目前均不成立。
>
> 其余范围已独立验证通过：EDA↔BOM LCSC 137/137、无 C99/旧料号、语义网表 0 变化、verify 63/63、DRC 0 error/5 warn、无单脚网、4 SVG 独立无 zip、隔离边界仅 T1/U4/PS1、368 项主机测试全过、E6-03 slew 与 R-12 数据一致、R-01…R-12 除 R-09 外均如实登记。

---

## 2. 必查 1：Round 2 新问题闭环

### 2.1 R2-1-01 → E6-01（TVS6 = 1SMA4752A 33 V/1 W 齐纳 + R9 22 Ω）

**已核实为真（网表）**：

- `TVS6` 器件块（`Netlist_main_power.net:6314-6391`）：`PARTTYPE=1SMA4752A_C48580927`（系统库同型号符号占位），`Supplier Part=LCSC=C49242706`，`Manufacturer Part=1SMA4752A（PDW 芯格诺）`，`Value=1SMA4752A 33V/1W zener`。
- 方向/连接：`VIN_U9`（`:10637-10642`）= `{C_A1-1, R9-2, TVS6-1[K], U9-1}`；`PGND` 含 `TVS6-2[A]`（`:10233`）→ **K→VIN_U9、A→PGND 正确**。
- `R9=CRH2512F22R0E04Z`（C175252，22 Ω 2512），`VIN_PROT` 含 `R9-1`；正常 26.4 V、负载 15–30 mA 时 `VIN_U9 = 21.34–26.07 V`，R9 连续 4.9–19.8 mW；`C_A1` 100 nF 在 `VIN_U9`。
- `TVS6` 与 `TVS2–TVS5` **不再同料号**：TVS2–5 为 `SMAJ33A` LCSC `C143131`（4 只），TVS6 为 `C49242706`（1 只），Value 也不同（但 TVS2–5 的 Value 文案仍带“×5…+ TVS6 U9 局部钳位”，见 R3-1-03）。
- 正常 26.4 V 时 TVS6 不导通成立：1SMA4752A 的 `Vz=31.35–34.65 V@Izt=7.5 mA` > 26.4 V，`Ir≤5 µA@25.1 V`。

**未成立（独立复算）**：ECO-006/BOM/文档的核心断言“浪涌时 `VIN_U9 ≤ 34.65 V`（Vz max）”只在**理想零动态电阻齐纳**下成立。1SMA4752A 规格（SMC/YANGJIE/鲁光/世强多源一致）：`Vz 31.35–34.65 V @ Izt=7.5 mA`、**`Zzt max 45 Ω @ Izt`**、`Zzk max 1000 Ω @ Izk=0.25 mA`、**`Izm=27 mA`**、`Pd=1 W`。用分段线性模型 `V=Vz+Zzt·(Iz−Izt)` 串 R9=22 Ω、负载 20 mA 求解：

| VIN_PROT（V） | Vz 取 31.35 V（Vz_min） | Vz 取 33 V（nom） | Vz 取 34.65 V（Vz_max） |
|---|---|---|---|
| 26.4 | VIN_U9=25.96 V，Iz≈0 | 25.96 V，Iz≈0 | 25.96 V，Iz≈0 |
| 35.0 | 33.40 V / 52.9 mA / Pz 1.8 W | 33.94 V / 28.3 mA / Pz 1.0 W | 34.56 V / ≈0（仅 20 mA 负载） |
| 36.0 | — | **34.61 V** / 43.2 mA / Pz 1.5 W | — |
| 38.0 | — | **35.95 V** / 73.1 mA / Pz 2.6 W | — |
| 40.0 | **36.75 V** / 127.6 mA / Pz 4.7 W / P_R9 0.48 W | **37.30 V** / 102.9 mA / Pz 3.8 W / P_R9 0.33 W | **37.84 V** / 78.3 mA / Pz 3.0 W / P_R9 0.21 W |
| 45.4（TVS1 SMBJ28A Vc） | **40.38 V** / 208 mA / Pz 8.4 W / P_R9 1.15 W | **40.92 V** / 183.5 mA / Pz 7.5 W / P_R9 0.91 W | **41.46 V** / 158.9 mA / Pz 6.6 W / P_R9 0.70 W |

- 与 ECO-006 理想口径对照：45.4 V、Vz=34.65 V 时 `I=(45.4−34.65)/22=0.489 A`、`P_R9=5.25 W`（此前口径写 ≈4.8 W；按 0.489²×22 实为 5.25 W）、`P_zener≈16.9 W`；40 V、Vz=33 V 时 `I=0.318 A`、`P_R9=2.23 W`、`P_zener≈10.5 W`。
- **结论①（钳位电压）**：Vz_max 单元在 `Izt=7.5 mA` 已是 34.65 V（距 35 V 仅 0.35 V）；只要电流再增 ~8 mA（`45 Ω×0.008=0.35 V`）即越过 35 V。实测工况下 Iz 为 0.16–0.21 A（TVS1 钳位 45.4 V）→ **VIN_U9 = 40.4–41.5 V，超 78M12 绝对最大 35 V 达 15–18%**；即使 VIN_PROT 仅 36 V 也已 34.6 V（Vz_max 单元），38 V 时已 35.95 V。故“浪涌时 ≤34.65 V、78M12 输入 ≤35 V”**不成立**（除非 Zzt 实测远低于 45 Ω 且 Vz 落在下限；不能据此做保证）。
- **结论②（器件应力）**：45.4 V 时齐纳耗散 6.6–8.4 W（1 W SMA、Izm=27 mA），电流为 Izm 的 5.9–7.7 倍；即使 40 V 也 3.0–4.7 W。R9 脉冲 0.7–1.15 W（其额定 1 W，EDA 属性 2 W）。
- **结论③（R-09 口径）**：当前 R-09 写“持续过压故障（非瞬态）下 R9/齐纳可能过应力；瞬态浪涌按设计钳位 ≤34.65 V”（`docs/ECO/ECO-006.md:28`、`docs/验收表.md:70`、`docs/20:77`）——**“瞬态按设计钳位”不实**：TVS1 钳位浪涌本身即超 35 V 且齐纳过应力；R-09 需扩展或先改电路。若齐纳过应力失效（开路），VIN_U9 将升至 VIN_PROT（最高 45.4 V）→ 78M12 损坏 → 12V_PRI/5V_PRI 丢失（整机无输出，非输出端破坏，但 U9/TVS6/R9 需换件）。
- **判定**：**R2-1-01 未关闭**。建议 ECO-007：按动态电阻/峰值功率重选（例如低钳位 TVS（Vbr,max+Rdyn·Ipp ≤ 35 V 且 26.4 V 漏流可接受）或更大功率钳位 + R9 联算；或加有源限流/两级钳位），并同步 BOM v1.5/EDA/docs/EVT（限流源 26.4→45 V 缓升，全程测 VIN_U9≤35 V 与 U9 输入电流）；否则须负责人书面豁免“浪涌下 U9 过压/齐纳过应力”并改写 R-09。
- 备注（占位属性，MINOR）：EDA TVS6 块的库属性仍为 `Pd 500 mW`、`Zener 31.3–34.9 V`、`Manufacturer=GOODWORK`（`:6322,6344,6365-6366`），与 MAP/BOM 的 PDW 1 W/31.3–34.7 V 不一致；BOM/ORDER 自己写“勿用 500 mW C48580927”（`BOM_v1.5.csv:24`、`ORDER_CHECKLIST_v1.5.md:184,216`）。采购按 BOM v1.5 不受影响，但“属性按 MAP”不完全属实。

### 2.2 R2-1-02 → E6-02（固件 LOFC 0x0C）

**固件逻辑（已编译运行验证）**：

- `loop_open_cond()`（`firmware/app/app_logic.c:408-416`）：`(duty_q16 ≥ APP_LOOP_OPEN_DUTY_Q16(58982=0.90) || burst)` 且 `vout < 0.5×vref`；软启期另需 `vref ≥ 0.9×vset`。
- 调用点：`BUCK_SOFT`（`app_logic.c:1062`）与 `RUN`（`app_logic.c:1110`）；`++cnt_loop_open ≥ APP_LOOP_OPEN_COUNT(50)` → `enter_fault(APP_FLT_LOOP_OPEN=0x0C)`（`app_logic.h:67,274,277,280`）；tick=100 µs → **50 tick=5 ms**；`BUCK_DUTY_MAX_Q16=62259`（0.95，`app_logic.h:117-118`）；FAULT 全关 Buck/Boost/逆变/PB14/MOE 并锁存（`test_app_logic.c:1196-1208` 断言通过）；RESET 需 Vbus<3 V 且 Vout<0.2 V。
- 主机测试：自编译运行 255+88+25=**368 checks, 0 failed**；LOFC 相关断言 31 条（12 V/1 A、55 V/0.45 A、49 tick 不触发/第 50 tick 触发、条件解除清零、冷启 9.58 V 不误报走 BUCK_FAIL、正常软启/加载/下调/CC 不误报、OLED `FAULT 0C LOOP_OPEN`）——**逻辑与测试本身合格**。
- 触发链路核实：F2 开路 → `VOUT_F/VOUT` 失压 → `Vout≈0 <0.5×Vref` 且 RUN 占空比首拍即饱和 0.95（测试 `test_app_logic.c:1181-1183` 30 tick 后 `cnt_loop_open==30 && buck_duty_q16==BUCK_DUTY_MAX_Q16`）→ 5 ms 后 FAULT。

**但“F2 复位瞬间不会出现高压台阶”的结论不成立（独立电路暂态复算）**：

F2 开路后，`VOUT_PRE` 只接 `{C3-1, C3B-1, C3C-1, C3D-1, F2-1, L3-2}`（`:10562-10570`），**无负载、无泄放电阻**；硬件 OCP 采样在 F2 之后的 Rsh（`VOUT_F/VOUT`），**F2 开路时 OCP 对 Buck 输出电流完全盲区**，Buck 无开关电流限制。5 ms 窗口内占空比 0.95、Vboost=65 V，对开路的 L3=2.208 mH、C3 总 250.1 µF（220+3×10+0.1）充电（R_total≈0.35 Ω DCR + 0.95×44 mΩ Rds + ESR≈0.41 Ω；单向电流/肖特基；20 µs 开关模型与平均模型结果一致）：

| VOUT_PRE 初值（设定输出） | 线性 L：5 ms 末 VOUT_PRE / iL 峰 | 饱和 L 模型：5 ms 末 / iL 峰 | 说明 |
|---|---|---|---|
| 12 V | **101.7 V** / **15.1 A**（2.34 ms 达峰后保持） | **94.3 V** / **27.2 A** | 超 C3 100 V 额定；L3 Isat 1.5 A 的 10–18 倍；D6 SS310 3 A 的 5–9 倍 |
| 24 V | 92.0 V / 11.4 A | 86.5 V / 20.3 A | 同上量级 |
| 36 V | 82.4 V / 7.8 A | 79.0 V / 13.5 A | 同上 |
| 55 V（0.45 A 设定） | **67.1 V** / 2.05 A | 67.0 V / 2.39 A | 超 55 V 输出 12 V（22%）；L3 已过 Isat |

- 12 V 设定下，LC 在约 1.2 ms（1/4 周期）即冲到 0.95×65=61.75 V，2.34 ms 冲至峰值并**因二极管单向性保持在峰值**（C3 储能 ½·250 µF·101.7²≈**1.29 J**；55 V 设定 67.1 V 对应 0.56 J）。
- LOFC 在 5 ms 后才锁存 PWM 全关，但 **VOUT_PRE 上的 C3 电荷无处泄放**（无 bleeder/L3 反向被 D6 阻断/Q6 关断）；PTC 冷却数秒自复位（F2 物理闭合，不受 MCU 锁存控制）→ C3 经 Rsh（0.05 Ω）直接加到 `VOUT`/J2：**12 V 设定出现 ≈94–102 V 台阶、55 V 设定 ≈67 V 台阶**（比 ECO-006 原要消除的 62–65 V 更差），并经 R5/R1/R6（≈9.2 kΩ）以 τ≈2.3 s 缓慢衰减。
- 另：5 ms 窗口内 L3 深度饱和（Isat 1.5 A 仅 −30% 判据；实际电流 15–27 A）、D6/Q6/C3 均可能过应力/损坏；即使 LOFC 缩短到 1 ms 也无法阻止 C3 充到 ≈60 V 以上（1/4 周期 1.16 ms）。
- 触发条件校准：F2 热脱扣同时 OCP 不动作需要 F2 局部温度高于 ≈85–95 ℃（Ihold 降到 <1 A；60 ℃ 时 1.32 A，85 ℃ ≈1.1 A）或 PTC 劣化/机械开路——属故障工况（违反 R-10 ≤60 ℃ 或器件失效），非常规正常工作；但保护设计必须在该故障下不扩大损坏，且 R2-1-02 的关闭判据正是此工况。
- **判定**：**R2-1-02 未关闭**（LOFC 状态机/测试合格，但“复位无高压台阶/不扩大故障”不成立，且引入 L3/C3/D6/Q6 过应力新路径）。建议 ECO-007：在 `VOUT_PRE` 增设钳位/泄放或有源快速关断与 Buck 开关限流（如 VOUT_PRE 过压 TVS/齐纳 + 泄放电阻、或检测 VOUT_PRE 电压/开关电流的硬件快速封波，并把 LOFC 窗口与 C3 充电时间匹配）；同步更新 R-10/新增残余并做 F2 热脱扣/开路 EVT 录波（VOUT_PRE、VOUT、iL）；否则须负责人书面豁免并如实改写结论。

### 2.3 R2-1-03 → E6-04（EDA ↔ BOM v1.5 全量对齐）

独立复算（`cmp_bom_r31.py`）：

| 项 | 实测 | 判定 |
|---|---|---|
| 网表器件集合 vs `BOM_main_power.csv` | 均 137，集合完全相等 | ✅ |
| `BOM_main_power.csv` ↔ `BOM_v1.5.csv` LCSC | **137/137 相等**（133 个数字 LCSC + 4 个“自绕（外购磁材）”：L1/L2/L3/T1） | ✅ 与 README/verify `exact_lcsc=133, placeholder_lcsc=4` 一致 |
| 网表器件 `LCSC/Supplier Part` vs `BOM_main_power.csv` | 137/137 一致 | ✅ |
| C99 系统库号 | EDA BOM/网表 `Supplier Part`/`LCSC` 字段 **0 个**（网表全文 `C99\d+` 匹配 0 行） | ✅ |
| 旧料 LCSC 残留 | BOM_main 中 C3165649/C208481/C3767651/C3040898/C2984007/MF-R110/XT220UF35V/CL31A106KCHNNNE 均 0 次 | ✅ |
| MPN 差异 | 6 个仅为后缀注释（D12/D13 “BZT52C12（AnBon 安邦）”vs“BZT52C12”；F1/F2/Q7/Q8 同）；无实质差异 | ✅ |
| 10 位占位清单 | 与 `lcsc_sync_report.json` 一致：**F1、TVS6、C_DC1、C_DC2、C2、C3、L1、L2、L3、T1**；均保留占位符号/封装，LCSC/Value/MPN 已按 MAP（4 自绕为“自绕（外购磁材）”） | ✅ 清单/计数如实（属性残留见 R3-1-03） |
| 任务点名实产器件 | TVS6=C49242706、F2=C49326266（`F2920`、PartType=2920L200/60GR）、C_DC1/2=C3775356、C8=C89632、J1/J2=C430457、Q7/Q8=C400894、C0=C3291472、C1=C46550472、C2/C3=C5178523、Rsh=C5127854、L4=C84608、K1/K2=C49023391、D10=C2295、D11=C2297、TVS1=C178227（SMBJ28A_C178227）——均与 BOM v1.5 一致 | ✅ |
| 语义网表 diff v1.4→v1.5 | 器件/网/引脚数不变；**按电极语义 0 差异**（`netlist_diff_v14_v15.json: semantic_net_diff_count=0`）。raw 5 网/6 脚变化 = 3 个换库符号脚号对调：TVS1（1=C→VIN_F、2=A→PGND；v1.4 为 2=K/1=A）、D10/D11（1=A→LEDx_A、2=K→GND）；按引脚名核对方向均不变 | ✅（脚号 remap 已如实记录，见 R3-1-05） |
| TVS6 型号 | 唯一“器件型号/属性”实质变化（SMAJ33A→1SMA4752A） | ✅ |
| `verify_main.json` | `pass=true`、components=137、nets_total=73、pin_connections=356、key_nets **63/63**、failures={}、intent_net_diff=[]、bom15_lcsc_match=137、bom15_lcsc_mismatch=[]、legacy_c99_hits=[]、problems=[]、svgs=4 项；其 `nets` 与我独立解析 73 网 **0 差异** | ✅ |
| DRC | `drc_summary.json`：**0 error / 5 warn**（ATTRMATCHCODE 4 组 30+30+30+7=97 件；CHECKFLOATPIN 1 组 29 脚 [NC]）；无单脚网（CHECKFLOATPIN 仅 29 个有意 NC） | ✅ |
| SVG / zip | 4 个独立 `Schematic_main_power_*.svg`（197,851 / 210,905 / 141,596 / 239,760 B）；仓库 `*.zip` 0 个；SVG 文本含 1SMA4752A（页 03）、2920L200/60GR（页 02）、C_DC1/2、VOUT_PRE、VOUT_F、VIN_U9，无 MF-R110/60R150/C3040898 | ✅ |
| BOM v1.5 / 清单 | `bom_v1.5_check.json` 存在、`last_run.log` 记录 v1.5 `rows=79 qty=211 pass=True … 34/34`；ORDER_CHECKLIST v1.5 §E 条件清单在 | ✅（BOM 文案残留见 R3-1-03） |

- **判定**：**R2-1-03 / R1-15 已关闭**（EDA 导出物与 BOM v1.5 LCSC 137/137、无旧料/C99）。R1-06 的“网络/料号”部分亦落地（F2 位置/料号三处统一 C49326266），但 R1-06 的失效模式由 R2-1-02 承接，见 §2.2。

---

## 3. 必查 2：全图复核（隔离 / 关键网 / 应力 / 残余）

### 3.1 隔离判侧（独立洪泛，跨侧器件不传播）

- 73/73 网全部可判侧（未分类 0）；**PGND 侧 25 网、GND 侧 48 网**，两侧交集 0 网。
- 同时出现在两侧的器件仅 **T1、U4、PS1**（3 个，与要求一致）；其他器件无跨侧。
  - `T1`: 1→`T1_P`(P)、3→`SW_B`(P)、4→`SEC_A`(S)、6→`SEC_B`(S)；2/5 NC。
  - `U4`: 1→`3V3`(S)、2→`PWM_A_MCU`(S)、3→`PWM_B_MCU`(S)、4→`GND`(S)、5→`PGND`(P)、6→`PWM_B`(P)、7→`PWM_A`(P)、8→`5V_PRI`(P)（信号方向 S→P 正确）。
  - `PS1`: 1→`VIN_PROT`(P)、2→`PGND`(P)、4→`GND`(S)、6→`12V_RAW`(S)。
- `PGND` 27 脚、`GND` 67 脚，**无公共脚**。
- 新增/变更网络均同侧：`C_DC1/C_DC2/R_DC` 的 `{SW_A,T1_P}` 均 P；`D13/RQ8GS/Q8/Q9` 的 `{RECT_P,Q8_G,V_NTC,GND}` 均 S；`R9/TVS6` 的 `{VIN_PROT,VIN_U9,PGND}` 均 P。**隔离边界未被 ECO-005/006 破坏**。

### 3.2 关键网络成员（独立解析，全部与设计意图一致）

| 网络 | 成员（脚） |
|---|---|
| `VOUT_PRE`(6) | C3-1, C3B-1, C3C-1, C3D-1, F2-1, L3-2 |
| `VOUT_F`(3) | F2-2, Rsh-1, U7-8 |
| `VOUT`(5) | J2-1, R1-1, R5-1, Rsh-2, U7-1 |
| `T1_P`(4) | C_DC1-2, C_DC2-2, R_DC-1, T1-1 |
| `SW_A`(10) | C4-2, C_DC1-1, C_DC2-1, Q1-3, Q2-2, RGS1-2, R_DC-2, TVS2-2, TVS3-1, U2-6（不含 T1） |
| `SW_B`(8) | C5-2, Q3-3, Q4-2, RGS3-2, T1-3, TVS4-2, TVS5-1, U3-6 |
| `VIN_U9`(4) | C_A1-1, R9-2, TVS6-1(K), U9-1 |
| `VIN_PROT`(12) | C0-1, C0B-1, C8-1, C_A7-1, D12-1, PS1-1, Q1-2, Q3-2, Q7-3, R9-1, TVS2-1, TVS4-1 |
| `SD_BUCK`(2) | RSD3-2, U5-11（RSD3-1∈GND → SD=0 使能） |
| `Q8_G`(4) | D13-2(A), Q8-1, Q9-3, RQ8GS-1；`RECT_P` 含 D13-1(C)、RQ8GS-2、Q8-3、D1-1、D2-1、NTC1-1 |
| `BKIN`(5) | C_BKIN-1, R_OCP-2, U1-1, U1-2, U8-1；`OCP_TH`(3)={C_OCP-1, RP1-2, U8-2} |
| `VOUT_DIV`(3) | R1-2, R6-1, RS1-1；`VBOOST_DIV`(3)={R3-2, R8-1, RS3-1} |
| `3V3`(12) | C_A5-1, C_D2-1, C_D3-1, J3-4, J5-1, RL10-1, RP1-1, R_OCP-1, U1-20, U1-38, U4-1, U5-9 |
| `5V_SEC`(10) | C_A11-1, C_A12-1, C_D1-1, C_DEC_U7-1, C_DEC_U8-1, J4-4, U1-18, U11-3, U7-6, U8-8 |
| `5V_PRI`(4) | C_A4-1, C_A6-1, U10-3, U4-8 |
| `12V_PRI`(10) | C_A2-1, C_A3-1, D7-1, D8-1, RSD1-1, RSD2-1, U10-1, U2-1, U3-1, U9-3 |
| `12V_SEC`(10) | C7-1, C_A10-1, C_A8-1, C_DEC_U5-1, C_DEC_U6-1, D9-1, L4-2, U11-1, U5-3, U6-6 |
| `12V_RAW`(2) | L4-1, PS1-6 |

单脚网 0、空网 0；J3 仅 3(GND)/4(3V3) 入网（1/2 NC）。

### 3.3 隔离/应力清单（独立算术）

| 器件 | 关键工况/应力 | 结果 | 判定 |
|---|---|---|---|
| Q1–Q4 IRF540N | Vds=26.4 V（TVS2–5 钳位 53.3 V）/100 V | 3.79× / 1.88× | ✅ |
| Q5/Q6 IRF540N | Vds=Vboost 65 V/100 V | 1.54×（尖峰预留 RC DNP，EVT） | ✅ |
| Q7/Q8 AOD4185 | Vds ≤26.4 V（Q8 −RECT_P 20.9–25.0 V）/−40 V；Vsg 钳 −12 V/±20 V（60%） | 1.52–1.6× / 60% | ✅ |
| D12/D13 BZT52C12 | Vz≈12 V；Iz：D12=(Vin−12)/10k=1.00–1.44 mA；D13=(RECT_P−12)/10k=0.89–1.30 mA；P 10–21 mW | 远低于 500 mW；Vsg≤12.7 V | ✅（Iz<Izt 5 mA，动态阻偏高但 Vsg 仍安全） |
| D1–D4 SS36 | 反压≈25 V/60 V（2.4×），If≈0.625 A/管 | ✅ |
| D5/D6 SS310 | 反压 65 V/100 V（1.54×），D5 If≤0.4 A、D6≤1 A（正常） | ✅（F2 开路异常见 §2.2） |
| D7–D9 1N4148 | 自举 mA 级 | ✅ |
| C0 220 µF/50 V 固态 | 26.4 V→52.8%；纹波 2.3 A@100 kHz | ✅ |
| C1 470 µF/35 V 固态 | Vbus 21.65 V→61.9%（上限 23.55 V→67.3%）；纹波 3.8 A | ✅ |
| C2 220 µF/100 V | 65 V→65%；纹波 1.35 A@100 kHz | ✅ |
| C3 220 µF/100 V | 正常 55 V→55%；**F2 开路时按 §2.2 可充至 94–102 V（超/贴 100 V 额定）** | 正常 ✅ / 故障 ❌（R3-1-02） |
| C8 10 µF/50 V X7R 1206 | 26.4 V→52.8%（C89632，X7R；旧 25 V/C3040898 已换） | ✅ |
| C_DC1∥C_DC2 4.7 µF/63 V×2 | 9.4 µF，Xc@50 k=0.339 Ω；每只 0.74 A rms；ΔVpp≈1.57 V；偏置≈0；自热 ≈5.5 mW（ESR≤10 mΩ） | ✅（Irms 规格书截图待办，E6-06 条件） |
| Rsh 0.05 Ω/1 W 2512 | 1.16 A→67.3 mW（6.7%）；1 A→50 mV | ✅（2 脚 Kelvin 规则 R-02） |
| F1 2 A/250 V 慢断 | 25 W/η0.79：22 V 时 Iin=1.44 A（72% 额定）、24 V 1.32 A、26.4 V 1.20 A；预充 I²t≈0.01–0.1 A²s ≪ 14.45 A²s | ✅（EVT 温升/保持） |
| F2 2920L200/60GR | 60 V vs 55 V（8.3%）；60 ℃ Ihold 1.32 A，85 ℃≈1.1 A；Itrip 4 A>OCP 1.16 A；55 V/0.45 A 压降 9–54 mV | ✅ 正常；❌ 热脱扣→LOFC 路径（R3-1-02） |
| TVS1 SMBJ28A | Vrwm 28 V vs 26.4 V（5.7%）；Vbr 31.1–34.4 V；Vc 45.4 V；C0 50 V 对 45.4 V 余量 9.2% | ✅ 本体；PS1 仅稳态（R-01） |
| TVS6 1SMA4752A + R9 22 Ω | 正常 26.4 V 不导通（25.96 V）；**浪涌（TVS1 45.4 V）VIN_U9=40.4–41.5 V>35 V，Pz=6.6–8.4 W（1 W 件）** | ❌（R3-1-01） |
| R9 22 Ω/1 W 2512 | 连续 4.9–19.8 mW（15–30 mA）；浪涌按 Zzt：0.70–1.15 W 脉冲；按理想钳位 5.25 W | 连续 ✅；浪涌口径见 R3-1-01 |
| U4 ADuM1200 | VDD1=3V3（VIH 2.31 V < STM32 VOH 2.9 V）、VDD2=5V_PRI；C_A5 3V3↔GND | ✅ |
| U5 IR2110 | VDD=3V3、VCC=12V_SEC、SD=0（RSD3 下拉）；VIN_U9 供电链见上 | ✅ 驱动侧；U9 输入见 R3-1-01 |
| U8 LM393 | VCC=5V_SEC；VICR 0–3.5 V@25 ℃（全温 0–3.0 V）vs 阈值 2.9 V（全温余量 0.1 V）；2IN±/2OUT 闲置接 GND/NC；RP1 顶 3V3、R_OCP 上拉 3V3 | ✅（全温余量 0.1 V 已入 EVT/R1-04 记录） |
| U9 78M12 | Vin 21.34–26.07 V（15–30 mA），21.56 V@22 V/20 mA ≫ 14 V 最小输入；Pd 0.15–0.41 W（TO-252 铺铜） | 正常 ✅；浪涌见 R3-1-01 |
| Vboost 分压 100k/4.3k | 比 0.041227，FS 80.04 V；65 V→2.680 V；72 V→2.968 V（最坏 3.026 V=91.7% FS） | ✅ |
| Vout 分压 100k/5.1k | FS 68.01 V；RS1/RS2/RS3/RS4+10nF/1nF；C31–C34 50V | ✅ |
| C_BKIN 100 pF C0G | τ=R_OCP·C=1.0 µs；放电 0.016 µs；总封波 ≈0.6–1.7 µs ≤3 µs；ΔI≤0.05 A→Ipk≈1.21 A<L3 Isat | ✅ 设计（EVT 实测） |
| LED D10/D11 | 方向已核对：D10-1(A)→LED10_A、D10-2(K)→GND；D11 同；RL10/RL11 1k（D11 If≈0.8 mA 偏暗 O-08） | ✅ |

### 3.4 残余风险 R-01…R-12 登记核对（`docs/ECO/ECO-005.md` §3、`ECO-006.md` §2、`docs/20`、`docs/验收表.md:70`）

| 编号 | 登记内容（摘要） | 独立核对 | 判定 |
|---|---|---|---|
| R-01 | PS1 B2412S 输入仅靠稳态保护（受 TVS1 45.4 V 钳位） | PS1-1=VIN_PROT、PS1-2=PGND；TVS1 Vc 45.4 V | 一致 ✓ |
| R-02 | Rsh 2 脚无独立 Kelvin 网（PCB 规则 + EVT 四线） | Rsh 2 端 `VOUT_F↔VOUT`；doc 规则/EVT 在 | 一致 ✓ |
| R-03 | 12 V/1.0 A 冷启不支持（9.58 V 停） | 文档/验收表如实；固件 BUCK_FAIL 测试在 | 一致 ✓ |
| R-04 | Buck 4 角 fc 455–460 Hz、Boost 25 W −0.22 V 豁免 | ECO-003/005 记录在，ECO-006 未改环路 | 一致 ✓ |
| R-05 | ISR 6–8 次 64 位除法 25–55 µs（上修 30–70 µs）未 ARM 实测 | 验收表/固件 README 已改口径 | 一致 ✓ |
| R-06 | HAL 非真实编译（hal_stub 仅语法） | hal_stub 注释/文档如实 | 一致 ✓ |
| R-07 | 无 PCB 布局布线/Gerber（150×100 mm 仍待做） | `verify_main.json` 无 boards；README §8 空板；PCB1–5 BOM 标注“Gerber 前不下单” | 一致 ✓ |
| R-08 | 多模型/视频/实测未产生 | 文档如实 | 一致 ✓ |
| R-09 | 持续过压故障（非瞬态）下 R9/齐纳过应力；“瞬态浪涌按设计钳位 ≤34.65 V” | **瞬态钳位不成立**（§2.1：TVS1 45.4 V→40.4–41.5 V，Pz 6.6–8.4 W）；R-09 描述须改写，否则误导 | ⚠ 不如实（R3-1-01） |
| R-10 | F2 高温降额：60 ℃ 1.32 A、85 ℃≈1.1 A 临界；限环温 ≤60 ℃ | 数值与 BOM v1.5 一致；**未覆盖 F2 脱扣→LOFC 5 ms 窗口的 VOUT_PRE 储能/L3 过流** | ⚠ 不完整（R3-1-02） |
| R-11 | L2 Isat≈2.5 A、L3≈1.55–1.6 A 临界；自绕逐只 LCR/偏置筛选 | BOM v1.5 L2/L3 规格一致；验收阈值/备选 T184-26 写明 | 一致 ✓ |
| R-12 | Boost 1.0–1.5 W 静区：1.2 W→25 W 最低 51.19 V/iL 2.203 A/恢复 43.9 ms；25 W→1.2 W 恢复 430.7 ms | 与 `eco006_results.json` extended_deadband 完全一致；与 slew 修复无关 | 一致 ✓ |

R-01…R-12 编号完整、无缺项；但 R-09 表述与 R-10 覆盖面须随 R3-1-01/02 修订。

---

## 4. 终审新发现问题清单（本轮独立发现）

### [MAJOR] R3-1-01 E6-01（→R2-1-01）钳位不成立：1SMA4752A 的 Zzt=45 Ω / Izm=27 mA 使 VIN_U9 在浪涌下达 40.4–41.5 V（>78M12 35 V 绝对最大）

- 证据：`docs/ECO/ECO-006.md:14`（“浪涌时 VIN_U9 ≤34.65 V”）、`docs/14:41,243`、`docs/11:89`、`docs/验收表.md:23`、`BOM_v1.5.csv:24`、`ORDER_CHECKLIST_v1.5.md:184`；网表 `TVS6`=`1SMA4752A` C49242706、K→`VIN_U9`、A→`PGND`（`:6314-6391,10233,10640`）；1SMA4752A 规格 `Vz 31.35–34.65 V@7.5 mA, Zzt 45 Ω, Zzk 1000 Ω@0.25 mA, Izm 27 mA, Pd 1 W`（SMC/YANGJIE/鲁光/世强多源一致）。
- 独立复算（§2.1 表）：TVS1 钳位 45.4 V 时 VIN_U9=40.38 V（Vz_min）/40.92 V（nom）/41.46 V（Vz_max），Iz=159–208 mA（Izm 的 5.9–7.7×），Pz=6.6–8.4 W；40 V 时 37.3–37.8 V、Pz 3.0–4.7 W；Vz_max 单元在 Iz>~15 mA 即超 35 V。ECO 的 0.49 A/34.65 V 为忽略 Zzt 的理想值（且此时 Pz≈16.9 W）。
- 影响：输入浪涌（TVS1 动作）期间 78M12 超绝对最大 15–18%，齐纳/R9 过应力；失效后 12V_PRI/5V_PRI 丢失，整机停（需换 U9/TVS6/R9）。与 Round 1 R1-12 同级保护配合缺陷，不满足“<78M12 绝对最大 35 V”的设计判据。
- 建议：ECO-007 按动态电阻/峰值功率/额定电流重选（低钳位 TVS 如 SMAJ/SMBJ 系列（须核 Vrwm 与 26.4 V 漏流）+ R9 联算，或更大功率钳位、有源限流/两级钳位），同步 BOM/EDA/docs + EVT 缓升过压（26.4→45 V 限流源，全程 VIN_U9≤35 V）；或负责人书面豁免并改写 R-09。

### [MAJOR] R3-1-02 E6-02（→R2-1-02）LOFC 仅保证 5 ms 后关波：5 ms 内 Buck 对开路 VOUT_PRE 的 LC 充电使 L3 饱和（15–27 A）、C3 达 94–102 V（100 V 额定），F2 自复位时仍出现 67–102 V 输出台阶

- 证据：`docs/ECO/ECO-006.md:15`、`docs/14:131,157`、`docs/20:62,78`（“F2 复位瞬间…不会出现高压台阶/✅ 关闭”）；网表 `VOUT_PRE` 仅 `{C3,C3B,C3C,C3D,F2-1,L3-2}`（`:10562-10570`），无泄放、`Rsh`/U7 在 F2 之后（`:10571-10586`）；固件 `loop_open_cond`/`APP_LOOP_OPEN_COUNT=50`/`BUCK_DUTY_MAX_Q16=62259`（`app_logic.c:408-416,1062,1110`、`app_logic.h:117-118,274-280`）；测试 255 checks 通过（逻辑层）。
- 独立复算（§2.2 表，20 µs 开关模型与平均模型一致）：12 V 设定 5 ms 末 VOUT_PRE=101.7 V、iL 峰 15.1 A（L 饱和模型 94.3 V/27.2 A）；55 V 设定 67.1 V/2.05 A；C3 峰值储能 1.29 J（12 V）/0.56 J（55 V）；VOUT_PRE 无泄放路径，FAULT 后保持电荷；PTC 冷却自复位（不受固件锁存控制）→ 经 Rsh 直接加到 VOUT/J2：12 V 设定 ≈94–102 V、55 V 设定 ≈67 V 台阶（比 ECO 声称要消除的 62–65 V 更差）。
- 触发条件：F2 热脱扣且 OCP 未先动作需 F2 局部温度 ≥~85–95 ℃（Ihold<1 A）或 PTC 劣化/开路（故障工况，违反 R-10 的 ≤60 ℃ 或器件失效）；一旦发生，5 ms 窗口内 L3（Isat 1.5 A）、D6 SS310（3 A）、C3（100 V）、Q6 均可能过应力/损坏，属故障扩大。
- 建议：ECO-007 增加 VOUT_PRE 钳位/泄放（如 60 V 级 TVS/齐纳 + 泄放电阻，或检测 VOUT_PRE 的硬件快速封波）与 Buck 开关电流限制；把 LOFC 窗口与 VOUT_PRE 充电时间（1/4 周期≈1.2 ms）匹配，并仿真/EVT（F2 热脱扣/开路，录 VOUT_PRE、VOUT、iL）；同步 R-10/新增残余与文档；或负责人书面豁免并如实记录。

### [MINOR] R3-1-03 占位属性与 BOM v1.5 文案残留（不影响按 BOM 下单，但“属性按 MAP/三处一致”不完全属实）

- 网表 `TVS2–TVS5` 的 Value 仍写“SMA ×5：TVS2–TVS5 逆变钳位 + TVS6 U9 局部钳位”（TVS6 已改齐纳、仅 ×4；`docs/11:88` 与 BOM `TVS2–TVS5` 行已改，EDA 未改文案）。
- 网表 `TVS6` 占位块属性 `Pd - Power Dissipation=500mW`、`Zener Voltage(Range)=31.3V~34.9V`、`Manufacturer=GOODWORK(固得沃克)`（`:6322,6344,6365-6366`），与 MAP/BOM（PDW，1 W，31.3–34.7 V）不一致；且 BOM/ORDER 明确“勿用 500 mW C48580927”。
- 网表 `C_DC1/C_DC2` 占位块 `PARTTYPE=B32522C0475M189`、`Manufacturer=TDK`、封装 `P=15.00`（`:2646,2670,2640-2707`），而 Value/MPN 为 KEMET R60 `±5%，P=22.5 mm`/C3775356。
- `BOM_v1.5.csv` 多处 Order_Note/Footprint 仍按 v1.4 EDA 状态叙述：`:22` TVS1“EDA 实产编号为…C356769 / 或 EDA 的 C356769”（EDA v1.5 已为 C178227）；`:27` F2“EDA 现为径向占位…/勿按 EDA 占位 C208481”（EDA 已为 F2920/C49326266）；`:33` L4“EDA 占位 IND-SMD_L5.7-W5.1”（EDA 已 5.0×5.0）；`:35/:37/:38` C0/C1/C2C3 的“EDA 占位 Ø8/10×10/BD16.0-L29.2”均与 v1.5 EDA 实际封装不符。采购按 LCSC/Value 与 BOM 序号无碍，但“BOM 为权威、EDA 已同步”的口径应一致。

### [MINOR] R3-1-04 关闭表/残余清单口径需随 R3-1-01/02 修订

- `docs/20:62,77` 将 R1-06、R1-12 标“✅ 关闭”；`docs/验收表.md:23` 将“VIN_U9 浪涌 ≤35 V”标“✅ 设计/计算”；`docs/ECO/ECO-006.md:14-15` 与 `docs/20:78` 将 R2-1-01/02 记为“✅ 关闭”。在 R3-1-01/02 未修复或未豁免前应改为“待 ECO-007/豁免”，R-09 改“瞬态浪涌亦可能超 35 V/齐纳过应力（若维持现电路）”，并新增/并入“F2 开路 LOFC 窗口 VOUT_PRE 储能与 L3 过流”残余。

### [NIT] R3-1-05 网表 v1.4→v1.5 的脚号 remap（非电气变化）

- TVS1（C178227 符号 1=C/2=A）、D10/D11（KT-0805R/G 符号 1=A/2=K）相对 v1.4 旧库符号脚号对调，raw diff 5 网/6 脚；按引脚名核对方向不变；`netlist_diff_v14_v15.json` 已记录 `pin_number_remaps`，`semantic_net_diff=0`。建议 PCB 阶段按新符号焊盘定义核对（README §8 已写）。

### [INFO / 待负责人] R3-1-06 R1-13 仍未决

- `docs/20:71`：ECO-006 未新增硬件 Vout OVP，以 LOFC + 软件 Vout OVP 58 V/200 µs + F2 兜底覆盖“F2 在环内脱扣”；但“Q6 D-S 短路且负载电流 <F2 Ihold 时输出仍经 L3 直通 ≈Vboost”工况明确留待负责人确认接受残余或追加硬件 OVP。文档未隐性关闭，但**本轮终审前无负责人签字**，需作为条件项保留。

---

## 5. 终审意见与条件

### 5.1 结论：**REJECT（v1.5 / `06e23b8` 不予终审签字；不得打 tag `order-ready-v1.5`）**

- **对“可交付甲方下单元器件”**：**否**。BOM v1.5 与 EDA 的料号一致性本身已合格（137/137、C99=0、无旧料、占位 10 位如实），但其中的 **TVS6 C49242706（及可能连带 R9/钳位网络）** 属于 R3-1-01 的未闭环修复件；按现 BOM 下单会配出不能保证 `VIN_U9≤35 V` 的钳位电路。F2 本体的料号（C49326266）无问题，但 LOFC 失效模式（R3-1-02）需硬件/固件改动，可能新增 VOUT_PRE 钳位/泄放或检测器件（BOM/清单需增量更新）。
- **对“打板/PCB”**：仍需 PCB 阶段（R-07，150×100 mm、`docs/19`），且须先关闭 R3-1-01/02（或书面豁免）+ E6-06/05 等条件后另行复评签字。
- **若负责人坚持在修复前先行采购**：仅可先购与两项修复无关的物料（`ORDER_CHECKLIST_v1.5.md` §A 共 63 行，除 TVS6 行及视修复方案可能涉及的 R9 行以外的其余行；C 自绕材料不受影响），并须留下书面决定；**TVS6/R9 暂停下单**，待 ECO-007 定稿。

### 5.2 关闭条件（重新提交终审/签字的必要条件）

1. **R3-1-01（TVS6 钳位）**：以 `Zzt/Izm/Pd` 及 TVS1 的 Vc 做最坏情况复算，重选 TVS6/R9（或改两级钳位/有源限流/更大功率齐纳等），确保 26.4 V 正常不导通、`VIN_PROT` 从 26.4 V 缓升至 TVS1 最大钳位（45.4 V）全程 `VIN_U9≤35 V` 且钳位件/ R9 在额定脉冲内；同步 `BOM_v1.5/LCSC_MAP/EDA/ORDER_CHECKLIST/docs/14,11,20/验收表`；EVT 必测（限流源缓升，录 VIN_U9、U9 输入电流、TVS6/R9 温度）。**或**负责人书面豁免“浪涌下 U9>35 V/齐纳过应力”，并改写 R-09 与验收表（不建议）。
2. **R3-1-02（F2 开路/LOFC）**：修订硬件/固件使 F2 开路时 `VOUT_PRE` 不超额定/不损 L3/D6/Q6/C3、F2 自复位时输出不出现高压台阶（例如 VOUT_PRE 钳位/泄放 + Buck 开关限流/快速检测，并重调 LOFC 窗口），补仿真与 EVT（F2 热脱扣/强迫开路；12 V/1 A 与 55 V/0.45 A；录 VOUT_PRE、VOUT、iL、Vgs）；修订 R-10/新增残余并移除“复位无高压台阶/✅ 关闭”表述。**或**负责人书面豁免并如实记录（不建议）。
3. **R1-13**：负责人书面确认“接受 Q6 D-S 短路 + 负载 <Ihold 时输出 ≈Vboost（软件 OVP 200 µs + F2 兜底）”或追加硬件 Vout OVP。
4. **文档/EDA 小项**：R3-1-03（TVS2–5 Value 文案；TVS6/C_DC 占位属性；BOM v1.5 的 v1.4 EDA 现状叙述）、R3-1-04（关闭表/R-09 口径）。
5. **既有下单条件保留**（若签字时一并执行）：仅按 `BOM_v1.5.csv` + `ORDER_CHECKLIST_v1.5.md` §A/§C 下单、禁用 EDA 导出 BOM；C_DC KEMET R60 100 kHz Irms 规格书截图核实（每只 0.74 A rms）；J1/J2 到料与 C430453 试插；F2 环温 ≤60 ℃（R-10）；T1 Lm 1.4–2.1 mH 验收（优选 AL≥3500/加绕 21–22 匝）；自绕 L1–L3 逐只 LCR/偏置 Isat 抽测（R-11）；库存/MOQ/预算按清单 §A/§D（A+B+C ¥257.61–441.23，含 MOQ 溢出+备件约 ¥305.61–526.23 需控备件）。

### 5.3 已独立验证通过、无需重复整改的部分

- E6-04：EDA/BOM_main ↔ BOM v1.5 LCSC 137/137（133+4 自绕）、C99=0、无旧 LCSC、占位 10 位如实、verify 63/63、DRC 0 error/5 warn、0 单脚网、4 SVG 独立无 zip、语义网表 0 变化（脚号 remap 已核）。
- E6-03：slew 仅软启期（`app_logic.c:632-638,845-849`，10 条断言通过；sim `eco006_results.json` 核心 4/4 PASS、反事实 2/4 FAIL；R-12 数值一致）。
- E6-02 的固件逻辑与测试（31 条断言、255 checks）、E6-08（`last_run.log` 入库、4 SVG 去 zip）、E6-09 文档大部分同步、E6-05/06/07 对应的 BOM v1.5/清单条目（除上述待办条件）。
- 隔离边界（仅 T1/U4/PS1；PGND/GND 无公共脚）、关键网成员、应力清单（除 TVS6 浪涌与 VOUT_PRE 异常项）。

---

## 6. 证据文件索引

- 自建脚本/输出：`.workbuddy/overnight/tmp_R3_1/`（`parse_r31.py`、`cmp_bom_r31.py`、`analyze_r31.py`、`v14.net`、`r3_1_parsed.json`、`r31_analysis_out.txt`、`out_app_logic.txt`、`out_bsp.txt`、`out_core.txt`、`test_*.exe`）
- 摘要：`.workbuddy/overnight/reviewer-R3-1.md`
- 被审证据：`hardware/eda/main_power/Netlist_main_power.net`、`BOM_main_power.csv`、`verify_main.json`、`drc_summary.json`、`lcsc_sync_report.json`、`netlist_diff_v14_v15.json`、`bom_crosscheck.csv`、`Schematic_main_power_*.svg`×4；`hardware/bom/BOM_v1.5.csv`、`LCSC_MAP_v1.5.json`、`ORDER_CHECKLIST_v1.5.md`、`bom_v1.5_check.json`；`tools/test/last_run.log`；`tools/sim/out/eco006_results.json`；`docs/ECO/ECO-005.md`、`ECO-006.md`、`docs/14`、`docs/15`、`docs/19`、`docs/20`、`docs/验收表.md`。

（本评审未修改任何项目代码/文档；未执行 git commit；仅写上述评审文件与临时脚本/输出。）
