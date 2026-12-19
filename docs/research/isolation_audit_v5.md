# 隔离域审计报告 — 布局 v5.0 → v5.1（原理图 v4.2，129 件 / 65 网）

> 日期：2026-12-20（05:40 兜底轮完成 v5.1 EDA 复核与归档）。脚本：`tools/pcb/audit_v5_isolation.py [v5|v51]`（只读；输出 `hardware/pcb/isolation_audit_v5.json` / `isolation_audit_v51.json`）。
> 判定基线：板框 100×100 4 层；隔离带 X 37.5–43.5 全层禁铜（无铣槽）；跨带隔离件 T1 / PS1 / U4；初级域左（X<37.5）、次级域右（X>43.5）。

## 1. 方法

1. 由 `geom_v5.json`（真实 EDA 焊盘几何）+ 网表网络名，跳过隔离件 T1/PS1/U4，从 PGND / GND 出发沿网表连通性传播，划出 **PRI 18 网 / SEC 47 网**（overlap 0、unclassified 0）。
2. 按引脚网络逐件定域（PRI 37 件 / SEC 89 件），与 placement 中 `role` 对比，列出跨域器件（引脚同时落在 PRI 与 SEC 的器件）。
3. 焊盘级隔离带审计：每颗焊盘按 `placement` 的 x/y/rot 算绝对矩形；非跨带件 PRI 焊盘须 `x1 ≤ 37.5`、SEC 焊盘须 `x0 ≥ 43.5`；跨带件逐脚给出域别与 x 范围。
4. 可布线性判据：同一网络若两侧都有焊盘（⇒ 必然要穿 6mm 全层禁铜带）记入 stranded_nets。

## 2. v5.0 审计结果（FAIL：7 件次级件错侧 + 1 件角色标注错）

`isolation_audit_v5.json`：`pad_violations = 15`（8 件）、`role_mismatch = 1`（R_BLEED：标注 primary，网表域为 SEC）、`stranded_nets = 10`。

| 位号 | 面 | v5.0 坐标 (x,y) mm | 域 | v5.0 违规焊盘 x 范围 mm | 问题 |
|---|---|---|---|---|---|
| R_BLEED | 顶 | (22.00, 69.50) | SEC | 18.29–25.71 | role 误标 primary，被放进顶面**初级区** |
| C_HF | 底 | (36.65, 34.13) | SEC | 36.20–37.10 | 6 件次级底面件随 ZONE_B 打包被排到**带左侧** |
| D1 | 底 | (35.80, 68.18) | SEC | 34.80–36.80 | 同上 |
| D2 | 底 | (31.52, 54.58) | SEC | 30.53–32.53 | 同上 |
| L4 | 底 | (34.60, 61.38) | SEC | 32.50–36.70 | 同上 |
| R2 | 底 | (36.67, 43.40) | SEC | 36.24–37.10 | 同上 |
| R_LED | 底 | (35.94, 41.20) | SEC | 34.79–37.10 | 同上 |
| PS1 | 顶 | (38.30, 47.00) | 跨带 | 38.67–40.47（pin4 GND） | 固有：5.08mm 脚距 < 6mm 带，几何必然（v5.0/v5.1 均存在） |

后果：v5.0 若直接布线，次级网络（VBUS/VBUS_DIV/REC_P/SEC_A/12V_RAW/12V_SEC/FB_REF/OPTO_K/OPTO_A/GND）必须穿越全层禁铜隔离带或被迫在初级侧走线，**隔离失效**。v5.0 的 EDA DRC 之所以 0 违规，是因为区域规则 5/6/7/8 只禁止布线/铺铜/内层铜，不拦器件焊盘——该问题只能由本审计发现。

## 3. v5.1 修正

`tools/pcb/build_layout_v51.py`（v5.0 脚本保留不动）：

- 分域改为**按网表连通性自动传播**（跳过 T1/PS1/U4，从 PGND/GND 出发），不再手写 PRI/SEC 名单；
- 底面例外件与 0603 不再全板打包，按域拆成两个打包区：**PRI: X 0.6–37.3 / SEC: X 43.7–99.4**，每件只允许落在自己域一侧；
- 新增焊盘级域侧校验（非跨带件 PRI 焊盘 `x1 ≤ 37.5`、SEC 焊盘 `x0 ≥ 43.5`；跨带件逐脚检查）。

| 位号 | v5.1 面 | v5.1 坐标 (x,y) mm | 说明 |
|---|---|---|---|
| R_BLEED | 顶 | (64.92, 54.76) | 改标 secondary，移入顶面次级区（包络 X 62.99–66.85） |
| C_HF | 底 | (44.35, 41.87) | 包络 X 43.70–45.00，贴带右缘 |
| D1 | 底 | (45.20, 74.41) | 包络 X 43.70–46.70 |
| D2 | 底 | (49.67, 63.54) | 包络 X 46.27–53.07 |
| L4 | 底 | (48.94, 50.05) | 包络 X 46.24–51.64 |
| R2 | 底 | (59.49, 43.10) | 包络 X 58.14–60.85 |
| R_LED | 底 | (49.63, 38.91) | 包络 X 48.27–50.98 |
| T1 / PS1 / U4 | 顶 | (37.60, 65.00) / (38.30, 47.00) / (40.50, 38.00) rot90 | 跨带件位置与 v5.0 相同 |

## 4. v5.1 审计结果（PASS，残留 1 项固有）

`isolation_audit_v51.json`：`role_mismatch = []`，`pad_violations = 1`，`stranded_nets = 1`——唯一残留 **PS1 pin4（GND，SEC）焊盘 38.67–40.47 在带内**，属 5.08mm 脚距 < 6mm 隔离带的几何必然，已在 `layout_v51_report.json` 的 `band_pad_notes` 标注，EVT 需按实物核爬电/加绝缘片，或改版换 ≥7.62mm 脚距模块。除该项外，129 件中所有非跨带件焊盘均在正确域一侧。

布局统计（`layout_v51_report.json`）：129/129 落位（Top 43 / Bottom 86）；Top = 3 跨带 + 20 初级 + 20 次级，Bottom = 64×0603 + 22 E1 例外；顶面次级占可用区 **84.0% ≤ 85% 门禁**；底面焊盘对顶面焊盘/孔最小间隙 **0.599mm**（U3.2 ↔ R_BLEED.2）≥ 0.4mm；`problems = []`。

## 5. 真实 EDA 复核（v5.1，JLCEDA Pro 4.1.128 CLI 无头）

- 工作副本 `D:/work/YJ/Lceda_Pro/projects/PVL5_025124`（v4.2 导入副本，沿用 v5.0 已建 mech）：`layout_v51_apply.py --no-mech` → place **129/129**（missing []，4 层 Top/Bottom/Inner1/Inner2，saved true）→ 复用 mech（4 孔 Ø3.2 非金属化 / 4 圆禁布 r=4.6 / 隔离带区域 e7945830d30f9ca1 规则 [5,6,7,8]）→ 回读 check → DRC 明细。
- 回读：器件 129、网 65，与 `placement_v51.json` 逐件 **mismatch 0**；走线 0 / 过孔 0 / 铺铜 0；未布线。
- **DRC**：`drcPass=false`（未布线预期）；325 条**全部为 Connection Error**（SMD Pad 246 + TH Pad 79，覆盖 65 网）；**Clearance Error = 0，Device to Prohibited Region = 0**，Prohibited 器件列表空。
- 报告：`hardware/eda/main_power_pcb_v42/reports/01_place_v51.json`、`03_check_v51.json`、`04_drc_v51.json`、`layout_v51_report.json`；工程副本 `hardware/eda/main_power_pcb_v42/MainPower_PCB_v51_placed/`。

## 6. 复现

```
python tools/pcb/build_layout_v51.py
python tools/pcb/render_layout_v51.py          # 需 matplotlib 的 python
python tools/pcb/audit_v5_isolation.py v51     # 只读审计
python tools/eda/main_power/layout_v51_apply.py --no-mech   # 真实 EDA 应用 + DRC（需 EDA CLI）
```

## 7. 结论与待办

- **v5.1 取代 v5.0 作为待确认布局**：v5.0（`5c8941a`、docs/36）存在 7 件次级器件错侧，**不得据此布线**；本轮未改原理图 v4.2 / BOM / 参数 / 固件，仅重排布局并复核。
- 仍待甲方：① 审阅 `hardware/pcb/layout_v51_top.png` / `layout_v51_bottom.png` 与 docs/37；② 确认 E1 例外（22 件小 SMD 下底面）或改选；③ 确认后才进入布线/铺铜/内层平面/DRC 清零/DFM/Gerber（仍**禁止下单**）；④ T1 C39327599 10 只下单前锁定/补货确认。
- 未布线、未出 Gerber、未采购未付款。
