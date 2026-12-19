# 21 · PCB 摆位与封装锁实（1:1 courtyard 占位核算 · 隔离带骑跨几何 · v1.6 基线）

> 版本：**v1.6**（2026-12-19）｜基线：**v1.6（ECO-007 生效，tag `order-ready-v1.6`）**｜性质：**PCB 前置设计产物——只做封装锁实与占位核算，不下 PCB 单、不出 Gerber**。
> 本文**不改** v1.6 的电路/网表/参数/已签核的 139 件电子料 BOM；所有新数据来自 `hardware/pcb/` 下 4 个机器可读文件（`eda_footprint_probe_v16.json` / `footprint_lock_v16.json` / `place_check_v16.json` / `placement_v16.json`），由 `tools/pcb/` 三个脚本生成与校验，`bash tools/test/run_all.sh` 内含 14 项 `test_pcb_place.py` 断言。
> 依据：`docs/19-PCB布局约束与器件摆放计划.md`（v1.6）、`hardware/bom/BOM_v1.6.csv`、`hardware/bom/ORDER_CHECKLIST_v1.6.md` §B、`hardware/eda/main_power/BOM_main_power.csv`（139 件）、`hardware/eda/main_power/Netlist_main_power.net`、`hardware/pcb/eda_footprint_probe_v16.json`（嘉立创 EDA 4.1.128 客户端库实测几何）。

---

## 0. 结论速览（先看这张表）

| # | 结论 | 数字（可复算） | 处置 |
| --- | --- | --- | --- |
| 1 | **160×110 平面摆位（全部落板面）不满足次级区 ≤85% 门禁** | 次级区需求 **10601.4 mm²** / 可用 **11148.5 mm²** = **95.09%**（超门禁 **1125.2 mm²**）；初级区 3350.6/5262.5 = **63.67%** | 平面摆位 **FAIL**（`place_check_v16.json` → `verdict.flat_160x110 = FAIL`） |
| 2 | 纯几何装箱在 160×110 **能塞下**，但只剩 ~4.5% 通道余量 | MaxRects 139/139 件、0 重叠、0 违规；板面覆盖 89.83% + 安装孔/跨带占位 5.7% → 余 **≈4.5%（≈500 mm²）** | 不可作为布局依据（无走线/铺铜/间距余量），仅用于证明"面积账不是模型误差" |
| 3 | 160×110 要过门禁只有两条路：**核心板下叠装**（不改 BOM）或 **L2/L3 立式** | 叠装 84.80%（余 22.7 mm²，**门禁边缘**）；立式 70.67%（但顶高 46.5–49 mm） | 叠装=可试但不稳健；立式=不推荐（高度/机械） |
| 4 | **推荐路径：ECO-008 草案「板框 180×120」**（不改电路/网表/139 件电子料） | 次级区 **72.79%**（余 **1777.6 mm²**）；初级区 **58.19%**；装箱 139/139、**0 违规**；175×115 亦可（79.26%，余 768 mm²） | 草案见 `docs/ECO/ECO-008-草案.md`，**待负责人/甲方签核后生效**；生效前不改 v1.6 任何值 |
| 5 | **跨带三件里 U4、PS1 达不到 6.0 mm 铜-铜隔离规则**（真实焊盘坐标算得） | U4（ADuM1200ARZ，SOIC-8N）铜距 **3.46 mm**；PS1（B2412S-2WR3，SIP）铜距 **3.28 mm**；T1（EE30，行距 25.0）可做到 ≥6 mm（待骨架实测） | 记为**偏差项 D-01/D-02**：隔离由器件自身额定保证（ADuM1200 2.5 kVrms / B2412S 1.5 kV），PCBA 6 mm 规则在这两处不可实现；**不擅自改料**，处置建议见 §5.3 |
| 6 | 机械/限高核对发现：**OLED 11 mm 架高与核心板顶面器件干涉 ~2.3 mm** | 母座 8.5 + 板 1.6 + 顶面最高件（USB 座 ≈3.2）= 13.3 mm > ST5–ST8 立柱 11 mm | 记为 **H-01**：ST5–ST8 改 ≥M3×10+6（16 mm）或 OLED 移出核心板投影；不涉 BOM v1.6 电子料 |

> 一句话：**v1.6 的 160×110 在 1:1 真实封装包络下装不下（95.1%），建议走 ECO-008 把板框放到 180×120（72.8%）再开 EDA PCB 布局；跨带 U4/PS1 的 6 mm 规则偏差须在 PCB 复评时签字确认。**

---

## 1. 输入与可复现性

| 文件 | 内容 | 生成/校验 |
| --- | --- | --- |
| `hardware/pcb/eda_footprint_probe_v16.json` | 57 个 LCSC 组（54 组命中）从嘉立创 EDA 客户端系统库实测的封装几何：`bodyBBox / fullBBox`（mil，另附 mm）、焊盘数、逐焊盘 x/y/w/h/hole | `python tools/pcb/probe_footprints.py`（需打开的 EDA 会话；仅抓取时用） |
| `hardware/pcb/footprint_lock_v16.json` | **封装/焊盘/限高锁实表**：142 项 = EDA 139 件（`counted`）+ 3 个机械/伴随项（OLED、HS7、HS8）+ `merged_items`（F1-SOCKET→F1、H1/H2→U1） | `python tools/pcb/build_lock.py`（确定性重建） |
| `hardware/pcb/place_check_v16.json` | 5 个方案的占位需求/可用面积/占用率/门禁/装箱结果/违规 + 跨带三件几何审计 + verdict | `python tools/pcb/place_check.py` |
| `hardware/pcb/placement_v16.json` | **1:1 包络摆位**（推荐方案 180×120）：136 件坐标 + 3 件跨带固定位 + L1 层清单；坐标原点左下、mm | `python tools/pcb/place_check.py --write-placement` |
| `tools/test/test_pcb_place.py` | 14 项断言：件数/分区/库几何一致性（不许手改库尺寸）/高度/占用率独立复算/门禁/重叠/越界/禁带/安装孔/骑跨铜距 | `bash tools/test/run_all.sh` 自动执行 |

**占位（env）定义（写死）**：
- `eda_lib` 件（123 件）：`env = (fullBBox ∪ bodyBBox) 外接盒 + 2×0.25 mm guard`（guard 为贴片/插件装配间隙，IPC 常用 0.25 mm 档）。测试逐件复算，误差 >0.01 mm 即失败。
- `override` 件（16 件，库几何缺失或库几何不是"成品包络"）：手填值 + `src_note` 来源 + `conf`（high/med/low），逐条见 §2.2。

---

## 2. 封装锁实表

### 2.1 总账

| 项 | 值 |
| --- | --- |
| 锁表项 | 142（EDA 139 + OLED + HS7 + HS8）；伴随并入 3（F1-SOCKET→F1；H1、H2→U1 核心板包络内） |
| 几何来源 | `eda_lib` 123 件（真实库 fullBBox）；`override` 16 件（手填，含来源与置信度） |
| 分区 | 初级 PRI 48 件 / 次级 SEC 88 件 / 跨带 BAND 3 件（T1、U4、PS1） |
| 板面占位合计（L0） | **14195.4 mm²**（PRI 3350.6 + SEC 10601.4 + 带内 243.4；跨带件按包络分摊，见 §4.1） |
| 最高件 | **F1 = 22.0 mm**（5×20 保险丝座带盖，估）；其后 C2/C3 与 Q1–Q6 = 20.5 mm、L3 18.5、T1 18.0、L2/NTC1 17.5、C_DC 16.0 |

### 2.2 16 件 override（库几何不适用或缺失）

| 位号 | 占位 w×d（mm） | 高（mm） | 置信 | 依据（src_note 摘要） |
| --- | --- | --- | --- | --- |
| **T1** | 35.0 × 27.0 | 18.0 | **low** | EE30/15/7 卧式骨架 5+5，P5.0/行距 25.0（ORDER_CHECKLIST §B）；EDA 仍为 EE19 占位。**待买 1 套骨架实测后锁定** |
| **L1** | 30.0 × 30.0 | 13.5 | med | T106-26 OD26.9×ID14.5×H11.1 + 49T×0.8 mm 单层（成品 OD≈28.6）+1.4 引脚间隙 |
| **L2** | 46.5 × 46.5 | 17.5 | med | T157-26 OD39.9 + 98T×1.2 mm **2 层**：窗口填充 28%、径向 build≈2.6 → 成品 OD≈45.1；+1.4 引脚间隙 |
| **L3** | 49.0 × 49.0 | 18.5 | med | T157-26 OD39.9 + 145T×1.2 mm **3 层**：径向 build≈4.0 → 成品 OD≈47.8；+1.2 引脚间隙 |
| **C_DC1/C_DC2** | 27.0 × 7.5 | 16.0 | high | KEMET R60DN44705030J（C3775356）L26.5×W7.0×H16.0，P=22.5（库无此 LCSC，EDA 仍为 TDK P=15 占位） |
| **C2/C3** | 17.0 × 17.0 | 20.5 | med | D16×20 P=7.5（C5178523，库无；EDA 占位 C150382）；D16 + 1.0 套管/公差 |
| **Q1–Q6** | 15.5 × 17.5 | 20.5 | med | TO-220 立式（库 10.86×6.15）+ **HS 15×10×20 U 型带针**（片厚 10 沿板面、间隙 1.0）→ 15.0×17.15 + guard；HS7/HS8 为备件不落板 |
| **U1** | 54.09 × 23.61 | 10.1 | high | 库封装 53.59×23.11 + guard；H1/H2 母座立高 8.5 + 核心板 1.6 = 10.1 |
| **F1** | 26.79 × 10.03 | 22.0 | med | 保险丝座 C206887 库 fullBBox 26.29×9.53 + 0.5；F1 玻璃管 Ø5.2×20 在座内不另占位（F1-SOCKET 并入） |

> 口径提醒：**成品包络 ≠ 库占位**。库占位（EE19 / TDK P15 / C150382 / AIAP-03 等）明显偏小；上表按"做出来之后实际占多大"取值。L2/L3 的成品外径含绕线 build，是本轮次级区从"≈86%"升到 95.1% 的主因（+约 1379 mm² 于 v1.5 口径的裸磁环 39.9² 估算），其次为 Q5/Q6 散热片（+391 mm²）与 0805 guard。

### 2.3 占位分组（按 env 尺寸，共 38 组，前 24 组）

| env w×d（mm） | 面积 mm² | 数量 | 位号 |
| --- | --- | --- | --- |
| 49.00×49.00 | 2401.0 | 1 | L3 |
| 46.50×46.50 | 2162.2 | 1 | L2 |
| 54.09×23.61 | 1277.1 | 1 | U1（含 H1/H2） |
| 35.00×27.00 | 945.0 | 1 | T1 |
| 30.00×30.00 | 900.0 | 1 | L1 |
| 17.00×17.00 | 289.0 | 2 | C2, C3 |
| 15.50×17.50 | 271.2 | 6 | Q1–Q6（含 HS1–HS6） |
| 26.79×10.03 | 268.7 | 1 | F1（含座） |
| 20.73×10.71 | 222.0 | 1 | U5（DIP-14） |
| 27.00×7.50 | 202.5 | 2 | C_DC1, C_DC2 |
| 20.42×7.81 | 159.5 | 1 | PS1 |
| 14.00×11.11 | 155.5 | 1 | C0 |
| 13.40×11.11 | 148.9 | 1 | C1 |
| 18.25×6.75 | 123.2 | 1 | NTC1 |
| 12.31×9.25 | 113.9 | 2 | J1, J2 |
| 11.95×7.83 | 93.6 | 2 | Q7, Q8 |
| 12.58×7.34 | 92.3 | 3 | U9, U10, U11 |
| 9.95×6.55 | 65.2 | 1 | F2 |
| 6.09×10.41 | 63.4 | 1 | RP1 |
| 8.50×6.75 | 57.4 | 2 | K1, K2 |
| 5.75×7.88 | 45.3 | 2 | U4, U8 |
| 5.70×7.70 | 43.9 | 4 | U2, U3, U6, U7 |
| 8.53×4.57 | 39.0 | 4 | R4, R5, R9, Rsh |
| 6.62×5.71 | 37.8 | 1 | L4 |

其余 14 组（≤36 mm²）：J3–J5（10.91×3.29）、C2B/C3B/C3C（5.75×5.75）、TVS1（7.27×4.43）、D7–D9（9.90×2.90）、D1–D4（7.70×3.39）、D5/D6/TVS6（7.68×3.38）、TVS2–TVS5（6.70×3.46）、C8（5.78×2.84）、D10/D11（4.97×2.81）、Q9（3.66×3.71）、D12/D13（5.10×2.46）、**C0805 类 30 件（4.58×2.46 = 11.3）**、**R0805 类 39 件（4.17×2.49 = 10.4）**。

> 注：0805 阻容 69 件合计 743 mm²（C 30 件×11.27 + R 39 件×10.38），是仅次于磁环/核心板的第三大块；EDA 库 0805 焊盘外沿 3.67–4.08 mm 宽 + 2×0.25 guard → 4.17–4.58 mm，属真实库几何不是估大。

### 2.4 9 位占位落定状态（对 ORDER_CHECKLIST §B / docs/19 §0）

| 占位件 | 库占位（旧） | 锁实结果 | 状态 |
| --- | --- | --- | --- |
| F1 | 轴向 FUSE-TH 占位 | 5×20 座 C206887：26.79×10.03、h22.0 | 由 C206887 库几何锁定（已测），座高 22 为估→到料复核 |
| C_DC1/C_DC2 | TDK P=15（C3767651） | KEMET R60 P=22.5：27.0×7.5、h16.0 | 规格书锁定；**库缺该 LCSC**，建封装时按 27.0×7.5 + P22.5/Ø0.8 建 |
| C2/C3 | C150382 | D16×20 P=7.5：17.0×17.0、h20.5 | 规格锁定；库缺 C5178523 → 建封装 17×17、P7.5、Ø1.2 |
| T1 | EE19 6P | EE30 卧式 5+5：35.0×27.0、h18.0 | **低置信，待骨架实测**（约 12 月中下旬到料） |
| L1 | IND-SMD 占位 | 插件磁环 T106：30.0×30.0、h13.5 | 成品外径估算锁定；到货测实际外径后 ± |
| L2 / L3 | IND-TH 占位 | T157：46.5×46.5 / 49.0×49.0 | 同上（绕制后实测成品 OD 回填） |
| F2 / TVS6 / R10/R11 | —（已是真实库件） | 库几何：F2 9.95×6.55；TVS6 7.68×3.38；R0805 4.17×2.49 | 已锁定（库件） |

---

## 3. 坐标基准：板框 / 叠层 / 安装孔 / 隔离带与铣槽

> 以下为 **v1.6 现状（160×110）** 坐标；ECO-008 草案（180×120）仅把 X 方向右侧外扩、Y 向上外扩，隔离带/槽中心仍 X=53.0。原点在左下角，X→右、Y→上，单位 mm。

### 3.1 叠层（4 层 1.6 mm，外层 1 oz）——与 docs/19 §1.1 一致，本文不改

| 层 | 名称 | 用途（v1.6） |
| --- | --- | --- |
| L1 | Top | 功率器件 + 主功率铜皮 + 关键模拟（分压/Kelvin/INA240 输入）；开关节点小岛 |
| L2 | Inner1 | **分区 GND 参考平面**：初级区仅 `PGND`、次级区仅 `GND`；隔离带处掏空 |
| L3 | Inner2 | 电源分配/辅助走线：`VIN_PROT`/`VIN_U9`（初）｜`VBOOST`/`VOUT_F`/`VOUT`/`VOUT_TERM`/`12V_SEC`/`5V_SEC`/`3V3`（次） |
| L4 | Bottom | 辅助电源/控制/通信、次级模拟地岛（单点汇 `C3-2`）；可整层铺本侧 GND |

### 3.2 板框与安装孔

| 项 | v1.6（160×110） | ECO-008 草案（180×120） |
| --- | --- | --- |
| 板框 | X 0…160，Y 0…110 | X 0…180，Y 0…120（四角 R2） |
| 安装孔（4×M3，不接网络） | 孔心 (6,6) (154,6) (6,104) (154,104) | (6,6) (174,6) (6,114) (174,114) |
| 孔距（X×Y） | 148 × 98 | 168 × 108 |
| 禁布（孔边 ≥3.0 无铜） | r=4.6（Ø3.2 孔 + 3.0）全层无铜 | 同 |
| 板边禁布 | 0.5 mm 内不铺铜不走线 | 同 |
| 亚克力底板 BASE1 | 160×110×3，四角 M3 同孔距 | 180×120×3，孔距 168×108 |
| 立柱 ST1–ST4 | M3×10+6（板↔底板 16 mm） | 同（高度按叠层） |

### 3.3 隔离带与铣槽（X 方向，全高贯通）

| 区域 | X 范围 | 规则 |
| --- | --- | --- |
| 隔离带（全层无铜/无过孔/无器件） | **50.0 … 56.0**（6.0 mm） | 仅 T1 / U4 / PS1 三个器件本体/焊盘可骑跨；其余任何铜皮、过孔、丝印金属不得进入（`place_check` 断言：非跨带件 rect 须 `x1 ≤ 50` 或 `x0 ≥ 56`） |
| 铣槽（贯穿 1.6 mm，2.0 mm 宽） | **52.0 … 54.0**，Y 0…110（全高） | 槽边到任何铜 ≥ 2.0 mm（→ 两侧 X 50–52、54–56 亦无铜，合计 6.0 mm 铜-铜）；槽图形画在机械/边框层，工艺备注写明 |
| 跨带件占位（v1.6 坐标） | T1 `[35.5, 70.5, 70.5, 97.5]`；U4 `[49.06, 53.23, 56.94, 58.98]`（旋转 90°，引脚行沿 X）；PS1 `[45.33, 23.47, 65.74, 31.28]` | 带内占用：T1 162.0、PS1 46.9、U4 34.5 = **243.4 mm²** / 带面积 660 mm²（36.9%） |

**U4/PS1 的落位依据（真实焊盘，见 §5）**：
- U4 旋转 90° 使两排焊盘沿 X：封装原点在 (53.0, 56.1)（160×110；`0.51×h` 随板高缩放）。行中心 X = 53 ± 2.705 → 50.295（5–8 脚，初级）/ 55.705（1–4 脚，次级）；焊盘 0.568×1.95 → 行内侧铜边 51.27 / 54.73。
- PS1 封装原点 (54.27, 30.0)（`0.273×h`）：pin1 47.92、pin2 50.46（初级）；pin4 55.54、pin6 60.62（次级）；pin2/pin4 焊盘（1.8 方）内侧铜边 51.36 / 54.64。

---

## 4. 分区占用核算（门禁判定）

### 4.1 口径（写死，与 `place_check.py` docstring 一致）

1. **分区可用面积 A_zone** = 分区矩形 − 板边 0.5 mm 条带 − 该区内安装孔禁布圆（r=4.6，2 个/区，各 66.48 mm²）。
2. **需求** = 各件 env 面积之和；**跨带三件**按包络落在 `X<50`（初级）/ `50≤X≤56`（带内）/ `X>56`（次级）的部分分摊。
3. **占用率** = 需求 / A_zone；**门禁：次级区 ≤ 85.0%**（docs/19 §1.2/§3，"不含走线通道"）。
4. OLED 为架高件（ST5–ST8），不计板面 L0 占用；HS7/HS8 为备件不落板。

### 4.2 功能块需求（对应 docs/19 §3 的 A–H 块）

| 块 | 内容 | 件数 | 包络合计 mm² | 最高 mm |
| --- | --- | --- | --- | --- |
| PRI-A | 输入/防反接（J1,F1,TVS1,Q7,D12,RQ7G,C0,C0B,C8,C_A7） | 10 | 725.7 | 22.0 |
| PRI-B | 全桥逆变+驱动+隔直（Q1–Q4,U2,U3,D7,D8,C4,C5,RG1–4,RGS1–4,RIN1/2,RSD1/2,TVS2–5,C_A2/3,C_DC1/2,R_DC） | 31 | 1908.0 | 20.5 |
| PRI-C | 初级辅助（R9,TVS6,C_A1,U9,C_A6,U10,C_A4） | 7 | 283.4 | 2.6 |
| SEC-D | 整流+预充+LC（D1–D4,NTC1,Q8,Q9,D13,RQ8GS,RQ9G,RQ9PD,L1,C1） | 13 | 1427.4 | 17.5 |
| SEC-E | Boost（L2,Q5,D5,C2,C2B,R4,U6,RG5,RGS5,RBP1,C_DEC_U6） | 11 | 2906.8 | 20.5 |
| SEC-F | Buck+输出链（Q6,D6,L3,C3,C3B,C3C,C3D,U5,D9,C6,RG6,RGS6,RIN3,RSD3,C_DEC_U5,Rsh,F2,R5） | 18 | 3522.6 | 20.5 |
| SEC-G | 采样/U8/核心板/接口（U1,…,K2,D10/D11 等） | 38 | 2073.9 | 13.0 |
| SEC-H | 次级辅助（L4,C7,C_A8,C_A10,C_A11,C_A12,U11,C_A5） | 8 | 197.8 | 4.2 |
| BAND | T1 / U4 / PS1 | 3 | 1149.8（带内 243.4 + 初 433.4 + 次 473.0） | 18.0 |
| **合计** | | **139** | **14195.4** | 22.0 |

> 次级区需求的大头：L3 2401 + L2 2162 + U1 1277 + L1 900 + C2/C3 578 + Q5/Q6 542 + U5 222 + C1 149 + NTC1 123 + J2 114 + Q8 94 + U11 92 + F2 65 + RP1 63 + 其余 0805 阻容（次级 48 件：C 23 + R 25）≈ 519。

### 4.3 五方案核算（`place_check_v16.json`）

| 方案 | 板框 | 次级区可用 mm² | 次级需求 mm² | **次级占用率** | 门禁 | 次级余量 mm² | 装箱（MaxRects） | 备注 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **S0 平面 160×110**（v1.6 现状） | 160×110 | 11148.5 | 10601.4 | **95.09%** | **FAIL** | −1125.2 | 139/139，覆盖 89.83%，0 违规 | 通道仅剩 ≈4.5%（≈500 mm²） |
| **S1 叠装 160×110**（方案 C） | 160×110 | 11148.5 | 9453.5 | **84.80%** | PASS（边缘） | **+22.7** | 123/123（U1 拆成 2 条母座条带），0 违规 | 板下 L1：17 件 0805 共 182.7 mm² / 净空 645.2 mm² |
| **S2 扩板 175×115**（A1） | 175×115 | 13376.0 | 10601.4 | **79.26%** | PASS | +768.2 | 139/139，0 违规 | ECO-008 备选 |
| **S3 扩板 180×120**（A2，**推荐**） | 180×120 | 14563.5 | 10601.4 | **72.79%** | PASS | **+1777.6** | 139/139，0 违规 | ECO-008 草案主推；`placement_v16.json` 按此出图 |
| **S4 立式磁环 160×110**（方案 B） | 160×110 | 11148.5 | 7878.4 | 70.67% | PASS | +1597.8 | 139/139，0 违规 | L2/L3 立式：L2 46.5×18.5、L3 49×20；**顶高 46.5–49 mm** |

**初级区**：3350.6 / 5262.5 = **63.67%**（160×110）；175×115 → 60.81%；180×120 → 58.19%。初级区始终宽裕，瓶颈全在次级区。
**带内**：243.4 / 660 = 36.9%（160×110）；180×120 时 243.4 / 720 = 33.8%。

**S1 方案 C 的构成**（不改 BOM、不改电路，纯布局）：
- U1 由 H1/H2 两排母座（各 51.3×3.04 包络，合计 311.9 mm²）架高 8.5 mm → 核心板 54.09×23.61 的板面只计母座条带；
- 核心板下净空（两排母座之间）≈ **50.8 × 12.7 = 645.2 mm²**；把 17 颗 0805 级器件放其下：`R1,R2,R3,R6,R7,R8,RS1–RS4,C31,C32,C33,C34,C_D1,C_D2,C_D3`（合计 **182.7 mm²**，最高 1.6 mm）；
- 需求从 10601.4 → 9453.5（−1147.9 = −1277.1 + 311.9 − 182.7），占用率 84.80%，**余量仅 22.7 mm²（0.2 个百分点）**——任何实测偏差（F1 座更高/更大、L2/L3 成品外径 +1 mm、HS 包络差异）都会把它顶过 85%。所以定位是"**不改 BOM 的应急路径，不稳健**"。

**S4 说明**：立式把 L2 从 2162→860（−1302）、L3 从 2401→980（−1421），确实过门禁；但顶高由 22 mm（F1）升到 46.5–49 mm，整机高度/外壳/尼龙柱/磁环固定（扎带/胶、重心）全变，ENCL1 需重做，不推荐。

**门禁判定的稳健性**（对模型做敏感性）：
- 去掉 6 个散热片扩展（Q1–Q6 回退到 TO-220 库包络 11.36×6.65）：次级 −108.4（Q5/Q6）→ 94.0%，仍 FAIL；
- 去掉全部 0.25 guard：次级约 −150 → 93.7%，仍 FAIL；
- 磁环按裸外径 39.9²（不现实）：L2+L3 = 3184 → 次级 −1379 → 82.8%（勉强过）；按实际绕线成品外径即回到 95%。→ **结论不依赖 guard/散热片的取值，取决于"绕线后磁环外径"这个物理事实**。

---

## 5. 跨带三件几何实测与 6 mm 规则偏差（D-01 / D-02）

docs/19 §2.1 的强规则：初/次级铜-铜 ≥ **6.0 mm**（全层，含焊盘/过孔），仅 T1/U4/PS1 本体处允许器件骑跨。用库焊盘坐标实测后：

| 器件 | 封装（库件） | 实测/规格 | 铜-铜净距 | 6.0 mm 规则 | 结论 |
| --- | --- | --- | --- | --- | --- |
| **T1** | EE30 卧式 5+5（自绕，待实测） | 两排引脚行距 25.0（ORDER_CHECKLIST §B）；本体约 30×15.2 | 可达 ≥6 mm（焊盘到对侧行 ≥20 mm） | ✅（待骨架验证） | 中心开槽从本体下穿过；原边 1/3 脚朝左、副边 4/6 脚朝右 |
| **U4** | ADUM1200ARZ-RL7（SOIC-8**N**，体宽 4.0） | 焊盘行 y=±2.705、焊盘长 1.95 → 内缘 ±1.73 | **3.46 mm** | ❌ **差 2.54 mm** | **D-01 偏差**：SOIC-8N 体宽 4.0 mm < 6.0 mm 隔离带，物理上不可能骑跨 6 mm 带；焊盘行内缘还各侵入带内（49.32–51.27 / 54.73–56.68） |
| **PS1** | B2412S-2WR3（SIP，体长 19.65） | pin1 −6.35、pin2 −3.81、pin4 +1.27、pin6 +6.35，焊盘 1.8 → pin2/pin4 内缘 −2.91 / +0.37 | **3.28 mm** | ❌ **差 2.72 mm** | **D-02 偏差**：pin2↔pin4 中心距仅 5.08 mm；SIP 单排结构无法跨 6 mm 带 |

### 5.1 这是什么性质的问题

- 6 mm 是 **本项目设计约束**（docs/10 §5 / docs/14，对应 24 V 输入档的强化隔离余量），**不是安规认证结论**（docs/19 §2.1 已注明）。
- 隔离能力实际由器件自身额定保证：ADuM1200（2.5 kVrms，1 min）、B2412S-2WR3（1.5 kVDC）。PCB 只需保证：器件本体下方无额外铜、两侧焊盘不引入其他网络、无其他网络穿越带。
- 但"6.0 mm 铜-铜"作为**统一 DRC/keepout 规则**在这两处必然报错：不是布局能绕开的，是封装几何决定。**必须在 PCB 复评时明确豁免或换料，不能悄悄放行。**

### 5.2 带内占用（v1.6 坐标）

| 器件 | 带内占用 mm² | 说明 |
| --- | --- | --- |
| T1 | 162.0（6×27） | 本体跨带 + 槽从体下过 |
| PS1 | 46.9（6×7.81） | 本体跨带；焊盘 pin2/pin4 亦在带内 |
| U4 | 34.5（6×5.75） | 本体 5.25 宽完全在带内（旋转 90°）；焊盘跨带两侧 |
| 合计 | 243.4 / 660（36.9%） | 带内除这三件外**无任何铜/过孔**（`place_check` 断言） |

### 5.3 处置建议（供 PCB 复评签字；本轮不擅改）

| 偏差 | 方案 ①（推荐，不改料） | 方案 ②（改料，走 ECO-008+） |
| --- | --- | --- |
| D-01 U4 | **接受**：带 keepout 规则加"U4 本体豁免"（仅允许 U4 焊盘），以 ADuM1200 2.5 kVrms 定额 + EVT 耐压抽测（原副边 1 kV/1 min 已于 T1 项；U4 支路可做 500 V/1 min 抽测）作证；U4 下方 L1–L4 不铺铜、不走线、不打孔（与 docs/19 §2.2 一致）；带内不切槽（间隙仅 3.46 mm，切 1 mm 槽会削到焊盘） | 改**宽体 SOIC-8W**（体宽 7.5 mm 级，铜距 ≈6–7 mm）的隔离器；需重新选型/确认引脚兼容与封装库，走 ECO-008 改 BOM 并重跑全量回归 |
| D-02 PS1 | **接受**：PS1 本体豁免；带内**可开 1.0 mm 槽**（pin2 右缘 −2.91 到 pin4 左缘 +0.37 有 3.28 mm 空间，槽让爬电距离 ≥5.3 mm），槽不碰焊盘；同样标 EVT 1.5 kV 抽测 | 改长体长/宽引脚距的隔离模块（如 DIP-14 级、行距 ≥9 mm）→ 需改封装/占位（PS1 包络将由 20.42×7.81 变大约 2×），走 ECO-008 |

> 评审签字时请在 `docs/19` §12 B 项"隔离与安全"处把这两条写成**已签字偏差**（或采纳方案 ②）。

---

## 6. 限高与机械核对（H-01 等）

| 项 | 核对结果 | 结论/动作 |
| --- | --- | --- |
| 板面最高件 | **F1 = 22.0 mm**（座+盖，估）；C2/C3 与 Q1–Q6 = 20.5；L3 18.5；T1 18.0；L2、NTC1 17.5；C_DC 16.0；L1、C1 13.5；C0、J1/J2 13.0；PS1 10.2；U1 10.1；RP1 10.0 | 板面以上的装配净空 ≥ **23 mm**；配 ST1–ST4（16 mm）后总成高度 ≈ **38 mm** → ENCL1 内高 ≥ **40 mm**（选配外壳按实测开孔） |
| 核心板顶面 | 8.5（母座）+ 1.6（板）+ 顶面最高件（USB 座 ≈3.2）≈ **13.3 mm** | — |
| **H-01 OLED 干涉** | OLED 架高 = ST5–ST8（M3×5+6）= **11 mm** < 13.3 mm → **干涉 ≈2.3 mm** | 改 **ST5–ST8 ≥ M3×10+6（16 mm）**（BOM v1.6 行 67–68：ST5–8 现为 C3010635 M3×5+6，改同系列 M3×10+6 **C3010640**），或把 OLED 移出核心板投影（投影 27×27，可在核心板旁另找位置——180×120 下不紧张）；若改料号属结构件 §B（未下单），文末挂 ECO-008 一并处理 |
| OLED 顶面 | 16（新立柱）+ 1.6 + 2 ≈ 19.6 mm（原 11 mm 方案为 15 mm） | 仍低于 F1 的 22 mm，不抬高总成限高 |
| 核心板下方净空 | 8.5 mm（母座立高）− 板公差 → 可用 ≤7 mm 器件 | 方案 C 的 17 颗 0805（≤1.6 mm）可用；C0B/C8/RP1 等更高件不可 |
| 散热片装配间隙 | HS 15×10×20 与相邻包络各留 0.5 mm（已计入 env 的 guard）；HS 与磁环/电解 ≥3 mm 装配间隙（docs/19 §7）属布局阶段约束 | 180×120 下空间足够，无冲突 |
| 磁环与散热片/电解 | L2/L3 成品 Ø45–48 与 C2/C3（Ø17）同区，180×120 装箱 0 重叠可放 | 布局阶段仍需 ≥3 mm 装配间隙（装箱是紧贴的，真实布局须留） |

---

## 7. 建议路径与 ECO-008 草案摘要

### 7.1 建议

1. **立 ECO-008（草案）**：板框 **160×110 → 180×120**（A2），隔离带 X=50–56 与 2 mm 铣槽位置不变，安装孔 (6,6)(174,6)(6,114)(174,114)，BASE1 → 180×120×3，ENCL1 适配 180×120；**139 件电子料 BOM/网表/原理图/环路参数 0 改动**。次级区 72.79%、初级区 58.19%、带内 33.8%，装箱 139/139 件 0 违规。
2. **同时采纳 §5.3 方案 ①**（D-01/D-02 签字偏差）+ **H-01**（ST5–8 改 16 mm）。
3. ECO-008 生效并复评前：**160×110 不进入 EDA PCB 布局**（否则布局必然返工）；PCB 打板维持 **NO（R-07）**。
4. 若甲方不同意扩板：退路是 **S1 方案 C（84.80%，边缘）**——先把 17 颗 0805 放核心板下按 EDA 实际布线走一遍，若通道不够再回头走 ECO-008；**S4 立式不推荐**。

### 7.2 ECO-008 草案改动清单（详见 `docs/ECO/ECO-008-草案.md`）

| 文件/项 | 改动 |
| --- | --- |
| `hardware/bom/BOM_v1.6.csv` → v1.7 | 仅 5 行：`PCB1–PCB5`（160×110 → 180×120）、`BASE1`（→180×120×3）、`ENCL1`（适配 180×120）、`ST5–ST8`（M3×5+6 → M3×10+6，C3010635 → C3010640）——全部属 §B 待下单结构件；5 行电子料 LCSC/参数/数量不变 |
| `hardware/bom/ORDER_CHECKLIST_v1.6.md` | §B 的 BASE1/PCB/立柱规格、面积账、预算回填 |
| `hardware/eda/main_power/*` | **不改**（原理图无板框；网表 74 网/139 件/361 连接不变） |
| `docs/19` | 板框/安装孔/面积账（新增"1:1 复核结论"引用本文） |
| 新增 | `docs/21`（本文）、`hardware/pcb/*`、`tools/pcb/*`、`tools/test/test_pcb_place.py` |
| 回归 | `bash tools/test/run_all.sh`（含 PCB 14 项）；Round 5 复评（3 评审）后生效 |

---

## 8. `placement_v16.json` 说明（1:1 摆位文件）

- **板框 180×120**（方案 S3）；`items` 136 件（EDA 139 − 跨带 3）+ `fixed_straddle` 3 件（T1/U4/PS1），每件 `{des, zone, block, rot, rect[x0,y0,x1,y1], env[w,d]}`；`l1: []`（A2 无叠装）。
- 生成方式：每个分区（PRI `[0.5,50]×[0.5,119.5]`、SEC `[56,179.5]×[0.5,119.5]`）内 **MaxRects**（best-short-side-fit，允许 90° 旋转），先放 blockers（安装孔 9.2×9.2 方框 + 跨带件侵入区），再按面积降序放件。
- 校验（`validate_placement` 独立于 packer）：无越界（≥0.5 板边）、无重叠（tol 1e-4 mm）、非跨带件不侵入 X∈[50,56]、四孔 r=4.6 禁布区无件、跨带件仅在自身 rect 内。
- **定位声明**：这是**纯几何容量摆位**（证明 180×120 放得下），**不是最终电气布局**。EDA 布局阶段仍必须满足 docs/19 §3–§8 的全部就近/回路/Kelvin/接地规则：`RGx` 贴栅极 ≤5 mm、`C4/C5/C6` 与 `D7/D8/D9` 贴 VB/VS ≤5 mm、`Rsh`→`U7` Kelvin ≤10 mm 等长差 ≤1 mm、`R10/R11` 贴 `U8-6` ≤5 mm、`C_BKIN` 贴 `U8-1/7` ≤5 mm、分压簇贴 U1 ADC 脚 ≤8 mm、`C_DC` 贴 `T1-1` ≤10 mm、`F2` 远离热源 ≥8 mm、模拟地岛单点汇 `C3-2`、开关节点岛 ≤6×6 mm 等。

---

## 9. 遗留项 / 待签核

| # | 项 | 责任/触发 | 状态 |
| --- | --- | --- | --- |
| 1 | ECO-008 草案（180×120 + ST5–8 立柱 + D-01/D-02 偏差签字）评审 | 负责人/甲方签核 → Round 5 | **待签核**（本轮只出草案） |
| 2 | T1 EE30 骨架实测（针距/行距/体宽/高）→ 回填 `footprint_lock` 的 T1（现 low 置信 35×27×18） | 到料后 | 待实测 |
| 3 | L1/L2/L3 绕制后成品外径实测 → 回填 env（现 30/46.5/49） | 绕制后 | 待实测 |
| 4 | F1 座（C206887）实测高度（现估 22.0）、J1/J2 高（估 13.0） | 到料后 | 待实测 |
| 5 | `docs/19` §12 勾选与偏差记录（D-01/D-02/H-01） | PCB 复评 | 待复评 |
| 6 | EDA PCB：`tools/eda/main_power/pcb_*.js`（建板框/封装/网表导入/布局/走线/铺铜） | ECO-008 生效后 | **探针已跑通（§11：副本 139 件/74 网/4 层/180×120 板框/粗摆/机械要素/单网络走线·过孔·覆铜能力）**；正式精布局/整板布线/铺铜/DRC 清零/Gerber 仍待 ECO-008 签核；过孔经覆铜连地 DRC 未认可待另验（踩坑 15） |
| 7 | 打样/焊接/EVT（含 Rsh 四线、隔离耐压） | 甲方下单后 | 阻塞（R-07） |

---

## 10. 复现与回归

```bash
PY="D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
"$PY" tools/pcb/probe_footprints.py          # 仅重新抓库几何时需要打开的 EDA 会话
"$PY" tools/pcb/build_lock.py                # 重建 footprint_lock_v16.json（确定性）
"$PY" tools/pcb/place_check.py --write-placement   # 重算 5 方案 + 写 placement_v16.json
bash tools/test/run_all.sh                   # 全量回归（含 test_pcb_place.py 14 项）
```

> 本文只读引用 `hardware/pcb/*`、`hardware/bom/BOM_v1.6.csv`、`docs/19`；不修改 v1.6 网表/BOM/参数。板框/结构件变更见 `docs/ECO/ECO-008-草案.md`（草案，未生效）。

---

## 11. EDA 建板探针（2026-12-19 05:50 建板/粗摆跑通；07:50 补机械要素；08:30 补走线/过孔/覆铜能力；09:15 补跨层换线整网络布通；11:55 补官方极速自动布线器能力；12:40 补极速引擎网络类线宽+内电层平面能力；13:35 补极速引擎层方向偏好 dir/bias 取向量化；仅可行性，不产 Gerber）

> 产物：`hardware/eda/main_power_pcb/`（`MainPower_PCB_probe/` 工程副本 + 11 份 step report（含 `02b_mech_report.json`、`02c_copper_report.json`、`02d_via_route_report.json`、`02e_auto_route_report.json`、`02f_plane_class_report.json`、`02g_dir_pref_{baseline_hvh,nodir,hvh_bias15}_report.json`）+ `probe_summary.json` + `auto_route_summary.json` + `plane_class_summary.json` + `dir_pref_summary.json` + README）；脚本：`tools/eda/main_power/pcb_probe.py` + `pcb_10_link_import.js` / `pcb_20_place.tmpl.js` / `pcb_25_mech.tmpl.js` / `pcb_26_copper.tmpl.js` / `pcb_27_via_route.tmpl.js` / `pcb_30_check.js`，Step 2.8：`pcb_auto_probe.py` + `pcb_28_autoroute.tmpl.js`，Step 2.9：`pcb_plane_probe.py` + `pcb_29_plane_class.tmpl.js`，Step 2.10：`pcb_dir_probe.py` + `pcb_210_dir_pref.tmpl.js`；测试：`tools/test/test_pcb_probe.py` **29 项** + `test_pcb_autoroute.py` **8 项** + `test_pcb_plane_class.py` **10 项** + `test_pcb_dir_pref.py` **13 项**（入 `run_all.sh`）。**只动副本，已签核 `hardware/eda/main_power/MainPower_24V_Isolated/` 未改（其 `pcb/PCB1.epcb2` 仍为 312 B 空占位）。**

| 项 | 实测结果 |
| --- | --- |
| 链接 + 网表导入 | `dmt_Board.createBoard(schUuid, pcbUuid)` → 板 `Board_main_power`；`pcb_Document.importChanges(schUuid, true)` → **`importOk:true`，0 → 139 器件 / 74 网**（与 `verify_main.json` 一致），导入焊盘 389（含 28 NC 脚） |
| 叠层 | `pcb_Layer.setTheNumberOfCopperLayers(4)` → `1:Top Layer / 2:Bottom Layer / 15:Inner1 / 16:Inner2`；`getStackup()` 总厚 62.99 mil = **1.60 mm** |
| 板框 | `BOARD_OUTLINE=11` 用 `pcb_PrimitivePolyline.create('', 11, poly, 10, true)` → 1 条闭合折线，包围盒 **7086.61×4724.41 mil = 180.00×120.00 mm**（对齐 ECO-008 草案 A2） |
| 粗摆 | 139/139 件按 `placement_v16.json` 占位框中心落位：`X=cx·K, Y=(H−cy)·K`（K=39.37007874 mil/mm，y 翻转）；实测最大误差 **5.0e-5 mil**，旋转 56 件非 0 全一致，全在板框内（x 4.35–174.03 mm，y 1.76–117.80 mm）；`missing=[]`、`extra=[]` |
| **机械要素（Step 2.5，新增）** | **安装孔** 4×M3 非金属化：`pcb_PrimitivePad.create(12,'',x,y,0,['ELLIPSE',Ø3.2mm],'',['ROUND',Ø3.2mm],…,metallization=false)` → MULTI(12) 独立焊盘 4 个，孔心 (6,6)(174,6)(6,114)(174,114)、Ø3.2 mm（125.984 mil）、空网络；**孔禁布** 4 个 MULTI 圆形区域 r=4.6 mm（Ø3.2+3.0 无铜），规则 `[2,5,6,7,8]`；**隔离带禁布** MULTI 矩形 50…56 mm × 全高 120 mm（同规则，名称 `ISO_BAND_KEEPOUT`）；**铣槽引导线** 机械层(14) 闭合折线 52…54 mm × 全高 120 mm、线宽 10 mil。回读：焊盘 393=389+4、层 12 焊盘 133=129 THT+4 孔、区域 5、层 14 折线 1，全部一致 |
| PCB 级 DRC | `pcb_Drc.check(true,false,false)` → `false`（预期：未布线/未铺铜；2 组违规：Clearance Error + Connection Error）；`check(true,false,true)`（≈0.7 s）明细：`Device to Prohibited Region ×3 = U4/T1/PS1`（隔离带禁布含 NO_COMPONENTS，只标记 3 个骑跨件 → **正是 ECO-008 E8-04 需“仅这 3 件例外”的直接证据**，探针未加例外）、`Board Outline to SMD Pad ×2`（U10_2/Q8_2）、连接错误覆盖 74 网全部未布线；孔禁布圆未误报任何器件 |
| **铜层能力（Step 2.6，新增）** | **走线**：候选 10 个 2 脚顶层网络（`SD_B/SD_A/HO_B/LO_B/LO_A/HO_A/LED10_A/LED11_A/DRV_BOOST/I_SENSE`）直连段全部被相邻焊盘挡 → 自动狗腿搜索（中点在 a-b 垂直平分线上偏移 ±10..2000 mil，14 mil 净空）第 7 个候选 **LED10_A** 在 **-870 mil** 找到无违规 2 段路径：`(2718.7,2321.5)→(3973.93,1515.52)→(5138.9,2447.2)` mil，顶层(1) 宽 12 mil，2 段回读一致；**过孔**：`pcb_PrimitiveVia.create('GND', 5826.77, 1102.36, 12, 24)` 通孔 VIA=0，落点 (148,92) mm（全板 2mm 网格取最大焊盘净空 1277.9 mil，避开隔离带/孔禁布）；**覆铜**：底层(2) GND 实心覆铜边框 `PROBE_GND_POUR` 55×43 mm（123..166 × 63..118 mm）→ `rebuildAllCopperRegions()` 366 ms 返回 1 poured / 1 fill，矩形回读 `["R",4842.52,2244.09,1692.91,2165.35,0,0]`；**DRC 前后**：Connection Error 网络 74→73、叶 361→360（**LED10_A 消除**）；Clearance Error 叶 5→5（走线/过孔/覆铜**未新增净空违规**）；GND 66→67（+1 = 独立过孔，见踩坑 15） |
| **跨层能力（Step 2.7，新增）** | **混层 2 脚网络 NRST**（Top SMD 焊盘 `(6696.1,3934.5)` ↔ THT 焊盘 `(4932.1,4540)` mil）：顶层(1) **1 段** `(6696.1,3934.5)→(6760,3860)`（宽 12 mil）→ **NRST 通孔** `pcb_PrimitiveVia.create('NRST', 6760, 3860, 12, 24)`（VIA=0，落点距全部焊盘 ≥40 mil，避隔离带/孔禁布/板边）→ 底层(2) **3 段** `(6760,3860)→(6550,3990)→(4990,4500)→(4932.1,4540)`；路径由**离线 A*** 给出（10 mil 栅格 / 18 mil 净空；顶层障碍=全部异网焊盘，底层障碍=仅层 12 THT 焊盘；string-pulling 后 4 段）。**DRC 前后**：Connection Error **73→72 网、360→358 叶，NRST 从子项消失**（整网络布通）；Clearance Error **5→5 不新增**；保存后复检一致。回读：全板铜走线 6 段（LED10_A 2 + NRST 4）、过孔 2 个（GND + NRST）、覆铜 1 块 → **DRC 认可过孔跨层连通（顶层→过孔→底层）** |
| **官方极速自动布线器（Step 2.8，新增）** | 在 Step 2.7 之后的探针副本上（另复制为 `MainPower_PCB_auto`，**不改** `MainPower_PCB_probe/`；布线后副本不回仓库）用官方作业模型 `pcb_Document.startAutoRouting({optimization:2(ULTRA_FAST), existingPrimitiveMode:'keep', engineConfig:{grid:{pitch:5}, skipNets:[BST_B,BST_A,LO_A,LO_B,SW_B,SEC_B,VOUT_F,5V_SEC]}})`：**10.7 s `completed`**（progress 100，`partial:false`），日志 54 行（`grid 1423×951 pitch 5.0 routing layers 1,2,15,16 nets 74` → `极速引擎布线完成` → `已写回：过孔 186、导线 1231、新建铺铜 0、重建铺铜 1`）；回读铜图元 **lines 6→1261（+1255）、vias 2→188（+186，全部 Ø12/24）、pours 1（既有 GND 覆铜保留重建）**，层分布 `L1 814 / L2 160 / L15 145 / L16 142`、线宽 `10 mil×1255 + 既有 12 mil×6`、64 个网络有铜（最大 GND 283 段/32 过孔）；**DRC：Connection Error 72 网/358 叶 → 16 网/56 叶；Clearance Error 5→5 不新增**（仍仅 `Device to Prohibited Region×3` + `Board Outline to SMD Pad×2`，引擎自报 `violations 0`）；残余 16 网 = 8 个 skipNets（SW_B 8 / VOUT_F 7 / 5V_SEC 10 / BST_A 3 / BST_B 3 / SEC_B 3 / LO_A 2 / LO_B 2 叶）+ 8 个 sealed/半通网（PGND 4、GND 2、3V3 2、5V_PRI 2、PWM_A 2、PWM_B 2、PWM_A_MCU 2、PWM_B_MCU 2 叶） |
| **极速引擎规则化：网络类线宽 + 内电层平面（Step 2.9，新增）** | 在 Step 2.7 之后另复制为 `MainPower_PCB_plane`（**不改** `MainPower_PCB_probe/`；布线后副本不回仓库）：叠层**不改**（15/16 仍 SIGNAL 类型），由 `engineConfig` 声明 `layers:[{1,signal,H},{2,signal,V},{15,plane,net:'GND'},{16,signal,H}]` + `classes:[PWR_WIDE（VIN/VIN_F/SW_A/SEC_A/SEC_B/VOUT/VOUT_F/VOUT_TERM/12V_PRI/12V_RAW/5V_PRI/5V_SEC：width 30 / widths [30,20,12] / neck 12 / priority 30 / layers [1,2]）, SIG_DEFAULT（'*'：width 12 / neck 8 / priority 10 / layers [1,2]）]` + `grid.pitch=5` + `skipNets` 8 难网：**10.1 s `completed`**（progress 100，`partial:false`），日志 74 行（`grid 1423×951 pitch 5.0 routing layers 1,2,16 nets 74 pairs 0 width tiers 8/10/12/20/30`、`plane net GND IC pins, fails:`、`plane net GND fan-out, fails:`、`pathfinder converged at pass 4 reroutes 12`、`segs 1725 vias 381 len 275126 violations 0 open 3V3(2) 5V_PRI(2) PGND(3) PWM_A(2) PWM_A_MCU(2) PWM_B(2) PWM_B_MCU(2) planeOpen .4 sealed …` → `已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2` → `极速引擎布线完成`）；回读 **lines 6→1475（+1469）、vias 2→383（+381，全 Ø12/24）、pours 1→2**（既有底层 `PROBE_GND_POUR` 保留 + 引擎自动新建 **L15 整层实心 GND 平面铺铜 `AUTO_GND_L15`**，`method: solid`）；层分布 **仅 `L1 996 / L2 479`**（L15 平面层 0 走线、L16 未用；`routing layers 1,2,16` 已剔除平面层 15，classes `layers:[1,2]` 限外两层）；线宽 `8×35 / 12×1254 / 20×21 / 30×165`（无 10 mil；**classes 分档生效**：30 mil 落在 9 个功率网 `SW_A 45 / 12V_PRI 41 / VOUT 36 / VOUT_TERM / SEC_A / VIN / VIN_F / 12V_RAW / 5V_PRI`，20 mil×21、8 mil neck×35、GND 走线 12 mil×91、3V3 12×86+8×6）；**DRC：Connection Error 72 网/358 叶 → 16 网/56 叶**（残余 16 网与 Step 2.8 同集：8 skipNets + PGND 4/GND 2/3V3 2/5V_PRI 2/PWM_A 2/PWM_B 2/PWM_A_MCU 2/PWM_B_MCU 2；**L15 GND 平面铺铜未使 DRC 把 GND 叶子归零，仍报 2 叶**），**Clearance Error 5→5 不新增**（仍仅 `Device to Prohibited Region×3` + `Board Outline to SMD Pad×2`）；`status PASS` |
| **极速引擎层方向偏好 `layers[].dir` / `bias` 量化（Step 2.10，新增）** | 3 组独立副本（`MainPower_PCB_dir_<name>`，跑完即删、不回仓库），固定 Step 2.9 其余配置（pitch 5 / plane L15 GND / PWR_WIDE+SIG_DEFAULT / skipNets 8 难网），**只改 `layers[].dir` / `bias`**；回读新增 **`orient`**（每条走线按 \|dx\|、\|dy\| 判 H 水平 / V 垂直 / D 斜线，统计段数与长度 mil）：① `baseline_hvh`（H/V/H，bias 默认 0.45 = Step 2.9 配置）：**10.2 s `completed`**，lines 6→1475 / vias 2→383 / pours 2、layerHist `{L1:996,L2:479}`、widthHist `{8:35,12:1254,20:21,30:165}` **与 Step 2.9 逐项一致**；取向 L1 H 304 段/76036 mil=**52.8%**、V 121/5172=3.6%、D 571/62695=43.6%；L2 H 52/3386=2.5%、V 180/86299=**63.4%**、D 247/46449=34.1%；② `nodir`（三层 signal 均不带 dir）：7.9 s `completed`，lines→1555 / vias→372 / pours 2、layerHist `{L1:1031,L2:524}`、widthHist `{8:32,12:1343,20:13,30:167}`；取向 L1 H 21.8% / V 29.2% / D 49.0%、L2 H 32.9% / V 29.9% / D 37.2%（**近各向同性**）→ `dir` 确实生效；③ `hvh_bias15`（H/V/H + `bias:1.5`）：7.6–8.2 s `completed`，lines→1200 / vias→341 / pours 2、layerHist `{L1:827,L2:373}`、widthHist `{8:22,12:1005,20:20,30:153}`；取向 L1 H 341/131672=**89.2%**、V 66/2543=1.7%、D 420/13436=9.1%；L2 H 12/351=0.2%、V 225/151614=**95.4%**、D 136/7013=4.4%（**斜线 D 仍保留 → bias 是软偏好非硬约束**）。**代价/收益**：强偏好过孔 383→341（−42）但总铜长 280038→306628 mil（+9.5%）；nodir 过孔 372 / 总长 280380 mil。**三组 DRC 完全一致**：Connection 72 网/358 叶→16 网/56 叶（残余 16 网同 Step 2.8/2.9）、Clearance 5→5 不新增、铺铜均 `PROBE_GND_POUR` + `AUTO_GND_L15`；`status PASS`（`dir_pref_summary.json` + `02g_dir_pref_*_report.json`） |
| 未做 | 精布局（原点偏移/Kelvin/热回路/栅极就近）、隔离带 3 件例外规则（区域拆/器件白名单）、整板布线收口（Step 2.9 极速引擎在粗摆基线上把未布网 72→16 网/56 叶且不新增净空违规，但残余 16 网/3 件禁止区域例外/板框–焊盘 2 脚未解；Step 2.10 已量化 `layers[].dir`/`bias`，并证调细 grid pitch（4/3）反而 open 网更多、不收敛 → 残余 16 网只能靠精布局/人工或分批迭代）；PGND 平面未做，仅 GND 单平面；平面铺铜的 DRC 连通叶子未获认可；PCB DRC 清零、DFM、Gerber —— 严格等 ECO-008 签核 + Round 5 之后（走线/过孔/覆铜 API 已由 Step 2.6 验证、跨层换线整网络布通已由 Step 2.7 验证、官方极速自动布线器作业模型已由 Step 2.8 验证、网络类线宽 + `use='plane'` 整层平面铺铜已由 Step 2.9 验证、层方向偏好 dir/bias 取向量化已由 Step 2.10 验证） |

**CLI 4.1.128 PCB API 踩坑（可复用的关键结论）**
1. **`importChanges(force=true)` 前必须让原理图与 PCB 同属一个 Board**：模板自带游离 `Board1/PCB1`、`createSchematic()` 建的原理图不在 Board 下 → 不建 Board 时 `importChanges` 恒 `false`；`createBoard(schUuid, pcbUuid)` 后一次成功（**不需要**手工 `pcb_PrimitiveComponent.create`）。
2. `pcb_Net.setNetlist('Protel2'/'JLCEDA', …)` 无头下返回 `true` 但**不落地**（器件/网络不变），不可用作同步；`sch_Netlist.getNetlist('JLCEDA')` 需先激活原理图页（413 KB / 139 件）。
3. 板框层 11 **只能** `pcb_PrimitivePolyline.create`（`pcb_PrimitiveLine.create` 不支持板框层）；路径用 `pcb_MathPolygon.createPolygon([x0,y0,'L',…])`。
4. `getAllLayers().filter(type==='SIGNAL')` 会列全部 34 个候选铜层，生效层数看 `getStackup()` / 前 4 个（1/2/15/16）。
5. 器件摆放 `pcb_PrimitiveComponent.modify(primitiveId, {x,y,rotation,layer})`（mil）；EDA 坐标 `Y=(H−cy)*K` 换算见 `pcb_20_place.tmpl.js`。
6. 环境：无头会话 close 后 lceda-pro 进程仍持副本句柄 → 重跑前 `lceda-pro stop` 再清目录；刚 `open`（冷启动）时 `getAllSchematicsInfo/getAllPcbsInfo` 需轮询 ~10 s。
7. **机械要素 API（Step 2.5 实测）**：安装孔用 `pcb_PrimitivePad.create(layer=12, padNumber='', x, y, 0, ['ELLIPSE', d, d], '', ['ROUND', d], 0,0,0, false, 0)`——`layer` 取 `TPCB_LayersOfPad` 只能是 1/2/12；`padNumber=''` 是不接器件的独立孔（回读按 `layer==12 && number==''` 与 129 个 THT 器件多层焊盘区分，后者 `number` 非空）。
8. 禁止区域用 `pcb_PrimitiveRegion.create(12, poly, [2,5,6,7,8], name, lineWidth, false)`；规则枚举 `NO_COMPONENTS=2 / NO_WIRES=5 / NO_FILLS=6 / NO_POURS=7 / NO_INNER_ELECTRICAL_LAYERS=8`。圆形/矩形路径分别为 `['CIRCLE', cx, cy, r]`、`['R', x, y, width, height, 0, 0]`（`(x,y)` 为 Y-up 下左上角）。保存重开后 `get()` 回读：区域 `ruleType` 顺序变为 `[2,6,5,7,8]`（按集合比较）、`getState_RegionName()` 丢失、`lineWidth` 变 0.2（仅轮廓线宽，不影响禁布几何）→ 断言只看几何 `src` 与规则集合。
9. 机械层引导线 `pcb_PrimitivePolyline.create('', 14, poly, 10, false)`（`MECHANICAL=14`）；`pcb_PrimitivePolyline.get(ids)` 能同时读回层 11 板框与层 14 槽线，按 `getState_Layer()` 过滤。
10. **坐标统一**：设计坐标原点左下、y 向上（mm）→ EDA `X=x·K, Y=(H−y)·K`（与摆放同一翻转）；本次孔/带/槽对 Y 对称，故翻转前后几何等价，`02b_mech_report.json` 仍按统一公式记录。
11. **走线**：`pcb_PrimitiveLine.create(net, layer, sx, sy, ex, ey, width, lock)`；焊盘坐标取 `pcb_PrimitivePad.get()` 的 `getState_X/Y` 为**绝对坐标**（mil）。2 脚顶层网络只有 10 个，直连段全部被相邻异网焊盘挡（离线/在线走廊净空全为负）→ 探针用 2 段狗腿（中点在 a-b 垂直平分线上 ±10..2000 mil 扫描，步长 10）找到首条净空达标路径（LED10_A，-870 mil）。
12. **焊盘净空模型坑**：RECT 焊盘外接圆必须用**半对角线** `hypot(w,h)/2`；先用 `max(w,h)/2` 时 LED10_A 仍被判与 `RL10_1`(3V3) 贴边 0.5 mil（角部伸出）。改半对角线后同网络同偏移（改 -870）Clearance Error 保持 5 叶不增。
13. **过孔**：`pcb_PrimitiveVia.create(net, x, y, holeDiameter, diameter)`（`viaType` 省略=0 通孔；`diameter > holeDiameter`）；写盘重开后 `getState_*` 回读一致。
14. **覆铜**：`pcb_PrimitivePour.create(net, layer, poly, 'solid', preserveSilos, name, priority, lineWidth, lock)`（`layer` 只能 1/2/内层；`net` 不能为空串）→ **必须再调 `rebuildAllCopperRegions()`** 才生成填充（返回 poured 数组，本次 1 个/366 ms）；`getAllPrimitiveId()+get()` 回读边框 `src=["R",x,y,w,h,0,0]`；`poured.getState_PourFills()` 是普通对象数组 `[{path:{complexPolygon:[[...]]},lineWidth,fill,id}]`（path 坐标为 1/10 mil 内部单位，非 `getState_*` 方法）。
15. **已知未决（补记，Step 2.7 后口径修正）**：底层 GND 覆铜 fill 持久化、几何覆盖过孔，但 `pcb_Drc` 仍报 `Via(GND): e0` Connection Error（保存重开 + rebuild 复测一致）；Step 2.7 实测同板 NRST 经「顶层走线→过孔→底层走线→THT 焊盘」整网络布通后 Connection Error 清零 → **过孔换层被 DRC 认可，不能把 Step 2.6 的 GND 叶子未减少归因为“过孔不导通”**；属「部分连通/覆铜在 DRC 叶子计数上的未决行为」（见踩坑 16）。探针断言只校验物理存在/几何与 DRC 前后计数。
16. **部分连通 vs 整网络布通（探索会话实测，不入探针）**：给 2 脚网 LED11_A 加 2 段狗腿走线 → Connection Error 73→72 网 / 360→358 叶（整网清零，立即生效）；3 脚网 Q9_G 只连 2 个相邻焊盘 → 该网 3→2 叶（连上的 2 焊盘并成 1 组）；但对 66 脚 GND 批量做「相邻焊盘对直连」（12 对，RECT 55.5×53.1、间距 96.8 mil 同几何），叶子数只减 6，部分对 −1、部分对不变（重开工程后一致），同类几何结果不同；`Via(GND)` 经顶层/底层走线连到 GND 焊盘也未使叶子减少 → **部分连通的 DRC 叶子计数不稳定，不能当连通判据；以「整网络布通后该网从 Connection Error 消失」为准**（Step 2.6 LED10_A、Step 2.7 NRST 均满足）。
17. **跨层走线合法性**：`pcb_PrimitiveVia.create(net, x, y, hole, dia)` 通孔 VIA=0 可落在任意空位（落点须距全部焊盘 ≥40 mil、避隔离带/孔禁布/板边）；同网顶层线段终点与过孔坐标重合、底层线段起于过孔坐标、止于同网 THT 焊盘中心，DRC 即判跨层连通；线宽 12 mil、净空按 18 mil 设计时 Clearance 不新增。
18. **离线 A* 路由法（可复用于后续正式布线）**：读 `pcb_PrimitivePad.getAllPrimitiveId()+get()` 得全板 393 焊盘（含 net/layer/坐标/形状）→ 10 mil 栅格逐焊盘算「点到焊盘边缘距离」场（RECT 半径用半对角线 `hypot(w,h)/2`）→ 顶层障碍取全部异网焊盘、底层只取层 12 THT 焊盘 → 可行格 = 净空 ≥18 mil 且不在隔离带/孔禁布（r4.6+12 mil）/板边（edge+半线宽）→ 过品格另需距全部焊盘（含同网）≥40 mil → 顶层从 SMD 焊盘 A* 到最近合格过孔格，底层由 THT 焊盘 A* 回到该过孔格，string-pulling 合并共线点。本次 NRST 4 段 + 1 过孔，Clearance 5→5。**注意**：漏掉「RECT 用外接圆/异网层过滤」等近似会误判（探索中 LED11_A 用模板 -800 mil 狗腿曾新增 2 条 Clearance Error，说明正式布线须用带真实净空的检查器，不可只靠距离模型）。

19. **官方极速自动布线器（Step 2.8 实测；`pcb_Document.startAutoRouting` 作业模型，v4.1.79+，`ULTRA_FAST` 需 v4.1.106+）**：`startAutoRouting({optimization:2, existingPrimitiveMode:'keep', engineConfig})` 立即返回 `{jobId:'fe-auto-…'}`；`getAutoJobStatus(jobId)` 轮询（`running/2% → completed/100%`），`getAutoJobLog(jobId)` 给 `{logs:[{level,message}], progress, result:null}`（极速引擎 `result` 恒 `null`）；`cancelAutoJob` 取消后已算几何**不提交**（`countsBefore==countsAfter`）。**全板 74 网直接跑（探索，未入探针）**：默认网格 pitch 1.9685 mil → `grid 3606×2407`，首轮极慢（150 s 仅到 20%，已见 DRV_BOOST/SW_B/SEC_B/GND `open after first pass`）；改 `engineConfig.grid.pitch=5` → `grid 1423×951`，首轮 ~11 s 布完 66 网、**8 网 open**（`BST_B/BST_A/LO_A/LO_B/SW_B/SEC_B/VOUT_F/5V_SEC`，最慢是 SW_B 6 s、SEC_B 1 s、VOUT_F 3.4 s），随后主协商 pass 到 **pass 22 仍 `best 8 open`（`pf early stop`, 356–372 s）**，**623 s 未进终态**（停在 running/20%）→ 混 `pfPasses/rounds` 字段也不改变；**不能把极速引擎当整板一键布线**。
20. **skipNets 后 ~13 s 完成并写回（Step 2.8 正式探针）**：`skipNets` 填上面 8 个首轮未通网 → 首轮 0 open、无主协商，10.7 s `completed`，写回 186 过孔 / 1231 导线（几何清洗「合并共线段 264」；回读 1261 段 = 既有 6 + 新增 1255，log 的 1231 是清洗前计数）、`重建铺铜 1`。`auto-cal: clr 5.9843/5.9843 neck 10 via 24.0158/12.0078`：未写 `classes` 宽度档 → 新铜全 10 mil、过孔 Ø12/24。引擎自报 `segs 1559 vias 186 len 285589 violations 0 open 3V3(2) 5V_PRI(2) GND(2) PGND(3) PWM_A(2) PWM_A_MCU(2) PWM_B(2) PWM_B_MCU(2)` → 与 DRC Clearance 5→5 一致；但 DRC Connection 仍余 16 网/56 叶（见上表）。**Inner1(15)/Inner2(16) 被当普通布线层用**（L15 145 / L16 142 段）→ 正式阶段做 GND/PGND 平面须 `engineConfig.layers[].use='plane'` + `nets` 或 `skipNets` 排除平面网。**CLI 坑**：`invoke --timeout` 单位是毫秒（传 270 即成 270 ms 预算 → `REQUEST_TIMEOUT: timed out after 270ms`）。
21. **内电层 `use='plane'` 与引擎缺陷（Step 2.9 实测/探索）**：`pcb_Layer.modifyLayer(15/16, {type:'PLANE'})` 本身可用（回读 `getAllLayers()` 的 type 由 `SIGNAL→PLANE`，保存后仍在）；但 **ULTRA_FAST 板模型把铜层按 `id` 升序排成 `[1,2,15,16]`**（`api.js` 板模型构造 `filter(启用铜层).sort((a,b)=>a.id-b.id)`），worker 取 `st.layers[0]` 与 `st.layers[st.layers.length-1]` 当作 top/bottom 要求 `use==='signal'` → **4 层板只要 id 最大的铜层 16 的 use 不是 signal**（在 `engineConfig.layers` 里把 16 写成 plane，或叠层类型改为 PLANE），作业 ~1 s 在 `布线计算 20%` 失败 `AUTOROUTE_WORKER_FAILED: top and bottom layer must be signal layers`，进度停 20，几何不写回（`countsBefore==countsAfter`；探索 3 组：层 15/16 改 PLANE + 数组 `[1,15,16,2]`、全 SIGNAL + 数组 `[1,15,16,2]`、全 SIGNAL + 数组 `[1,2,15,16]` 均同错）。因此**本探针不改叠层类型**（15/16 保持 SIGNAL），只在 `engineConfig.layers` 声明 `{id:15,use:'plane',net:'GND'}` 且保持 16=signal；worker 只对 `use==='plane' && type!=='PLANE'` 的层在输出 `pours[]` 追加整层铺铜请求（写回 `AUTO_<net>_L<layer>`，solid），而真实 `type==='PLANE'` 的内层要求板内已有平面多边形（`st.planes`），否则不建铺铜。
22. **网络类线宽 `classes` 实测口径（Step 2.9）**：`classes:[{name,nets,width,widths,neck,priority,layers}]` 首匹配命中即停；写入 `widths:[30,20,12]` + `neck:12` + `width:30` 后日志 `width tiers 8/10/12/20/30`（8 来自 `SIG_DEFAULT.neck`、10 为引擎默认档），回读新铜线宽 30/20/12/8 四档全部出现（30 mil 仅落 PWR_WIDE 的 9 个功率网，neck 8 mil 落信号网细颈）；`classes[].layers:[1,2]` + `layers` 声明把走线限制在 L1/L2（`routing layers 1,2,16`，L15 平面层/L16 均 0 走线）；`layers[].dir:'H'/'V'` 仅方向偏好。`engineConfig.layers[].nets` 数组形态可列多个平面网（本探针用单个 `net:'GND'`）。注意：worker 的 `open … planeOpen .4` 与 DRC 叶子计数口径不同（DRC 仍报 GND 2 叶、PGND 4 叶），平面铺铜的连通性 DRC 未计入叶子归零（同踩坑 15/16/18），正式阶段仍以「整网络布通」为准。**`layers[].dir:'H'/'V'` 的单独量测见踩坑 23（Step 2.10：确实生效，bias 默认 0.45 时 L1 水平 52.8% / L2 垂直 63.4%）**。
23. **层方向偏好 `layers[].dir` / `bias`（Step 2.10 实测）**：signal 层条目可带 `dir:'H'|'V'` 与可选 `bias`（默认 0.45；worker 把它当"沿/逆偏好方向移动"的附加代价，软偏好而非硬约束）。三组对照（仅 dir/bias 不同、其余同 Step 2.9、各建独立副本、跑完即删、均 `completed` 确定性）：`H/V/H` 默认 bias → L1 水平 52.8% / L2 垂直 63.4%（按走线长度占比；L1 H 304 段 76036 mil、V 121 段 5172 mil；L2 V 180 段 86299 mil、H 52 段 3386 mil）；`nodir` → L1 H 21.8%/V 29.2%、L2 H 32.9%/V 29.9%（近各向同性）；`H/V/H + bias 1.5` → L1 水平 89.2% / L2 垂直 95.4%，仍留斜线 D（L1 9.1% / L2 4.4%）与反向 0.2–1.7%。代价：过孔 383→341（−42）但总铜长 280038→306628 mil（+9.5%）；nodir 过孔 372 / 总长 280380 mil。三组 DRC 完全一致（Connection 72/358→16/56、Clearance 5→5 不新增；铺铜 `PROBE_GND_POUR` + `AUTO_GND_L15`）。结论：正式布线用默认 bias 的 H/V/H 即可；1.5 档只在确有"顶层横走/底层竖走"强约束时评估（省过孔但费线长）。
24. **grid.pitch 探索（Step 2.10 同期，不入探针）**：同配置把 `grid.pitch` 从 5 调到 4（`grid 1778×1187`）或 3（`2368×1581`）、`skipNets` 置空（试图收口 8 难网）→ 首轮 open 网反而更多（pitch 4：SEC_B/LO_B/VBOOST_DIV/PWM_BOOST/DRV_BOOST/VIN_PROT/T1_P/SW_B/Q8_G/RECT_P/3V3 共 11 网 `open after first pass`），110–140 s 未收敛、`cancelAutoJob` 取消（几何不写回，`countsBefore==countsAfter`，DRC 仍 72/358）；pitch 3 首轮 140 s 仍未完成（open 见 SEC_B/BST_A/LO_B/PC13/DRV_BOOST/VIN_PROT/T1_P/SW_B/Q8_G/3V3）。`sealed precheck` 的 8 网（3V3 / 5V_PRI / GND / PGND×2 组 / PWM_A / PWM_A_MCU / PWM_B / PWM_B_MCU）集合与 pitch 无关（pitch 3 与 pitch 5 日志同一集合）→ **pitch 5 是当前粗摆模型下最优档；残余 16 网不能靠调细网格收口，须靠精布局/人工或分批迭代布线**。

**口径提醒**：探针的 180×120 板框 + 4×M3 孔 (6,6)(174,6)(6,114)(174,114) + 隔离带 50…56 / 槽 52…54 均 == **ECO-008 草案**方案 A2，**签核前不代表 v1.6 已生效数值**；粗摆 = 纯几何（封装原点=占位框中心）；Step 2.6/2.7 走线/过孔/覆铜只是**单网络能力探针**（LED10_A 2 段 + GND 过孔 + 底层 GND 55×43 mm；NRST 顶层 1 段 + 过孔 + 底层 3 段），不是正式电气布局/布线；Step 2.8/2.9 的官方极速引擎自动布线也只是**粗摆基线（封装原点=占位框中心）上的能力量测**（Step 2.8：全板 10 mil、无内层平面、8 难网 skip、残余 16 网；Step 2.9：网络类分档 30/20/12/8 mil、只布 L1/L2、L15 GND 整层平面铺铜、残余 16 网），不是正式布线；Step 2.10 仅为 `layers[].dir`/`bias` 取向量化（三组对照、残余 16 网与 DRC 不变），同样不是正式布线；不产 Gerber、不打板。

---

## 12. 追加：v1.8（ECO-010）100×100 双面布局口径（2026-12-19 下午）

> 本节覆盖前文 v1.6/160×110 的占位与扩板建议；前文保留为 v1.6 时点记录。甲方最终确定 **100×100mm** 板框、双面布局、核心板排母插装。

- **板框**：100×100mm，4 层 1.6mm；安装孔 (6,6)(94,6)(6,94)(94,94)；隔离带 X=50–56、铣槽 X=52–54 全高贯穿（顶/底/内层同规则）。
- **封装几何更新（ECO-010）**：U1 由核心板模块 → **两排 1×20P 2.54mm 排母条（各 51.31×3.04，合计 311.9 mm²，立高 8.5mm；核心板下方净空 ≈6mm）**；L2/L3 由 T157-26 绕线成品（46.5×46.5 / 49×49）→ **EE30/15/7 卧式 5+5 带气隙自绕（35×27×~20，各 945 mm²）**；Q5/Q6 去散热片（裸 TO-220 ≈85 mm²/只）；板框/结构件 100×100；ST5–8 → 16mm。
- **面积账（1:1 包络）**：次级需求 **6,117.1 mm²** / 双面可用 8,347.1 = **73.3%**（≤85% 门禁）；初级 2,917.2 / 9,535.1 = 30.6%；合计 9,277.7 / 17,882.2 = 51.9%。次级插件合计 4,608 mm² > 单面 4,173.5 → 需底面放约 1 组插件（示例 L3 945 + L1 900 + C2/C3 578 = 2,423）。
- **ECO-008 草案（180×120/175×115）作废**，不再采纳；`footprint_lock/place_check` 的 v1.6 数据保留，v1.8 锁实与 100×100 placement 待布局阶段更新。
- 详细布局规则/引脚表/门禁见 `docs/23-100x100双面布局方案.md` 与 `docs/ECO/ECO-010.md`。
- **探针守卫口径（15:40 更新）**：4 个 PCB 探针测试的 `SIGNED_PCB` 已从旧 `hardware/eda/main_power/.../PCB1.epcb2` 改为 v1.8 基线 `hardware/eda/main_power_v18/.../PCB1.epcb2`（313 B 空占位，断言 <1000 B）；§11 全部探针产物仍是 v1.6 粗摆 180×120 时点记录，`run_all.sh` 复跑 ALL_PASS。v1.8（100×100）建板/摆位探针待做。
