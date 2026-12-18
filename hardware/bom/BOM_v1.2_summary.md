# BOM v1.2 摘要（含 ECO-001 已生效变更）

- 文件：`hardware/bom/BOM_v1.2.csv`（76 行）；自检：**PASS**（明确位号 65 个）
- 依据：docs/11 + `docs/ECO/ECO-001.md`（E1 IR2110、E4 SMAJ33A×4、E5 R4=22k、E7 10nF、E10 新增料、E11 NTC+Q8/Q9）
- 注意：立创编号为 2026-12-18 检索值，**下单前必须以商城实时库存/规格复核**；无编号项按型号检索（不臆造编号）。

| 类别 | 行数 | 数量 |
|---|---|---|
| IC/模块 | 11 | 12 |
| MOSFET | 6 | 9 |
| 二极管 | 5 | 11 |
| 保护 | 5 | 8 |
| 磁元件 | 5 | 5 |
| 电容 | 11 | 14 |
| 采样/精密 | 12 | 18 |
| 通用阻容(KIT) | 12 | 74 |
| 接口/结构 | 7 | 27 |
| 结构 | 1 | 1 |
| PCB | 1 | 5 |

## 自检项

- [x] U5 is IR2110 (E1)
- [x] U2,U3 only IR2104 x2
- [x] SMAJ33A x4 (E4)
- [x] R4 22k/1W (E5)
- [x] C2/C3 100V not 63V
- [x] sampling filter 10nF (E7)
- [x] Q8 + NTC precharge (E11)
- [x] L1/L2/L3 tightened DCR (E6)

## 提示

- IC without LCSC: U9 78M12（TO-252）
- IC without LCSC: U10 78M05（TO-252）
- IC without LCSC: U11 78M05（TO-252）
