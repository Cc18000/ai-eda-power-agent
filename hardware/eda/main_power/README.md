# 主电源原理图 · 24V 隔离宽输出数控电源（v1.2 / BOM v1.2，嘉立创 EDA CLI 实测）

> 子 Agent B 产物：用**真实嘉立创 EDA 专业版 CLI**（`D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，JLCEDA Pro 4.1.128，`HALF_OFFLINE`）生成、导出并校验。所有器件均来自客户端**系统库**（`lib_Device.getByLcscIds` 解析，无手写符号），所有导线/网络标签/器件均为真实 Source 记录；未手改 `.eprj3`。

## 1. 实测环境与工程

- 日期：2026-12-18（v1）；2026-12-19 **v2 栅格对齐重生成**（同工程/同网表）；客户端：JLCEDA Pro 4.1.128，`HALF_OFFLINE`，`open --path <...>.eprj3 --headless true`。
- 生成工作区工程：`D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated/`（由 `dmt_Project.createProject` 创建），随后**整体复制**到本目录：`MainPower_24V_Isolated/`（含 `.eprj3`、`sch/`、`pcb/`、`panel/`，约 3.4 MB）。
- 工程结构：1 个原理图 `Schematic_main_power`，**4 张图页**（同原理图多 page，同名网络标签跨页互连——已用 CLI 实测验证：`probe/probe_xpage.js`，`XPAGE_TEST` 跨 P1/P2 合并为同一网络）。
- 仓库内 `.eprj3` 重新打开验证（`reopen_report.json`，**新 session** 打开 `hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3`）：`pageOpen: true`，4 页名称正确，网表 **73 网 / 131 器件**，DRC **6 warn（0 error）** 与生成时一致 → 可重新打开并复现。
- `lceda-pro format validate` 检查 `01_Input_Inv_T1.esch2`：`ok: true`（1 warning `COMPANION_MISSING` 缺省 CANVAS + 1 info，为编辑器自身落盘格式）。

## 2. 图页 / 模块清单

| 图页 | 器件数 | 内容 |
| --- | --- | --- |
| `01_Input_Inv_T1` | 35 | J1 输入 → F1 2A → TVS1 SMBJ30A → Q7 P-MOS 防反接（100k 下拉 + D12 BZT52C12 栅源钳位）→ C0/C0B；全桥 Q1–Q4（IRF540N）+ RG1–RG4 10Ω + RGS1–RGS4 10k + TVS2–TVS5 SMAJ33A；U2/U3 IR2104（10k IN 下拉 RIN1/2、10k SD 上拉 RSD1/2、D7/D8 1N4148 + C4/C5 1µF 自举）；T1 原边（20:20，副边标签 `SEC_A/SEC_B`） |
| `02_Rect_Boost_Buck_Out` | 42 | T1 副边 → D1–D4 SS36 全桥 → NTC1 15Ω → L1 220µH → C1 470µF 得 `VBUS`；预充旁路 Q8 P-MOS（100k 栅源上拉 RQ8GS）+ Q9 2N7002（RQ9G 10k 串栅、RQ9PD 100k 下拉），PB14 控制；Boost：L2 1mH、Q5 IRF540N、D5 SS310、C2 220µF/100V + C2B 10µF/100V、R4 22k/1W、U6 TC4427（10k 输入下拉 RBP1、OUTA→RG5→G5）；Buck：Q6 IRF540N、D6 SS310、L3 2.2mH、U5 IR2110（VDD=3V3、VCC=12V_SEC、LIN=GND、SD 10k 上拉 RSD3、D9+C6 自举、10k HIN 下拉 RIN3）→ C3/C3B/C3C/C3D → Rsh 0.05Ω → F2 PTC → J2；R5 10k/1W 泄放；去耦 C_DEC_U5/U6 |
| `03_Aux_Isolated_Power` | 19 | VIN_PROT → U9 78M12 → `12V_PRI`（C_A1/C_A2）→ U10 78M05 → `5V_PRI`（C_A3/C_A4）；VIN_PROT → PS1 B2412S-2WR3（C8/C_A7 输入）→ `12V_RAW` → L4 10µH → `12V_SEC`（C7/C_A8/C_A10）→ U11 78M05 → `5V_SEC`（C_A11/C_A12）；U4 ADuM1200：VDD1=5V_SEC、VDD2=5V_PRI，VIA/VIB=PA8/PA9（`PWM_A_MCU/PWM_B_MCU`）→ VOA/VOB=`PWM_A/PWM_B` 送 U2/U3 IN；C_A5/C_A6 |
| `04_Sense_Protect_MCU` | 35 | Vout 分压 R1 100k/R6 5.1k + RS1 100Ω + C31 10nF → `VOUT_ADC`(PA0)；Vbus R2/R7 + RS2/C32 → `VBUS_ADC`(PA4)；Vboost R3/R8 4.7k + RS3/C33 → `VBOOST_ADC`(PA5)；U7 INA240A2（IN+=VOUT_F、IN-=VOUT、VS=5V_SEC、REF1=REF2=GND）→ I_SENSE → RS4 100Ω + C34 1nF → `IOUT_ADC`(PA1)；U8 LM393（1IN+=IOUT_ADC、1IN−=RP1 分压 2.9V 阈值、开漏 1OUT + R_OCP 10k 上拉 → `BKIN`=PB12/PB13、C_BKIN 100nF；2 路未用接 GND/3V3）；D10 电源灯（3V3→1k）、D11 运行灯（PC13→1k）；U1 STM32F103C8T6 核心板（C22396880，40P 符号）；J3 SWD、J4 USART2、J5 OLED、K1 SET（PB0）、K2 RESET（NRST）；C_OCP、去耦 C_D1/C_D2/C_D3/C_DEC_U7/C_DEC_U8 |

**默认上电安全态**（由网络保证）：IR2104 IN（RIN1/2 10k 下拉）→ 低 → LO 高（下管导通续流）；IR2110 HIN（RIN3 10k 下拉）→ HO 低 → Q6 关断；TC4427 INA（RBP1 10k 下拉）→ Q5 关断；Q8 栅源 100k 上拉 → 旁路断开（预充经 NTC1）；SD#/SD 均经 10k 上拉使能。

### 关键网络表（73 网完整清单见 `verify_main.json` 的 `nets` 字段）

`VIN`(J1-1,F1-1) → `VIN_F`(F1-2,TVS1-1,Q7-2) → `VIN_PROT`(Q7-3,D12-1,Q1-2,Q3-2,TVS2-1,TVS4-1,C0-1,C0B-1,C8-1,C_A1-1,C_A7-1,U9-1,PS1-1)；`SW_A`(Q1-3,Q2-2,TVS2-2,TVS3-1,U2-6,C4-2,RGS1-2,T1-1)、`SW_B`(Q3-3,Q4-2,TVS4-2,TVS5-1,U3-6,C5-2,RGS3-2,T1-3)；`SEC_A/B`(T1-4/6,D1/3,D2/4) → `RECT_P` → `V_NTC` → `VBUS`(L1-2,C1-1,L2-1,R2-1) → `SW_BOOST`(L2-2,Q5-2,D5-2) → `VBOOST`(D5-1,C2-1,C2B-1,R4-1,Q6-2,R3-1) → `SW_BUCK`(Q6-3,D6-1,L3-1,U5-5,C6-2,RGS6-2) → `VOUT_F` → `Rsh` → `VOUT` → `F2` → `VOUT_TERM`(J2-1)。跨隔离带仅 T1、PS1、U4 三个器件；`PGND`(26 脚) 与 `GND`(65 脚) 完全分开。

## 3. 器件库解析与替代说明

全部 131 个器件由 `lib_Device.getByLcscIds` 命中系统库（BOM v1.2 的 12 个 IC/模块 LCSC 编号全部命中：C2960/C2967/C15219/C5804606/C2060768/C67470/C2566/C52191496/C142454/C970829/C49678/C22396880）。BOM 中"按型号检索"的项按型号/规格检索得到真实库器件；**主要替代/占位**（完整逐器件对照见 `bom_crosscheck.csv`，`Status=substitute` 63 项中大部分是 BOM 未给 LCSC 的规格件）：

| 位号 | 采用库器件（LCSC） | 与 BOM v1.2 关系 / 说明 |
| --- | --- | --- |
| T1 | `EE19-600:600-3+3`（C9900292356，6P 1:1 脉冲变压器符号） | **占位符号**：EE30/PC40 20:20 自绕件无系统库型号；本符号仅用 1/3（原边）与 4/6（副边），2/5 脚悬空（计入 27 个 NC 脚）。投板前须用实测/自绕件替换符号与封装 |
| L2 / L3 | `AIAP-03-102K` C186779（1mH THT）/ `LGA0410-222KP52E` C723860（2.2mH THT） | 仅 2 脚电感符号占位；BOM 要求 Isat≥2.5A/≥1.5A、DCR≤0.3/0.35Ω（优先 T130-26 自绕），**规格须下单前核对/自绕** |
| L1 / L4 | `CDRR157NP-221MC` C17442802（220µH SMD）/ `CKST0502-10uH/M` C9900015114（10µH 3A） | 需核对 L1 DCR≤0.15Ω、Isat≥2A（ECO-001 E6） |
| Rsh | `0.05R` 2512（C9900015239） | 需核对合金/1%/1W/低温漂（BOM 要求温漂≤50ppm，不可用厚膜） |
| C2B/C3B/C3C | `10uF100V5x11KM` C55565695（直插 10µF/100V） | 替代 1210 MLCC 10µF/100V（封装尺寸需在 PCB 阶段换回贴片或保留直插） |
| C2/C3、C0、C1 | C9900190518 220µF/100V、C2992607 220µF/35V、C48970703 470µF/35V | 系统库电解电容，需核对低 ESR/纹波电流/尺寸 |
| F1 | `0251002.MXL` C3165649（Littelfuse 251 系列 2A 250V 慢断轴向） | 替代 5×20 玻璃管+座；无保险丝座符号 |
| F2 | `MF-R110` C208481（60V/1.1A 径向自恢复 PTC） | 替代 1A/60V 级 PTC（保持 1.1A，需复核） |
| NTC1 | `MF72 15D-15` C54560843（15Ω） | BOM 例举 15D-9；15D-15 直径更大、冷阻相同 |
| Q7/Q8 | `AOD4185_C2984007` C2984007（−40V P-MOS TO-252） | 满足 BOM 型号族 |
| Q9 | `2N7002` C727149（SOT-23） | 符合 |
| U9 / U10 / U11 | `78M12` C347282 / `78M05` C2992579 ×2（TO-252） | 符合（BOM 原为"按型号检索"） |
| D10 / D11 | `KO-0805` C9900066565（红）/ 绿色 0805 LED C9900017027 | 系统库贴片 LED |
| D7–D9 | `1N4148_C7437620` C7437620（DO-35） | 符合 |
| R4 / R5 | `CRH2512F22K0E04Z` C175352 / `CRH2512F10K0E04Z` C175347（2512 1W） | 符合 22k/1W、10k/1W（ECO-001 E5） |
| R1–R3/R6–R8/RS1–4 | 0805 1% 系列（C149504/C27834/C17414/C17673/C17408） | 100k/5.1k/10k/4.7k/100Ω，符合 |
| C31–C33 / C34 | `CC0805KRX7R9BB103` C83170（10nF）/ `CC0805KRX7R9BB102` C94121（1nF） | 符合 ECO-001 E7 |
| J1/J2、J3–J5、K1/K2、RP1 | `KF2EDGK-5.08-2P` C9900089420、`PZ254V-11-04P` C2691448、6×6 贴片轻触 C9900014294、`3296W-103` C48641779 | 符合 BOM 备选描述 |
| U1 | `LCKFB-DKX-STM32F103C8T6` C22396880（立创·地阔星核心板，40P） | 符号引脚名为 PA0…PB15/PC13/+5V/+3.3V/GND/RESET，与固件引脚表一致 |

**未在 BOM v1.2 单列但已在图中落位的器件（47 个 `not_in_bom`）**：去耦/滤波（C_A1…C_A12、C_D1–D3、C_DEC_U5/U6/U7/U8、C_OCP、C_BKIN，对应 BOM KIT-C1/C2 通用阻容）、栅极/下拉电阻（RG1–RG6、RGS1–RGS6、RIN1–3、RBP1、RSD1–3、RQ7G、RQ8GS、RQ9G、RQ9PD、R_OCP、RL10/11，对应 KIT-G1/G2/G3/G8）、D12（BZT52C12，Q7 栅源 12V 钳位，BOM Notes 提及但未列入行）、TVS2–TVS5（BOM 行"TVS2-TV5"已包含，脚本展开后归类 substitute）。

**与 BOM 备注的差异（已按电路正确性处理）**：BOM 中 Q9 行写"100k 上拉到 12V"，但 Q8 为高边 P-MOS（S 接 `RECT_P`），栅极上拉必须接**源极 `RECT_P`**（RQ8GS 100k：Q8_G↔RECT_P）才能默认关断；若拉到 12V 会使 Vsg≈−9.6V 而常通，预充失效。请评审确认。

## 4. 导出与校验结果（全部为真实客户端导出）

| 项 | 结果 |
| --- | --- |
| Protel2 网表 | `Netlist_main_power.net`（151,532 B）—— **131 器件 / 73 网络 / 346 个引脚连接**；与 v1 网表**逐字节相同**（`cmp` 无差异，`compare_netlists.py` 语义等价） |
| 连通性校验 `verify_main.py` | `verify_main.json`：**pass: true**；59 个手写关键网（输入/全桥/自举/栅极/隔离地/整流/预充旁路/Boost/Buck/采样/OCP/辅助电源轨/隔离 PWM）**59/59 精确匹配**；与生成器意图（`gen_report.json`）73 网 **0 差异**；其余 14 网也被网表完整解析并逐脚比对通过（3 个分压中点 `VOUT_DIV/VBUS_DIV/VBOOST_DIV`、`LED10_A/LED11_A`、`PC13`、`KEY_SET`、`NRST`、`USART2_TX/RX`、`OLED_SCL/SDA`、单脚网 `SWDIO/SWCLK`） |
| 原理图 DRC `sch_Drc.check(false,false,true)` | **0 error / 6 warning**（`drc_summary.json`，v1 为 438 warn）：`NETOBJECTONGRID` **0**（v1 432）；`ATTRMATCHCODE` 3 组共 83 个器件（30+30+23，系统库 Value 属性与目录属性不一致提示，与案例 1 同类，不影响网表）；`SHOWDANDLING` 2（`$4N70`/`$4N71`，第 4 页系统库符号图形内部图元名，与 v1 完全相同）；`CHECKFLOATPIN` 1 组 27 脚（**有意悬空**的 NC 脚：T1-2/5、U5 LO/NC×3、U6 NC/OUTB、U7 NC、U8 2OUT、U1 未用 IO 16 脚，清单见 `gen_report.json` `ncPins`） |
| SVG | `Schematic_main_power_svg.zip`（`getSvgFile` 对多页原理图返回 zip 包，内含 4 页 SVG）→ `verify_main.py` 解包为 `Schematic_main_power_<页名>.svg`（按新栅格坐标重新渲染） |
| BOM | 客户端 `getBomFile` 仍抛 `TypeError: Cannot read properties of undefined (reading 'uuid')`（headless 已知问题，`export_report.json` 记录）；`BOM_main_power.csv` 由**真实网表**解析生成：56 行（按型号+值+封装+LCSC+MPN 归并），全部 131 器件均有真实 LCSC/MPN/封装（与 v1 相同） |
| BOM 对照 BOM v1.2 | `bom_crosscheck.csv`：`exact_lcsc` 21、`substitute` 63（BOM 未给 LCSC 的规格件/替代件）、`not_in_bom` 47（通用 KIT 阻容与去耦，按位号展开后 BOM 行未逐个列出） |

### 栅格对齐（v2）与 v1 对比

- 根因：v1 放置坐标为 `x=100+142*col, y=95+96*row`，两者均非 10 单位栅格整数倍，导致所有器件锚点/引出线/网络标签落在栅格外，产生 432 条 `NETOBJECTONGRID`。
- 修复：`gen_main_power.js` 改为两阶段——先按名义栅格 `x=100+140*col, y=100+100*row` 放置并读取真实引脚几何，计算引脚余数后对可由 0/5 单位平移对齐的器件调用 `sch_SourcePrimitiveComponent.update` 微调，再按最终几何重新取引脚坐标画 20 单位引出线与网络标签。共 130 件完全对齐；10 件（J1/J2/J3/J4/J5、U1/U6/U7/U8、C3D，其库符号引脚为 5 单位偏移）各平移 5 单位；Q9（2N7002，G 脚相对锚点 −25 与其他脚余数混合）标记为 `grid.partialParts`（1 脚 `1:G` 余数 5），DRC 实际未再报告该件 `NETOBJECTONGRID`。
- 前后对比：

| 指标 | v1 | v2（栅格对齐） |
| --- | --- | --- |
| DRC error | 0 | 0 |
| DRC warn 总数 | 438 | **6** |
| NETOBJECTONGRID | 432 | **0** |
| ATTRMATCHCODE（组/器件数） | 3 / 83 | 3 / 83 |
| SHOWDANDLING | 2 | 2 |
| CHECKFLOATPIN（组/脚数） | 1 / 27 | 1 / 27 |
| 器件 / 网络 / 连接脚 | 131 / 73 / 346 | 131 / 73 / 346 |
| Protel2 网表 | 151,532 B | 151,532 B，**与 v1 逐字节相同** |

剩余告警说明：`ATTRMATCHCODE` 来自系统库器件 Value/目录属性差异（库件自带，不改变连接）；`SHOWDANDLING` 为第 4 页系统库符号内部图元（两版完全相同）；`CHECKFLOATPIN` 为设计上有意悬空的 27 个 NC 脚（T1 占位符号 2/5、U5/U6/U7/U8 未用脚、U1 未用 IO），不画线不贴标签，属预期。无 `NETOBJECTONGRID` 剩余。

## 5. 复现命令

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
# 0) 创建工程（在任一已打开会话中；工程落到 D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated）
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开新建工程（返回 sessionId）
"$CLI" open --path "D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成原理图（清空旧图 → 1 原理图 4 页 → 131 器件 → 346 导线 + 346 标签）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出网表 / SVG(zip) / DRC / 尝试 BOM
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 同步工程进仓库（覆盖已有目录内容，保持目录结构不嵌套）
cp -r "D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated/." hardware/eda/main_power/MainPower_24V_Isolated/
# 5) 校验 + 生成 BOM/对照/DRC 摘要 + 解包 SVG
python tools/eda/main_power/verify_main.py
# 5b) 网表等价性对比（v1 基线已存 logs/v1_baseline；git HEAD 也可取）
python tools/eda/main_power/compare_netlists.py tools/eda/main_power/logs/v1_baseline/Netlist_main_power.net hardware/eda/main_power/Netlist_main_power.net
# 6)（可选）仓库内工程重新打开验证（新 session，脚本内含等待工程 ready）
"$CLI" open --path "D:/work/AI_EDA/hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <newSid> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

脚本说明见 `tools/eda/main_power/README.md`。

## 6. 文件清单

- `MainPower_24V_Isolated/`：可被嘉立创 EDA 专业版打开的文件夹工程（`.eprj3` + `sch/Schematic_main_power/*.esch2` ×4 + `pcb/` + `panel/`）
- `Netlist_main_power.net`、`Schematic_main_power_svg.zip`、`Schematic_main_power_<页>.svg` ×4、`drc_summary.json`
- `BOM_main_power.csv`、`bom_crosscheck.csv`、`verify_main.json`、`reopen_report.json`
- 生成/导出/校验脚本与原始报告：`tools/eda/main_power/`（`gen_main_power.js`、`gen_report.json`、`export_main_power.js`、`export_report.json`、`verify_main.py`、`compare_netlists.py`、`reopen_check.js`、`reopen_report.json`、`probe/`、`logs/`）

## 7. 已知问题与下一步

1. **DRC 仅剩 6 条 warning、0 error**：v2 已把 `NETOBJECTONGRID` 从 432 清零；剩余 `ATTRMATCHCODE`（3 组 83 器件，系统库 Value/目录属性差异，与案例 1 一致）、`SHOWDANDLING`（2，系统库符号内部图元）、`CHECKFLOATPIN`（1 组 27 个有意 NC 脚），均不影响网表连接，详见 §4。
2. **占位/替代件需在 PCB/下单前落实**：T1（EE30 20:20 自绕，现为 EE19 600:600 符号）、L2/L3（Isat/DCR 未达 BOM 要求，需自绕或换料）、Rsh（需合金 1%/50ppm）、C2B/C3B/C3C（现为直插 10µF/100V）、F1（无保险丝座）、NTC1（15D-15 vs 15D-9）。
3. **无 PCB**：`pcb/PCB1.epcb2` 为工程默认空板，未做布局布线/封装映射；所有器件封装来自系统库默认。
4. **细节网络简化**：Q9 栅极 100k 下拉（RQ9PD）与 BOM "10k 串栅 + 100k 下拉"一致；U8 第 2 路比较器未用（2IN+=GND、2IN−=3V3、2OUT 悬空）；Q7 栅极钳位二极管 D12 为新增件；SWDIO/SWCLK 在核心板 40P 符号中无对应脚，J3-1/2 为单脚网（`verify_main.json` 可见），PCB 上需直接连核心板 SWD 4P 焊盘。
5. **测试点 TP1–TP20、RC 吸收位（KIT-G4/G5/G6）未落位**：BOM 为"可选/预留"，本版原理图未放置，建议 PCB 阶段预留焊盘。
6. BOM 备注 Q9 "100k 上拉到 12V" 与 P-MOS 高边旁路实际接法（上拉到源极 `RECT_P`）冲突，已在 §3 说明，待负责人/评审确认后回写 BOM 备注。
7. 生成过程在客户端工作区遗留一个早期命名的空工程目录 `MainPower 24V Isolated CNC Supply (v1.2)`（首次 `createProject` 用长友好名创建，未用于导出）；未删除，可手工清理。
