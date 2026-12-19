# BOM v4.0 摘要（ECO-015 · v4.0 原理图：POE40Q-24ED 单管反激 + UC3843 + TL431/PC817）

- 文件：`hardware/bom/BOM_v4.0.csv`（90 行）：EDA 位号 124 个 / 124 件（含自备 U1 1 件，不采购；PCB 采购件 123 件）+ 沿用 v2.0 的接口/结构/线材配件 8 行 / 47 件 + 配件行 `F1-FUSE`（C142702，Qty 1，不上板）+ 非 LCSC 行 8 行（亚克力底板/外壳/线材/PCB/DNP 预留等，不计入 124 位号）
- 生成：`tools/bom/gen_bom_v40.py`（读 BOM_v2.0.csv + 新器件表，逐位号对 `hardware/eda/main_power_v40/Netlist_main_power.net` 实产网表核对 LCSC/MPN/位号 → 124/124 PASS）
- 映射：`hardware/bom/LCSC_MAP_v4.0.json`（124 位号 → final_lcsc/mpn/value/footprint）

## 相对 v2.0 的变化

| 项 | 内容 |
|---|---|
| 删除 | M1（TVRB2424YMD-30WR3 C5441760）；原 F1 保险管 SGT520-2A（C2997153）与 F1-SOCKET 合并 |
| F1 | 改为 5×20mm 保险丝座 64600001003（C206887，Littelfuse，250V/6.3A 支座型）；保险管 2A/250V 慢断 0218002.MXP（C142702）列配件行 `F1-FUSE`（Qty 1，不上板） |
| 新增隔离/反激功率件 | T1 POE40Q-24ED C39327599（自定义工程库器件）；Q1 IRF540N C2566；D_RCD、D1、D2 SS310 C142454 ×3；C_RCD 22nF/100V 1206 C48996；R_RCD1–4 + R_BLEED 4.7k/1W 2512 C333626 ×5；R_CS1/R_CS2 0.15Ω 2W 2512 C2941075 ×2；R_G 10Ω C22859；RGS_F 10k C25804；R_CSF 1k C21190；C_CS 100pF C14858；L1 220µH 3A C5273828 |
| 新增控制/反馈/偏置 | U2 UC3843BP-SO8-R C75526；R_RT 6.8k C2103766；C_CT 1nF C1588；C_VREF/C_VCC/C_A1/C_A3 100nF C14663 ×4；C_A2/C_VCC2 10µF/25V C96446 ×2；C_COMP/C_TL 10nF C57112 ×2；U3 TL431AIDBZR C23892；R_FBU 16.5k C273769；R_FBL 2.2k C4190；U4 PC817C-MS C7472816；R_LED 4.7k C23162；U9 78M12 C347282；R9 22Ω/1W C175252；TVS6 SMAJ26A C283898 |

## 注意 / 风险（如实）

- **T1（C39327599）立创库存约 10 只**（2026-12-19 22:10–22:25 时点，MOQ 1，1+ $7.104）——仅够 1–3 块样板；批量前确认补货；备选 POE36PR-12ED（C39773733）为重新设计（非直接替换）。
- **T1 为 EDA 工程库自定义器件**：系统库 `getByLcscIds('C39327599')` 返回 null；每次新会话放置前须先运行 `tools/eda/main_power/poe40q/_gen_create.js`（详见 docs/research/poe40q_lib_part.md）。
- **C_A3 接法**：按任务书 C_A1、C_A3 均接 VIN_U9（U9 输入去耦）；v3.0 曾把 C_A3 接 12V_PRI（输出去耦）。12V_PRI 输出侧本版仅 C_A2 10µF；如需输出高频去耦，可在 `make_gen_v40.py` 把 C_A3 改为 1=12V_PRI 后重跑 build（1 行改动）。
- **R_LED（C23162 4.7k 0603）功耗 ≈60mW/100mW**（3.56mA）：长期高温降额偏紧，EVT 实测温升，必要时改 0805 或 ≥4.7k 规格。
- **R_FBU=16.5k / R_FBL=2.2k → Vbus 21.21V**：固件参考 21.5V（19.2–21.5V 容差内）；R_FBU 由 ECO-014 的 19.1k（C103370）更新为 16.5k（C273769）。
- 价格/库存为 2026-12-19 时点，未下单；本表为采购/选型口径。

