# Round 2 独立复审 · R2-2（计算 / 仿真 / 固件 / 文档一致性与证据）

| 项 | 内容 |
|---|---|
| 角色 | Round 2 独立复审员 R2-2（计算/仿真/固件/文档一致性与证据） |
| 被审基线 | HEAD `00f5992`（v1.4；`d1d6fd1` ECO-005 实施 + `00f5992` 文档对齐）；基线说明见 `docs/ECO/ECO-005.md`、`docs/20-v1.4评审关闭与下单前状态.md` |
| 日期 | 2026-12-19 |
| 方法 | 只读审查 + 在 `.workbuddy/overnight/tmp_RR2/` 内复跑（临时副本/临时脚本）；**未修改任何代码/文档/工程文件**；仅写本文件和 `.workbuddy/overnight/reviewer-R2-2.md`、更新心跳 |
| 工具 | Python `D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe`；gcc `D:/tool/soft/mingw64/mingw64/bin/gcc.exe`；Git Bash |
| 参照 | `docs/review/round1-R2.md`、`docs/ECO/ECO-005.md`、`docs/20-v1.4评审关闭与下单前状态.md`、`docs/验收表.md`、`README.md`、`firmware/README.md`、`tools/skill/power-design-skill/SKILL.md` |

---

## 0. 执行命令与实测结果

| # | 命令 | 实测结果 | 备注 |
|---|---|---|---|
| 1 | `bash tools/test/run_all.sh`（输出存 `.workbuddy/overnight/tmp_RR2/run_all.log`，466 行） | **退出码 0，`RESULT: ALL_PASS`，耗时 43.5 s**（`date +%s%N`：43 489 ms；首跑同为 exit 0） | 逐段见 §1 |
| 2 | 运行前后 `git status --short`、`sha256sum` | 运行前后 `git status --short` **均为空**；`firmware/app/app_ctrl_params.h`=`fe0bf43b…`、`tools/sim/out/sim_report.md`=`fa090db8…`、`eco003_report.md`=`1096d9a5…`、`tools/test/last_run.log`=`d7e05332…` **全部不变** | **`run_all.sh` 不写 `last_run.log`**（全脚本无该文件重定向）→ 不会每次跑脏；但反过来日志是手工快照（与本次实测归一化后仅差 `Ran 8 tests in 0.020s` vs `0.013s`），见 R2R-01 |
| 3 | `git status --ignored` | `ut_*`（6 个）均被 `.gitignore` 末行忽略、不污染；`build/`、`Schematic_main_power_svg.zip`、`tools/test/last_run.log`、`.workbuddy/` 为 `!!`（被忽略） | `tools/test/last_run.log` 虽在 `tools/test/` 但 **未入库**，见 R2R-01 |
| 4 | `git ls-files tools/test` | `hal_stub/hal_stub.c`、`hal_stub/stm32f1xx_hal.h`、`run_all.sh`、`syntax_check.sh`、`test_app_logic.c`、`test_bsp_logic.c`、`test_ps_ctrl_core.c`；**无 `last_run.log`** | `.gitignore:11 *.log` 无 `!tools/test/last_run.log` 例外 |
| 5 | `change_spec.py --change Vout_max=36 --tag case3_vout_36V --outroot tmp/cases_vout`；`--change Iout_max=0.5 … --outroot tmp/cases_iout` | 两变体 exit 0；生成 `impact.json`/`impact.md` 与入库 `cases/case3_*` **逐字节相同**；vout `rule_pass=23/23, rule_failures=[]`；iout `rule_pass=22/23, rule_failures=[{"rule":"OCP in [1.05,1.35]*Iout","value":1.16,…}]` | `git status --short` 仍为空 |
| 6 | 负向实验：注释掉 `bsp_adc.c:73` 的 `__HAL_LINKDMA` 后用 `tools/test/hal_stub` 重编 `test_bsp_logic.c`（临时副本 `tmp_RR2/bsp_adc_nolink.c`） | `[FAIL] E5-27: ADC handle DMA_Handle 已链接（__HAL_LINKDMA）后再 HAL_ADC_Start_DMA，非空且指向 s_hdma_adc1`，`== 88 checks, 1 failed ==`，exit 1 | 证明桩**确实能暴露** R2-01 类缺陷（`hal_stub.c` `HAL_ADC_Start_DMA` 检查 `h->DMA_Handle==NULL`/`!=g_stub_dma_last` 并返回错误） |
| 7 | D1 固件等价变体仿真（`tmp_RR2/d1_fw_variant.py`，monkey-patch `sim_buck_eco`：初始 `mode="cv"`，仅在 `vref≥vset` 且 `i_load_est<40mA` 进 burst） | 1/5/12/36/55 V：过冲差 −0.1…+2.6 mV、回稳差 −10.7…−0.4 ms、纹波差 −5.0…0 mV（36 V 84.2→79.3）；全部满足限值 | 见 §3.1 |
| 8 | Boost 常开 slew 变体仿真（`tmp_RR2/boost_slew_test.py`：把 `sim_boost_eco` 的 `if not soft: d=d_cmd else: slew` 改为"恒 slew 0.005/tick"，即固件 `app_logic.c:807` 行为） | **light→6.5 W**（@250 ms）：稳态前最低 64.489→**62.897 V**、峰 65.146→**66.566 V**（触碰 66.5 V 守卫）；**light→25 W**：最低 63.281→**56.048 V**、iL 峰 1.70→**6.59 A**（> L2 Isat 2.5 A） | 见 R2R-02 |
| 9 | Buck 常开 slew 变体（`tmp_RR2/buck_slew_test.py`：cv 模式加 ±0.02/tick 限速） | 12 V 模式切换：no-load→0.1 A 最大偏差 0.548→0.636 V（仍 PASS）；0.1 A→no-load 0.032→0.033 V | Buck 影响小 |
| 10 | JSON/CSV/网表脚本核对（`verify_main.json`、`drc_summary.json`、`bom_v1.4_check.json`、`BOM_v1.4.csv`、`_hdr`） | 见 §5；`nets` 单脚网 `[]`；J3 只有 `3V3`/`GND`；`ATTRMATCHCODE` 30+30+29=89 件、`CHECKFLOATPIN` 1 组 29 脚；BOM 78 行 qty 和 211 | — |

---

## 1. 全量回归真实性与宣称核对（`run_all.log`）

| 段 | run_all 实测（本次） | 宣称（docs/20、验收表、README） | 判定 |
|---|---|---|---|
| 计算内核 + 单测 | `power_calc.py` 输出完整表（D_eff 0.9480、Vbus 19.76/21.65/23.55、OCP 1.160 A、损耗 6.66 W/η 0.790、Iin 1.32/1.44 A）；`Ran 7 tests … OK` | calc 7/7 | ✓ |
| 规则 | `rule_check: 23/23 PASS`（23 条全 `[PASS]`） | 23/23 | ✓ |
| Skill 单测 | `Ran 8 tests … OK` | Skill 8/8 | ✓ |
| BOM 自检 | v1.2 `rows=76 pass=True locked=65 warnings=3`；v1.3 `rows=63 qty=155 pass=True eda=131/131 lcsc_filled=59 lcsc_missing=4 checks=20/20 warnings=6`；**v1.4 `rows=78 qty=211 pass=True eda=137/137 lcsc_rows=65 ext_rows=13 c99=0 dnp_rows=4 dnp_pos=30 checks=35/35 budget=242.18-414.64 cap=500 within=True warnings=19`** | v1.2/v1.3 历史 + v1.4 78/211/137/65+13/C99=0/DNP 4/30/35/242.18–414.64 | ✓（v1.4 `warnings=19` 为外购/自绕/非 LCSC 提示，文档未逐一列，但 `pass=True`） |
| `gen_fw_params.py` | 重写 `app_ctrl_params.h`，前后 hash 不变 | 生成物稳定 | ✓ |
| core 主机测试 | `25 checks, 0 failed`（`-Wall -Wextra -Werror` 编过） | 25 | ✓ |
| app_logic 主机测试 | `208 checks, 0 failed` | 208 | ✓ |
| bsp/cmd/control/adc 主机测试 | `88 checks, 0 failed`（hal_stub 非真实 HAL） | 88 | ✓ |
| 语法检查 | `syntax_check: PASS (非真实 HAL，仅语法检查)` | PASS（标注非真实 HAL） | ✓（真实 HAL 编译仍为 R-06） |
| `sim_loops.py` | `Bode pass 65/65; Step pass 13/13` | 65/65 + 13/13 | ✓ |
| `sim_system.py` D1 | `[D1] no-load pass True cases 5`：OS 39.5–45.6 mV、回稳 2.8–108.0 ms、pp 69.5–84.2 mVpp（1V 69.5、5V 71.6、12V 74.6、36V 84.2、55V 82.0）；quant12 74.6 vs 74.4；loaded 3/3 | D1 数值一致 | ✓ |
| D2 | 55 V/0.45 A：OS −0.097 V、回稳 153.6 ms、终值 54.881 V、iLpk 0.59 A、CC 0.8；12 V/1.0 A 边界 FAIL（9.577 V，列已知限制） | 一致 | ✓ |
| D4 | 空载峰值 66.339 V、回稳 158.3 ms、均值 64.999 V、pp 621.1 mV、burst 64.705–65.326 V/44.7 ms（22.4 Hz）；6.5 W OS 0.157 V；25 W iLpk 1.61 A；guard-on/off 66.577/67.376 V；72.4 V@116.7 ms；`[D4] all required pass True` | 一致 | ✓（模型↔固件差异见 §3/R2R-02） |
| 容差 Buck | `n=48 pass=40 pass_fc460=48 single 48 pm_ok 48 worst_PM 40.6 worst_GM 12.53 fc 235.6–459.9`，8 个失败角 fc 455.0–459.9（Vg 35/65 × R 25/121 × 2 角），PM≥45.5° | 48（8 角 fc 455–460 记 `pass_fc460`）、PMmin 40.6、GMmin 12.53、fc 235.6–459.9 | ✓ |
| 容差 Boost | `n=192 pass=192 worst_PM 41.9 worst_GM 9.61 fc 104.1–519.5` | 192、PMmin 41.9、GMmin 9.61 | ✓ |
| ECO-005 Vbus 复核 | `pass True worst 25W iLpk 1.87`；cdc 19.2 → Dmax 0.7046 UVLO 余量 1.7；21.1 → 0.6754/3.6；23.1 → 0.6446/5.6；tol 19.76/21.5/21.1/19.2 各 48/48（PMmin 42.0/42.6/42.5/41.9）；bode 19.2/21.1/23.1 各 12/12；12 条时域 pass | 21.1/19.2 行、iLpk 1.87、192 含 Vbus 行 | ✓ |
| 残留结论 | 失败传播：C 测试失败 `|| FAIL=1`、Python `run()` 失败置 `FAIL=1`、`exit $FAIL`；`ROOT="$(cd "$(dirname "$0")/../.." && pwd)"`；`AI_EDA_PY`/`AI_EDA_GCC` 可覆盖，缺省找不到 python/gcc 时 exit 2 | 可移植性 | ✓（但 `export_*.js` 硬编码见 R2R-09） |

**本轮未发现"宣称数字 ≠ 实测输出"**；所有 run_all 段与 `docs/20`/`验收表`/`README` 的数值一致。

---

## 2. Round 1 R2 问题闭环逐条判定

> 编号取 `docs/review/round1-R2.md`（R2-01…R2-24）。R2-02/R2-03 属 R1 电气项，此处按 R2 视角复核证据链。

| 编号 | 判定 | 证据 / 实测 | 备注 |
|---|---|---|---|
| R2-01 DMA | ✅ | `firmware/bsp/bsp_adc.c:73` `__HAL_LINKDMA(&s_hadc1, DMA_Handle, s_hdma_adc1)`（在 `memset` 之后、`HAL_ADC_Init` 之前；宏第 3 参为对象 `s_hdma_adc1`，符合真实 HAL 宏对 `(s_hdma_adc1).Parent` 赋值的要求）；`:60-61` `HAL_NVIC_SetPriority/EnableIRQ(DMA1_Channel1_IRQn,2,0)`；`:74-77,92-95` 空句柄保护（不启动、不 HardFault）；`firmware/main.c:206-208` `DMA1_Channel1_IRQHandler → HAL_DMA_IRQHandler(&s_hdma_adc1)`；桩 `tools/test/hal_stub/stm32f1xx_hal.h:149` 已含 `__HAL_LINKDMA`、`hal_stub.c` `HAL_ADC_Start_DMA` 对空/错句柄报错；`test_bsp_logic.c:297-300` 3 条断言；**负向实测**去掉 `__HAL_LINKDMA` → 1 check FAIL/exit 1 | 真实 CubeF1 HAL 编译仍为 R-06（不虚称） |
| R2-02 Q8 钳位 | ✅ | 网表 `Q8_G={D13-2,Q8-1,Q9-3,RQ8GS-1}`、`RECT_P` 含 `D13-1/Q8-3/RQ8GS-2`（K=1→RECT_P、A=2→Q8_G）；BOM v1.4 `D12,D13 BZT52C12 C541639 ×2`、`RQ8GS 10k`（C17414） | 与 ECO-005 E5-04 一致 |
| R2-03 C_BKIN | ✅ | BOM v1.4 `C_BKIN 100pF/50V C0G 0805 C273672`；网表 `BKIN={C_BKIN-1,R_OCP-2,U1-1,U1-2,U8-1}`；docs/14:150、docs/15、验收表均改 100pF、封波 ≈0.6–1.7 µs（EVT 项） | 设计关闭，封波实测待 EVT |
| R2-04 Boost 软启冻结 65V | ✅ | `app_logic.c:694-701` `k_frozen=ps_boost_k_q16(in->vbus_mv, VBUCK_K_SCHED_REF_MV=65000)`，乘法带饱和保护；`test_app_logic.c:703-714` 期望 `ps_boost_k_q16(vbus,65000)*18` 且断言 ≠ 旧"运行 vbref"公式；`sim_system.py:345` `SL.k_boost(p,vbus,65.0)*kscale`；软启斜坡 0.4 V/ms 未改（`:962`/测试 717-725） | 三处一致 |
| R2-05 Burst 模型 | ⚠ | 见 §3 逐行对照：稳态阈值/EMA/目标钳位/sqrt 公式/滞回/先暂停再发脉冲 **已与 sim 对齐**；但 (a) **Boost 电压环 duty slew 固件恒开、sim 仅软启期开** → burst 退出/负载阶跃瞬态不等价（R2R-02，MAJOR，量化 56.0 V/6.59 A）；(b) `p_inst` 口径近似及 README 说明有误（R2R-04，MINOR） | 结构关闭、瞬态遗留 |
| R2-06 Boost 交接 | ✅ | `app_logic.c:956,965-990`：`vbref≥vbset && |vboost−vbset|<300mV` 连续 10 ms（`boost_handoff_ms`）→ `handoff_done=1`、`k_eff` 回调度 K、状态仍 BOOST_SOFT；随后 `vboost≥vbset−1.5V`（跌破 −1.8V 清计数）稳定 10 ms → BUCK_SOFT；`test_app_logic.c:735-772`：−1.6 V 250 ms 不切、−290 mV 约 100 tick 交接、仍在 BOOST_SOFT、再约 100 tick 进 BUCK_SOFT；sim `sim_system.py:315-320,345` 带 0.30 V/10 ms → `soft=False`→K_nom | 细节见 R2R-13（sim 只有单级 Boost；固件 k_eff 晚 1 tick） |
| R2-07 案例 3 | ✅ | 复跑两变体与入库逐字节相同；iout `rule_failures=[OCP in [1.05,1.35]*Iout:1.16]`、`rule_pass 22/23`；vout 23/23；`change_spec.py:153-158,203-206` 调 `rule_check.run_rules`；`test_skill.py:112-116,139-140` 断言 `rule_failures` 非空/值 1.16；SKILL.md:143-144、cases/README.md:117-119、docs/13:62、验收表:42 口径已改 | ✅ 规则失败处置仍开（O-待负责人，已披露） |
| R2-08 文档口径 | ⚠ | docs/14/15/18/19/20/验收表/README/firmware README 已同步（"438 warn" 仅历史注，1 V/ms/0.3 A/K×16/±40 mV 在现行正文清零）；**但 `SKILL.md`（v0.3）与 `cases/README.md` 仍是 v1.3 证据**：131 器件/346 引脚/59/59/6 warn/175 项/BOM v1.3 待评审/F2 1.1A/RQ8GS 100k/"日志 `.workbuddy/overnight/last_test.log`" → R2R-03（MAJOR）；docs/14:105/129/250 残句 → R2R-10 | 主要入口已改，Skill 证据页未改 |
| R2-09 证据入库 | ⚠ | `tools/test/hal_stub/{stm32f1xx_hal.h,hal_stub.c}`、`tools/test/syntax_check.sh` 已入库 ✓；4 个逐页 SVG 已入库 ✓；**`tools/test/last_run.log` 仍被 `.gitignore:11 *.log` 忽略且未跟踪**（`git ls-files tools/test` 无它），而 docs/20:17,24、docs/13:18,85、验收表:5,33,41,43、README:25,57,81 都把它当证据；`Schematic_main_power_svg.zip` 仍被 `.gitignore:22 *.zip` 忽略，`verify_main.py:188-197` 缺 zip 时 `extracted=[]`，`verify_main.json.svgs` 将变 `[]`（与入库 4 项不一致） → R2R-01（MAJOR） | 部分关闭 |
| R2-10 ISR 预算 | ✅（口径已登记） | `docs/ECO/ECO-005.md` R-05、`docs/15:207-226`、`firmware/README.md:136-150`、`docs/20:62,64`、验收表 §5-4 均如实列"25–55 µs 未实测、EVT 必测 ≤35 µs + 优化路线"；未改结构 | 但除法次数少算 → R2R-06 |
| R2-11 两套宏 | ❌ 未处置 | `app_ctrl_params.h` 73 个宏中 1 个为 include guard，其余 **32 个在 `firmware/**/*.c` 与 `app_logic.h` 零引用**，含 ECO-003 参数本名：`BUCK_BURST_HYS_MV/ENTER_MA/EXIT_MA`、`BUCK_CC_KP_Q16/KI_TS_Q16`、`BOOST_SOFT_KSCALE_X/Q16`、`BOOST_GUARD_MARGIN_MV`、`BOOST_LIGHT_BURST_HYS_MV`、`BOOST_BURST_ENTER_W/EXIT_W/ENTER_MW/EXIT_MW`、`BOOST_BURST_PMIN_W/PMAX_W`、`BOOST_LOAD_POWER_TAU_MS`（实际生效的是同头文件 `APP_*` 兼容块与 `*_IMIN/ITGT/ALPHA/…` 另一组名字）；ECO-005/§20 无对应 E5 条目 → R2R-05（MINOR，遗留） | 改上表宏不会生效，双源风险仍在 |
| R2-12 guard/burst 基准 | ✅ | `app_logic.c:710` `vbbase=max(vbref,vbset)` 用于守卫（713-719）与 burst 滞回（738-742）；OVP 包络基准 `:347`、保护计数同一基准；`test_app_logic.c:1107-1150` `test_downward_vbset_physical_bleed`（11 条断言：下调初期不误触、50 ms 后守卫/暂停、600 ms 物理泄放全程 RUN 无故障、泄放到 <60 V 后解除并恢复脉冲）；`test_downward_setpoint_ovp`（1068-1104）覆盖跟随路径 | sim 稳态等价（sim 用 vref/vset，稳态 = max）；动态下调 sim 未建模，固件口径已在 README §9.2 写明 |
| R2-13 ADC 触发口径 | ✅ | `bsp_adc.h:14-31`、`bsp_adc.c:5-9` 写实 100 kHz 固定相位/5 组 50 µs 窗/非中点/EVT 校准；`docs/15:4,13,240`、`docs/14:142,170,281`、验收表:30、README:22 已改；旧"中点"只在"已作废"句（docs/15:4） | 硬件仍 CC1（E5-35 决策），EVT 项 |
| R2-14 Vout OVP 包络 | ✅ | `app_logic.h:252-263`、`app_logic.c:322-353`；`docs/15:122-123,243`、`docs/14:191`、`firmware/README.md:196-197`、验收表 §5 均写明 τ≈3.2 s 包络、下调后卡高约 0.2–0.3 s、绝对 58 V/72 V 仍 200/300 µs；`test_app_logic.c:1068-1104` 断言 50 ms 不误报、0.6 s 卡高锁存 | 实算 Vout 0.279 s ✓；Vboost 卡高约 0.15 s，文档写 0.2–0.3 s 略宽（NIT，见 R2R-13） |
| R2-15 API/PB13/临界区 | ✅ | `app_control.c:186,196,205` 步进校验（100 mV/10 mA/500 mV）+ 范围/联锁；`:132` `bsp_gpio_fault_in()` OR 进 `bkin_flag`；`:169-171` `app_control_fault` 只写 `volatile req_fault_code`（`app_control.h:49`），`:115-116,143` 在 tick(ISR) 消费并调 `app_logic_fault`；`test_bsp_logic.c:231-283,348-372` 覆盖步进/请求码/PB13→FAULT(HW_OCP) | 并发窗口极窄且丢的是重复请求（NIT 不列） |
| R2-16 OLED/SAVE/故障码 | ✅ | `docs/15:18,49,121,134,138,149,162`：固定 4 行无次页/无 `P=`、`SAVE → ERR NOT_SUPPORTED`（Flash 未实现）、0x09/0x0A 未编码（仅 0x01–0x08、0x0B）；与 `app_logic.c:1169-1215`、`app_cmd.c:110-113` 一致 | — |
| R2-17 测试质量 | ✅ | 恒真断言已改 `test_app_logic.c:594 CHECK(exp == 454u, …)`；标签改 `APP_BOOST_SOFT_K_MULT(18)`（:705）；`test_ps_ctrl_core.c` 顶部删 `ref_init/ref_biquad` 死代码（:23-33 仅 `ref_reset/ref_step`）；新增 `test_bsp_logic.c` 88 项（uart_parse 33 例、app_cmd ≥40 例、set_api 步进 22 例、bsp_adc 换算/DMA 链接、PB13/请求码）；`run_all.sh` 编译运行 3 个测试并传播失败 | 断言实质抽查见 §7.2；少量弱/重复断言见 R2R-13 |
| R2-18 注释/回退值 | ✅ | `app_logic.c:11-21` 文件头已是冻结 65V×18、±33 mV、40/60 mA、EMA、`max()` 基准；`app_logic.h` 无 "40 mV/80 mA/Vref+40mV" 残留（grep 仅命中 `firmware/README.md:4` 作废声明与 eco003 历史说明） | — |
| R2-19 规则数/版本串 | ✅ | `rule_check.py:3-6` "v1.4 … 规则（23 项）"；`test_skill.py:3` "Skill v0.3"；`grep "18 项"` 仅命中 `test_skill.py:30` 的否定断言 | — |
| R2-20 生成物状态串 | ✅ | `tools/sim/out/eco003_params.json:3 "v1.4-effective (ECO-005)"`；`eco003_report.md:1,4` v1.4 复核注；`sim_report.md:1` "v1.4"；`app_ctrl_params.h:4` v1.4 生效；`grep pending` 仅命中 `bsp_uart.c` 变量 `pending_space` | — |
| R2-21 硬编码路径 | ⚠ | `run_all.sh` 相对根 + 环境变量覆盖 ✓；`verify_main.py:27-28`、`gen_bom.py:22`、`gen_fw_params.py:15` 相对自身 ✓；**但 `tools/eda/main_power/export_main_power.js:3`、`tools/eda/case1_555/export_case1.js:2` 仍 `const base='D:/work/AI_EDA/…'`**（ECO-005 E5-45 宣称"EDA 脚本路径改为相对仓库根"未做到）→ R2R-09 | 文档中本机路径多标注"本机示例" |
| R2-22 docs/13 URL | ✅ | `docs/13:17` `<https://github.com/Cc18000/ai-eda-power-agent>`，与 README:5、验收表:13 一致 | — |
| R2-23 表述冲突 | ⚠ | docs/19:4 改"ECO-005 已登记 DNP…"；README:22 口径行加入 ECO-003/004/005、docs/19；hardware EDA README 标题 v1.4；**但 `tools/eda/README.md:33` 仍"后续：main_power/ — 主电源模块化原理图生成器（待 ECO-003 批准后开工）"** → R2R-11 | 一处未改 |
| R2-24 死代码 | ✅ | `test_ps_ctrl_core.c` 无 `ref_biquad`/空 `ref_init`；`-Werror` 通过，25 checks 不变 | — |

**统计（24 项）**：✅ 18（R2-01/02/03/04/06/07/10/12/13/14/15/16/17/18/19/20/22/24）；⚠ 5（R2-05/08/09/21/23）；❌ 1（R2-11）。

---

## 3. R2-05 深度对照：固件 `app_logic.c` ↔ 仿真 `sim_system.py`

### 3.1 Buck 轻载 burst（D1）

| 环节 | 固件 `firmware/app/app_logic.c` | 仿真 `tools/sim/sim_system.py` | 等价性 / 量化 |
|---|---|---|---|
| 负载估计 | `:462-466` `buck_i_load_est_q8 = ema_q8(est, iout_ma<<8, 1298)`；α=1298/65536=0.019806 → τ=5.049 ms（目标 5 ms，偏 1%） | `:149,261-263` `i_est`/`vo_f` 为 il/vc 的 τ_i=5 ms 低通；`:168` `i_load_est=i_est−C(vc−vo_f)/τ_i`（= LPF(iout) 的一阶近似） | **均值口径等价**；固件直接滤实测 Iout（硬件有 INA240，`iout` 经 Rsh 含 R5/R1 预负载电流），残差仅 ADC LSB 0.322 mA（±0.5 mA 量化）与固定相位采样偏置（估算 ≤5–10 mA，已列 EVT）；40/60 mA 判据带 20 mA 回差，可接受 |
| 阈值/回差 | `:476-490` `<40 mA` 进、`>60 mA` 出（严格） | `:178-184` 同（`<0.040`/`>0.060`） | 一致 |
| 进入/退出动作 | 进：`suspend=1` + 复位 biquad/bias/y/cc/cc_duty；出：全清、重起 Type III | 进：`burst_d=0, burst_on=False, ctrl.reset()`；出：`mode=cv, ctrl.reset(), u_off=0, d_v=d_i=dff` | 等价（固件 bias=0/y=0 ⇒ d_v=dff） |
| 滞回边界 | `:507-517` `vout ≥ vref+33 → suspend`，`≤ vref−33 → 恢复`（含等号） | `:196-199` `qvo > vref+hys` 封、`< vref−hys` 放（严格） | 边界差 1 个比较符；16.607 mV LSB 下量化值不会恰落 ±33.000 mV，仅主机测试构造 12033/11967 时不同（NIT） |
| 目标/脉冲 | `:404-432` `itgt=max(2·max(iload,0), 5 mA)`，`ratio_q16=220·itgt_mA·vv/((vb−vv)·vb)·65536`，`dp=isqrt(ratio_q16<<16)`，`min(dff,·)`，`vref<vset` → `dff`，`vb≤vv+100` → `dff` | `:187-193` `dp=dff` if `vref<vset`；`vv=max(vref,0.3)`；`kc=(vb−vv)·vb·TSW/(2L·vv)`（L=2.2 mH、TSW=20 µs ⇒ 220 Ω）；`dp=min(dff,sqrt(itgt/kc))` | **代数一致**（已逐项代入验证）；`isqrt_u64` 为 floor，误差 ≤1 LSB Q16；ratio≤65536 钳位；`num<<8` 最大 ≈2.5e15 ≪2^64，无溢出；den 有 `vb>vv+100` 保护，无除零 |
| 前馈上限 | `:471` `APP_BUCK_FF_MAX_Q16=55706`（0.85） | `:174` `dff=min(0.95,max(0,vref/vb))` | D1（Vboost=65 V，最高 55/65=0.846）不触发；**若 RUN 中 Vboost 设为 40 V 而 Vout=36 V（0.90）固件封顶 0.85、sim 0.90** → 潜伏差异（MINOR 级，记入 R2R-13） |
| 软启期行为 | BUCK_SOFT `allow_burst=0`，跑 Type III；RUN 首拍才允许 burst | `:151` `mode="burst"` 从 t=0 起；vref<vset 时 `dp=dff`（纯前馈） | 结构不同；**实测变体**（先 CV 后 burst）：过冲 −0.1…+2.6 mV、回稳 −10.7…−0.4 ms、纹波 −5.0…0 mV → D1 结论（过冲 39.5–45.6 mV、回稳 2.8–108 ms、纹波 69.5–84.2 mVpp）仍成立 |
| duty slew | `:601` `slew_u32(prev,target,1311=0.02/tick)` 恒开 | cv 路径无 slew | 变体实测：模式切换最大偏差 0.548→0.636 V，仍 PASS；影响小 |

### 3.2 Boost 轻载 burst（D4）与软启

| 环节 | 固件 | 仿真 | 等价性 / 量化 |
|---|---|---|---|
| p_inst | `:683-692` `p_inst_mW = Vboost²/(22kΩ·1000) + Vout_mV·Iout_ma/1000`，限幅 60 W，Q8 | `:312` `p_inst=vo²/rtot`，`rtot=rload‖22k`（Boost 输出功率：22k 泄放 + 负载） | **近似**：固件量 = Boost 输出功率 − Buck 级损耗（25 W 时 0.95 W≈3.6%；1–6.5 W 约 3–4%）+ Buck 输出 10 k 预负载（R5 在 `VOUT`（Rsh 后），经 Iout 计入：0.0625 W@25 V、0.13 W@36 V、0.30 W@55 V）。相对 sim"负载功率"口径净差 = `P_R5 − P_buck_loss` ≈ **−0.02 W@12 V、+0.09 W@36 V、+0.26 W@55 V**；1.0/1.5 W 阈值相对偏移约 **−1%…+17%**；D4 轻载 burst 工况（22k 仅 0.192 W，12 V 输出时固件 0.206 W，+7.5%）→ `dp` +3.6%，但峰峰由 ±300 mV 滞回（600 mV）决定（621.1 mVpp≈600+21 mV 过冲），**不改变 1.0/1.5 W 阈值结论与纹波结论**（0.19 W 远低于 1 W，6.5/25 W 远高于 1.5 W）。`firmware/README.md:100` 写"不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W"**两处错误**（10 k 已被计入；0.02 W 只在 ≈14 V 成立）→ R2R-04 |
| p_est EMA | `:691` α=3277/65536=0.050003（τ=2.000 ms） | `:313` `(p_inst−p_est)·TCTRL/τ_p`，τ_p=2 ms → 0.05/tick | 一致（差 0.006%） |
| 阈值/滞回 | `:722-744` `<1.0 W` 进、`>1.5 W` 出；基准 `vbbase=max(vbref,vbset)`；`≥ vbbase+300` 暂停、`≤ vbbase−300` 恢复；进先 `suspend=1` | `:321-341` `p_est<1.0` 进、`>1.5` 出；`qvo>vref+0.30` 停、`<vref−0.30` 发；进时 `burst_d=0` | 一致（稳态 vref=vset= vbbase）；边界等号同上（NIT） |
| dp 公式 | `:626-656` `p_tgt=clamp(2·p_est, 0.35 W, 2.0 W)`；`ratio_q16 = p_tgt_q8·(vv−vb)·25 600 000/(vv·vb²)`；`dp=min(dff, isqrt(ratio_q16<<16))`；`vv=max(vbref,30 V)`，`vb=max(vbus,1 V)` | `:330-334` `vv=max(vref,30)`；`kp=0.5·vv/(vv−vbus)·vbus²·TSW/L`；`p_tgt=min(max(2p_est,0.35),2.0)`；`dp=min(1−vbus/max(vref,vbus+0.5), sqrt(p_tgt/kp))` | **代数一致**（1e-8 折算后 `dp²=p_tgt_mW·(vv−vb)·1e5/(vv·vb²)`）；最大乘积 512000×65000×2.56e7=8.5e17<2^64；ratio 钳 65536；`dff≤0.67<0.85` 上限不生效 |
| vbref<vbset 分支 | `:640` `if (vbref < vbset) return dff` | sim burst 分支无此判断（始终 sqrt） | 仅在 RUN 内改 VBset 的斜坡期（且正处于 burst）有差异：固件发 `dff≈0.64` 大脉冲，sim 发 `sqrt(p_tgt/kp)≈0.23`；受守卫 +66.5 V 限制，影响有限（NIT，记 R2R-13） |
| 软启增益 | `:694-701` `ps_boost_k_q16(vbus, 65000)×18`（饱和保护） | `:345` `k_boost(p,vbus,65.0)×kscale(18)` | 一致 |
| 交接 | `:956,965-990`（见 R2-06） | `:314-320` 带 0.30 V/10 ms → `soft=False` | 判据一致；sim 于同拍切 K，固件下一拍切（100 µs 差） |
| **duty slew** | `:807` 非 burst 路径**恒** `slew_u32(prev,target,328=0.005/tick → 50%/ms)`（含交接后、RUN） | `:355-358` `if not soft: d=d_cmd`（仅软启期 slew，交接后瞬跳） | **不等价（MAJOR，R2R-02）**：把 sim 改为恒 slew 后，light→25 W 最低 **56.05 V**（sim 63.28 V）、iL 峰 **6.59 A**（sim 1.70 A，> L2 Isat 2.5 A）、light→6.5 W 最低 62.90 V/峰 66.57 V（sim 64.49/65.15 V）。根因：burst 退出时 `boost_duty_prev_q16` 停在 dp（~0.23–0.54），以 0.005/tick 升到 ~0.67 需 26–88 拍（2.6–8.8 ms），期间 p_est 阶跃输出导致积分饱和/欠压深跌；`test_boost_burst` 只验 `boost_burst` 标志不验退出后占空比恢复 |
| OVP 守卫 | `:713-719` `>vbbase+1.5 V` 封、`<vbbase+1.3 V` 解；`:754-760` 立即 duty=0 并复位 biquad | `:359-367` `vo>vset+1.5` 守卫（PWM 级封 0，无回差/无积分复位）,`guard_cnt` 未参与判定 | 稳态阈值一致；固件多了回差与复位（更保守）；D4 守卫峰值 66.577 V（+77 mV）仍成立 |

**R2-05 小结**：稳态算法（EMA、目标、钳位、sqrt、滞回、阈值、先暂停后发脉冲）**确已按 sim 公式实现且数值范围验证安全**（Q8/Q16 无溢出、无除零、isqrt 整数 floor 误差 ≤1 LSB）；Buck 侧与 sim 实质等价（D1 结论在"固件式先 CV 后 burst"变体下仍成立，最大偏差 2.6 mV/5 mVpp）。Boost 侧存在两处不等价：(1) **恒开 duty slew vs sim 仅软启 slew**——使 D4"模式切换（light→6.5 W/25 W、25 W→light）"PASS 数值不能代表固件，且固件在 burst→重载阶跃下可能出现 Vboost 深跌与 6.6 A 级电感峰值（>L2 饱和 2.5 A）→ MAJOR R2R-02；(2) `p_inst` 口径近似（±0.02…0.26 W）不推翻 D4 阈值/纹波结论，但 README 表述错误 → MINOR R2R-04。

---

## 4. 新发现问题（R2R）

### [MAJOR] R2R-01 证据文件 `tools/test/last_run.log` 未入库（被 `*.log` 忽略）；`Schematic_main_power_svg.zip` 仍被忽略导致 `verify_main.py` 在新克隆中改写入库的 `verify_main.json`

- **证据**
  - `.gitignore:11 *.log`、`:22 *.zip`；`git ls-files tools/test` 无 `last_run.log`；`git check-ignore -v tools/test/last_run.log` → `.gitignore:11:*.log`；`git status --ignored` 显示 `!! tools/test/last_run.log`、`!! hardware/eda/main_power/Schematic_main_power_svg.zip`。
  - 但 `docs/20:17,24,111`、`docs/13:18,85`、`docs/验收表.md:5,33,41,43`、`README.md:25,57,81` 均把 `tools/test/last_run.log` 列为回归证据（"`RESULT: ALL_PASS`，321 checks"）。
  - `tools/eda/main_power/verify_main.py:188-197`：zip 不存在时 `extract_svgs()` 返回 `[]`；`verify_main.json` 入库 `svgs` 为 4 个文件；在新克隆（无 zip）重跑 `verify_main.py` 会把 `svgs` 改为 `[]`、弄脏已跟踪文件（本次实测工作区无改动是因 zip 恰好在本地磁盘）。
  - `run_all.sh` 不写 `last_run.log`（本次运行前后 hash `d7e05332…` 不变），故日志为手工快照，可能悄悄过期（当前与实测仅差一行计时）。
- **影响**：Round 1 R2-09 只关闭了 hal_stub/syntax_check/逐页 SVG；公开仓库克隆后**找不到被 6 处文档引用的权威回归日志**，且 EDA 复跑会改写入库 JSON。
- **建议**：`.gitignore` 增 `!tools/test/last_run.log`（并在文首注明"手工/发布前刷新，run_all 不自动写"）；对 zip 增 `!hardware/eda/main_power/Schematic_main_power_svg.zip`，或改 `verify_main.py` 在缺 zip 时保留已有 `svgs` 字段/从 4 个 `Schematic_main_power_*.svg` 回填。
- **验证**：新克隆（或删除 zip 的临时副本）`ls tools/test/last_run.log` 存在；重跑 `verify_main.py` 后 `git diff --stat` 为空。

### [MAJOR] R2R-02 固件 Boost 电压环 duty slew 恒开，与 `sim_system.py`（仅软启期 slew）不等价：D4 模式切换结论不代表固件，burst→重载阶跃存在 Vboost 深跌与电感过流风险

- **证据**
  - `firmware/app/app_logic.c:807`：非 burst 路径每拍 `duty = slew_u32(c->boost_duty_prev_q16, target, BOOST_DUTY_SLEW_Q16=328→0.005/tick)`，在 BOOST_SOFT、BUCK_SOFT、RUN 全部生效（`docs/15:112` 亦如此定义）；burst 退出（`:731-735`）复位 biquad 但**不置** `boost_duty_prev_q16`，从上次 dp 起步。
  - `tools/sim/sim_system.py:355-358`：`if not soft: d = d_cmd else: slew(...)`——交接后/模式切换后占空比瞬跳，未建模固件 slew。
  - 临时脚本 `.workbuddy/overnight/tmp_RR2/boost_slew_test.py`：仅把 sim 改为"恒 slew"（其余不变），复跑 `run_boost_d4` 的模式切换用例（@250 ms 阶跃）：
    | 工况 | sim 原值 | 固件式恒 slew | 差异 |
    |---|---|---|---|
    | light→6.5 W | 稳态前 min 64.489 V / max 65.146 V / iLpk 0.52 A | min **62.897 V** / max **66.566 V**（触 66.5 守卫）/ iLpk 1.61 A | −1.59 V / 触守卫 |
    | light→25 W | min 63.281 V / max 65.092 V / iLpk 1.70 A | min **56.048 V** / max 66.902 V / iLpk **6.59 A** | −7.23 V；iLpk 3.9×，**超 L2 Isat 2.5 A** |
  - 报告 `eco003_report.md:86-90`/`docs/20:35`/`验收表:29` 引用"轻载↔6.5 W/25 W 切换 PASS"作为 D4 结论；`test_app_logic.c:843-950` 的 burst 测试只检查阈值/暂停/脉冲占空比，**无一条断言覆盖 burst 退出后的占空比恢复/负载阶跃**。
  - Buck 侧同项差异实测影响很小（`tmp_RR2/buck_slew_test.py`：模式切换最大偏差 0.548→0.636 V，仍 PASS）。
- **影响**：固件在 Boost 轻载 burst 状态下遇到负载阶跃（这是"空载先启动再带载"的推荐操作路径）时，占空比需 2.6–8.8 ms 才能爬升，期间 Boost 只能靠 C2 供能，Vboost 深跌（模型 56 V）、积分饱和后补偿过冲并产生 6.6 A 级电感电流峰值（L2 饱和）；输出会跌落/可能保护。ECO-005/验收表"固件与 sim 一致、D4 全 PASS"的表述对 burst 稳态成立、对**负载阶跃瞬态不成立**。
- **建议**（二选一，写入 ECO-006）：(a) 固件在 burst 退出/交接完成时令 `boost_duty_prev_q16` 快速对齐（例如退出 burst 首拍直接取 `d_cmd` 或把 slew 提高到 ≥0.02/tick，或仅保留软启期 slew 与 sim 一致）；(b) 若坚持 0.005/tick，则把 `sim_boost_eco` 改为恒 slew 重跑 D4 并重定 burst 退出策略/修报告。同步把"模式切换"加进主机测试（断言退出 burst 后 1–2 拍 duty 达到 dff 量级或 Vboost 跌落限值）与 EVT（0→25 W 阶跃录 Vboost/iL）。
- **验证**：改后 `sim_system.py` 重跑 light→6.5 W/25 W 时 min ≥63 V、iLpk <2.0 A；`test_app_logic` 新断言通过；EVT 电流探头录阶跃。

### [MAJOR] R2R-03 `SKILL.md`（标 v0.3）与 `cases/README.md` 仍写 v1.3 证据数字，与 v1.4 源头及其他入口文档冲突

- **证据**
  - `tools/skill/power-design-skill/SKILL.md:142`："**131 器件 / 73 网络 / 346 引脚**、verify 59/59、DRC 0 error / **6 warn**（…CHECKFLOATPIN **27** 个…）；…BOM v1.3（63 行/155 件…含 ECO-004 **待评审项**）"；未提 BOM v1.4；`:177` "app_logic **175 项** + core 25 项"；`:179` "F2 为 **1.1A PTC**…Q8 栅源 **100k 上拉**接源极 RECT_P（BOM v1.3 已勘误）"。
  - `tools/skill/power-design-skill/cases/README.md:91` "131 器件 / 73 网 / 346 引脚；DRC 0 error / 6 warn"；`:92` "59/59 关键网"；`:94` BOM 仅 v1.2/v1.3；`:95` "日志 `.workbuddy/overnight/last_test.log` | app_logic 175/175 + core 25/25"（该日志路径不在仓库）。
  - 源头（实测/入库）：`verify_main.json` 137/73/356、61/61、0 error/4 warn（ATTRMATCHCODE 3 组 89 件、CHECKFLOATPIN 29 脚）；BOM v1.4 78 行/211 件；321 checks；F2 = 2920L200/60GR 2.0 A；RQ8GS 10k + D13。
- **影响**：Skill 是赛事主交付物之一（`验收表:11` "SKILL.md（v0.3）"）；验收人/评委按 SKILL.md 读到的是已作废的 v1.3 数量、旧日志路径与旧器件口径，直接否定"E5-46/SKILL v0.3 已同步"。
- **建议**：按 v1.4 重写 `SKILL.md:142,177,179`（137/73/356、61/61、4 warn、BOM v1.4 78 行/211 件/35 项/C99=0、321 项、F2 2.0 A、RQ8GS 10k+D13、`tools/test/last_run.log`）与 `cases/README.md:91-95` 表格；顺手核对 SKILL.md 全文其余 "BOM v1.3/175" 字样。
- **验证**：`grep -rn "131 器件\|346 引脚\|59/59\|175/175\|last_test.log\|F2 为 1.1A" tools/skill` 仅剩历史注。

### [MINOR] R2R-04 Boost `p_inst` 口径说明有误且未量化

- `firmware/README.md:100` "不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W"：10 k 预负载（R5，`VOUT`=Rsh-2，经 Iout 采样）**已被计入**，且其功率为 0.0625 W@25 V、0.13 W@36 V、0.30 W@55 V（0.02 W 仅 ≈14 V 成立）。剩余误差 = `P_R5 − P_buck_loss`：≈−0.02 W@12 V … +0.26 W@55 V（1.0/1.5 W 阈值相对偏移 −1%…+17%）。**不翻盘 D4 结论**（见 §3.2），但建议在 README/ECO-003 注记中如实写"口径差 ±0.3 W（55 V）"并把 EVT 阈值确认列入清单。

### [MINOR] R2R-05 R2-11 未处置：`app_ctrl_params.h` 32 个宏（含 ECO-003 参数本名）零引用，双源仍在

- 详见 §2 R2-11。`ECO-005.md` 与 `docs/20` §4 均无对应 E5 条目；改 `BUCK_BURST_HYS_MV/BUCK_BURST_ENTER_MA/EXIT_MA/BUCK_CC_KP_Q16/KI_TS_Q16/BOOST_SOFT_KSCALE_X/BOOST_GUARD_MARGIN_MV/BOOST_LIGHT_BURST_HYS_MV/BOOST_BURST_ENTER_W/…` **不会生效**（生效的是同文件 `APP_*` 与另一组 `*_IMIN/ITGT/ALPHA/…`）。建议：让 `app_logic.c/h` 直接消费一批宏并删除/注解废弃别名，或在文件头明确"生效段 = 兼容块+补充块，其余仅参考"。

### [MINOR] R2R-06 ISR 除法次数少算（5–6 → 实际 6 / burst 8 次 64 位除法）

- `docs/15:208`、`firmware/README.md:138`、`docs/20:62` 写"5–6 次 64 位软件除法"。按代码：`ps_buck_k_q16` 1（`ps_ctrl_core.c:71` u64/u32）、Buck 前馈 1（`app_logic.c:470`）、`ps_boost_k_q16` 3（`ps_ctrl_core.c:87-89`）、Boost 前馈 1（`:767/790`）= **6 次 u64 除法**；另有 `ps_ilimit_ma` 1 次 u32 除法（`:52`）；当 Buck/Boost burst 同时可能激活时再加 `buck_burst_dp_q16:427`、`boost_burst_dp_q16:651` 各 1 次 u64/u64 = **8 次**（另有 2 次 `isqrt_u64` 约 32 轮循环）。按 200–500 周期/次，burst 路径估算应约 30–70 µs。R-05 仍为 EVT 必测，不改变结论，但估算文字应更新。

### [MINOR] R2R-07 F2 料号/规格口径分裂：`ECO-005.md:42` 与 `hardware/eda/main_power/README.md:17,34,62,129` 仍写 "60R150（60 V/1.5 A）"，实际 BOM v1.4/下单清单为 `2920L200/60GR C49326266（60 V/2.0 A hold/4 A trip，60℃ 1.32 A）`

- 佐证：`BOM_v1.4.csv` F2 行、`ORDER_CHECKLIST_v1.4.md:48,197-198,251`、`sourcing_v1.4.md`、`docs/20:49`、`README.md:19`、`docs/14:130,197,237` 均为 C49326266/2.0 A；`ECO-005.md:42` 仍"首选 Littelfuse 60R150：1.5 A hold/3 A trip"且未记"负责人拍板 #1 最终选 2.0 A"。权威 ECO 与最终 BOM 不一致，建议在 ECO-005 §2.1 E5-08 增补最终选型/拍板记录，并同步 EDA README（符号 Value/备注可保留占位说明但规格数应写 2.0 A）。

### [MINOR] R2R-08 T1 Lm 验收阈值与 ECO-005 自身"均可"口径冲突（已列 O-06 未闭环）

- `ECO-005.md:49`：同一格既写 "AL 3000–5000 均可…Lm 1.2–2.0 mH…均合格"，又写 "LCR 到货检验标准：Lm 1.4–2.1 mH"；`docs/20:55` 复述 "AL 3000–5000 均可…Lm 验收 1.4–2.1 mH"（AL=3000 对应 1.2 mH，低于 1.4）。`ORDER_CHECKLIST_v1.4.md:148,210` 已识别（O-06，建议改选 AL≥3500 或加绕 21–22 匝，待负责人统一）。建议在 ECO-005 正文改写为"AL 3500–5000 对应 Lm 1.4–2.0 mH 验收；AL=3000 须加绕/改选"，否则来料按 1.4 mH 拒收与 ECO"均可"字面冲突。

### [MINOR] R2R-09 EDA 导出脚本仍硬编码本机绝对路径（E5-45 只完成一部分）

- `tools/eda/main_power/export_main_power.js:3`、`tools/eda/case1_555/export_case1.js:2` `const base='D:/work/AI_EDA/hardware/eda/...'`；`ECO-005.md:99` 宣称"EDA/verify/BOM 脚本路径改为相对仓库根"。`verify_main.py:27-28`、`gen_bom.py`、`gen_fw_params.py` 已相对；两个 export JS 换机器/换路径即写到错误位置。建议传入参数或由 `process.cwd()` 推导。

### [NIT] R2R-10 `docs/14` 残留旧口径与 `verify_main.py` 注释

- `docs/14:105` "电压环 fc 必须 ≪2.5 kHz（目标 **80–100 Hz**）"（Boost 现标称 144.2 Hz/30 V 377 Hz）；`:129` "不影响 **200–300 Hz** 环路"（Buck 现 336.7 Hz）；`:250` ECO-001 E3 行仍 "ADC **50 kHz 中点采样**，每 100µs 平均 5 组" 且 `:244` 声明 "其余 …E3…继续有效"（与 E5-35 的 100 kHz 固定相位冲突，应加"ADC 触发口径已被 E5-35 取代"）。`tools/eda/main_power/verify_main.py:37` 注释 "42 critical nets"，实际 `KEY_NETS` 61 条。

### [NIT] R2R-11 `tools/eda/README.md:33` 仍写"后续：main_power/ — 待 ECO-003 批准后开工"

- 实际 `tools/eda/main_power/` 已存在并交付 137 器件；`cases/README.md:4` 仍"通用前置：仓库根目录 `D:/work/AI_EDA`"（未统一 `<repo>`）。R2-23/R2-21 的小尾巴。

### [NIT] R2R-12 TVS1 料号主/备未统一

- `hardware/eda/main_power/README.md:36,52` 写 EDA 实产 `C356769`（JJW SMBJ28A）；`BOM_v1.4.csv`/`BOM_v1.4_summary.md:70`/`sourcing_v1.4.md:96`/`ORDER_CHECKLIST:44` 采购 `C178227`（Littelfuse），ORDER 注明"或 EDA 编号 C356769 二选一"。规格相同（SMBJ28A），建议 EDA README 标注"采购 BOM 用 C178227，二选一"避免验收误判。

### [NIT] R2R-13 其他小问题（不影响判定）

- `test_app_logic.c:703-708` 两条 `CHECK` 的表达式完全相同（`k_boost_q16 == expected` 重复计入 208）；`test_bsp_logic.c:311` `CHECK((3300u*104.3*100u/4.3)/100u == 80044u)` 为纯常量算术，不触被测代码。
- 固件交接完成拍仍用旧 `soft_gain=1` 算一次 duty（`app_logic.c:956,963,970`），下一拍才切 K（sim 同拍切）；100 µs 差。
- `firmware/README.md:200` 写"**软启斜坡期** `vref<vset` 时 `dp=dff`"——固件 BUCK_SOFT 不启用 burst，该分支实际只在 RUN 设定斜坡期生效；sim 中它对应软启期（因 sim 从 t=0 即 burst）。
- Vboost 相对 OVP 卡高锁存实算 ≈0.15 s（65→65e^{−t/3.2}+3），docs/15:243、README 写"约 0.2–0.3 s"略宽；Vout 0.279 s ✓。
- `firmware/README.md:100` 已在上列为 R2R-04；`docs/20:60` "与 sim 一致"对交接第二级（Vboost≥Vset−1.5 V×10 ms→BUCK_SOFT）与后续 Buck 软启严格说是固件自有流程（sim D4 只模型单级 Boost）。

---

## 5. 一致性矩阵抽查（40 项：宣称值 → 源头核实）

| # | 项 | 宣称值（文件:行） | 源头实测 | 判定 |
|---|---|---|---|---|
| 1 | 主电源器件/网/引脚 | 137/73/356（README:25、docs/13:22、docs/14:5、docs/19:6、docs/20:44、验收表:12、docs/18 顶部注、hardware EDA README:7） | `verify_main.json`：137/73/356 | ✓（`SKILL.md:142`/`cases/README.md:91` 仍 131/346 → R2R-03） |
| 2 | 关键网 | verify 61/61（docs/20:44、验收表:31、README:25、docs/13:22） | `key_nets_pass 61 / key_nets_checked 61` | ✓（SKILL 59/59、cases 59/59 过期） |
| 3 | DRC | 0 error / 4 warn（README:25、验收表:31、docs/20:35、docs/13:22） | `drc_summary.json` errors 0/total 4；`verify_main.json drc {0,4,{ATTRMATCHCODE:3,CHECKFLOATPIN:1}}` | ✓（SKILL/cases 6 warn 过期） |
| 4 | DRC 组成 | ATTRMATCHCODE 3 组 89 件、CHECKFLOATPIN 1 组 29 脚（验收表:31、README:25、hardware README:76） | items：30+30+29=89；CHECKFLOATPIN 29 | ✓ |
| 5 | 单脚网 | 0 单脚网（验收表:31、hardware README:75） | `[k for k,v in nets if len(v)==1] == []` | ✓ |
| 6 | J3 NC | J3-1/J3-2 NC、J3-3 GND、J3-4 3V3（ECO-005 E5-12、docs/19） | `nets` 中 J3 仅 `3V3`(J3-4)、`GND`(J3-3) | ✓ |
| 7 | BOM v1.4 行/件 | 78 行/211 件（README:25、docs/13:22、docs/20:31、验收表:32） | `bom_v1.4_check.json rows 78 total_qty 211`；CSV 78 数据行、Qty 和 211 | ✓ |
| 8 | BOM v1.4 EDA 覆盖 | 137/137（同上） | `eda_covered 137, eda_uncovered []` | ✓ |
| 9 | BOM v1.4 LCSC/外购 | 65 行 LCSC + 13 行外购/自绕/DNP（同上） | `lcsc_filled_rows 65, external_rows 13`（65+13=78） | ✓ |
| 10 | BOM C99 | C99=0（README:25、docs/20:31、验收表:32） | `c99_count 0`，checks "无 C99 前缀" True | ✓ |
| 11 | BOM DNP | DNP 4 行/30 位（README:25、docs/20:31、验收表:32） | `dnp_rows` 4 行（TP1–20、SNBR1–4、SNBC1–4、INJ_VOUT/INJ_VBOOST），`dnp_positions 30` | ✓ |
| 12 | BOM 自检 | 35/35 PASS、`pass=True`（docs/20:31） | `checks` 35 项全 True、`problems []`、`pass True` | ✓ |
| 13 | BOM 预算 | ¥242.18–414.64 ≤¥500（README:25、docs/20:31,76、ORDER:5） | `budget total_low 242.18 total_high 414.64 cap 500 within_cap True`；rows 求和同值 | ✓ |
| 14 | 下单清单 A/B/C | A 175 件 62 行 103.58–168.44；B 25 件 13.60–34.20；C 125–212 | `ORDER_CHECKLIST_v1.4.md:11-13,20,85,93,120,131,170` 自洽；A+B+C=242.18–414.64 | ✓ |
| 15 | F2 PTC | C49326266，60 V/2.0 A hold/4 A trip，60℃ 1.32 A，2920（README:19、docs/20:49、docs/14:130,197,237、docs/11:74） | BOM F2 行 `2920L200/60GR C49326266 … Ihold 2.0A@25℃ Itrip 4A`；ORDER:48,198；sourcing:90（60℃ 1.32A） | ✓（ECO-005:42 与 EDA README 仍 60R150 → R2R-07） |
| 16 | 板框 | 120×90 mm 4 层（docs/19:1,60、docs/20:86、ORDER:93） | docs/09:115,124 修订记录 CR-01/IR-03；ORDER BASE1 120×90×3、PCB 120×90 | ✓ |
| 17 | 主机测试总数 | 321 = 25+208+88（README:25、docs/20:32、验收表:33、docs/13:22、firmware README:12） | run_all：`25 checks`、`208 checks`、`88 checks`，0 failed；`CHECK(` 计数 209/209/89（含 1 宏定义） | ✓ |
| 18 | 仿真环路 | sim_loops Bode 65/65 + Step 13/13（README:25、验收表:27、docs/20:34） | run_all：`Bode pass 65/65; Step pass 13/13` | ✓ |
| 19 | Buck 容差 | 48/48 单穿越；pass_fc460 48；PMmin 40.6°、GMmin 12.53 dB、fc 235.6–459.9；8 角 455–460 豁免（README:25、验收表:28、docs/14:174） | run_all `tol buck` 输出逐项一致；`fails` 恰 8 个、fc 455.0–459.9、PM≥45.5° | ✓ |
| 20 | Boost 容差 | 192/192；PMmin 41.9°、GMmin 9.61 dB；fc 104.1–519.5（含 21.1/19.2 行）（同上） | run_all `tol boost n=192 pass=192 worst_PM 41.9 worst_GM 9.61`；Vbus 19.2 行 48/48 PMmin 41.9、21.1 行 42.5 | ✓ |
| 21 | Vbus 满载复核 | 21.1/19.2/23.1 V；Dmax 0.6754/0.7046/0.6446；25 W iLpk 最差 1.87 A（docs/20:35、验收表:29、eco005_vbus_recheck.md） | run_all `[ECO-005 Vbus recheck] pass True worst 25W iLpk 1.87`；cdc 行一致 | ✓ |
| 22 | D1 指标 | 过冲 39.5–45.6 mV、回稳 2.8–108 ms、纹波 69.5–84.2 mVpp（验收表:23、docs/18:19、ECO-005 触发段） | run_all D1 5 行逐值一致 | ✓（瞬态结构差见 §3.1，数值仍成立） |
| 23 | D2 指标 | 55 V/0.45 A：−0.097 V/153.6 ms/0.59 A；12 V/1.0 A 9.577 V（验收表:61、ECO-005 触发） | run_all D2 行一致 | ✓ |
| 24 | D4 指标 | 空载峰 66.339 V、回稳 158.3 ms、burst 64.705–65.326 V/621.1 mVpp/44.7 ms、6.5 W 过冲 0.157 V、25 W iLpk 1.61 A、guard 66.577 V、72 V@116.7 ms（验收表:29、eco003_report:15,73-91） | run_all D4 行与报告完全一致 | ✓ 数值；固件瞬态不等价见 R2R-02 |
| 25 | K_VBOOST/满量程 | K_VBOOST=1281020、FS 80.04 V、72 V→2.968 V、65 V→2.68 V（验收表:30、README:19、bsp_adc.h:51-54） | `bsp_adc.h` 1281020；FS=4095×1281020/65536≈80,044 mV；72 V 分压 72×4.3/104.3=2.968 V；测试断言 80040–80048 | ✓ |
| 26 | 分压比与 LSB | Vout 20.607843、Vbus 11.0、Vboost 24.2558；LSB 16.607/0.3223/8.864/19.547 mV | R1/R6=100k/5.1k、R2/R7=100k/10k、R3/R8=100k/4.3k（BOM R8 C17667 4.3k ±1%） | ✓ |
| 27 | R8 4.3k | 4.3k 1%（README:19、ECO-005 E5-11、验收表:30） | BOM R8 `4.3kΩ ±1% 0805 C17667`；网表 `VBOOST_DIV={R3-2,R8-1,RS3-1}` | ✓ |
| 28 | C_BKIN 100pF | 100 pF/50 V C0G 0805 C273672（README:19、docs/20:48、docs/14:150） | BOM C_BKIN `100pF/50V C0G 0805 … C273672`；网表 `BKIN` 含 C_BKIN-1 | ✓ |
| 29 | D13/RQ8GS/RQ7G | D13 BZT52C12；RQ8GS 10k；RQ7G 10k（README:19、docs/20:45、docs/14） | 网表 `Q8_G={D13-2,Q8-1,Q9-3,RQ8GS-1}`、`RECT_P` 含 D13-1/RQ8GS-2；BOM D12/D13 C541639×2、RQ7G/RQ8GS 10k | ✓ |
| 30 | TVS1/R9/TVS6 | TVS1 SMBJ28A；R9 22Ω/1W 2512；TVS6 SMAJ33A（VIN_U9→PGND）；`VIN_U9={R9-2,U9-1,TVS6-1,C_A1-1}`（README:19、docs/14:148-150、docs/20:44） | BOM TVS1 SMBJ28A（BOM C178227 / EDA C356769）、R9 C175252、TVS2–6 SMAJ33A C143131；网表 `VIN_U9` 四脚、`TVS6-2∈PGND` | ✓（主/备料号小差 R2R-12） |
| 31 | C_DEC_U8 电源域 | C_DEC_U8 5V_SEC↔GND；U8 VCC=5V_SEC（ECO-005 E5-03、docs/19:193） | 网表 `5V_SEC` 含 `C_DEC_U8-1`、`U8-8`；`GND` 含 `C_DEC_U8-2` | ✓ |
| 32 | U4 VDD1 / C_A5 | VDD1=3V3、C_A5 3V3↔GND1、VDD2=5V_PRI（docs/20:52） | 网表 `3V3` 含 `U4-1,C_A5-1`；`GND` 含 `C_A5-2,U4-4`；`5V_PRI` 含 `U4-8` | ✓ |
| 33 | 输出链/F2 位置 | `VOUT_PRE→F2→VOUT_F→Rsh→VOUT`；`VOUT_F={F2-2,Rsh-1,U7-8}`、`VOUT={J2-1,R1-1,R5-1,Rsh-2,U7-1}`（ECO-005 E5-08、docs/19） | 网表逐脚一致；`VOUT_PRE` 含 F2-1 | ✓ |
| 34 | 隔直/T1_P | `SW_A` 经 C_DC1∥C_DC2 到 `T1_P`，R_DC 100k 跨接；`T1_P={C_DC1-2,C_DC2-2,R_DC-1,T1-1}`（docs/20:50） | 网表 `SW_A` 含 C_DC1-1/C_DC2-1/R_DC-2；`T1_P` 一致；BOM 2×4.7µF/63V C3767651、R_DC 100k C149504 | ✓ |
| 35 | T1 Lm 验收 | Lm 1.4–2.1 mH（docs/20:55、ORDER:139,148,210）vs ECO-005:49 "1.2–2.0 mH 均可" | 两说并存，AL=3000→1.2 mH <1.4；ORDER O-06 待负责人 | ⚠ R2R-08 |
| 36 | 案例 3 两变体 | vout 23/23、iout 22/23（OCP 1.16 A FAIL）（验收表:42、docs/13:62、SKILL.md:143-144、cases/README:109-110） | 本次复跑逐字节相同：vout `rule_pass 23/23, failures []`；iout `22/23, failures [OCP in [1.05,1.35]*Iout:1.16]` | ✓ |
| 37 | 规则/计算/Skill 单测 | calc 7、rule 23/23、Skill 8（docs/20:28-30、验收表:41,43） | run_all：`Ran 7 OK`、`23/23 PASS`、`Ran 8 OK` | ✓ |
| 38 | 固件参数状态/版本 | app_ctrl_params.h v1.4 生效、无 pending；sim_report v1.4；eco003_params v1.4-effective（ECO-005 E5-38） | 见 §2 R2-20 | ✓ |
| 39 | 规则失败披露（正文） | SKILL.md:143-144、cases/README.md:118-119、docs/13:62、验收表:42 写"须重定 RP1/Rsh/INA240 或 ECO 豁免" | 四处一致；`impact.md` 必须改清单一致 | ✓ |
| 40 | 日志/证据路径 | `tools/test/last_run.log`（6 处文档引用）；hal_stub/syntax_check（验收表:33、README:57） | hal_stub/syntax_check 已入库；last_run.log **未入库（ignored）** | ⚠ R2R-01 |

---

## 6. 过期 / 不一致清单（文件:行 → 应为）

| 文件:行 | 现写 | 应为（源头） |
|---|---|---|
| `tools/skill/power-design-skill/SKILL.md:142` | 131 器件/73 网络/346 引脚；59/59；0 error/6 warn（…27 个 NC）；BOM v1.2/v1.3（待评审项） | 137/73/356；61/61；0 error/4 warn（ATTRMATCHCODE 3 组 89 件、CHECKFLOATPIN 29 脚）；BOM v1.4 78 行/211 件/137 覆盖/C99=0/35 项（+历史 v1.2/v1.3） |
| `SKILL.md:177` | app_logic 175 项 + core 25 项 | app_logic 208 + core 25 + bsp_logic 88 = 321 |
| `SKILL.md:179` | F2 为 1.1A PTC；Q8 栅源 100k 上拉接 RECT_P（BOM v1.3） | F2 C49326266 60 V/2.0 A；RQ8GS 10k + D13 BZT52C12 钳位（BOM v1.4） |
| `tools/skill/power-design-skill/cases/README.md:91` | 131 器件/73 网/346 引脚；0 error/6 warn | 137/73/356；0 error/4 warn |
| `cases/README.md:92` | 59/59 关键网 | 61/61 |
| `cases/README.md:94` | 仅列 BOM v1.2、v1.3 | 增 BOM v1.4（78 行/211 件，35/35）+ 保留 v1.2/v1.3 |
| `cases/README.md:95` | 日志 `.workbuddy/overnight/last_test.log`；app_logic 175/175 + core 25/25 | `tools/test/last_run.log`；321 checks（25+208+88） |
| `tools/eda/README.md:33` | 后续：`main_power/` 待 ECO-003 批准后开工 | 已交付（v1.4：4 页/137 器件/73 网，`verify_main.py` 61/61） |
| `tools/eda/main_power/export_main_power.js:3`、`tools/eda/case1_555/export_case1.js:2` | `const base='D:/work/AI_EDA/...'` | 由环境变量/参数或 `process.cwd()` 推导的仓库相对输出目录 |
| `hardware/eda/main_power/README.md:17,34,62,129` | F2 `60R150`（60 V/1.5 A） | 符号为占位保留可，但规格写 C49326266 2920L200/60GR 60 V/2.0 A hold/4 A trip（60℃ 1.32 A），并注明 BOM v1.4 拍板 #1 |
| `docs/ECO/ECO-005.md:42` | E5-08 "首选 Littelfuse 60R150：60 V/1.5 A hold/3 A trip；或 60R110" | 增注"负责人 2026-12-19 拍板 #1：最终选 2920L200/60GR C49326266（60 V/2.0 A hold/4 A trip，60℃ 1.32 A，备选 C50766776）" |
| `docs/ECO/ECO-005.md:49` | "AL 3000–5000 均可…Lm 1.2–2.0 mH 均合格" + "验收 Lm 1.4–2.1 mH" | 统一为"验收 AL 3500–5000 / Lm 1.4–2.1 mH；AL=3000（1.2 mH）须加绕 21–22 匝或改选"（O-06） |
| `firmware/README.md:100` | "不含 Buck 损耗与 Vout 10 k 预负载约 0.02 W" | 10 k 预负载已经 Iout 计入（0.0625 W@25 V/0.30 W@55 V）；实际差 = P_R5 − P_buck_loss ≈ −0.02 W@12 V…+0.26 W@55 V（阈值口径偏移 −1%…+17%） |
| `docs/15:208`、`firmware/README.md:138`、`docs/20:62` | "每 tick 约 5–6 次 64 位软件除法" | 常规 6 次 u64（+1 次 u32）；Buck/Boost burst 激活时 8 次 u64（+2 次 isqrt）；估算相应上修（约 30–70 µs） |
| `docs/14:105` | "目标 80–100 Hz" | Boost 标称 fc 144.2 Hz（30 V/25 W 最高 377 Hz），行内注"初稿目标，已被 ECO-003 取代" |
| `docs/14:129` | "不影响 200–300 Hz 环路" | Buck 标称 fc 336.7 Hz（参差 235.6–459.9 Hz），改"300–340 Hz"或删 |
| `docs/14:250`（及 `:244` "其余…E3…继续有效"） | "ADC 50kHz 中点采样，每 100µs 平均 5 组" | 加注"ADC 触发口径已被 E5-35 取代：TIM1_CC1 固定相位 ≈100 kHz、5 组=50 µs 窗" |
| `tools/eda/main_power/verify_main.py:37` | "# 42 critical nets" | 61（`key_nets_checked=61`） |
| `firmware/README.md:200` | "软启斜坡期 `vref<vset` 时 `dp=dff`（与 sim 一致）" | 固件 BUCK_SOFT 不启用 burst；该分支在 RUN 设定斜坡期（vref<vset）生效（sim 中对应软启期） |
| `.gitignore:11,22` | `*.log`、`*.zip` 无例外 | 增 `!tools/test/last_run.log`；`!hardware/eda/main_power/Schematic_main_power_svg.zip` 或 verify_main 缺 zip 回填 `svgs` |
| `tools/skill/power-design-skill/cases/README.md:4` | 仓库根目录 `D:/work/AI_EDA` | `<repo>`（本机示例另注） |
| `docs/20:60` 等 | "交接判据…与 sim_system 一致" | 可保留（第一级判据一致），补"Vboost≥Vset−1.5 V×10 ms→BUCK_SOFT 与后续 Buck 软启为固件自有阶段（sim D4 仅单级 Boost）" |

（`docs/18` 的 131/438 warn/BOM v1.2/175 项已在文首标"历史交付记录"，不计为不一致；`docs/17` ECO-003 草案"待批准"为夜间历史快照，未改。）

---

## 7. 新风险 / 测试质量 / 脚本评估

### 7.1 固件新逻辑审查（ECO-005 新增）

- **定点/溢出/除零（逐项核算）**：`ema_q8`：`(diff·alpha)>>16`，iout_q8≤1320×256≈3.4e5、diff·1298≈4.4e8；p_inst_q8≤60000×256=1.54e7、diff·3277≈5.0e10（int64）；右移后加回 int32 不溢出。`buck_burst_dp_q16`：`num=220·itgt_q8·vv`≤220×6.8e5×65000≈9.7e12，`num<<8`≈2.5e15<2^64；`den=(vb−vv)·vb>0`（由 `vb>vv+100` 保证），再判 `den==0`。`boost_burst_dp_q16`：`p2=p_est_q8×2`≤3.1e7（int32 安全）；`ptgt_q8≤512000`；`num≤512000×65000×2.56e7≈8.5e17<2^64`；`den=vv·vb²≥6.5e10`（vv≥30 V、vb≥1 V 钳位），再判 0。`isqrt_u64`：x≤2^32，`bit` 逐位收敛，x=0 返回 0；结果 floor 误差 ≤1 LSB Q16。**结论：无溢出、无除零、无浮点/除法指令（isqrt 仅移位加减）**。
- **EMA/状态机**：`clear_control_state`（`app_logic.c:141-174`）已含 `buck_i_load_est_q8 / boost_p_est_q8 / boost_handoff_ms / boost_handoff_done`；`enter_state(BOOST_SOFT)` 清 handoff 计数/完成位与 burst 标志；`enter_state(BUCK_SOFT)` 不清 `buck_i_load_est_q8`（设计意图：软启期持续更新、RUN 首拍收敛，测试 `test_buck_burst` EMA 收敛验证）。`boost_p_est_q8` 在 `buck_control` 之前调用 `boost_control`，BUCK_SOFT/N 阶段均更新；STANDBY/FAULT 经 `clear_control_state` 归零。未见状态残留。
- **ISR 重入/并发**：新增代码均在 `app_logic_step` 内；`app_control_fault` 只写单字节 `volatile req_fault_code`，tick 消费后清（`app_control.c:115-116,143,169-171`）；主循环在请求未消费时再次置故障会被丢弃（丢的是重复请求，首个故障照常锁存）→ 可接受。`req_reset/out_on/out_off` 读-清窗口理论可丢一次按键/命令（既有模式，非本次新增）。无浮点/printf/动态内存在 tick 路径；`snprintf` 仅在 `app_logic_format_oled`（主循环）与 `app_cmd`。
- **静态内存**：新增字段使 `app_logic_ctx_t` 增加约 8+4+2+1 → `g_app`（`main.c:26` 静态）在 20 KB RAM 预算内（`g_app` 约 300 B 级）；`s_hdma_adc1` 为全局句柄符合 HAL 惯例。无新增全局缓冲。
- **`.h` 兼容块与 `#ifndef` 回退**：`app_logic.h` 保留 `#ifndef` 默认值（33/40/60 mA、5 mA、2×、α=1298/3277、220、350/2000 mW 等）与 `app_ctrl_params.h` 生成值一致（本次核对逐项相同），若生成失败有安全回落；但两套名字并存见 R2R-05。
- **ISR 预算**：新 burst 分支引入 2 次 64 位除法 + `isqrt`（约 32 轮）；文字估算 5–6 次应更新（R2R-06）；R-05（EVT 必测 ≤35 µs）仍为放行前硬项。

### 7.2 测试覆盖与断言实质抽查（≥15 条，含新增 321 项）

| # | 文件:行 | 输入/前提 | 断言对象 | 评价 |
|---|---|---|---|---|
| 1 | `test_app_logic.c:612-658` | 空载 RUN 后 vout=12032/12033/11968/11967、iout 41/40/39/60/61 | ±33 mV 滞回边界、40/60 mA 进出（严格） | 实质 |
| 2 | `test_app_logic.c:616-636` | 进入 burst 首拍 + 跌到下带 | `buck_burst=1` 且先 `buck_suspend=1`；恢复后 `buck_duty_q16 ≈ boost_dp_ref_q16`（±容差）且小于 dff | 实质（覆盖自适应脉冲与"先暂停"） |
| 3 | `test_app_logic.c:680-690` | iout 0→100 mA 阶跃 | 2.5 ms(0.5τ) 后 est 30–50 mA；50 ms 后 95–101 mA | 实质（EMA τ 实测） |
| 4 | `test_app_logic.c:703-714` | BOOST_SOFT 首拍 | `k_boost_q16 == ps_boost_k_q16(vbus,65000)×18`，≠旧"运行 vbref×18"，>4×ps_boost_k_q16(vbus,65000) | 实质（直接鉴别 R2-04 旧缺陷） |
| 5 | `test_app_logic.c:740-772` | vboost=Vset−1.6 V 250 ms；−290 mV；随后 ≥−1.5 V | 不切 K；约 95–112 tick 后 `handoff_done=1` 且 `k_boost==k_nom` 仍 BOOST_SOFT；再约 90–112 tick 进 BUCK_SOFT | 实质（全链路 E5-30） |
| 6 | `test_app_logic.c:786-814` | vboost=66.5/66.501/66.3/66.299 V | 守卫严格边界、200 mV 回差、封波即 duty=0 且回调写 0、不误 FAULT | 实质 |
| 7 | `test_app_logic.c:850-910` | p_est 0.192 W、1.5/1.512/1.0/0.996/1.008 W；vboost ±299/300 mV | 进/出阈值严格不等式、±300 mV 边界、duty=0 回调写 0 | 实质 |
| 8 | `test_app_logic.c:923-949` | p_inst/EMA 阶跃；p_est=0→clamp 0.35 W；p_est=1.2 W→clamp 2.0 W | 1 ms 后 est 450–650 mW；20 ms 后 1380–1395 mW；dp 与参考公式差 ≤120/150 Q16 | 实质（覆盖 clamp 上下限） |
| 9 | `test_app_logic.c:1107-1150` | 下调 VBset 65→60 V、Vboost 物理泄放（`v -= v/50000`/tick） | 初期不按 60 V 提前守卫；50 ms 仍 RUN；Vboost>新 VBset+3 V 不误锁存；0.6 s 后守卫解除并恢复脉冲 | 实质（E5-31 物理泄放） |
| 10 | `test_app_logic.c:1068-1104` | 下调 Vset 24→12 V，空载/卡高 | 50 ms 不误报；0.6 s 卡高 → FAULT(VOUT_OVP) | 实质（包络行为） |
| 11 | `test_app_logic.c:594-596` | Vref=55 V、Iset=1 A | `exp==454`；`ilim_ma==exp`（不再恒真） | 实质 |
| 12 | `test_bsp_logic.c:90-139` | 33 条 `bsp_uart_parse` 输入（超精度/非法/超长） | 返回码+命令 id+数值逐项相等；60 字符超长 → ERR_CMD | 实质 |
| 13 | `test_bsp_logic.c:141-225` | ≥40 条串口命令（GET/STAT/SET V/I/VB/OUT/RESET/SAVE/HELP/未知/CSV/RATE） | 精确回显字符串、设定值变化、越界/联锁/状态机拒绝后设定不变 | 实质 |
| 14 | `test_bsp_logic.c:288-300` | `bsp_adc_init()` 于 hal_stub | `dma_null==0 && mismatch==0 && start_calls==1 && start_ok==1`；NVIC 使能且优先级 2；`g_stub_dma_last==&s_hdma_adc1` | 实质（负向实验已证可鉴别） |
| 15 | `test_bsp_logic.c:302-340` | `bsp_adc_scale/convert` 0/满量程/12 V 典型点/负偏置 | FS 80040–80048 mV、1.32 A、36.3 V、12.00 V 等范围断言 | 实质（个别常量恒等式偏弱，见 R2R-13） |
| 16 | `test_bsp_logic.c:348-372` | `app_control_fault`、PB13 低 | 仅写请求码不改 logic；下一 tick → FAULT(VBUS_OVP) 清请求；PB13 低 → 进 tick → FAULT(HW_OCP) | 实质 |
| 17 | `test_bsp_logic.c:235-283` | set_vset/vbset/iset 边界、步进、联锁（22 例） | 返回码（OK/ERR_RANGE/ERR_INTERLOCK）+ 值更新/不变 | 实质 |
| 18 | `test_ps_ctrl_core.c:40-65` | 200 步 Buck/Boost 混合阶跃 | Q31 整数 biquad 对独立 double 参考 max_err<0.01 duty；reset 清历史 | 实质（参考实现为独立运算） |
| 19 | `test_app_logic.c:206-270` | 上电全流程 | INIT 50 ms→INV_START→20 ms→BYPASS→20 ms→BOOST_SOFT→BUCK_SOFT→RUN；各拍输出/回调计数 | 实质 |
| 20 | `test_app_logic.c:1060-1104` 等 | 保护计数/超时/复位阻塞/CC 冻结/PS 掩码 | 逐样本边界（严格 >/<、9/10、49/50、2/3） | 实质（Round1 抽查延续，未退化） |

**覆盖缺口**：burst 退出后的 duty 恢复/负载阶跃（R2R-02）无断言；`BOOST_DUTY_SLEW` 语义无固件侧测试；`isqrt_u64` 仅通过 dp 间接校验；`app_logic.c` 的 `vbref<vbset` burst 分支无测试。**无恒真断言残留**（`grep "CHECK(.*||"` 为空）。

### 7.3 `run_all.sh` 可移植性 / 日志

- 相对根、`AI_EDA_PY`/`AI_EDA_GCC` 覆盖、缺失即 exit 2、失败传播（`FAIL=1` + `exit $FAIL`）均实测有效；`set -u` 无 `set -e` 但每步 `||` 处理，未发现误吞失败。
- 不写 `last_run.log`（已实测 hash 不变）→ 无"每次跑测脏文件"问题；代价是日志可能过期（当前未过期）。建议保持"不自动写"，但在 `last_run.log` 头部写明生成方式/提交要求，并将文件纳入 git（R2R-01）。
- `ut_*` 测试夹具目录被忽略（6 个），不污染 `git status`；建议 `test_skill.py` teardown 删除亦可（非必须）。
- `export_*.js` 硬编码见 R2R-09。

---

## 8. 评审结论

**CONDITIONAL（不建议按现 HEAD `00f5992` 直接打 `order-ready-v1.4`；器件"可先购子集"不受本项目阻断，但 tag 前置条件未满足）**

依据：

1. **Round 1 R2 24 项**：✅ 18 / ⚠ 5 / ❌ 1。全部 BLOCKER 均有据：R2-01（DMA 链接+IRQ+空保护，负向实验证明桩可暴露）、R2-02/R2-03（硬件钳位/C_BKIN 100 pF，网表/BOM 核实）已关闭；R2-04/06/07/12/13/14/15/16/17/18/19/20/22/24 关闭；R2-05 稳态与阈值已对齐但瞬态不等价；R2-08/R2-09/R2-21/R2-23 部分残留；R2-11（MINOR）未处置。
2. **全量回归**：`bash tools/test/run_all.sh` 实测 43.5 s、`ALL_PASS`，calc 7 / rule 23 / Skill 8 / BOM v1.4 78-211-137-65+13-C99=0-DNP4/30-35/35-242.18–414.64 / core 25 + app_logic 208 + bsp_logic 88 / syntax_check PASS / sim_loops 65+13 / D1–D4 / tol Buck 48(pass_fc460)/Boost 192 + Vbus 复核全部与文档宣称一致，`git status --short` 保持干净、生成物稳定。
3. **新增 3 项 MAJOR（须 ECO-006 或文档/证据修订后关闭）**
   - **R2R-01**：`tools/test/last_run.log` 仍被 `.gitignore:11 *.log` 忽略未入库（6 处文档把它当权威证据）；`Schematic_main_power_svg.zip` 仍被忽略，新克隆跑 `verify_main.py` 会把入库 `verify_main.json.svgs` 改为 `[]`。
   - **R2R-02**：固件 Boost 电压环 duty slew 恒开（`app_logic.c:807`，0.005/tick）而 `sim_system.py:355-358` 仅软启期 slew → D4 "light→6.5 W/25 W"模式切换 PASS 不代表固件；固件等价恒 slew 模型下 light→25 W Vboost 最低 56.05 V（sim 63.28 V）、iL 峰 6.59 A（sim 1.70 A，超 L2 Isat 2.5 A），burst→重载阶跃存在深跌/饱和/过冲风险且无测试覆盖。
   - **R2R-03**：`SKILL.md`（v0.3，:142,177,179）与 `cases/README.md`（:91-95）仍为 v1.3 证据（131/346/59/59/6 warn/175 项/BOM v1.3/F2 1.1 A/RQ8GS 100k/`.workbuddy/overnight/last_test.log`），与 v1.4 源头及其他入口冲突。
4. **MINOR/NIT 9+4 项**（R2R-04…R2R-13）建议随 ECO-006 一并修：Boost `p_inst` 口径说明与量化、32 个未引用参数宏（R2-11）、ISR 除法次数/估算更新、F2 口径分裂（ECO-005:42/EDA README vs BOM 2.0 A）、T1 Lm 阈值冲突（O-06）、export_*.js 硬编码、docs/14 残句与注释等。

**放行条件（建议）**：关闭 R2R-01（`.gitignore` 例外或补文件，新克隆可复现）、R2R-02（改固件 slew 策略或以恒 slew sim 重跑 D4 并更新报告/测试）、R2R-03（重写 SKILL/cases 证据段）并重跑 `run_all.sh` 保持 ALL_PASS 后，可由 Round 3 终审签字并打 `order-ready-v1.4`；R2R-04…R2R-13 可在同轮或打 tag 前完成。真实 STM32CubeF1 HAL 编译（R-06）、EVT（封波时间、ISR ≤35 µs、ADC 相位、负载阶跃、T1/L1–L3 来料）与 PCB 布局/Gerber（R-07）仍按 `docs/20`/`验收表` 如实列为未完成项，不得因本复审而声称已完成。
