# hardware/eda/main_power_v30 — 原理图 v3.0（ECO-013，10 页 / 140 器件 / 75 网）

- `MainPower_24V_Isolated/`：真实嘉立创 EDA Pro 4.1.128 工程（Schematic_main_power 10 页，自建全桥逆变+EE30 隔离+整流滤波链路）
- `Netlist_main_power.net`、`Schematic_main_power_*.svg` ×10、`preview/*.png` ×10、`gen_report.json`、`export_report.json`、`verify_main.json`、`BOM_main_power.csv`、`bom_crosscheck.csv`、`drc_summary.json`
- 校验：`python tools/eda/main_power/verify_main_v30.py` → `pass: true`（140 器件 / 75 网 / 363 引脚 / 28 NC；DRC 0 error / 0 warning；BOM v3.0 对账 139 exact + T1 自绕）
- 生成/复现：`python tools/eda/main_power/make_gen_v30.py` → `python tools/eda/main_power/build_v30_schematic.py`；BOM：`python tools/bom/gen_bom_v30.py`
