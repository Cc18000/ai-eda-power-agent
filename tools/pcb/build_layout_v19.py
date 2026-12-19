#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_layout_v19.py — v1.9 / ECO-011 100×100 双面布局（顶面只放大件，其余到底面；焊盘级避让）

改动（相对 v1.8 布局 v1，ECO-010）：
  - 顶层只放高大器件：PRI F1/J1/C0/Q1–Q4/C_DC1/C_DC2；BAND T1/PS1；SEC U1/L2/L3/C2/Q5/Q6/J2；U5 藏于 U1 排母窗内
  - 底层放其余全部：大件 L1/C3/C1/NTC1/U4/RP1 + 所有 0805/SOIC/TO-252/SMA 等
  - 缺陷修复：PS1↔Q5 干涉消除；底面 SMD/插件焊盘避让顶面 THT 焊盘/孔（清掉 v1 的 37 条 Clearance）
  - 取消 2mm 贯穿铣槽引导线（保留 6mm 隔离带禁布）；隔离带区域只禁铜（填充/导线/铺铜/内电层），不禁元件（T1/U4/PS1 白名单由布局保证）
输出：footprint_lock_v19.json / placement_v19.json / layout_v19_report.json
"""
import copy, json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'hardware', 'pcb')
BOARD = {'w_mm': 100.0, 'h_mm': 100.0}
BAND = [37.5, 43.5]
EDGE = 0.5
HOLE_R = 4.6
HOLES = [(6.0, 5.0), (94.0, 6.0), (32.5, 84.0), (32.5, 15.0)]
CLR = 0.40          # pad obstacle inflation (mm)
TAPER = 0.40        # packing gap between parts (mm)

def load_lock():
    d = json.load(open(os.path.join(OUT, 'footprint_lock_v16.json'), encoding='utf-8'))
    items = [it for it in d['items'] if it.get('counted', True)]
    by = {it['des']: it for it in items}
    for k in ('Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6'):
        by[k]['env_mm'] = [12.0, 7.5]; by[k]['h_mm'] = 10.5
    for k in ('L2', 'L3', 'T1'):
        by[k]['env_mm'] = [35.0, 27.0]
    by['L2']['h_mm'] = 20.0; by['L3']['h_mm'] = 20.0; by['T1']['h_mm'] = 18.0
    for k in ('Q7', 'Q8', 'U9', 'U10', 'U11'):
        by[k]['env_mm'] = [13.6, 8.2]   # TO-252 大焊盘（tab 6.2×5.8）伸出旧包络，放宽包络
    if 'D14' not in by:
        d14 = copy.deepcopy(by['D1']); d14.update(des='D14', mount='SMD', kat='二极管',
            value='SS36（5V 防倒灌 D14，SMA，ECO-010）', env_mm=[7.7, 3.4], h_mm=2.6, zone='SEC')
        items.append(d14); by['D14'] = d14
    else:
        by['D14']['env_mm'] = [7.7, 3.4]; by['D14']['h_mm'] = 2.6; by['D14']['mount'] = 'SMD'; by['D14']['zone'] = 'SEC'
    return items, by

def rect_of(cx, cy, rot, env):
    w, h = (env[1], env[0]) if rot in (90, 270) else (env[0], env[1])
    return [cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0]

def center_of(r): return ((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)

# ---------------- TOP fixed (tall / big) ----------------
# des: (cx, cy, rot, pad list or None, pad_r)
THT_TOP = {
 'F1':  (14.4, 94.0, 0, [(-6.0, 0), (6.0, 0)], 1.0),
 'J1':  (5.13, 81.16, 90, [(0, -2.54), (0, 2.54)], 1.5),
 'Q1':  (4.75, 65.5, 90, [(0, -2.54), (0, 0), (0, 2.54)], 1.3),
 'Q2':  (12.65, 65.5, 90, [(0, -2.54), (0, 0), (0, 2.54)], 1.3),
 'Q3':  (4.75, 53.0, 90, [(0, -2.54), (0, 0), (0, 2.54)], 1.3),
 'Q4':  (12.65, 53.0, 90, [(0, -2.54), (0, 0), (0, 2.54)], 1.3),
 'C_DC1': (15.5, 33.95, 0, [(-7.5, 0), (7.5, 0)], 1.0),
 'C_DC2': (15.5, 42.05, 0, [(-7.5, 0), (7.5, 0)], 1.0),
 'T1':  (40.5, 60.0, 0, [(-5, -5.5), (0, -5.5), (5, -5.5), (-5, 5.5), (0, 5.5), (5, 5.5)], 0.85),
 'PS1': (40.5, 26.0, 0, [(-6.35, 0), (-3.81, 0), (1.27, 0), (6.35, 0)], 0.9),
 'U1':  (72.45, 87.6, 180, [(-24.13 + i * 2.54, s * 7.62) for s in (-1, 1) for i in range(20)], 0.8),
 'L2':  (81.5, 61.3, 0, [(-13.45, 0), (13.45, 0)], 1.25),
 'L3':  (68.8, 14.0, 0, [(-7.25, 0), (7.25, 0)], 0.94),
 'C2':  (59.8, 37.1, 0, [(-3.75, 0), (3.75, 0)], 1.1),
 'Q5':  (92.8, 29.25, 0, [(-2.54, 0), (0, 0), (2.54, 0)], 1.3),
 'Q6':  (92.8, 37.55, 0, [(-2.54, 0), (0, 0), (2.54, 0)], 1.3),
 'J2':  (94.87, 18.15, 90, [(0, -2.54), (0, 2.54)], 1.5),
 'U5':  (57.0, 87.0, 0, [(x, y) for y in (-3.81, 3.81) for x in (-7.62, -5.08, -2.54, 0, 2.54, 5.08, 7.62)], 0.8),
}
TOP_SMD = {
 'C0': (19.0, 81.55, 0),
}
# ---------------- BOTTOM fixed (large / special) ----------------
BOT_FIXED = {
 'L1':   (73.0, 43.8, 0),
 'C3':   (87.5, 19.8, 0),
 'C1':   (51.2, 7.55, 0),
 'NTC1': (53.15, 19.4, 0),
 'U4':   (40.5, 10.0, 0),
}
# ---------------- bottom regions & part assignment ----------------
REGIONS = {
 'P1': [0.5, 70.5, 37.3, 99.3],
 'P2': [0.5, 29.8, 37.3, 70.2],
 'S_WIN': [45.6, 76.2, 99.2, 99.2],
 'S_RECT': [44.0, 28.5, 57.8, 75.5],
 'S_CTRL': [58.0, 58.8, 99.2, 75.9],
 'S_MAIN': [65.6, 0.5, 99.2, 27.6],
 'S_RIGHT': [88.4, 28.5, 99.2, 58.4],
}
ASSIGN = {
 'P1': ['TVS1', 'C0B', 'C8', 'D12', 'RQ7G', 'Q7', 'U9', 'U10', 'R9', 'TVS6',
        'C_A1', 'C_A2', 'C_A3', 'C_A4', 'C_A5', 'C_A6', 'C_A7'],
 'P2': ['U2', 'U3', 'RIN1', 'RIN2', 'RSD1', 'RSD2', 'RG1', 'RG2', 'RG3', 'RG4',
        'RGS1', 'RGS2', 'RGS3', 'RGS4', 'C4', 'C5', 'D7', 'D8', 'R_DC',
        'TVS2', 'TVS3', 'TVS4', 'TVS5'],
 'S_WIN': ['J3', 'J4', 'J5', 'C_D1', 'C_D2', 'C_D3', 'C_A8', 'C_A10', 'C_A12',
           'C31', 'C32', 'C33', 'C34', 'RS1', 'RS4', 'C_DEC_U5', 'R6', 'R7', 'R8', 'RBP1', 'R1', 'R2', 'R3'],
 'S_RECT': ['D1', 'D2', 'D3', 'D4', 'C_A11', 'C3D', 'C6', 'R4', 'R5', 'C2B', 'C3B', 'C3C', 'Q8', 'D14'],
 'S_CTRL': ['U6', 'U7', 'U8', 'C_DEC_U6', 'C_DEC_U7', 'C_DEC_U8', 'C_OCP', 'R_OCP', 'C_BKIN',
            'R10', 'R11', 'C7', 'U11', 'L4', 'K1', 'K2'],
 'S_MAIN': ['D5', 'D6', 'D9', 'Q9', 'D13', 'RQ8GS', 'RQ9G', 'RQ9PD', 'RS2', 'RS3',
            'RIN3', 'RSD3', 'RG5', 'RG6', 'RGS5', 'RGS6', 'F2', 'Rsh'],
 'S_RIGHT': ['RP1', 'D10', 'D11', 'RL10', 'RL11'],
}

def sub_free(free, r):
    rx0, ry0, rx1, ry1 = r
    out = []
    for (fx, fy, fw, fh) in free:
        x0, y0, x1, y1 = fx, fy, fx + fw, fy + fh
        if rx1 <= x0 or rx0 >= x1 or ry1 <= y0 or ry0 >= y1:
            out.append((fx, fy, fw, fh)); continue
        if rx0 > x0: out.append((x0, y0, rx0 - x0, y1 - y0))
        if rx1 < x1: out.append((rx1, y0, x1 - rx1, y1 - y0))
        if ry0 > y0: out.append((x0, y0, x1 - x0, ry0 - y0))
        if ry1 < y1: out.append((x0, ry1, x1 - x0, y1 - ry1))
    res = []
    for i, a in enumerate(out):
        if a[2] <= 1e-6 or a[3] <= 1e-6: continue
        if any(i != j and a[0] >= b[0] - 1e-9 and a[1] >= b[1] - 1e-9 and a[0] + a[2] <= b[0] + b[2] + 1e-9
               and a[1] + a[3] <= b[1] + b[3] + 1e-9 for j, b in enumerate(out)):
            continue
        res.append(a)
    return res

def pack_region(name, region, parts, by, obstacles, out_placed, allow_rot=None):
    free = [(region[0], region[1], region[2] - region[0], region[3] - region[1])]
    for ob in obstacles:
        free = sub_free(free, ob)
    allowed = list(parts)
    # place big first
    allowed.sort(key=lambda d: -(by[d]['env_mm'][0] * by[d]['env_mm'][1]))
    fails = []
    for des in allowed:
        w, h = by[des]['env_mm']
        rots = [0, 90] if (allow_rot is None or des in allow_rot) and by[des].get('mount') == 'SMD' else [0]
        best = None
        for i, (fx, fy, fw, fh) in enumerate(free):
            for rot in rots:
                ww, hh = (h, w) if rot == 90 else (w, h)
                if ww + TAPER <= fw + 1e-9 and hh + TAPER <= fh + 1e-9:
                    sc = (min(fw - ww, fh - hh), max(fw - ww, fh - hh))
                    if best is None or sc < best[0]:
                        best = (sc, i, ww, hh, rot)
        if best is None:
            fails.append(des); continue
        _, i, ww, hh, rot = best
        fx, fy, fw, fh = free[i]
        # place at the corner closest to region center attraction? use bottom-left of free rect + half taper
        px = fx + TAPER / 2.0; py = fy + TAPER / 2.0
        rect = [px, py, px + ww, py + hh]
        free = sub_free(free, [rect[0] - TAPER / 2, rect[1] - TAPER / 2, rect[2] + TAPER / 2, rect[3] + TAPER / 2])
        cx, cy = center_of(rect)
        out_placed[des] = {'des': des, 'side': 'bottom', 'x_mm': round(cx, 3), 'y_mm': round(cy, 3), 'rot': rot,
                           'rect': [round(v, 3) for v in rect], 'block': name}
    return fails

def build():
    items, by = load_lock()
    for it in items: it['_env'] = list(it['env_mm'])
    placed = {}
    # top fixed
    for des, (cx, cy, rot, pads, r) in THT_TOP.items():
        rect = rect_of(cx, cy, rot, by[des]['_env'])
        placed[des] = {'des': des, 'side': 'top', 'x_mm': round(cx, 3), 'y_mm': round(cy, 3), 'rot': rot,
                       'rect': [round(v, 3) for v in rect], 'block': 'TOP'}
    for des, (cx, cy, rot) in TOP_SMD.items():
        rect = rect_of(cx, cy, rot, by[des]['_env'])
        placed[des] = {'des': des, 'side': 'top', 'x_mm': round(cx, 3), 'y_mm': round(cy, 3), 'rot': rot,
                       'rect': [round(v, 3) for v in rect], 'block': 'TOP'}
    # bottom fixed
    for des, (cx, cy, rot) in BOT_FIXED.items():
        rect = rect_of(cx, cy, rot, by[des]['_env'])
        placed[des] = {'des': des, 'side': 'bottom', 'x_mm': round(cx, 3), 'y_mm': round(cy, 3), 'rot': rot,
                       'rect': [round(v, 3) for v in rect], 'block': 'BOT_FIX'}
    # obstacles for bottom packing: top THT pads + holes + bottom fixed rects
    obs = []
    for des, (cx, cy, rot, pads, r) in THT_TOP.items():
        for (dx, dy) in pads:
            rr = r + CLR
            obs.append([cx + dx - rr, cy + dy - rr, cx + dx + rr, cy + dy + rr])
    for (hx, hy) in HOLES:
        rr = HOLE_R + 0.2
        obs.append([hx - rr, hy - rr, hx + rr, hy + rr])
    for des, p in placed.items():
        if p['side'] == 'bottom':
            obs.append([p['rect'][0] - 0.15, p['rect'][1] - 0.15, p['rect'][2] + 0.15, p['rect'][3] + 0.15])
    # remaining assignment
    all_des = set(by)
    fixed = set(placed)
    assigned = set()
    for k, v in ASSIGN.items():
        for d in v:
            assert d not in assigned, ('dup', d)
            assigned.add(d)
    missing_assign = sorted(all_des - fixed - assigned)
    print('fixed', len(fixed), 'assigned', len(assigned), 'unassigned:', missing_assign)
    fails_all = {}
    for name, parts in ASSIGN.items():
        fails = pack_region(name, REGIONS[name], parts, by, obs, placed)
        if fails: fails_all[name] = fails
    print('pack fails:', fails_all)
    # ---------------- validation ----------------
    def overlap(a, b, tol=0.05):
        return not (a[2] <= b[0] + tol or b[2] <= a[0] + tol or a[3] <= b[1] + tol or b[3] <= a[1] + tol)
    problems = []
    if missing_assign: problems.append('unassigned:' + ','.join(missing_assign))
    for d, p in placed.items():
        r = p['rect']
        if r[0] < EDGE - 1e-6 or r[1] < EDGE - 1e-6 or r[2] > 100 - EDGE + 1e-6 or r[3] > 100 - EDGE + 1e-6:
            problems.append('bounds:%s:%s' % (d, [round(v, 2) for v in r]))
        if d not in ('T1', 'PS1', 'U4'):
            if r[0] < BAND[1] - 0.25 and r[2] > BAND[0] + 0.25:
                problems.append('band:%s:%s' % (d, [round(v, 2) for v in r]))
    side_ps = {'top': [], 'bottom': []}
    for p in placed.values(): side_ps[p['side']].append(p)
    for side in ('top', 'bottom'):
        ps = side_ps[side]
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                pair = {ps[i]['des'], ps[j]['des']}
                if pair == {'U1', 'U5'}: continue
                if overlap(ps[i]['rect'], ps[j]['rect']):
                    problems.append('overlap:%s:%s~%s' % (side, ps[i]['des'], ps[j]['des']))
    # bottom parts vs top THT pad obstacles (strict, with real clearance 0.25)
    top_pads = []
    for des, (cx, cy, rot, pads, r) in THT_TOP.items():
        for (dx, dy) in pads: top_pads.append((des, cx + dx, cy + dy, r))
    for p in side_ps['bottom']:
        r = p['rect']
        if by[p['des']].get('mount') == 'THT':
            continue   # THT checked pad-vs-pad below
        for (td, px, py, pr) in top_pads:
            qx = min(max(px, r[0]), r[2]); qy = min(max(py, r[1]), r[3])
            dist = math.hypot(px - qx, py - qy)
            if dist < pr + 0.25:
                problems.append('padclr:%s~%s:%.2f' % (p['des'], td, dist))
        for (hx, hy) in HOLES:
            qx = min(max(hx, r[0]), r[2]); qy = min(max(hy, r[1]), r[3])
            dist = math.hypot(hx - qx, hy - qy)
            if dist < HOLE_R - 1e-6:
                problems.append('hole:%s:%.2f' % (p['des'], dist))
    # bottom THT own pads vs top THT pads / holes (DRC pad-pad clearance)
    BPAD = {'L1': ([(-8, 0), (8, 0)], 1.9), 'C3': ([(-3.75, 0), (3.75, 0)], 1.1), 'NTC1': ([(-3.75, 0), (3.75, 0)], 0.9),
            'C2B': ([(-1, 0), (1, 0)], 0.55), 'C3B': ([(-1, 0), (1, 0)], 0.55), 'C3C': ([(-1, 0), (1, 0)], 0.55),
            'RP1': ([(0, -2.54), (0, 0), (0, 2.54)], 0.75), 'U4': ([(x, s * 1.9) for s in (-1, 1) for x in (-1.9, -0.6, 0.6, 1.9)], 0.25)}
    for des, (offs, r) in BPAD.items():
        if des not in placed: continue
        cx, cy = placed[des]['x_mm'], placed[des]['y_mm']
        for (dx, dy) in offs:
            px, py = cx + dx, cy + dy
            for (td, tx, ty, tr) in top_pads:
                dist = math.hypot(px - tx, py - ty)
                if dist < r + tr + 0.20:
                    problems.append('thtpad:%s~%s:%.2f' % (des, td, dist))
            for (hx, hy) in HOLES:
                if math.hypot(px - hx, py - hy) < 1.6 + r + 0.2:
                    problems.append('ththole:%s:%.2f' % (des, math.hypot(px - hx, py - hy)))
    # area stats
    def usable(x0, x1):
        a = (x1 - x0) * (100 - 2 * EDGE)
        for (hx, hy) in HOLES:
            if x0 < hx < x1: a -= math.pi * HOLE_R ** 2
        return a
    stats = {}
    for zn, (a, b) in {'PRI': (EDGE, BAND[0]), 'SEC': (BAND[1], 100 - EDGE)}.items():
        cap = usable(a, b)
        for side in ('top', 'bottom'):
            area = sum(by[p['des']]['_env'][0] * by[p['des']]['_env'][1] for p in placed.values()
                       if p['side'] == side and by[p['des']].get('zone') == zn)
            stats['%s_%s_pct' % (zn, side)] = round(area / cap * 100, 1)
    print('stats', stats)
    report = {'version': 'v1.9-ECO-011', 'n_items': len(by), 'placed': len(placed),
              'n_top': len(side_ps['top']), 'n_bottom': len(side_ps['bottom']),
              'holes_mm': HOLES, 'band_x_mm': BAND, 'stats': stats,
              'pack_fails': fails_all, 'problems': problems, 'pass': (not problems and not fails_all)}
    json.dump(report, open(os.path.join(OUT, 'layout_v19_report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('PROBLEMS', len(problems)); [print(' ', x) for x in problems[:50]]
    if problems or fails_all: return None
    lock = {'version': 'v1.9-ECO-011', 'date': '2026-12-19', 'board': BOARD, 'holes_mm': HOLES, 'hole_keepout_r_mm': HOLE_R,
            'isolation_band_x_mm': BAND, 'edge_margin_mm': EDGE,
            'notes': ['顶面只放高大件（F1/J1/C0/Q1-Q4/C_DC1-2/T1/PS1/U1/L2/L3/C2/Q5/Q6/J2 + U5 藏 U1 排母窗）',
                      '底面放其余：L1/C3/C1/NTC1/U4/RP1 + 全部小件',
                      '取消 2mm 贯穿铣槽（保留 6mm 隔离带）；隔离带只禁铜，不禁元件',
                      '4×M3 孔 (6,5)(94,6)(32.5,84)(32.5,15)'],
            'items': [dict(by[d], side=placed[d]['side'], x_mm=placed[d]['x_mm'], y_mm=placed[d]['y_mm'], rot=placed[d]['rot'], block=placed[d]['block']) for d in sorted(by)]}
    json.dump(lock, open(os.path.join(OUT, 'footprint_lock_v19.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    placement = {'version': 'v1.9-ECO-011', 'board': BOARD, 'holes_mm': HOLES, 'hole_keepout_r_mm': HOLE_R,
                 'isolation_band_x_mm': BAND, 'edge_margin_mm': EDGE,
                 'items': [{'des': d, 'side': placed[d]['side'], 'x_mm': placed[d]['x_mm'], 'y_mm': placed[d]['y_mm'], 'rot': placed[d]['rot'],
                            'rect': [round(v, 3) for v in placed[d]['rect']], 'env': by[d]['_env'], 'block': placed[d]['block'], 'env_orig': by[d]['env_mm']} for d in sorted(placed)]}
    json.dump(placement, open(os.path.join(OUT, 'placement_v19.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved placement_v19.json / footprint_lock_v19.json')
    return placement

if __name__ == '__main__':
    build()
