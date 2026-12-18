# Round 2 独立复审 · R2-1（电气 / 器件应力 / ECO-005 闭环验证）

| 项 | 内容 |
|---|---|
| 评审员 | Round 2 独立复审员 R2-1（电气/应力/闭环验证） |
| 日期 | 2026-12-19 |
| 被审基线 | HEAD `00f5992`（v1.4，ECO-005 生效后；工作区干净）。对照历史：`48f2ffb`（v1.3，Round 1 被审基线） |
| 评审对象 | `hardware/eda/main_power/Netlist_main_power.net`（Protel2，137 器件/73 网/356 引脚连接）、`hardware/eda/main_power/MainPower_24V_Isolated/`（.eprj3/.esch2×4/PCB）、`BOM_main_power.csv`、SVG×4、`hardware/bom/BOM_v1.4.csv`、`sourcing_v1.4.*`、`ORDER_CHECKLIST_v1.4.md`、`docs/ECO/ECO-005.md`、`docs/14/15/19/20`、`docs/验收表.md`、`README.md`、`firmware/app/app_ctrl_params.h`、`firmware/app/app_logic.c` |
| 约束 | 只读项目文件；仅写本文件、`.workbuddy/overnight/reviewer-R2-1.md` 与 `.workbuddy/overnight/tmp_RR1/` 下脚本/输出；未改代码/文档、未提交 |

---

## 0. 方法、自建证据链与命令（不复用 `verify_main.py` 的“关键网白名单”结论）

全部脚本自建（独立于 `tmp_R1/` 的旧脚本，从零编写）：

| 脚本/产物（`.workbuddy/overnight/tmp_RR1/`） | 作用 |
|---|---|
| `parse_rr1.py` → `rr1_parsed.json` / `rr1_comps.txt` / `rr1_nets.txt` | 独立解析 Protel2：按 `[`/`]` 取器件块（DESIGNATOR/PARTTYPE/Value/Supplier Part/FOOTPRINT/Description/LCSC 额定属性），按 `(`/`)` 取网络块；自检：**137 器件 / 73 网 / 356 引脚连接；引脚重复跨网 0；悬空器件 0；单脚网 0；空网 0** |
| `analyze_rr1.py` → `rr1_analysis_out.txt` | E5-01…E5-12 逐项网络成员断言；NC/悬空脚重算；独立隔离判侧（从 PGND/GND 洪泛，跨侧器件仅 T1/U4/PS1）；Q8/Q7 偏置/功耗、C_BKIN 时延、短路 dI、R8 分压最坏、R9/VIN_U9、TVS 配合、C_DC、F2/F1 数值 |
| `extra_rr1.py` → `rr1_extra_out.txt` | EDA 网表器件（LCSC/描述/额定）对 BOM v1.4 逐位号比对；F2 环内脱扣算术；U9 局部钳位求解 |
| 对 `48f2ffb` 网表 diff（`git show 48f2ffb:… > old_v13.net`） | 逐器件/逐网对比 v1.3→v1.4：确认“增加了什么、改了什么、**没改什么**” |
| SVG 文本抽取 | 4 页 SVG 文本 grep：`SMBJ28A`/`BZT52C12`/`T1_P`/`C_DC1`/`VOUT_PRE`/`VOUT_F`/`VIN_U9`/`TVS6`/`4.3k`/`100pF` 均在；页 02 的 F2 仍显示 `MF-R110` |
| 数据手册核对（2026-12-19 WebSearch） | TDK B32522C0475M189（4.7 µF ±20% / 63 V DC / 40 V AC / PET 叠层膜 / 7.0×12.5×18.0 mm / P=15 mm / dv/dt 30 V/µs / tanδ ≤30×10⁻³@100 kHz；**数据手册未给 100 kHz Irms 单值**）；LUTE 2920L200/60GR（LCSC C49326266：60 V / Ihold 2 A / Itrip 4 A / Rmin 20 mΩ / R1max 120 mΩ / Pd 2 W / 4.5 s / 7.98×5.44×1.4 mm；族降额表 60 ℃ 1.32 A、70 ℃ 1.16 A、85 ℃ 0.90 A）；三星 CL31A106KCHNNNE = 1206 10 µF 50 V X5R |

已执行命令（摘要）：

```bash
git rev-parse --short HEAD && git status --short
python .workbuddy/overnight/tmp_RR1/parse_rr1.py
python .workbuddy/overnight/tmp_RR1/analyze_rr1.py > .workbuddy/overnight/tmp_RR1/rr1_analysis_out.txt
python .workbuddy/overnight/tmp_RR1/extra_rr1.py  > .workbuddy/overnight/tmp_RR1/rr1_extra_out.txt
git show 48f2ffb:hardware/eda/main_power/Netlist_main_power.net > .workbuddy/overnight/tmp_RR1/old_v13.net   # 再跑 diff 脚本
```

---

## 1. 结论摘要

- **ECO-005 的电气“连线”变更（E5-01…E5-12 的网络结构）11/11 全部在 v1.4 网表中真实落地**（E5-06 数值项单列，网络同样落地）；新增 6 器件（C_DC1、C_DC2、R_DC、D13、R9、TVS6）与 v1.3 网表 diff 精确一致：+6 器件、+3 网（`T1_P`/`VIN_U9`/`VOUT_PRE`）、−3 网（`VOUT_TERM`/`SWDIO`/`SWCLK`）、引脚 346→356、单脚网 2→0。
- **但“换料”只在 6 处真正进了 EDA**（C8、C_BKIN、R8、RQ7G、RQ8GS、TVS1）＋新增 6 器件；**C0 / F2 / F1 / C1 / L1 / L2 / L3 / T1 / Q7 / Q8 / Rsh / L4 / C2 / C3 / D10 / D11 / K1 / K2 / J1 / J2 的 EDA 器件未换**，多处出现“Value 文本已改、实际器件额定不符”的自相矛盾（C0 写 50 V 实为 35 V/220 mA；F2 写 60R150 实为 MF-R110 30 V/1.1 A；F1 写 2A/250V slow 实为 125 V 件；L1 写 Isat≥2 A 实为 1.3 A 件）。
- **Round 1 R1 的 15 项 BLOCKER/MAJOR 复核：✅ 关闭 9 项、⚠ 部分 3 项、❌ 未关闭 3 项**（其中 R1-08=PCB 属 R-07 已知阶段项；R1-13 无任何处置；R1-15 未闭环）。
- **Round 2 新发现：BLOCKER 0、MAJOR 3、MINOR 4、NIT 3**；最重三条：
  1. **R2-1-01（MAJOR，E5-10 未真正闭环）**：`TVS6=SMAJ33A` 的 Vbr 36.7–40.6 V @1 mA，**高于 78M12 的 35 V 绝对最大输入**；R9 22 Ω 下浪涌时 `VIN_U9≈37–39 V`，“U9 局部 ≤35 V”不成立（BOM v1.4 U9 行自己也写“≤53.3 V”）。
  2. **R2-1-02（MAJOR，E5-08 新引入）**：F2 移入电压反馈环后，若 F2 在 PWM 使能期间脱扣（F2 环温 ≥70–85 ℃ 时 Ihold 降至 1.16–0.90 A，可低于 1.0 A CC 设定而不触发 1.16 A OCP），环路失反馈 → Buck 占空比升至 `BUCK_DUTY_MAX_Q16=62259`（0.95）→ `VOUT_PRE` 升到 ≈62 V（空载 DCM 可接近 Vboost 65 V）；PTC 复位瞬间输出端出现 ~62–65 V 过压台阶（0–55 V 额定），固件 RUN 态无失反馈/欠压判据，只靠 58 V 绝对 OVP 200 µs 才关断。
  3. **R2-1-03（MAJOR / R1-15 未闭环）**：EDA 工程 + `BOM_main_power.csv` 仍含旧料/占位/系统库料，与 BOM v1.4 有 **21 个位号 LCSC 不一致**；若按 EDA 导出物采购/贴片，C0=35 V、F2=30 V/1.1 A、F1=125 V，恰好破坏 ECO-005 的三项安全修复。
- **评审结论：NOT READY（对 Round 3 终审门未就绪）**——无首板必败级 BLOCKER 残留，但 3 项 MAJOR（含 1 项 Round 1 未处置 MAJOR R1-13）需 ECO-006/负责人豁免后再复审。

---

## 2. 必查 1：ECO-005 逐项闭环（仅依据 v1.4 网表/工程自算）

> 行号指 `hardware/eda/main_power/Netlist_main_power.net`；网络成员格式 `位号-脚[符号脚名]`。全部断言由 `analyze_rr1.py` 输出（`rr1_analysis_out.txt`）。

### E5-01 RSD3 下拉 —— ✅ 落地
- `SD_BUCK`（:10105-10108）= **RSD3-2 + U5-11[IR2110PBF-SD]**（仅 2 脚）；**RSD3-1 ∈ `GND`**（:9910-9978）；`RSD3` Value=10k，LCSC C17414（:5269-5337）。
- `3V3`（:10116-10129）不再含 RSD3-1；U5-9[VDD]=`3V3`、U5-12[LIN]=`GND`、U5-13[VSS]=`GND`。SD=0 使能成立；与 v1.3 diff：`3V3 −{RSD3-1}`、`GND +{RSD3-1}`。

### E5-02 U4 VDD1=3V3 —— ✅ 落地
- `3V3` = {…, **C_A5-1**, …, **U4-1[ADUM1200ARZ-RL7-VDD1]**, U5-9, …, J3-4, J5-1, RP1-1, R_OCP-1}；`GND` 含 **C_A5-2**、**U4-4[GND1]**；`5V_PRI`（:10138-10143）= {U10-3, C_A4-1, C_A6-1, **U4-8[VDD2]**}。
- VIH=0.7×3.3=2.31 V < STM32 VOH(min) 2.9 V（余量 0.59 V）。

### E5-03 U8 VCC=5V_SEC —— ✅ 落地
- `5V_SEC`（:10150-10161）= {C_A11-1, C_A12-1, C_D1-1, C_DEC_U7-1, **C_DEC_U8-1**, J4-4, U1-18, U11-3, U7-6, **U8-8[LM393DR-VCC]**}；`GND` 含 **C_DEC_U8-2**。
- `OCP_TH`（:10229-10233）= {U8-2[1IN−], RP1-2, C_OCP-1}；**RP1-1 ∈ `3V3`**、RP1-3 ∈ `GND`；**R_OCP-1 ∈ `3V3`**、R_OCP-2 ∈ `BKIN`；**U8-6[2IN−]=GND、U8-5[2IN+]=GND**；U8-7(2OUT) 无网（NC，计入 29 NC）。
- VICR @5 V：0…3.5 V（25 ℃）/ 0…3.0 V（全温）；阈值 2.9 V（1.16 A）在范围内；**全温余量仅 0.1 V**（EVT 全温复测阈值，见 `rr1_analysis_out.txt`）。2IN+/2IN− 均接 GND 属可接受但不推荐的闲置接法（见 NIT R2-1-10）。

### E5-04 Q8 旁路钳位 —— ✅ 落地（22 V 输入偏置略低于 Izk，安全）
- `Q8_G`（:9986-9991）= **{Q8-1[G], RQ8GS-1, Q9-3[D], D13-2[A]}**；`RECT_P`（:9901-9908）= {D1-1[K], D2-1[K], NTC1-1, Q8-3[S], RQ8GS-2, **D13-1[C]**}。
- D13 = BZT52C12，LCSC C541639，SOD-123（与 D12 同料号；D13 块 :3501-3575，Vz 11.4–12.7 V，Pd 350 mW）；**RQ8GS Value=10k、LCSC C17414**（:3205-3273）；Q9-2[S]=`GND`。
- 自算（`analysis` §4）：D_eff=0.948，RECT_P = 20.16 / 22.05 / 23.95 / **24.33 V**（22/24/26/26.4 V 输入）。
  - 稳压管偏置 Iz=(RECT_P−12 V)/10 k = **0.82 mA@22 V / 1.00 mA@24 V / 1.23 mA@26.4 V**；`P_RQ8GS` 6.7 / 10.1 / 15.2 mW；`P_D13` 9.8 / 12.1 / 14.8 mW；Q9 灌流 ≤1.23 mA（2N7002 无问题）。
  - Vsg 钳位 **−12 V（±20 V 的 60%，余量 40%）**；22 V 输入时 Iz 0.82–0.88 mA 略低于 Izk(typ 1 mA)，由 11.4–12.7 V 范围推算 Vsg≈−11.4 V，仍安全。
  - 关断速度：τ=RQ8GS×Ciss≈10 k×2.55 nF=**25.5 µs**，Vgs 从 −12 V 放到 −2 V 约 **45.7 µs**（毫秒级旁路时序下可忽略）；开通沿由 Q9+D13 钳位，无栅氧过冲风险。

### E5-05 RQ7G=10k —— ✅ 落地
- `Q7_G`（:9761-9765）= {Q7-1[G], D12-2[A], RQ7G-1}；D12-1[C] ∈ `VIN_PROT`；**RQ7G-2 ∈ `PGND`**；RQ7G=10k、C17414（:353-421）。
- Iz=(Vin−12)/10 k = **1.00 mA@22 V / 1.20 mA@24 V / 1.44 mA@26.4 V**（≥Izk 1 mA）；P_RQ7G=12.0–17.3 mW；P_D12 同量级；Q7 损耗 1.45²×15 mΩ=31.5 mW（另栅极 15 mW）。反接：D12 反偏、RQ7G 把栅拉 PGND，Vgs≈0 ✅。

### E5-06 C_BKIN=100pF —— ✅ 落地（设计值合规；实测待 EVT）
- `BKIN`（:10221-10227）= {U8-1[1OUT], R_OCP-2, **C_BKIN-1**, U1-1[PB12], U1-2[PB13]}；`C_BKIN-2`=`GND`；C_BKIN = `08055A101J4T2A`，Value `100pF/50V C0G`，LCSC C273672，C0805（:8621-8683）。
- 自算总封波时延：typ 0.30 µs(t_pd) + 0.016 µs(100 pF×2.5 V/16 mA) + 0.094 µs(IR2110 toff) + ~0.05 µs(栅放) = **0.46 µs**；worst 1.30 µs + 0.042 µs(6 mA) + 0.125 µs + ~0.15 µs = **1.62 µs** ≤3 µs（余量 46%）。
- 短路 dI/dt=65 V/2.2 mH=**29.5 mA/µs** → 1.7 µs 内 ΔI=0.050 A → **I_pk≈1.21 A < L3 Isat≥1.5 A**；封波恢复 τ=R_OCP×C_BKIN=10 k×100 pF=**1.0 µs**。EVT 须实测（含 100 pF 抗噪/误触发 10 次）。

### E5-07 C8=10µF/50V 且在 VIN_PROT —— ✅ 落地
- `C8` = `CL31A106KCHNNNE`（三星 1206 10 µF 50 V X5R），LCSC **C3040898**，FOOTPRINT **C1206**（:6395-6451）；`C8-1 ∈ VIN_PROT`、`C8-2 ∈ PGND`（位置与 v1.3 相同）；26.4 V 时 52.8% 额定；器件由 C15850（0805/25 V）换为 C3040898（1206/50 V）。

### E5-08 F2 位置/料号 —— ⚠ 网络 ✅；BOM v1.4 料号 ✅；**EDA 器件 ❌ 未换**
- 网络（:10056-10077）：`VOUT_PRE` = {L3-2, C3-1, C3B-1, C3C-1, C3D-1, **F2-1**}；`VOUT_F` = {**F2-2**, Rsh-1, U7-8[IN+]}；`VOUT` = {Rsh-2, U7-1[IN−], R1-1, R5-1, J2-1}；`VOUT_TERM` 已删除；F2-1 不再在 `VOUT`。U7 极性：IN+=VOUT_F、IN−=VOUT（正电流输出正）✅。
- F2 料号评估（针对 BOM v1.4 的 `2920L200/60GR`，LCSC C49326266，LUTE 陆特；独立查 LCSC：60 V / Ihold 2 A / Itrip 4 A / Rmin 20 mΩ / R1max 120 mΩ / Pd 2 W / 4.5 s / 2920 7.98×5.44×1.4 mm）：**Vmax 60 V vs 55 V 余量 8.3%**；Ihold 60 ℃ **1.32 A** > 1 A（余量 32%），70 ℃ 1.16 A，85 ℃ 0.90 A；Itrip 4 A > 硬件 OCP 1.16 A（OCP 先动）✅；55 V/0.45 A 时压降 9–54 mV、功耗 4–24 mW（可忽略）；0.5 V/1 A 时压降 20–120 mV、功耗 20–120 mW（在反馈环内被补偿）✅。
- **但 EDA 器件（:4623-4705）仍是 `MF-R110` / C208481 / 插件 `FUSE-TH_L9.5-W3.5-P5.08`**：属性 `Vmax 30V / Ihold 1.1A / Itrip 2.2A / Rmin 100mΩ`，仅 `Value` 改为 `60R150`（且 `sourcing_v1.4.md:11,79` 明确“60R150 未检索到、疑不存在”，并推荐 C50766775）；SVG 页 02 仍显示 `MF-R110`。**同一 F2 在三处三个料号**：EDA=60R150/MF-R110、sourcing=C50766775（1.5 A 档，60 ℃ 0.94 A）、BOM/ORDER_CHECKLIST/docs/14/20=2920L200/60GR C49326266。
- 另见新问题 R2-1-02（F2 入环后的脱扣行为）。

### E5-09 C_DC1/C_DC2+R_DC 隔直 —— ✅ 落地（设计合理；Irms 无手册单值，EVT 测温）
- `SW_A`（:9773-9784）= {Q1-3, Q2-2, RGS1-2, TVS2-2, TVS3-1, U2-6[VS], C4-2, **C_DC1-1, C_DC2-1, R_DC-2**}，**不含 T1**；`T1_P`（:9882-9887）= {**C_DC1-2, C_DC2-2, R_DC-1, T1-1**}；`SW_B` 含 T1-3 ✅。
- C_DC1/2 = `B32522C0475M189`（TDK 4.7 µF ±20% 63 V PET 叠层薄膜，7.0×12.5×18.0 mm，P=15 mm，LCSC C3767651，TH），Value `4.7uF/63V film`；R_DC=100 k（C149504）。
- 自算：C=9.4 µF，Xc@50 kHz=**0.3386 Ω**；原边 1.48 A rms 方波 → 每只 **0.74 A rms**；基波 V1≈0.45 V rms、三角纹波 **1.57 V pp**（C 上直流偏置≈0）；ESR（tanδ≤30×10⁻³@100 kHz → ≤10 mΩ/只）→ 每只自热 ≈**5.5 mW**；dv/dt 实际 0.157 V/µs ≪ 额定 30 V/µs；63 V 耐压对 ≤1.6 V 纹波余量极大。**TDK 数据手册无 100 kHz Irms 单值**（允许 AC 电压–频率曲线仅到 55 ℃，>55 ℃ 需降额）→ 结论：无超规证据，须按 ORDER_CHECKLIST:204 索取曲线 + EVT 测温升。
- 压降/伏秒：`docs/14:23/73,209` 取 0.42–0.50 V 压降并据此复核 Vbus 21.1/19.2/23.1 V（Dmax 0.7046 ≤0.88、UVLO 17.5 V 余量 1.7 V、Boost 25 W 最坏 iLpk 1.87 A）；严格相量看串联容性压降主要在无功方向（一阶 ΔV≈Xc²/(2R_eq)≈5 mV），文档取值偏保守，方向安全。Vbus 压降与 Dmax/UVLO 复核 **PASS（保守）**。
- R_DC：τ=100 k×9.4 µF=**0.94 s**；其作用只是定义 C_DC 直流电位（稳态 V_C,dc→0，V(T1_P) 平均=Vbus/2）；稳态 C_DC 上无直流，R_DC 上仅 Vbus/2 的 100 k（P≈1.4 mW）。启动时 50% 对称占空比下 SW_A/SW_B 平均均为 Vbus/2，**不会产生充电浪涌**（单次脉宽失配 0.24 mV·s → C 上 0.026 V，可忽略）；R_DC 100 k 跨原边绕组的直流电流 <µA 级，不引入偏磁。

### E5-10 TVS1 / C0 / R9+TVS6 —— ⚠ TVS1 极性与 C0 选型 ✅（C0 未进 EDA）；**TVS6 钳位 ❌ 不成立**
- **TVS1**（:137-217，:9740-9744，:9710-9738）：EDA 实际为 `SMBJ28A`，LCSC C356769，SMB；**TVS1-1[A] ∈ PGND、TVS1-2[K] ∈ VIN_F**（按符号脚名：阴极接电源正 VIN_F、阳极接 PGND → 反向截止，**方向正确**；v1.3 是 TVS1-1(K)→VIN_F，v1.4 极性引脚因新符号 pin1=A 而翻转，网络正确）。Vrwm 28 V（>26.4 V）、Vbr 31.1–34.4 V、Vc 45.4 V@13.2 A：C0 50 V 时余量 9.2%；PS1 见最高 45.4 V → 仍为 R-01。**PCB/装配须核对 C356769 符号 pin1=A/pin2=K 与 SMB 焊盘（pad1 通常为阴极色带）映射**（见 R2-1-06）。
- **C0**：EDA 器件（:423-497）仍为 `XT220UF35V90RV0076` / C2992607：属性 `额定电压 35V、纹波 220mA@120Hz、Ø8 SMD`，仅 Value 文本写 `220uF/50V`；BOM v1.4/ORDER 为 `C3291472`（AISHI 220 µF/50 V 固态 2.3 A@100 kHz、ESR 30 mΩ、D10×12.5）→ **若按 EDA 贴装，TVS1 钳位 45.4 V 时 35 V C0 过压 30%**（见 R2-1-03）。
- **R9**（:5893-5961）：`CRH2512F22R0E04Z`，22 Ω ±1%，LCSC C175252，R2512；`VIN_PROT −{C_A1-1,U9-1}`、`VIN_U9`（:10131-10136）= {R9-2, U9-1[78M12-IN], TVS6-1[K], C_A1-1} ✅。
  - VIN_U9 = VIN_PROT − I×22 Ω；12V_PRI 负载 = IR2104×2 静态+栅极 14.2 mA（docs/14:161）+ U10→5V_PRI ≈5 mA → **I≈20–25 mA**（保守取 15–30 mA）→ 压降 **0.33–0.66 V**；VIN_U9(min)=21.91−0.46≈**21.45 V**（30 mA 时 21.25 V）≫ 78M12 最小输入 14 V（协调目标 14.5 V），余量 ≈6.9 V ✅；R9 连续功耗 22×0.021²≈**9.7 mW**（浪涌见下）；U9 耗散 @26.4 V/21 mA：VIN_U9≈25.94 V → (25.94−12)×0.021≈**0.29 W**（TO-252 需铺铜，EVT 测温）。R9 实测器件为 2 W 档（EDA 描述“功率 2W”，BOM 写 1 W，无害，见 R2-1-07）。
- **TVS6**（:5963-6037）：`SMAJ33A`，C143131，SMA；TVS6-1[K]→VIN_U9、TVS6-2[A]→PGND（方向正确）；**仅出现在 VIN_U9/PGND 两网** ✅。
  - **钳位失效**：SMAJ33A Vrwm 33 V，**Vbr 36.7–40.6 V @1 mA**，Vc 53.3 V@7.5 A（EDA 库描述写“击穿电压 40.6 V”）；而 78M12 输入绝对最大 **35 V**。① 缓升过压：VIN_U9 在 VIN_PROT≈**35.3–35.7 V** 即达 35 V，此时 TVS6 尚未导通（≥36.7 V 才击穿）；② 浪涌（TVS1 钳位 45.4 V）：解 `V=38.5+1.97·I`、`I=(45.4−V)/22` → **VIN_U9≈37.4 V（Vbr 取下限）～39.1 V（nom），I≈0.29–0.36 A**，P_R9≈1.8 W 脉冲、P_TVS6≈11 W 脉冲 → U9 超 35 V 5.6–12%。ECO-005 E5-10 的“U9 局部 ≤35 V”**不成立**；BOM v1.4 的 U9 行自己也写“TVS6 SMAJ33A 局部钳位 ≤53.3 V”。（SMAJ28A 备选：Vbr max 34.4 V + Rdyn 0.83 Ω×0.24 A → ≈34.8 V，仍太临界。可考虑 SMAJ26A/SMBJ26A（Vbr 28.9–31.9 V，22 Ω 下 ≈32.5 V，余量 7%）或 28–30 V 级 + 加大 R9 到 33–47 Ω 复算，并保证 Vrwm > VIN_U9(max)=26.07 V。）

### E5-11 R8=4.3k —— ✅ 落地
- `VBOOST_DIV`（:10197-10201）= {R3-2, R8-1, RS3-1}；R8-2=`GND`；R8=`0805W8F4301T5E` 4.3k 1%，**C17667**（:7895-7963）；R3=100k。
- 换算：比 4.3/104.3=0.041227、**K=24.2558**、FS=**80.04 V**；65 V→2.680 V；**72 V→2.968 V**；±1% 最坏（R3 −1%/R8 +1%）：比 0.042025、FS 78.52 V、**72 V→3.026 V（3.3 V 的 91.7%，余量 8.3%）**。固件 `firmware/bsp/bsp_adc.h:59` `ADC_K_VBOOST_Q16=1281020`（19.5468 mV/LSB → ×4095=80.04 V）✅。

### E5-12 J3-1/2 NC —— ✅ 落地
- J3 的网：`J3-3 ∈ GND`、`J3-4 ∈ 3V3`；**J3-1、J3-2 不在任何网**（器件块仅 pins=3,4）；`SWDIO`/`SWCLK` 网已不存在；**单脚网 0**；NC 29 含 J3-1/J3-2。README:19、docs/15:22、docs/19:115 说明与 EDA 一致（SWD 用核心板 4P 排针）。

### 新器件与全量位号/值核对 —— ✅ 计数一致；⚠ 器件实体未全换
- **137 器件 / 73 网 / 356 引脚连接 / NC 29** 独立复算一致：
  - 新增 6 个 = {**C_DC1, C_DC2, R_DC, D13, R9, TVS6**}（与 131+6=137 吻合，`diff v1.3→v1.4` 无其它增删）。
  - 总脚数 385 − 已用 356 = **29 NC**：J3(1,2)=2、T1(2,5)=2、U1(16 个未用 IO)=16、U5(1,4,8,14)=4、U6(1,5,8)=3、U7(4)=1、U8(7)=1 → 2+2+16+4+3+1+1=**29**；与 `drc_summary.json` CHECKFLOATPIN 29 一致。
  - 值核对：10k 电阻 18 只（含 RQ7G/RQ8GS/RSD3/R_OCP…）、100k 5 只（R1/R2/R3/RQ9PD/R_DC）；diff 中“改值”仅 RQ7G、RQ8GS（100k→10k）、R8（4.7k→4.3k）、C_BKIN、C8、TVS1（器件）、以及 C0/F2/L1/L2/L3/T1 的**文本**。
  - 器件核对（EDA 实际器件 vs BOM v1.4，21 处 LCSC 不一致）：见 R2-1-03 表。

---

## 3. 必查 2：隔离边界复测（独立判侧）

由 `analyze_rr1.py` 洪泛（PGND=初级，GND=次级，跨侧器件仅 T1/U4/PS1 不参与传播）：

- 73/73 网全部可判侧（未分类 0）；仅 **T1、U4、PS1** 三个器件跨侧；无任何非跨侧器件同时触及两侧网络。
- T1：1→`T1_P`(P)、3→`SW_B`(P)、4→`SEC_A`(S)、6→`SEC_B`(S)；2/5 NC。U4：1→`3V3`(S)、2/3→`PWM_A/B_MCU`(S)、4→`GND`(S)、5→`PGND`(P)、6/7→`PWM_B/A`(P)、8→`5V_PRI`(P)（信号方向 S→P 正确）。PS1：1→`VIN_PROT`(P)、2→`PGND`(P)、4→`GND`(S)、6→`12V_RAW`(S)。
- **PGND（27 脚）与 GND（67 脚）无公共脚**；同时出现在两网的器件只有 U4、PS1（即跨侧器件本身）。
- **C_DC1/C_DC2/R_DC**：{SW_A, T1_P} 均初级（P）✅；`C_DC` 虽新跨在 SW_A↔T1_P，但两网同侧。
- **D13 / RQ8GS / Q8 / Q9 / RQ9G**：{RECT_P, Q8_G, V_NTC, VOUT, GND, PB14} 均次级（S）✅——注意这里“次级”是隔离输出侧（整流后 0–24.33 V DC）；`RECT_P` 最高 **24.33 V**（26.4 V 输入），Q8 Vds 额定 −40 V（1.64×），D13 阴极耐压 Vrwm 12 V 档对 12 V 钳位 ✅；Q8 栅氧由 D13 钳在 −12 V（±20 V 的 60%）✅。
- **RQ7G / D12**：{PGND, VIN_PROT, Q7_G} 均初级（P）✅；**R9/TVS6**：{VIN_PROT, VIN_U9, PGND} 均初级（P）✅；**C_A1** 在 `VIN_U9`（初级）✅。
- 结论：**隔离边界未被 ECO-005 破坏**；与 v1.3 相同，仅 T1/U4/PS1 跨侧。

---

## 4. 新问题清单（Round 2 独立发现）

### [MAJOR] R2-1-01 E5-10 的 U9 局部钳位不成立：TVS6=SMAJ33A（Vbr 36.7–40.6 V）高于 78M12 绝对最大输入 35 V
- 证据：网表 :5963-6037 `TVS6=SMAJ33A`（C143131，Vrwm 33 V、Vc 53.3 V@7.5 A；EDA 库描述“击穿电压 40.6 V”，规格书 Vbr 36.7–40.6 V@1 mA）；`docs/ECO/ECO-005.md:44`（E5-10）称“U9 局部 ≤35 V”；`BOM_v1.4.csv` U9 行却写“TVS6 SMAJ33A 局部钳位 ≤53.3 V”；`docs/14:40` 仅写“TVS6 SMAJ33A 局部钳位”。
- 自算（`extra_rr1.py`）：VIN_U9 达 35 V 时 VIN_PROT 仅 35.3–35.7 V（远早于 TVS6 的 36.7 V 最小击穿）；TVS1 钳位 45.4 V 时，22 Ω+TVS6 组合给出 **VIN_U9≈37.4–39.1 V、I≈0.29–0.36 A**，U9 超绝对最大 5.6–12%。35–36.7 V 区间完全无保护；缓升过压（适配器误配/失效）可长期超压。
- 影响：78M12 过压损坏 → 12V_PRI 丢失 → IR2104×2 停驱（逆变停）、U10→5V_PRI 丢失（U4 副边失电）→ 整机无输出（失效非破坏性但需换件）；与 R1-12 同级（保护配合缺陷）。属于 E5-10 自身未闭环，非“有据豁免”。
- 建议修复（ECO-006）：TVS6 改 **Vbr,max + Rdyn·I_clamp ≤ 35 V 且 Vrwm ≥ 28 V** 的器件——例如 **SMAJ26A/SMBJ26A**（Vrwm 26 V，Vbr 28.9–31.9 V@1 mA；22 Ω 下：V≈31.9+1.07×(45.4−31.9)/(22+1.07)≈**32.5 V**，余量 7%）或 28–30 V 级钳位 + 把 R9 加到 33–47 Ω 后复算（VIN_U9(min) 仍 ≥21 V）；同步 BOM/EDA/docs/14/ECO；EVT：VIN_PROT 用限流源从 26.4 V 缓升到 45 V，示波器测 VIN_U9、U9 输入电流，须全程 ≤35 V。
- 另：ECO-005 E5-10 依据列写“PS1 … 列为残余风险 **R-05**”，§3 中 PS1 实为 **R-01**（NIT R2-1-08）。

### [MAJOR] R2-1-02 E5-08 把 F2 移入电压反馈环后：PTC 脱扣 → 环路失去反馈 → VOUT_PRE 升至 ≈62–65 V → 复位瞬间输出过压
- 证据：`VOUT_F`/`VOUT` 均在 F2 之后（:10056-10077）；R1-1 取 `VOUT`（:10065-10071）；固件 `BUCK_DUTY_MAX_Q16 62259`（0.95，`firmware/app/app_ctrl_params.h:70`）；`app_logic.c`/`docs/15:121-133` 的故障表只有 VOUT_OVP/VBOOST_OVP/VBUS_OVLO/VBUS_OVP/HW_OCP/BOOT/BOOST/BUCK 超时，**RUN 态无“Vout 失反馈/欠压”判据**；VOUT_OVP 绝对 58 V、2 次（200 µs）。
- 自算：F2 断开时 VOUT_F/VOUT≈0、I_SENSE≈0 → CC 环不限流、CV 环把 Buck 占空比推到 0.95 → **VOUT_PRE≈0.95×Vboost≈61.7 V**（空载 DCM 下可接近 Vboost=65 V）；C3 为 100 V 耐压（不坏），但 F2 复位瞬间输出（J2/负载，额定 0–55 V）出现 **~62–65 V、持续到 58 V OVP 连续 2 次触发（≈0.2–0.5 ms）**的过压台阶。
- 触发条件：需要“PWM 使能状态下 PTC 脱扣”。常温硬故障（过载/短路）在 ≤1.7 µs 内被硬件 OCP（1.16 A）封波并锁存，F2 来不及到 Itrip 4 A；但 **LUTE 2920L200 族降额：60 ℃ 1.32 A、70 ℃ 1.16 A、85 ℃ 0.90 A**，若 F2 局部环温 ≥70–85 ℃（靠近 Q1–Q6/T1/电源散热），Ihold 降到 ≤1.16 A（OCP 点）甚至 <1.0 A（CC 设定），**1.0 A 恒流运行即可使 PTC 慢脱扣而 OCP 不动作** → 失反馈→占空比饱和→复位过压。ORDER_CHECKLIST O-02 只要求“F2 环境 ≤55 ℃、≥1.4 A”，未分析此反馈失效路径。
- 影响：输出端 0.2–0.5 ms 的 62–65 V 过压（超 55 V 额定 13–18%）；若负载为 55 V 额定且带输入电容，复位瞬间有额外浪涌；C3/Rsh/U7（80 V）本身不超限，固件会在 200 µs 后锁存 VOUT_OVP。属 E5-08 位置变更新引入的失效模式。
- 建议修复（任一或组合）：
  1. 固件（首选，成本 0）：RUN 状态增加“`Vout < 0.5·Vset`（且 Iout≈0）持续 5–10 ms → 封波 + FAULT（如 0x0C `VOUT_LOST`）”，或限制 Buck 最大占空比 `D ≤ Vout_max/Vboost_min`（但 55 V 输出 65 V 输入需 0.85，会牺牲低压差…更推荐前者）；并把该故障入 `docs/15` 故障表与测试；
  2. 热设计：F2 布置远离热源、EVT 实测最坏环温下 Ihold（目标 ≥1.3 A 或 ≥1.3×OCP 1.16 A）；O-02 改写为“F2 环温须 ≤55 ℃，否则改 2.5 A/5 A 档 PTC（须复核 Itrip 与 OCP 先后）”；
  3. 残余风险登记 + EVT：热风加热 F2 至脱扣，观察 VOUT_PRE/VOUT 波形与 OVP 动作，记录 ≤0.5 ms/≤65 V 台阶。

### [MAJOR] R2-1-03 EDA 工程（网表器件/BOM_main_power.csv/SVG）未随 ECO-005 换料：与 BOM v1.4 有 21 个位号 LCSC 不一致，多处 Value 文本与器件实际额定直接矛盾
- 证据（`extra_rr1.py` 逐位号比对；EDA 器件属性取自网表器件块 Description/Voltage Rating 字段）：
  - **安全相关“假换料”**：`C0`（:423-497）=`XT220UF35V90RV0076`/C2992607，EDA 属性 `额定电压 35V、纹波 220mA@120Hz`，Value 却写 `220uF/50V`（BOM v1.4=C3291472 50 V 固态 2.3 A）；`F2`（:4623-4705）=`MF-R110`/C208481，EDA 属性 `Vmax 30V / Ihold 1.1A / Itrip 2.2A / Rmin 100mΩ`、插件径向，Value 写 `60R150`（sourcing_v1.4.md:11,79：“60R150 未检索到、疑不存在”；BOM=C49326266 2920L200/60GR）；`F1`（:61-135）=`0251002.MXL`/C3165649，EDA 属性 `额定电压(AC) 125V`，Value 写 `2A/250V slow`（BOM=0218002.MXP C142702 5×20 慢断 + 座 C206887）；`L1`（:3577-3641）=`CDRR157NP-221MC`/C17442802，EDA 属性 `额定电流 900mA、饱和电流 1.3A`，Value 写 `220uH/Isat>=2A/DCR<=0.15R`（BOM=自绕 T106-26 49T/0.8mm）；`C1`=C48970703（35 V/286 mA@120Hz；BOM=C46550472 固态 3.8 A）。
  - **占位/系统库料仍在 EDA**：`T1`=EE19-600:600 C9900292356（Value 改 EE30/PC40 20:20 0.6mm，封装 XFMR-TH_6P-L19.0）；`L2`=AIAP-03-102K C186779；`L3`=LGA0410-222KP52E C723860；`Q7/Q8`=AOD4185 C2984007（BOM=C400894）；`Rsh`=C9900015239（BOM=C5127854）；`L4`=C9900015114（BOM=C84608）；`C2/C3`=C9900190518（BOM=C5178523）；`D10`=C9900066565、`D11`=C9900017027；`K1/K2`=C9900014294（BOM=C49023391）；`J1/J2`=KF2EDGK-5.08-2P C9900089420（插头料号）却配 `CONN-TH_2P-P5.08_DB2EVC-5.08-2P-BK`（针座封装；BOM=C430457 座 + C440880 插头 C440880）；`TVS1`=C356769（BOM=C178227，同规格二选一，可接受）。
  - 21 个不一致位号：**C0, C1, C2, C3, D10, D11, F1, F2, J1, J2, K1, K2, L1, L2, L3, L4, Q7, Q8, Rsh, T1, TVS1**（`rr1_extra_out.txt`）。
  - diff v1.3→v1.4 显示：ECO-005 在 EDA 里真正换料的只有 C8、C_BKIN、R8、RQ7G、RQ8GS、TVS1；其余只是 Value 文本。
- 现状与影响：EDA README §3/§7 与 ORDER_CHECKLIST §F 已披露“EDA 占位/沿用旧库件”，BOM v1.4 + ORDER_CHECKLIST 的采购路径是对的；但 ① `BOM_main_power.csv`（由真实网表生成，60 行）仍列出 C3165649/C208481/C2992607 等不可下单/不合规编号且无“占位/不可下单”标注；② 任何按 EDA 工程导出 BOM/贴片坐标的路径都会把 35 V C0、30 V F2、125 V F1 贴上去——恰好使 ECO-005 的 E5-10/E5-08/E5-19 失效；③ schematic 上“Value=50 V/60R150/2A/250V slow”与实际器件不符，误导调试与复审；④ `docs/20` 表 #6/#11 的“EDA 换料/BOM v1.4 全部换真实编号”表述易被读成 EDA 已闭环（实际 EDA 未闭环，R1-15 未关闭）。
- 建议修复：PCB 阶段前**必须**把 EDA 库器件换成 BOM v1.4 实体（至少 C0/F2/F1/C1/L1/Q7/Q8/Rsh/L4/C2C3/J1J2/T1/L2/L3），或由脚本从 BOM v1.4 回填 EDA；若推迟到 PCB 阶段，则先在 `BOM_main_power.csv` 加“占位/不可下单”列（不得留可下单 LCSC 行）、在 `docs/20`/验收表显式列为 R 清单残余（如 R-09），并在 `ORDER_CHECKLIST` 顶部写明“禁止由 EDA 直接导出 BOM 下单”。

### [MINOR] R2-1-04 文档残留：`docs/14` 自举电容仍写“1µF/25V”（docs/14:52、127）而 EDA/BOM 为 1 µF/50 V（C141772）；R1-22 开关损耗预算仍按 200 ns/0.34 W（docs/14:50-51），未见 R1-22 要求的“按 IR2104 实际驱动电流修正为 ≈0.42 W/四管或注明 ZVS 依赖”的更新。
- 影响：文档与实物不一致，不改变电性能（自举两端仅 12 V，25 V 也够；50 V 更优）。
- 建议：docs/14 改 `1µF/50V`；开关损耗段补“硬开关估算 0.42 W/四管；520 ns 死区具备 ZVS 条件，以 EVT Vds 波形/壳温为准”。

### [MINOR] R2-1-05 新引入残余未进 R 清单：自绕磁件 Isat 临界（L2≈2.5 A、L3≈1.55–1.6 A，典型偏置曲线估算，AL±8% 可能下移）、自绕件占板面积（O-04：T157×2+T106+EE30≈4870 mm²，仅见 `sourcing_v1.4.md:205`，未进 ORDER_CHECKLIST/验收表）、C_DC 体积（2×18×12.5×7 mm，P=15 mm 插件）、F2 2920 封装与环温热降额（O-02）。
- 影响：ECO-005 §3 的 R-01…R-08 与实物一致（已逐条核对：R-01 PS1 仅稳态保护、R-02 Rsh 2 脚 Kelvin、R-03 冷启、R-04 环路角、R-05 ISR 预算、R-06 HAL、R-07 无 PCB、R-08 多模型/视频），但上述 4 项新残余不在 R 清单内。
- 建议：验收表/ECO 残余风险补 **R-09**（ECO 换料未进 EDA → R2-1-03）、**R-10**（F2 环内脱扣过压 + 环温热降额 → R2-1-02）、**R-11**（自绕磁件 Isat 临界/占板面积/C_DC 体积）。

### [MINOR] R2-1-06 TVS1 符号引脚极性与 SMB 焊盘编号习惯相反，须在 PCB/首板前核对
- 证据：EDA `SMBJ28A` 符号 `pin1=A→PGND、pin2=K→VIN_F`（按脚名方向正确），但其封装 `SMB_L4.6-W3.6-LS5.3-L-FD` 是通用 SMB 二极管封装（行业习惯 pad1=阴极色带端）；TVS2–5 的 `SMAJ33A` 则是 pin1=K。若 C356769 库封装 pad1 实为 K，而符号 pin1=A，则贴装后 TVS1 反接 → 正常 24 V 下持续导通/烧毁。
- 影响：安全相关单点；虽符号/封装同源系统库通常自洽（浅层无法证明），必须验证。
- 建议：PCB 阶段导出封装焊盘编号核对；首板上电前用万用表二极管档确认——单向 TVS 阴极应在 `VIN_F`：红表笔接 PGND（阳极）、黑表笔接 VIN_F（阴极）应正向导通（约 0.5–0.7 V），反接为高阻/OL；丝印加“K/色带”标记，EVT 记录。

### [MINOR] R2-1-07 次要规格/编码不一致：R9 在 EDA 为 2 W 档（描述“功率 2W，工作电压 200 V”）而 BOM/ORDER 写 1 W（C175252 同料号，无害，需统一文案）；`sourcing_v1.4.md:99` 给 C_DC 的首选是 `C3774618`（B32522C0475J000 ±5%）而 EDA/BOM/ORDER 为 `C3767651`（B32522C0475M189 ±20%），两处 LCSC 需统一并核实可购性。
- 另：F1 2 A 慢断在 22 V/25 W 输入稳态 1.45–1.50 A（docs/14 预算 η=0.79、Vbus 21.1 V），60–70 ℃ 环温下保持电流约降 10–20%（≈1.6–1.8 A），余量约 10–15%；须 EVT 满载温升/保持验证（属 R3 范围，此处仅记录）。

### [NIT] R2-1-08 ECO-005 E5-10 依据列“PS1 … 列为残余风险 R-05”应为 **R-01**（ECO-005 §3 中 R-05 是 ISR 预算）。
### [NIT] R2-1-09 E5-04“稳压管偏置 ≥Izk”仅在 22–26.4 V 中的 24 V 以上成立：22 V 输入时 Iz=0.82–0.88 mA（<Izk typ 1 mA），Vsg 约 −11.4 V，仍远低于 ±20 V（安全）；文案建议注明“22 V 时 0.82 mA，Vz 取 11.4 V 下限”。
### [NIT] R2-1-10 U8 闲置比较器 2IN+ 与 2IN− 均接 GND（输出 U8-7 NC）：功能无影响，但 TI 推荐闲置信源接法为“IN+ 接 GND、IN− 接 VCC”以强制输出低、避免失调导致的自激/噪声耦合；可在下一版改为 2IN−→3V3（VICR 上限内）或 5V_SEC 分压。

### Round 1 MINOR/NIT 结转（未被 ECO-005 处置，均不阻断）
- R1-17：`12V_RAW` 仍仅 {PS1-6, L4-1}，PS1 输出脚无就近电容（C_A7 在 VIN_PROT 输入侧）——未改。
- R1-20：RP1 动触点开路仍无失效安全下拉——未改。
- R1-21：RQ9G 仍 10k、RQ9PD 100k → Q9 Vgs=3.0 V，2N7002 Vth max 2.5 V（余量 0.5 V）——未改。
- R1-24：J4-4 仍接 `5V_SEC`（UART 排针 5 V 可倒灌 U11）——未改。
- R1-25：J5 线序仍 1=3V3、2=GND、3=SCL、4=SDA（与常见 SSD1306 模块线序不同）——未改。
- R1-26：U2/U3 仍无各自主 VCC 就近 100 nF（`12V_PRI` 仅 U9 输出端 C_A2 10 µF + C_A3 100 nF 共享）——未改；PCB 阶段须补/确认。
- （R1-18 已在 `docs/14:217` 增补 TVS2–5 钳位损耗注；R1-19 由 L1 自绕 Isat≈3.0–3.1 A 在 BOM 侧解决；R1-23 大部已同步；R1-27 以 F1 改 250 V 慢断+BOM 处理，但“持续过压时 TVS1 可能先失效”仍是固有特性。）

---

## 5. 必查 4：残余风险清单与实物一致性

| 编号 | 清单内容 | 与实物核对 | 判定 |
|---|---|---|---|
| R-01 | PS1 B2412S 输入仅靠稳态保护 | PS1-1=`VIN_PROT`、PS1-2=PGND（:9710-9738,:9746-9759）；TVS1 钳位 45.4 V > 26.4 V | 一致 ✓（但 EDA C0 仍 35 V，见 R2-1-03） |
| R-02 | Rsh 2 脚无独立 Kelvin 网 | EDA Rsh 2 脚（`VOUT_F`↔`VOUT`）；docs/19 §4.1 强制规则存在（:168-175）；BOM Rsh=C5127854 2 端合金 | 一致 ✓ |
| R-03 | 12V/1.0 A 冷启不支持 | README:27、验收表:61 如实写明（9.577 V 仿真） | 一致 ✓ |
| R-04 | Buck 4 角 fc 455–460 Hz 豁免 | 验收表:28、docs/14:170 段、sim 报告 `pass_fc460` | 一致 ✓ |
| R-05 | ISR 25–55 µs 未实测 | 验收表:64、docs/14:170 | 一致 ✓（ECO-005 E5-10 文案误写“R-05”，见 NIT） |
| R-06 | HAL 未真实编译 | firmware/README、tools/test/hal_stub 存在；验收表:52 | 一致 ✓ |
| R-07 | 无 PCB/Gerber | `pcb/PCB1.epcb2`=312 B 空板；`.eprj3` `pcb_count:0, boards:[]` | 一致 ✓ |
| R-08 | 多模型/视频/实测未产生 | 验收表 + README 如实 | 一致 ✓ |
| （新，未登记） | 自绕 L2/L3 Isat 临界、占板面积 O-04、C_DC 体积、F2 2920 封装/热降额 | sourcing/ORDER 部分有（O-02/O-04/O-05/§B），**不在 ECO-005 §3 R 清单/验收表 R 列表** | 建议补 R-09…R-11（R2-1-05） |

---

## 6. Round 1 R1 的 BLOCKER / MAJOR 关闭判定（R1-01 … R1-15）

| R1 编号 | 级别 | ECO-005 处置 | v1.4 证据（自算/网表） | 状态 |
|---|---|---|---|---|
| R1-01 | BLOCKER | E5-01 | `SD_BUCK`={RSD3-2,U5-11}；RSD3-1=GND；RSD3=10k C17414；`3V3` 不再含 RSD3 | ✅ 关闭 |
| R1-02 | BLOCKER | E5-04 | `Q8_G` 含 D13-2(A)、RQ8GS-1(10k)、Q9-3；`RECT_P` 含 D13-1(C)、Q8-3、RQ8GS-2；Vsg=−12 V；Iz 0.82–1.23 mA（22–26.4 V）；P≤15 mW；关断 46 µs（22 V 略低于 Izk，安全） | ✅ 关闭 |
| R1-03 | BLOCKER | E5-07 | C8=C3040898 CL31A106KCHNNNE 10 µF/50 V 1206，`VIN_PROT`↔`PGND`；26.4 V=52.8% | ✅ 关闭 |
| R1-04 | BLOCKER | E5-03 | U8-8、C_DEC_U8-1 ∈5V_SEC；C_DEC_U8-2、U8-5/6 ∈GND；U8-7 NC；RP1-1、R_OCP-1 ∈3V3；VICR 3.5 V(25 ℃)/3.0 V(全温) vs 2.9 V | ✅ 关闭（全温余量 0.1 V，EVT 复测） |
| R1-05 | BLOCKER | E5-06 | C_BKIN=08055A101J4T2A C273672 100 pF C0G，`BKIN`↔`GND`；总时延 0.46–1.62 µs ≤3 µs；ΔI 0.05 A → Ipk 1.21 A<1.5 A；恢复 τ=1 µs | ✅ 关闭（EVT 实测） |
| R1-06 | BLOCKER | E5-08 | 网络 `VOUT_PRE→F2→VOUT_F→Rsh→VOUT` ✅，`VOUT_TERM` 删除；BOM v1.4=2920L200/60GR C49326266（60 V/2.0 A/4 A/2920；60 ℃ 1.32 A）✅；**但 EDA F2 仍 MF-R110 C208481（30 V/1.1 A/径向）、Value=60R150；sourcing 仍写 C50766775** | ⚠ 部分（网络+BOM ✅；EDA/sourcing ❌ → R2-1-03；新失效模式 → R2-1-02） |
| R1-07 | BLOCKER | E5-09 | `SW_A` 不含 T1；`T1_P`={C_DC1-2,C_DC2-2,R_DC-1,T1-1}；4.7 µF/63 V 薄膜×2（B32522C0475M189）；Xc 0.339 Ω，每只 0.74 A rms、≈5.5 mW、1.57 Vpp、偏置≈0 | ✅ 关闭（设计；EVT 核温升/偏磁电流；Irms 无手册单值） |
| R1-08 | BLOCKER | 不在 ECO-005 范围（R-07） | `PCB1.epcb2` 312 B 空板、`pcb_count:0` | ❌ 未关闭（PCB 阶段，R-07；打板阻塞项） |
| R1-09 | MAJOR | E5-02 | U4-1、C_A5-1 ∈3V3；C_A5-2、U4-4 ∈GND；U4-8 ∈5V_PRI；VIH 2.31 V < 2.9 V | ✅ 关闭 |
| R1-10 | MAJOR | E5-05 | RQ7G=10k C17414，D12 C→VIN_PROT、A→Q7_G、RQ7G→PGND；Iz 1.0–1.44 mA；P 12–17 mW；反接 Vgs=0 | ✅ 关闭 |
| R1-11 | MAJOR | E5-12 | J3 仅 3(GND)/4(3V3) 入网；J3-1/2 NC；单脚网 0；README:19、docs/15:22、docs/19:115 | ✅ 关闭 |
| R1-12 | MAJOR | E5-10 | TVS1 SMBJ28A：A→PGND、K→VIN_F ✅；BOM C0 50 V ✅（EDA 仍 35 V ❌）；R9 22 Ω+TVS6 落地；**TVS6=SMAJ33A Vbr 36.7–40.6 V > 35 V → VIN_U9 35–39 V，不满足** | ⚠ 部分（TVS1 ✅；TVS6 配合失败 → R2-1-01；C0 未进 EDA → R2-1-03） |
| R1-13 | MAJOR | **ECO-005 无对应条目、无豁免记录** | 只有固件 OVP 200 µs（docs/14:191、docs/15:122）；Q6 D-S 短路时 Vboost 65–72 V 经 L3 直通输出，固件“关 Buck”无效，仅 F2 可能动作（0.45 A 负载电流 <Ihold 时不动作） 属未处置的 Round 1 MAJOR | ❌ 未关闭（见 §6 补记） |
| R1-14 | MAJOR | 有据豁免 R-02（PCB 规则+EVT） | Rsh 2 脚；docs/19 §4.1 强制 Kelvin 规则（焊盘内缘、≤10 mm、等长≤1 mm、焊盘内不打孔）+ EVT 四线验收（<1 mΩ，±1.5%）；PCB 未做 | ⚠ 部分（按 R-02 豁免；待 PCB/EVT 关闭） |
| R1-15 | MAJOR | **ECO-005 未处置 EDA 侧** | EDA 仍含 T1/L2/L3 占位与 21 处 LCSC 不一致；`BOM_main_power.csv` 无占位标注；仅 Value 文本部分改写；BOM v1.4 + ORDER §F 正确 | ❌ 未关闭（→ R2-1-03） |

**计数**：✅ 9（R1-01/02/03/04/05/07/09/10/11）；⚠ 3（R1-06/12/14）；❌ 3（R1-08/13/15）。其中 R1-14 已按 R-02 有据豁免；R1-08 为已知 PCB 阶段项；**真正无处置的未关闭 MAJOR = R1-13 与 R1-15**。

### Round 1 未关闭项的补记
- **R1-13 硬件 Vout OVP 缺失（Round 1 MAJOR，ECO-005 未处置）**：建议二选一并留痕——(a) ECO-006 用 U8 闲置半做硬件 OVP（2IN+=`VOUT_DIV`（经 RS1 前或独立 100 k/5.1 k 分压），2IN−=固定 2.81 V（58 V），2OUT 与 1OUT 线与到 `BKIN`；需复核 2IN− 共模 2.81 V<3.5 V，并在 docs/15 区分 OVP/OCP 故障码）；或 (b) 负责人书面豁免：接受“固件 200 µs OVP + F2 兜底”，并写入验收表残余风险（同时承认 Q6 短路且负载电流 <Ihold 时输出将维持 ≈Vboost）。不能既无实现又无豁免。
- **R1-15 EDA/BOM_main_power 占位料**：见 R2-1-03。

---

## 7. 必查 3 其余条目结论（逐条）

| 检查项 | 结论 |
|---|---|
| C_DC 偏置/伏秒/R_DC 时间常数 | ✅ 对称 50% 占空比下无直流激励；C_DC 仅承受失衡伏秒（自平衡）；R_DC 定义直流电位；τ=0.94 s；启动无涌流（见 §2 E5-09） |
| C_DC 单点失效（短路） | 薄膜电容自愈失效以开路为主；单只短路仍有另一只 4.7 µF 保持隔直；两只同时短路概率极低但会恢复偏磁风险（允许失配仅 43–53 ns）→ 记残余（R-11）/EVT 关注；无须改设计 |
| TVS1 SMBJ28A 与后级配合 | C0（BOM 50 V）余量 9.2% ✅；U9 路径 ❌（R2-1-01）；PS1 ❌→R-01；F1 与 TVS1 持续过压：慢断 2 A 下 TVS1 可能先短路失效再由 F1 断开（牺牲型，R1-27 固有特性，记录即可） |
| R9 上电与 78M12 启动 | ✅ C_A1 100 nF 经 22 Ω 充电 τ≈2.2 µs，涌流 ≤26.4/22=1.2 A 峰值（µs 级）；R9 连续 9.7 mW；VIN_U9(min)≈21.45 V；U9 耗散 ≈0.29–0.32 W（EVT 测温） |
| F2 前移对输出短路保护 | ✅ F2 脱扣后 Rsh 无电流 → I_SENSE=0 → 不触发 OCP（符合预期）；F2+Rsh 压降都在电压反馈环内被补偿 ✅；**但新失效模式见 R2-1-02** |
| F1 I²t 与预充浪涌 | ✅ 预充 690 µF/15 Ω：τ=10.35 ms、E=0.204 J、恒定 R 下 I²t≈0.014 A²s（NTC 热塌到 2 Ω 的最坏估算 ≈0.10 A²s）≪ F1 I²t 14.45 A²s（1000×）；C0 220 µF 热插拔 I²t ≈0.13 A²s 亦安全；2 A 慢断不会被预充熔断 |
| PTC 60 V/2.0 A 在 55 V/0.45 A | ✅ 压降 9–54 mV、功耗 4–24 mW；Vmax 余量 8.3%；60 ℃ 保持 1.32 A（O-02 需 EVT 实测环温） |
| Rsh 2 脚 Kelvin 规则写入 docs/19 | ✅ docs/19 §4.1（:168-175）+ R-02 + EVT 四线（<1 mΩ、0–1.2 A ±1.5%） |
| F2 2920 封装与 BOM | BOM v1.4/ORDER §B 已列 2920 贴片；**EDA 仍径向 MF-R110**（R2-1-03） |
| J3 NC 与 README 一致 | ✅ README:19“J3-1/J3-2 置 NC（0 单脚网，SWD 用核心板自带 4P 排针）”；docs/15:22、docs/19:115 一致 |
| C_DEC_U8 与其它去耦 | ✅ C_DEC_U8 在 5V_SEC↔GND；C_A5 在 3V3↔GND；C_A1 在 VIN_U9↔PGND；C_DEC_U5/U6 在 12V_SEC；C_DEC_U7 在 5V_SEC；C_D1/C_D2/C_D3 在 3V3；**U2/U3 仍无本地 100 nF**（R1-26 结转，MINOR） |
| Q7 反接 Vgs=0（D12 方向） | ✅ D12 C→VIN_PROT、A→Q7_G；RQ7G→PGND；反接时体二极管反偏、Vgs≈0、D12 不导通 |
| “12V/1.0 A 冷启不支持” | ✅ README:27、验收表:61 如实；无夸大 |
| 关键网络/文档一致性 | README:19、docs/14、docs/15、docs/19、docs/20 与网表一致（除 R2-1-04/07 小项）；`verify_main.json` 73 网与我独立解析 0 差异、61/61 关键网通过 |

---

## 8. 评审结论与放行条件

### 结论：**NOT READY（对 Round 3 终审门）**

理由：
1. **无首板必败级 BLOCKER 残留**：R1-01/02/03/04/05/07/09/10/11 共 9 项已由 v1.4 网表独立证实关闭（R1-06/12 的网络部分也已落地），新增 6 器件/3 网/NC 29/隔离边界全部正确。
2. **但 3 项 MAJOR 未闭环（需 ECO-006 或书面豁免后才可进 Round 3 签字）**：
   - R2-1-01（TVS6 钳位失效，E5-10 的“U9 ≤35 V”不成立）；
   - R2-1-02（F2 在环内，脱扣→占空比 0.95→VOUT_PRE≈62–65 V，复位过压台阶；需固件失反馈判据/热设计/EVT）；
   - R2-1-03（EDA 工程+BOM_main_power 与 BOM v1.4 21 处 LCSC 不一致，C0 35 V/F2 30 V/F1 125 V 仅改文本；R1-15 未闭环）。
3. **1 项 Round 1 MAJOR 完全未处置**：R1-13 硬件 Vout OVP（无实现、无豁免记录）。
4. R1-14（Rsh Kelvin）按 R-02 有据豁免，待 PCB+EVT；R1-08 为 R-07 已知阶段项。
5. 另：R1-06 的料号三处不一致（EDA 60R150 / sourcing C50766775 / BOM C49326266）须统一为 C49326266。

### 进入打板前仍缺的事项
- **先（ECO-006/负责人）**：① 重选 TVS6（≤35 V 钳位）并改 BOM/EDA/docs + EVT 验证方案；② F2 失反馈处理（固件 RUN 态 Vout 丢失判据或占空比上限 + F2 环温 ≤55 ℃ 约束 + 热脱扣 EVT）；③ EDA 换料或“EDA→BOM v1.4 映射 + BOM_main_power 标注不可下单 + R 清单登记”，统一 F2/C_DC 编码与 sourcing 文档；④ R1-13 硬件 OVP 二选一（实现或豁免）；⑤ 文档小项（自举 25 V→50 V、开关损耗口径、E5-10 R-05→R-01 等）。
- **PCB 阶段（R-07）**：4 层 120×90 mm 布局布线（按 `docs/19`：隔离带/开槽、Kelvin、F2/Rsh/C_DC/T1_P/VIN_U9 摆放）；把占位封装替换为实封装（F1 5×20 座、F2 2920、C0 Ø10、C1 Ø10×13、C2/C3 D16×20、L4 5×5、L1 T106-26、L2/L3 T157-26、T1 EE30 卧式、TVS1 极性焊盘核对、Q7/Q8 C400894、J1/J2 C430457）；自绕磁件到货测 AL/L/DCR/偏置 Isat，并复核占板面积（O-04）；DRC 0 error / 0 unrouted；DFM/Gerber；复评签字。
- **实板/EVT（R-05/R-06）**：ARM 工具链 + 真实 STM32CubeF1 HAL 编译（R-06）；上电分级调试；EVT 必测：C_BKIN 封波时延与误触发、Q8/Q7 Vsg、F2 热脱扣/复位波形、VIN_PROT→VIN_U9 过压（≤35 V）、C_DC 温升/偏磁、Rsh 四线、ISR ≤35 µs、ADC 相位校准、L1–L3/T1 LCR 与偏置、55 V/0.45 A 与低压 1 A 精度。

---

## 9. 证据文件索引（本评审产物）

- 脚本/输出：`.workbuddy/overnight/tmp_RR1/`（`parse_rr1.py`、`analyze_rr1.py`、`extra_rr1.py`、`rr1_parsed.json`、`rr1_comps.txt`、`rr1_nets.txt`、`rr1_analysis_out.txt`、`rr1_extra_out.txt`、`old_v13.net`）
- 摘要：`.workbuddy/overnight/reviewer-R2-1.md`

（本评审未修改任何项目代码/文档，未执行 git commit；仅写上述评审文件与临时脚本/输出。）
