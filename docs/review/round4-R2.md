# Round 4 终审 · R4-2（一致性 / 固件 / 仿真 / 证据签核）

| 项 | 内容 |
|---|---|
| 角色 | Round 4 独立终审员 R4-2（一致性 / 固件 / 仿真 / 证据签核） |
| 被审基线 | **HEAD `1bef751`**（v1.6，ECO-007 生效；工作区在评审开始前 `git status --short` 为空） |
| 日期 | 2026-12-19 |
| 方法 | 只读审查 + 独立复跑 `run_all.sh` + 自建脚本核对 JSON/CSV/网表/源码/文档；**未改任何代码/文档/工程文件**；仅写本文件、`.workbuddy/overnight/reviewer-R4-2.md`、`.workbuddy/overnight/tmp_R4_2/` 临时脚本与输出，并更新 `.workbuddy/overnight/heartbeat.txt`；未 commit、未提问 |
| 工具 | Python `D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe`；gcc `D:/tool/soft/mingw64/mingw64/bin/gcc.exe`；Git Bash |
| 参照 | `docs/ECO/ECO-007.md`（含 §1.1/§1.2）、`docs/review/round3-R2.md`、`docs/review/round3-R1.md`、`docs/review/round3-R3.md`、`docs/20-v1.4评审关闭与下单前状态.md`、`docs/验收表.md`、`README.md`、`firmware/README.md`、`tools/skill/power-design-skill/SKILL.md`、`cases/README.md`、`docs/14/15/19`、`hardware/eda/main_power/*`、`hardware/bom/BOM_v1.6.*`、`ORDER_CHECKLIST_v1.6.md`、`bom_v1.6_check.json`、`LCSC_MAP_v1.6.json`、`tools/sim/out/eco007_results.json` |

> 证据目录：`.workbuddy/overnight/tmp_R4_2/`（`run_all.log`、`run_summary.txt`、`hash_before.txt`/`hash_after.txt`、`scan2.py/.txt`、`scan3.py/.txt`、`dump1.py/.txt`、`dump2.py/.txt`、`dump3.py/.txt`；摘要 `.workbuddy/overnight/reviewer-R4-2.md`）。

---

## 0. 执行命令与实测结果

| # | 命令/操作 | 实测结果 | 备注 |
|---|---|---|---|
| 1 | `(time bash tools/test/run_all.sh) > tmp_R4_2/run_all.log` | **exit 0，`RESULT: ALL_PASS`，`real 1m10.459s`**；有效输出 598 行（+time/EXIT 共 603 行） | 见 `run_all.log`/`run_summary.txt` |
| 2 | `diff tools/test/last_run.log tmp_R4_2/run_all.log` | 仅 1 行差异：`Ran 8 tests in 0.015s` vs `0.013s`（unittest 计时）+ 末尾 time/EXIT；**其余 597 行逐字一致**（含全部数值/计数/`ALL_PASS`） | `last_run.log`（598 行，已入库）与本次实测实质一致、未过期 |
| 3 | 运行前后 `git status --short` | 运行前空；运行后仅 `?? docs/review/round4-R3.md`（并行评审员 R4-3 写入，非本评审产物）；`git diff --stat` 空 | `run_all.sh` 不改脏任何跟踪文件 |
| 4 | `git status --ignored --short` | `!! .workbuddy/`、`!! build/`、`!! tools/sim/out/_prelim_design.json`、`!! cases/ut_{bad_iout,bad_vmin,bad_vout,iout_05,multi,vout_36}/`（6 个） | `ut_*` 被忽略、不污染状态 |
| 5 | `sha256sum`（前后） | `tools/test/last_run.log` `5baa04c9…`、`firmware/app/app_ctrl_params.h` `8f82c109…`、`hardware/eda/main_power/verify_main.json` `7cdb0be6…` **前后一致**；`drc_summary/lcsc_sync_report/bom_v1.6_check/eco007_results/eco007_report` 均在 `git diff` 中无变化（跟踪文件） | 生成物确定、不漂移 |
| 6 | `git ls-files tools/test`；`find … -name "*.zip"` | `last_run.log` 已跟踪（含 `hal_stub/*`、`run_all.sh`、`syntax_check.sh`、3 个测试）；仓库 **0 个 zip** | R2R-01/R3R-06 保持关闭 |
| 7 | 独立 CSV/JSON/网表/源码计数（`dump1-3.py`、`scan2/3.py`） | 见 §1–§3；`BOM_v1.6.csv` 独立解析 **81 行 / Qty 合计 213 / LCSC 真实 68 行 / 其他 13 行 / C99=0 / DNP 4 行 30 位** | 与宣称一致 |

---

## 1. 全量回归逐项核对（实测 `run_all.log` vs 宣称）

| 段 | 本次实测 | 宣称（README / 验收表 / docs/20 / ECO-007） | 判定 |
|---|---|---|---|
| 计算内核 | `Ran 7 tests … OK`；损耗 6.66 W/η 0.790、D_eff 0.948、OCP 1.16 A、Iin 1.32/1.44 A | calc 7/7 | ✓ |
| 规则 | `rule_check: 23/23 PASS` | 23/23 | ✓ |
| Skill 单测 | `Ran 8 tests … OK` | Skill 8/8 | ✓ |
| BOM v1.2 | `rows=76 pass=True locked=65 warnings=3` | 历史不变 | ✓ |
| BOM v1.3 | `rows=63 qty=155 pass=True eda=131/131 … checks=20/20` | 历史不变 | ✓ |
| BOM v1.4 | `rows=78 qty=211 pass=True eda=137/137 … checks=35/35 budget=242.18-414.64` | 历史不变 | ✓ |
| BOM v1.5 | `rows=79 qty=211 eda=137/137 lcsc_rows=66 ext_rows=13 c99=0 dnp_rows=4 dnp_pos=30 checks=34/34 budget=257.61-441.23 warnings=23` | 历史不变 | ✓ |
| **BOM v1.6** | `rows=81 qty=213 pass=True eda=139/139 lcsc_rows=68 ext_rows=13 c99=0 dnp_rows=4 dnp_pos=30 checks=43/43 budget=259.59-446.35 cap=500 within=True map_ok=True warnings=22` | 81 行/213 件/139-139/68+13/43 项/¥259.59–446.35 | ✓ |
| 参数头 | `gen_fw_params.py` 重生成，`app_ctrl_params.h` hash 不变；`#define` **77**（含 include guard 1；其中 4 个 ECO-007 新宏） | 77 宏 | ✓ |
| core | `== 25 checks, 0 failed ==` | 25 | ✓ |
| app_logic | `== 318 checks, 0 failed ==`（`-Wall -Wextra -Werror`） | 318 | ✓ |
| bsp_logic | `== 88 checks, 0 failed ==` | 88 | ✓ |
| 合计 | **431** | 431 | ✓ |
| 语法检查 | `syntax_check: PASS (非真实 HAL，仅语法检查)` | PASS（非真实 HAL） | ✓ |
| `sim_loops` | `Bode pass 65/65; Step pass 13/13` | 65/65 + 13/13 | ✓ |
| 预充/包络 | `[precharge] 1.4433 32.551`、`[envelope] True` | 1.44 A/32.6 ms | ✓ |
| D1 | 5 例 pass：OS 0.0395–0.0456 V、pp 69.5/71.6/74.6/84.2/82.0 mVpp（1/5/12/36/55 V）；quant12 74.6 vs 74.4；loaded 3/3；mode_switch 0.548/0.032 | 一致 | ✓ |
| D2 | 55 V/0.45 A：OS −0.097 V、ts 153.6 ms、final 54.881 V、iLpk 0.59 A；12 V/1.0 A 边界 FAIL（9.577 V，R-03 已披露）；12 V 0.1/0.75 A pass | 一致 | ✓ |
| D4 | 空载峰 66.339 V/ts 158.3 ms/pp 621.1 mVpp；6.5 W 65.157 V；25 W 65.112 V/0.112 V/108.5 ms/394.5 mVpp/1.61 A；45/30/60 V pass；burst 64.705–65.326 V/621.1 mVpp/44.7 ms/22.4 Hz；guard on 66.577/off 67.376 V；abs OVP 72.4 V；4 例切换 pass（min 63.281 V、iL 1.70 A） | 一致（ECO-007 未改数值） | ✓ |
| 容差 Buck | `n=48 pass=40 pass_fc460=48 single 48 pm_ok 48 worst_PM 40.6 worst_GM 12.53 fc 235.6–459.9` | 48（8 角 `pass_fc460`） | ✓ |
| 容差 Boost | `n=192 pass=192 single 192 pm_ok 192 worst_PM 41.9 worst_GM 9.61 fc 104.1–519.5 fails []` | 192/192、41.9/9.61 | ✓ |
| ECO-005 Vbus 复核 | `pass True worst 25W iLpk 1.87`；time 19.2/21.1/23.1 V：iLpk 1.87/1.63/1.51 | 一致 | ✓ |
| ECO-006 | `core fixed pass True counterfactual pass False extended deadband pass False`；修复 4/4（63.281/1.699/11.3 ms；63.006/1.944/13.2 ms；25W→轻 1.311/1.473 A、guard 4.14/4.45 ms）；反事实 56.048/6.585 A、55.943/6.911 A；静区 `1.2W→25W` 51.19 V/2.203 A/43.9 ms/False、`25W→1.2W` guard 39.59 ms/430.7 ms/False | 核心 4/4 PASS、R-12 如实 FAIL | ✓ |
| **ECO-007** | `[ECO-007] tvs6 pass True VIN_U9_max 32.679 margin 2.32 | F2 safety True strict_hold False all False`；`eco007_results.json`：TVS6 45.4 V→29.852–32.679 V、P_R9 7.36–10.99 W、P_TVS6 18.9–21.1 W、旧件 40.38–41.464 V；F2 开路 12 V/1 A 峰 **12.758 V（+0.758）**、55 V/0.45 A 峰 **55.426 V（+0.426）**、duty max 0.1954/0.8836、iL 1.045/0.483 A、OVP/LOFC 均 false、C3 ≤12.758/55.426 V；严格 +0.6 V 12 V `False`；PTC 最坏 1 A +80/−20 mV、0.45 A +36/−9 mV；R-13 0.2 ms iL 5.3/5.9/6.3/1.0 A | 与 ECO-007 §1/§1.1/§1.2 及 docs/20 逐项一致；`strict_hold/pass=False` 已由 §1.2 裁定披露 | ✓ |
| 全量结果 | `================ RESULT: ALL_PASS ================` | ALL_PASS | ✓ |

**结论**：未发现“宣称数字 ≠ 实测输出”；431 项、BOM/EDA/仿真各数逐项吻合。

---

## 2. Round 3 问题闭环

### 2.1 阻断项（R3-1-01 / R3-1-02 / R1-13）—— **全部真实关闭**

| 编号 | 关闭判据 | 本次独立核实 | 判定 |
|---|---|---|---|
| **R3-1-01（→E7-01）TVS6** | 低钳位 TVS 自洽钳位 `VIN_U9≤35V`、网表/ BOM/ EDA/文档同步 | 网表 `TVS6` 块：`SMAJ26A_C283898`、Supplier `C283898`、Manufacturer `DOWO(东沃)`、真实库属性（Vrwm 26V、Vc 42.1V、Ipp 9.5A、Ppp 400W、VBR 28.9V、SMA）；全表 `1SMA4752A`/`C49242706` 0 次；`VIN_U9`={C_A1-1,R9-2,TVS6-1,U9-1}、`PGND` 含 TVS6-2（K→VIN_U9/A→PGND ✓）。`eco007_results.json`：45.4 V 下 9 组 Vbr 档 max **32.679 V**、余量 2.32 V、正常 25.34–26.07 V 不导通、旧件 40.38–41.464 V 对照 FAIL；`verify_main.json` `bom16_lcsc_match=139`；BOM v1.6 TVS6 行 = SMAJ26A C283898、P_R9 7.36–10.99 W/P_TVS6 18.9–21.1 W。文档全部改“动态电阻自洽 ≈32.6 V/32.679 V”，`≤34.65V` 仅存于历史/作废口径（`ORDER §E` 的“非 34.65V 理想口径”、`gen_bom.py` v1.5 历史函数、`sim_eco007.py` 旧件常量） | ✅ 关闭（EVT 26.4→45.4 V 缓升仍为 EVT 项） |
| **R3-1-02（→E7-02/E7-03/E7-04/E7-10）F2/LOFC/补偿/封波** | F2 回退反馈点后；LOFC 0.2 ms/0.25×；CV 过冲封波 300/100；补偿 0.10 Ω/150 mV | 网表 74 网：`VOUT_F`={C3-1,C3B-1,C3C-1,C3D-1,L3-2,Rsh-1,U7-8}、`VOUT`={F2-1,R1-1,R5-1,Rsh-2,U7-1}、`VOUT_TERM`={F2-2,J2-1}、**无 `VOUT_PRE`**（`netlist_diff_v15_v16.json`：−VOUT_PRE、+OVP_REF/+VOUT_TERM，`eco007_connectivity_proof=true`）。固件 `app_logic.h`：`APP_LOOP_OPEN_COUNT 2`、`DUTY_Q16 58982`(0.90)、`VOUT_DIV 4`(0.25×)、`SOFT_VREF_PCT 90`；`app_ctrl_params.h`：`BUCK_PTC_COMP_MOHM 100`、`MAX_MV 150`、`BUCK_OVERSHOOT_GUARD_MV 300`、`RELEASE_MV 100`。仿真：duty max 0.1954/0.8836（<0.90）、不触 OVP/FAULT/LOFC、旧拓扑 5 ms 反事实 101.8 V/15.1 A；固件 `test_lofc_run_12v_1a` 16 CHECK、`test_lofc_other_cases` 21、`test_ptc_comp` 9 CHECK（循环 3 拍→运行 12）、`test_overshoot_guard` 29；`eco007_report.md` §2/§3 | ✅ 关闭（残余 R-13/R-14/R-12 见 §5） |
| **R1-13（→E7-05）硬件 Vout OVP** | U8 第二路 + R10/R11 + 线与 BKIN + 0x0D | 网表：`OVP_REF`={R10-2,R11-1,U8-6}；`VOUT_ADC` 含 U8-5；`BKIN`={C_BKIN-1,R_OCP-2,U1-1,U1-2,U8-1,U8-7}；`3V3` 含 R10-1；`GND` 含 R11-2；R10=`C17395` 1.74k±1%、R11=`C17414` 10k±1%。复算：3.3×10/(1.74+10)=2.811 V；×20.608（R1 100k/R6 5.1k 均 ±1%）→ 57.9 V；±1%×2 分压 → 56.8–59.1 V ✓（R10/R11/R1/R6 均为 ±1%）。固件 `APP_HW_OVP_VOUT_MV 56000`、`APP_FLT_HW_OVP 0x0D`、`app_logic_fault_str` `HW_OVP`；`test_hw_ovp_bkin` 21 CHECK；BOM v1.6 R10/R11 独立行；DRC 0 error | ✅ 关闭（EVT 注入 58 V 待做） |

### 2.2 R3-1-03..05（文档/EDA 小项）

| 项 | 核实 | 判定 |
|---|---|---|
| R3-1-03 TVS2–TVS5 Value 去“×5/TVS6” | 网表/`LCSC_MAP_v1.6` TVS2–5 Value = “SMAJ33A（单向 TVS，33V 截止，**SMA ×4：TVS2–TVS5 逆变钳位，ECO-006 起不含 TVS6**）”——已去“×5”，`TVS6` 仅以“不含 TVS6”否定出现（可接受，明确排除） | ✅（说明级） |
| R3-1-03 TVS6 属性/描述 | 真实库件 `SMAJ26A_C283898`，属性全部为 DOWO/SMAJ26A 真实值；`docs/14/19/11/验收表/SKILL/BOM` 统一 SMAJ26A C283898 | ✅ |
| R3-1-03 C_DC 占位描述 | 网表 `C_DC1` 仍 `PARTTYPE B32522C0475M189`、`Manufacturer TDK`、Footprint `P=15.00`（占位符号），但 SupplierPart `C3775356`、MPN `R60DN44705030J（KEMET）`、Value `4.7µF/63V film（±5%，P=22.5mm）` 已按 MAP；`eda README` §3/§9 与 `docs/19:21` 已列“9 位占位符号（F1、C_DC1/2、C2/C3 符号占位 + L1/L2/L3/T1 自绕）”，PCB 阶段锁实 | ✅（占位符号已如实披露） |
| R3-1-03 BOM/EDA 叙述 | `BOM_v1.6.csv` 中 `C356769` 0 次、“未同步/待同步” 0 次、“139/139” 1 次；TVS1 备注“EDA 已同步为 C178227（139/139）”✓；`BOM_v1.6_summary.md:66`、清单 §E:206 均为“已同步 139/139” | ✅（但 F2 行另有 ±0.05V 残留，见 R4-2-02） |
| R3-1-04 关闭表口径 | `docs/20` §4 已改“✅ 仿真/网表关闭、EVT 待做”，R-09 改述为持续过压故障；但 docs/20:64/75 有新的过度声称，见 R4-2-01/03/04 | ⚠ 部分 |
| R3-1-05 脚号 remap | 仍由 `netlist_diff_v14_v15.json pin_number_remaps` 记录；v1.6 diff 无新 remap | ✅ 记录 |

### 2.3 R3R2-01..05

| 编号 | 核实 | 判定 |
|---|---|---|
| **R3R2-01** TVS6 文案 | 现行文档无“浪涌 ≤34.65V”宣称（`scan2` T_34.65：仅 `ORDER_CHECKLIST_v1.6.md:207`“非 34.65V 理想口径”、`gen_bom.py` v1.5 历史函数、`sim_eco007.py` 旧件）；全部改“动态电阻自洽 ≈32.6 V / 32.679 V、余量 2.32 V” | ✅ 关闭 |
| **R3R2-02** 断言/宏计数 | 源码实测：`test_lofc_run_12v_1a` **16**、`test_lofc_other_cases` **21**（LOFC 合计 **37**）、`test_slew_soft_only` **12**、`test_ptc_comp` 9（循环 3→运行 12）、`test_hw_ovp_bkin` 21、`test_overshoot_guard` 29；`app_ctrl_params.h` 77 宏，未引用 **24**（77−1 guard−52 引用）。`docs/15:79`、`docs/20:75,81`、`SKILL`、`cases/README`、`验收表:33/34/36` 已按 16+21/12/29/21；**但 `docs/15:102`（“`test_slew_soft_only` 10 条断言”）、`docs/15:243`（“LOFC 31 条断言…slew 10 条断言”）、`docs/验收表.md:32`（“10 条断言”）、`firmware/README.md:176`（“32 个”）仍为旧数；`docs/15:204`“PTC 补偿 23 条”与源码（9 CHECK/12 运行时）不符** | ⚠ **部分**（R4-2-03） |
| **R3R2-03** `p_inst` 旧句 | `firmware/README.md:105` 仍“…Buck 效率按 ≈1、**不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W**；与 sim `vo²/rtot` 的差异列为 EVT 复核项”，`:239` 同旧句；`:227` 仍指“差异见 §4 说明”落到 `:105` → 文件内自相矛盾未消；量化差（−0.02 W@12V…+0.26 W@55V、阈值偏移 −1%…+17%）在 `docs/15` **无**（仅 `docs/20:75` 表内一句）；`docs/20:64` 却写“firmware README 已改…docs/15/20 同步量化；✅ 文档关闭” | ❌ **未关闭**（R4-2-01） |
| **R3R2-04** `AI_EDA_BASE` / `sourcing_v1.5` | README:31、验收表:78、SKILL:206 均改为“ECO-006 宣称的 … 未交付（E7-08 已删除该宣称，sourcing 以 v1.4 为准）”；仓库无 `sourcing_v1.5`；`export_*.js` 仍硬编码并如实列为 R2R-09 残余；`ECO-006.md` 本身未加修订注（由 ECO-007 E7-08 承接，可接受） | ✅ 关闭（R2R-09 残余 MINOR 如实保留） |
| **R3R2-05** NIT | `tools/eda/main_power/verify_main.py:37` 仍 `# 42 critical nets`；`rule_check.py:3` 仍“v1.4…ECO-005”；`test_skill.py:3` 仍“Skill v0.3 单元测试”（断言已 0.5.0）；`firmware/README.md:176` 25–55 µs 无“30–70 µs 上修”；`:228/236/237` OVP 卡高仍 0.2–0.3 s；TVS6 占位符号问题已随真实库件消失 | ⚠ 部分（R4-2-03/04/06） |

### 2.4 R3-3-05 / R3-3-06 / R3-3-02

| 项 | 核实 | 判定 |
|---|---|---|
| BOM 摘要/check/清单 §E “已同步” | `BOM_v1.6_summary.md:4,6,99,112,117`、`bom_v1.6_check.json`（warnings[0]）、`ORDER_CHECKLIST_v1.6.md:4,206,246,251` 均“已同步 139/139”；CSV 内 0 次“未同步” | ✅ |
| ENCL1 160×110 | `BOM_v1.6.csv` ENCL1 Value/Footprint = “适配 160×110mm 板框”；BASE1 160×110×3mm；PCB1–5 160×110mm 4 层 1.6mm 1oz、5 片/套 ¥130–200 | ✅ |
| 面积账 70%/86% | `docs/19:62,98`、`docs/14:226`、BOM 摘要:64、清单:110、README:22 均“全板 17.6k、需求 ≈12.3k（70%）；次级区 110×90=9.9k、需求 ≈8.5k（86%）”；docs/19:98 面积增量 2600 mm²（17600−15000 ✓） | ✅ |
| F2 四档降额 | BOM v1.6 F2 行、摘要:8,59,133、清单:16,191,245、README:138、验收表:74、docs/14/19/20 均“25℃ 2.0A / 60℃ 1.32A / 70℃ 1.16A / 85℃ 0.90A”；BOM 内“≈1.1A”仅 C1 固态备选语（:37，非 F2） | ✅ |
| R3-3-02 C_DC Irms | BOM v1.6 C_DC 行、清单:66,197、摘要:63,136、验收表:39、docs/20:94 均“下单前规格书截图核对（每只 0.74A rms@50kHz）”；如实条件项 | ✅（如实待办） |

---

## 3. v1.6 数值/文档一致性抽查（46 项）

| # | 项 | 源（实测） | 文档 | 判定 |
|---|---|---|---|---|
| 1 | EDA 器件 | `verify_main.json components=139` | README:22,27/验收表:13/docs/20:48/SKILL:139 | ✓ |
| 2 | 网络 | `nets_total=74`（`nets` 键 74） | 同上“74 网” | ✓ |
| 3 | 引脚连接 | `pin_connections=361`=`expected 361` | “361 连接” | ✓ |
| 4 | 关键网 | `key_nets_checked=64 / pass=64 / failures {}` | “64/64” | ✓ |
| 5 | DRC | `errors=0,total=5`；items `ATTRMATCHCODE 30+30+30+6`、`CHECKFLOATPIN 28` | “0 error/5 warn（96 件+28 脚）” | ✓ |
| 6 | C99 | `legacy_c99_hits=[]`；BOM 自检 `c99=0`；CSV 独立扫描 0 | “C99=0” | ✓ |
| 7 | EDA↔BOM LCSC | `bom16_lcsc_match=139`、`mismatch=[]`；`bom_main` 61 行 | “139/139（135+4 自绕）” | ✓ |
| 8 | lcsc_sync | `total 139, matched 114, replaced_from_lib 16, placeholder 9, diff []` | “114/16/9” | ✓ |
| 9 | netlist diff | `pass=true, eco007_connectivity_proof=true`；137→139、73→74、356→361；−VOUT_PRE、+OVP_REF、+VOUT_TERM；LCSC/PartType 仅 TVS6 | README:27/验收表:38/cases:104 | ✓ |
| 10 | BOM v1.6 行/件 | 81 行 / Qty 213（独立求和） | “81 行/213 件” | ✓ |
| 11 | BOM LCSC 行 | 真实 68 + 外购/自绕/DNP 13 | “68 行 + 13 行” | ✓ |
| 12 | BOM DNP | 4 行（TP1–20、SNBR1–4、SNBC1–4、INJ_VOUT、INJ_VBOOST）、30 位 | “4 行/30 位” | ✓ |
| 13 | BOM 自检 | `bom_v1.6_check.json` 43 项全 True、`problems=[]` | “43/43 PASS” | ✓ |
| 14 | 预算 | `259.59–446.35`、cap 500、within True、余量 53.65 | “¥259.59–446.35” | ✓ |
| 15 | 全口径 | 259.59+130+40=429.59；446.35+200+75=721.35；外壳 +15/+35→444.59–756.35 | README:28/验收表:39/docs/20:94 | ✓ |
| 16 | §A/§B/§C | 清单 §A 177 件 116.99–190.15；§B 25 件 17.60–44.20；§C 125–212（整包 144–227） | docs/20:91-92 同 | ✓ |
| 17 | 板框 | BOM PCB/BASE1/ENCL1、docs/19、BOM 摘要 | “160×110mm” | ✓ |
| 18 | 面积账 | 独立算术：12.3/17.6=69.9%；8.5/9.9=85.9% | “70%/86%” | ✓ |
| 19 | 主机测试 | 25+318+88=431（本次实测） | “431” | ✓ |
| 20 | LOFC 断言 | 16+21=37 | docs/15:79、验收表:33、cases:107 “16+21”；**docs/15:102/243、验收表:32 仍 31/10** | ✗ 见 R4-2-03 |
| 21 | slew 断言 | 12 | 多处 12；**docs/15:102、验收表:32 仍 10** | ✗ R4-2-03 |
| 22 | PTC 断言 | `test_ptc_comp` 9 CHECK（运行时 12） | docs/15:204 “23 条” | ✗ R4-2-03（NIT） |
| 23 | HW OVP 断言 | 21 | “21 条” | ✓ |
| 24 | 过冲封波断言 | 29 | “29 条” | ✓ |
| 25 | 宏数 | 77（guard 1；未引用 24） | “77 宏”；**firmware README:176 “32 个”** | ✗ 部分 R4-2-03 |
| 26 | 参数值 | `100/150/300/100`；`APP_LOOP_OPEN_COUNT 2`、`58982`、`DIV 4`、`PCT 90`、`56000`、`0x0D` | 各文档一致 | ✓ |
| 27 | sim_loops | 65/65 + 13/13 | 一致 | ✓ |
| 28 | 容差 | Buck 48（8 角 fc 455.0–459.9）、Boost 192，41.9/9.61 | 一致 | ✓ |
| 29 | ECO-006 | 核心 4/4 PASS、反事实 2/4 FAIL、静区 R-12 | 一致 | ✓ |
| 30 | TVS6 钳位 max | 32.679 V / 余量 2.32 V | 一致 | ✓ |
| 31 | TVS6 45.4V 区间 | 29.852–32.679 V；P_R9 7.36–10.99 W；P_TVS6 18.9–21.1 W | 一致 | ✓ |
| 32 | 正常不导通 | 25.34–26.07 V（26.0→25.34–25.67；26.4→25.74–26.07） | 一致 | ✓ |
| 33 | 旧件对照 | 40.38–41.464 V / Pz 6.59–8.41 W | “40.38–41.46V/6.6–8.4W” | ✓ |
| 34 | F2 开路 12 V | 12.758 V（+0.758）；phase sweep 0.4865–0.7575 | 一致 | ✓ |
| 35 | F2 开路 55 V | 55.426 V（+0.426） | 一致 | ✓ |
| 36 | F2 安全判定 | OVP/LOFC false；duty 0.1954/0.8836；iL 1.045/0.483 A；C3 12.758/55.426 V | 一致 | ✓ |
| 37 | 封波前预测 | 14.073 V→FAULT 0x02（report §2） | docs/20:73 | ✓ |
| 38 | 旧拓扑反事实 | 101.8 V / 15.1 A（5 ms） | 一致 | ✓ |
| 39 | 严格 +0.6 V | 12 V False（+0.758）、55 V True | “§1.2 裁定 ≤Vset+0.8V” | ✓ |
| 40 | 恢复 F2 跌落 | 12 V 1.559 V；55 V 1.182 V | README:27/验收表:34/dc | ✓ |
| 41 | R-13 | 12V 5.3 A（0.3 ms 7.3 A）、5V 5.9、0.5V 6.3、55V/0.45A 1.0 A | README:141/验收表:74/docs/15:79 | ✓ |
| 42 | R-14 | 1 A +80/−20 mV；0.45 A +36/−9 mV；最优 0.07 Ω | README:142/验收表:25,35/docs/20:94 | ✓（BOM/清单文案除外，R4-2-02） |
| 43 | 硬件 OVP 阈值 | 2.811 V→57.9 V；±1%×2→56.8–59.1 V（R1/R6/R10/R11 均 ±1%） | 各文档一致 | ✓ |
| 44 | 板框占位 | 9 位占位符号（F1、C_DC1/2、C2/C3 + L1/L2/L3/T1）；TVS6/R10/R11 真实库件 | docs/19:21、BOM 摘要、cases:109 | ✓ |
| 45 | SKILL/cases 版本 | `SKILL.md` frontmatter `0.5.0`、`Skill（v0.5）`、8/8 测试过；`cases/README.md` v1.6 数一致（`0x0D` 字串未单列，仅指向 SKILL/验收表，非错） | v0.5 | ✓ |
| 46 | R-12 限制 | 文案含“避免 1.0–1.5W 长时间稳态后直接 ≥5W 阶跃”，**未写 Vout≳51 V 相关性** | R3-2 条件 1 未完全落实 | ⚠ R4-2-06 |

---

## 4. 过期串 `grep`（现行权威文件）

- **仅历史/作废语境（通过）**：`1SMA4752A`/`C49242706`/`34.65`/`137`/`79 行`/`150×100`/`120×90`/`368`/`255`/`321`/`LOFC 5ms`/`C356769`/`6 warn`/`C48580927`/`AI_EDA_BASE`/`sourcing_v1.5` —— 命中集中在 README/docs/20 的“历史”行、ECO-006/007 引用、`gen_bom.py` 的 v1.2–v1.5 历史生成函数（输出冻结）、`ORDER §F` 不买清单、`docs/13/17` 历史说明；`VOUT_PRE` 仅历史/说明性文字（网表 0 次）。
- **现行正文仍不一致（未通过，见 §6）**：
  - `tools/eda/main_power/verify_main.py:37` `# 42 critical nets`
  - `tools/skill/power-design-skill/scripts/rule_check.py:3` `v1.4 … ECO-005`
  - `tools/skill/power-design-skill/tests/test_skill.py:3` `Skill v0.3 单元测试`
  - `firmware/README.md:105,239` `不含 … 10 k 预负载约 0.02 W`；`:176` `32 个`
  - `docs/15:102,243`、`docs/验收表.md:32` `10 条/31 条`
  - `BOM_v1.6.csv:27`、`BOM_v1.6_summary.md:8,59,86,133`、`ORDER_CHECKLIST_v1.6.md:16,191,245`、`bom_v1.6_check.json`、`LCSC_MAP_v1.6.json:544`、`gen_bom.py:2085,2297,2349,2420,2426`：`残差 ±0.05V@1A`
  - `docs/20:64,75` 把上述若干未完成项标为“已改/✅ 文档关闭”

---

## 5. R-12 / R-13 / R-14 残余定级（终审员意见）

| 编号 | 事实（实测复核） | 定级 | 条件 |
|---|---|---|---|
| **R-12** Boost 1.0–1.5 W 静区（CV/DCM） | `eco006_results.json`：`1.2W→25W` 最低 51.19 V/iL 2.203 A/恢复 43.9 ms；`25W→1.2W` guard 39.59 ms/恢复 430.7 ms；与 E6-03/ECO-007 无关（修复/反事实同值）；无 FAULT/锁存（guard 非锁存，66.577 V < 相对 68 V/绝对 72 V）；仅窄带“静区稳态后阶跃”触发，核心切换 4/4 PASS | **可豁免（MINOR 残余）** | ① 操作限制补“Vout≳51 V 时该阶跃可能引起输出短时跌落”（现仅写避免 1.0–1.5 W 稳态后 ≥5 W 阶跃）；② EVT 录波 Vbus 19.2/21.5 V × Vout 12 V/55 V 双向阶跃（Vboost 谷/峰、iL 峰 ≤2.5 A 且 L2 未饱和、恢复时间）；③ 与 R-11 同批做 L2 直流偏置 Isat 抽测；实测超限即停用该工况/回 ECO；④ v1.7 待办（静区消除或无扰复位），不晚于 DVT |
| **R-13** 反馈极端单点开路（Rsh 断/分压断） | LOFC 2 tick=0.2 ms、`Vout<0.25×Vref` 后备；`eco007_results.json.lofc_r13`：0.2 ms 内 iL 峰 12V/1A 5.3 A（含 1 拍 0.3 ms 7.3 A）、5V 5.9 A、0.5V 6.3 A、55V/0.45A 1.0 A；C3 ≤14.5 V（0.3 ms 17.1 V）；超 L3 Isat≈1.5–1.6 A 但仅 0.2–0.3 ms；属“反馈单点开路 + 保护窗”双故障，需 Rsh 开路/分压断线；EVT 不主动注入 | **可豁免（MINOR 残余）** | ① 仅作后备、不因 R-13 放宽 LOFC/Rsh 布局规则（Rsh 强制 Kelvin 规则不变）；② EVT 不主动注入；③ 首板可抽样确认 L3 在 5–7 A/0.2 ms 脉冲下无永久劣化（记录，不阻断）；④ 若更改 LOFC 窗口/阈值或 Rsh 方案须重算并复评 |
| **R-14** PTC 环外压降补偿残差 | `vref_comp=vref+min(Iout×0.10Ω,150mV)`；实阻 0.02–0.12 Ω → 1 A **+80/−20 mV**（0.45 A +36/−9 mV）；精度口径 J2 端 ≥5 V ±(1%+80 mV)、0.5–5 V ±(1%+100 mV)；最优统一补偿 0.07 Ω | **可豁免（MINOR 残余，但须先修文案 R4-2-02）** | ① EVT 在 J2 端实测 12 V/1 A、55 V/0.45 A、5 V/1 A，按需校准 `BUCK_PTC_COMP_MOHM`（偏正可选 0.07 Ω）；② 验收表/README 的精度口径已按 R-14 写；③ **BOM v1.6/清单/自检仍写“±0.05V@1A”，须改为 +80/−20 mV 方与 R-14 一致**（不影响料号/预算） |

---

## 6. 新发现问题（Round 4 · R4-2）

### [MINOR] R4-2-01 R3R2-03（`p_inst` 口径）未真正关闭：firmware README 旧句仍在，docs/15 缺量化差，docs/20 误标“✅ 文档关闭”

- **证据**：`firmware/README.md:105`：“…Buck 效率按 ≈1、**不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W**；与 sim `vo²/rtot` 的差异列为 EVT 复核项。”；`:239` 同义；`:227` 指“差异见 §4 说明”→ `:105`。`docs/15:100` 仅有“v1.6 统一近似口径，Buck 效率≈1”，无 `P_R5−P_buck_loss ≈ −0.02 W@12 V…+0.26 W@55 V、阈值偏移 −1%…+17%`。`docs/20:64` 却写“ECO-007 E7-08 勘误（firmware README 已改 `p_inst ≈ Vboost²/22kΩ + Vout×Iout`；docs/15/20 同步量化）| ✅ 文档关闭”；`docs/20:75` 同声称 E7-08 已改。ECO-007:21 修复列“固件 README 改 p_inst=vboost²/22k+vout×iout”未落实。
- **影响**：固件口径权威入口仍自相矛盾（10 k 预负载已经 `Vout×Iout` 计入，旧句判错）；不改变 D4/阈值结论，不阻断设计。
- **修正**：`firmware/README.md:105` 与 `:239` 改为“Buck 效率≈1；10 k 预负载经 `Vout×Iout` 已计入；与 sim `vo²/rtot` 差 = `P_R5 − P_buck_loss ≈ −0.02 W@12 V…+0.26 W@55 V`（1.0/1.5 W 阈值相对偏移 −1%…+17%，不改 D4 结论；EVT 复核）”；`docs/15` §4 补同一句；`docs/20:64` 据实改（修正后关闭）。

### [MINOR] R4-2-02 BOM v1.6 / 清单 / 自检仍写 F2 补偿“残差 ±0.05V@1A”，与 ECO-007 §1.1/E7-03 修订及 R-14（+80/−20 mV）矛盾

- **证据**：`BOM_v1.6.csv:27`（F2 行 Function 与备注各 1 处）；`BOM_v1.6_summary.md:8,59,86,133`；`ORDER_CHECKLIST_v1.6.md:16,191,245`；`bom_v1.6_check.json`（checks “F2 = C49326266…残差 ±0.05V@1A”=true 及 G16-06 警告）；`LCSC_MAP_v1.6.json:544`；`gen_bom.py:2085,2297,2349,2420,2426`（自检断言 `±0.05V@1A`，43/43 因断言过期文案而通过）。ECO-007 §1.1 “E7-03 修订”明确“原‘±0.05 V’过于乐观 → 1 A 残差 +80/−20 mV”；`eco007_results.json.ptc_comp.worst_res_1A_mV=[-20,80]`。
- **影响**：采购/BOM 权威与 R-14/验收表精度口径不一致（±0.05 V vs +80/−20 mV）；不影响料号/数量/预算/设计。`bom_v1.6_check` 的“43/43”部分建立在过期断言上。
- **修正**：全部改为“残差 1 A +80/−20 mV（0.45 A +36/−9 mV），精度口径 J2 端 ±(1%+80 mV)/±(1%+100 mV)”；同步 `gen_bom.py` 当前 v1.6 段与自检断言，重生成 `BOM_v1.6.csv`/`BOM_v1.6_summary.md`/`ORDER_CHECKLIST_v1.6.md`/`bom_v1.6_check.json`/`LCSC_MAP_v1.6.json`（v1.2–v1.5 不动），重跑 `gen_bom.py` + `verify_main.py` + `run_all.sh` 并更新 `last_run.log`。若坚持不改 BOM v1.6 字节，则须在 `ORDER_CHECKLIST_v1.6.md §E` 与 `ECO-007` 加“±0.05V 作废，以 +80/−20 mV 为准”的勘误注（不推荐）。

### [MINOR] R4-2-03 断言/宏计数残留 4 处 + PTC 拆分口径无源码依据

- **证据（源码实测）**：`test_app_logic.c`：`test_lofc_run_12v_1a` **16** CHECK、`test_lofc_other_cases` **21**（合计 **37**）、`test_slew_soft_only` **12**、`test_ptc_comp` **9** CHECK（循环 3 拍 → 运行时 **12**）、`test_hw_ovp_bkin` **21**、`test_overshoot_guard` **29**；运行总数 318。`app_ctrl_params.h` 77 `#define`（1 guard），未引用 **24**。
  - `docs/15:102` “`test_slew_soft_only` **10 条**断言” → 应为 12
  - `docs/15:243` “ECO-006 E6-02 LOFC **31 条**断言、E6-03 slew **10 条**断言” → 应为 37（16+21）、12（并与同文件 `:79`“16+21”统一）
  - `docs/验收表.md:32` “固件 `test_slew_soft_only` **10 条**断言” → 12
  - `firmware/README.md:176` “未引用的宏（**32 个**，LUT 优化备用）” → 24（或删数字）
  - `docs/15:204` “+E7-03 PTC 补偿 **23 条**” → 源码 `test_ptc_comp` 9 CHECK（运行 12），非 23
- **影响**：数字与源文件不符；总数 431/318/88 正确。不阻断。
- **修正**：按上改正；`docs/20:75` 已写 37/12，需使被引文件一致。

### [MINOR] R4-2-04 docs/20 声称的勘误未落地：`verify_main.py` “42 nets”、`rule_check.py` docstring

- **证据**：`tools/eda/main_power/verify_main.py:37` 仍 `# 42 critical nets; each must be EXACTLY…`（`KEY_NETS` 实为 64、`nets_total=74`）；`tools/skill/power-design-skill/scripts/rule_check.py:3` 仍“rule_check.py -- v1.4 设计规则校验器（…基线 v1.3 + ECO-005）”；`tests/test_skill.py:3` 仍“Skill v0.3 单元测试”（断言已是 `0.5.0`/`Skill（v0.5）`）。而 `docs/20:75` 写“verify_main.py ‘42 nets’ 清理（69→实际 74 网）；rule_check.py docstring v1.6 … ✅ 文档关闭”，`ECO-007:21` 修复列同称“verify_main 文案；rule_check docstring v1.6”。
- **影响**：注释/docstring 级，不影响行为/结果；但“已修正”声明不实。
- **修正**：`verify_main.py:37` 改“# 64 critical nets（KEY_NETS）/74 total”；`rule_check.py:3` 改“v1.6（规则沿用 23 条，基线 v1.3 + ECO-005/006/007）”；`test_skill.py:3` 改“Skill v0.5 单元测试（断言 frontmatter 0.5.0）”；同步 `docs/20:75` 状态。仅注释改动，重跑 `run_all.sh` 确认输出不变（`last_run.log` 中无 42/v1.4/0.3 输出行）。

### [NIT] R4-2-05 变更权威 ECO-007 E7-08 自身两处旧数 + TVS6 `Vc` 电流口径

- `docs/ECO/ECO-007.md:21`（E7-08 修复列）：“BOM v1.6 check/summary/清单改‘已同步（**137/137**）’” → 实际/BOM v1.6 为 **139/139**；同格“LOFC/slew 断言计数（**35/12**）” → 实际 LOFC **37**（16+21）/slew 12（`docs/20:75` 已写 37）。
- `docs/ECO/ECO-007.md:14`（E7-01）写“Vc 42.1V@**9.8A**”；网表/器件页/`BOM_v1.6`/`docs/14/19/验收表/README/SKILL` 均为“42.1V@**9.5A**”（BOM/LCSC_MAP 已注“页面值 9.5A；ECO 文本 9.8A”）。影响：`Rd=(42.1−Vbr)/Ipp`：9.8 A→1.347 Ω；9.5 A→1.389 Ω → 45.4 V 下 `VIN_U9,max`≈32.70 V（余量 2.30 V），仍 ≤35 V，不改变 PASS 结论。
- **建议**：ECO-007 加一行勘误注（137→139、35→37、9.8A→页面 9.5A / 复算 1.389Ω→32.70V）；不阻断。

### [NIT] R4-2-06 固件 README 余项与 R-12 限制措辞

- `firmware/README.md:228` “Vout/Vboost OVP 包络时间常数（≈0.2–0.3 s…）”、`:236` “卡高约 0.2–0.3 s”、`:237` “约 0.2–0.3 s” 未随 `docs/15:252`“Vout 卡高约 0.28 s 锁存、Vboost 约 0.15 s”细化；`:176` “25–55 µs” 未带 `README.md:130`/`验收表:70` 的“按 6–8 次约 30–70 µs 上修”（`docs/14:172,293`、`docs/15:235` 同）。属 R3R2-05 未清余项。
- R-12 操作限制（`README.md:140`、`验收表:74`、`docs/15:256`、`SKILL`）未补“Vout≳51 V（Buck 需 Vboost≥Vout+压差）时 1.2 W→25 W 谷值 51.19 V 期间输出短时跌落”的相关性说明（R3-2 §4 条件 1）。属措辞完善，不改设计。
- **建议**：同批文档修订或 ECO-007 勘误注一并处理。

---

## 7. 终审意见

### **SIGN-OFF WITH CONDITIONS（带条件通过；条件 1–4 的文档/BOM 文案修订须在打 tag `order-ready-v1.6` 的同批提交中完成并重跑回归）**

**通过依据**

1. **全量回归实测通过、可复现**：`bash tools/test/run_all.sh` → exit 0、`RESULT: ALL_PASS`、1m10.46 s；calc 7、rule 23/23、Skill 8、BOM v1.2–v1.6（v1.6 **81 行/213 件/139-139/68+13/C99=0/DNP 4-30/43-43/¥259.59–446.35**）、core 25 + app_logic **318** + bsp 88 = **431**、语法检查、`sim_loops 65/65+13/13`、预充/包络、D1–D4、容差 48（`pass_fc460`）/192、Vbus 复核、ECO-006（核心 4/4、反事实 2/4、R-12 如实 FAIL）、ECO-007（TVS6 32.679 V；F2 12.758/55.426 V；PTC +80/−20 mV；R-13 5.3 A）与宣称逐项一致。运行后 `git status` 干净（仅并行评审员 R4-3 未跟踪文件）、关键产物 hash 不变、`last_run.log` 与本次输出仅差 unittest 计时（598 行实质一致）、`ut_*` 不污染。
2. **Round 3 三项阻断问题真实关闭**：R3-1-01（SMAJ26A C283898 真实库件、自洽钳位 ≤32.679 V、网表/BOM/EDA/文档一致）、R3-1-02（F2 回退反馈点后、VOUT_PRE 删除、LOFC 0.2 ms/0.25×、过冲封波 300/100、PTC 0.10 Ω/150 mV、固件/仿真/测试三处一致、严格 +0.6 V 已按 §1.2 裁定）、R1-13（U8 第二路 + R10/R11 + OVP_REF + BKIN 线与 + 0x0D，最坏 56.8–59.1 V 复算成立）。
3. **R3-3-05/06 与 R3-3-02 关闭**：BOM/摘要/清单“已同步 139/139”、ENCL1 160×110、面积账 70%/86%、F2 四档降额 2.0/1.32/1.16/0.90 A、C_DC Irms 下单前截图核对项如实保留；R3R2-01/04 关闭。
4. **残余 R-12/R-13/R-14 定级可接受**（§5）：均为 MINOR 可豁免，附 EVT 录波/校准/操作限制条件；R-12 为既有设计静区、R-13 为双故障后备窗、R-14 为环外补偿残差，不构成本版设计缺陷。

**条件（Conditions，须在打 tag 前完成）**

1. **R4-2-01（MINOR）**：清 `firmware/README.md:105,239` 的 `p_inst` 旧句并补量化差（docs/15 §4 同补）；`docs/20:64` 据实改。
2. **R4-2-02（MINOR）**：把 BOM v1.6 / 摘要 / `ORDER_CHECKLIST_v1.6.md` / `bom_v1.6_check.json` / `LCSC_MAP_v1.6.json` / `gen_bom.py` 现行 v1.6 段的 F2“残差 ±0.05V@1A”统一改为“+80/−20 mV@1A（0.45 A +36/−9 mV）；J2 端 ≥5 V ±(1%+80 mV)、0.5–5 V ±(1%+100 mV)”，重生成并重跑 `run_all.sh`（v1.2–v1.5 冻结不动）；或（不推荐）由 ECO-007/清单 §E 发正式勘误注声明作废 ±0.05 V。
3. **R4-2-03（MINOR）**：改正 `docs/15:102,243`、`docs/验收表.md:32`（slew 12、LOFC 37）、`firmware/README.md:176`（24 个）与 `docs/15:204`（PTC 拆分按源码/删除）。
4. **R4-2-04（MINOR）**：改正 `tools/eda/main_power/verify_main.py:37`（64/74）、`tools/skill/power-design-skill/scripts/rule_check.py:3`、`tests/test_skill.py:3` docstring；或把 `docs/20:75`/`ECO-007:21` 改为未改并列入待办。建议顺手处理 R4-2-05/06（ECO-007 勘误注 139/139、37/12、9.5 A；firmware README 0.2–0.3 s/25–55 µs；R-12 限制补 Vout 相关性）。
5. **残余风险执行条件**：R-12（EVT 双向录波 + 限制补 Vout 相关性 + L2 偏置 Isat 抽测 + v1.7 待办）；R-13（EVT 不主动注入；首板 L3 脉冲耐受抽记；Rsh Kelvin 规则不放宽）；R-14（EVT J2 端实测 12 V/1 A、55 V/0.45 A、5 V/1 A，按需校 0.07 Ω）。
6. **未签核范围（如实保留）**：PCB 布局布线/DRC/DFM/Gerber 仍 **NO**（R-07；160×110 需 1:1 实封摆位，次级区 ≤85% 门禁）；固件未 ARM 工具链编译（R-06，HAL 桩仅语法检查）；全部 EVT 实测项（TVS6 26.4→45.4 V 缓升、硬件 OVP 注入 58 V、F2 热脱扣/开路/复位、PTC J2 端校准、ISR ≤35 µs、ADC 相位、Rsh 四线、T1/L1–L3 LCR/偏置）未做；`R2R-09`（export JS 硬编码）未修 MINOR；案例 3 `Iout 0.5A` OCP 规则失败处置待负责人；§E 下单前条件保留（C_DC Irms 截图、库存/MOQ 以下单页为准、J1/J2 实插、F2 ≤60 ℃、T1 Lm 1.4–2.1 mH）。本签核仅代表“BOM v1.6 器件可条件下单 + 设计可进 PCB 阶段”，**不代表可直接投板或已实测**。

（本评审只读项目文件，未改任何代码/文档/工程文件，未 commit；仅写本文件、`.workbuddy/overnight/reviewer-R4-2.md`、`tmp_R4_2/` 临时产物并更新心跳。）
