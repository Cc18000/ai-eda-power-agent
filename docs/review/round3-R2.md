# Round 3 终审 · R3-2（一致性 / 固件 / 仿真 / 证据签核）

| 项 | 内容 |
|---|---|
| 角色 | Round 3 独立终审员 R3-2（一致性 / 固件 / 仿真 / 证据签核） |
| 被审基线 | HEAD `06e23b8`（v1.5，ECO-006 生效；被审开始与运行前后工作区干净） |
| 日期 | 2026-12-19 |
| 方法 | 只读审查 + 独立复跑 + 自建脚本核对；**未改任何代码/文档/工程文件**；仅写本文件、`.workbuddy/overnight/reviewer-R3-2.md`、`.workbuddy/overnight/tmp_R3_2/` 下临时脚本与输出、更新心跳；未 commit、未提问 |
| 工具 | Python `D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe`；gcc `D:/tool/soft/mingw64/mingw64/bin/gcc.exe`；Git Bash |
| 参照 | `docs/ECO/ECO-006.md`、`docs/review/round2-R2.md`、`docs/review/round2-R1.md`、`docs/review/round2-R3.md`、`docs/20-v1.4评审关闭与下单前状态.md`、`docs/验收表.md`、`README.md`、`firmware/README.md`、`tools/skill/power-design-skill/SKILL.md`、`docs/14/15/19`、`hardware/bom/*`、`hardware/eda/main_power/*` |

---

## 0. 执行命令与实测结果

| # | 命令/操作 | 实测结果（证据文件：`.workbuddy/overnight/tmp_R3_2/`） | 备注 |
|---|---|---|---|
| 1 | `bash tools/test/run_all.sh > tmp_R3_2/run_all.log` | **exit 0，`RESULT: ALL_PASS`，耗时 65.7 s（65 694 ms），528 行**（`run_all_summary.txt`） | 与 `tools/test/last_run.log` **逐字节相同**（`diff` 无输出） |
| 2 | 运行前后 `git status --short` | 运行前空；运行后仍空（评审期间同行评审员 R3-3 并行写入 `docs/review/round3-R3.md`，非本评审产物）；写本报告后仅多出本文件 | `run_all.sh` 不改脏任何跟踪文件 |
| 3 | 运行前后 `sha256sum`（10 个关键产物） | `tools/test/last_run.log`（`d3062f75…`）、`firmware/app/app_ctrl_params.h`（`ff0bf2f8…`）、`sim_report.md`、`eco003_report.md`、`eco006_report.md`、`eco006_results.json`、`eco005_vbus_recheck.md`、`verify_main.json`、`drc_summary.json`、`lcsc_sync_report.json` **前后完全一致**（`hash_before.txt`/`hash_after.txt`） | 生成物确定性 OK；`run_all.sh` 重写 sim 报告但字节不变 |
| 4 | `git status --ignored --short` | `!! .workbuddy/`、`!! build/`、`!! tools/sim/out/_prelim_design.json`、`!! tools/skill/power-design-skill/cases/ut_{bad_iout,bad_vmin,bad_vout,iout_05,multi,vout_36}/`（6 个） | `ut_*` 被 `.gitignore` 忽略、不污染状态 |
| 5 | `git ls-files tools/test`、`git ls-files --error-unmatch tools/test/last_run.log`、`git check-ignore -v tools/test/last_run.log` | `last_run.log` **在跟踪列表**（`hal_stub/*`、`run_all.sh`、`syntax_check.sh`、3 个测试 + `last_run.log`）；`check-ignore` 退出 1（不再被忽略）；`.gitignore` 末行 `!tools/test/last_run.log` | R2R-01 入库项闭合 |
| 6 | `find . -path ./.git -prune -o -name "*.zip" -print`；`git ls-files hardware/eda/main_power` | 仓库内 **0 个 zip**；4 个 `Schematic_main_power_*.svg` 入库 | zip 依赖已去除 |
| 7 | **新克隆模拟**：`git archive HEAD \| tar -x -C tmp_R3_2/clone`（仅入库文件，无 .git/.workbuddy/zip），在该目录 `python tools/eda/main_power/verify_main.py` | exit 0；`clone/hardware/eda/main_power/{verify_main.json,BOM_main_power.csv,drc_summary.json,bom_crosscheck.csv}` 与仓库跟踪文件 **diff 为空（逐字节一致）**（`verify_diff.txt` 0 行） | 新克隆/删 zip 后重跑 verify 输出不变 |
| 8 | 源码清点测试断言（`tmp_R3_2/check2.py`、`count_lofc.py`） | `CHECK(` 调用（排除 `#define`）：core **25**、app_logic **255**、bsp_logic **88**，合计 **368**；app_logic 共 27 个测试函数，含 `test_lofc_run_12v_1a`（**15** CHECK）、`test_lofc_other_cases`（**20** CHECK）、`test_slew_soft_only`（**12** CHECK） | 总数 255 与新增 47（35+12）吻合；文档拆分口径 31/10 不符 → R3R2-02 |
| 9 | BOM v1.5 CSV 独立求和 + `bom_v1.5_check.json` | 数据行 **79**，`Qty` 合计 **211**；checks **34** 项全 True；`budget.total_low 257.61 / total_high 441.23 / cap 500 / within_cap True` | 与宣称一致 |
| 10 | `verify_main.json` / `drc_summary.json` / `lcsc_sync_report.json` / `netlist_diff_v14_v15.json` / 网表 TVS6、TVS1、C8、C_DC1、J1P、F2 器件块 | 见 §3；`components 137 / nets 73 / pin_connections 356 / expected 356`、`key_nets_checked 63 / pass 63 / failures {}`、`problems []`、`pass true`；`bom15_lcsc_match 137 / mismatch []`、`legacy_c99_hits []`；DRC `total 5 / errors 0`、`ATTRMATCHCODE 4 项 nPrimitives 30+30+30+7=97`、`CHECKFLOATPIN 1 项 nPrimitives 29`；`semantic_net_diff_count 0` | 与宣称一致 |
| 11 | TVS6 钳位灵敏度复算（`tmp_R3_2`，见 §3.3/R3R2-01） | 理想恒定 Vz(max)=34.65 V：40 V→34.65 V/0.243 A、45.4 V→34.65 V/0.489 A；计入动态电阻（Vz0=34.65@Izt 7.5 mA，线性斜率 Rz）：Rz=1 Ω 时 45.4 V→**35.11 V**、Rz=3 Ω 时 40 V→**35.27 V**/45.4 V→**35.92 V**、Rz=45 Ω（Zzt max）时 40 V→**38.13 V**/45.4 V→**41.76 V** | 宣称"≤34.65 V"只在理想 Rz=0 下成立；见 R3R2-01 |

**关键命令（节选）**

```bash
bash tools/test/run_all.sh > .workbuddy/overnight/tmp_R3_2/run_all.log 2>&1
git status --short ; sha256sum tools/test/last_run.log firmware/app/app_ctrl_params.h tools/sim/out/*.md ...
git archive HEAD | tar -x -C .workbuddy/overnight/tmp_R3_2/clone
(cd .workbuddy/overnight/tmp_R3_2/clone && python tools/eda/main_power/verify_main.py)
diff tools/test/last_run.log .workbuddy/overnight/tmp_R3_2/run_all.log   # 无输出
```

---

## 1. 全量回归逐项核对（实测 `run_all.log` vs 宣称）

| 段 | 本次实测（`run_all.log`） | 宣称（README / 验收表 / docs/20 / ECO-006） | 判定 |
|---|---|---|---|
| 计算内核 | 表输出：D_eff 0.9480、Vbus 19.76/21.65/23.55 V、OCP 1.16 A、损耗 6.66 W/η 0.790、Iin 1.32/1.44 A；`Ran 7 tests … OK` | calc 7/7 | ✓ |
| 规则 | `rule_check: 23/23 PASS`（23 条逐项 `[PASS]`） | 23/23 | ✓ |
| Skill 单测 | `Ran 8 tests … OK` | Skill 8/8 | ✓ |
| BOM 自检 | v1.2 `rows=76 pass=True locked=65 warnings=3`；v1.3 `rows=63 qty=155 eda=131/131 lcsc_filled=59 checks=20/20`；v1.4 `rows=78 qty=211 eda=137/137 lcsc_rows=65 ext_rows=13 c99=0 dnp_rows=4 dnp_pos=30 checks=35/35 budget=242.18-414.64`；**v1.5 `rows=79 qty=211 pass=True eda=137/137 lcsc_rows=66 ext_rows=13 c99=0 dnp_rows=4 dnp_pos=30 checks=34/34 budget=257.61-441.23 cap=500 within=True map_ok=True warnings=23`** | v1.5 79 行/211 件/137 覆盖/66+13/C99=0/DNP 4 行 30 位/34/34/¥257.61–441.23 | ✓ |
| 生成参数头 | `gen_fw_params.py` 重写 `app_ctrl_params.h`，hash 前后不变 | 生成物稳定 | ✓ |
| core 主机测试 | `== 25 checks, 0 failed ==`（`-Wall -Wextra -Werror`） | 25 | ✓ |
| app_logic 主机测试 | `== 255 checks, 0 failed ==` | 255（总数 ✓；拆分口径见 R3R2-02） | ✓ |
| bsp_logic 主机测试 | `== 88 checks, 0 failed ==` | 88 | ✓ |
| 合计 | 25 + 255 + 88 = **368** | 368 | ✓ |
| 语法检查 | `syntax_check: PASS (非真实 HAL，仅语法检查)` | PASS（非真实 HAL） | ✓ |
| `sim_loops.py` | `Bode pass 65/65; Step pass 13/13` | 65/65 + 13/13 | ✓ |
| 预充/包络 | `[precharge] 1.4433 32.551`、`[envelope] True` | 1.44 A/32.6 ms | ✓ |
| D1 | 5 例 pass：OS 39.5–45.6 mV、ts 2.8–108.0 ms、pp 69.5–84.2 mVpp（1V 69.5、5V 71.6、12V 74.6、36V 84.2、55V 82.0）；quant12 74.6 vs 74.4；loaded 3/3；mode_switch 0.548/0.032 | 一致 | ✓ |
| D2 | 55 V/0.45 A：OS −0.097 V、ts 153.6 ms、final 54.881 V、iLpk 0.59 A、cc 0.8；12 V/1.0 A 边界 FAIL（9.577 V）并披露 R-03；12 V 0.1/0.75 A pass | 一致 | ✓ |
| D4 | 空载峰 66.339 V/ts 158.3 ms/mean 64.999/pp 621.1 mVpp/iLpk 0.49；6.5 W 65.157 V/0.157 V/130.9 mVpp；25 W 65.112 V/0.112 V/108.5 ms/394.5 mVpp/1.61 A；45 V & 30 V & 60 V 6.5 W pass；burst 64.705–65.326 V/621.1 mVpp/44.7 ms/22.4 Hz；guard on 66.577 V/off 67.376 V；abs OVP 72.4 V@116.7 ms；light↔6.5 W/25 W 4 例 pass（min 63.281 V、iL 1.70 A） | 一致 | ✓ |
| 容差 Buck | `n=48 pass=40 pass_fc460=48 single 48 pm_ok 48 worst_PM 40.6 worst_GM 12.53 fc 235.6–459.9`；8 个失败角 fc 455.0–459.9（Vg 35/65 × R 25/121，PM 45.5–57.7°） | 48（8 角 `pass_fc460`，PM 40.6/GM 12.53） | ✓ |
| 容差 Boost | `n=192 pass=192 single 192 pm_ok 192 worst_PM 41.9 worst_GM 9.61 fc 104.1–519.5 fails []` | 192、PM 41.9、GM 9.61 | ✓ |
| ECO-005 Vbus 复核 | `[ECO-005 Vbus recheck] pass True worst 25W iLpk 1.87`；cdc 19.2/21.1/23.1 V Dmax 0.7046/0.6754/0.6446、UVLO 余量 1.7/3.6/5.6；tol Vbus 19.76/21.5/21.1/19.2 各 48/48（PMmin 42.0/42.6/42.5/41.9）；bode 19.2/21.1/23.1 各 12/12；time 12 行全 pass | 一致 | ✓ |
| ECO-006 切换复核（`sim_eco006`） | `[ECO-006] core fixed pass True counterfactual pass False extended deadband pass False`；修复后 light→25W：@21.5 V **63.281 V/65.092 V/1.699 A/guard 0/11.3 ms**、@19.2 V **63.006 V/65.11 V/1.944 A/0/13.2 ms**；25W→light：@21.5 V 64.706/66.577/1.311 A/guard 4.14 ms/45.6 ms、@19.2 V 64.706/66.58/1.473 A/4.45 ms/45.6 ms；反事实 light→25W @21.5 V **56.048 V/6.585 A**/guard 0.68 ms/pass False、@19.2 V **55.943 V/6.911 A**/0.42 ms/False；25W→light 反事实同修复后（pass True）；**静区 `eco006-db 1.2W→25W` fixed 51.19 V/2.203 A/guard 0/43.9 ms/False（反事实 51.191 V/2.203 A/43.9 ms/False）；`25W→1.2W` fixed 63.948 V/66.577 V/1.311 A/guard 39.59 ms/430.7 ms/False（反事实 39.26 ms/430.7 ms/False）** | 一致（核心 4/4、反事实 2/4、静区 FAIL 已披露为 R-12） | ✓ |
| 全量结果 | `================ RESULT: ALL_PASS ================` | ALL_PASS | ✓ |

**未发现"宣称数字 ≠ 实测输出"**（上方各段数值与 `README.md`、`docs/验收表.md`、`docs/20`、`ECO-006.md` 逐项一致，唯一例外是测试断言的**拆分口径** 31/10，总数 255/368 正确，见 R3R2-02）。

---

## 2. Round 2 一致性/固件问题闭环（R2R-01…R2R-13 + R2-08/09/10…R2-24 抽查）

> 编号取 `docs/review/round2-R2.md` §4/§6。

### 2.1 R2R 新问题闭环表（13 项：✅ 关闭 11 / ⚠ 2）

| 编号 | 判定 | 证据 / 实测 | 备注 |
|---|---|---|---|
| **R2R-01** 证据入库/verify 不依赖 zip | ✅ 关闭 | `last_run.log` 已跟踪（`git ls-files --error-unmatch` 命中）、`check-ignore` 退出 1、`.gitignore` 末行 `!tools/test/last_run.log`；与本次实测 `run_all.log` **逐字节相同**（528 行）；仓库 0 个 zip、4 个独立 SVG 入库；`verify_main.py:190-204 check_svgs()` 只读 4 个 `Schematic_main_power_<page>.svg`（文件头 :6 注明 no zip dependency）；**干净归档克隆（无 .git/.workbuddy/zip）重跑 `verify_main.py` exit 0，`verify_main.json`/`BOM_main_power.csv`/`drc_summary.json`/`bom_crosscheck.csv` 与仓库逐字节一致** | `run_all.sh` 不写 `last_run.log`（hash 不变）→ 日志为发布前手工快照，当前与实测一致（未过期） |
| **R2R-02** 固件 Boost slew 恒开 vs sim 仅软启 | ✅ 关闭（功能） | 固件 `app_logic.c:845-852`：`if (soft_gain) duty = slew_u32(..., BOOST_DUTY_SLEW_Q16=328) else duty = target`；Buck `:632-640`：`if (allow_burst) duty = target; else slew_u32(..., BUCK_DUTY_SLEW_Q16=1311)`（`allow_burst` 仅 RUN=1、BUCK_SOFT=0）；Boost `soft_gain = boost_handoff_done ? 0 : 1`（`:1001`）→ RUN/交接后直通。仿真 `sim_system.py:282-291,356-375` 默认 `slew_mode="soft_only"`（`if soft: slew; elif not soft: d=d_cmd`），`"always"` 仅反事实；`sim_eco006.py:78` fixed=`soft_only` / counterfactual=`always`。实测反事实复现 R2R-02（light→25W 56.048 V/6.585 A、guard 0.68 ms、恢复 36.8 ms vs R2 报告 56.05 V/6.59 A）；修复后核心 4/4 PASS（min 63.006–63.281 V、iL 1.699–1.944 A、恢复 11.3/13.2 ms、25W→light iL 1.311/1.473 A、guard 非锁存封波 4.14/4.45 ms）。`test_slew_soft_only`（12 CHECK）：RUN Boost 单拍直达 0.88、回落同拍、BOOST_SOFT 首拍=328/次拍=2×328；RUN Buck 单拍直达 0.95、BUCK_SOFT 首拍=1311/次拍=2×1311 | 唯一残留为文档"10 条"与实际 12 条不符（R3R2-02）；D1–D4 默认模型数值不变（`[D4] all required pass True`） |
| **R2R-03** SKILL/cases 旧数 | ✅ 关闭 | `SKILL.md` 标题/正文 **v0.4**，:25 "v1.5 权威数字：137 器件/73 网/356 引脚、verify 63/63、DRC 0 error/5 warn、BOM v1.5 79 行/211 件 34/34、368 项、Buck 48/48 pass_fc460、Boost 192/192"；`cases/README.md:3,66,96-104` 全 v1.5（137/73/356、63/63、5 warn、79/211、34/34、368、LOFC/slew、last_run.log 已入库、无 zip）；过期串扫描（`scan_stale.txt`）：131/346/59/59/6 warn/175/last_test.log/60R150/1.1 A PTC 等仅出现在历史注/被修正说明中，无现行错误宣称。**frontmatter `version: "0.3.0"` 与 `tests/test_skill.py:27-28` 断言（`0.3.0`+`Skill（v0.3）`）的口径已在 `SKILL.md:8,14,181` 如实说明**（"frontmatter 仅为通过现有断言，交付口径以 v0.4 为准；测试脚本本轮未改"），`Skill（v0.3）` 字串在 :14 以"前版 Skill（v0.3）"存在故断言通过 → 属如实披露、非冒充 | 见 R3R2-05 关于 `test_skill.py:3` 文档串的小项 |
| **R2R-04** Boost `p_inst` 口径说明 | ⚠ **部分** | `firmware/README.md:89` 与 `:227`、`docs/15:97` 已写 `p_inst = Vboost²/22 kΩ（R4 泄放）+ Vout×Iout`（10 k 经 Iout 计入）；**但 `firmware/README.md:102` 仍保留已判错旧句"不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W"，且 :227 指向"差异见 §4 说明"正好落到该错句；量化差（−0.02 W@12 V…+0.26 W@55 V、阈值偏移 −1%…+17%）只写在 `docs/20:83`**，`docs/14` 无该条，`docs/15` 未含量化；`docs/20:83` 却判"docs/15 §4、docs/14、firmware README §4（注记）；✅ 文档关闭" | → **R3R2-03**（MINOR） |
| **R2R-05**（=R2-11）32 未引用宏/双源 | ✅ 意图关闭（计数错） | 披露已落地：`docs/15:107`（"含 32 个未被引用的保留/信息性宏（LUT 优化备用）；生效段为 `APP_*` 与 `*_IMIN/ITGT/ALPHA/…` 补充块，修改前核对引用，见固件 README"）、`firmware/README.md:163-167`、`SKILL.md:71`、`docs/20:84`；`app_logic.h` 仍保留 `#ifndef` 回落与生成值一致（`app_ctrl_params.h` 73 `#define`）。**实测独立计数：73 − 1（include guard）= 72；被 firmware/**.c + .h 引用 48；未引用 24（`BUCK_BURST_*` 3、`BUCK_CC_*` 2、`BOOST_SOFT_KSCALE_*` 2、`BOOST_GUARD_MARGIN_MV`、`BOOST_LIGHT_BURST_HYS_MV`、`BOOST_BURST_{ENTER,EXIT}_{W,MW}` 4、`BOOST_BURST_P{MIN,MAX}_W` 2、`BOOST_LOAD_POWER_TAU_MS`、`CTRL_TS_US`、`PWM_FSW_HZ`、`ADC_OVERSAMPLE`、`POUT_MAX_MW`、`VBOOST_DEFAULT_MV`、`OCP_HW_THRESHOLD_MA`、`IN_FLT_MS`、`BUCK_MIN_PULSE_NS`），非 32** | → R3R2-02（计数） |
| **R2R-06** ISR 除法次数/估算 | ✅ 关闭（1 处小残） | `docs/15:212` "约 6–8 次 64 位软件除法（常规 6 + burst 激活 +2；另 u32 1 次、isqrt 2 次…）估算 25–55 µs（按 6–8 次约 30–70 µs 上修）"；`docs/14:288`、`docs/20:85`、`docs/验收表:70`、`SKILL.md:192`、`README.md:130` 均带"约 6–8 次…30–70 µs 上修"；`firmware/README.md:163-167` 已改 6–8 次但估算仍只写 25–55 µs（未带上修） | 小残列 R3R2-05 |
| **R2R-07** F2 口径分裂 | ✅ 关闭 | BOM v1.5 F2=`2920L200/60GR` C49326266（60 V/2.0 A/4 A trip，2920；备注 60 ℃ 1.32 A、85 ℃≈1.1 A 临界、LOFC）；`hardware/eda/main_power/README.md` 与 `tools/eda/README.md` 已改 v1.5 现状；网络 F2 行=2920L200/60GR/C49326266，PARTTYPE 已换；`ECO-005.md` 作为历史 ECO 保持原文（`docs/20:86` 说明） | ✓ |
| **R2R-08** T1 Lm 口径 | ✅ 关闭 | 统一：AL 3000–5000→理论 Lm 1.2–2.0 mH；**验收 Lm 1.4–2.1 mH**；AL=3000（1.2 mH）优选 AL≥3500 或加绕 21–22 匝。见 `docs/14:65,240,271`、BOM v1.5 T1 行备注、`ORDER_CHECKLIST_v1.5.md:121,134,197`、`docs/20:87`、`docs/11:44,98,199` | ✓ |
| **R2R-09** export JS 硬编码 | ⚠ **未修（已披露）** | `tools/eda/main_power/export_main_power.js:3` `const base = 'D:/work/AI_EDA/hardware/eda/main_power/';`（:4 svgTmp 同）、`tools/eda/case1_555/export_case1.js:2` `const base = 'D:/work/AI_EDA/hardware/eda/case1_555/';`；全仓 grep `AI_EDA_BASE` 仅命中 `ECO-006.md:23`。`docs/20:88`、`docs/验收表:74`、`SKILL.md:196` 已如实标"未修 MINOR"，但 **ECO-006 E6-10 仍写"`export_*.js` 支持 `AI_EDA_BASE` 环境变量/默认相对仓库"作为修复** → 变更权威与仓库不符 | → **R3R2-04**（MINOR） |
| **R2R-10 / R2R-11** docs/14 残句、eda README、verify 注释 | ✅ 关闭（1 注释未改） | `docs/14:106` "初稿目标 fc 80–100 Hz；已被 ECO-003 D3 取代：标称 fc 144.2 Hz…容差 104.1–519.5 Hz"；`:255` E3 行 "v1.1 原文 ADC 50 kHz 中点采样…已被 ECO-005 E5-35 取代：TIM1_CC1 固定相位≈100 kHz…非中点"；"200–300 Hz" 全扫 0 命中；`tools/eda/README.md` 目录已改"main_power/：**已交付 v1.5**…verify_main.py 63/63"；**但 `tools/eda/main_power/verify_main.py:37` 注释仍 `# 42 critical nets`**（`KEY_NETS` 实为 63，`key_nets_checked=63`），而 `docs/20:89` 把"verify_main 注释 42 nets"列为"本轮修正" | → R3R2-05（NIT） |
| **R2R-12** TVS1 主/备料号 | ✅ 关闭（BOM 备注一句过期） | BOM v1.5 TVS1=`SMBJ28A` C178227（Littelfuse）；v1.5 网表 TVS1=`SMBJ28A_C178227`/Supplier `C178227`/Littelfuse（`netlist_diff_v14_v15.json` 记 `old C356769 → new C178227`）；`docs/20:90` "EDA 实产 C178227" 与网表一致。**但 BOM v1.5 TVS1 行备注仍写"EDA 实产编号为 JJW 捷捷微 SMBJ28A C356769"**（与 v1.5 网表矛盾；采购指令"首选 C178227 或 EDA 的 C356769 二选一"无害） | 小残列 R3R2-05 |
| **R2R-13** 其他小项 | ✅ 记录（不阻断） | `test_app_logic.c:718-721` 两条 `CHECK` 仍为同一表达式 `r.out.k_boost_q16 == expected`（R2 已列 NIT）；`firmware/README.md:224-225` OVP 卡高仍"0.2–0.3 s"（`docs/15:247` 已改"Vout≈0.28 s、Vboost 约 0.15 s"）；`docs/14`/`docs/15` 关于 `p_inst` 差异见 R3R2-03 | 非阻断，如实记录 |

**统计（R2R 13 项）**：✅ 关闭 **11**（R2R-01/02/03/05/06/07/08/10-11/12/13 + R2R-04 之外全部；其中 05/06/10-11/12 附更正值）；⚠ 部分/未修已披露 **2**（R2R-04 部分闭合、R2R-09 未修但披露）。

### 2.2 Round 1 R2 编号抽查（R2-08/09/10/12…24；≥10 项）

| 编号 | 判定 | 本次实测证据 |
|---|---|---|
| R2-08 文档口径 | ✅（附 R3R2 更正值） | `scan_stale.py` 全量扫描：docs/14/15/19/20、README、验收表、firmware README 现行正文无旧数；1 V/ms、0.3 A、K×16、±40 mV、"5–6 次除法" 仅在 docs/15:4 "已作废"声明或历史注；`docs/13` 已 v1.5 |
| R2-09 证据入库 | ✅ | 见 R2R-01（`last_run.log` 入库、zip 删除、4 SVG 入库、hal_stub/syntax_check 入库） |
| R2-10 ISR 预算 | ✅ | 同上 R2R-06；R-05 仍列 EVT 必测（README:130、验收表:70） |
| R2-12 guard/burst 基准 | ✅ | `app_logic.c:748` `vbbase = (c->vbref_mv > vbset) ? c->vbref_mv : vbset;` 用于守卫（:751-760）、burst 滞回（:776-781）；`test_app_logic.c` `test_downward_vbset_physical_bleed`（10 CHECK）在列 |
| R2-13 ADC 触发口径 | ✅ | `bsp_adc.h` 含 `100 kHz`/`TIM1_CC1`/"非中点"；`adc.c` 注释与 `docs/15:4` 声明一致；docs/14:35? 现行条目均写 TIM1_CC1 固定相位/5 组 50 µs 窗；旧"中点采样"仅在 docs/14:255 作废注与 docs/15:4 作废清单 |
| R2-14 Vout OVP 包络 | ✅ | `app_logic.h:262-263` `APP_VOUT_OVP_DECAY_RC_TICKS 32000`/`APP_VBOOST_OVP_DECAY_RC_TICKS 32000`（:242-243）；`app_logic.c:331-334` 包络累加衰减；docs/15:125-126,247 写 τ≈3.2 s 与卡高 0.28 s/0.15 s；`test_downward_setpoint_ovp` 7 CHECK |
| R2-15 API/PB13/临界区 | ✅ | `app_control.c:115-116` 取走并清 `req_fault_code`；`:132` `bsp_gpio_fault_in()` OR 进 `bkin_flag`；`:169-171` `app_control_fault` 仅写 `req_fault_code`；`:184-187,194-196,203-206` 步进/范围/联锁（100 mV、10 mA、500 mV）；`test_bsp_logic.c` 88 CHECK 含 PB13/请求码/步进 |
| R2-16 OLED/SAVE/故障码 | ✅ | `app_cmd.c:110-112` `SAVE → ERR NOT_SUPPORTED`；`app_logic.h:57-67` 枚举 0x00–0x08、0x0B、**0x0C**（0x09/0x0A 未编码）；`firmware/README.md:108-124` 故障表与 OLED `FAULT %02X %s` 一致 |
| R2-17 测试质量 | ✅（1 已知弱断言） | `grep "CHECK(.*||"` = 0；`test_app_logic.c:594` `exp==454` 保持；`test_boost_soft_gain` 标签 `APP_BOOST_SOFT_K_MULT(18)`；`test_ps_ctrl_core.c:4` 注明已清死代码；重复 CHECK 见 R2R-13 |
| R2-18 注释/回退值 | ✅ | `app_logic.c:1-26` 文件头含 LOFC（:21-23）与 E6-03 slew（:24-25）、冻结 65V×18、`Vboost²/22k+Vout×Iout`；`grep "Vref+40"` 无现行命中 |
| R2-19 规则数/版本串 | ✅（`rule_check.py:3` 仍 v1.4） | `rule_check.py:7` "规则（23 项）"；`grep "18 项"` 仅 `test_skill.py:30` 否定断言；`rule_check.py:3` docstring 仍"v1.4…基线 v1.3 + ECO-005"、`test_skill.py:3` "Skill v0.3"（见 R3R2-05） |
| R2-20 生成物状态串 | ✅ | `eco003_params.json:3 "status": "v1.5-effective (ECO-006)"`；`sim_report.md:1 "v1.5"`；`eco003_report.md:1 "v1.5 生效"` + ECO-006 对齐注；`app_ctrl_params.h:4 "基线 v1.5…v1.5 生效"` |
| R2-21 硬编码路径 | ⚠（同 R2R-09） | `verify_main.py:26-28`、`gen_bom.py:22`、`gen_fw_params.py:15` 相对自身文件；`run_all.sh:5,8,12` 相对根 + `AI_EDA_PY/AI_EDA_GCC` 覆盖；仅 export JS 硬编码（已披露未修，R3R2-04） |
| R2-22 docs/13 URL | ✅ | `docs/13:17` `<https://github.com/Cc18000/ai-eda-power-agent>`，与 README:5 一致 |
| R2-23 表述冲突 | ✅ | `tools/eda/README.md` 已改 v1.5 已交付；`docs/19:4`；README:22 口径行含 ECO-003…006 |
| R2-24 死代码 | ✅ | `test_ps_ctrl_core.c` 仅 :4 注释提及 `ref_init/ref_biquad`（已清）；`-Werror` 通过、25 checks 不变 |

---

## 3. v1.5 新事实核对

### 3.1 LOFC 0x0C（输出失反馈/保险开路保护）

- **固件代码**：`app_logic.c:408-418 loop_open_cond()`：条件 = (`duty_q16 ≥ APP_LOOP_OPEN_DUTY_Q16` 或 `burst`)，且（若 soft：`vref*100 ≥ vset*APP_LOOP_OPEN_SOFT_VREF_PCT`），且 `vout*2 < vref`；`app_logic.h:67 APP_FLT_LOOP_OPEN = 0x0C`；`:274` `APP_LOOP_OPEN_DUTY_Q16 58982`（0.90）、`:277 APP_LOOP_OPEN_COUNT 50`（5 ms）、`:280 APP_LOOP_OPEN_SOFT_VREF_PCT 90`。调用点：BUCK_SOFT `app_logic.c:1062-1070`（`soft=1, burst=0`，优先于 500 ms `BUCK_FAIL`）、RUN `:1110-1118`（`soft=0, burst=c->buck_burst`）；`enter_state`/条件解除清 `cnt_loop_open`（注释 :395-401、测试断言 30 tick 计数/解除清零）。
- **测试（源码计数）**：`test_lofc_run_12v_1a`（15 CHECK：到达 RUN/稳态无误报/30 tick 计数/解除清零/49 tick 不触发/第 50 tick→0x0C/全关输出/回调与 PB14=0/`LOOP_OPEN` 字符串/OLED `FAULT 0C LOOP_OPEN`/4 行 ≤21 字符/锁存不重复/未放电 RESET 拒绝/RESET 清除重走 INIT）；`test_lofc_other_cases`（20 CHECK：55 V/0.45 A 稳态与触发；BUCK_SOFT 末段 `Vref≥90%` 早于 500 ms；冷启卡 9.58 V 不误报且最终 `BUCK_FAIL`；正常软启；RUN 轻载→1 A 加载；RUN 下调 24→12 V；CC 限流 300 mA/Iout 600 mA；空载 burst 49/50 tick）；合计 **35 CHECK**（非文档所写 31，→ R3R2-02）。
- **文档一致**：`firmware/README.md:94,121,124,133,214`（§4.1 故障表 0x0C 行、OLED 格式、控制位置、上板待办）；`docs/15:79,125-126(表),247`；`docs/14:157,286`；`README.md:20,23,24`；`docs/验收表.md:32`；`SKILL.md:22,101,103`；`docs/20:78`。故障码 0x09/0x0A 保留未编码、0x0B OCP_SW —— 各入口一致。

### 3.2 slew 仅软启期（E6-03）

- 固件：`app_logic.c:845-852`（Boost 仅 `soft_gain=1`，即交接完成前，限 328/100 µs；`soft_gain` 由 `:1001 boost_handoff_done` 决定）；`:632-640`（Buck 仅 `allow_burst=0`，即 BUCK_SOFT，限 1311/100 µs；RUN 直通）。`app_logic.c:24-25` 文件头、`firmware/README.md:104,134,136,215`、`docs/15:99`、`docs/14:185` 描述一致。
- 仿真：`sim_system.py:282-291` 文档化 `slew_mode`（默认 `soft_only`=v1.5 固件策略；`always`=v1.4 反事实，仅 `sim_eco006.py` 使用）；`:356-375` 分支：`always`→每拍限斜率；`not soft`→`d=d_cmd`；`soft`→限斜率。`sim_eco006.py:78` `STRATEGIES=[("fixed","soft_only"),("counterfactual","always")]`；结果与 `eco006_report.md` §1/§2/§3/§4 及 `eco006_results.json`（`core_required_pass True, counterfactual_pass False, extended_all_pass False`）一致。
- 测试：`test_slew_soft_only` 12 CHECK（见 §2.1）；`test_app_logic.c:1012` CC→CV 无扰切换断言注明 RUN 不限制 slew。**结论：三处（固件/仿真/测试）一致，D4 默认模型数值不变。**

### 3.3 TVS6 齐纳（E6-01）

- **网表实测**（独立解析 `Netlist_main_power.net` TVS6 器件块）：`PARTTYPE 1SMA4752A_C48580927`（系统库占位符号）、`Supplier Part C49242706`、`Manufacturer Part 1SMA4752A（PDW 芯格诺）`、`Manufacturer GOODWORK(固得沃克)`、`Supplier Footprint SMA`；网络成员：**`TVS6-1`(=K) ∈ `VIN_U9`**、**`TVS6-2`(=A) ∈ `PGND`**（方向正确）；LCSC 库描述 "稳压值(范围值) 31.3V~34.9V；耗散功率(Pd) 500mW"（占位符号库文本，与 BOM 1 W/34.7 V 的文本差列 R3R2-05）。
- **BOM/清单/文档一致**：`BOM_v1.5.csv` TVS6 单列 `1SMA4752A（33V/1W 齐纳）` C49242706（备选 C55856489/C890093 等，库存 1000）；`BOM_main_power.csv` ↔ BOM v1.5 LCSC 137/137（`verify_main.json bom15_lcsc_match=137`）；`docs/14:5,41,221,243,283`、`docs/19:18,162,221,401`、`docs/验收表.md:23,36,71`、`README.md:20,23`、`hardware/eda/main_power/README.md:17,24,38,104`、`ORDER_CHECKLIST_v1.5.md:16,48,184,236,247`、`SKILL.md:21,25,189`、`docs/20:77` 全部为 1SMA4752A 33 V/1 W 齐纳 / C49242706；SMAJ33A 仅作"已作废/历史"出现（`docs/11:20` 为 ECO-005 历史行、`ORDER:220` 为"原值器件"、`BOM_v1.5_summary:55` 为"变更前"列）。
- **钳位宣称核对（新发现，见 R3R2-01）**：各文档写"浪涌时 `VIN_U9` ≤34.65 V < 78M12 绝对最大 35 V"；该值等于 Vz(máx)=34.65 V（Izt=7.5 mA 规格）的理想钳位。用同一手册的 `Zzt=45 Ω`（max @Izt）线性外推：40 V 输入→38.13 V、45.4 V 输入→41.76 V；即便按 1–3 Ω 的大电流斜率，45.4 V 时 35.11–35.92 V（40 V 时 35.27 V @3 Ω）>35 V。ECO-006 的"40 V 时 I≈0.32 A/P_R9≈2.2 W"是按标称 33 V 算（按 Vz max 34.65 V 为 0.243 A/1.30 W，偏保守）。→ 建议把宣称改为"按 Vz,max 理想钳位"，并把 EVT 缓升/浪涌实测 `VIN_U9≤35 V`（含 Vz 上限件）作为 R-09/该宣称的关闭条件（docs/14:283 已列 EVT 项）。

### 3.4 板框 150×100（E6-07）

`docs/09:116,135`（v1.5 变更行 + 当前需求段）、`docs/12:94,122,139`、`docs/19:61,62,97,364,370,387,406`、`README.md:27,46`、`docs/验收表.md:38,71`、`BOM_v1.5.csv` `PCB1–PCB5`（150×100 mm 4 层 1.6 mm 1 oz，5 片/套）与 `BASE1`（150×100×3 mm）、`ORDER_CHECKLIST_v1.5.md:11,12,103,106,109,163,198`、`BOM_v1.5_summary.md:8,62,63`、`SKILL.md:24,42,155,194`、`hardware/eda/main_power/README.md` 一致；120×90 仅出现在 docs/09:115（v1.4 历史行）、docs/19:61,62,97（说明被取代的原因）、ORDER :103,:198,:225（"勿买"提示）。面积账 ≈11.4k/15k=76%、余量 ≥24% 各处一致。

### 3.5 BOM v1.5 行/件/预算

实测 CSV 79 数据行（含 BOM 表头 1 行共 80 行）、Qty 合计 211；`bom_v1.5_check.json` 34 项 checks 全 True、`problems []`、`budget 257.61–441.23`（cap 500、within True）；EDA 覆盖 137/137；LCSC 真实行 66 + 外购/自绕/DNP 13 行；C99=0；DNP 4 行 30 位；`map.ok true`（`LCSC_MAP_v1.5.json` 137 项，missing/diff 空）。与 `README.md:26`、`docs/验收表.md:35`、`docs/20:42,111`、`SKILL.md:25`、`ORDER_CHECKLIST_v1.5.md:11,12`：§A 175 件 ¥117.01–190.03、§B 25 件 ¥15.60–39.20、§C ¥125–212（A+B+C = ¥257.61–441.23 ✓）；全口径含 PCB ¥100–160 + 运费 ¥40–75 = ¥397.61–676.23（257.61+100+40=397.61；441.23+160+75=676.23 ✓）。

### 3.6 DRC 5 warn / 3.7 关键网 63/63 / 3.8 自检 34/34 & LCSC 137/137

- `drc_summary.json`：`total 5, errors 0, byRule {ATTRMATCHCODE:4, CHECKFLOATPIN:1}`；items：ATTRMATCHCODE 4 项 `nPrimitives` 30+30+30+7=**97**，CHECKFLOATPIN 1 项 `nPrimitives` **29**（样本为脚号）；`verify_main.json drc {"errors":0,"warnings":5,"byRule":{"ATTRMATCHCODE":4,"CHECKFLOATPIN":1}}`。与 README:25、验收表:34,71、docs/20:48、SKILL:25,155 一致；`NETOBJECTONGRID=0`、0 单脚网（`verify_main` 独立解析无单脚网）✓。
- `verify_main.json`：`components 137, nets_total 73, pin_connections 356, expected 356, key_nets_checked 63, key_nets_pass 63, key_net_failures {}, intent_net_diff [], problems [], pass true`；与 README:25、验收表:12,34、docs/20:48、SKILL:155 一致。
- `bom_v1.5_check.json`：`checks` 34 项全 True（`rows 79, total_qty 211, eda_covered 137, eda_uncovered [], c99_count 0, dnp_positions 30, lcsc_filled_rows 66, external_rows 13`）；`lcsc_sync_report.json`：`pass true`，`lcsc_mismatch/mpn_mismatch/value_mismatch/bom15_mismatch/c99_hits_in_bom_main` 全空，`gen_lcsc_sync {total 137, matched 112, replaced_from_lib 15, placeholder_count 10}`；`netlist_diff_v14_v15.json`：`components 137→137, nets 73→73, pins 356→356, semantic_net_diff_count 0, semantic_equal true`；`verify_main bom15_lcsc_match 137 / mismatch []`。

### 3.9 R-12 披露一致性（无夸大"全部 PASS"）

- `ECO-006.md:29`（R-12 全量数值与根因、操作限制、EVT 录波、"不影响 0–1.0 W（burst）/≥1.5 W（CV）稳态及空载↔25 W 核心切换"）；`README.md:25,27,137`；`docs/20:47,81`；`docs/验收表.md:31,70`；`SKILL.md:23,103,189`；`docs/15:99,240,251`；`docs/14:185,280,286`；`cases/README.md:96,106`；`eco006_report.md` §3/§4（明确写"静区工况亦未满足核心判据…FAIL"、"非 ECO-006 E6-03 放行判据"、根因与最小建议）；`system_report.md:111`。
- 数值逐项一致：`51.19 V`（反事实 51.191）、`iL 2.203 A`、`43.9 ms`、`25W→1.2W` `vmax 66.577 V`、guard 抖动 `39.59 ms`（各处写 39.6 ms）、恢复 `430.7 ms`；"修复前后一致/与 slew 无关"与 run_all 两行 fixed/counterfactual 数字吻合。
- 全量回归打印 `RESULT: ALL_PASS` 与 `[ECO-006] ... extended deadband pass False` 并存：`eco006_results.json` 明示 `extended_deadband` 非放行判据、`docs/20:47` 与 `验收表:31` 单列 `R-12` 残余；对权威文档 grep "全部 PASS / 全项 PASS" **0 命中**（`eco003_report.md:3` 的"D1–D4 的历史结论不改"指 D1–D4，不含静区），未发现以 ALL_PASS 掩盖 R-12。

---

## 4. R-12 处置评审（定级：**MINOR，可豁免；附条件**）

**事实（实测复核）**：1.0–1.5 W 为 Boost burst 滞回静区（进 `<1.0 W`、出 `>1.5 W`，`app_logic.h:222,225` `APP_BOOST_BURST_ENTER_MW=1000`/`EXIT_MW=1500`）。由启动/降载进入静区时保持 CV/DCM（不触发 burst），DCM 下维持 65 V 所需占空比 ≈0.42 远低于前馈 `d_ff=1−Vbus/Vref≈0.669`，Type III 积分长期停在负偏置；`1.2 W→25 W` 阶跃需从 ≈0.42 积分到 CCM ≈0.67 → `Vboost` 谷值 **51.19 V**（−21%）、`iL` 峰 **2.203 A**、恢复 43.9 ms；`25 W→1.2 W` → 峰值被守卫钳在 66.577 V（相对 OVP 阈值 env+3 V=68 V 未到、绝对 72 V 未到，无故障）、守卫封波抖动 39.6 ms、恢复 430.7 ms。修复前后（soft_only vs always）数值一致 → 与 E6-03 slew 修复无关，是 ECO-003 静区设计遗留，非 v1.5 回归。

**影响边界（含 R2 未点明的一点）**：
1. 仅在"1.0–1.5 W 稳态（CV/DCM）后阶跃"这一窄带触发；核心路径（burst↔25 W、软启、≥1.5 W CV、0–1.0 W burst）4/4 PASS（min 63.006 V/iL 1.699–1.944 A/≤13.2 ms）。两方向均不触发任何 FAULT/锁存（guard 封波非锁存；Vboost 66.577 V < 相对 68 V/绝对 72 V）。
2. `iL` 峰 2.203 A 为 L2 估算 Isat≈2.5 A 的 88%（>规则 0.8×Isat=2.0 A 余量 10%）；若实测 L2 偏置 Isat 下移（R-11）则余量进一步收窄 → 必须与 R-11 的逐只直流偏置筛选联动。
3. **Vout 相关性**：仿真为 Vboost 侧 65 V 设定；若 Vout 设定 ≳51 V（Buck 需 Vboost ≥ Vout+压差），`1.2 W→25 W` 谷值 51.19 V 期间 Buck 会短时跌落（输出跟随 Vboost 下跌），对 Vout≤50 V 则输出仍稳压。当前操作限制只写"避免 1.0–1.5 W 长时间稳态后直接施加 ≥5 W 阶跃"，未说明与 Vout 有关——建议在限制中补一句（属措辞完善，不改设计）。

**定级理由（为何 MINOR 而非 BLOCKER/MAJOR）**：
- 非 BLOCKER：无首板必败、无锁存/过压过流故障、非 v1.5 新引入、核心切换与稳态全过；仿真为平均模型，谷值/峰值未计实际电容 ESR/寄生，实际由 EVT 确认。
- 非 MAJOR（在本阶段 EVT/赛事样机范围 + 明示操作限制下）：触发条件窄且可由使用限制规避；根因清楚；修复需动控制策略/状态（超出 ECO-006"不改环路零极点/增益调度/输出规格"约束），须走 v1.6 ECO 并重跑全量仿真/主机测试；当前交付已如实披露（R-12 进 ECO-006/README/验收表 §5/SKILL/docs/14/15/20/报告）。**但**：若产品要求覆盖"任意负载阶跃"或 EVT 实测发现谷值更低/iL 超 L2 Isat，则应升级为 MAJOR 并先修 v1.6。

**可接受（豁免）的条件**（全部满足方可在验收表标"接受 R-12"）：
1. 操作限制措辞补全：适用于任意 Vout；注明 Vout ≳51 V 时该阶跃可能出现输出短时跌落；保留"避免 1.0–1.5 W 长时间稳态后直接 ≥5 W 阶跃"。
2. EVT 录波项：Vbus 19.2/21.5 V × Vout 12 V 与 55 V，双向 1.2 W↔25 W 阶跃，测 `Vboost` 谷值/峰值、`iL` 电流探头峰（确认 ≤2.5 A 且 L2 未饱和）、恢复时间；与 R-11 同批做 L2 直流偏置 Isat 抽测（筛选线 Isat≥2.5 A，否则不得把 R-12 视为可豁免边界）。
3. 若阀值/Isat 实测不符 → 立即停用该工况或回 v1.6，不得仅靠文档限制放行。
4. v1.6 排期：`eco006_report.md` §4 的根因与最小建议入 v1.6 待办（不晚于 DVT 前）。

**若负责人决定必须修（最小方案，供 v1.6）**：
- **方案 A（最小改动、推荐）：消除 1.0–1.5 W CV/DCM 死区**——把 burst 进入阈值从 `<1.0 W` 提到 `<1.5 W`（`APP_BOOST_BURST_ENTER_MW 1000→1500`，或 `<1600` 给回差；`app_logic.h:222`/同步 sim 的 `p_enter`），使静区在 burst 内（pulse-skip，无负积分偏置）；退出仍 `>1.5 W`，现有退出路径已 `ps_biquad_reset(&c->boost_v)`（`app_logic.c:770-774`）→ 阶跃时从零状态 + 前馈起步，行为与已 PASS 的 light→25 W 同构。代价：1.0–1.5 W 稳态 Vboost 纹波变为 ±0.3 V（经 Buck 后约 3 mV 增量，参考 `[ripple]`）；需 ECO 复核 D4/D1 与 1.0–1.5 W 纹波，改 `sim_eco006.py` 后扩展两工况应 PASS，并补主机断言（1.2 W 稳态处于 burst、1.2→25 W 不触发 `LOOP_OPEN`）。
- **方案 B：CV-DCM→CCM 无扰复位**——在 `boost_control()` CV 路径检测 `p_est` 上穿 1.5 W（或 `d_ff − raw > 0.15` 且 `p_est` 上升）时，`ps_biquad_reset(&c->boost_v)` 并按前馈/CCM 额定占空比预置（bumpless bias ≈ `d_ff`）；对 `25 W→1.2 W` 方向同理在 `p_est` 下穿 1.5 W 时限幅积分预置。改动比 A 大、需仿真验证两方向，且要防误触发。
- 验证：改后 `python tools/sim/sim_eco006.py` 扩展两工况 PASS（`1.2W→25W` vmin ≥58 V、iLpk <2.0 A、恢复 ≤20 ms；`25W→1.2W` 恢复 ≤100 ms），`run_all.sh` 保持 ALL_PASS，D1–D4 数值不变。

---

## 5. 新发现问题（R3R2）

### [MINOR] R3R2-01 TVS6 钳位宣称"浪涌时 VIN_U9 ≤34.65 V"仅在理想恒定 Vz 下成立，未计齐纳动态电阻；最坏角余量仅 0.35 V

- **证据**
  - 宣称：`docs/14:41,221,243`、`docs/19:221`、`docs/验收表.md:23,70`、`README.md:20,134`、`ECO-006.md:14`、`docs/20:77` 均写"浪涌时 `VIN_U9 ≤34.65 V` < 78M12 绝对最大 35 V"；同处列 `Zzt 45 Ω`（`docs/14:41`）。
  - 源器件：网表 TVS6 `1SMA4752A`（C49242706）`Vz 31.3–34.7 V`（BOM 行写 `Zzt 45Ω、Pd 1W`；BOM 备选列 ZT C55856489 标 `31.3–34.9 V`）。
  - 自算（`tmp_R3_2`，Vz0=34.65 V@Izt 7.5 mA、R9=22 Ω）：Rz=0 → 40 V 输入 34.65 V/0.243 A/P_R9 1.30 W，45.4 V（TVS1 Vc）→ 34.65 V/0.489 A/P_R9 5.25 W/P_zener 16.9 W；**Rz=1 Ω → 45.4 V 时 35.11 V**；Rz=3 Ω → 40 V 时 35.27 V、45.4 V 时 35.92 V；Rz=45 Ω（手册 Zzt max）→ 40 V 时 38.13 V、45.4 V 时 41.76 V。即 34.65 V 是"Izt 点 Vz 上限"的理想钳位，不是含动态电阻的钳位上界；`40 V 时 I≈0.32 A、P_R9≈2.2 W` 是按标称 33 V 算（按 34.65 V 为 0.243 A/1.30 W）。
- **影响**：R2-1-01 的修复方向正确（SMAJ33A Vbr 36.7–40.6 V 已换掉；TVS6 1=K→VIN_U9、2=A→PGND ✓；LCSC/EDA/BOM 一致 ✓）；但"≤34.65 V"作为**设计保证**证据不足，最坏 Vz 角仅 0.35 V 余量，实际浪涌钳位可能略超 35 V。属保护裕度/表述问题，非首板必败；EVT 缓升过压（26.4→45 V）已列入 docs/14:283，是最终裁决。
- **建议**：(a) 文案改为"按 Vz,max 理想钳位 ≤34.65 V（未计动态电阻/温度；Zzt=45 Ω max@Izt 为小信号规格）"，EVT 必测 `VIN_U9 ≤35 V`（含 Vz 上限件；缓升 + 浪涌）；(b) 若 R3-1/负责人要求最坏角含动态电阻也 ≤35 V，则应换更低 Vz 档（如 30 V 级）或加大 R9 并复算最小输入余量（VIN_U9(min)≈21.4 V ≫ 78M12 最低 14 V，有加大空间），回 ECO；本评审不改设计，电气定级请 R3-1 会签。

### [MINOR] R3R2-02 测试断言与未引用参数的统计口径多处与源码不符：LOFC "31 条"实为 35、slew "10 条"实为 12、未引用宏"32 个"实为 24

- **证据（源码实测）**
  - `test_app_logic.c`：`test_lofc_run_12v_1a`（:1167 起）= **15** CHECK；`test_lofc_other_cases`（:1241 起）= **20** CHECK；`test_slew_soft_only`（:1333 起）= **12** CHECK；合计新增 47 = 255 − 208 ✓（`count_lofc.txt`）。逐函数列 `CHECK(` 合计 255（与运行输出 `== 255 checks ==` 一致）。
  - 文档写"31/10/+31+10+6"：`docs/14:157`（"255 项含 31 条 LOFC 断言"）、`docs/15:79,99,199,238`（"新增 31 条断言"/"10 条断言"/"+E6-02 LOFC 31 条、+E6-03 slew 10 条、适配 6"）、`docs/20:44,78,81,128`、`docs/验收表.md:31,32`、`SKILL.md:100,101`、`cases/README.md:104`、`ECO-006.md:16`（E6-03 "`test_slew_soft_only` 10 条断言"）。
  - `app_ctrl_params.h`：`#define` 共 73（含 include guard `APP_CTRL_PARAMS_H`）；被 `firmware/**/*.c` + `firmware/**/*.h`（含 app_logic.h）引用 48；**未引用 24**（清单：`CTRL_TS_US, PWM_FSW_HZ, ADC_OVERSAMPLE, POUT_MAX_MW, VBOOST_DEFAULT_MV, OCP_HW_THRESHOLD_MA, IN_FLT_MS, BUCK_MIN_PULSE_NS, BUCK_BURST_HYS_MV, BUCK_BURST_ENTER_MA, BUCK_BURST_EXIT_MA, BUCK_CC_KP_Q16, BUCK_CC_KI_TS_Q16, BOOST_SOFT_KSCALE_X, BOOST_SOFT_KSCALE_Q16, BOOST_GUARD_MARGIN_MV, BOOST_LIGHT_BURST_HYS_MV, BOOST_BURST_ENTER_W, BOOST_BURST_EXIT_W, BOOST_BURST_ENTER_MW, BOOST_BURST_EXIT_MW, BOOST_BURST_PMIN_W, BOOST_BURST_PMAX_W, BOOST_LOAD_POWER_TAU_MS`）；按"仅 .c + app_logic.h"口径同为 24。文档写"32 个"：`docs/15:107`、`firmware/README.md:167`、`SKILL.md:71`、`docs/20:84`、`ECO-006.md:23`。
- **影响**：不改变测试总数（255/368）与双源披露结论，但属"数字来自源文件"不成立；验收/评委按 31/10/32 复核会对不上（且 208+31+10+6 的拆分在源码里无对应）。
- **建议**：统一改为 **LOFC 35（15+20）、slew 12、未引用宏 24**（或只写总数 + 新增 47，不写拆分）；同步上述 12 处文件以上 13 处；ECO-006 增补修订注。

### [MINOR] R3R2-03 R2R-04（`p_inst` 口径）未真正闭合：`firmware/README.md:102` 仍保留已判错旧句，`docs/20:83` 误标"文档关闭"

- **证据**
  - `firmware/README.md:102`："Boost `p_inst` 的 Buck 效率按 ≈1 近似（**不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W**）；与 sim `vo²/rtot` 的差异列为 EVT 复核项。"——这正是 R2R-04 判定"两处错误"的原文（10 k 预负载已经 Iout 计入；0.02 W 仅 ≈14 V 成立）。
  - 同文件 `:89` 与 `:227` 已是 `p_inst = Vboost²/22 kΩ（R4 泄放）+ Vout×Iout`，且 `:227` 写"（Buck 效率/10 k 预负载差异见 §4 说明）"，所指 §4 的 `:102` 恰为错句 → **文件内自相矛盾**。
  - 量化差（`P_R5 − P_buck_loss ≈ −0.02 W@12 V … +0.26 W@55 V`；1.0/1.5 W 阈值相对偏移 −1%…+17%；不改变 D4 结论）只出现在 `docs/20:83`；`docs/15:97` 只有公式无量化；`docs/14` 无 p_inst 条目。`docs/20:83` 却写"docs/15 §4、docs/14、firmware README §4（注记）；✅ 文档关闭"。
- **影响**：FIRMWARE README 是固件口径权威入口，读者按 :227 跳转仍读到已判错的"未计入 10 k"表述；R2R-04 的关闭证据不实（仅部分完成）。不翻 D4 结论（阈值结论对所有口径成立）。
- **建议**：把 `firmware/README.md:102` 改为"Buck 效率按 ≈1 近似（10 k 预负载经 Iout 已计入）；与 sim `vo²/rtot` 差 = P_R5 − P_buck_loss ≈ −0.02 W@12 V…+0.26 W@55 V（1.0/1.5 W 阈值偏移 −1%…+17%，不改 D4 结论；EVT 复核阈值）"，在 `docs/15` §4/§4.2 补同一句量化，`docs/20:83` 据实修正或注明"docs/14 不适用"。

### [MINOR] R3R2-04 ECO-006 验证列两处交付物与仓库不符：E6-10 `export_*.js` 未实现 `AI_EDA_BASE`/相对路径；E6-06 `sourcing_v1.5` 不存在

- **证据**
  - `ECO-006.md:23`（E6-10 修复列）："…`export_*.js` 支持 `AI_EDA_BASE` 环境变量/默认相对仓库…"；实测 `tools/eda/main_power/export_main_power.js:3-4`、`tools/eda/case1_555/export_case1.js:2` 仍 `const base = 'D:/work/AI_EDA/...'`，全仓 `AI_EDA_BASE` 仅命中 `ECO-006.md:23`；`docs/20:88`、`docs/验收表.md:74`、`SKILL.md:196` 已如实标"未修 MINOR"（与 ECO 的"修复"矛盾）。`docs/20:88` 记"不在文档 Agent 可写范围；ECO-006 E6-10 记录为脚本侧整改项"——但 E6-10 表中并无"未实施"标注。
  - `ECO-006.md:19`（E6-06 验证列）："`sourcing_v1.5` 记录检索日期/库存/规格；BOM 行备选列/备注"；实测 `hardware/bom/` 仅 `sourcing_v1.4.{md,json}`（0 次命中 `C3775356/C430453/C49242706`，`C89632` 1 次），README:52 仍指向 `sourcing_v1.4.*`；新料寻源/库存/备选依据在 BOM v1.5 备注（C8 库存 108,710+ MIN 5；C_DC 现货 50+50 MOQ 1、备选 C3774618/C3772207；J1P/J2P 同系列配对、库存以下单页为准、备选 C395732；TVS6 库存 1000、备选 C55856489 等）与 `ORDER_CHECKLIST_v1.5.md` §E:183-188 ✓，但无 `sourcing_v1.5` 文件。
- **影响**：不阻断（数据可查、行为已披露）；但"ECO-006 变更权威"的验证列与实际仓库/文档不一致，按 ECO 复核会误以为两处已交付。
- **建议**：ECO-006 增补修订注（E6-10 标"未实施，转脚本整改项（R2R-09）；`AI_EDA_BASE` 支持待做"；E6-06 验证列改"记录于 BOM v1.5 备注 + `ORDER_CHECKLIST_v1.5.md` §E"或补一页 `hardware/bom/sourcing_v1.5.md` 汇总 4 个新料（C49242706/C89632/C3775356/C430453）的 2026-12-19 检索日期/库存/规格/备选）；或直接实现 export JS 的 `AI_EDA_BASE`（5 行改动，但需本机 EDA 重跑验证，非必须）。

### [NIT] R3R2-05 零散残留（不阻断；建议随同批文档勘误）

1. `tools/eda/main_power/verify_main.py:37` 注释仍 `# 42 critical nets`（`KEY_NETS` 实为 63；`verify_main.json key_nets_checked=63`）；`docs/20:89` 把"verify_main 注释 42 nets"列入"本轮修正"但实际未改 → 改 63 或删数字，并修正 docs/20 表述。
2. `hardware/bom/BOM_v1.5.csv` TVS1 行备注仍写"EDA 实产编号为 JJW 捷捷微 SMBJ28A C356769"；v1.5 网表 TVS1=`SMBJ28A_C178227`/Supplier `C178227`/Littelfuse（`netlist_diff_v14_v15.json`：`old C356769 → new C178227`），`docs/20:90` 也写"EDA 实产 C178227" → 备注应改"EDA v1.5 实产 C178227（C356769 为 v1.4 旧件/仅作同规格备选）"（采购指令"首选 C178227 或 C356769 二选一"无害）。
3. `tools/skill/power-design-skill/scripts/rule_check.py:3` docstring 仍"v1.4 设计规则校验器（…基线 v1.3 + ECO-005）"（v1.5 规则数/内容未变，可写"v1.5（规则沿用 v1.4）"）；`tests/test_skill.py:3` 仍"Skill v0.3 单元测试"（与 `SKILL.md:8,14,181` 兼容注一致、断言 0.3.0 所必需，可保留但建议注明）。
4. `firmware/README.md:163-167` 除法次数已改 6–8 次但估算仍只写"25–55 µs"（未带 `docs/15:212`/`README.md:130` 的"按 6–8 次约 30–70 µs 上修"）；`:224-225` OVP 卡高仍"0.2–0.3 s"（`docs/15:247` 已改 Vout≈0.28 s/Vboost≈0.15 s；R2R-13 已列非阻断）。
5. `tools/test/test_app_logic.c:718-721` 两条 `CHECK` 仍为同一表达式 `r.out.k_boost_q16 == expected`（R2R-13 已记录的非阻断弱断言）。
6. TVS6 EDA 占位符号 `1SMA4752A_C48580927` 的库描述文本为"稳压值(范围值):31.3V~34.9V;耗散功率(Pd):500mW;"、Manufacturer "GOODWORK(固得沃克)"，与 BOM v1.5 "31.3–34.7 V、Pd 1 W、PDW 芯格诺"文本不一致（Supplier Part/LCSC=C49242706 与引脚 1=K/2=A 正确；属 E6-04 的 10 位占位符号之一，PCB 锁封时按 C49242706 规格书统一，并在 docs/19/README 注明占位库文本不作准）。

---

## 6. 过期 / 不一致清单（file:line → 应改）

| 文件:行 | 现写 | 应为（源头） |
|---|---|---|
| `docs/14:157` | "主机测试 255 项含 **31 条** LOFC 断言" | 35 条（`test_lofc_run_12v_1a` 15 + `test_lofc_other_cases` 20） |
| `docs/15:79,199,238` | "新增 **31 条**断言"；"255 checks（…+E6-02 LOFC **31** 条、+E6-03 slew **10** 条、适配 6）"；"LOFC **31** 条断言、slew **10** 条断言" | LOFC **35**、slew **12**；新增合计 47（去掉无源码依据的"适配 6"拆分） |
| `docs/15:99` | "`test_slew_soft_only` **10 条**断言" | 12 条 |
| `docs/20:44` | "app_logic 255（原 208；+LOFC 31、+slew 10、适配 6）" | 35 / 12 / 47（208+35+12） |
| `docs/20:78,81,128` | "31 条 LOFC 断言"；"`test_slew_soft_only` 10 条断言"；"LOFC 主机测试 31 条边界" | 35 / 12 / 35 |
| `docs/验收表.md:31,32` | "`test_slew_soft_only` 10 条断言"；"`test_app_logic.c` **31 条断言**" | 12 / 35 |
| `SKILL.md:100,101` | "10 断言"；"**31 条断言**" | 12 / 35 |
| `cases/README.md:104` | "LOFC 0x0C 31 条断言 + slew 10 条断言" | 35 + 12 |
| `ECO-006.md:16` | "`test_slew_soft_only` 10 条断言" | 12 条（并增补 R3R2-02/04 修订注） |
| `docs/15:107`、`firmware/README.md:167`、`SKILL.md:71`、`docs/20:84`、`ECO-006.md:23` | "32 个未引用/保留/信息性宏" | **24** 个（73 `#define` − 1 guard − 48 引用；清单见 R3R2-02） |
| `firmware/README.md:102` | "不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W" | 10 k 预负载经 Iout 已计入；差 = P_R5 − P_buck_loss ≈ −0.02 W@12 V…+0.26 W@55 V（阈值偏移 −1%…+17%，不改 D4 结论） |
| `docs/15:97`（§4） | 只有 `p_inst` 公式 | 补 R2R-04 量化差一句（现仅在 docs/20:83） |
| `docs/20:83` | "docs/15 §4、docs/14、firmware README §4（注记）；✅ 文档关闭" | 据实：docs/15 与 firmware README 需按上两条修正（docs/14 无该条）；关闭状态改"部分" |
| `ECO-006.md:23`（E6-10） | "`export_*.js` 支持 `AI_EDA_BASE` 环境变量/默认相对仓库" | 未实施（两个 export JS 仍硬编码 `D:/work/AI_EDA`；docs/20:88/验收表:74/SKILL:196 已标未修）→ 加"未实施/整改项"修订注 |
| `ECO-006.md:19`（E6-06） | "`sourcing_v1.5` 记录检索日期/库存/规格" | 仓库无 sourcing_v1.5（仅 sourcing_v1.4.*）；记录位置为 BOM v1.5 备注 + ORDER_CHECKLIST_v1.5 §E:183-188，或补文件 |
| `docs/20:89` | "本轮修正：…verify_main 注释 42 nets" | `verify_main.py:37` 仍 42（应 63）；改注释或修正 docs/20 |
| `tools/eda/main_power/verify_main.py:37` | `# 42 critical nets;` | 63（`KEY_NETS` 条数） |
| `BOM_v1.5.csv` TVS1 行备注 | "EDA 实产编号为 JJW … C356769" | EDA v1.5 实产 `SMBJ28A_C178227`/C178227（Littelfuse）；C356769 为 v1.4 旧件 |
| `rule_check.py:3`、`test_skill.py:3` | "v1.4 设计规则校验器…"；"Skill v0.3 单元测试" | 可改"v1.5（规则沿用 v1.4）"；test_skill 注明"断言 frontmatter 0.3.0 以兼容 SKILL v0.4 交付口径" |
| `firmware/README.md:167`、`:224-225` | 估算"25–55 µs"；OVP 卡高"0.2–0.3 s" | 补"按 6–8 次约 30–70 µs 上修"；卡高 Vout≈0.28 s/Vboost≈0.15 s（与 docs/15:247 一致）或注明为包络量级 |
| `docs/14:41,221,243`、`docs/19:221`、`验收表:23,70`、`README:20,134`、`ECO-006:14`、`docs/20:77` | "浪涌时 VIN_U9 ≤34.65 V" | "按 Vz,max 理想钳位 ≤34.65 V（未计动态电阻；Zzt 45 Ω max@Izt）；EVT 实测 ≤35 V（含 Vz 上限件）为准"（见 R3R2-01） |

---

## 7. 终审意见

### **SIGN-OFF WITH CONDITIONS（带条件通过；可打 tag `order-ready-v1.5`，条件 1–3 的文档/注记修订须在打 tag 的同批文档 commit 或 tag 注记中完成）**

**通过依据**

1. **全量回归实测通过且可复现**：`bash tools/test/run_all.sh` → exit 0、`ALL_PASS`、65.7 s；calc 7、rule 23/23、Skill 8、BOM v1.2/1.3/1.4/1.5（v1.5 79 行/211 件/137 覆盖/66+13/C99=0/DNP 4/30/34/34/¥257.61–441.23）、core 25 + app_logic 255 + bsp_logic 88 = **368**、syntax PASS、sim_loops 65/65 + 13/13、预充/包络、D1–D4、容差 Buck 48（8 角 `pass_fc460`）/Boost 192、Vbus 复核（最坏 iLpk 1.87 A）、ECO-006 核心 4/4 PASS/反事实 2/4 FAIL/静区 R-12 如实 FAIL —— 与 README/验收表/docs/20/ECO-006 宣称**逐项一致**。运行前后 `git status --short` 干净、10 个关键产物 sha256 不变、`ut_*` 不污染、`last_run.log` 已入库且与本次实测逐字节一致。
2. **Round 2 三份报告的 MAJOR 全部闭环**：R2R-01（log 入库 + 无 zip + 干净克隆 verify 逐字节一致）、R2R-02（slew 仅软启，固件/仿真/测试三处一致，反事实复现 56.048 V/6.585 A、修复后 4/4）、R2R-03（SKILL v0.4/cases v1.5 旧数清零，0.3.0 兼容口径如实披露）；R2R-04 部分（R3R2-03）、R2R-09 未修但如实披露（R3R2-04）；其余 R2-08/09/10/12–24 抽查 16 项全部有据。
3. **v1.5 新事实核对一致**：LOFC 0x0C（代码/故障表/文档/测试名与 35 条断言）、slew 仅软启（代码/测试/仿真）、TVS6 齐纳（网表方向/LCSC/BOM/docs 一致；钳位宣称按 R3R2-01 收紧）、板框 150×100（docs/09/12/19/BOM/清单）、BOM 行/件/预算、DRC 5 warn（97 件 + 29 脚）、关键网 63/63、自检 34/34、LCSC 137/137、R-12 如实披露无"全部 PASS"夸大。
4. **R-12 处置可接受**：定为 **MINOR 残余（可豁免）**，附 §4 条件（操作限制补全 Vout 相关性；EVT 双向录波 + L2 Isat 抽测；超限即停用/回 v1.6；v1.6 排期，最小方案 A：`APP_BOOST_BURST_ENTER_MW 1000→1500` 消除 CV/DCM 死区，或方案 B 无扰复位）。

**条件（Conditions）**

1. **R3R2-02（MINOR）**：把"LOFC 31 条 / slew 10 条 / +31+10+6 / 32 个未引用宏"统一更正为 **35（15+20）/ 12 / 47 / 24**（同步 §6 表所列 `docs/14/15/20`、`验收表`、`SKILL.md`、`cases/README.md`、`ECO-006.md`、`firmware/README.md`）。
2. **R3R2-03（MINOR）**：修正 `firmware/README.md:102` 的 `p_inst` 旧句并补量化差（docs/15 §4 同补）；`docs/20:83` 据实改"部分/已修"。
3. **R3R2-04（MINOR）**：`ECO-006` 加修订注——E6-10 的 `AI_EDA_BASE`/相对路径未实施（并入 R2R-09 脚本整改项），E6-06 的 `sourcing_v1.5` 改为"记录于 BOM v1.5 备注 + ORDER §E"或补该文件。
4. **R3R2-01（MINOR，与 R3-1 会签）**：TVS6 "≤34.65 V" 宣称改为"按 Vz,max 理想钳位（未计动态电阻）"；EVT 缓升/浪涌实测 `VIN_U9≤35 V`（含 Vz 上限件）列为 R-09 关闭条件；若 R3-1 要求含动态电阻满足 ≤35 V，则按 R9/Vz 档复算回 ECO（不得凭理想钳位模型签"已满足"）。
5. **R3R2-05（NIT）**：建议同批修正（`verify_main.py:37` 42→63、BOM TVS1 备注 C178227、`rule_check.py:3`/`test_skill.py:3` 版本串、`firmware/README.md:167,224-225`、TVS6 占位符号描述注记）；不阻断 tag。
6. **R-12（MINOR 豁免条件）**：按 §4 四条执行（限制措辞补 Vout 相关性；EVT 1.2 W↔25 W 双向录波 + L2 偏置 Isat≥2.5 A 抽测；不符即停用/回 v1.6；v1.6 待办）。
7. **不得视为已完成/未签核范围（如实保留）**：PCB 布局布线/DRC/DFM/Gerber（R-07，板框 150×100 已定但未布局）；ARM 真实 STM32CubeF1 HAL 编译（R-06）；全部 EVT 实测项；**R1-13 残余**（Q6 D-S 短路且负载 <F2 Ihold 时输出 ≈Vboost，由固件 200 µs OVP + F2 兜底）须由负责人书面确认接受或追加硬件 OVP（本评审不代为接受）；案例 3 `Iout 0.5A` OCP 规则失败处置（重定 RP1/Rsh/INA240 或 ECO 豁免）；§E 下单前复核（C_DC Irms 规格书截图、J1/J2 到料试插、F2 限环温 ≤60 ℃、T1 Lm 口径、库存/MOQ 以下单页为准）。`order-ready-v1.5` 仅代表"BOM v1.5 器件可条件下单 + 设计可进 PCB/EVT 阶段"，不代表可直接投板或已实测。

**证据索引（本评审产物）**：`.workbuddy/overnight/tmp_R3_2/`（`run_all.log`、`run_all_summary.txt`、`hash_before.txt`/`hash_after.txt`、`clone/`、`verify_diff.txt`、`scan_stale.py`/`scan_stale.txt`、`scan_counts.py`/`scan_counts.txt`、`check2.py`/`check2.txt`、`check3.py`/`check3.txt`、`check4.py`/`check4.txt`、`count_lofc.py`/`count_lofc.txt`、`dump_json.py`）；摘要 `.workbuddy/overnight/reviewer-R3-2.md`。

（本评审只读项目文件，未改任何代码/文档/工程文件，未执行 git commit；仅写本文件、`.workbuddy/overnight/reviewer-R3-2.md`、`tmp_R3_2/` 临时产物并更新心跳。）
