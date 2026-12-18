# 案例 1 · 555 呼吸灯（嘉立创 EDA CLI 实测）

> 目的：用最小电路打通「嘉立创 EDA 专业版 CLI → `.eprj3` 工程 → 原理图源数据 → 网表/DRC/SVG」全链路，作为赛事要求的“≥3 个可运行案例”之案例 1，并验证 Skill 的 EDA 适配层。

## 实测环境（2026-12-18）

- 客户端：**JLCEDA Pro 4.1.128**（`D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，国产版 `lceda-pro`）
- 运行模式：`HALF_OFFLINE`；CLI 会话用 `open --path <Case1_555_Breathing_LED.eprj3> --headless true`
- 全部器件通过 `eda.lib_Device.getByLcscIds(...)` 从系统库解析，**无手写元件符号**；放置/连线/网络标签全部通过 `sch_SourcePrimitiveComponent.add`、`sch_SourcePrimitiveWire.add`、`sch_SourcePrimitiveAttribute.addNetLabel` 写入；`waitForPersistReady` + `waitForAllDocsConsistent` 落盘。

## 电路（5V 输入，约 0.7Hz 呼吸）

```
5V_IN (+ J1) ─┬─ C4 100nF ─ GND
              ├─ U1 NE555: VCC(8), RESET(4)=VCC
              ├─ R1 10k VCC→DIS(7); R2 100k DIS→THR(6)+TRIG(2); C1 10uF THR→GND     (慢速充放电)
              ├─ C2 100nF CV(5)→GND
              └─ OUT(3) → R3 10k → RC 节点 → C3 47uF/16V(+) → GND
                                         ├─ R4 1k → D1 LED 阳极→ 阴极 GND
```

- 近似振荡周期 `T≈0.693·(R1+2R2)·C1 ≈ 1.46 s`（约 0.69Hz）；
- OUT 方波经 R3/C3 积分（τ=R3·C3≈0.47s）变为缓慢上升/下降的包络，再经 R4 驱动 LED，形成“呼吸”亮度变化；
- R3/C3 同时作为输出到 LED 的限流/平滑（LED 峰值电流约 (5−1.9)/1k≈3mA，安全）。

## 结果（已验证）

| 检查 | 结果 |
| --- | --- |
| 放置器件 | **11** 个：U1 NE555、R1 10k、R2 100k、R3 10k、R4 1k、C1 10µF、C2/C4 100nF、C3 47µF/16V、D1 红光 LED、J1 PH2.0-2P |
| 导线 / 网络标签 | 28 段 / 28 个（每个引脚 1 段引出线 + 1 个标签） |
| EDA 网表（Protel2） | 8 个网络（VCC/GND/DIS/THR/CV/OUT/RC/LEDA），28 个引脚连接与设计**逐一相等**（`verify_case1.json`：`pass: true`） |
| 原理图 DRC | **0 error / 1 warning**：`warn ATTRMATCHCODE`（R1–R4、C1 为扩展库件，Value 属性与目录属性不一致提示；不影响网表/连通） |
| BOM | 9 行（11 器件按型号+值归并）；**注意**：客户端 `getBomFile()` 在 headless 模式抛内部错误（`Cannot read properties of undefined (reading 'uuid')`），因此 `BOM_case1_555.csv` 由**真实导出网表** `Netlist_case1_555.net` 解析生成（`parse_netlist.py`） |
| 原理图 SVG | 已导出 `Schematic_case1_555.svg`（100KB） |

## 文件清单

- `Case1_555_Breathing_LED.eprj3` + `sch/`、`pcb/`、`panel/`：可直接用嘉立创 EDA 专业版打开的工程（文件夹工程；用“打开工程 → 选择 .eprj3”）
- `Netlist_case1_555.net`（Protel2）、`Schematic_case1_555.svg`、`BOM_case1_555.csv`
- `verify_case1.json`、`export_report.json`
- 生成/验证脚本：`tools/eda/case1_555/gen_case1.js`、`export_case1.js`、`parse_netlist.py`（另见根仓库 `tools/eda/case1_555/`）

## 复现命令（关键步骤）

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
# 1) 打开工程（无头会话；也可去掉 --headless 在 GUI 中看）
"$CLI" open --path "D:/work/AI_EDA/hardware/eda/case1_555/Case1_555_Breathing_LED.eprj3" --headless true
# 2) 生成原理图（放置 11 器件 + 28 导线 + 28 标签；会先清空已有原理图）
"$CLI" invoke --session <sessionId> --code-file tools/eda/case1_555/gen_case1.js --timeout 120000
# 3) 导出网表/SVG + 跑 DRC
"$CLI" invoke --session <sessionId> --code-file tools/eda/case1_555/export_case1.js --timeout 90000
# 4) 校验网表并生成 BOM
python tools/eda/case1_555/parse_netlist.py
```

> 工程直接从原客户端工作区复制而来（`D:/work/YJ/Lceda_Pro/projects/Case1_555_Breathing_LED/`）；重新生成时以脚本为准，完成后把 `sch/` 覆盖回来即可。详细报告见 `tools/eda/case1_555/gen_report.json`（0 错误）与 `verify_case1.json`。
