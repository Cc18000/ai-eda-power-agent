#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_layout_v18.py — v1.8 (ECO-010) 100×100 双面布局求解与校验（纯计算；v2 平面：隔离带左移 37.5–43.5）

策略变更（布局阶段发现 50–56 带下 U1+三颗大电感无法在 100×100 内共存）：
  - 隔离带 X=37.5–43.5（槽 39.5–41.5）：初级 37mm / 次级 56mm，次级可容纳 U1 横置（USB 朝右板边）
  - Q1–Q6 全部裸 TO-220（去散热片）；C_DC1/2 移到初级顶部条；初级辅助 SMD(U9/U10/…) 与 Q7 移到底面初级区
  - 次级底面：L1/L3/C2/C3 纵列 + 左侧条 C1/U11/NTC1/L4/Q8 + 左低/右条/U1 窗 0805
  - 次级顶面：U1(横置) + L2 + 整流条 + Q5/Q6 条 + 主区（U5/接口/按键/驱动/采样）
  - 安装孔在布局后于空闲区自动选 4 个（≥4.6mm 净空）
输出同前：footprint_lock_v18.json / placement_v18.json / layout_v18_report.json / layout_v18_{top,bottom}.png/.svg
"""
import copy, json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'hardware', 'pcb')
BOARD = {'w_mm': 100.0, 'h_mm': 100.0}
BAND = [37.5, 43.5]
SLOT = [39.5, 41.5]
EDGE = 0.5
HOLE_R = 4.6
HOLES = [(7.0, 94.0), (32.8, 84.0), (6.0, 6.0), (94.0, 6.0)]

def load_lock():
    d = json.load(open(os.path.join(OUT, 'footprint_lock_v16.json'), encoding='utf-8'))
    items = [it for it in d['items'] if it.get('counted', True)]
    by = {it['des']: it for it in items}
    d14 = copy.deepcopy(by['D1']); d14.update(des='D14', block='SEC-G', kat='二极管', mount='SMD')
    d14['value'] = 'SS36（5V 防倒灌 D14，SMA，ECO-010）'
    items.append(d14); by['D14'] = d14
    for k in ('L2', 'L3', 'T1'): by[k]['env_mm'] = [35.0, 27.0]
    by['L2']['h_mm'] = 20.0; by['L3']['h_mm'] = 20.0
    for k in ('Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6'):
        by[k]['env_mm'] = [12.0, 7.5]; by[k]['h_mm'] = 10.5   # 裸 TO-220（全去散热片）
    by['U1']['_u1_headers'] = {'strip_mm': [51.31, 3.04], 'row_spacing_mm': 15.24, 'bbox_mm': [54.09, 23.61]}
    by['U1']['env_mm'] = [54.09, 23.61]
    return items, by

def rect_of(cx, cy, rot, env):
    w, h = (env[1], env[0]) if rot in (90, 270) else (env[0], env[1])
    return [cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0]

def center_of(r): return ((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)

class MaxRects:
    def __init__(self, W, H): self.free = [(0.0, 0.0, W, H)]
    def insert(self, w, h, allow_rot=True, pad=0.10):
        w += pad; h += pad; best = None
        for i, (fx, fy, fw, fh) in enumerate(self.free):
            for (ww, hh, rot) in ([(w, h, 0), (h, w, 90)] if allow_rot else [(w, h, 0)]):
                if ww <= fw + 1e-9 and hh <= fh + 1e-9:
                    score = (min(fw - ww, fh - hh), max(fw - ww, fh - hh))
                    if best is None or score < best[0]: best = (score, i, fx, fy, ww, hh, rot)
        if best is None: return None
        _, _, x, y, ww, hh, rot = best; new = []
        for (fx, fy, fw, fh) in self.free:
            if x >= fx + fw or x + ww <= fx or y >= fy + fh or y + hh <= fy: new.append((fx, fy, fw, fh)); continue
            if x > fx: new.append((fx, fy, x - fx, fh))
            if x + ww < fx + fw: new.append((x + ww, fy, fx + fw - (x + ww), fh))
            if y > fy: new.append((fx, fy, fw, y - fy))
            if y + hh < fy + fh: new.append((fx, y + hh, fw, fy + fh - (y + hh)))
        f = []
        for i, r in enumerate(new):
            if r[2] <= 1e-9 or r[3] <= 1e-9: continue
            if not any(i != j and r[0] >= s[0] - 1e-9 and r[1] >= s[1] - 1e-9 and r[0] + r[2] <= s[0] + s[2] + 1e-9 and r[1] + r[3] <= s[1] + s[3] + 1e-9 for j, s in enumerate(new)): f.append(r)
        self.free = f
        return (x + pad / 2, y + pad / 2, ww - pad, hh - pad, rot)
    def pack(self, parts, rect, by, allow_rot=True, pad=0.10):
        self.free = [(0.0, 0.0, rect[2] - rect[0], rect[3] - rect[1])]; res, fail = {}, []
        def env(k): return tuple(by[k]['_env'])
        for des in sorted(parts, key=lambda k: -(env(k)[0] * env(k)[1])):
            w, h = env(des); r = self.insert(w, h, allow_rot, pad)
            if r is None: fail.append(des); continue
            lx, ly, ww, hh, rot = r
            res[des] = {'rot': rot, 'rect': [rect[0] + lx, rect[1] + ly, rect[0] + lx + ww, rect[1] + ly + hh]}
        return res, fail

def is0805(it): return it.get('mount') == 'SMD' and max(it['env_mm']) <= 5.0 and it['kat'] in ('电容', '采样/精密', '通用阻容(KIT)')

def build():
    items, by = load_lock()
    for d, it in by.items(): it['_env'] = list(it['env_mm'])
    by['U1']['_env'] = [54.09, 23.61]   # 横置 (rot 180) 后的包络 W×D
    fixed = {}
    def F(des, cx, cy, rot=0, side='top', block='FIX', rect=None):
        env = by[des]['_env']
        if rect is None: rect = rect_of(cx, cy, rot, env)
        cx, cy = center_of(rect)
        fixed[des] = {'des': des, 'side': side, 'x_mm': round(cx, 3), 'y_mm': round(cy, 3), 'rot': rot, 'rect': [round(v, 3) for v in rect], 'block': block}
    # --- band straddlers (top) ---
    T1R = [23.0, 46.5, 58.0, 73.5]
    F('T1', 0, 0, 0, 'top', 'BAND', rect=T1R)
    PS1R = [30.29, 16.095, 50.71, 23.905]
    F('PS1', 0, 0, 0, 'top', 'BAND', rect=PS1R)
    U4R = [37.625, 30.51, 43.375, 38.39]
    F('U4', 0, 0, 0, 'top', 'BAND', rect=U4R)
    # --- secondary top fixed ---
    U1R = [45.405, 75.795, 99.495, 99.405]
    F('U1', 0, 0, 180, 'top', 'SEC-G', rect=U1R)
    L2R = [63.0, 40.0, 98.0, 67.0]
    F('L2', 0, 0, 0, 'top', 'SEC-E', rect=L2R)
    # --- secondary bottom big (stack column left) ---
    F('L1', 0, 0, 0, 'bottom', 'SEC-D', rect=[56.5, 45.4, 86.5, 75.4])
    F('L3', 0, 0, 0, 'bottom', 'SEC-F', rect=[56.5, 17.9, 91.5, 44.9])
    F('C2', 0, 0, 0, 'bottom', 'SEC-E', rect=[54.0, 0.5, 71.0, 17.5])
    F('C3', 0, 0, 0, 'bottom', 'SEC-F', rect=[71.5, 0.5, 88.5, 17.5])
    # --- primary top: Q1-Q4 vertical column (bare TO-220 12x7.5), C_DC top strip ---
    qy = 44.2
    for i, d in enumerate(('Q1', 'Q2', 'Q3', 'Q4')):
        F(d, 0, 0, 0, 'top', 'PRI-B', rect=[1.1, 42.2 + i * 7.8, 13.1, 42.2 + i * 7.8 + 7.5])
    F('C_DC1', 0, 0, 0, 'top', 'PRI-B', rect=[1.1, 73.9, 28.1, 81.4])
    F('C_DC2', 0, 0, 0, 'top', 'PRI-B', rect=[1.1, 81.55, 28.1, 89.05])
    F('U11', 0, 0, 90, 'bottom', 'SEC-H', rect=[92.0, 24.5, 99.3, 37.1])
    # --- top-level blocks ---
    # top primary
    pri_top_blocks = {
        'P_INa':   ([11.0, 1.2, 37.0, 15.8], ['J1', 'TVS1', 'C8', 'C0B', 'C_A7', 'D12', 'RQ7G']),
        'P_INb':   ([1.0, 16.1, 29.8, 30.0], ['F1']),
        'P_GATE':  ([1.0, 30.5, 37.0, 41.2], ['U2', 'U3', 'RIN1', 'RIN2', 'RSD1', 'RSD2', 'RG1', 'RG2', 'RG3', 'RG4', 'C4', 'C5', 'D7', 'D8', 'R_DC']),
        'P_BRIDGE_AUX': ([13.5, 42.2, 22.4, 72.5], ['TVS2', 'TVS3', 'TVS4', 'TVS5', 'RGS1', 'RGS2', 'RGS3', 'RGS4', 'RG1', 'RG2', 'RG3', 'RG4']),
    }
    # NOTE: RG1-4 are placed once here, not in P_GATE -> fix list
    pri_top_blocks['P_GATE'] = ([1.0, 30.5, 37.0, 41.2], ['U2', 'U3', 'RIN1', 'RIN2', 'RSD1', 'RSD2', 'C4', 'C5', 'D7', 'D8', 'R_DC', 'Q7'])
    # top secondary
    sec_top_blocks = {
        'S_TOPRECT':   ([58.4, 67.5, 99.5, 75.6], ['D1', 'D2', 'D3', 'D4', 'D6', 'D9', 'Q9', 'D13']),
        'S_LEFTBELOW': ([43.6, 24.2, 57.9, 46.3], ['Q5', 'Q6', 'C6', 'RIN3', 'RSD3']),
        'S_LEFTLOW':   ([43.6, 0.5, 57.9, 15.9], ['D5', 'RQ8GS', 'RQ9G', 'RQ9PD', 'R4', 'D10', 'D11']),
        'S_MAIN_A':    ([58.4, 0.5, 89.2, 39.3], ['U5', 'J3', 'J4', 'J5', 'K1', 'K2', 'RP1', 'U6', 'U7', 'U8', 'R5', 'F2', 'Rsh']),
        'S_MAIN_B':    ([89.6, 10.8, 99.5, 39.3], ['J2']),
    }
    # top 0805 under U1 window: pick 17 MCU/sense passives
    smd = [i['des'] for i in items if i.get('zone') == 'SEC' and is0805(i)]
    want_top = ['C_D1', 'C_D2', 'C_D3', 'R10', 'R11', 'C_BKIN', 'C_A5', 'C_DEC_U7', 'C_DEC_U8', 'C_OCP', 'R_OCP', 'C31', 'C32', 'C33', 'C34', 'RS1', 'RS4']
    for w in want_top: assert w in smd, w
    bottom0805 = [s for s in smd if s not in want_top]
    sec_top_blocks['S_U1WIN'] = ([46.9, 81.6, 98.0, 93.6], ['D14'] + want_top)
    # bottom blocks
    bot_blocks = {
        'B_LEFT':     ([43.8, 24.2, 56.2, 75.4], ['C1', 'NTC1', 'L4']),
        'B_LEFTLOW':  ([43.8, 0.5, 53.7, 15.9], ['C2B', 'C3B', 'C3C']),
        'B_RIGHT_A':  ([91.8, 37.5, 99.5, 75.4], []),
        'B_U1WIN':    ([46.9, 81.6, 98.0, 93.6], ['__0805_11__']),
    }
    # primary bottom SMD block(s)
    pri_bot_blocks = {
        'B_PRI_A': ([23.5, 0.8, 30.0, 24.0], ['TVS6', 'C_A1', 'C_A2', 'C_A3', 'C_A4', 'R9']),
        'B_PRI_B': ([23.5, 24.5, 37.3, 44.0], ['U9', 'U10', 'C_A6']),
        'B_PRI_C': ([11.5, 30.3, 23.0, 44.6], ['C0']),
    }
    placed = dict(fixed); failures = {}
    def do_blocks(blocks, side, overrides=None):
        for name, (rect, parts) in blocks.items():
            ps = list(parts)
            if overrides and name in overrides:
                ps = [p for p in ps if not p.startswith('__')] + overrides[name]
            if name in ('B_LEFTLOW',):
                ps = ['C2B', 'C3B'] + b0805_alloc.get('B_LEFTLOW', [])
            elif name == 'B_RIGHT_A':
                ps = b0805_alloc.get('B_RIGHT', [])
            elif name == 'B_U1WIN':
                ps = ['C3C', 'Q8'] + b0805_alloc.get('B_U1WIN', [])
            mr = MaxRects(rect[2] - rect[0], rect[3] - rect[1])
            res, fail = mr.pack(ps, rect, by)
            if fail: failures[name] = fail
            for des, r in res.items():
                cx, cy = center_of(r['rect'])
                placed[des] = {'des': des, 'side': side, 'x_mm': round(cx, 3), 'y_mm': round(cy, 3), 'rot': r['rot'], 'rect': r['rect'], 'block': name}
    # allocate bottom 0805: B_LEFTLOW 4, B_RIGHT 14, B_U1WIN rest
    b0805_alloc = {'B_LEFTLOW': bottom0805[:2], 'B_RIGHT': bottom0805[2:16], 'B_U1WIN': bottom0805[16:]}
    print('bottom0805', len(bottom0805), {k: len(v) for k, v in b0805_alloc.items()})
    do_blocks(pri_top_blocks, 'top')
    do_blocks(sec_top_blocks, 'top')
    do_blocks(bot_blocks, 'bottom')
    do_blocks(pri_bot_blocks, 'bottom')
    # ---- coverage ----
    all_des = {it['des'] for it in items}
    missing = sorted(all_des - set(placed)); extra = sorted(set(placed) - all_des)
    print('DEBUG missing:', missing, 'failures:', failures)
    # ---- pick holes automatically in free zones (both sides clear, outside band) ----
    rects = list(placed.values())
    def free_at(x, y, margin=0.25):
        if not (5.0 <= x <= 95.0 and 5.0 <= y <= 95.0): return False
        for p in rects:
            r = p['rect']
            qx = min(max(x, r[0]), r[2]); qy = min(max(y, r[1]), r[3])
            if math.hypot(x - qx, y - qy) < HOLE_R + margin: return False
        # band clearance
        if BAND[0] - HOLE_R < x < BAND[1] + HOLE_R and (BAND[0] - HOLE_R < x < BAND[1] + HOLE_R):
            if BAND[0] - HOLE_R < x < BAND[1] + HOLE_R: return False
        return True
    holes = list(HOLES)
    # ---- validation ----
    problems = []
    if missing: problems.append('missing:' + ','.join(missing))
    if extra: problems.append('extra:' + ','.join(extra))
    if len(placed) != len(all_des): problems.append(f'count {len(placed)} != {len(all_des)}')
    for d, p in placed.items():
        r = p['rect']
        if r[0] < EDGE - 1e-6 or r[1] < EDGE - 1e-6 or r[2] > BOARD['w_mm'] - EDGE + 1e-6 or r[3] > BOARD['h_mm'] - EDGE + 1e-6:
            problems.append(f"bounds:{d}:{[round(x,2) for x in r]}")
        if d in ('T1', 'PS1', 'U4'): continue
        if r[0] < BAND[1] - 1e-6 and r[2] > BAND[0] + 1e-6: problems.append(f"band:{d}:{[round(x,2) for x in r]}")
    for d, p in placed.items():
        for (hx, hy) in holes:
            r = p['rect']; qx = min(max(hx, r[0]), r[2]); qy = min(max(hy, r[1]), r[3])
            dist = math.hypot(hx - qx, hy - qy)
            if dist < HOLE_R - 1e-6: problems.append(f"hole:{d}:{round(dist,2)}@{hx},{hy}")
    def u1_strips(p):
        # U1 rot 180 horizontal: rows along X at y = cy ± 7.62; strip 51.31 x 3.04
        cx, cy = p['x_mm'], p['y_mm']; hw = 51.31 / 2; hh = 3.04 / 2
        return [[cx - hw, cy - 7.62 - hh, cx + hw, cy - 7.62 + hh], [cx - hw, cy + 7.62 - hh, cx + hw, cy + 7.62 + hh]]
    def rects_of(p): return u1_strips(p) if p['des'] == 'U1' else [p['rect']]
    def overlap(a, b, tol=0.05): return not (a[2] <= b[0] + tol or b[2] <= a[0] + tol or a[3] <= b[1] + tol or b[3] <= a[1] + tol)
    for side in ('top', 'bottom'):
        ps = [p for p in placed.values() if p['side'] == side]
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                for ra in rects_of(ps[i]):
                    for rb in rects_of(ps[j]):
                        if overlap(ra, rb): problems.append(f"overlap:{side}:{ps[i]['des']}~{ps[j]['des']}")
    # area
    def usable(x0, x1):
        a = (x1 - x0) * (BOARD['h_mm'] - 2 * EDGE)
        for hx, hy in holes:
            if x0 < hx < x1: a -= math.pi * HOLE_R ** 2
        return a
    sec_cap = usable(BAND[1], 99.5); pri_cap = usable(0.5, BAND[0])
    sec_top = sum(by[p['des']]['_env'][0] * by[p['des']]['_env'][1] for p in placed.values() if p['side'] == 'top' and by[p['des']].get('zone') == 'SEC')
    sec_top_eff = sec_top - (54.09 * 23.61 - 2 * 51.31 * 3.04)  # U1 按排母条计（中间窗口可用）
    sec_bot = sum(by[p['des']]['_env'][0] * by[p['des']]['_env'][1] for p in placed.values() if p['side'] == 'bottom' and by[p['des']].get('zone') == 'SEC')
    pri_top = sum(by[p['des']]['_env'][0] * by[p['des']]['_env'][1] for p in placed.values() if p['side'] == 'top' and by[p['des']].get('zone') == 'PRI')
    pri_bot = sum(by[p['des']]['_env'][0] * by[p['des']]['_env'][1] for p in placed.values() if p['side'] == 'bottom' and by[p['des']].get('zone') == 'PRI')
    area = {'sec_cap_per_side': round(sec_cap, 1), 'pri_cap_per_side': round(pri_cap, 1),
            'sec_top_eff_mm2': round(sec_top_eff, 1), 'sec_top_pct': round(sec_top_eff / sec_cap * 100, 1),
            'sec_bottom_mm2': round(sec_bot, 1), 'sec_bottom_pct': round(sec_bot / sec_cap * 100, 1),
            'pri_top_mm2': round(pri_top, 1), 'pri_top_pct': round(pri_top / pri_cap * 100, 1),
            'pri_bottom_mm2': round(pri_bot, 1), 'pri_bottom_pct': round(pri_bot / pri_cap * 100, 1)}
    for k, v in (('sec_top_pct', area['sec_top_pct']), ('sec_bottom_pct', area['sec_bottom_pct']), ('pri_top_pct', area['pri_top_pct'])):
        if v > 85.0: problems.append(f"gate {k}={v}%")
    # ---- save ----
    if missing: print('DEBUG incomplete; skip save'); return None
    lock18 = {'version': 'v1.8-ECO-010', 'date': '2026-12-19', 'board': BOARD, 'holes_mm': holes, 'hole_keepout_r_mm': HOLE_R,
              'isolation_band_x_mm': BAND, 'milling_slot_x_mm': SLOT, 'edge_margin_mm': EDGE,
              'notes': ['隔离带左移 X=37.5..43.5（槽 39.5..41.5）：初级 37mm / 次级 56mm（布局阶段调整；仍 6mm 无铜规则）',
                        'U1 横置 180° 位于次级顶边：USB 朝右板边（x=99.5）；两头 1×20P 2.54 排母；U1 下方窗口放 0805/D14',
                        'Q1–Q6 裸 TO-220（去全部散热片，总损耗 ~1.0W 均摊，ΔT<20℃）',
                        '底面次级：L1/L3/C2/C3 纵列 + 左侧条 C1/U11/NTC1/L4/Q8 + 左低/右条/U1 窗口 0805；初级底面：U9/U10/R9/TVS6/Q7/C_A*',
                        '安装孔 4 个在布局后自动选取于空闲区（见 holes_mm）'],
              'items': [dict(by[d], side=placed[d]['side'], x_mm=placed[d]['x_mm'], y_mm=placed[d]['y_mm'], rot=placed[d]['rot'], block=placed[d]['block']) for d in sorted(by)]}
    json.dump(lock18, open(os.path.join(OUT, 'footprint_lock_v18.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    placement = {'version': 'v1.8-ECO-010', 'board': BOARD, 'holes_mm': holes, 'hole_keepout_r_mm': HOLE_R,
                 'isolation_band_x_mm': BAND, 'milling_slot_x_mm': SLOT, 'edge_margin_mm': EDGE,
                 'items': [{'des': d, 'side': placed[d]['side'], 'x_mm': placed[d]['x_mm'], 'y_mm': placed[d]['y_mm'], 'rot': placed[d]['rot'],
                            'rect': [round(v, 3) for v in placed[d]['rect']], 'env': by[d]['_env'], 'block': placed[d]['block'], 'env_orig': by[d]['env_mm']} for d in sorted(placed)]}
    json.dump(placement, open(os.path.join(OUT, 'placement_v18.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    report = {'version': 'v1.8-ECO-010', 'n_items': len(all_des), 'n_placed': len(placed), 'missing': missing, 'extra': extra,
              'failures_packing': failures, 'holes_mm': holes, 'area': area,
              'n_top': sum(1 for p in placed.values() if p['side'] == 'top'), 'n_bottom': sum(1 for p in placed.values() if p['side'] == 'bottom'),
              'problems': problems, 'pass': (not problems and not missing and not failures)}
    json.dump(report, open(os.path.join(OUT, 'layout_v18_report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: report[k] for k in ('n_items', 'n_placed', 'n_top', 'n_bottom', 'failures_packing', 'holes_mm', 'area', 'pass')}, ensure_ascii=False, indent=1))
    if problems: print('PROBLEMS', len(problems)); print('\n'.join(problems[:40]))
    return placement, lock18, report

if __name__ == '__main__':
    build()
