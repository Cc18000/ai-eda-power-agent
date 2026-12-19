# hardware/eda/main_power_v20 — 原理图 v2.0（ECO-012，7 页 / 88 器件 / 46 网）

- `MainPower_24V_Isolated/`：真实嘉立创 EDA Pro 4.1.128 工程（Schematic_main_power 7 页）。
- `Netlist_main_power.net`、`Schematic_main_power_*.svg` ×7、`preview/*.png` ×7、`gen_report.json`、`export_report.json`、`verify_main.json`、`BOM_main_power.csv`、`bom_crosscheck.csv`、`drc_summary.json`。
- 校验：`python tools/eda/main_power/verify_main_v20.py` → `pass: true`（DRC 0 error / 0 warning；ATTRMATCHCODE 0、CHECKFLOATPIN 0；BOM v2.0 88/88 exact）。
- 生成/复现：`python tools/eda/main_power/build_v20_schematic.py`（模板工程 `MainPower_Template` → 生成 → 导出 → 解 SVG → 同步本目录）。
