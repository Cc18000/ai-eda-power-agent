# 原理讲解包（v4.3 · 14 W 交付版）

> 目的：让**非电子专业**的读者（甲方/项目相关方）看懂整块板：24 V 从 J1 进来，经过哪些器件、电压电流怎么变，最后怎么从 J2 出去得到 0.5–55 V。
> 配套：原理图 v4.3（`hardware/eda/main_power_v43/`）、整机仿真（26 工况）、LTspice 演示工程（`hardware/sim_v43/`）。

## 怎么用（3 个入口）

| 入口 | 文件 | 适合 |
|---|---|---|
| **① 动画讲解页（推荐先看）** | `index.html`（双击用浏览器打开，离线、无需联网） | 按“电走过的顺序”看 9 章：电流路径动画 + 高亮 + 真实仿真波形 + 通俗解释；键盘 ←/→ 翻章 |
| ② 文字手册（可打印） | `manual.md` | 同内容的文字版 + 器件位号表 + 数值 + 常见误解 |
| ③ LTspice 真波形（可复核） | `../hardware/sim_v43/MainPower_v43_demo.asc` / `.raw` + `ltspice_readcard.md` | 打开软件亲眼核对 6 个预置窗格 |
| 术语速查 | `glossary.md` | 60 个术语，每条 1–2 句白话 + 一个类比 |

## 章节结构（与动画页、手册一致）

0. 一张图看懂整机（为什么是“反激 → Boost → Buck”三段）
1. 电从 J1 进来：F1 保险丝 / TVS1 / Q7 防反接 → VIN_PROT
2. 隔离反激级：Q1 253 kHz + T1 变压器 + 整流滤波 → Vbus 21.2 V（TL431+PC817 稳压）
3. 辅源：PS1 隔离模块 + 78M12/78M05 + 3.3 V
4. Boost 升压：L2/Q5/D5/C2 → 65 V（占空比、软启 0.4 V/ms、轻载 burst）
5. Buck 降压：Q6 高边（IR2110+自举）/D6 续流/L3 2 mH/C3 → 0.5–55 V（Vout=D×Vboost）
6. 大脑与神经：4 路 ADC 采样 → 控制环 → PWM；CC/CV；软启状态机 5 阶段
7. 保护怎么保命：硬件 OCP/OVP（LM393→BKIN）+ 软件 OVP/Vboost OVP/短路 + PTC
8. 全过程回放：0 → 300 ms 时间轴（可点“自动播放”逐幕高亮）

## 数据来源

- 全部数值来自 **LTspice 整机开关级仿真**（不是实物测量）：演示工况 24 V → 12 V / 0.98 A，0–300 ms。
- `data.json`：本包用到的全部数值（由 `tools/sim/ltspice/v42/explain_v43_data.py` 从 `.raw/.log` 提取）。
- `img/`：从真实 `.raw` 渲染的波形图（`00_phases_annotated.png` 为 5 阶段总览；`04`–`08` 分章电源/开关细节；`09`–`11` 保护动作）。
- 演示工程：`hardware/sim_v43/MainPower_v43_demo.asc`（125 个可视图元 + `v43_extra.inc` 行为块）与 `MainPower_v43_demo.plt`（6 窗格）。

## 事实核对与已知偏差（本版）

- 原理图 v4.3：129 器件 / 65 网 / 325 脚 / 33 NC，DRC 0/0，verify PASS；BOM v4.2（全立创现货，T1 库存 10 只）。
- 26 工况（14 W 包络）全过，见 `tools/sim/ltspice/v42/cir/final_v43/final_v43_summary.md`。
- **PR-09 已知偏差（甲方接受）**：硬件 OCP 封波实测约 1.6–2.0 µs（过载 1.56 µs、短路 1.97 µs；最坏约 2.6–3 µs），要求 ≤1 µs；本版不换器件。软件 OVP 0.17 ms 满足 ≤200 µs。
- 25 W 输出：甲方目前不要求，按 14 W 连续（ECO-017）交付；恢复方案见 `docs/ECO/ECO-023.md`（挂起）。

## 复现/重新生成

```bash
cd tools/sim/ltspice/v42
python build_v42_full.py --help        # 生成其它工况的 .cir（或 run_final_v43.py 批量）
python explain_v43_data.py            # 从 raw 提取 data.json 与 img/*.png
python fill_learn_v43.py              # 把 data.json 数值填进 index.html 占位符
```

> 打开 `index.html` 时若图片不显示，确认 `img/` 子目录与 `index.html` 同目录；页面全部离线资源，不加载任何外部网站。
