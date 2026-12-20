# PROGRESS · 14 W 交付版 + 原理讲解包

格式：`[时间] 阶段 · 事件`

- [2026-12-20 21:42] A1 完成：`v42_models.lib` 已加入 INA240_V42 输出动态（SR 2 V/µs、BW 400 kHz）与 LM393_V42 传播延时（tpd 1.3 µs）；LMV393_V42 已在库中（未选用）。
- [2026-12-20 21:42] A2 启动：26 工况重跑（后台任务 k6LqMC → `cir/final_v43_runner.log`）。
- [2026-12-20 21:42] B 计划已建档：`docs/learn_v43/PLAN.md`；定时巡检已创建（每小时，至 23:59）。
- [2026-12-20 21:50] A4 完成：演示工程用含延时模型重跑（8m01s，rc=0）：vout_term=12.0016 V、vboost=64.996 V（pp 0.340）、vbus=21.212 V（pp 0.069）、I(Rsh)=0.9815 A、flt=0、vout90=235.2 ms、run=261.5 ms；波形图重绘。
- [2026-12-20 21:52] B1/B2/B3/B4 初稿完成：data.json、img/*（缺保护 09–11）、manual.md（约 8.1k 字，含 60 术语 glossary.md）、index.html（9 章动画页，Edge headless 渲染验证通过）、ltspice_readcard.md、README.md；修正 L3=2 mH、无 ADuM1200/初级 78M05 等事实。
- [2026-12-20 21:59] A2 进行中：wave1 完成 cold_1v_R/cold_5v_R/cold_12v_R（~936–1025 s/例，较 ECO-022 慢 ~2×）；wave2 运行中（cold_0p5v/cold_24v/36v/48v/55v/22v/26v/boost30）。
- [2026-12-20 22:00] 待办：矩阵完成后运行 analyze_final_v43.py → 保护数据/图 09–11 → 填充 OCP 延时 token → 文档收口 → run_all 回归。
- [2026-12-20 22:41] 矩阵进度：16/26 已完成（含 3 个冷启因 12 路并发争用超时 2400 s：cold_0p5v_R/cold_24v_R/cold_36v_R/cold_48v_R 共 4 个需重跑，已写 run_retry_v43.py 待 wave4 后执行）；wave4 进行中（line_step/ocp/ovp/swovp/step_down + cc_24v/cc_55v/noload）。
- [2026-12-20 22:41] 保护提前批（prot_early）结果：ocp_5v_2ohm I(Rsh) 越阈→BKIN=1.56 µs（IOUT_ADC→BKIN 1.15 µs）；short_12v=1.97 µs；swovp 0.171 ms；vbo72 0.149 ms；ovp_59v_hw 提前跑被终止（超时争夺资源），等待矩阵结果。→ 已写入 docs/research/pr09_hardware_ocp_delay.md 并同步手册/读图卡/HTML。
- [2026-12-20 22:43] 巡检：`final_v43_summary.md`(20:08)/`.json`(20:06) 均**早于** PROGRESS(22:41) → A2 矩阵未收口、摘要仍为旧版；`hardware/sim_v43/MainPower_v43_demo.raw`(1.79 GB)/`.log`(3.9 KB) 存在；`index.html`(53.8 KB)/`manual.md`(58.0 KB)/`ltspice_readcard.md`(6.4 KB) 存在且非空。
- [2026-12-20 23:12] A2 完成：4 个超时冷启（cold_0p5v/24v/36v/48v）重跑通过；`analyze_final_v43.py` → **26/26 PASS**（新基线：12 V/0.98 A 效率 75.5%、24 V 81.4%、55 V 82.0%、step_up ±0.2 V 2.73 ms、SW OVP 0.17 ms、Vboost 72 V OVP 0.15 ms、OCP 峰值 1.162 A、短路 1.167 A、HW OVP 57.94 V）。
- [2026-12-20 23:15] A3/A4/A5 完成：演示工程新模型重跑并重绘 figures；pr09_hardware_ocp_delay.md、验收表附录、gap 分析横幅、docs/09 §16、README、v43 导读、ECO-023 §7 均已同步；讲解包 data.json/img（11 图）/manual/glossary/readcard/index.html 全部完成并数值核对。
- [2026-12-20 23:15] B5/B6 待做：run_all.sh 回归 + 最终 截图抽检 + 清理临时文件并关闭巡检。
- [2026-12-20 23:18] C1 完成：`bash tools/test/run_all.sh` → **ALL_PASS**；`verify_main_v43.py` → **PASS**。
- [2026-12-20 23:20] B5/B6/C2/C3 完成：手册/术语/读图卡/HTML 数值与 data.json 核对一致（含 OCP 1.56/1.97 µs、效率 75.5/81.4/82.0%、阶跃 1.113 V/1.44 ms/2.73 ms、HW OVP 57.94 V、SW OVP 0.17 ms、Vboost 72 V 0.15 ms）；根 README / docs/09 §16 / 验收表附录 / v43 导读 / gap 横幅 / ECO-022 注记 / ECO-023 §7 全部更新；临时截图与中间 raw 清理；巡检关闭。**全部完成。**
- [2026-12-20 23:18] C1 完成：`bash tools/test/run_all.sh` → **ALL_PASS**；`verify_main_v43.py` → **PASS**。
- [2026-12-20 23:20] B5/B6/C2/C3 完成：手册/术语/读图卡/HTML 数值与 data.json 核对一致（含 OCP 1.56/1.97 µs、效率 75.5/81.4/82.0%、阶跃 1.113 V/1.44 ms/2.73 ms、HW OVP 57.94 V、SW OVP 0.17 ms、Vboost 72 V 0.15 ms）；根 README / docs/09 §16 / 验收表附录 / v43 导读 / gap 横幅 / ECO-022 注记 / ECO-023 §7 全部更新；临时截图与中间 raw 清理；巡检关闭。**全部完成。**
