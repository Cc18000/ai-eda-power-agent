# 24V→24V、20W 级反激变压器立创现货替代调研

日期：2026-12-19（LCSC 库存/价格抓取时间约 22:10–22:35 GMT+8，价格为 LCSC 全球站 USD，库存与价格实时变动）
约束：24V 标称输入（22–26V）、24V Vbus、20W 级反激、250 kHz、全部器件立创商城（LCSC）现货、可贴装、禁止自绕/定制磁件；4 层 100×100 mm PCB。
目的：给 PER1405 的“Lm=7.5 µH，但 Lk=25 µH”矛盾找一个可辩护的替代，或明确说明为什么找不到完美替代。

---

## 1. 结论先行

1. **立创现货里没有一颗同时满足“原厂明确额定 22–26V 输入、24V 输出、20W、250 kHz、低漏感有明确文档”的成品变压器。** 真正按 9–36V→24V/20W 设计、且漏感明确的是 **Mornsun TTURB2424-20T**（Lm 6.86 µH，Lk max 0.4 µH），但立创商城不卖（LCSC 搜索 `TTURB` / `TTURB2424-20T` 均为 0 条，无料号）。这是本选型最关键的缺口。
2. **若必须“立创现货 + 离散反激 + 250 kHz”，本次调研的首选是 Coilcraft POE40Q-24ED（LCSC C39327599）。** 它是 250 kHz 的 40W PoE 反激变压器，1:1 匝比、27.8 µH、Lk max 0.14 µH、Isat 3.7A，库存仅 10 只。其原厂额定输入是 36–57V，用在 24V/20W 属于“按磁学极限复核可行、但超出原厂输入范围”的移用：按 250 kHz、20W 计算，最坏峰值电流约 2.94A（0.80×Isat），漏感功率约 0.15W，电子与磁学上有余量；但必须打样实测，不能当作原厂 24V 应用保证。
3. **备选 Coilcraft POE36PR-12ED（C39773733，库存 25）**：36W、双 12V 副边，串联可做 24V/1.5A；Lm 41 µH、Lk max 0.28 µH、Isat 4.2A。20W 时峰值约 2.44A（0.58×Isat），饱和余量比 POE40Q 更大；代价是原边反射电压 32.7V、副边 RMS 约 1.5A、且数据手册没有明确 250 kHz 额定。它也是 33–57V PoE 输入变压器，用于 24V 同样属于移用。
4. **PER1405 不建议在未实测前直接用于新板。** 若必须沿用，先买 2–3 只 C54443287/C54443288，用 LCR 在 100 kHz/250 kHz 测 Lm、Lk（副边短路）：**Lk≤0.5 µH 才可按 20W 使用**；Lk>1 µH 直接否决。LCSC 参数页/项目文档给出的 25 µH 漏感若为真，5A、250 kHz 下漏感功率约 78W，RCD 不可能处理。
5. **若“完全按规格使用、零移用争议”优先于“必须看到分立变压器”，20–30W 隔离模块是更稳的退路**：TDPOWER TURB2424YMD-20WR3 C5358292（20W，9–36V→24V，库存 217，$7.73）或 TURB2424YMD-30WR3 C5441770（30W，库存 746，$9.78），均已带 EDA 模型。代价是隔离级为黑盒，看不到变压器/整流波形。

> 一句话给项目负责人：**要“24V 输入规格内 + 立创现货 + 20W + 24V 输出”三者同时成立，没有无风险答案；要么接受 Mornsun/模块（离开硬约束或离开分立），要么接受 Coilcraft PoE 变压器在 24V 下做 20W 的移用验证。Coilcraft POE40Q-24ED 是当前立创现货里最值得先买样验证的离散方案。**

---

## 2. 检索范围与方法

- 直接查询 LCSC 全球站商品接口（`wmsc.lcsc.com/ftps/wm/product/query/list`、`/detail`）并交叉核对 LCSC/JLC 商品页；`stockNumber` 是 LCSC 全球站库存，JLC SMT 库存另列。
- 类目遍历：Power Transformers（`category/690`，5,144 条）、Switching Converter/SMPS Transformers（`category/693`，584 条）；关键词：`24V`、`20W`、`PoE`、`36V`、`30W`、`flyback`、`反激`，以及 `DIGENT`、`Coilcraft`、`Pulse`、`Bourns`、`TDK`、`EPCOS`、`Wurth`、`MORNSUN`、`CND-tek`、`HANRUN`、`Mentech` 等。
- 逐一核对 Wurth `750315xxx`、TDK/EPCOS `B78311`、Coilcraft `YA917x`/`ZB1313`/`POE24/40/51`、Pulse `PA3855/PA3856/PA5000/PA5131/PH9585/HX5149`、Mornsun `TTURB` 等。
- 所有 Datasheet 数值以原厂 PDF 为准；LCSC 参数表只作交叉参考。

---

## 3. 顶部候选总表

“原厂额定”一列很关键：POE40Q/POE36PR 的 36–57V 是原厂 PoE 应用输入，不是 22–26V。`*` 见 PER1405 漏感说明。

| 角色 | MPN / LCSC 料号 | 库存（12-19） | 单价@1（MOQ） | 封装 / 尺寸 / 高 | 原厂额定（输入→输出，功率） | 匝比 Pri : Sec : Aux | Lm | Lk max | Isat | 开关频率 | 隔离 | 拓扑 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **首选（移用）** | **Coilcraft POE40Q-24ED** / **C39327599** | **10** | **$7.104**（MOQ 1） | SMD-10P；14.5×13.0 mm；H 14.0 mm max；焊盘 17.7×14.99 mm | 40W；36–57V → 24V / 1.5A；AEC-Q200 Grade 1 | 1 : 1 : 0.5 | 27.8 µH ±15% @250 kHz | **0.14 µH** | **3.7A typ**（ΔL/L<15%，25°C） | **250 kHz**（原厂产品页明确） | 1500 Vrms，1 min | Flyback（PoE PD） |
| **备选（移用）** | **Coilcraft POE36PR-12ED** / **C39773733** | **25** | **$7.491**（MOQ 1） | SMD-10P；14.5×13.0 mm；H 14.0 mm max；焊盘 17.7×14.99 mm | 36W；33–57V → 2×12V / 1.5A；两副边可串联成 24V / 1.5A；AEC-Q200 Grade 1 | 1 : 0.375 : 0.375 : 0.375 | 41 µH ±10% @200 kHz | **0.28 µH** | **4.2A typ**（ΔL/L<30%，25°C） | 未明确；Lm 在 200 kHz 测试 | 1500 Vrms，1 min（Pri/Aux→每个 Sec）；Pri–Aux 与 Sec–Sec 为 500 Vrms | Flyback（PoE；同文档另有 Forward 型号） |
| **技术基准（不在 LCSC）** | **Mornsun TTURB2424-20T** / 无 LCSC 料号 | —（LCSC 搜索 0 条） | — | SMD 12P（6+6）；14.7×16.0×6.8 mm；3.0 g | **20W；9–36V → 24V / 0.833A**；1650 VDC；Class F | 24V 输出型（6+6 绕组） | 6.86 µH ±15% | **0.4 µH max** | 手册未给 Isat；给 K=572 G/A，按 Bm≤3000G 折算 **Ipk≤5.24A** | 未给 | 1650 VDC，1 min | Flyback（配 Mornsun SCM1101AMA） |
| 现方案（12V 版） | DIGENT PER1405-10-2412-20WTR / C54443287 | 99 | $1.043（MOQ 1） | SMD-10P；14×12 mm；H 8.0 mm | 20W；24V 标称（9–36V）→ 12V | 1 : 1 : 0.88 : 0.88 : 0.5 | 7.5 µH ±20% | **25 µH（LCSC 参数；项目文档称 typ 25 / max 50 µH）** | 未给；20W DCM 需约 4.9–5.5A | 未给；项目文档称 200–500 kHz，典型应用约 250–300 kHz | 1500 Vrms | Flyback（DC-DC 隔离） |
| 现方案（24V 版） | DIGENT PER1405-10-2424-20WTR / C54443288 | 186 | $1.043（MOQ 1） | SMD-10P；14×12 mm；H 8.0 mm | 20W；24V 标称（9–36V）→ 24V | 1 : 0.86 : 1.71 : 1.71 : 0.57 | 7.5 µH ±20% | **25 µH（同上）** | 未给 | 同上 | 1500 Vrms | Flyback（DC-DC 隔离） |

### 3.1 引脚、EDA、数据手册

| 候选 | 引脚 / 相位摘要 | JLCEDA / EasyEDA 可解析？ | 数据手册 / 商品页 |
|---|---|---|---|
| POE40Q-24ED | 原边 1–3（1 打点）；辅助 4–5；副边两绕组 **10–6 与 9–7**，按手册 **9–10 短接、6–7 短接** 后并联输出；辅助 12V/30mA | **LCSC `edaSvgInfo` 为空；JLC 页面无 symbol/footprint。需按 PDF p3 手工建 footprint，not yet verified in JLCEDA。** | [Coilcraft 1468 PDF](https://www.coilcraft.com/getmedia/71a3c6d3-d040-4587-8bbd-dd1492f81afc/poexxq.pdf)；[产品页（250 kHz/36–57V）](https://www.coilcraft.com/en-us/products/transformers/power-transformers/power-over-ethernet/poexxq/)；[LCSC C39327599](https://www.lcsc.com/product-detail/C39327599.html) |
| POE36PR-12ED | 原边 1–3（1 打点）；Sec1 9–6；Sec2 10–7；辅助 4–5。**串联 24V：6–10 短接，输出取 9–7**（按 PDF 相位图核对）；辅助 10V/50mA（额定输入下） | **LCSC/JLC 页面均无 EDA 模型；需手工建 footprint。** | [Coilcraft 1489 PDF](https://www.coilcraft.com/getmedia/79227eec-85f5-43e8-ac3b-317a4ef02e39/poexxpr.pdf)；[产品页](https://www.coilcraft.com/en-us/products/transformers/power-transformers/power-over-ethernet/poexxpr/)；[LCSC C39773733](https://www.lcsc.com/product-detail/C39773733.html) |
| TTURB2424-20T | 12-pin（6 原边 + 6 副边）；原边 1–6，副边 7–12；具体相位见 PDF p4。 | 不在 LCSC，无 LCSC/JLC EDA 关联；未验证。 | [Mornsun 中文 PDF（完整表）](https://www.mornsun.cn/public/uploads/pdf/TTURB-20T.pdf)；[英文 PDF](https://www.mornsun-power.com/public/uploads/pdf/CTTURB-20T.pdf) |
| PER1405-2412 / 2424 | 原边 N1 1–5；辅助 N2 2–3；副边 N3 10–7、N4 9–6（以手册为准）。2412 现有两路 0.88 副边串联成 24V（见 `docs/31` 的 N3/N4 接法）。 | **2412：有（`edaSvgInfo` 非空）；2424：无。** | [LCSC C54443287](https://www.lcsc.com/product-detail/C54443287.html)；[LCSC C54443288](https://www.lcsc.com/product-detail/C54443288.html)；[LCSC 参数页（漏感 25 µH）](https://item.szlcsc.com/57779384.html) |

### 3.2 每颗的补充判断

**Coilcraft POE40Q-24ED（C39327599）**
- 库存 10 只（LCSC 与 JLC 均为 10；JLC 为 Extended，可 SMT 贴装）。全盘 1000 只，但当前无整盘现货；批量需提前询货期。
- 原厂产品页明确“250 kHz switching frequency”“operates with 36–57V input”；手册给出 Lm 在 250 kHz 测试、Lk max 0.14 µH、Isat 3.7A。**它是本表里唯一“250 kHz + 1:1 + 24V 输出 + 低漏感文档齐全”的现货件。**
- 主要代价：①原厂输入范围 36–57V，24V 应用属移用；②高度 14.0 mm（PER1405 为 8 mm），需核对结构限高；③10 只库存；④无 EDA 封装；⑤在 250 kHz/20W 下是 CCM（见 §4），不是原方案的 DCM。
- 价格：$7.104@1、$6.950@10、$6.847@30（MOQ 1，multiple 1）。

**Coilcraft POE36PR-12ED（C39773733）**
- 库存 25 只；JLC 页面显示 25（可售 23），Extended，可 SMT。
- 原厂明确“Dual outputs can be configured as one single higher power output”，所以副边串联 24V 属于允许的使用方式；每路 12V/1.5A，串联后 24V/1.5A，36W。
- 优点：Isat 4.2A，对 20W 的峰值余量更大；Pri DCR 62 mΩ、Sec 每路 23 mΩ，铜损低。
- 代价：原边反射电压 32.7V（POE40Q 为 24.5V），RCD 与 MOSFET 电压应力略高；副边 RMS 约 1.5A；数据手册没有明确 250 kHz 额定（仅 Lm 在 200 kHz 测试）；同样是 33–57V PoE 输入移用；无 EDA 封装；高度 14.0 mm。
- 如果 POE40Q 的 Isat 余量（0.80×）在高温实测中不够，这颗是直接替代。

**Mornsun TTURB2424-20T**
- 唯一“9–36V 输入、24V/20W 输出”且原厂明确 Lk max 0.4 µH 的型号。参数：Lm 6.86 µH ±15%，Lk max 0.4 µH（按 4,5–1,2 测），K=572 G/A，Bm≤3000G → Ipk≤5.24A，1650 VDC，14.7×16×6.8 mm，3.0 g，Class F，-40~+125°C。
- LCSC 无此料号；只能走 Mornsun 原厂/其他渠道，**不满足“立创现货”硬约束**。
- 即使忽略渠道，20W 时它也是 DCM 高峰值：22V、Lmin 5.83 µH 时 Ipk≈5.58A，Bm≈3192G，超过 3000G 判据；典型 L 6.86 µH 时 Ipk≈5.15A、Bm≈2946G，贴边。因此它在 20W 的磁通余量并不比 POE40Q 好，只是输入范围与漏感文档更合适。
- 对比：POE40Q 在 20W 时 Ipk 2.8–2.9A，磁学余量更大；Mornsun 的 Lk=0.4 µH 在 5A 下漏感功率约 1.3–1.6W，也比 POE40Q 的 0.15W 大一个数量级。

**DIGENT PER1405-10-2412 / 2424**
- 优势：价格最低（$1.043@1）、库存足（99/186）、原生 9–36V 输入与 12V/24V 输出、2412 有 EDA 模型、8 mm 高度。这是它至今仍是现方案的原因。
- 风险：Lm 仅 7.5 µH（±20%），20W/250 kHz 处于 DCM/临界模式，峰值电流约 4.9–5.5A；原厂未给 Isat；LCSC/项目文档却把 Lk 写成 25 µH（项目文档另称 typ 25 / max 50 µH），相对 Lm 物理上不合理。若 Lk 真为 25 µH，5A、250 kHz 下漏感功率约 78W（`0.5·25µH·25A²·250kHz`），RCD 不可能处理；若 Lk 是 0.25–0.5 µH，则漏感功率约 0.8–1.6W，尚可管理。
- 结论：**不能仅凭规格书/LCSC 参数把它当“无风险件”。** 若继续用，来料 LCR 筛选（Lk≤0.5 µH）是硬门槛；同时实测 22V/20W 峰值电流、温升、RCD。若原厂可出书面确认，价值最大（便宜、现货、原生输入）。

---

## 4. 250 kHz / 20W 可行性复核（重点）

### 4.1 公式与工作模式

- 反激在 DCM 的峰值：`Ipk = 2·Pin/(Vin·D)`（电流从 0 开始）。用 `ΔI = Vin·D/(L·f)` 可求 DCM 边界；`D + D2 ≤ 1` 为 DCM（`D2 = L·Ipk·f/Vr`，`Vr = (Vout+Vf)·Np/Ns`）。
- 在 CCM，原边电流有直流偏置，峰值是 `Ipk = Pin/(Vin·D) + ΔI/2`，**不是** `2·Pin/(Vin·D)+ΔI/2`。后者会把 CCM 峰值高估近一倍。
- 例：POE40Q-24ED，L=27.8 µH，f=250 kHz，Vin=22V，Vout=24V，η=0.88，Pin=22.7W。DCM 边界功率只有约 **9.8W**；20W 必须 CCM。CCM 下 `Vr=24.5V`，`D≈24.5/(22+24.5)=0.527`，`ΔI≈1.67A`，`Ipk≈22.7/(22·0.527)+1.67/2 = 2.79A`。若误用 DCM 的“2×”公式会得到约 4.7A，从而错误否决一个实际可行的 CCM 设计。
- 代价：POE40Q 和 POE36PR 在 20W 都是 CCM（D 约 0.49–0.60），UC3843 需要加斜率补偿；轻载到约 10W 以下会转入 DCM，环路需验证模式切换。若坚持 DCM，在 22V/20W/250 kHz/1:1 下需 L≤约 12 µH，而目前立创没有合适的 24V 输出低漏感现货，因此“接受 CCM + 斜率补偿”是现实选择。

### 4.2 复核结果表

假设：`Pout=20W`（反激输出，后级 0.846 效率对应最终约 16.9W），`η=0.88`，`f=250 kHz`，`Vout=24V`，`Vf=0.5V`，`Vin=22V/26V`。`Lmin` 取 POE40Q -15%、POE36PR -10%、TTURB -15%、PER1405 -20%。

| 候选（Vr） | 22V / 26V 的 D | Ipk @22V：typ L / Lmin | Ipk/Isat @22V：typ / Lmin | 漏感功率（Lk max，Ipk typ/Lmin） | Isec,rms @22V：typ / Lmin | 结论 |
|---|---|---|---|---|---|---|
| **POE40Q-24ED**（Vr=24.5V） | 0.527 / 0.485（CCM） | 2.80A / 2.94A（Lmin=23.6 µH） | **0.76 / 0.80**（Isat 3.7A） | **0.14 / 0.15W** | 1.39A / 1.40A | **可行**；CCM，需斜率补偿；峰值余量约 20–24% |
| **POE36PR-12ED 串联**（Vr=32.7V） | 0.598 / 0.557（CCM） | 2.37A / 2.44A（Lmin=36.9 µH） | **0.56 / 0.58**（Isat 4.2A） | **0.20 / 0.21W** | 1.50A / 1.50A | **可行**；饱和余量更大；副边 RMS 贴 1.5A，反射电压较高 |
| **TTURB2424-20T**（Vr=24.5V） | DCM；D≈0.40 / 0.34 | 5.15A / 5.58A（Lmin=5.83 µH） | 5.24A 判据：0.98 / 1.07 | 1.33 / 1.56W | 2.36A / 2.56A | 非 LCSC；20W 时磁通贴边/超判据，Lk 损耗大 |
| **PER1405-2412 串联**（Vr=13.9V） | 0.388 CCM @22V；Lmin 时 DCM | 4.94A / 5.50A（Lmin=6.0 µH） | Isat 未给，无法判 | 0.5 µH 时 1.5–1.9W；**25 µH 时 76–95W** | 1.32A / 1.43A | **不通过**，除非 LCR 证明 Lk≤0.5 µH 且 Isat 足够 |

说明：
- POE40Q 的 20W 峰值 2.94A 是 25°C、Isat 3.7A 的 80%；结温/环境升高后 Isat 会下降，所以建议**最大反激输出按 20W 封顶，整机最终输出按 16–17W**；不要用它做 25W 反激（25W 时 Lmin 下 Ipk 约 3.43A、Isat 0.93×，且副边 RMS 约 1.73A，超 1.5A）。
- POE36PR 在 20W 时 Isec,rms 约 1.50A，正好等于每路 12V/1.5A 的额定输出电流（但它是 36W 的变压器）；如果实际要 25W 反激，副边 RMS 会明显超 1.5A，不推荐。
- `P_Lk=0.5·Lk·Ipk²·f`，已按 Lk max 计算；RCD 电阻耗散近似 `P_RCD ≈ P_Lk·V_R/(V_R−Vr)`（V_R 为钳位电压，需 >Vr）。
- 数据为手工估算，不是原厂仿真；必须用样机在 22V/26V、20W、250 kHz 下测 Ipk、Vds、RCD 波形与变压器温升。

### 4.3 RCD 与开关应力（估算）

| 候选 | 建议钳位 V_R | Vds 估算（Vin=22V，含 V_R） | RCD 耗散估算 | 现有 4×4.7k/1W RCD 承受情况 | 100V MOSFET（IRF540N） |
|---|---|---|---|---|---|
| POE40Q-24ED | 50V（Vr=24.5V） | ≈72V | ≈0.29W | 电阻总耗散 V_R²/1.175k≈2.13W，安全 | 余量约 28V，需实测尖峰 |
| POE36PR-12ED | 55V（Vr=32.7V） | ≈77V | ≈0.52W | 电阻总耗散≈2.57W，安全 | 余量约 23V；若尖峰大，改用 150V 管 |
| PER1405（若 Lk=25 µH） | — | — | 漏感功率数十 W | 不可能 | 不可能 |

- 以上 Vds 未含额外振铃过冲；约 19–28V 的静态余量对 100V 管可用，但必须在 26V 输入、20W、满载启动/短路瞬态下实测 Vds 峰值。若峰值超过 90V，换 150V 管或降低钳位。
- CCM 下副边整流管反向恢复与 RCD 相互影响，建议保留 100V 以上肖特基并测量其温升。

### 4.4 对现有 UC3843 设计的直接影响（提醒）

- **斜率补偿**：D≈0.49–0.60（22–24V、20W 时 >0.5），CCM 电流模式必须加斜率补偿（或在 CS 脚叠加振荡器斜坡）；否则有次谐波振荡风险。
- **限流必须改**：现有 R_CS=0.15Ω 对应约 6.67A 限流，远高于 3.7A/4.2A 的 Isat，会直接饱和变压器。POE40Q 建议 R_CS≈0.27Ω/1W（限流约 3.4–3.7A，按实测 CS 阈值和补偿后定），POE36PR 同样建议先按 3.5A 限流验证。
- **RCD 参数**：现有 22nF + 4×4.7k/1W 从功率上够用，但钳位电压需按上表重新调到 50–55V，并实测。
- **辅助绕组**：POE40Q 的 4–5 脚为 12V/30mA（36–57V 输入下）；24V 输入时辅助电压会更低，且现有设计用 78M12 从 VIN 取电，建议辅助绕组悬空。POE36PR 的辅助 4–5 脚为 10V/50mA（额定输入下），同理可悬空。
- **高度**：两颗 Coilcraft 均为 14.0 mm max，比 PER1405 的 8 mm 高 6 mm；100×100 mm 板需确认外壳/铜柱限高。

---

## 5. 排序与推荐（按本项目的可用性）

### (a) 24V 输入 → 24V 输出、20–30W 反激
1. **Coilcraft POE40Q-24ED（C39327599）**：立创现货 10 只，250 kHz、1:1、Lk 0.14 µH、Isat 3.7A；20W 估算峰值 2.94A，磁学可行。**推荐先买样验证。**
2. DIGENT PER1405-10-2424（C54443288）：价格/库存最好，但 Lk 数据矛盾；仅作 LCR 筛选后的低成本备选。
3. 其他：本次未找到第三颗立创现货的 24V 输出 20W 级成品；Coilcraft POE51Q-24ED（C5340768，51W，Isat 4.7A，Lk 0.11 µH）更好但**库存 0**，可作补货观察项。

### (b) 双 12V 副边、串联成 24V
1. **Coilcraft POE36PR-12ED（C39773733）**：库存 25，36W，双 12V/1.5A，串联 24V/1.5A；Isat 4.2A，20W 峰值 2.44A，余量 0.58×。**推荐作为 POE40Q 的二供/更高饱和余量备选。**
2. DIGENT PER1405-10-2412（C54443287）：库存 99、有 EDA，但 Lk 同样存疑；DCM 峰值约 5A，余量小。
3. Mornsun TTURB2412-20T（单 12V，不是双 12V）不在 LCSC；不满足硬约束。

### (c) PoE 30–40W、中心抽头/双副边
- 立创现货的 30–40W PoE 件只有 Coilcraft POE40Q 系列与 POE36PR；POE40Q-24ED 的副边是**两个 1:1 绕组并联**（不是中心抽头），POE36PR-12ED 是**双 12V 副边可串联**。没有找到“单绕组中心抽头”的立创现货 30–40W 变压器。
- 其余 30W PoE 件（CND-tek EFD-021SG T、Hanrun HR051142、Bourns SM13117EL）均为 36–72V 输入、1:0.33–0.5 的 12V 输出，不适合 24V→24V，详见 §6。

### (d) 其他现货磁件
- 24W 的 Pulse PA5000.002NLT 是 5V/2A 输出（33–75V 输入），不能直接做 24V 输出；Pulse PA3856/PA5131 是 Forward 变压器；Pulse PH9585 仅 3W。
- 24V→24V 的 Coilcraft YA9176-CED（24W、18–60V、1:0.197 µH、Isat 10A、1:1.77，100–125 kHz）与 ZB1313-CLD（16.8W、18–38V、24V/0.7A，10.5 µH，Lk 0.18 µH，163 kHz）在技术上很合适，但 **LCSC 搜索 0 条**，不在立创现货。
- 因此，除 Coilcraft PoE 两颗外，没有更合适的“立创现货其他磁件”。

### 最终建议（给项目负责人）

1. **先买 3 只 POE40Q-24ED（C39327599）+ 3 只 POE36PR-12ED（C39773733）样品**（合计不到 US$50），在现有 UC3843 平台上做 250 kHz、22/24/26V、20W 反激输出测试；同时用 EDA 手工建 10-pin footprint。
2. **若 POE40Q 通过 20W、85°C、Vds/温升测试**：用 POE40Q-24ED 作为主方案；R_CS 调至约 0.27Ω/1W、加斜率补偿、RCD 钳位约 50V；保持 20W 反激上限（最终约 16–17W）。
3. **若 POE40Q 高温余量不足或库存不够**：改用 POE36PR-12ED 串联副边方案，Isat 余量更大；相应把 RCD 钳位设到约 55V，复核 100V MOSFET 的 Vds 峰值。
4. **如果“零移用/零实测风险”高于“必须分立可见”**：直接用 20W 模块 **TDPOWER TURB2424YMD-20WR3（C5358292，库存 217，$7.73）**，或为 25W 余量用 **TURB2424YMD-30WR3（C5441770，库存 746，$9.78）**；它们有 EDA 模型且输入 9–36V 原生覆盖。
5. **不要**把现有 R_CS=0.15Ω、无斜率补偿的 UC3843 参数原样套到任何一颗替代变压器上；也**不要**在未测 Lk 前批量使用 PER1405。

---

## 6. 已筛查但不推荐 / 不符合的料（避免重复踩坑）

| 型号 / LCSC | 库存（12-19） | 关键参数 | 为什么不满足 |
|---|---|---|---|
| Coilcraft POE51Q-24ED / C5340768 | 0 | 51W，36–57V→24V/1.9A，Lm 22.2 µH，Lk 0.11 µH，Isat 4.7A，1:1:0.5，250 kHz | 参数最好，但**立创库存 0**；补货后可优先评估 |
| Coilcraft POE51Q-48ED / C37824837 | 1 | 51W，48V/0.97A，1:2:0.5 | 48V 输出，不适合 24V Vbus；库存 1 |
| Coilcraft POE40Q-12ED / C22402405 | 0 | 40W，36–57V→12V/3A，1:0.5，Lk 0.14 µH | 12V 输出、库存 0；需两颗串联才 24V，但无货 |
| Coilcraft POE24PR-12ED | LCSC 搜索 0 条 | 24W，9–57V→2×12V/1A，Lm 21 µH，Lk 0.15 µH，Isat 6.3A，1:0.75:0.75 | 输入范围与双 12V 都理想（9–57V），但不在 LCSC；若有渠道可作技术参考 |
| Coilcraft YA9176-CED | LCSC 搜索 0 条 | 24W，18–60V→24V/1A，Lm 8.5 µH，Isat 10A，Lk 0.197 µH，1:1.77，100–125 kHz | 参数极佳，但不在 LCSC，且优化频率 100–125 kHz，非 250 kHz |
| Coilcraft ZB1313-CLD | LCSC 搜索 0 条 | 16.8W，18–38V→24V/0.7A，Lm 10.5 µH，Isat 5A，Lk 0.18 µH，1:1.27，163 kHz | 不在 LCSC；16.8W 低于 20W |
| TDK/EPCOS B78311P2358A004 / C428934 | 0 | 24V 输入、2:1、Lm 24 µH、Lk 0.8 µH、Isat 4.5A、typ 125 kHz、1800 V、TH | 输入电压与磁参数合适，但**库存 0**，且开关频率偏低 |
| Würth 750315831 / JLCPCB C17519975 | JLC 0；LCSC 无该料 | 9–36V→5V/0.35A，仅约 1.8W，Lm 150 µH，Isat 0.8A，Lk 8 µH max，SMD EP7；f 未明确 | 功率/输出均不满足；且仅 JLC 编号、库存 0 |
| Würth 750315125 / 750315126 / 750315830 / 750315839 等 | LCSC 搜索 0 条 | WE-FLYLT/WE-FB 系列 | 不在 LCSC；且多为 36–72V 输入、5–48V 输出、Lm 40–300 µH、Isat 0.8–3.8A 的低功率件 |
| Pulse HX5149NLT / C5656170 | 226 | LAN 变压器，360 µH，1CT:1CT，1.5kV，PoE 30W 等级 | **以太网 LAN 磁性，不是反激功率变压器**；不能按 20W 连续功率使用 |
| Pulse PA5000.002NLT / C17466490 | 70 | 24W Flyback，Lm 100 µH，Lk 1 µH max，3 kVrms，33–75V→5V/2A，SMD-10P | 输出 5V，无法直接得到 24V；仅 24W 但非 24V 输出 |
| Pulse PA5131.005NLT / C17347050 | 50 | Forward，13 µH，9–57V，5V/3.5A 级，2.25 kV | 是 Forward 变压器，不是 Flyback，输出 5V |
| Pulse PA3856.005NLT / C17289430 | 30 | Forward，128 µH，2.25 kV，5V 3.5A 级 | Forward，不是 Flyback；输出 5V |
| Pulse PH9585.003NLT / C17554365 | 110 | 3W，36–72V→12V/0.25A，95 µH，2.25 kV | 功率只有 3W |
| CND-tek EFD-021SG T / C50159070 | 21 | 30W，36–72V→12V，1:0.33:0.33，Lm 42 µH，Lk 0.65 µH，30×22 mm | 输入/匝比不匹配；不改造无法 24V 输出 |
| HANRUN HR051142 / C55680 | 3,811 | 36–72V→12V/1.08A，1:0.5:0.5，127 µH，1.5 kV | 便宜量大，但匝比不适合 24V 输出；不能直接在 24V 输入用 |
| Bourns SM13117EL / C17468122 | 35 | 13W，36–72V→12V，1:0.5:0.5:0.5，12V 1.08A | 13W 不够，且是 PoE 36–72V 输入 |
| Coilcraft DA2034-ALD / C5354095 | 14 | 10 µH，1:10，12P 21×20.6 mm，电容充电用 | 匝比/用途不对，非 24V/20W 反激 |
| Coilcraft PL300-100L / C37891262 | 29 | 300W 平面变压器，36–72V，287 µH，Lk 0.25 µH，三绕组 1:1:1（双原边串联），SMD-11P 29.4×26.6 mm | 功率等级/尺寸过大，绕组为双原边串联，不是可直接替换的 24V 输入 1:1 件；不优先 |
| Coilcraft FA2924-ALD / C5349062 | 50 | 15W，36–72V→3.3V/4.5A，40 µH，Lk 0.666 µH，1:0.3 | 输出/匝比不匹配，15W |

**说明：** “LCSC 搜索 0 条”指 2026-12-19 用 LCSC 全球站搜索接口查询该 MPN/前缀无结果；不代表原厂没有该型号。`Wurth 750315831` 仅见 JLCPCB 编号 C17519975，LCSC 商品接口无此料，JLC 页面库存为 0。

---

## 7. 备用：立创现货 20–30W 隔离 DC-DC 模块（仅作对照/退路）

| 型号 / LCSC | 库存（12-19） | 单价@1（MOQ 1） | 输入→输出 / 功率 | 封装 | EDA 模型 |
|---|---|---|---|---|---|
| **TDPOWER TURB2424YMD-20WR3 / C5358292** | **217** | **$7.727** | 9–36V → 24V / 0.84A，20W | TH，25.4×25.4 mm | 有 |
| **TDPOWER TURB2424YMD-30WR3 / C5441770** | **746** | **$9.776** | 9–36V → 24V / 1.25A，30W | TH，25.4×25.4 mm | 有 |
| TDPOWER TVRB2424YMD-30WR3 / C5441760 | 58 | $9.804 | 18–36V → 24V / 1.25A，30W | TH，25.4×25.4 mm | 有 |
| EVISUN VRB2424LD-30WR3 / C53454443 | 69 | $14.385 | 18–36V → 24V / 30W | TH，50.8×25.4 mm | 有 |
| YLPTEC URB2424YMD-20WR3 / C5369780 | 283 | $13.417 | 9–36V → 24V / 0.833A，20W | DIP，25.4×25.4 mm | 有 |

- 不推荐 **TVRB2424YMD-20WR3 / C5358284**（库存 35）：输入范围是 **9–18V**，不覆盖 22–26V，容易误选。
- 这些是成品隔离模块，内部含变压器/控制/整流，但外部看不到变压器与整流节点，无法满足“可见变压器 + 整流 + LC”的教学展示；只在离散方案验证失败或进度优先时使用。
- C5441760（TVRB2424YMD-30WR3）为 18–36V 输入、30W、库存 58；如果一定要用旧 v2.0 料号，它仍可用，但库存比 C5441770 少很多，且 C5441770 的 9–36V 输入更宽。

---

## 8. 不确定性与必须实测的项目（诚实清单）

1. **POE40Q-24ED / POE36PR-12ED 在 24V 输入下不是原厂保证的应用点。** 两颗原厂都写明 36–57V / 33–57V PoE 输入；24V、20W 的结论来自本报告按 Lm、Lk、Isat 的估算。原厂可能不书面背书 24V 应用；若项目要求“原厂规格内”，只能选模块或 Mornsun（但后者不在 LCSC）。
2. **POE36PR-12ED 的 250 kHz 额定未在手册/产品页明确**（仅 Lm 在 200 kHz 测试）；用于 250 kHz 属于假设，需实测温升与波形。POE40Q 则明确 250 kHz。
3. **POE40Q 的库存只有 10 只**（截至抓取时）；若需要 5 块以上样板或小批，需向 LCSC 确认补货/整盘交期，或转向 POE36PR（25 只）。库存随时变化。
4. **无 EDA 模型**：两颗 Coilcraft 在 LCSC/JLC 页面都没有现成 EasyEDA symbol/footprint。封装需按 PDF 手工建立，焊盘、极性、9–10/6–7 短接、6–10 串联等必须打样前核对。未在本环境运行 JLCEDA CLI 验证。
5. **高度 14.0 mm**：比 PER1405 的 8 mm 高，需确认 100×100 mm 板的结构/铜柱/外壳限高；焊盘比本体宽（17.7×14.99 mm），布局时要留出。
6. **CCM + 斜率补偿**：D≈0.49–0.60（低压/重载时 >0.5），现有 UC3843 参数不能直接沿用；R_CS 必须改到约 0.27Ω/1W（限流约 3.5A），并加斜率补偿；峰值电流、RCD 钳位、Vds 过冲、环路稳定性都要重新测。
7. **温度与饱和余量**：Isat 3.7A/4.2A 是 25°C 典型值；在 85°C 环境 + 温升下会下降。POE40Q 的 20W 峰值余量约 20–24%，建议把反激输出限制在 20W 并把最终输出定在 16–17W；若环境温度高，按实测降额。
8. **PER1405 的漏感真值未知**：必须 LCR 实测（Lm/Lk，副边短路，100 kHz 与 250 kHz），并让原厂书面确认。LCSC 参数/规格书上的 25 µH（项目文档另称 50 µH max）不可直接用于计算，也不能直接忽略。
9. **模块退路**：C5358292/C5441770 只有“输入 9–36V、输出 24V、20/30W”的 LCSC 简介；具体纹波、隔离耐压、降额、温度范围需下载各自 PDF 核对（本报告未逐页读模块手册）。它们不带可观测的变压器/整流中间节点。

---

## 9. 主要来源

- Coilcraft POExxQ 数据手册（Document 1468，POE40Q/POE51Q，含 Lm/Lk/Isat/引脚图）：<https://www.coilcraft.com/getmedia/71a3c6d3-d040-4587-8bbd-dd1492f81afc/poexxq.pdf>
- Coilcraft POExxQ 产品页（250 kHz、36–57V、36–57V PoE）：<https://www.coilcraft.com/en-us/products/transformers/power-transformers/power-over-ethernet/poexxq/>
- Coilcraft POExxPR 数据手册（Document 1489，POE36PR-12ED 等）：<https://www.coilcraft.com/getmedia/79227eec-85f5-43e8-ac3b-317a4ef02e39/poexxpr.pdf>
- Coilcraft POExxPR 产品页：<https://www.coilcraft.com/en-us/products/transformers/power-transformers/power-over-ethernet/poexxpr/>
- LCSC 商品页：POE40Q-24ED <https://www.lcsc.com/product-detail/C39327599.html>；POE36PR-12ED <https://www.lcsc.com/product-detail/C39773733.html>；PER1405-2412 <https://www.lcsc.com/product-detail/C54443287.html>；PER1405-2424 <https://www.lcsc.com/product-detail/C54443288.html>
- JLCPCB 商品页（POE40Q/POE36PR 库存与 SMT 可贴装）：<https://jlcpcb.com/partdetail/Coilcraft-POE40Q-24ED/C39327599>；<https://jlcpcb.com/partdetail/Coilcraft-POE36PR-12ED/C39773733>
- Mornsun TTURB-20T 数据手册（中文，含 TTURB2424-20T 完整电气表）：<https://www.mornsun.cn/public/uploads/pdf/TTURB-20T.pdf>
- Mornsun TTURB-20T 英文页：<https://www.mornsun-power.com/public/uploads/pdf/CTTURB-20T.pdf>
- Coilcraft YA917x（No-Opto 24W 24V，非 LCSC 对比）：<https://www.coilcraft.com/getmedia/33bb335a-3f19-4a2c-9cd2-ba81d96fdcd5/ya917x.pdf>
- Würth 750315831 数据手册（JLC 库存 0，非 LCSC）：<https://www.we-online.com/components/products/datasheet/750315831.pdf>；JLC 页：<https://jlcpcb.com/partdetail/WurthElektronik-750315831/C17519975>
- TDK/EPCOS B78311P2358A004 数据手册（库存 0）：<https://datasheet.lcsc.com/lcsc/1912111437_TDK-B78311P2358A004_C428934.pdf>
- Pulse HX5149NLT 产品定位（LAN 变压器，PoE 30W 等级）：<https://productfinder.pulseeng.com/productSearch/HX5149NL>
- Pulse PA5000 数据手册（24W，5V 输出）：通过 LCSC C17466490 页面下载；Pulse PA5131/PA3856 数据手册通过 LCSC C17347050 / C17289430 页面下载。
- LCSC 备用模块页：C5358292 <https://www.lcsc.com/product-detail/C5358292.html>；C5441770 <https://www.lcsc.com/product-detail/C5441770.html>；C5441760 <https://www.lcsc.com/product-detail/C5441760.html>；C53454443 <https://www.lcsc.com/product-detail/C53454443.html>；C5369780 <https://www.lcsc.com/product-detail/C5369780.html>
- 项目内部依据：`docs/30-全现货隔离级选型分析.md`、`docs/31-方案A反激隔离级设计与v4.0改动清单.md`、`docs/ECO/ECO-014.md`（PER1405 Lm/Lk 现状、现有 RCD 与 R_CS 参数）。

---

*本报告只做选型调研与手工估算；不替代原厂 FAE 确认、LCR 实测、样机温升/EMI/安规测试。*
