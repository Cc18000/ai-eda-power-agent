#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_layout_v20.py — v2.0 / ECO-012 100×100 双面布局（顶面 44 件大件；底面 44 件 0603 阻容）

规则（甲方 2026-12-19 要求）：
  - 顶层只放非 0603 阻容的全部器件（44 件：M1/U1/L2/L3/C0/C1/C2/C3/Q5/Q6/F1/F2/... 含 IC/接口/按键/LED/大阻容）；
  - 底层只放 0603 电阻/电容（44 件，按功能区就近放置）；
  - 板框 100×100 4 层；隔离带 X 37.5–43.5 全层无铜（只禁铜）；无铣槽；孔 (6,5)(94,6)(32.5,84)(32.5,15) r=4.6 禁布。
"""
from __future__ import annotations
import json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
GEO = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v20', 'reports', 'geom_v20.json')
MAP = os.path.join(ROOT, 'hardware', 'bom', 'LCSC_MAP_v2.0.json')
OUT = os.path.join(ROOT, 'hardware', 'pcb')
BOARD = {'w_mm': 100.0, 'h_mm': 100.0}
BAND = [37.5, 43.5]
EDGE = 0.6
HOLE_R = 4.9            # 孔禁布半径（4.6 + 0.3 余量）
HOLES = [(6.0, 5.0), (94.0, 6.0), (32.5, 84.0), (32.5, 15.0)]
GAP = 0.35

geo = json.load(open(GEO, encoding='utf-8'))
mapd = json.load(open(MAP, encoding='utf-8'))
INFO = {it['designator']: it for it in mapd['items']}

# 物理体尺寸（mm，rot 0；比焊盘包络大者取本体 + 0.4 余量）
BODY = {
    'M1': (25.4, 25.4), 'L2': (33.0, 15.6), 'L3': (32.0, 28.0), 'C2': (16.0, 16.0), 'C3': (16.0, 16.0),
    'C0': (10.3, 10.3), 'C1': (10.3, 10.3), 'U1': (53.3, 22.9), 'F1': (26.0, 9.0), 'L4': (5.4, 5.4),
    'F2': (8.0, 5.4), 'Q5': (10.4, 4.8), 'Q6': (10.4, 4.8), 'Q7': (6.8, 6.2), 'U11': (6.8, 6.2),
    'U5': (20.3, 7.8), 'PS1': (19.5, 9.5), 'C2B': (5.2, 5.2), 'C3B': (5.2, 5.2), 'C3C': (5.2, 5.2),
}


def pad_bbox(des):
    ps = geo[des]['pads']
    xs, ys = [], []
    for p in ps:
        xs += [p['dx'] - p['w'] / 2, p['dx'] + p['w'] / 2]
        ys += [p['dy'] - p['h'] / 2, p['dy'] + p['h'] / 2]
    return min(xs), min(ys), max(xs), max(ys)


def env_of(des):
    x0, y0, x1, y1 = pad_bbox(des)
    bw, bh = BODY.get(des, (x1 - x0, y1 - y0))
    hw = max(abs(x0), abs(x1), bw / 2.0) + 0.2
    hh = max(abs(y0), abs(y1), bh / 2.0) + 0.2
    return round(2 * hw, 2), round(2 * hh, 2)


def is_0603_passive(des):
    fp = INFO[des]['footprint_bom']
    return fp.startswith(('R0603', 'C0603'))


# ---------------- MaxRects 自由矩形打包 ----------------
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


def pack(parts, zone, obstacles, allow_rot=True, gap=GAP, mode='bssf'):
    """parts: list of (des, w, h). 返回 {des: (cx, cy, rot, w, h)}, 失败抛异常。"""
    free = [(zone[0], zone[1], zone[2], zone[3])]
    for (ox0, oy0, ox1, oy1) in obstacles:
        free = split_free(free, (ox0, oy0, ox1, oy1))
    order = sorted(parts, key=lambda t: (-max(t[1], t[2]), -(t[1] * t[2]), t[0]))
    placed = {}
    for des, w, h in order:
        best = None
        for rot, (ww, hh) in ((0, (w, h)),) + (((90, (h, w)),) if allow_rot else ()):
            for i, (fx0, fy0, fx1, fy1) in enumerate(free):
                if ww <= fx1 - fx0 + 1e-9 and hh <= fy1 - fy0 + 1e-9:
                    left = (fx1 - fx0) - ww; down = (fy1 - fy0) - hh
                    short = min(left, down); long_ = max(left, down)
                    # 贴近左下/偏好靠上？使用 bssf + 少量位置惩罚（贴边）
                    score = (short, long_, fy0 + hh)
                    if best is None or score < best[0]:
                        best = (score, i, fx0, fy0, ww, hh, rot)
        if best is None:
            raise RuntimeError('pack failed: %s %.1fx%.1f' % (des, w, h))
        _, i, px, py, ww, hh, rot = best
        r = (px, py, px + ww, py + hh)
        placed[des] = {'x': round(px + ww / 2, 2), 'y': round(py + hh / 2, 2), 'rot': rot, 'w': ww, 'h': hh,
                       'rect': [round(px, 2), round(py, 2), round(px + ww, 2), round(py + hh, 2)]}
        # 放置后膨胀 gap/2 拆自由矩形（避免相邻贴死）
        g = gap / 2.0
        free = split_free(free, (px - g, py - g, px + ww + g, py + hh + g))
    return placed


# ---------------- 分类与初始放置 ----------------
all_des = sorted(geo)
small = [d for d in all_des if is_0603_passive(d)]
big = [d for d in all_des if d not in small]
assert len(big) == 44 and len(small) == 44, (len(big), len(small))

PRIMARY_BIG = ['J1', 'F1', 'TVS1', 'Q7', 'D12', 'C0', 'C8']
FIXED_TOP = {
    'M1': (40.5, 62.0, 0),     # 隔离模块跨带（初级脚 x=30.34 / 次级脚 x=50.66）
    'PS1': (40.5, 34.0, 0),    # 辅助隔离电源跨带（初级脚 34.15/36.69，次级 41.77/46.85）
}
assert set(PRIMARY_BIG) | set(FIXED_TOP) <= set(big)
SEC_BIG = [d for d in big if d not in PRIMARY_BIG and d not in FIXED_TOP]

# 顶面分区（x 方向严格避开隔离带 37.5–43.5）
ZONE_P = (EDGE, EDGE, BAND[0] - 0.2, BOARD['h_mm'] - EDGE)
ZONE_S = (BAND[1] + 0.2, EDGE, BOARD['w_mm'] - EDGE, BOARD['h_mm'] - EDGE)


def hole_rects():
    return [(hx - HOLE_R, hy - HOLE_R, hx + HOLE_R, hy + HOLE_R) for hx, hy in HOLES]


def rect_inter(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


placement = {}
top_rects = {}
for des, (cx, cy, rot) in FIXED_TOP.items():
    w, h = env_of(des)
    if rot in (90, 270): w, h = h, w
    r = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    placement[des] = {'side': 'top', 'x': cx, 'y': cy, 'rot': rot, 'rect': [round(v, 2) for v in r], 'w': w, 'h': h}
    top_rects[des] = r

# primary top
obs_p = hole_rects() + [top_rects[d] for d in FIXED_TOP]
placed_p = pack([(d, *env_of(d)) for d in PRIMARY_BIG], ZONE_P, obs_p)
for d, v in placed_p.items():
    placement[d] = {'side': 'top', **{k: v[k] for k in ('x', 'y', 'rot', 'rect', 'w', 'h')}}
    top_rects[d] = tuple(v['rect'])

# secondary top：障碍 = 孔 + 跨带件伸入次级的包络 + 已固定次级件
obs_s = hole_rects()
for d in ('M1', 'PS1'):
    r = top_rects[d]
    inter = (max(r[0], ZONE_S[0] - 1), max(r[1], ZONE_S[1] - 1), min(r[2], ZONE_S[2] + 1), min(r[3], ZONE_S[3] + 1))
    if rect_inter(inter, ZONE_S):
        obs_s.append((inter[0] - GAP, inter[1] - GAP, inter[2] + GAP, inter[3] + GAP))
try:
    placed_s = pack([(d, *env_of(d)) for d in SEC_BIG], ZONE_S, obs_s)
except RuntimeError as e:
    print('SECONDARY PACK FAIL:', e)
    # 逐步放宽：gap 降为 0.2 再试
    placed_s = pack([(d, *env_of(d)) for d in SEC_BIG], ZONE_S, obs_s, gap=0.2)
for d, v in placed_s.items():
    placement[d] = {'side': 'top', **{k: v[k] for k in ('x', 'y', 'rot', 'rect', 'w', 'h')}}
    top_rects[d] = tuple(v['rect'])
print('top packed', len(placement))

# ---------------- 底面 0603 阻容（按网络就近：目标 = 相连顶面器件位置质心） ----------------
import re

NETLIST = os.path.join(ROOT, 'hardware', 'eda', 'main_power_v20', 'Netlist_main_power.net')
net_txt = open(NETLIST, encoding='utf-8').read()
pin_net = {}
net_pins = {}
for block in re.findall(r"\(\r?\n(.*?)\r?\n\)", net_txt, flags=re.S):
    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
    if not lines: continue
    nm, pins = lines[0], []
    for ln in lines[1:]:
        mm = re.match(r"^([A-Za-z0-9_]+)-(\d+)\s", ln)
        if mm:
            pins.append((mm.group(1), mm.group(2)))
            pin_net[(mm.group(1), mm.group(2))] = nm
    net_pins[nm] = pins


def top_xy(des):
    return placement[des]['x'], placement[des]['y']


def target_of(des):
    xs, ys, n = 0.0, 0.0, 0
    for p in geo[des]['pads']:
        nm = pin_net.get((des, p['num']))
        if not nm: continue
        for (d2, pn2) in net_pins[nm]:
            if d2 == des or d2 not in placement: continue
            if placement[d2]['side'] != 'top': continue
            x2, y2 = top_xy(d2)
            wgt = 1.0 if len(net_pins[nm]) <= 6 else 0.4
            xs += x2 * wgt; ys += y2 * wgt; n += wgt
    if n == 0:
        return 50.0, 50.0
    return xs / n, ys / n


THT_OBST = []


def tht_pad_obstacles(des_list):
    obs = []
    for d in des_list:
        cx, cy = placement[d]['x'], placement[d]['y']
        rot = placement[d]['rot']
        for p in geo[d]['pads']:
            if not p.get('hole'): continue
            dx, dy = p['dx'], p['dy']
            if rot == 90: dx, dy = -dy, dx
            elif rot == 180: dx, dy = -dx, -dy
            elif rot == 270: dx, dy = dy, -dx
            px, py = cx + dx, cy + dy
            r = max(p['w'], p['h']) / 2.0 + 0.5
            obs.append((round(px - r, 2), round(py - r, 2), round(px + r, 2), round(py + r, 2)))
    return obs


def pack_near(parts, obstacles, gap=0.25, zone=(0.5, 0.5, 99.5, 99.5)):
    """按目标点就近放置：每次在所有自由矩形中选离目标最近的可行位置（center 距离），允许 0/90 旋转。"""
    free = [zone]
    for o in obstacles:
        free = split_free(free, o)
    placed = {}
    # 先放远离障碍/连接复杂的小件（按面积降序）
    for des, w, h, tx, ty in sorted(parts, key=lambda t: -(t[1] * t[2])):
        best = None
        for rot, (ww, hh) in ((0, (w, h)), (90, (h, w))):
            for i, (fx0, fy0, fx1, fy1) in enumerate(free):
                if ww > fx1 - fx0 + 1e-9 or hh > fy1 - fy0 + 1e-9: continue
                cx = min(max(tx, fx0 + ww / 2), fx1 - ww / 2)
                cy = min(max(ty, fy0 + hh / 2), fy1 - hh / 2)
                dist = (cx - tx) ** 2 + (cy - ty) ** 2
                sc = (round(dist, 2), abs(cy - ty), rot)
                if best is None or sc < best[0]:
                    best = (sc, fx0, fy0, ww, hh, rot, cx, cy)
        if best is None:
            raise RuntimeError('bottom pack failed: %s' % des)
        _, fx0, fy0, ww, hh, rot, cx, cy = best
        # 放到自由矩形左下角（而不是居中在 clamped 点）：选自由矩形内离目标最近的角落位置
        px = min(max(tx - ww / 2, fx0), fx0 + (fx1_ - fx0) - ww) if False else None
        # 取自由矩形内最近角点
        best_pos = None
        for (qxx, qyy) in ((fx0, fy0), (fx0, fy1 - hh), (fx1_ - ww, fy0), (fx1_ - ww, fy1 - hh)):
            pass
        # simpler: use clamped center computed above within this rect
        px = min(max(cx - ww / 2, fx0), fx1_ - ww)
        py = min(max(cy - hh / 2, fy0), fy1 - hh)
        r = (px, py, px + ww, py + hh)
        placed[des] = {'x': round(px + ww / 2, 2), 'y': round(py + hh / 2, 2), 'rot': rot, 'w': ww, 'h': hh,
                       'rect': [round(px, 2), round(py, 2), round(px + ww, 2), round(py + hh, 2)], 'target': [round(tx, 1), round(ty, 1)]}
        free = split_free(free, (px - gap, py - gap, px + ww + gap, py + hh + gap))
    return placed


# 修正 pack_near 内部变量引用（用显式循环版本替换，避免上面占位逻辑）
def pack_near(parts, obstacles, gap=0.25, zone=(0.5, 0.5, 99.5, 99.5)):
    free = [zone]
    for o in obstacles:
        free = split_free(free, o)
    placed = {}
    for des, w, h, tx, ty in sorted(parts, key=lambda t: -(t[1] * t[2])):
        best = None
        for rot, (ww, hh) in ((0, (w, h)), (90, (h, w))):
            for i, (fx0, fy0, fx1, fy1) in enumerate(free):
                if ww > fx1 - fx0 + 1e-9 or hh > fy1 - fy0 + 1e-9: continue
                px = min(max(tx - ww / 2, fx0), fx1 - ww)
                py = min(max(ty - hh / 2, fy0), fy1 - hh)
                ccx, ccy = px + ww / 2, py + hh / 2
                dist = (ccx - tx) ** 2 + (ccy - ty) ** 2
                sc = (round(dist, 2), rot, round(py, 2), round(px, 2))
                if best is None or sc < best[0]:
                    best = (sc, px, py, ww, hh, rot)
        if best is None:
            raise RuntimeError('bottom pack failed: %s' % des)
        _, px, py, ww, hh, rot = best
        r = (round(px, 2), round(py, 2), round(px + ww, 2), round(py + hh, 2))
        placed[des] = {'x': round(px + ww / 2, 2), 'y': round(py + hh / 2, 2), 'rot': rot, 'w': ww, 'h': hh, 'rect': list(r),
                       'target': [round(tx, 1), round(ty, 1)]}
        free = split_free(free, (px - gap, py - gap, px + ww + gap, py + hh + gap))
    return placed


def clip_obs(obs, zone):
    out = []
    for o in obs:
        c = (max(o[0], zone[0]), max(o[1], zone[1]), min(o[2], zone[2]), min(o[3], zone[3]))
        if c[2] - c[0] > 0.05 and c[3] - c[1] > 0.05: out.append(c)
    return out


bottom_obs = []
for hx, hy in HOLES:
    bottom_obs.append((hx - HOLE_R, hy - HOLE_R, hx + HOLE_R, hy + HOLE_R))
bottom_obs += tht_pad_obstacles([d for d in placement if placement[d]['side'] == 'top'])
# 隔离带禁止铺/放小件跨越：带内不放（保持带全层无铜）
bottom_obs.append((BAND[0] - 0.1, 0.0, BAND[1] + 0.1, 100.0))
parts_b = []
for des in small:
    w, h = env_of(des)
    tx, ty = target_of(des)
    parts_b.append((des, w, h, tx, ty))
pb = pack_near(parts_b, clip_obs(bottom_obs, (0.5, 0.5, 99.5, 99.5)))
for d, v in pb.items():
    placement[d] = {'side': 'bottom', **{k: v[k] for k in ('x', 'y', 'rot', 'rect', 'w', 'h')}, 'target': v.get('target')}
print('bottom packed', len(pb))

# ---------------- 校验 ----------------
problems = []
items = []
for des in sorted(placement):
    p = placement[des]
    r = p['rect']
    if r[0] < 0.3 or r[1] < 0.3 or r[2] > 99.7 or r[3] > 99.7:
        problems.append('bounds:%s:%s' % (des, r))
    if p['side'] == 'top' and des not in ('M1', 'PS1'):
        if r[0] < BAND[1] and r[2] > BAND[0]:
            problems.append('band:%s:%s' % (des, r))
    if p['side'] == 'bottom':
        if rect_inter(r, (BAND[0], 0, BAND[1], 100)):
            problems.append('bandB:%s:%s' % (des, r))
    for hx, hy in HOLES:
        # 孔禁布区与包络相交检查（圆角近似：方形 r=4.6）
        hr = (hx - 4.6, hy - 4.6, hx + 4.6, hy + 4.6)
        if rect_inter(r, hr):
            problems.append('hole:%s:(%.1f,%.1f)' % (des, hx, hy))
    items.append({'des': des, 'side': p['side'], 'x_mm': p['x'], 'y_mm': p['y'], 'rot': p['rot'],
                  'w': p['w'], 'h': p['h'], 'rect': p['rect']})

des_list = list(placement)
for i in range(len(des_list)):
    for j in range(i + 1, len(des_list)):
        a, b = placement[des_list[i]], placement[des_list[j]]
        if a['side'] != b['side']:
            continue
        if rect_inter(a['rect'], b['rect']):
            problems.append('overlap:%s:%s~%s' % (a['side'], des_list[i], des_list[j]))

def area_stats(side):
    by_zone = {'PRI': [0, 0], 'SEC': [0, 0]}
    for d in des_list:
        p = placement[d]
        if p['side'] != side: continue
        z = 'PRI' if p['x'] < 40.5 else 'SEC'
        a = p['w'] * p['h']
        by_zone[z][0] += a; by_zone[z][1] += 1
    return by_zone

stats = {'top': area_stats('top'), 'bottom': area_stats('bottom')}
avail = {'PRI': 37.0 * 98.8, 'SEC': 55.6 * 98.8}
for side in ('top', 'bottom'):
    for z in ('PRI', 'SEC'):
        a, n = stats[side][z]
        stats[side][z] = {'n': n, 'area_mm2': round(a, 1), 'pct': round(100.0 * a / avail[z], 1)}

report = {
    'version': 'v2.0/ECO-012', 'parts': len(items), 'top': sum(1 for x in items if x['side'] == 'top'),
    'bottom': sum(1 for x in items if x['side'] == 'bottom'),
    'board': BOARD, 'isolation_band_x_mm': BAND, 'holes_mm': HOLES, 'hole_keepout_r_mm': HOLE_R,
    'stats': stats, 'problems': problems,
}
out = {
    'version': 'v2.0', 'board': BOARD, 'isolation_band_x_mm': BAND, 'holes_mm': HOLES,
    'hole_keepout_r_mm': HOLE_R, 'items': items, 'stats': stats, 'problems': problems,
}
os.makedirs(OUT, exist_ok=True)
json.dump(out, open(os.path.join(OUT, 'placement_v20.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(report, open(os.path.join(OUT, 'layout_v20_report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(report, ensure_ascii=False, indent=1))
sys.exit(0 if not problems else 1)
