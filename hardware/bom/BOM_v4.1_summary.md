# BOM v4.1 摘要（ECO-016 + ECO-017 · v4.1 原理图：π 滤波 C_RECP + TL431/COMP 补偿重设计 + R_BIAS）

- 文件：`hardware/bom/BOM_v4.1.csv`（95 行）：EDA 位号 **129** 个 / 129 件（含自备 U1 1 件，不采购；PCB 采购件 128 件）+ 沿用 v2.0 的接口/结构/线材配件 8 行 / 47 件 + 配件行 `F1-FUSE`（C142702，Qty 1，不上板）+ 非 LCSC 行 8 行（亚克力底板/外壳/线材/PCB/DNP 预留等，不计入 129 位号）
- 生成：`tools/bom/gen_bom_v41.py`（读 BOM_v4.0.csv + v4.1 变更表，逐位号对 `hardware/eda/main_power_v41/Netlist_main_power.net` 实产网表核对 LCSC/MPN/位号 → 129/129 PASS）
- 映射：`hardware/bom/LCSC_MAP_v4.1.json`（129 位号 → final_lcsc/mpn/value/footprint）

## 相对 v4.0 的变化（+5 位号，124 → 129）

| 项 | 内容 |
|---|---|
| 新增（ECO-016 P1） | **C_RECP** 470µF/35V 固态聚合物 C46550472（与 C1 同料；REC_P→GND，与 L1 220µH + C1 470µF 构成 π 滤波）；BOM 行 `C1,C_RECP` Qty **2**，C46550472 合计 **2 只** |
| 反馈补偿（ECO-016 P2） | 撤 v4.0 行 `C_COMP,C_TL` 10nF C57112 ×2；新增 **R_TL** 47kΩ 0603 C25819（OPTO_K→TL_MID）+ **C_TL** 100nF 0603 C14663（TL_MID→FB_REF，串臂）+ **C_HF** 4.7nF 0603 C53987（跨 OPTO_K–FB_REF）；**R_COMP** 1kΩ 0603 C21190（UC_COMP→COMP_MID）+ **C_COMP** 4.7µF/16V X5R 0603 C19666（COMP_MID→PGND，替代原 10nF）；R_FBU 16.5k C273769 / R_FBL 2.2k C4190 / R_LED 4.7k C23162 / R_CS 2×0.15Ω C2941075 不变 |
| 阴极偏置（ECO-017） | 新增 **R_BIAS** 3.3kΩ 0805 C26010（VBUS→OPTO_K，TL431 Ik≥1.03mA，CTR 150–350% 稳定；10k/4.7k 不足） |
| 未改 | T1 POE40Q-24ED C39327599（自定义工程库器件）；F1 座 C206887 + 配件 F1-FUSE C142702；U1 自备；其余 119 位号与 v4.0 完全相同 |

## 新增 / 换料 LCSC 编号与库存快照（2026-12-20 02:05–02:10，LCSC 商品页抓取，非下单锁库）

| 位号 | LCSC | MPN / 规格 | 类别 | 库存（观测） | 备注 |
|---|---|---|---|---|---|
| C_RECP（并入 C1 行） | C46550472 | MA35V470M10X13 · 470µF/35V 固态 D10×13 | 电容 | **47,607** | MOQ 1；MA35V470M10X13 (JIERR 470µF 35V solid; C1 + C_RECP = 2 pcs) |
| R_TL | C25819 | 0603WAF4702T5E · 47kΩ ±1% 0603 | 电阻 | **251,800** | MOQ 100；0603WAF4702T5E (UNI-ROYAL 47kΩ 0603 1%, Basic) |
| C_TL | C14663 | CC0603KRX7R9BB104 · 100nF ±10% 50V X7R 0603 | 电容 | **in stock** | not re-probed；CC0603KRX7R9BB104 (YAGEO 100nF 0603, Basic; reused v4.0 part) |
| C_HF | C53987 | 0603B472K500NT · 4.7nF ±10% 50V X7R 0603 | 电容 | **230,700** | MOQ 50；0603B472K500NT (FH 4.7nF 50V X7R 0603, Basic) |
| C_COMP | C19666 | CL10A475KO8NNNC · 4.7µF ±10% 16V X5R 0603 | 电容 | **234,040** | MOQ 10；CL10A475KO8NNNC (SAMSUNG 4.7µF 16V X5R 0603, Basic) |
| R_COMP | C21190 | 0603WAF1001T5E · 1kΩ ±1% 0603（与 R_CSF/RL10/RL11 同料） | 电阻 | **in stock** | not re-probed；0603WAF1001T5E (UNI-ROYAL 1k 0603, Basic; reused v4.0 part) |
| R_BIAS | C26010 | 0805W8F3301T5E · 3.3kΩ ±1% 0805 | 电阻 | **504,200** | MOQ 100；0805W8F3301T5E (UNI-ROYAL 3.3kΩ 0805 1%, Basic) |
| T1（未改，复核） | C39327599 | POE40Q-24ED · Coilcraft 40W PoE 反激变压器 | 磁元件 | **10** | MOQ 1；POE40Q-24ED (Coilcraft, T1; 1+ $7.104) |

## 注意 / 风险（如实）

- **T1（C39327599）立创库存仅 10 只**（2026-12-20 02:05 复核，MOQ 1，1+ $7.104）——仅够 1–3 块样板；批量前必须确认补货；备选 POE36PR-12ED（C39773733）为重新设计，非直接替换。
- **R_BIAS 3.3k（C26010）0805 最坏功耗 ≈106mW/125mW**（TL431 全导通、Vk=2.5V 极端）——紧靠 U3 放置并留铜，EVT 实测温升。
- **R_LED 4.7k 保留且不可改小**（ECO-016 反例：2.2k 出现 0.26Vpp 极限环）；R_BIAS 分流后光耦 LED 电流仅 0.2–0.7mA，需 EVT 复核 CTR 下限（150%）下的环路相位裕度。
- **输出连续包络 14W（15W 短时）**：ECO-017 P5 建议 POUT_MAX 16W→14W（仅提案/固件待改）；BOM 硬件本身不因包络改变，但 24V/0.65A、36V/0.44A、55V/0.29A 额定点须按 14W 重定额。
- 库存/价格为 2026-12-20 时点，未下单；C14663/C21190 为 v4.0 沿用料（未在本次单独复核库存）。本表为采购/选型口径，未做全 BOM 库存签核。

## 全 BOM 库存门禁（2026-12-20 02:15–02:30，`STOCK_v4.1.md` / `STOCK_v4.1_RECOVERY.md`）

- 75 个唯一 LCSC 号全量查询（`stock_v41.json`，02:15:49；02:21–02:26 逐项重查一致）：**66 个覆盖 ≥10 板**；**9 个低/零/不可核**；门禁 **FAIL → 布局阻塞**（未改 BOM 料号）。
- 零库存（wmsc API stock=0）：C142454（SS310×5）、C2060768（U7 INA240A2DR）、C2103766（R_RT 6.8k）、C53244563（H1/H2 1×20P 排母）、C57112（C31–C33 10nF×3）。
- API 无数据（result=null，商品页存在）：C84608（L4）、C970829（PS1）、C37354276（TRM1）。
- 临界：C39327599（T1）**10 只=10 板**；C51484194（L2）**9 只=9 板**。
- 替代提案（未落 BOM；`STOCK_v4.1_RECOVERY.md` 与并行映射 `stock_recovery_v41.json` 交叉核对，关键候选 detail API 复验；EDA 库实测可解析放置）：SS310→**C15874** MDD（313,940，备 C116705 9,320 已测）；6.8k→**C23212**（722,100）；10nF→**C1589**（930,650）；排母→**C41417332**（2,765，EDA 已测）或 **C46595982**（2,095）；L4→**C167967**（31,290，备 C354610 4,600 已测）；PS1→**C2992384**（1,156，EDA 已测）或 C7500924（699）；TRM1→**C125331**（1,589，非板载）。
- **U7 阻塞决策**：SOIC-8 增益 50 全无现货；2A = 换 TSSOP-8（**C129949 INA240A2PWR** 308 或 **C544529 INA240A2QPWRQ1** 193；D/PW 引脚号不同，需换符号+封装，芯片/增益/固件不变）；2B = 保持 SOIC-8 换 INA240A1DR（10,842，增益 20）需改 Rsh+固件标定（不推荐）；2C = 等货/订货 C2060768。
- **L2（9 只）**：保留并补货，或复议 ECO-012 曾否决的 C53190548（440，1mH 5A，但 D=13mm 改封装+需重仿真）；**T1（10 只，零余量）**、**L3（20 只，下一瓶颈）** 需确认补货。
- 详见 `hardware/bom/STOCK_v4.1_RECOVERY.md`；`LCSC_MAP_v4.1.json` meta 已加 `stock_check_2026-12-20` 摘要。

