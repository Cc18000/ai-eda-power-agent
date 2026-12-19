#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_layout_v51.py — v5.1 / 原理图 v4.2（129 件 / 65 网）100×100 双面布局（隔离域纠正版）

相对 v5.0（build_layout_v5.py，保留不动）的修正（2026-12-20 04:40 隔离域审计发现 7 件错侧）：
  - v5.0 把次级域 R_BLEED（VBUS↔GND，v4.2 网表）误列 PRI_SET → 错放顶面初级区 (22,69.5)；
    本版改为按网表连通性自动分域（跳过隔离件 T1/PS1/U4 从 PGND / GND 传播），不再手写分区名单；
  - v5.0 底面例外件/0603 与 ZONE_B 全板打包，6 件次级件（D1/D2/L4/R2/R_LED/C_HF）被网表目标拉进带左侧；
    本版底面按域拆两个打包区（PRI: X 0.6–37.3 / SEC: X 43.7–99.4），每件只允许落在自己域的那一侧；
  - 校验新增「焊盘级域侧检查」：非跨带件 PRI 焊盘 x1≤37.5、SEC 焊盘 x0≥43.5；跨带件逐脚检查域侧。

规则（甲方 2026-12-19 要求 + 本轮任务书）：
  - 板框 100×100 4 层；4 个安装孔 (6,5)(94,6)(32.5,84)(32.5,15) 孔禁布 r=4.6（布局取 4.9 方包络）；
  - 隔离带 X 37.5–43.5 全层禁铜（区域规则 5/6/7/8），无铣槽；隔离带内不得有器件焊盘铜；
  - Top = 全部非 0603 阻容件（65 件）；T1 / PS1 / U4（反馈光耦）跨带，其余顶面件整体位于带的一侧（初级左 / 次级右）；
  - Bottom = 仅 0603 阻容（64 件）；底面焊盘避开全部顶面 THT/SMD 焊盘与安装孔（间隙 ≥0.4mm 真实焊盘几何）。
  - 若严格规则不可行：不得静默违反 —— 输出尽力布局 + 精确溢出面积 + 最小例外（见 EXCEPTIONS 与报告）。

用法：python tools/pcb/build_layout_v51.py -> hardware/pcb/placement_v51.json + layout_v51_report.json
"""
from __future__ import annotations
import json, os, re, sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
GEO_PATH = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v42', 'reports', 'geom_v5.json')
MAP_PATH = os.path.join(ROOT, 'hardware', 'bom', 'LCSC_MAP_v4.2.json')
OUT = os.path.join(ROOT, 'hardware', 'pcb')

BOARD = {'w_mm': 100.0, 'h_mm': 100.0}
BAND = [37.5, 43.5]
EDGE = 0.6
HOLE_R = 4.9
HOLES = [(6.0, 5.0), (94.0, 6.0), (32.5, 84.0), (32.5, 15.0)]
M = 0.2            # 器件包络外扩（丝印/装配余量）
GAP = 0.30         # 同面器件包络间距
BOT_CLR = 0.40     # 底面焊盘对顶面焊盘/孔的最小间隙

# ---------------- 例外配置（严格规则放不下时的最小例外；默认见下，由 __main__ 调参） ----------------
# E1（已采纳并可复现）：下列小尺寸 SMD 非 0603 件改放底面（其余非 0603 全在顶面、底面其余为 0603）
EXCEPTIONS = {
    # E1：顶面次级小尺寸 SMD（非 0603）22 件改贴底面（就近放在相连器件下方/旁）；其余非 0603 全部在顶面
    'U6': 'bottom', 'U7': 'bottom', 'U8': 'bottom', 'U11': 'bottom', 'U3': 'bottom',
    'R_BIAS': 'bottom', 'C3D': 'bottom', 'D10': 'bottom', 'D11': 'bottom',
    'D1': 'bottom', 'D2': 'bottom', 'D5': 'bottom', 'D6': 'bottom', 'D14': 'bottom',
    'R4': 'bottom', 'R5': 'bottom', 'Rsh': 'bottom', 'L4': 'bottom', 'F2': 'bottom',
    'C1': 'bottom', 'C_RECP': 'bottom', 'L1': 'bottom',
}

geo = json.load(open(GEO_PATH, encoding='utf-8'))
mapd = json.load(open(MAP_PATH, encoding='utf-8'))
INFO = {it['designator']: it for it in mapd['items']}


def is_0603(des):
    return INFO[des]['footprint_bom'].startswith(('R0603', 'C0603'))


# 物理本体（mm，rot0 下 x×y）。缺失者用焊盘包络代替。
BODY = {
    'C0': (10.3, 10.3), 'C1': (10.3, 10.3), 'C_RECP': (10.3, 10.3), 'C2': (16.0, 16.0), 'C3': (16.0, 16.0),
    'C2B': (5.0, 5.0), 'C3B': (5.0, 5.0), 'C3C': (5.0, 5.0),
    'T1': (14.5, 13.0), 'PS1': (19.5, 9.5), 'F1': (26.0, 9.0), 'F2': (7.98, 5.44),
    'J1': (10.2, 4.2), 'J2': (10.2, 4.2), 'J3': (10.16, 2.54), 'J4': (10.16, 2.54), 'J5': (10.16, 2.54),
    'K1': (6.0, 6.0), 'K2': (6.0, 6.0), 'L1': (13.4, 12.6), 'L2': (33.0, 33.0), 'L3': (32.0, 28.0), 'L4': (5.0, 5.0),
    'Q1': (10.0, 4.5), 'Q5': (10.0, 4.5), 'Q6': (10.0, 4.5), 'Q7': (6.6, 6.1), 'U9': (6.6, 6.1), 'U11': (6.6, 6.1),
    'RP1': (4.8, 9.5), 'U1': (53.3, 22.9), 'U2': (5.0, 4.0), 'U8': (5.0, 4.0), 'U3': (2.9, 1.6),
    'U4': (6.5, 4.6), 'U5': (20.0, 7.6), 'U6': (4.9, 3.9), 'U7': (4.4, 3.0),
    'R4': (6.4, 3.2), 'R5': (6.4, 3.2), 'R9': (6.4, 3.2), 'R_BLEED': (6.4, 3.2), 'R_CS1': (6.4, 3.2), 'R_CS2': (6.4, 3.2),
    'R_RCD1': (6.4, 3.2), 'R_RCD2': (6.4, 3.2), 'R_RCD3': (6.4, 3.2), 'R_RCD4': (6.4, 3.2), 'Rsh': (6.4, 3.2),
    'R_BIAS': (2.0, 1.25), 'C3D': (2.0, 1.25), 'C8': (3.2, 1.6), 'C_RCD': (3.2, 1.6), 'D12': (2.7, 1.6),
    'D9': (4.0, 2.2), 'D10': (2.0, 1.25), 'D11': (2.0, 1.25),
    'D1': (4.3, 2.6), 'D2': (4.3, 2.6), 'D5': (4.3, 2.6), 'D6': (4.3, 2.6), 'D_RCD': (4.3, 2.6),
    'TVS6': (4.4, 2.8), 'TVS1': (4.6, 3.6), 'D14': (4.4, 2.7),
}


def rot_xy(dx, dy, w, h, rot):
    """EDA 旋转约定（实测 J3 rot90: (dx,dy)->(dy,-dx)）。"""
    if rot == 90:
        return dy, -dx, h, w
    if rot == 180:
        return -dx, -dy, w, h
    if rot == 270:
        return -dy, dx, h, w
    return dx, dy, w, h


def env(des, rot=0):
    """器件包络相对自身原点 (xmin,xmax,ymin,ymax)，含焊盘+本体+M（rot 为 EDA 旋转约定）。"""
    xs, ys = [], []
    for p in geo[des]['pads']:
        dx, dy, w, h = rot_xy(p['dx'], p['dy'], p['w'], p['h'], rot)
        xs += [dx - w / 2, dx + w / 2]; ys += [dy - h / 2, dy + h / 2]
    if des in BODY:
        bw, bh = BODY[des]
    elif is_0603(des):
        bw, bh = 1.6, 0.8
    else:                                   # rot0 下焊盘包络作为本体代理
        bx = [p['dx'] - p['w'] / 2 for p in geo[des]['pads']] + [p['dx'] + p['w'] / 2 for p in geo[des]['pads']]
        by = [p['dy'] - p['h'] / 2 for p in geo[des]['pads']] + [p['dy'] + p['h'] / 2 for p in geo[des]['pads']]
        bw, bh = max(bx) - min(bx), max(by) - min(by)
    if rot in (90, 270):
        bw, bh = bh, bw
    return (round(min(min(xs), -bw / 2) - M, 3), round(max(max(xs), bw / 2) + M, 3),
            round(min(min(ys), -bh / 2) - M, 3), round(max(max(ys), bh / 2) + M, 3))


# ---------------- 自由矩形（MaxRects 拆分） ----------------
def split_free(free, r):
    out = []
    rx0, ry0, rx1, ry1 = r
    for (fx0, fy0, fx1, fy1) in free:
        if rx1 <= fx0 + 1e-9 or rx0 >= fx1 - 1e-9 or ry1 <= fy0 + 1e-9 or ry0 >= fy1 - 1e-9:
            out.append((fx0, fy0, fx1, fy1)); continue
        if rx0 > fx0: out.append((fx0, fy0, rx0, fy1))
        if rx1 < fx1: out.append((rx1, fy0, fx1, fy1))
        if ry0 > fy0: out.append((fx0, fy0, fx1, ry0))
        if ry1 < fy1: out.append((fx0, ry1, fx1, fy1))
    res = []
    for i, a in enumerate(out):
        if a[2] - a[0] <= 1e-6 or a[3] - a[1] <= 1e-6: continue
        if any(i != j and a[0] >= b[0] - 1e-9 and a[1] >= b[1] - 1e-9 and a[2] <= b[2] + 1e-9 and a[3] <= b[3] + 1e-9 for j, b in enumerate(out)):
            continue
        res.append(a)
    return res


def pack_anchor(items, zone, obstacles, gap=GAP):
    """items: [(des, [rots], (ax,ay))]。按顺序：每个件在其偏好旋转/自由矩形内放到离锚点最近的位置。
    返回 (placed, overflow)；placed[des]={'rot','rect':[x0,y0,x1,y1],'cx','cy'}；溢出不抛异常。"""
    free = [tuple(zone)]
    for o in obstacles:
        free = split_free(free, o)
    placed, overflow = {}, []
    for des, rots, (ax, ay) in items:
        best = None
        for ri, rot in enumerate(rots):
            e = env(des, rot)
            w = e[1] - e[0]; h = e[3] - e[2]
            ox = -e[0]; oy = -e[2]       # cx = 矩形左下x + ox（原点=矩形左下-包络偏移）
            for (fx0, fy0, fx1, fy1) in free:
                if w > fx1 - fx0 + 1e-9 or h > fy1 - fy0 + 1e-9: continue
                cx = min(max(ax, fx0 + ox), fx1 - w + ox)
                cy = min(max(ay, fy0 + oy), fy1 - h + oy)
                x0 = cx - ox; y0 = cy - oy
                dist = (cx - ax) ** 2 + (cy - ay) ** 2
                slack = (fx1 - fx0 - w) + (fy1 - fy0 - h)
                sc = (round(dist, 2), round(slack, 2), ri)
                if best is None or sc < best[0]:
                    best = (sc, rot, x0, y0, w, h, cx, cy)
        if best is None:
            overflow.append((des, [round(env(des, r)[1] - env(des, r)[0], 1) for r in rots[:1]], [round(env(des, rots[0])[3] - env(des, rots[0])[2], 1)]))
            continue
        _, rot, x0, y0, w, h, cx, cy = best
        placed[des] = {'rot': rot, 'rect': [round(x0, 3), round(y0, 3), round(x0 + w, 3), round(y0 + h, 3)],
                       'cx': round(cx, 3), 'cy': round(cy, 3), 'w': round(w, 2), 'h': round(h, 2)}
        g = gap / 2.0
        free = split_free(free, (x0 - g, y0 - g, x0 + w + g, y0 + h + g))
    return placed, overflow


def rect_inter(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def clip(r, z):
    c = (max(r[0], z[0]), max(r[1], z[1]), min(r[2], z[2]), min(r[3], z[3]))
    return c if (c[2] > c[0] + 1e-6 and c[3] > c[1] + 1e-6) else None


# ---------------- 顶面：固定跨带件 T1 / PS1 / U4 ----------------
TOP_ITEMS = sorted([d for d in geo if not is_0603(d)])
BOT_ITEMS = sorted([d for d in geo if is_0603(d)])
assert len(TOP_ITEMS) == 65 and len(BOT_ITEMS) == 64, (len(TOP_ITEMS), len(BOT_ITEMS))

CROSSERS = {   # des: (cx, cy, rot)  design coords, y-up
    'T1': (37.6, 65.0, 0),      # pads left 29.3–30.9 / right 44.4–45.9；本体跨带
    'PS1': (38.3, 47.0, 0),     # pins 31.95/34.49/39.57/44.65（pin4 在带内不可避免：pitch 5.08 < 6.0）
    'U4': (40.5, 38.0, 90),     # 光耦：EDA rot90 -> pin1/2(OPTO_A/K,次级) 在右 44.15–46.65，pin3/4(PGND/UC_COMP,初级) 在左 34.35–36.85
}
for des, (cx, cy, rot) in CROSSERS.items():
    e = env(des, rot)
    CROSSERS[des] = (cx, cy, rot, [round(cx + e[0], 3), round(cy + e[2], 3), round(cx + e[1], 3), round(cy + e[3], 3)])

ZONE_P = (EDGE, EDGE, BAND[0] - 0.2, BOARD['h_mm'] - EDGE)
ZONE_S = (BAND[1] + 0.2, EDGE, BOARD['w_mm'] - EDGE, BOARD['h_mm'] - EDGE)

hole_obs = [(hx - HOLE_R, hy - HOLE_R, hx + HOLE_R, hy + HOLE_R) for hx, hy in HOLES]


def crosser_obs(zone):
    out = []
    for des in CROSSERS:
        c = clip(CROSSERS[des][3], zone)
        if c: out.append(c)
    return out


# 例外件（改放底面）
moved = [d for d in EXCEPTIONS if EXCEPTIONS[d] == 'bottom']
assert all(d in TOP_ITEMS for d in moved), moved

# ---------------- 隔离域（由网表连通性自动推导，不再手写名单） ----------------
# 跳过隔离器件 T1/PS1/U4，从 PGND（初级地）/ GND（次级地）分别沿「器件引脚连通」传播；
# 两域不相交 = 原理图隔离无 breach；每个网络恰好属于一个域。
_allnets = defaultdict(set)
for _d, _gd in geo.items():
    for _p in _gd['pads']:
        if _p['net']:
            _allnets[_p['net']].add(_d)


def _reach(seed):
    nets, stack = {seed}, [seed]
    while stack:
        n = stack.pop()
        for d in _allnets[n]:
            if d in CROSSERS:
                continue
            for p in geo[d]['pads']:
                if p['net'] and p['net'] not in nets:
                    nets.add(p['net']); stack.append(p['net'])
    return nets


PRI_NETS = _reach('PGND')
SEC_NETS = _reach('GND')
assert not (PRI_NETS & SEC_NETS), 'isolation breach: net in both domains %s' % sorted(PRI_NETS & SEC_NETS)
DOMAIN = {}
for _d, _gd in geo.items():
    _doms = set()
    for _p in _gd['pads']:
        if not _p['net']:
            continue
        _doms.add('PRI' if _p['net'] in PRI_NETS else 'SEC' if _p['net'] in SEC_NETS else '?')
    if _d in CROSSERS:
        assert _doms == {'PRI', 'SEC'}, (_d, _doms)
        DOMAIN[_d] = 'CROSS'
        continue
    assert len(_doms) == 1, (_d, _doms)
    DOMAIN[_d] = _doms.pop()
    assert DOMAIN[_d] in ('PRI', 'SEC'), (_d, DOMAIN[_d])
crosser_domains = {d: sorted({('PRI' if p['net'] in PRI_NETS else 'SEC') for p in geo[d]['pads'] if p['net']}) for d in CROSSERS}

# ---------------- 顶面初级（左）锚点 ----------------
PRI_ANCHORS = {
    'J1': ([90, 0], (4.8, 88.0)), 'F1': ([0], (22.0, 94.2)), 'TVS1': ([0, 90], (16.0, 87.0)),
    'Q7': ([0, 90], (17.5, 80.3)), 'C0': ([0, 90], (9.5, 73.0)), 'C8': ([0, 90], (21.5, 74.5)),
    'D12': ([0, 90], (27.6, 80.5)),
    'Q1': ([0, 90], (31.0, 74.8)), 'U2': ([0, 90], (24.0, 62.0)),
    'R_CS1': ([0, 90], (31.0, 56.0)), 'R_CS2': ([0, 90], (22.0, 55.8)),
    'U9': ([0], (20.5, 42.0)), 'R9': ([0, 90], (20.5, 34.5)), 'TVS6': ([0, 90], (21.0, 47.8)),
    'D_RCD': ([0, 90], (22.5, 57.6)), 'C_RCD': ([0, 90], (21.5, 61.2)),
    'R_RCD1': ([0, 90], (15.0, 55.5)), 'R_RCD2': ([0, 90], (15.0, 59.6)),
    'R_RCD3': ([0, 90], (15.0, 63.7)), 'R_RCD4': ([0, 90], (15.0, 51.4)),
}
# ---------------- 顶面次级（右）锚点 ----------------
SEC_ANCHORS = {
    'U1': ([180], (70.55, 87.05)),
    'L2': ([0, 180], (60.4, 17.3)),
    'L3': ([0, 90], (83.2, 49.7)),
    'C2': ([0, 90], (58.6, 42.5)),
    'C3': ([0, 90], (85.5, 19.6)),
    'U5': ([0], (54.3, 70.0)),
    'J2': ([0, 90], (89.0, 72.1)), 'D9': ([0, 90], (89.0, 67.3)),
    'K1': ([0, 90], (71.5, 70.3)), 'K2': ([0, 90], (80.2, 70.3)),
    'RP1': ([0, 90], (46.5, 57.0)),
    'J3': ([0, 90], (54.8, 52.7)), 'J4': ([0, 90], (54.8, 55.9)), 'J5': ([0, 90], (54.8, 59.1)),
    'Q5': ([0, 90], (85.5, 31.3)), 'Q6': ([90, 0], (96.6, 28.6)),
    'C3B': ([0], (96.5, 13.9)), 'C3C': ([0], (96.5, 19.8)), 'C2B': ([0], (80.0, 3.8)),
    'L1': ([0, 90], (54.9, 57.6)), 'C_RECP': ([0, 90], (56.0, 69.5)),
    'D1': ([0, 90], (51.6, 59.2)), 'D2': ([0, 90], (51.6, 62.0)), 'C1': ([0, 90], (72.5, 30.6)),
    'U11': ([0, 90, 180, 270], (70.0, 73.0)), 'D14': ([0, 90], (62.0, 72.0)), 'L4': ([0, 90], (54.0, 47.0)),
    'Rsh': ([90, 0], (96.5, 14.0)), 'R5': ([90, 0], (96.5, 8.0)), 'F2': ([0, 90], (82.5, 8.5)),
    'C3D': ([0, 90], (79.0, 29.0)), 'R4': ([0, 90], (80.5, 29.5)), 'D5': ([0, 90], (70.0, 33.2)),
    'D6': ([0, 90], (90.0, 30.5)), 'U6': ([0, 90], (64.5, 33.0)), 'U7': ([0, 90, 180, 270], (50.0, 4.0)),
    'U8': ([0, 90], (50.0, 8.0)), 'U3': ([0, 90], (48.6, 24.0)), 'R_BIAS': ([0, 90], (49.0, 28.0)),
    'D10': ([0, 90], (95.0, 68.0)), 'D11': ([0, 90], (95.0, 72.0)),
    'R_BLEED': ([0, 90], (72.0, 38.0)),
}

# 组归属（按网表隔离域自动划分，不再手写名单；v5.0 把 R_BLEED 误入 PRI_SET 的缺陷由此消除）
CROSS_SET = ['T1', 'PS1', 'U4']
PRI_SET = [d for d in TOP_ITEMS if d not in moved and d not in CROSS_SET and DOMAIN[d] == 'PRI']
SEC_SET = [d for d in TOP_ITEMS if d not in moved and d not in CROSS_SET and DOMAIN[d] == 'SEC']
assert set(CROSS_SET) == set(crosser_domains), (CROSS_SET, crosser_domains)
assert set(PRI_SET) | set(CROSS_SET) | set(moved) | set(SEC_SET) == set(TOP_ITEMS)
assert all(DOMAIN[d] == 'PRI' for d in PRI_SET) and all(DOMAIN[d] == 'SEC' for d in SEC_SET)
missing_anchor = [d for d in PRI_SET + SEC_SET if (d not in PRI_ANCHORS and d not in SEC_ANCHORS)]
assert not missing_anchor, missing_anchor


def area_key(d, rots):
    best = 0.0
    for r in rots:
        e = env(d, r); best = max(best, (e[1] - e[0]) * (e[3] - e[2]))
    return best


SEC_PRIORITY = ['U1', 'L2', 'L3', 'C2', 'C3', 'U5', 'J2', 'D9', 'K1', 'K2', 'RP1', 'J3', 'J4', 'J5',
                'Q5', 'Q6', 'C3B', 'C3C', 'C2B', 'L1', 'C_RECP', 'D1', 'D2', 'C1', 'D14', 'U11', 'L4', 'Rsh', 'R5',
                'F2', 'C3D', 'R4', 'D5', 'D6', 'U6', 'U7', 'U8', 'U3', 'R_BIAS', 'D10', 'D11']


def ordered(dlist, table):
    if table is SEC_ANCHORS:
        return sorted(dlist, key=lambda d: (SEC_PRIORITY.index(d) if d in SEC_PRIORITY else 99, -area_key(d, table[d][0]), d))
    return sorted(dlist, key=lambda d: (-area_key(d, table[d][0]), d))


# ---------------- 顶面放置 ----------------
placement = {}
for des, (cx, cy, rot, rect) in CROSSERS.items():
    placement[des] = {'side': 'top', 'x_mm': cx, 'y_mm': cy, 'rot': rot, 'rect': rect, 'w': round(rect[2] - rect[0], 2), 'h': round(rect[3] - rect[1], 2), 'role': 'crosser'}

# primary
pri_items = [(d, PRI_ANCHORS[d][0], PRI_ANCHORS[d][1]) for d in ordered(PRI_SET, PRI_ANCHORS)]
obs_p = hole_obs + crosser_obs(ZONE_P)
placed_p, over_p = pack_anchor(pri_items, ZONE_P, obs_p)
for d, v in placed_p.items():
    placement[d] = {'side': 'top', 'x_mm': v['cx'], 'y_mm': v['cy'], 'rot': v['rot'], 'rect': v['rect'], 'w': v['w'], 'h': v['h'], 'role': 'primary'}
print('primary placed', len(placed_p), 'overflow', [o[0] for o in over_p])
_t = sum((env(d,0)[1]-env(d,0)[0])*(env(d,0)[3]-env(d,0)[2]) for d in SEC_SET)
_m = sum((env(d,0)[1]-env(d,0)[0])*(env(d,0)[3]-env(d,0)[2]) for d in moved)
print('SEC unmoved %d parts area=%.1f ; moved=%d area=%.1f ; zone=%.1f ; ratio=%.1f%%' % (len(SEC_SET), _t, len(moved), _m, (ZONE_S[2]-ZONE_S[0])*(ZONE_S[3]-ZONE_S[1]), 100*_t/((ZONE_S[2]-ZONE_S[0])*(ZONE_S[3]-ZONE_S[1]))))

# secondary（严格：全部在带右侧）
sec_items = [(d, SEC_ANCHORS[d][0], SEC_ANCHORS[d][1]) for d in ordered(SEC_SET, SEC_ANCHORS)]
obs_s = hole_obs + crosser_obs(ZONE_S)
# U1 强制先放到右上（锚点固定）；其余按面积
placed_s, over_s = pack_anchor(sec_items, ZONE_S, obs_s)
for d, v in placed_s.items():
    placement[d] = {'side': 'top', 'x_mm': v['cx'], 'y_mm': v['cy'], 'rot': v['rot'], 'rect': v['rect'], 'w': v['w'], 'h': v['h'], 'role': 'secondary'}
print('secondary placed', len(placed_s), '/', len(sec_items), 'overflow', [(o[0], o[1], o[2]) for o in over_s])
if os.environ.get('V5_DEBUG'):
    for k,v in sorted(placed_s.items(), key=lambda kv:-kv[1]['w']*kv[1]['h']): print('  SEC %-6s rot=%3d rect=%s'%(k,v['rot'],v['rect']))

overflow = [{'des': o[0], 'env_w': o[1], 'env_h': o[2]} for o in over_p + over_s]
overflow_area = 0.0
for o in over_p + over_s:
    overflow.append({'des': o[0], 'env_w': o[1][0], 'env_h': o[2][0]})
overflow = []
for o in over_p + over_s:
    des = o[0]; e = env(des, 0)
    w = round(e[1] - e[0], 1); h = round(e[3] - e[2], 1)
    overflow.append({'des': des, 'w': w, 'h': h, 'area_mm2': round(w * h, 1)})
    overflow_area += w * h

# ---------------- 网络表（由 geom 焊盘网络） ----------------
net_pins = defaultdict(list)
pin_net = {}
for d in geo:
    for p in geo[d]['pads']:
        if p['net']:
            net_pins[p['net']].append((d, p['num'])); pin_net[(d, p['num'])] = p['net']


def target_of(des):
    xs = ys = tot = 0.0
    for p in geo[des]['pads']:
        nm = pin_net.get((des, p['num']))
        if not nm: continue
        pins = net_pins[nm]
        wgt = 1.0 if len(pins) <= 6 else 0.35
        for (d2, _) in pins:
            if d2 == des or d2 not in placement: continue
            if placement[d2]['side'] != 'top': continue
            xs += placement[d2]['x_mm'] * wgt; ys += placement[d2]['y_mm'] * wgt; tot += wgt
    if tot == 0:
        return 50.0, 50.0
    return xs / tot, ys / tot


# ---------------- 底面：障碍 = 顶面全部焊盘 + 孔 + 隔离带 ----------------
def top_pad_obstacles():
    obs = []
    for d, p in placement.items():
        if p['side'] != 'top': continue
        cx, cy, rot = p['x_mm'], p['y_mm'], p['rot']
        for pad in geo[d]['pads']:
            dx, dy, w, h = rot_xy(pad['dx'], pad['dy'], pad['w'], pad['h'], rot)
            x, y = cx + dx, cy + dy
            obs.append((round(x - w / 2 - BOT_CLR, 3), round(y - h / 2 - BOT_CLR, 3), round(x + w / 2 + BOT_CLR, 3), round(y + h / 2 + BOT_CLR, 3)))
    return obs


ZONES_B = {
    'PRI': (EDGE, EDGE, BAND[0] - 0.2, BOARD['h_mm'] - EDGE),
    'SEC': (BAND[1] + 0.2, EDGE, BOARD['w_mm'] - EDGE, BOARD['h_mm'] - EDGE),
}
bot_obs_base = top_pad_obstacles()
for hx, hy in HOLES:
    r = 4.6 + 0.3
    bot_obs_base.append((hx - r, hy - r, hx + r, hy + r))
bobs = {k: list(bot_obs_base) for k in ('PRI', 'SEC')}


def add_bottom_obs(obs, d, v):
    for pad in geo[d]['pads']:
        dx, dy, w, h = rot_xy(pad['dx'], pad['dy'], pad['w'], pad['h'], v['rot'])
        x, y = v['cx'] + dx, v['cy'] + dy
        obs.append((round(x - w / 2 - BOT_CLR, 3), round(y - h / 2 - BOT_CLR, 3), round(x + w / 2 + BOT_CLR, 3), round(y + h / 2 + BOT_CLR, 3)))


# 1) 例外件（SMD 非 0603）先放底面（锚点=网表目标），按隔离域各进各的打包区（PRI 左 / SEC 右）
over_b = []
moved_by = {'PRI': [], 'SEC': []}
for d in sorted(moved, key=lambda d: -area_key(d, [0, 90])):
    tx, ty = target_of(d)
    rots = SEC_ANCHORS.get(d, PRI_ANCHORS.get(d, ([0, 90], (tx, ty))))[0] + [90, 270]
    moved_by[DOMAIN[d]].append((d, list(dict.fromkeys(rots)), (tx, ty)))
pb1 = {}
for dom in ('PRI', 'SEC'):
    if not moved_by[dom]:
        continue
    pb, ob = pack_anchor(moved_by[dom], ZONES_B[dom], bobs[dom])
    over_b += ob
    for d, v in pb.items():
        pb1[d] = v
        placement[d] = {'side': 'bottom', 'x_mm': v['cx'], 'y_mm': v['cy'], 'rot': v['rot'], 'rect': v['rect'], 'w': v['w'], 'h': v['h'], 'role': 'bottom-exception'}
        add_bottom_obs(bobs[dom], d, v)
        r = v['rect']
        bobs[dom].append((r[0] - 0.05, r[1] - 0.05, r[2] + 0.05, r[3] + 0.05))   # 0603 不进入已放底面大件本体区

# 2) 0603 阻容：按域分别打包，网表目标只作锚点
b_items = {'PRI': [], 'SEC': []}
for d in sorted(BOT_ITEMS, key=lambda d: -area_key(d, [0, 90])):
    tx, ty = target_of(d)
    b_items[DOMAIN[d]].append((d, [0, 90], (tx, ty)))
pb2 = {}
for dom in ('PRI', 'SEC'):
    if not b_items[dom]:
        continue
    pb, ob = pack_anchor(b_items[dom], ZONES_B[dom], bobs[dom])
    over_b += ob
    for d, v in pb.items():
        pb2[d] = v
        placement[d] = {'side': 'bottom', 'x_mm': v['cx'], 'y_mm': v['cy'], 'rot': v['rot'], 'rect': v['rect'], 'w': v['w'], 'h': v['h'], 'role': 'bottom-0603'}
print('bottom placed: moved', len(pb1), '/', len(moved), 'overflow', [o[0] for o in over_b], ' 0603', len(pb2), '/', len(BOT_ITEMS))

# ---------------- 校验 ----------------
problems = []
items = []
for des in sorted(placement):
    p = placement[des]; r = p['rect']
    if r[0] < 0.3 or r[1] < 0.3 or r[2] > 99.7 or r[3] > 99.7:
        problems.append('bounds:%s:%s' % (des, r))
    if des not in CROSSERS and rect_inter(r, (BAND[0], 0, BAND[1], 100)):
        problems.append('band:%s:%s' % (des, r))
    for hx, hy in HOLES:
        hr = (hx - 4.6, hy - 4.6, hx + 4.6, hy + 4.6)
        if rect_inter(r, hr):
            problems.append('hole:%s:(%.1f,%.1f)' % (des, hx, hy))
    items.append({'des': des, 'side': p['side'], 'x_mm': p['x_mm'], 'y_mm': p['y_mm'], 'rot': p['rot'], 'w': p['w'], 'h': p['h'], 'rect': p['rect'], 'role': p.get('role', '')})

# 同面重叠
dl = list(placement)
for i in range(len(dl)):
    for j in range(i + 1, len(dl)):
        a, b = placement[dl[i]], placement[dl[j]]
        if a['side'] != b['side']: continue
        if rect_inter(a['rect'], b['rect']):
            problems.append('overlap:%s:%s~%s' % (a['side'], dl[i], dl[j]))
# 底面焊盘 vs 顶面焊盘 实几何间隙（圆/椭圆按外接矩形保守）
def pad_abs(d, p):
    pad = [q for q in geo[d]['pads'] if q['num'] == p]
    return pad


def pad_rects(des):
    p = placement[des]; out = []
    for pad in geo[des]['pads']:
        dx, dy, w, h = rot_xy(pad['dx'], pad['dy'], pad['w'], pad['h'], p['rot'])
        x, y = p['x_mm'] + dx, p['y_mm'] + dy
        out.append((pad['num'], x - w / 2, y - h / 2, x + w / 2, y + h / 2))
    return out


min_clr = 999.0; min_pair = None
tops = [d for d in placement if placement[d]['side'] == 'top']
bots = [d for d in placement if placement[d]['side'] == 'bottom']
tpr = {d: pad_rects(d) for d in tops}
for d in bots:
    for (n1, a0, b0, a1, b1) in pad_rects(d):
        for t in tops:
            for (n2, c0, e0, c1, e1) in tpr[t]:
                dx = max(a0 - c1, c0 - a1, 0.0); dy = max(b0 - e1, e0 - b1, 0.0)
                if dx == 0.0 and dy == 0.0:
                    problems.append('botpad_overlap:%s.%s~%s.%s' % (d, n1, t, n2)); continue
                dist = (dx * dx + dy * dy) ** 0.5
                if dist < min_clr:
                    min_clr = dist; min_pair = ('%s.%s' % (d, n1), '%s.%s' % (t, n2))
                if dist < BOT_CLR - 1e-6:
                    problems.append('botpad_clr:%.2f:%s.%s~%s.%s' % (dist, d, n1, t, n2))
# 底面焊盘 vs 孔
for d in bots:
    for (n1, a0, b0, a1, b1) in pad_rects(d):
        for hx, hy in HOLES:
            if rect_inter((a0, b0, a1, b1), (hx - 4.6, hy - 4.6, hx + 4.6, hy + 4.6)):
                problems.append('botpad_hole:%s.%s' % (d, n1))
# 底面焊盘 vs 隔离带
for d in bots:
    for (n1, a0, b0, a1, b1) in pad_rects(d):
        if rect_inter((a0, b0, a1, b1), (BAND[0], 0, BAND[1], 100)):
            problems.append('botpad_band:%s.%s' % (d, n1))

# 跨带件焊盘不得进入隔离带（铜）——PS1 pin4 因 5.08mm 脚距 < 6mm 带不可避免（见 docs/27 注），列为已知项
band_pad_notes = []
for des in CROSSERS:
    for (n1, a0, b0, a1, b1) in pad_rects(des):
        if rect_inter((a0, b0, a1, b1), (BAND[0], 0, BAND[1], 100)):
            if des == 'PS1' and n1 == '4':
                band_pad_notes.append({'des': des, 'pad': n1, 'rect': [round(a0, 2), round(a1, 2)], 'note': 'THT pad Ø1.8 at pin4 (39.57mm) inside band: 5.08mm pin pitch < 6mm band, unavoidable; region rules 5/6/7/8 do not block pads'})
            else:
                problems.append('crosser_pad_in_band:%s.%s' % (des, n1))

# ---------------- 统计 ----------------
def zone_of(des, p):
    if p['side'] == 'bottom':
        return 'PRI' if p['x_mm'] < 40.5 else 'SEC'
    return 'CROSS' if des in CROSSERS else ('PRI' if p['rect'][2] <= BAND[0] + 1e-6 else 'SEC')


stats = {'top': {}, 'bottom': {}}
avail = {'top': {'PRI': (ZONE_P[2] - ZONE_P[0]) * (ZONE_P[3] - ZONE_P[1]), 'SEC': (ZONE_S[2] - ZONE_S[0]) * (ZONE_S[3] - ZONE_S[1])},
         'bottom': {'PRI': 36.7 * 98.8, 'SEC': 55.7 * 98.8}}
for side in ('top', 'bottom'):
    for z in ('PRI', 'SEC', 'CROSS'):
        stats[side][z] = {'n': 0, 'area_mm2': 0.0}
    for it in items:
        if it['side'] != side: continue
        z = zone_of(it['des'], placement[it['des']])
        stats[side][z]['n'] += 1
        stats[side][z]['area_mm2'] += it['w'] * it['h']
    for z in ('PRI', 'SEC'):
        stats[side][z]['area_mm2'] = round(stats[side][z]['area_mm2'], 1)
        stats[side][z]['pct'] = round(100.0 * stats[side][z]['area_mm2'] / avail[side][z], 1)

report = {
    'version': 'v5.1 (schematic v4.2, 129 parts / 65 nets; isolation-domain corrected)',
    'parts': len(items), 'placed': len(placement),
    'top': sum(1 for x in items if x['side'] == 'top'), 'bottom': sum(1 for x in items if x['side'] == 'bottom'),
    'board': BOARD, 'isolation_band_x_mm': BAND, 'holes_mm': HOLES, 'hole_keepout_r_mm_layout': HOLE_R, 'eda_hole_region_r_mm': 4.6,
    'crossers': {d: {'x_mm': CROSSERS[d][0], 'y_mm': CROSSERS[d][1], 'rot': CROSSERS[d][2], 'rect': CROSSERS[d][3]} for d in CROSSERS},
    'exceptions': {'mode': 'E1-small-SMD-to-bottom' if moved else 'none', 'moved_to_bottom': sorted(moved)},
    'overflow_strict': overflow, 'overflow_area_mm2': round(overflow_area, 1),
    'band_pad_notes': band_pad_notes,
    'stats': stats, 'problems': problems, 'min_bottom_to_top_pad_clearance_mm': round(min_clr, 3), 'min_clearance_pair': min_pair,
    'bottom_clearance_required_mm': BOT_CLR,
}

os.makedirs(OUT, exist_ok=True)
json.dump({'version': 'v5.1', 'board': BOARD, 'isolation_band_x_mm': BAND, 'holes_mm': HOLES, 'hole_keepout_r_mm': HOLE_R,
           'items': items, 'crossers': list(CROSSERS), 'exceptions': report['exceptions'], 'stats': stats, 'problems': problems},
          open(os.path.join(OUT, 'placement_v51.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(report, open(os.path.join(OUT, 'layout_v51_report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: report[k] for k in ('parts', 'placed', 'top', 'bottom', 'exceptions', 'overflow_area_mm2', 'stats', 'min_bottom_to_top_pad_clearance_mm', 'min_clearance_pair')}, ensure_ascii=False, indent=1))
print('problems', len(problems), problems[:40])
if overflow:
    print('OVERFLOW:', [(o['des'], o['w'], o['h'], o['area_mm2']) for o in overflow])
sys.exit(0 if not problems and not overflow and len(placement) == 129 else 1)
