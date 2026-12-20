# 14 W 交付版（v4.3）工作计划与状态

> 甲方决定（2026-12-20 21:20）：**PR-09 硬件 OCP ≤1 µs 不做，接受偏差；输出功率按 14 W 连续（ECO-017）；流程终点 = 仿真 + 演示工程；不打板/不打样；25 W（ECO-023）挂起、PR-09 硬件改动不做。**
> 新增重点交付：**原理讲解包**（动画讲解 + 手册 + LTspice 读图卡）。

## A. 基线收口（负责人）
- [x] A1 模型补真实延时：INA240 SR=2 V/µs / BW=400 kHz；LM393 tpd=1.3 µs（已改 `tools/sim/ltspice/v42/v42_models.lib`）
- [x] A2 26 工况重跑（`cir/final_v43/`）并评估 `final_v43_summary.md/.json`
- [x] A3 提取 PR-09 实测：I(Rsh) 越阈 → IOUT_ADC 越阈 → BKIN 低 → PWM 全关（OCP / 短路 / 硬件 OVP）
- [x] A4 演示工程（`hardware/sim_v43/`）用新模型重建重跑，确认数值
- [x] A5 文档收口：ECO-023 挂起、PR-09 偏差记录、docs/09 v1.9、验收表、README、v4.3 导读、gap analysis 顶部注

## B. 原理讲解包（`docs/learn_v43/`）
- [x] B1 数据与波形：从 `MainPower_v43_demo.raw` 与 OCP/OVP 工况 raw 抽关键数值与波形 PNG（`img/`）
- [x] B2 手册：`manual.md`（9 章通俗讲解 + 器件表 + 数值表 + 术语表）
- [x] B3 动画讲解页：`index.html`（离线单文件，电流路径动画 + 分章 + 数值联动 + 波形图）
- [x] B4 LTspice 读图卡：`ltspice_readcard.md`（6 窗格读法、正常范围、5 个关键时刻）
- [x] B5 一致性校验：讲解数字 vs `MainPower_v43_demo.log` / `final_v43_summary.json`（脚本核对）
- [x] B6 试读验收 & 定稿（`PROGRESS.md` 记录 DONE）

## C. 交付检查
- [x] C1 `bash tools/test/run_all.sh` → ALL_PASS；`verify_main_v43.py` → PASS
- [x] C2 README 最新进展更新为“14 W 交付基线 + PR-09 偏差 + 讲解包”
- [x] C3 清理中间 raw/临时目录；关闭定时巡检
