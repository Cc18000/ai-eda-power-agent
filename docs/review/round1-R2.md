# Round 1 对抗性评审 · R2（计算 / 仿真 / 固件 / 文档一致性与证据）

| 项 | 内容 |
| --- | --- |
| 角色 | 独立评审员 R2（计算/仿真/固件/文档一致性与证据审查） |
| 日期 | 2026-12-19 |
| 评审对象 | HEAD `48f2ffb`（基线 v1.3 + ECO-004；前序 `e716c55` EDA 栅格对齐、`dcce809` BOM v1.3） |
| 评审方式 | 只读审查 + 在 `.workbuddy/overnight/tmp_R2/` 临时副本内复跑会写文件的脚本；**未修改任何项目文件**（`git status --short` 仅显示评审前已存在的未跟踪目录 `docs/review/`） |
| 工具 | Python `D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe`；gcc `D:/tool/soft/mingw64/mingw64/bin/gcc.exe`；bash |

## 0. 执行命令与实测结果

| # | 命令 | 实测结果 | 耗时 |
| --- | --- | --- | --- |
| 1 | `bash tools/test/run_all.sh`（完整输出存 `.workbuddy/overnight/tmp_R2/run_all.log`） | **退出码 0，`RESULT: ALL_PASS`**；calc 7 tests OK；rule_check 23/23；Skill 7 tests OK；BOM v1.2 `rows=76 pass=True locked=65 warnings=3`、v1.3 `rows=63 qty=155 pass=True eda=131/131 lcsc_filled=59 lcsc_missing=4 checks=20/20 warnings=6`；gen_fw_params 重写 `app_ctrl_params.h`（与入库文件逐字节一致）；core `25 checks, 0 failed`；app_logic `175 checks, 0 failed`；sim_loops `Bode pass 41/41; Step pass 11/11`；sim_system `[D1] no-load pass True`、`[D2] required pass True`、`[D4] all required pass True`、`[tol buck] n=48 pass=40 pass_fc460=48`、`[tol boost] n=96 pass=96` | **33 s** |
| 2 | `python tools/calc/power_calc.py --check`（临时副本） | 7 项 `[PASS]`，exit 0 | <1 s |
| 3 | `python tools/skill/power-design-skill/scripts/rule_check.py`（临时副本） | `23/23 PASS` | <1 s |
| 4 | `python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=36 --tag case3_vout_36V --outroot <tmp>`；`--change Iout_max=0.5 --tag case3_iout_0p5A --outroot <tmp>` | 两变体 exit 0；生成的 `impact.json`/`impact.md` 与入库 `cases/case3_*` **逐字节相同**（`cmp` 无差异） | <2 s |
| 5 | `rule_check.py --params <tmp>/params_i05.json`（spec.Iout_max=0.5，其余同 `params.json`） | **`22/23 PASS`**，`[FAIL] OCP in [1.05,1.35]*Iout: 1.16`（允许 0.525–0.675 A）→ 见 R2-07 | <1 s |
| 6 | `python tools/eda/main_power/verify_main.py`（仓库副本内） | exit 0，`pass: true`；`components 131 / nets_total 73 / pin_connections 346 / key_nets 59/59 / drc errors 0 warnings 6`；重生成的 `verify_main.json`、`drc_summary.json`、`BOM_main_power.csv`、`bom_crosscheck.csv` 与入库文件 **逐字节相同** | ~1 s |
| 7 | `python tools/eda/main_power/compare_netlists.py logs/v1_baseline/... hardware/.../Netlist_main_power.net` | `equivalent: true`；`cmp` 确认 v1/v2 网表 **逐字节相同** | <1 s |
| 8 | 删除副本内 `Schematic_main_power_svg.zip` 后重跑 `verify_main.py` | 仍 `pass: true`，但 `svgs: []`（该 zip 被 `.gitignore:22 *.zip` 忽略、未入库）→ 见 R2-09 | ~1 s |
| 9 | `gcc -std=c99 -Wall -Wextra -Werror -fsyntax-only -Ibuild/hal_stub ... bsp_adc.c bsp_pwm.c app_control.c app_cmd.c main.c` | exit 0（但桩 `build/hal_stub/stm32f1xx_hal.h` 不含 `__HAL_LINKDMA`/不实现 `HAL_ADC_Start_DMA`，**掩盖 R2-01**） | <1 s |
| 10 | 数值复算脚本（Q31 系数、K_Q16、增益调度、ADC K、短路 dI/dt 等，见正文） | 见 §2 | — |

---

## 1. 全量回归真实性

### 1.1 结论

- `run_all.sh` **真实执行、33 s 完成、退出码 0**；各段输出与宣称一致：calc 7、规则 23、Skill 7、BOM v1.2/v1.3 自检、gen_fw_params、core 25、app_logic 175、sim_loops 41+11、sim_system D1/D2/D4/tol。
- `CHECK` 宏计数与运行结果一致：`test_app_logic.c` 含 1 个宏定义 + **175** 个 `CHECK(` 调用；`test_ps_ctrl_core.c` 含 1 + **25** 个；没有 `#if 0`/`try-except` 式吞断言（C 测试 `g_fails` 非 0 时 `main` 返回 1，`run_all.sh` 以 `|| FAIL=1` 传播；Python 单测为真实 `unittest` 断言，`change_spec` 变体输出已 `cmp` 验证非空）。
- **但“测试全过”不等于“固件按仿真算法实现”**：175 项只链接 `app_logic.c + ps_ctrl_core.c`，不编译 `app_control.c / app_cmd.c / bsp/*.c / main.c`；且测试期望值在 Boost 软启增益处直接复刻了与仿真不一致的公式（R2-04）。`app_control/app_cmd/bsp/main` 唯一的“检查”是未入库的 `build/hal_stub` 语法检查（R2-09），无法覆盖 R2-01 这类运行时缺陷。

### 1.2 抽查的断言（≥15 条，输入 → 断言对象 → 是否实质）

| # | 文件:行 | 输入/前提 | 断言对象 | 评价 |
| --- | --- | --- | --- | --- |
| 1 | test_app_logic.c:216-219 | 复位后推进 500 tick | 前 499 tick 仍 INIT，第 500 tick 进入 INV_START | 实质（边界精确） |
| 2 | test_app_logic.c:225-236 | vbus=19000 mV | INV_START 稳定 199 tick 仍在、第 200 tick 进 BYPASS；BYPASS 再 200 tick 进 BOOST_SOFT | 实质 |
| 3 | test_app_logic.c:296-306 | vbus=0 保持 | 298 ms 不超时且非 FAULT；300 ms → FAULT(BOOT_INV_FAIL)，回调计数=1、码=0x06，inv/moe/bypass 全 0 | 实质 |
| 4 | test_app_logic.c:316-332 | BYPASS 末 0.8 ms 拉低 vbus=17000 | `cnt_vbus_uv==8`、仍未 UVLO；下一 tick 触 BOOT_INV_FAIL | 实质（测了“复核优先于 10 次 UVLO”） |
| 5 | test_app_logic.c:343-365 | vout=14000/14001 mV（vset=12000） | 14000 不触发；连续 2 次 14001 → FAULT(VOUT_OVP)，HAL 全关 | 实质（严格大于边界） |
| 6 | test_app_logic.c:380-386 | vboost=68001（vbset=65000） | 连续 3 次 → FAULT(VBOOST_OVP)；68000 不触发 | 实质 |
| 7 | test_app_logic.c:396-416 | vbus=17500/17499、27500/27501 | 连续 10 次才 FAULT；9 次不触发 | 实质 |
| 8 | test_app_logic.c:426-442 | iout=1250/1300 mA | 1250 不触发；连续 50 次（5 ms）1300 → OCP_SW_ABN；中途回落清零 | 实质 |
| 9 | test_app_logic.c:452-468 | `bkin_flag=1` 单 tick 脉冲 | FAULT(HW_OCP) 锁存、HAL 关断、`on_fault` 仅 1 次；无输入 200 tick 仍锁存 | 实质 |
| 10 | test_app_logic.c:471-488 | RESET 时 vbus=21000 / 1000 | 未放电 → `reset_blocked=1` 且仍 FAULT；放电后 → INIT、fault=NONE、50 ms 后回 INV_START | 实质 |
| 11 | test_app_logic.c:549-568 | BOOST_SOFT 卡 vboost=21000；BUCK_SOFT 卡 vout=0 | 398/498 ms 不超时，400/500 ms → BOOST_FAIL/BUCK_FAIL，全关 | 实质 |
| 12 | test_app_logic.c:578-597 | 进入 BUCK_SOFT 后 10 tick；随后 vset=55000 | vref==宏值（500）；ilim==min(Iset,1A,25W/V,800)；`exp` 断言 | 第 3 条 `exp==454||ILIM<454` 恒真（R2-17）；`ilim_ma==exp` 实质 |
| 13 | test_app_logic.c:612-637 | iout=0；vout=12032/12033/11968/11967 | +32 mV 不封、+33 mV 封（duty=0）、−32 mV 保持、−33 mV 恢复 | 实质 |
| 14 | test_app_logic.c:641-658 | iout=41/40/39/60/61 | 40 不进 burst、39 进、60 保持、61 退出 | 实质 |
| 15 | test_app_logic.c:672-678 | BOOST_SOFT 首 tick | `k_boost_q16 == ps_boost_k_q16(vbus, max(vbref,30V)) × APP_BOOST_SOFT_K_MULT` | **实质但断言了与 sim 不一致的公式（R2-04）**；标签写 “(16)” 实际 18 |
| 16 | test_app_logic.c:705-728 | vboost=66500/66501/66300/66299 | guard 精确 1.5 V 边界、0.2 V 回差、解除后恢复脉冲 | 实质 |
| 17 | test_app_logic.c:748-788 | 299/300 mV、Pout 1.008/0.996/1.5/1.512 W | boost_suspend 边界与 1.0/1.5 W 迟滞 | 实质（但仅测了阈值，未测自适应脉冲，见 R2-05） |
| 18 | test_app_logic.c:811-840 | iout=600 mA（Ilim=300）→ 60 tick → iout=100 | 进 CC、`memcmp` 验证 biquad 状态冻结、duty 钳 0；退出后 duty 增量 ≤ `BUCK_DUTY_SLEW_Q16` | 实质 |
| 19 | test_app_logic.c:846-854 | vout=0 持续 80 tick | biquad 状态冻结、duty==`BUCK_DUTY_MAX_Q16`、未误入 CC | 实质 |
| 20 | test_app_logic.c:953-969 | 12 V/0 A/0.5 A 设定 | 4 行字符串精确比对与 ≤21 字符 | 实质 |
| 21 | test_ps_ctrl_core.c:44-58 | 200 步混合阶跃（Buck） | Q31 整数 biquad 对 double 参考误差 <0.01 duty（实测 0.00049） | 实质（参考实现是独立 double 运算，但 `ref_init` 为空函数，见 R2-17） |
| 22 | test_ps_ctrl_core.c:79-86 | Vout=12/24/30/36/48/55 V、Iset=1 A | `ps_ilimit_ma` 精确值 1000/1000/833/694/520/454 | 实质 |
| 23 | test_ps_ctrl_core.c:89-98 | Vboost=65/35 V、Vbus=21.5/19.76 V | `ps_buck_k_q16`/`ps_boost_k_q16` 比例与 K_nom（±2/±5） | 实质 |
| 24 | test_ps_ctrl_core.c:101-109 | 9 组保护掩码输入 | 逐位 `& PS_FLT_*`，含 67.5 V 不报 / 68.5 V 报、72.5 V 绝对报 | 实质 |
| 25 | test_skill.py:40-62 | 18 种单点违例注入（deepcopy params） | 对应规则必须由 pass 变 fail | 实质（非空断言） |

> 未发现“空断言/全部被吞”的造假；问题在覆盖范围与期望值本身（R2-05/R2-17）。

---

## 2. 数值一致性矩阵（宣称值 vs 源头值）

| # | 项 | 宣称值（文件:行） | 源头值（文件 / 实测） | 判定 |
| --- | --- | --- | --- | --- |
| 1 | Buck fz1/fz2 | 100.70/149.95 Hz（ECO-003:33；SKILL.md:65；app_ctrl_params.h:62 注释） | `loop_params.json` 100.70038/149.94906；`loop_params_discrete.json` 同 | ✓ |
| 2 | Buck fp1/fp2、K_nom | 25000/80000 Hz、5.2811（同上） | 25000.0/80000.0、5.2811407；Q16 346105（app_ctrl_params.h:55，5.281143） | ✓ |
| 3 | Boost fz1/fz2、fp1/fp2、K | 51.73/206.46、7913/22077、1.2785（ECO-003:34；SKILL.md:66） | 51.72727/206.46202、7912.909/22076.964、1.27852136；Q16 83789 | ✓ |
| 4 | Q31 系数 b/a | app_ctrl_params.h:63-67 | `loop_params_discrete.json` b/a ×2^31 复算：Buck/Boost 8+8 个系数差异均 <1e-9 | ✓ |
| 5 | Buck 增益调度 | `K_nom×(65/Vboost_meas)`（ECO-002:20；SKILL.md:70；ps_ctrl_core.c:60-66） | 代码同；vboost=30 V 时 K=749894（1.08× 预期？65/30=2.1667→346105×2.1667=749894 ✓） | ✓ |
| 6 | Boost 增益调度（正常模式） | `K_nom×(Vbus/21.5)×(65/Vboost_ref)^2`（SKILL.md:71；ps_ctrl_core.c:68-79） | 代码同（`vk=max(vbref,30V)`，b 测试 21.5 V/65 V = K_nom） | ✓ |
| 7 | Boost 软启增益 | K×18，注释“参考冻结 65V”（ECO-003:43；app_ctrl_params.h:92,115） | 仿真 `sim_system.py:343` 冻结 65 V；**固件 `app_logic.c:509-516` 用运行中的 vbref**：vbref=22.65 V 时 k_eff=12,506,310 vs 仿真 1,518,858（**8.23×**）；30 V 时 4.69× | ✗ R2-04 |
| 8 | Boost 软启交接 | `|Vboost−Vset|<0.3 V` 连续 10 ms 切回 K_nom（ECO-003:43；app_ctrl_params.h:94-95） | 固件 `app_logic.c:752-760` 用 `vboost ≥ Vset−1.5 V`（回差 1.8 V）后直接进 BUCK_SOFT；`BOOST_HANDOFF_*` 未被引用 | ✗ R2-06 |
| 9 | Boost 软启斜坡 | 0.4 V/ms（app_ctrl_params.h:44；docs/14:168） | `app_logic.c:750` `ramp_toward(..., 400)`；测试 1 ms 推进 400 mV | ✓ |
| 10 | Buck 软启斜坡 | 0.5 V/ms（ECO-003:23；app_ctrl_params.h:45；app_logic.h:91） | `app_logic.c:775`；测试 10 tick → vref=500 mV | ✓（docs/14:168、docs/15:66 写 1 V/ms ✗） |
| 11 | 软启限流 | `min(Iset, 0.8 A, 25 W/V)`（ECO-003:23；app_ctrl_params.h:48） | `app_logic.c:779-781`；测试 55 V→454 mA、Iset=200→200 mA | ✓（docs/14:168、docs/15:66 写 0.3 A ✗） |
| 12 | 超时 | 300/400/500 ms（app_ctrl_params.h:42,49,50） | `app_logic.c:721,761,790`；测试 298/398/498 ms 不超，+2 tick 触发 | ✓ |
| 13 | 预充/旁路时序 | Vbus 18–25.5 V 稳定 20 ms → BYPASS；PB14 吸合后再 20 ms 复核（docs/14:235；docs/15:59-61） | `app_logic.c:712-740`；测试 tick 精确到 199/200 | ✓ |
| 14 | Buck burst 迟滞 | 33 mV（ECO-003:18；app_ctrl_params.h:81,109） | `app_logic.c:383,393` 用 `APP_BUCK_BURST_BAND_MV=33`；测试 12032/12033/11967/11968 | ✓（firmware/README.md:51,66 仍写 ±40 mV ✗） |
| 15 | Buck burst 电流阈值 | 进 <40 mA / 出 >60 mA（ECO-003:17） | `app_logic.c:362,365`；测试 39/40/41、60/61 mA | ✓（firmware/README.md:51,112 写 80 mA ✗） |
| 16 | Buck burst 自适应小脉冲 | IMIN 5 mA、2×、τ 5 ms（app_ctrl_params.h:84-86；eco003_report:99） | 固件零引用；sim `sim_system.py:184-191` 使用 | ✗ R2-05 |
| 17 | Boost burst 阈值 | 1.0 W 进 / 1.5 W 出；±300 mV（ECO-003:44） | 阈值在 `app_logic.c:535-548` ✓；但功率口径：固件用 Buck 输出 `vout×iout/1000`（不含 22 k 泄放 0.19 W、效率），sim 用 Boost 输出 `vo²/rtot`（含 22 k） | 阈值 ✓ / 口径 ✗ R2-05 |
| 18 | Boost 守卫 | >Vset+1.5 V 封波，回差 0.2 V（ECO-003:43；app_ctrl_params.h:96,116） | `app_logic.c:523-529`；测试 66500/66501、66300/66299 | ✓ |
| 19 | Boost 绝对 OVP / 相对 OVP | 72 V 锁存；>Vset+3 V 连续 3 次（app_ctrl_params.h:33-34；ps_ctrl_core.c:89-91） | `app_logic.c:296-307`；测试 68000 不报、68001×3 报；72500 报 | ✓（相对阈值取 `max(vbref,vbset)`，与 ECO-003 “Vset”略有扩展，合理） |
| 20 | Vout OVP | >min(Vset+2 V,58 V) 连续 2 次（app_ctrl_params.h:31-32） | `ps_ctrl_core.c:85-87`；`app_logic.c:283-305`（相对阈值走 3.2 s 衰减包络）；测试 14000/14001 | ✓ 数值；口径偏差见 R2-14 |
| 21 | Vbus UVLO/OVP | 17.5 V / 27.5 V 连续 10 次（app_ctrl_params.h:35-36） | `ps_ctrl_core.c:93-94`；测试 17499/17500、27500/27501 | ✓ |
| 22 | 硬件 OCP | 1.16 A（params `OCP_threshold_A` 1.16；docs/14:138；README:17） | 2.9 V ÷ 2.5 V/A = 1.16 A；`app_ctrl_params.h:29` 1.16 A | ✓ 阈值（响应时间 ✗ R2-03） |
| 23 | 软 OCP | Iout>1.25 A 连续 5 ms（app_ctrl_params.h:30；app_logic.h:219） | `ps_ctrl_core.c:95`、`app_logic.c:321-322`；测试 1250 不报、1300×50 报 | ✓ |
| 24 | 分压比 | Vout 20.608、Vbus 11.0、Vboost 22.277（docs/14:126-128；bsp_adc.h:9-13） | `params.json` Vout_div_ratio 20.607843、Vbus 11.0、Vboost 22.276596；原理图 R1/R6=100k/5.1k、R2/R7=100k/10k、R3/R8=100k/4.7k | ✓ |
| 25 | ADC LSB / K | Vout 16.607 mV、Iout 0.322 mA、Vbus 8.864 mV、Vboost 17.952 mV（params；bsp_adc.h:51-54） | K=1088368/21125/580942/1176513 → 16.6072/0.32234/8.86447/17.95216（与理论 16.60705 等比差 <0.01%） | ✓ |
| 26 | 满量程 | Vout 68.0 V、Iout 1.32 A（params 68.005882 / 1.32） | ✓ | ✓ |
| 27 | ESR 纹波 / 损耗 / 效率 | 44.3 mV；6.66 W；η 79%（params 44.3181 / 6.664285 / 0.789533；验收表:24） | docs/14:199 写 6.64 W/79%（=6.64 为分项取整和，差 0.02 W） | ✓（舍入） |
| 28 | 器件 / 网络 / 引脚 | 131 / 73 / 346（docs/13:58、docs/18:10、docs/19:16、SKILL.md:133） | `verify_main.json`：components 131、nets_total 73、pin_connections 346，59/59 关键网，`pass:true` | ✓ |
| 29 | DRC | **6 warn / 0 error**（drc_summary.json total 6；SKILL.md:133；docs/19:359；docs/13:58） | 实测 6（SHOWDANDLING 2、ATTRMATCHCODE 3 组 83 件、CHECKFLOATPIN 1 组 27 脚） | ✓ 源头；但 docs/18:10、验收表:27,43,54、README:93、ECO-004:10,105 写 **438 warn** ✗ R2-08 |
| 30 | BOM | v1.3 63 行 / 155 件 / EDA 131/131 / LCSC 59+4 / 20 项检查（ECO-004:11；SKILL.md:133） | `bom_v1.3_check.json`：rows 63、total_qty 155、eda_covered 131、lcsc_filled_rows 59、pass true、problems 0；v1.2 76 行/184 件 pass | ✓（验收表:44、README:50 只列 BOM v1.2 ✗） |
| 31 | 测试数 | 175 / 25 / 7 / 7 / 23 / 41+11（docs/18:12；验收表:36 “200 项”） | 实测输出：175 checks、25 checks、7 tests、7 tests、23/23、41/41+11/11；175+25=200 | ✓ |
| 32 | 容差 D3 | Buck 48/48 单穿越、PMmin 40.6°、GMmin 12.53 dB、fc 235.6–459.9 Hz、严格≤450 为 40/48；Boost 96/96、PMmin 42.0°、GMmin 9.61 dB、fc 107.8–519.5 Hz（ECO-003:37-38） | `run_all` 输出 `[tol buck] n=48 pass=40 pass_fc460=48 worst_PM 40.6 worst_GM 12.53 fc 235.6–459.9`、`[tol boost] n=96 pass=96 worst_PM 42.0 worst_GM 9.61` | ✓ |
| 33 | D1 系统仿真 | 过冲 39.5–45.6 mV、回稳 2.8–108.0 ms、纹波 69.5–84.2 mVpp（ECO-003:19） | system_report §2 表一致；`Buck 12V/1.0A … pass False` 为 D2 边界样例不参与 required | ✓（模型≠固件算法 R2-05） |
| 34 | D2 系统仿真 | 55 V/0.45 A：−0.097 V / 153.6 ms / iLpk 0.59 A；12 V/1.0 A 不可达 9.577 V（ECO-003:24-25） | 输出一致（9.577–9.598 V 属同一工况） | ✓ |
| 35 | D4 系统仿真 | 空载峰值 66.339 V、158.3 ms；burst 64.705–65.326 V / 621.1 mVpp / 44.7 ms；guard 66.577 V；72 V@116.7 ms（ECO-003:45） | 输出一致 | ✓（模型≠固件算法 R2-04~06） |
| 36 | 输入/输出工作点 | Vbus 空载 19.76/21.65/23.55 V；Iin 1.32 A@24 V、1.44 A@22 V；η 79%（docs/14:21-26） | params：19.756/21.652/23.548；1.319345/1.439286；0.789533 | ✓ |
| 37 | 变压器 | ΔB 0.205 T、饱和裕量 3.7×、Lm 1.2 mH、Im_pk 0.205 A（docs/14:60-63） | params：0.2054 T、3.700097、1.2 mH、0.2054 A | ✓ |
| 38 | 环路目标/零极点（设计稿） | docs/14:162,164 与 docs/15:100-101 的 1.5k/2.5k、1.2k/2.4k、fc 200–300/80–100 Hz | ECO-003 生效值（第 1–3 行） | ✗ 过期 R2-08 |
| 39 | ADC 触发 | docs/15:14、docs/14:158 “50 kHz / 每 20 µs 一轮”；docs/15:4“50kHz 中点触发” | 固件 `bsp_adc.c:63` TIM1_CC1，`bsp_adc.h:14-17` 中心对齐每 20 µs 两次≈100 kHz；相位非中点 | ✗ R2-13 |
| 40 | 故障码表 | docs/15:114-127 含 0x09 IWDG_RESET、0x0A PARAM_ERR、0x0B | `app_logic.h:54-65` 仅 0x01–0x08、0x0B | ✗ R2-16 |

---

## 3. 问题清单

### [BLOCKER] R2-01 固件 ADC 未链接 DMA 句柄：`HAL_ADC_Start_DMA()` 必然空指针访问，固件不能运行

- **证据**
  - `firmware/bsp/bsp_adc.c:41-54` 只创建并 `HAL_DMA_Init(&s_hdma_adc1)`；`:57-65` 对 `s_hadc1` 先 `memset(...,0,...)`，只填 `Instance`/`Init`；`:79` 直接调用 `HAL_ADC_Start_DMA(&s_hadc1, (uint32_t *)(void *)s_adc_buf, BSP_ADC_GROUPS * 4u)`。
  - 全仓库无 `__HAL_LINKDMA(&s_hadc1, DMA_Handle, s_hdma_adc1)`，也未给 `s_hadc1.DMA_Handle` 赋值（`grep -n "LINKDMA\|DMA_Handle" firmware/` 只命中 `bsp_adc.c` 的 DMA 句柄本身）。
  - STM32F1 HAL 的 `HAL_ADC_Start_DMA()` 第一步即 `hadc->DMA_Handle->XferCpltCallback = ADC_DMAConvCplt; …`（`stm32f1xx_hal_adc.c`），`DMA_Handle == NULL` → 写/读地址偏移 0 → HardFault（或返回错误，ADC 永不启动，全部采样恒 0 → INIT 后 INV_START 300 ms 超时）。
  - 另外 `DMA1_Channel1_IRQn` 未使能、`main.c` 无 `DMA1_Channel1_IRQHandler`；`HAL_ADC_Start_DMA` 内部走 `HAL_DMA_Start_IT` 会打开 TC/HT/TE 中断。
  - 本地桩 `build/hal_stub/stm32f1xx_hal.h:86,176` 只声明 `DMA_Handle` 指针与 `HAL_ADC_Start_DMA` 原型，不含 `__HAL_LINKDMA`、不实现函数体，故 `gcc -fsyntax-only` 实测 exit 0 无法暴露该缺陷。
- **影响**：上板初始化阶段即 HardFault 或 ADC 全程无数据，10 kHz 控制环/保护/状态机全部失效——按现源码**固件不能运行**。
- **建议修复**：`firmware/bsp/bsp_adc.c` 在 `HAL_DMA_Init` 之后、`HAL_ADC_Init` 之前加入 `__HAL_LINKDMA(&s_hadc1, DMA_Handle, s_hdma_adc1);`；增加 `HAL_NVIC_SetPriority(DMA1_Channel1_IRQn, 2u, 0u); HAL_NVIC_EnableIRQ(DMA1_Channel1_IRQn);` 与 `void DMA1_Channel1_IRQHandler(void) { HAL_DMA_IRQHandler(&s_hdma_adc1); }`（`main.c`）；把 `build/hal_stub` 纳入 `tools/test/` 或至少补一个“`s_hadc1.DMA_Handle != &s_hdma_adc1` 则 `#error`/assert”的静态检查。
- **验证方法**：用真实 STM32CubeF1 HAL + `arm-none-eabi-gcc` 编译零警告；上板在 `bsp_adc_init()` 后断点检查 `s_hadc1.DMA_Handle != NULL` 且 `DMA_Channel1->CNDTR` 递减；`bsp_adc_read_avg()` 随电位器输入变化（Vout/Vbus/Vboost 合理），DMA1_Channel1 标志可被清除、无 HardFault。

### [BLOCKER] R2-02 Q8 旁路 P-MOS 栅源过压（−20.3…−24.2 V > ±20 V 绝对最大值），BOM v1.3 已定稿却无钳位

- **证据**
  - `docs/ECO/ECO-004.md:76-82`（EDA 实产网表）：Q8 S=`RECT_P`、G=`Q8_G`、D=`V_NTC`；Q9 D=`Q8_G`、S=次级 `GND`；RQ8GS 100 k 仅 `Q8_G↔RECT_P`；**无 Q8 G-S 钳位**。
  - `docs/ECO/ECO-004.md:86` 与 `:110`：Q9 导通时 Q8 栅极被拉到次级 GND，Vsg≈−(21.5~24) V，超 AOD4185 ±20 V；“当前 EDA 未在 Q8 G-S 间放置钳位…属电路改动，须新 ECO 改图”。
  - `hardware/bom/BOM_v1.3.csv` / `BOM_v1.3_summary.md` 已按“下单前对账版 63 行/155 件、自检 PASS”定稿，采购清单中没有 G-S 钳位器件；ECO-004 状态为“生效”。
  - 复算：RECT_P ≈ 0.948×Vin − Vf（22–26 V 输入）≈ 20.3–24.2 V，故 PB14 高时 |Vgs|≈20.3–24.2 V。
- **影响**：安全性/可靠性。旁路吸合瞬间 Q8 栅氧过压：击穿短路 → 失去 NTC 预充，上电对 C1(470 µF) 冲击电流可达数十 A（docs/14 E11 计算无预充峰值 ≈20 A，远超 L1 Isat 2 A 与 F1 2 A）；栅极开路 → 旁路常断，NTC 15 Ω 长期通过 ≈1.3 A 即 ≈25 W 发热烧毁。按现 BOM 下单/打板必现风险。
- **建议修复**：`tools/eda/main_power/gen_main_power.js`（NETS/PARTS）在 Q8 G-S 间加 12 V 钳位（如 D13 BZT52C12，C=`RECT_P`、A=`Q8_G`，与 RQ8GS 100 k 并）；或改分压驱动（Q9 漏极串 10–15 k 到 `Q8_G`、`Q8_G` 到 `RECT_P` 并 12 V 齐纳）；同步 `verify_main.py` KEY_NETS、重生成 `.eprj3`/网表/SVG/DRC、BOM v1.4（新增位号+采购行）并立 ECO-005；在 ECO-004 §7-1 标注“已闭环”。
- **验证方法**：`python tools/eda/main_power/verify_main.py` 关键网 pass；`python tools/bom/gen_bom.py` 自检 PASS；BOM 新增一行；EVT 用示波器（差分探头或先测 Q9_G/Q8_G 对 RECT_P）测旁路吸合与稳态时 |Vgs|≤12 V 且 ≥4.5 V 使 Q8 充分导通。

### [BLOCKER] R2-03 硬件 OCP “≤3 µs / 峰值 <1.3 A”与 `C_BKIN=100 nF` 直接矛盾；实算封波 7–37 µs，短路峰值可超 L3 Isat

- **证据**
  - `docs/14-硬件详细设计计算书.md:139-140`：“总计 **≤3 µs**…3µs 仅升 0.09 A，峰值 **<1.3 A**，安全（D6 3 A、L3 Isat 1.5 A）”；同页 `:141` “OUT 开漏上拉 10 k 至 3.3 V → PB12…**同时 100 nF 到地滤除毛刺**”。`docs/ECO/ECO-001.md` E9 “≤3 µs”；`README.md:17` “≈1.16 A/**3 µs 内**”；`hardware/eda/main_power/README.md` §2/§4（C_BKIN 100 nF、R_OCP 10 k）。
  - `docs/19-PCB布局约束与器件摆放计划.md:188,190,357` 已把该矛盾列为未闭环风险（估 20–55 µs），但主文档/ECO/README 仍以“≤3 µs”为事实。
  - 复算（`C_BKIN=100 nF`，3.3 V→VIL≈1.1 V，LM393 灌电流 6–16 mA，短路限流典型 20–35 mA）：t = C·ΔV/I ≈ 100 nF×2.2 V/(6…35 mA) ≈ **6.3–37 µs**；短路电流上升率 dI/dt = Vboost/L3 = 65 V/2.2 mH = **29.5 mA/µs** → ΔI ≈ 0.19–1.09 A → 峰值 ≈ **1.35–2.25 A**，可超 L3 Isat 1.5 A（与“峰值<1.3 A”矛盾）。
- **影响**：硬件过流保护实际速度比口径慢 5–10 倍；硬短路/输出碰线时 L3 饱和、Q6/D6/L3 应力超出设计；对外材料（README、验收/申报）存在不实安全指标。按现 BOM 打板即带 100 nF。
- **建议修复**：立 ECO 修改原理图/BOM：`C_BKIN` 改 1 nF 或 DNP（保留 0805 空焊盘，必要时 100 pF）；R_OCP 可降 4.7 k 提拉（同时核对 LM393 VOL）。若保留 100 nF，则必须在 EVT 前给出实测封波时间并把 `docs/14:139-140`、`ECO-001 E9`、`README.md:17`、`docs/19` 全部改为实测口径，同时把 L3 Isat/短路峰值按 30–40 µs 重新校核（可能需更大 Isat 或更小 L3）。
- **验证方法**：EVT 用 INA240 输入注入 1.3 A 阶跃（或输出直接短路），示波器同屏测 `BKIN`(PB12)、`MOE`/HOL、SW_BUCK 与电感电流（电流探头）：封波 ≤5 µs、iL 峰值 ≤1.3 A、L3 不饱和。回归：`docs/14`/ECO/README 数值一致（grep `3 µs`）。

### [MAJOR] R2-04 Boost 软启增益调度：固件用运行中的 `vbref` 而非“冻结 65 V”，实际 K_eff 最高为仿真模型的 8.2×

- **证据**
  - `firmware/app/app_logic.c:509-516`：`vk = max(c->vbref_mv, APP_BOOST_K_SCHED_MIN_MV); k = ps_boost_k_q16(in->vbus_mv, vk); k_eff = k * APP_BOOST_SOFT_K_MULT;`
  - `tools/sim/sim_system.py:343`：`keff = SL.k_boost(p, vbus, 65.0) * kscale  # 软启：增益参考冻结 65V ×K`；`firmware/app/app_ctrl_params.h:92` 注释亦写“参考冻结 65V”。
  - 数值（vbus=21.652 V，K_nom=83789 Q16）：BOOST_SOFT 进入时 vbref≈22.65 V → `k_eff=12,506,310`；仿真（冻结 65 V）= `1,518,858`，**8.23×**；vbref=30 V：7,130,160（4.69×）；40 V：2.64×；50 V：1.69×；63 V：1.06×。固件 K_eff 在软启前段相当于 K_nom 的 152 倍。
  - 唯一覆盖该点的测试 `tools/test/test_app_logic.c:672-678` 用同一“运行 vbref”公式算期望，把偏差固化进测试；ECO-003 的 K×18（16–24 扫描取 18）是在冻结 65 V 下扫出的。
- **影响**：ECO-003 D4 的“空载峰值 66.339 V（≤66.5 V 守卫线）、回稳 158.3 ms、6.5 W 过冲 0.157 V、72 V 保护”全部是在低得多的 K 下得到；固件实际软启前期增益高 4.7–8.2×，可能出现过冲触发守卫/振荡/高 di/dt，D4 的 PASS 不能代表固件。
- **建议修复**：`app_logic.c:510` 改为 `ps_boost_k_q16(in->vbus_mv, VBUCK_K_SCHED_REF_MV)`（65000）；同步改 `test_app_logic.c:672-676` 期望为 `ps_boost_k_q16(vbus, 65000)*APP_BOOST_SOFT_K_MULT`；若坚持运行 vbref，则必须把 `sim_system.py:343` 改为同一公式并重跑 D4（重定 kscale/峰值/交接）。
- **验证方法**：改后 `test_app_logic.exe` 175/175；用 CSV/调试变量导出 BOOST_SOFT 全程 k_eff 与 sim 对照逐 tick 一致；EVT 实测 Boost 软启 Vboost 峰值 ≤66.5 V、无 >72 V 冲击。

### [MAJOR] R2-05 D1/D4 轻载 burst：固件只实现“阈值 + 滞回 + 全 Type III”，仿真验证的是“EMA 负载估计 + 自适应小脉冲”；4 个 ECO-003 参数为死宏

- **证据**
  - `firmware/app/app_ctrl_params.h:84-86`（`BUCK_BURST_IMIN_MA 5`、`BUCK_BURST_ITGT_MULT 2`、`BUCK_BURST_LOAD_TAU_MS 5`）、`:102-105`（`BOOST_BURST_PMIN_W 0.35f`、`BOOST_BURST_PMAX_W 2.0f`、`BOOST_BURST_ITGT_MULT 2`、`BOOST_LOAD_POWER_TAU_MS 2`）在 `firmware/app/*.c` 中 **零引用**（grep 仅命中头文件）。
  - 固件 Buck burst（`app_logic.c:360-413`）：仅做 40/60 mA 进/出与 ±33 mV 封/恢复；封波解除后仍跑完整 Type III；无 `i_load_est` EMA、无 `max(2·I_est, 5 mA)` 目标、无 `sqrt(itgt/kc)` 小脉冲。
  - 固件 Boost burst（`app_logic.c:532-567`）：`pout_mw = vout_mv * iout_ma / 1000`（**Buck 输出功率**，不含 22 k 泄放 0.19 W 与效率）、无 `p_est` EMA（τ=2 ms）、无 `clamp(2·P_est,0.35,2.0)` 脉冲目标、恢复后仍跑 Type III；suspend 阈值用 `vbset` 而环路参考是 `vbref`。
  - 仿真 `tools/sim/sim_system.py:125,184-191`（Buck：`pulse_mode="adaptive"`，`itgt=max(2·max(i_load_est,0),5 mA)`，`dp=sqrt(itgt/kc)`，`i_load_est` 由 `i_est−C·(vc−vo_f)/τ_i` 估得）、`:297,311-330`（Boost：`p_inst=vo²/rtot` 含 22 k，`p_est` EMA τ=2 ms，`p_tgt=clamp(2p_est,0.35,2.0)`，`dp=sqrt(p_tgt/kp)`）。
- **影响**：ECO-003/验收表/README/SKILL 引用的 D1“纹波 69.5–84.2 mVpp、过冲 39.5–45.6 mV”、D4“burst 621.1 mVpp/44.7 ms”不是对交付固件算法的仿真；固件在 burst 中用完整 Type III 脉冲冲击轻载输出，纹波/周期可能明显大于仿真值（Buck 可能超 100 mVpp 指标）；Boost burst 进/出功率口径整体偏移约 0.19 W+效率（0.8–1.5 W 区间错位）。175 项测试只验证阈值，未覆盖自适应逻辑。
- **修复**（二选一，写入 ECO-003 修订或 ECO-005）：(a) 在 `app_logic.c` 实现 `i_load_est`/`p_est` EMA（τ=5 ms/2 ms）与自适应脉冲目标（Buck 封波期以 `dp=sqrt(itgt/kc)` 发单脉冲、Boost 同上），并在 `test_app_logic.c` 增加目标值/EMA 断言；(b) 以固件算法为准把 `sim_system.py` 的 burst 模型改为“固件等价模型”（纯滞回 + Type III + Buck 输出功率口径）重跑 D1/D4，更新 `eco003_report.md`、ECO-003、SKILL.md、验收表、docs/18 的数值。
- **验证方法**：(b) 时 `python tools/sim/sim_system.py` 新报告仍 PASS 且数值与 README/ECO 同步；(a) 时 175+N 项通过；EVT 示波器 20 MHz 带宽测 1/5/12/36/55 V 空载 Vout 峰峰与 Vboost burst 周期。

### [MAJOR] R2-06 Boost 软启交接判据与 ECO-003 文本不符（1.5 V vs 0.3 V；无“切回 K_nom”一步）

- **证据**：`docs/ECO/ECO-003.md:43` “`|Vboost−Vset|<0.3V` 连续 **10ms** 切回 K_nom”；`tools/sim/sim_system.py:313-317` 用 `abs(vo−vset)<0.30`、10 ms 后 `soft=False`（留在软启态但 kscale=1）；`firmware/app/app_ctrl_params.h:94-95` 定义 `BOOST_HANDOFF_BAND_MV 300u`、`BOOST_HANDOFF_TIME_MS 10u`（固件未引用）；`firmware/app/app_logic.c:752-760` 实际为 `vbref>=vbset && vboost >= vbset-1500` 累计 10 ms 即 `enter_state(BUCK_SOFT)`（清稳定计数阈值 `vbset-1800`）；`app_logic.h:144-151`。
- **影响**：固件在 Vboost 低至 63.5 V（误差 1.5 V）时退出 BOOST_SOFT：增益由 ×18·K 直接切到 K（阶跃 18→1）并同时启动 Buck 软启，而仿真是在误差 <0.3 V 时先切回 K_nom 再保持软启态；该后段瞬态未被任何仿真/测试覆盖（测试只检查了“参考到位且 Vboost 就绪”路径）。口径与 ECO-003 生效文本不一致。
- **修复**：在 `boost_control` 的 `soft_gain` 路径中加入 `handoff_stable_ms` 计数：`vbref>=vbset && |vboost−vbset|<BOOST_HANDOFF_BAND_MV` 持续 `BOOST_HANDOFF_TIME_MS` 后令 `k_eff=k`（仍在 BOOST_SOFT）；状态机去 BUCK_SOFT 的条件保持或改为复用该计数；`test_app_logic.c` 增加“Vboost=Vset−1.6V 不切、到 −0.29V×10 ms 后 k_eff 回 K_nom、状态仍 BOOST_SOFT”断言；与 sim 对齐后重跑。
- **验证方法**：新增断言通过；`test_app_logic.exe` 全绿；EVT 观察 BOOST→BUCK 交接波形无台阶过冲。

### [MAJOR] R2-07 案例 3 `Iout_max 1→0.5 A` 未通过项目自带规则（OCP 窗口），但 change_spec/SKILL/验收表/docs13 均称“约束校验 PASS、保护不需改”

- **证据**：`rule_check.py:60` `OCP in [1.05,1.35]*Iout`；实测把 `params.json` 的 `spec.Iout_max` 改 0.5（其余不变）后跑 `rule_check.py --params` → **22/23 PASS，`[FAIL] OCP in [1.05,1.35]*Iout: 1.16`**（允许 0.675 A，实测 1.16 A = 2.32×）。而 `change_spec.py --change Iout_max=0.5` 输出 `constraint_errors=[]`、`affected_node_count=0`、`changed_node_count=0`，`impact.md` 写“约束校验：PASS”“短路/过载保护阈值不需改”；`change_spec.py:17-235` 只在生成阶段跑约束检查，不调用 `rule_check.run_rules`；`rules` 对 `Iout_max` 的依赖不在计算依赖图节点里，所以影响面为 0。
- **证据（宣称侧）**：`tools/skill/power-design-skill/SKILL.md:143-144`、`cases/README.md:118`（“约束校验 PASS；受影响/数值变化节点 0 … 短路/过载保护阈值不需改”）、`docs/13:59`（“约束校验 PASS”）、`docs/验收表.md:35`。
- **影响**：两个“已跑”案例之一在项目自己的 23 条规则下不成立；“约束校验 PASS”被当成“全部规则 PASS”展示，属证据链误导。0.5 A 规格下硬件 OCP 1.16 A 超出 1.05–1.35× 窗口（过流保护对 0.5 A 负载几乎不动作，需软件 OCP 1.25 A 兜底）。
- **修复**：`change_spec.py` 在 `run_case()` 中对变更后的 spec 重算依赖节点并调用 `rule_check.run_rules`，把 `rule_failures` 写入 `impact.json`/`impact.md` 的复验清单；在 `case3_iout_0p5A` 的“必须改”加入“硬件 OCP 阈值/Rsh/INA240 增益重定（2.9 V→例如 1.31–1.70 V 对应 0.525–0.675 A）或经 ECO 声明豁免”；同步 `SKILL.md:143-144`、`cases/README.md:118`、`docs/13:59`、`cases/case3_iout_0p5A/*`（重生成入库）。
- **验证方法**：重跑 `change_spec.py` 两变体：vout 变体 0 条失败、iout 变体明确列出 1 条 `OCP in [1.05,1.35]*Iout` 失败；`tests/test_skill.py` 增加断言 `rule_failures` 非空。

### [MAJOR] R2-08 文档口径大面积过期/自相矛盾（438 warn、BOM v1.2、K×16、±40 mV/80 mA、1 V/ms/0.3 A 等）

- **证据**：逐条见 **附录 A**。核心冲突：
  - 当前源头：DRC **6 warn**（`drc_summary.json`、`verify_main.json`、`hardware/eda/main_power/README.md:64,78`、`docs/19:359`、`SKILL.md:133`）；但 `docs/18:10,26,38`、`docs/验收表.md:27,43,54`、`README.md:93`、`docs/ECO/ECO-004.md:10,105` 仍写 **438 warn**（其中 ECO-004 状态为“生效”，引用的是提交 `e716c55` 之前的数字）。`docs/18:38`、`README.md:97`、`docs/验收表.md:44`、`README.md:50,91` 仍把 BOM v1.3/ECO-004 列为“待办/未出”，而 `hardware/bom/BOM_v1.3.csv` + `docs/ECO/ECO-004.md` 已入库生效。
  - `docs/14:168`、`docs/15:66` 仍写 Buck 软启 **1 V/ms、限流 0.3 A**（ECO-003:23 与 `app_ctrl_params.h:45,48` 为 0.5 V/ms、0.8 A）；`docs/14:162,164`、`docs/15:100-101` 的零极点/目标 fc 仍是 ECO-002 之前设计稿。
  - `firmware/README.md:3,51,53,66,67,85,111,112,117,127` 整篇停留在 v1.2/合并前：写“±40 mV、40/80 mA、×16、`BUCK_SOFT_RAMP=1000`/`ILIM=300` 仍为 PENDING”、“run_all.sh 分支会编译 app_control/bsp 并 skipped”（现 `run_all.sh` 只编译 core+app_logic，且 header 已是 500/800）。
  - `firmware/app/app_logic.c:12-14` 文件头注释仍写“默认 16 / Iout<40mA 进入、>80mA 退出；±40mV”；`app_logic.h:177,183,286,288` 回退值 40/80 mA、±40 mV 注释未删。
  - `hardware/eda/main_power/README.md:1` 标题仍“v1.2 / BOM v1.2”、`:127` “待评审确认后回写 BOM 备注”（BOM v1.3 已回写）；`tools/eda/README.md:33` “主电源…待 ECO-003 批准后开工”；`README.md:22` 口径说明只列 ECO-001/002 与 docs/14/15。
- **影响**：验收人/甲方按入口文档（README、验收表、docs/18、firmware README）会读到 438 warn、BOM v1.2、K×16、0.3 A/1 V/ms 等已不存在的口径；固件维护者按 firmware/README 会误以为 header 仍需改、burst 是 ±40 mV；“口径以最新为准”无法成立。
- **修复**：按附录 A 逐条改；建议在 `docs/18` 顶部加“历史交付记录（截至 dcce809），当前状态见验收表/README/docs/19”注记并更新其中 438→6、BOM v1.2→v1.3、待办第 2 条标“已完成（e716c55/dcce809）”；`验收表` 第 27/43/44/54 行改 6 warn、BOM v1.3；`README` 49/50/76/91/93/97 行改 Skill v0.2、BOM v1.3、6 warn、ECO-004 已完成；`ECO-004:10,105` 加“（栅格对齐前 dcce809 时点；e716c55 后为 6 warn）”；重写 `firmware/README.md` 为 v1.3 现状；`docs/14/15` 在受影响处加“已由 ECO-003 取代：0.5 V/ms、0.8 A、新零极点见 ECO-003”或直接改数。
- **验证方法**：`git grep -n "438 warn\|±40mV\|K×16\|0\.3A\|1V/ms\|1000mV/ms" -- docs README.md firmware hardware tools` 只应剩历史/对比语境；`bash tools/test/run_all.sh` 仍 ALL_PASS。

### [MAJOR] R2-09 证据链文件未入库：`.workbuddy/overnight/last_test.log`、`build/hal_stub`、`Schematic_main_power_svg.zip` 被 `.gitignore` 排除，公开仓库无法复现文档引用的证据

- **证据**：`.gitignore:11 *.log`、`:18 .workbuddy/`、`:22 *.zip`、`:26 build/`；`git check-ignore -v .workbuddy/overnight/last_test.log` → `.gitignore:18:.workbuddy/`；`git ls-files | wc -l` = 176，不含上述三者。引用处：`docs/ECO/ECO-003.md:67`、`docs/18:12`、`cases/README.md:95` 以 `.workbuddy/overnight/last_test.log` 为回归证据；`firmware/README.md:98`、`docs/13:86,124`、`SKILL.md:168` 以 `build/hal_stub` 的临时 HAL 桩语法检查（及“bsp_uart_parse 25 例”）为证据；实测临时副本删 `Schematic_main_power_svg.zip` 后 `verify_main.py` 仍 pass 但 `svgs: []`，与入库 `verify_main.json` 的 4 个 SVG 字段不一致。
- **影响**：克隆公开仓库后按文档路径找不到回归日志/桩头文件；验收表“✅ 全量回归/语法检查”在仓库内不可独立复现（虽然 `run_all.sh` 本身可复跑）。
- **修复**：把最近一次回归日志复制入库为 `tools/test/last_run.log`（`.gitignore` 加 `!tools/test/last_run.log`），文档引用改此路径；把 `build/hal_stub/stm32f1xx_hal.h` 与 `test_uart_parse.c` 移入 `tools/test/hal_stub/`（注明“非真实 HAL，仅语法桩”）并加一个 `tools/test/syntax_check.sh`；`Schematic_main_power_svg.zip` 取消忽略（约 ？KB）或把 ZIP 入 `hardware/eda/main_power/` 并在 `.gitignore` 中 `!hardware/eda/main_power/Schematic_main_power_svg.zip`。
- **验证方法**：新克隆副本内 `ls tools/test/last_run.log tools/test/hal_stub/stm32f1xx_hal.h hardware/eda/main_power/Schematic_main_power_svg.zip` 均存在；`bash tools/test/run_all.sh` 与 `python tools/eda/main_power/verify_main.py` 产物与入库一致。

### [MINOR] R2-10 10 kHz ISR 时间预算：每 tick 5–6 次 64 位软件除法 + 两路 Q31 biquad，估算 25–55 µs，超 35 µs 目标且未实测

- **证据**：`app_logic.c:820` → `ps_ilimit_ma`（1 次 32 位除，`ps_ctrl_core.c:53`）；`buck_control`（`:347` `ps_buck_k_q16` 1 次 u64 除、`:417` 前馈 1 次 u64 除）；`boost_control`（`:510` `ps_boost_k_q16` 3 次 u64 除、`:582` 前馈 1 次 u64 除）；每路 `ps_biquad_step_q31` 7 次 64 位乘加 ×2。Cortex-M3（无硬件除法）libgcc `__aeabi_uldivmod` 约 200–500 周期/次 → 仅除法 5×300≈1500 周期≈21 µs，加 biquad/逻辑约 25–55 µs；`app_control.h:63`、`docs/15:182` 目标 ≤35 µs（2520 周期）。`firmware/README.md:98` 自认未在 ARM 编译/实测。
- **影响**：若实测 >100 µs 会丢 tick（状态计时/保护延迟被拉长）；>35 µs 则违背设计预算，影响 10 kHz 相位。
- **修复**：把 `ps_buck_k_q16` / `ps_boost_k_q16` 改为 32 位定点近似（如 Q16 乘法 + 常数倒数，或按 Vboost/Vbus 分段查表），前馈除法改为 32 位；或把增益调度/前馈移到主循环低频更新（100 µs 内 Vboost/Vbus 变化慢）；ARM 编译后用 GPIO 翻转测 ISR 时长。
- **验证方法**：上板 GPIO 置高/低包住 `app_control_tick_10k`，示波器测脉宽 ≤35 µs；核对无 tick 丢失（state_ms 与 HAL_GetTick 一致）。

### [MINOR] R2-11 两套宏名/两套 CC 参数并存：`app_ctrl_params.h` 的 ECO-003 宏大多未被固件使用，改错一处会静默失效

- **证据**：`app_ctrl_params.h:88-89` `BUCK_CC_KP_Q16 9830`（=0.15×65536）、`BUCK_CC_KI_TS_Q16 1966`（=0.03×65536）与 `app_logic.h:226-231` `APP_CC_KP_Q8 2516`、`APP_CC_KI_Q8 503` 是两套名称/量纲（前者为每 A 误差的 Q16 系数，后者为每 mA 误差的 Q8 系数，数值上同源：9830/1000×256≈2516、1966/1000×256≈503），但 `app_logic.c:451,463-464` 只用 `APP_CC_*_Q8`，改 `app_ctrl_params.h` 的 9830/1966 不会生效。另 `BUCK_BURST_HYS_MV`（:81）未被 `app_logic.c` 使用（用 :109 `APP_BUCK_BURST_BAND_MV`）；`BOOST_SOFT_KSCALE_X/Q16`、`BOOST_HANDOFF_BAND/TIME`、`BOOST_GUARD_MARGIN_MV`、`BOOST_BURST_PMIN_W/PMAX_W`、`BOOST_LOAD_POWER_TAU_MS` 等 12 个宏在 `.c` 中零引用。
- **影响**：维护者改 `BUCK_CC_KP_Q16` 或 `BOOST_GUARD_MARGIN_MV` 不会生效；两处参数未来可能漂移。
- **修复**：让 `app_logic.h/.c` 直接使用 `app_ctrl_params.h` 的 ECO-003 宏（`#define APP_CC_KP_Q8 (BUCK_CC_KP_Q16/4)` 即 2457? 需先确认 9830 的真实单位：0.15×65536/1000=9.83，`9830` 是 0.15×65536=9830 对应 duty/mA? 复核后统一）；删除未用宏或在 `app_logic.c` 中引用。
- **验证方法**：`grep -o "#define [A-Z0-9_]*" app_ctrl_params.h` 中 ECO-003 参数宏在 `.c` 中均有引用；`test_app_logic` 宏打印行与 header 一致。

### [MINOR] R2-12 Boost 守卫/Burst 以 `vbset` 为目标而环路参考为 `vbref`；测试用“理想跟随”掩盖了下调 VBset 时的真实行为

- **证据**：`app_logic.c:523-529`（guard 用 `vbset+1500`，回差到 `vbset+1300`）、`:535-548`（burst 用 `vbset±300`）；`protect_check` 用 `max(vbref,vbset)+3000`（`:296`）——两套基准。RUN 中 `vbref` 以 0.1 V/ms 斜坡（`:808`），下调 VBset 65→60 V 且轻载时：guard 立即置 1、burst 若激活则 suspend，Boost 停波，Vboost 只靠 22 k×230 µF（τ≈5 s）泄放，需 ≈0.15–0.4 s 才回到 61.3 V；而测试 `test_app_logic.c:924-939` 把 `vboost_mv` 人为设为 `vbref−0.1 V`，不经历该停波期。上调 VBset 时 `vbref` 慢于 `vbset`，burst suspend 阈值（vbset+0.3）不会提前触发，行为正常。
- **影响**：轻载下调 VBset 后 Vboost/Buck 输出会短时跟随泄放下降（界面显示 Vout 低于设定），属可接受但未在文档/测试中说明；若 Buck 带载，Vboost 跌落受负载加速，可能短时触发 Buck 压差不足。
- **修复**：guard/burst 统一用 `max(vbref,vbset)` 或明确用 `vbref`；测试增加“下调 VBset 且 vboost 按物理泄放（不跟随）时状态仍 RUN、无 OVP/无长时间封波”的用例；在 ECO-003/固件 README 写明此现象。
- **验证方法**：新增测试通过；EVT 串口 CSV 录 65→60 V 下调波形，Vout 偏差 ≤ 文档声明值。

### [MINOR] R2-13 ADC 触发采用 `TIM1_CC1` 固定相位（≈100 kHz），与 docs 的“50 kHz 中点采样”不符；Iout 采样含纹波相位偏置

- **证据**：`bsp_adc.c:63` `ADC_EXTERNALTRIGCONV_T1_CC1`；`bsp_adc.h:14-17,31` 自述中心对齐每 20 µs 两次≈100 kHz、5 组≈50 µs 窗、“需上板示波器确认”；`docs/15:4,14` 与 `docs/14:158` 写“50 kHz 中点触发/每 20 µs 一轮/5 组（100 µs）”；`docs/15:215` 待收敛项。TIM1 CH1 CCR1=360（`bsp_pwm.c:15`），即 CNT=360（半高）；Buck CH3 在 duty>0.5（CCR3>360）时该触发点落在导通段内部、非纹波中点/谷点；Buck 最大 dIL=0.148 A（25 V 附近），固定相位采样误差可达 ±0.3–0.5×dIL≈±40–74 mA，直接影响 40/60 mA burst 判据与 CC 限流精度；Boost 侧 `eco003_report.md:114` 已量化 25 W 均值 −0.22 V 的同类偏置。
- **影响**：轻载 burst 阈值/限流/OVP 阈值附近的测量偏差；虽软件可容忍，但属未闭环的采样时序风险。
- **修复**：把 ADC 触发改为在 PWM 周期中点/谷点（如用 CH2 反相或改 `CCR1`/使用 `TIM1_CC3/CC4` 事件在开关沿之后固定延时，或按“Buck 谷点=CCR3 下溢后”）；至少在 `bsp_adc.c` 注释与 docs/15/14 统一口径（100 kHz 触发、5 组 50 µs、固定相位）；EVT 用电流探头+ADC 原始值对照，偏差 >20 mA 时调整触发点。
- **验证方法**：示波器测 ADC 触发时刻与 SW_BUCK/SW_BOOST 沿的相对位置；串口 STAT 的 IOUT 与电子负载读数在 40–100 mA 区偏差 ≤5 mA。

### [MINOR] R2-14 Vout OVP 相对阈值采用 3.2 s 衰减包络：对“下调后卡高”故障实际 0.2–0.3 s 才锁存，与 docs/15 “200 µs 级”口径不一致且未在验收/ECO 声明

- **证据**：`app_logic.h:211-212` `APP_VOUT_OVP_DECAY_RC_TICKS 32000`；`app_logic.c:283-292`；测试 `test_app_logic.c:919-922` 断言“约 0.3 s 后 FAULT(VOUT_OVP)”；`firmware/README.md:108` 自述“卡高约 0.28 s 后由包络兜底锁存（慢于 200 µs）”；`docs/15:117,129`、`docs/14:177`、ECO-001 仍写“连续 2 次（200 µs）”。绝对 58 V 判据（`ps_ctrl_core.c:85-87`）不受影响，故真正过压（>min(Vset+2 V, 58 V) 且 Vset 未下调）仍是 200 µs。
- **影响**：下调设定后输出卡在旧高压的故障响应由 200 µs 放宽到 0.2–0.3 s（对 55 V→12 V 类场景 Buck 已封波，风险有限，但属安全口径变化）；文档/验收未同步。
- **修复**：在 `docs/15:117`、`docs/14:177`、ECO-003 或 ECO-005 增加“Vout OVP 相对阈值使用 3.2 s 衰减包络，下调设定后卡高故障约 0.2–0.3 s 锁存”的说明与理由；或在固件中保留 58 V 绝对+对“>max(Vref+2 V, 58 V?)”的快速路径；验收表“Vout OVP 200 µs”改口径。
- **验证方法**：上板注入 24 V→12 V 下调并卡高，记录 FAULT 时间（预期 ≈0.28 s）；文件 grep `200µs` 无未注明的 OVP 口径。

### [MINOR] R2-15 `app_control.c` 设定 API 不校验步进；PB13 故障输入/`app_control_fault` 为死代码且后者有并发风险

- **证据**：`app_control.h:33-35,85,93,101` 声明 0.1 V/10 mA/0.5 V 步进；`app_control.c:176-200` 只检查范围与联锁（`app_control_set_iset(123 mA)` 会接受）；`bsp_gpio.c:71-74` `bsp_gpio_fault_in()` 全仓库无调用（`grep` 仅定义/声明），`docs/15:19,116` 称 PB13 低可触发 HW_OCP（硬件 PB13 接 BKIN 网，但固件未读）；`app_control.c:158-166` `app_control_fault()` 无调用者，且若从主循环调用会直接改 `ctx->logic` 并调用 HAL 写 TIM1 寄存器，与 TIM2 ISR 中的 `app_logic_step()` 竞争（无临界区）。
- **影响**：串口路径步进由 `bsp_uart_parse` 保证，但内部/按键调用可绕过；死代码/文档不一致；若未来用 `app_control_fault` 会偶发状态损坏。
- **修复**：API 内补步进/对齐校验（`vset_mv%100==0`、`iset_ma%10==0`、`vbset_mv%500==0`）；删除 `bsp_gpio_fault_in` 或改为在 `app_control_tick_10k` 采 `in.bkin_flag |= bsp_gpio_fault_in()`；`app_control_fault` 改为置 `volatile req_fault_code` 由下一 tick 处理，或加 `__disable_irq()` 短临界。
- **验证方法**：主机单测补充步进拒绝用例；grep 确认无未用函数；ISR 与主循环并发静态检查。

### [MINOR] R2-16 OLED 页面/串口 SAVE/故障码与 docs/15 不一致

- **证据**：`docs/15:134-136` 主页面含 `P=…W`、次页（Vbus/Duty/故障/校准）、“Press RESET”；固件 `app_logic.c:950-982` 固定 4 行（无 P、无次页、`V=12.00` 缺单位 V），测试 `test_app_logic.c:954-964` 锁定该格式；`docs/15:149` `SAVE → OK` 而 `app_cmd.c:110-113` 返回 `ERR NOT_SUPPORTED`（已在 firmware README 说明，但 docs/15 未标注）；`docs/15:124-125` 故障码 0x09 IWDG_RESET、0x0A PARAM_ERR 在 `app_logic.h:54-65` 不存在。
- **影响**：验收按 docs/15 对照会判“未实现”；无功能危害。
- **修复**：docs/15 的 §5、§6.1、§6.2 增加“实施现状（v1.3 固件）”注记或改到与固件一致；或在固件补 P 显示/SAVE/0x09/0x0A。
- **验证方法**：docs/15 与固件/测试逐项对照表；OLED 实拍与串口 `SAVE` 回复。

### [MINOR] R2-17 测试质量问题：1 条恒真断言、参考实现含死代码、标签过期、被测模块覆盖不全

- **证据**：`tools/test/test_app_logic.c:594` `CHECK(exp == 454u || BUCK_SOFT_ILIM_MA < 454u, …)` 恒为真；`:676` 标签写 “APP_BOOST_SOFT_K_MULT(16)” 实际宏=18（输出行 98 打印 18）；`tools/test/test_ps_ctrl_core.c:21-27` `ref_init()` 为空函数、`ref_biquad` 全局未用（死代码）；`run_all.sh` 的 app 测试只编译 `test_app_logic.c + ps_ctrl_core.c + app_logic.c`，`app_control.c/app_cmd.c/bsp/*.c/main.c` 无主机测试（`bsp_uart_parse` 的 25 例仅在未入库的 `build/`）。
- **影响**：局部断言无鉴别力；测试通过被误读为“固件全部验证”。
- **修复**：删除/改写恒真断言为 `exp == 454u`（或按 header 期望值）；修标签；删除 `ref_init`/`ref_biquad`；把 `app_cmd` 解析、`bsp_adc_convert`、`app_control_set_*` 做成不依赖 HAL 的主机测试并入 `run_all.sh`；文档明确“175 项覆盖 app_logic.c+ps_ctrl_core.c”。
- **验证方法**：`test_app_logic.exe` 仍 175（或更多）项全过；覆盖率/函数清单列出。

### [NIT] R2-18 注释过期：`app_logic.c` 文件头与 `app_logic.h` 回退值仍描述 ECO-003 前策略

- **证据**：`firmware/app/app_logic.c:12` “默认 16”、`:14` “Iout<40mA 进入、>80mA 退出；±40mV 滞回”；`app_logic.h:177,183` 回退 `40u/80u`，`:286,288` 注释“Vref+40mV”；`:100` “旧 header 为 300”。实际头文件覆盖为 33 mV、60 mA、×18。
- **建议**：按 v1.3 改写注释与回退值（33/40/60、×18、300 mV/10 ms、1.5 V/0.2 V）。验证：`grep -n "80mA\|40mV\|16u" firmware/app` 仅剩必要历史说明。

### [NIT] R2-19 `rule_check.py` 文档串写“规则（18 项）”、`test_skill.py` 写“Skill v0.1”

- **证据**：`tools/skill/power-design-skill/scripts/rule_check.py:3-6`；`tools/skill/power-design-skill/tests/test_skill.py:2`；实际 23 条/ Skill v0.2（SKILL.md:8,11）。
- **建议**：改文档串。验证：`grep -n "18 项\|v0.1" tools/skill` 无过期。

### [NIT] R2-20 自动生成物仍标“v1.3 待批准 / pending-approval”，`sim_report.md` 标题仍“v1.1”

- **证据**：`tools/sim/sim_system.py:4,66,1160`、`tools/sim/gen_fw_params.py:44,117` → `eco003_params.json:3` `"v1.3-pending-approval"`、`eco003_report.md:1` “v1.3 待批准”、`app_ctrl_params.h:4,77` “v1.3 待批准”；`tools/sim/out/sim_report.md:1` “v1.1 环路仿真报告”；ECO-003 已于 2026-12-19 00:40 生效（`docs/ECO/ECO-003.md:65`）。
- **建议**：改脚本内 status 字符串为 `effective`/“v1.3 生效”并重生成（`run_all` 会再写 header，需保持 git 干净）；`sim_loops.py` 报告标题版本。验证：`python tools/sim/sim_system.py && python tools/sim/gen_fw_params.py` 后 `git diff --stat` 为空且关键字消失。

### [NIT] R2-21 文档/脚本硬编码本机绝对路径

- **证据**：`tools/test/run_all.sh` `ROOT="D:/work/AI_EDA"`、`PY=…`、`GCC=…`；`hardware/eda/main_power/README.md:7`、`tools/eda/main_power/README.md`、`SKILL.md:96,122`、`cases/README.md:4` 含 `D:/work/YJ/...`、`D:/work/AI_EDA`；`docs/17`、`docs/09` 少量。非敏感凭据（已 `git grep` 扫 API key/password/token，仅命中 `docs/多模型对比模板.md` 的 `max_tokens/token 用量` 字样，无泄露）。
- **建议**：`run_all.sh` 用 `ROOT="$(cd "$(dirname "$0")/../.." && pwd)"`，PY/GCC 可由环境变量或 `command -v` 覆盖；文档统一写 `<repo>`/`$CLI`。验证：新机器直接 `bash tools/test/run_all.sh`。

### [NIT] R2-22 `docs/13` 仓库 URL 仍是占位符，与 `docs/验收表.md:12` 实际 URL 不一致

- **证据**：`docs/13-赛事立项申报材料.md:17` `github.com/<待填>/ai-eda-power-agent`；`docs/验收表.md:12` `https://github.com/Cc18000/ai-eda-power-agent`；`git remote -v` 为 `https://github.com/Cc18000/ai-eda-power-agent.git`。
- **建议**：docs/13 填真实 URL（若为脱敏保留占位则加注）。验证：两文件 URL 一致。

### [NIT] R2-23 文档表述冲突（docs/19 vs ECO-004、README 口径行、EDA README 标题/末尾）

- **证据**：`docs/19:4` “任何新增/改动（测试点、RC 吸收位…）须走 ECO-004 及以后流程” vs `docs/ECO/ECO-004.md:8,20` “不改拓扑/不改原理图”；`docs/19:353` 仍写“D12 未在 BOM v1.2”但未说明 v1.3 已含（`:248` 有提 v1.3）；`README.md:22` 口径说明未列 ECO-003/004、docs/19；`hardware/eda/main_power/README.md:1` 标题“v1.2 / BOM v1.2”；`tools/eda/README.md:33` “待 ECO-003 批准后开工”。
- **建议**：统一为“ECO-004 不改图；新增焊盘/器件走 ECO-005”；更新标题与口径行。验证：grep 关键词。

### [NIT] R2-24 `test_ps_ctrl_core.c` 参考实现残留死代码与未用全局

- **证据**：`tools/test/test_ps_ctrl_core.c:21-27` `ref_biquad[8]` 未再使用，`ref_init()` 循环体为空（含两个空 `for` 循环），仅 `ref_reset/ref_step` 生效。
- **建议**：删除 `ref_biquad` 与空函数体，保留 `ref_reset/ref_step`。验证：`-Wall -Wextra -Werror` 无未用变量警告（当前因取地址给 `ref_init` 调用而侥幸通过）。

---

## 附录 A · 过期/不一致表述清单

| 文件:行 | 现写 | 应为（源头） |
| --- | --- | --- |
| `docs/18:10` | DRC 0 error / **438 warn**（NETOBJECTONGRID 432…） | 6 warn / 0 error（`drc_summary.json`：SHOWDANDLING 2、ATTRMATCHCODE 3 组、CHECKFLOATPIN 1 组） |
| `docs/18:26,38` | DRC 438 warn；待办“清理 438 warn / 对 BOM 与 EDA 差异出 ECO-004” | 已由 `e716c55`（6 warn）与 `dcce809`（ECO-004/BOM v1.3）完成 |
| `docs/18:8,10,11,25,26,32` | 主电源 131/73、BOM 仅指 v1.2；未提 BOM v1.3/ECO-004 | 补注：BOM v1.3 63 行/155 件（ECO-004 生效） |
| `docs/18:10` | “346 导线+标签” | 346 个引脚连接（verify_main `pin_connections`） |
| `docs/验收表.md:27` | 主电源 0 error/**438 warn**（NETOBJECTONGRID 432…） | 0 error / 6 warn（v2 栅格对齐后，`e716c55`） |
| `docs/验收表.md:43` | DRC 0 error/**438 warn** | 0 error / 6 warn |
| `docs/验收表.md:44` | 交付物只列“BOM v1.2” | 列 BOM v1.3（63 行/155 件，ECO-004）+ v1.2 保留 |
| `docs/验收表.md:54` | “与 438 warn” | “与 6 warn（v1 为 438）” |
| `docs/验收表.md:35` | 案例 3“约束校验 PASS” | iout 变体 22/23 规则（OCP 窗口 FAIL），见 R2-07 |
| `docs/验收表.md:36` | “core+app 逻辑 200 项” | 可保留（25+175），建议写 175+25 与“仅覆盖 app_logic/core” |
| `README.md:49` | Skill v0.1 | Skill v0.2（`SKILL.md:8,11`，提交 48f2ffb） |
| `README.md:50` | BOM v1.2（含 ECO-001） | BOM v1.3（63 行/155 件，ECO-004）+ v1.2 保留 |
| `README.md:76` | 案例2 状态“BOM v1.2” | 加 BOM v1.3 / DRC 6 warn |
| `README.md:91` | “Skill v0.1 + 案例3、BOM v1.2” | 历史条目可保留，但应注明 Skill v0.2/BOM v1.3 已出 |
| `README.md:93` | DRC 0 error/**438 warn** | 0 error / 6 warn（v2 栅格对齐） |
| `README.md:97` | “EDA 警告收敛（NETOBJECTONGRID 432 等）+ ECO-004…（待办）” | 已完成（e716c55/dcce809），改为已勾选 |
| `README.md:22` | 口径冲突以后者（ECO-001/002、docs/14、15）为准 | 增加 ECO-003、ECO-004、docs/19 |
| `README.md:17` | 硬件 OCP “≈1.16A/**3µs 内**” | 与 C_BKIN 实测一致（R2-03）后再写，或标“待实测” |
| `docs/ECO/ECO-003.md:24` | 过冲 −0.097V…（数值本身 ✓）；`:45` ✓ | —（仅需补 R2-04~06 的固件差异说明） |
| `docs/ECO/ECO-003.md:67` | 验证日志 `.workbuddy/overnight/last_test.log` | `.workbuddy/` 被忽略未入库（R2-09） |
| `docs/ECO/ECO-004.md:10,105` | 依据/验证写 DRC 0 error/**438 warn** | 生效时点（dcce809）为 438；注明 e716c55 后 6 warn |
| `docs/ECO/ECO-004.md:82,86,110` | Q8 Vgs −21.5~−24V 超 ±20V、未加钳位、待评审 | 必须闭环（R2-02）后再称“生效可下单” |
| `docs/14:139-140` | OCP 总计 ≤3µs、峰值 <1.3A | 随 C_BKIN 设计更新（R2-03） |
| `docs/14:158` | ADC 50kHz 中点采样、每 100µs 取 5 组 | 固件 100kHz 触发、5 组=50µs、相位非中点（R2-13） |
| `docs/14:162,164` | Buck 目标 fc 200–300Hz、fp 1.5k/2.5k；Boost 80–100Hz、fp 1.2k/2.4k | ECO-003：Buck 337Hz、fp 25k/80k；Boost 144Hz（30V 时 377Hz）、fp 7.9k/22.1k |
| `docs/14:168` | Buck 输出 **1V/ms、启动限流 0.3A** | 0.5V/ms、0.8A（ECO-003 D2） |
| `docs/14:177` | Vout OVP 连续 2 次（200µs） | 相对阈值走 3.2s 包络（R2-14） |
| `docs/14:199` | 损耗合计 6.64W | 6.664W（params；差 0.02W 舍入，可保留） |
| `docs/15:4,14` | 50kHz 中点触发、每 20µs 一轮、DT=400µs 深度 | 100kHz 触发、5 组 50µs 窗、200µs 缓冲（bsp_adc.h） |
| `docs/15:18` | PB14 经 2N7002 驱动 P-MOS 栅极（**12V 上拉 100k**） | RQ8GS 100k 上拉到源极 RECT_P（ECO-004 D-01） |
| `docs/15:19,116` | PB13=故障指示/EXTI；“HW_OCP（或 PB13 低）” | 固件未读 PB13（`bsp_gpio_fault_in` 死代码，R2-15） |
| `docs/15:57` | INIT 自检“否则 FAULT” | 固件为持续等待放电、不报故障（app_logic.c:698-705，测试 115-117） |
| `docs/15:66` | BUCK_SOFT 参考 **1V/ms**、限流 min(Iset,**0.3A**) | 0.5V/ms、min(Iset,0.8A,25W/V) |
| `docs/15:100-101` | Buck/Boost 零极点与目标 fc（设计初值） | ECO-003 生效值（表 1–3 行） |
| `docs/15:124-125` | 故障码 0x09 IWDG_RESET、0x0A PARAM_ERR | 固件未实现（仅 0x01–0x08、0x0B） |
| `docs/15:134-136` | OLED 主页面含 P=、次页、Press RESET | 固件固定 4 行，无 P/无次页（R2-16） |
| `docs/15:149` | SAVE → OK | 固件 `ERR NOT_SUPPORTED`（未实现 Flash） |
| `firmware/README.md:3` | 基线 v1.2 + ECO-003 **待合并生效** | v1.3 + ECO-004（生效） |
| `firmware/README.md:41-42` | run_all.sh 会编译 app_control/bsp 并 WARN skipped | 现 `run_all.sh` 仅编译 core+app_logic（已改） |
| `firmware/README.md:51` | burst **±40mV**（12039/12040…）、退出 **>80mA** | ±33mV（12033/11967 边界）、退出 >60mA |
| `firmware/README.md:53` | `K_MULT(16)` | 18 |
| `firmware/README.md:66,67` | D1 burst ±40mV；Boost 软启 **K×16** | 33mV；K×18 |
| `firmware/README.md:85` | header 仍 `BUCK_SOFT_RAMP=1000/ILIM=300` PENDING | 已为 500/800（gen_fw_params 生成） |
| `firmware/README.md:111,112` | ×16、默认 16 可调 16–24；Buck burst 40/80mA | ×18（BOOST_SOFT_KSCALE_X 18）；40/60mA |
| `firmware/README.md:127` | 前提“header `ILIM` 更新为 800、`RAMP` 500” | 已完成 |
| `docs/19:4` | 新增/改动须走 ECO-004 | ECO-004 声明不改图；应写 ECO-005 及以后 |
| `hardware/eda/main_power/README.md:1` | 标题“v1.2 / BOM v1.2” | “v1.3 / BOM v1.3（ECO-004）”，DRC 6 warn |
| `hardware/eda/main_power/README.md:127` | Q9 备注“待负责人/评审确认后回写 BOM 备注” | BOM v1.3 已回写（ECO-004 D-01） |
| `tools/eda/README.md:33` | 主电源生成器“待 ECO-003 批准后开工” | 已完成（4 页/131 器件） |
| `tools/sim/out/eco003_report.md:1`、`eco003_params.json:3`、`app_ctrl_params.h:4,77` | “v1.3 待批准 / pending-approval” | ECO-003 已生效（2026-12-19 00:40） |
| `tools/sim/out/sim_report.md:1` | “v1.1 环路仿真报告” | v1.3（ECO-003 系数） |
| `tools/skill/.../rule_check.py:3-6` | 规则（18 项） | 23 条 |
| `tools/skill/.../tests/test_skill.py:2` | Skill v0.1 单元测试 | Skill v0.2 |
| `firmware/app/app_logic.c:12-14` | 默认 16；40mA 进/80mA 出；±40mV | 18；40/60mA；±33mV |
| `firmware/app/app_logic.h:177,183,286,288` | 回退 40/80mA；注释 ±40mV | 33mV/40/60mA（已由宏覆盖，注释应同步） |
| `docs/13:17` | `github.com/<待填>/ai-eda-power-agent` | `https://github.com/Cc18000/ai-eda-power-agent` |
| `docs/13:59` | 案例3“约束校验 PASS” | 见 R2-07（iout 变体规则 22/23） |
| `docs/13:86,124`、`SKILL.md:168`、`firmware/README.md:98` | 以 `build/hal_stub`（未入库）为“语法检查通过”证据 | 入库到 `tools/test/hal_stub/` 或删除宣称 |
| `tools/skill/.../cases/README.md:95`、`docs/ECO/ECO-003.md:67`、`docs/18:12` | `.workbuddy/overnight/last_test.log` | 未入库（R2-09） |

---

## 附录 B · 测试清单（实测）

| 测试段 | 实际结果 | 是否有效 / 备注 |
| --- | --- | --- |
| `power_calc.py`（run_all 第 1 段） | 打印关键表并写 `params.json/dependency_graph.json/summary.md`；输出与入库一致 | 有效（计算+落盘） |
| calc unittest | `Ran 7 tests … OK`（0.000s） | 有效：7 个真实 `assertAlmostEqual/Less/Greater`（`test_power_calc.py:12-58`） |
| `rule_check.py` | `23/23 PASS` | 有效：读 `params.json` 实算；**但未覆盖案例 3 变更后 spec（R2-07）** |
| Skill unittest | `Ran 7 tests … OK`（0.013s） | 有效：23 条基线 + 18 种单点违例注入 + change_spec 3 项（`test_skill.py:17-96`） |
| `gen_bom.py` | v1.2 `rows=76 pass=True locked=65 warnings=3`；v1.3 `rows=63 qty=155 pass=True eda=131/131 lcsc_filled=59 lcsc_missing=4 checks=20/20 warnings=6` | 有效（与 `bom_check.json`/`bom_v1.3_check.json` 一致） |
| `gen_fw_params.py` | 写 `firmware/app/app_ctrl_params.h`，运行后 `git status` 干净 | 有效（生成物与入库逐字节一致） |
| `test_ps_ctrl_core.c` | `== 25 checks, 0 failed ==`，`-Wall -Wextra -Werror` 通过 | 有效但含死代码（R2-17/24）；不覆盖 boost 软启调度、状态机 |
| `test_app_logic.c` | `== 175 checks, 0 failed ==`，宏打印 `BUCK_SOFT_RAMP=500mV/ms BUCK_SOFT_ILIM=800mA BOOST_SOFT_K_MULT=18` | 有效（175 条实质断言），但 1 条恒真、1 条固化 R2-04 偏差、1 个标签过期；只测 `app_logic.c+ps_ctrl_core.c` |
| `sim_loops.py` | `Bode pass 41/41; Step pass 11/11` | 有效（平均模型，参数与 `loop_params*.json` 一致） |
| `sim_system.py` | `[precharge] 1.443/32.55`、`[envelope] True`、`[D1] no-load pass True cases 5`、`[D2] required pass True`（含 1 条 FAIL 的 12V/1.0A 边界样例）、`[D4] all required pass True`、`[tol buck] n=48 pass=40 pass_fc460=48 worst_PM 40.6 worst_GM 12.53`、`[tol boost] n=96 pass=96 worst_PM 42.0` | 有效作为“仿真模型”验证；**其 burst/软启增益模型与交付固件不同（R2-04/05/06），不能作为固件验证证据** |
| `verify_main.py`（临时副本实测） | `pass: true`，输出与入库逐字节相同 | 有效（真实网表解析+59 关键网+73 网 diff）；缺 zip 时仍 pass 但 `svgs: []`（R2-09） |
| `gcc -fsyntax-only`（`build/hal_stub`） | exit 0 | **不能证明可运行**：桩不含 `__HAL_LINKDMA` 与函数体，漏掉 R2-01；且桩未入库 |

---

## 4. 已核查且未发现问题的事项（避免重复怀疑）

- **状态机时序（10 kHz tick）**：`tick_sub` 10 分频计时与 `state_ms`/`stable_ms` 一致；300/400/500 ms 超时、50 ms INIT、20 ms 预充稳定/20 ms 旁路复核在测试边界与代码一致（±0.1 ms 分辨率）。INIT 失败不误报（持续等待 Vout<0.2 V 且 Vbus<3 V）。
- **预充/旁路时序**：代码要求 Vbus∈[18,25.5] V 连续 20 ms 才吸合 PB14，再 20 ms 复核；符合 docs/14 E11 与 docs/15 §3。故障路径 `hw_emergency_off` 顺序 Buck→Boost→逆变→PB14→MOE→灯，PB14 被拉低、MOE 清零，`on_fault` 再 `bsp_pwm_safe_off()`。
- **上电/复位安全态**：硬件 RQ9PD 100 k 下拉 Q9 栅、RQ8GS 100 k 上拉 Q8 栅-源（RECT_P）保证复位/高阻期间旁路断开；固件 `bsp_gpio_init` 先写 PB14=0 再设输出；`bsp_pwm_init` 先清 BDTR/CCER/CCR 再配置，MOE=0；外部 10 k 下拉使 IR2104/IR2110/TC4427 上电默认关断（下管续流）。
- **PWM 使能顺序**：INV_START 中先使能逆变 CCR/CCE（MOE=0 时输出高阻），再置 MOE 并清 BIF；BOOST_SOFT 只新增 Boost 通道；BUCK_SOFT 只新增 Buck 通道；占空比 0 时 `bsp_pwm_set_buck/boost` 关闭 CCxE。
- **保护计数与锁存**：Vout OVP 2 次、Vboost OVP 3 次、Vbus UVLO/OVP 10 次、软件 OCP 50 tick、BKIN 立即；连续/清零规则、各状态使能屏蔽（INV_START 屏蔽 UVLO、BYPASS 起开 UVLO、INV_START 起开 Vbus OVP）与测试一致；FAULT 状态保留首次故障码（`app_logic_fault` 不覆盖）；RESET 需 Vbus<3 V 且 Vout<0.2 V，否则 `reset_blocked`；FAULT/STANDBY 下软件停 PWM 与 BKIN 优先级：BKIN 先判（HW_OCP），硬件 BKIN 不依赖软件。
- **定点/溢出**：`ps_biquad_step_q31` 用 `int64` 累加 + `sat32(>>31)`；Q31 系数与 `loop_params_discrete.json` 完全一致（误差 <1e-9）；`q16_mul` 用 `int64` 饱和；`ps_boost_k_q16` 分步乘除使中间值 ≤~1e8（Q16）；`ps_buck_k_q16` 最小 Vboost 钳 1 V 时 K≤22.5M，乘以误差 Q16 后 ≤4.8e16 未溢 `int64`；`d_ff`、CC PI 增量均用 64 位中间量并限幅；duty 下限钳 0 无回绕。正常闭环下 biquad 状态被抗饱和冻结在 ≈dmax 量级，不会达到 `int64` 溢出边界（理论上 |y|→2^31 且 e 同量级时 Buck 累加最坏 ~1.2×int64 max，属极端不可达路径，非现实工况）。
- **ISR 内容**：`app_control_tick_10k`、`app_step`、`bsp_*` 回调路径无浮点、无 `printf`/`snprintf`、无动态内存、无阻塞；`snprintf` 只在主循环（`app_logic_format_oled`、`app_cmd`、`bsp_uart_send_csv`）。`volatile` 用在请求标志/环形索引/ADC 缓冲。
- **时钟/外设/引脚**：72 MHz 配置（HSE×9、APB1=36、APB2=72、ADC=PCLK2/6=12 MHz）；TIM1 ARR=719 中心对齐模式 3 → 50 kHz；TIM2 PSC=0/ARR=7199 → 10 kHz；PA8–PA11=TIM1 CH1–4，PB12=BKIN，PA0/1/4/5=ADC1_IN0/1/4/5，PA2/3=USART2，PB6/7=I2C1，PB13 输入、PB14 输出、PB0/1 按键、PC13 LED，**无引脚冲突**（未用 PA15/PB3/PB4 JTAG 脚）。
- **ADC 换算/缓冲**：4 通道顺序与 `bsp_adc_read_avg` 取“最近 5 个完整组”逻辑正确（按 CNDTR 计算写指针，跨环回绕 `%20`）；DMA 循环半字 80 项与缓冲尺寸匹配；`adc_scale` int32 不溢出（最大 4095×1,176,513≫16≈73.5k）；K 值 1088368/21125/580942/1176513 与理论 LSB 误差 <0.01%。
- **串口/OLED 缓冲**：`normalize_line`/`parse_fixed` 有 `outsz` 与 ip≤100000 保护；`bsp_uart_getline` 超长行整行丢弃、`acc[64]` 不越界；`app_cmd` 的 `buf[96]` 足够（最长 HELP/GET 响应 ≈70 字符）；SET V/VB/I 的 `×100/×500/×10` 在 uint32 内且上限被 API 范围拒绝；`bsp_oled_show_lines` 只读 `lines[row][0..20]`（每行 24B），`buf[126]` 写入 21×6 不越界；字库 0x20–0x5A 索引范围正确（`font5x7` 越界返回 blank）。
- **测试非造假**：C 测试失败会返回非 0 并被 `run_all.sh` 置 `FAIL=1`；Python 单测与 `rule_check`/`change_spec` 为真实运算；`sim_*` 重跑后输出与入库一致（`git status` 干净）。
- **敏感信息/合规**：`git grep` 未发现 API key、密码、token（仅 `max_tokens/token 用量` 字样）；无违规占位/侵权内容；LICENSE（MIT + CC-BY-4.0）与 docs/LICENSE.md 存在；`references/` 为空（仅 `.gitkeep`，README 称“待补充”）。

---

## 评审结论

**NOT READY**（不建议在现状态进入 PCB 下单/打样或作为“固件可运行”交付）。

判定理由（按可解除条件排序）：

1. **R2-01（固件 BLOCKER）**：`bsp_adc.c` 缺 `__HAL_LINKDMA`，`HAL_ADC_Start_DMA` 空指针 → 上板即 HardFault/无采样；必须修复并在真实 STM32F1 HAL 下编译。
2. **R2-02（硬件安全 BLOCKER）**：Q8 栅源 −20.3…−24.2 V 超 ±20 V 且 BOM v1.3 已“生效可下单”，需 ECO-005 加 G-S 钳位并重跑 EDA/BOM。
3. **R2-03（保护安全 BLOCKER）**：`C_BKIN=100 nF` 与“≤3 µs/峰值 <1.3 A”矛盾，实算封波 7–37 µs、短路峰值可超 L3 Isat；需改 C_BKIN 或重定 ISat/重新声明口径。
4. **R2-04/05/06（MAJOR）**：固件 D4 软启增益（8.2× 偏差）、D1/D4 burst 算法（缺自适应脉冲/EMA）、Boost 交接判据（1.5 V vs 0.3 V）与 ECO-003 仿真模型不一致——ECO-003 的 PASS 结论目前不能代表交付固件，需改固件对齐仿真或改仿真对齐固件并重出报告。
5. **R2-07（MAJOR）**：案例 3 Iout 变体在自有 23 条规则下 22/23（OCP 窗口 FAIL），change_spec 未接规则校验，需补规则复算并修正 SKILL/验收表/docs13 与 impact 文案。
6. **R2-08/09（MAJOR）**：入口文档大量过期（438 warn/BOM v1.2/±40 mV/0.3 A/K×16 等，见附录 A）与回归日志/桩证据未入库，需同步后才可宣称“可复现、口径一致”。

复评（Round 2）建议最低门槛：R2-01~03 全部关闭并给出复现证据；R2-04~07 对固件/仿真/案例之一致性给出修订后的数值与脚本输出；R2-08 清单（附录 A）全部核对；R2-09 入库证据。MINOR/NIT 可在同轮顺带修订，不作为放行阻塞。
