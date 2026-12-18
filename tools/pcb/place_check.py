#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
tools/pcb/place_check.py — v1.6 PCB 前置：1:1 courtyard 占位核算 + 隔离带骑跨几何审计 + 纯几何装箱可行性

输入：hardware/pcb/footprint_lock_v16.json（真实库几何 + 成品包络覆盖）
输出：hardware/pcb/place_check_v16.json（核算报告）；--write-placement 时另写 hardware/pcb/placement_v16.json
口径（写死，可复核）：
  · 板子 160×110（ECO-008 草案方案另算 175×115 / 180×120），原点左下，mm；隔离带 X∈[50,56]，中心 2mm 铣槽 X∈[52,54]
  · 分区可用面积 A_zone = 分区矩形 − 板边 0.5mm 条带 − 分区内安装孔禁布圆（r=4.6 = Ø3.2 孔 + 3.0 无铜）
  · 占位需求 = 各件 env 矩形面积之和；跨带三件（T1/U4/PS1）按包络落在 初级(X<50)/带内(50..56)/次级(X>56) 的部分分摊
  · 占用率 = 需求 / A_zone；门禁：次级区 ≤85.0%（CES 口径：不含走线通道）
  · 方案 C（核心板下叠装）：U1 架高 8.5mm（H1/H2 母座），板面只计两排母座条带（51.3×3.04 ×2），其下净空可放
    17 颗 0805 级器件（R1/R2/R3/R6/R7/R8/RS1–4/C31–34/C_D1–3，最高 1.6mm）
  · 装箱：MaxRects（best-short-side-fit，允许 90° 旋转），先放 blockers（安装孔方框 + 跨带件侵入区）——纯几何容量证明，
    不代表电气布局（相邻/回路/Kelvin 等约束在 EDA 布局阶段处理）
用法：python tools/pcb/place_check.py [--write-placement]
"""
import argparse
import io
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
LOCK = os.path.join(ROOT, 'hardware', 'pcb', 'footprint_lock_v16.json')
REPORT = os.path.join(ROOT, 'hardware', 'pcb', 'place_check_v16.json')
PLACEMENT = os.path.join(ROOT, 'hardware', 'pcb', 'placement_v16.json')

BAND_X0, BAND_X1 = 50.0, 56.0
SLOT_X0, SLOT_X1 = 52.0, 54.0
EDGE = 0.5                 # 铜到板边
HOLE_R_KEEPOUT = 4.6       # 安装孔 Ø3.2 + 3.0 无铜
HOLE_ABS = 6.0             # 孔心距板边
GATE_SEC = 0.85            # 次级区占用率门禁
STACK_PARTS = ['R1', 'R2', 'R3', 'R6', 'R7', 'R8', 'RS1', 'RS2', 'RS3', 'RS4',
               'C31', 'C32', 'C33', 'C34', 'C_D1', 'C_D2', 'C_D3']
SOCKET_STRIP = (51.3, 3.04)  # H1/H2 单排母座：50.8×2.54 体 + 2×0.25 guard
TOROID_VERT = {'L2': (46.5, 18.5), 'L3': (49.0, 20.0)}  # 立式：成品 OD × (H + build)

SCENARIOS = [
    dict(id='S0_flat_160x110', title='v1.6 现状 160×110，平面摆位（全部落板面，仅 OLED 架高）',
         board=(160, 110), stack=False, toroid='flat'),
    dict(id='S1_stack_160x110', title='160×110 + 方案 C 核心板下叠装 18 颗 0805（不改 BOM）',
         board=(160, 110), stack=True, toroid='flat'),
    dict(id='S2_board_175x115', title='ECO-008 草案 A1：板框 175×115，平面摆位',
         board=(175, 115), stack=False, toroid='flat'),
    dict(id='S3_board_180x120', title='ECO-008 草案 A2：板框 180×120，平面摆位（推荐）',
         board=(180, 120), stack=False, toroid='flat'),
    dict(id='S4_vert_160x110', title='160×110 + L2/L3 立式磁环（顶高 ≈46–49mm）',
         board=(160, 110), stack=False, toroid='vertical'),
]
RECOMMENDED = 'S3_board_180x120'


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------
def overlap(a, b, tol=0.0):
    """a,b = (x0,y0,x1,y1)"""
    return not (a[2] <= b[0] + tol or b[2] <= a[0] + tol or a[3] <= b[1] + tol or b[3] <= a[1] + tol)


def inter_area(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def area(r):
    return (r[2] - r[0]) * (r[3] - r[1])


def board_model(w, h):
    return {
        'w': w, 'h': h,
        'band': (BAND_X0, 0.0, BAND_X1, h),
        'slot': (SLOT_X0, 0.0, SLOT_X1, h),
        'pri_bin': (EDGE, EDGE, BAND_X0, h - EDGE),
        'sec_bin': (BAND_X1, EDGE, w - EDGE, h - EDGE),
        'holes': [(HOLE_ABS, HOLE_ABS), (w - HOLE_ABS, HOLE_ABS), (HOLE_ABS, h - HOLE_ABS), (w - HOLE_ABS, h - HOLE_ABS)],
        'hole_r': HOLE_R_KEEPOUT,
    }


def straddle_layout(w, h):
    """跨带三件的固定定位（原点左下，mm）→ {des: (x0,y0,x1,y1)}；位置随板高 h 缩放，带中心恒 X=53"""
    out = {}
    # T1: 35×27 居带中心，靠上（h−26 中心）
    t1 = (53.0 - 17.5, h - 26.0 - 13.5, 53.0 + 17.5, h - 26.0 + 13.5)
    # U4: 旋转 90°（引脚行沿 X），包络 7.88(X)×5.75(Y)，中心 (53, 0.51h)
    uy = round(0.51 * h, 1)
    u4 = (53.0 - 3.94, uy - 2.875, 53.0 + 3.94, uy + 2.875)
    # PS1: 局部原点使 pin2/pin4 中点(−1.27)→ 53；包络局部 X[−8.94, 11.47] Y[−6.53, 1.28]（引脚行 Y=0）
    py = round(0.273 * h, 1)
    ox = 53.0 + 1.27
    ps1 = (ox - 8.94, py - 6.53, ox + 11.47, py + 1.28)
    out['T1'] = t1
    out['U4'] = u4
    out['PS1'] = ps1
    return out


def model_items(lock, scen):
    """按方案返回 (l0_items, l1_items) 列表：每项 {des, env:[w,d]|rect, zone, block}"""
    items = [it for it in lock['items'] if it.get('counted')]
    l0, l1 = [], []
    for it in items:
        des = it['des']
        if it['zone'] == 'BAND':
            continue
        env = list(it['env_mm'])
        if scen.get('stack') and des in STACK_PARTS:
            l1.append(dict(des=des, env=env, zone=it['zone'], block=it['block'], why='stack-under-U1'))
            continue
        if scen.get('stack') and des == 'U1':
            # 核心板架高：板面只留两排母座条带；板下净空为 L1
            l0.append(dict(des='U1_socket_row_A', env=list(SOCKET_STRIP), zone='SEC', block='SEC-G', why='H1/H2 一排母座'))
            l0.append(dict(des='U1_socket_row_B', env=list(SOCKET_STRIP), zone='SEC', block='SEC-G', why='H1/H2 另一排母座'))
            continue
        if scen.get('toroid') == 'vertical' and des in TOROID_VERT:
            env = list(TOROID_VERT[des])
        l0.append(dict(des=des, env=env, zone=it['zone'], block=it['block']))
    return l0, l1


def l1_capacity(lock):
    """核心板架高后的板下净空（母座两排之间）：50.8 × (2.54 行距 2×7.62 − 2.54 母座宽) ≈ 50.8×12.7"""
    return 50.8 * 12.7


# ---------------------------------------------------------------------------
# audit: 需求 / 可用面积 / 占用率
# ---------------------------------------------------------------------------
def audit(lock, scen):
    w, h = scen['board']
    bm = board_model(w, h)
    strad = straddle_layout(w, h)
    l0, l1 = model_items(lock, scen)
    zone_rect = {'PRI': (0.0, 0.0, BAND_X0, h), 'SEC': (BAND_X1, 0.0, w, h)}

    # 可用面积 A_zone
    A = {}
    for z in ('PRI', 'SEC'):
        binr = bm['pri_bin'] if z == 'PRI' else bm['sec_bin']
        a = area(binr)
        for (cx, cy) in bm['holes']:
            if zone_rect[z][0] <= cx <= zone_rect[z][2]:
                a -= math.pi * HOLE_R_KEEPOUT ** 2
        A[z] = round(a, 1)

    # 需求
    dem = {'PRI': 0.0, 'SEC': 0.0, 'BAND': 0.0}
    for it in l0:
        dem[it['zone']] += it['env'][0] * it['env'][1]
    strad_rows = []
    for des, r in strad.items():
        tot = area(r)
        parts = {'PRI': inter_area(r, zone_rect['PRI']), 'SEC': inter_area(r, zone_rect['SEC']),
                 'BAND': inter_area(r, bm['band'])}
        for k, v in parts.items():
            dem[k] += v
        strad_rows.append({'des': des, 'rect': [round(x, 2) for x in r], 'area': round(tot, 1),
                           'in_volume': round(tot - parts['PRI'] - parts['SEC'] - parts['BAND'], 1),
                           'split': {k: round(v, 1) for k, v in parts.items()}})
    dem = {k: round(v, 1) for k, v in dem.items()}
    A['BAND'] = round(area(bm['band']), 1)
    ratio = {z: round(dem[z] / A[z], 5) for z in ('PRI', 'SEC')}
    gate = ratio['SEC'] <= GATE_SEC
    return {
        'scenario': scen['id'], 'title': scen['title'], 'board': [w, h],
        'A_zone': A, 'demand': dem, 'occupancy': ratio,
        'gate_sec_le_85': gate,
        'margin_sec_mm2': round(GATE_SEC * A['SEC'] - dem['SEC'], 1),
        'free_sec_mm2_after_gate': round(A['SEC'] - dem['SEC'], 1),
        'straddle': strad_rows,
        'l1_items': [it['des'] for it in l1], 'l1_area_mm2': round(sum(it['env'][0] * it['env'][1] for it in l1), 1),
        'l1_capacity_mm2': round(l1_capacity(lock), 1) if l1 else None,
    }


# ---------------------------------------------------------------------------
# straddle copper-gap audit（真实焊盘坐标，来自 probe）
# ---------------------------------------------------------------------------
def straddle_audit(lock):
    probe = json.load(io.open(os.path.join(ROOT, 'hardware', 'pcb', 'eda_footprint_probe_v16.json'), encoding='utf-8'))
    by_lcsc = {it['lcsc']: it for it in probe['items']}
    out = {}
    # U4：引脚行沿 Y（焊盘 y=±2.705，高 1.95）→ 铜距 = 2×2.705 − 1.95
    p = by_lcsc['C15219']
    ys = sorted(set(round(q['y'] * 0.0254, 4) for q in p['pads']))
    row = [y for y in ys if y > 0][0]
    h = max(q['h'] for q in p['pads']) * 0.0254
    out['U4'] = dict(footprint=p.get('footprintName') or 'SOIC-8', pin_rows_mm=ys,
                     cu_gap_mm=round(2 * row - h, 3), body_width_mm=4.0,
                     note='ADuM1200ARZ SOIC-8N（库件）；行距 ±2.705、焊盘长 1.95 → 两侧铜边净距 3.46mm < 6.0mm 隔离带规则')
    # PS1：单排（y=0），pin1/2 初级端、pin4/6 次级端；铜距 = (x4−x2) − pad_w
    p = by_lcsc['C970829']
    pads = {q['n']: q for q in p['pads']}
    x2, x4 = pads['2']['x'] * 0.0254, pads['4']['x'] * 0.0254
    pw = pads['2']['w'] * 0.0254
    out['PS1'] = dict(footprint=p.get('footprintName') or 'PWRM-TH_BXXXXS-2WR3', pins_mm={k: round(v['x'] * 0.0254, 3) for k, v in pads.items()},
                      cu_gap_mm=round((x4 - x2) - pw, 3), body_len_mm=19.65,
                      note='B2412S-2WR3 SIP；pin2(−3.81) 与 pin4(+1.27) 中心距 5.08、焊盘宽 1.8 → 铜边净距 3.28mm < 6.0mm')
    # T1：自绕 EE30，无库几何 → 用规格（行距 25.0mm）估算：引脚排外侧，铜距 ≥ 25 − 焊盘/过孔占位
    out['T1'] = dict(footprint='EE30 卧式 5+5（自绕，待骨架实测）', pin_rows_mm=[-12.5, 12.5],
                     cu_gap_mm=None,
                     note='两排引脚行距 25.0mm（ORDER_CHECKLIST §B）→ 骑带时两侧焊盘铜距可按 ≥6mm 实现；以实测骨架为准')
    for k, v in out.items():
        v['rule_mm'] = 6.0
        v['meets_6mm_rule'] = (v['cu_gap_mm'] is not None and v['cu_gap_mm'] >= 6.0)
    return out


# ---------------------------------------------------------------------------
# MaxRects packing（纯几何容量证明）
# ---------------------------------------------------------------------------
class MaxRects:
    def __init__(self, W, H):
        self.free = [(0.0, 0.0, float(W), float(H))]

    def place_fixed(self, x, y, w, h):
        return self._insert((x, y, x + w, y + h))

    def _insert(self, r):
        fr = []
        for f in self.free:
            if not overlap(f, r):
                fr.append(f)
                continue
            # split along the four sides
            if r[0] > f[0] + 1e-9:
                fr.append((f[0], f[1], r[0], f[3]))
            if r[2] < f[2] - 1e-9:
                fr.append((r[2], f[1], f[2], f[3]))
            if r[1] > f[1] + 1e-9:
                fr.append((f[0], f[1], f[2], r[1]))
            if r[3] < f[3] - 1e-9:
                fr.append((f[0], r[3], f[2], f[3]))
        # prune: remove contained rects
        fr = [a for a in fr if a[2] - a[0] > 1e-6 and a[3] - a[1] > 1e-6]
        keep = []
        for i, a in enumerate(fr):
            contained = False
            for j, b in enumerate(fr):
                if i != j and a[0] >= b[0] - 1e-9 and a[1] >= b[1] - 1e-9 and a[2] <= b[2] + 1e-9 and a[3] <= b[3] + 1e-9:
                    if a != b or j < i:
                        contained = True
                        break
            if not contained:
                keep.append(a)
        self.free = keep
        return True

    def best_position(self, w, h):
        best = None
        for f in self.free:
            fw, fh = f[2] - f[0], f[3] - f[1]
            if w <= fw + 1e-9 and h <= fh + 1e-9:
                score = (min(fw - w, fh - h), max(fw - w, fh - h), f[1], f[0])
                if best is None or score < best[0]:
                    best = (score, (f[0], f[1], w, h))
        return best[1] if best else None

    def insert(self, w, h):
        best = None
        if w <= h:
            cands = [(w, h, 0), (h, w, 90)]
        else:
            cands = [(w, h, 0), (h, w, 90)]
        for (cw, ch, rot) in cands:
            pos = self.best_position(cw, ch)
            if pos is None:
                continue
            f = None
            for fr in self.free:
                if fr[0] <= pos[0] + 1e-9 and fr[1] <= pos[1] + 1e-9 and pos[2] + pos[0] <= fr[2] + 1e-9 and pos[3] + pos[1] <= fr[3] + 1e-9:
                    f = fr
                    break
            sc = (min(pos[2] - 0, 0), 0)
            short = min((f[2] - f[0]) - cw, (f[3] - f[1]) - ch)
            long_ = max((f[2] - f[0]) - cw, (f[3] - f[1]) - ch)
            score = (short, long_, pos[1], pos[0])
            if best is None or score < best[0]:
                best = (score, pos, rot)
        if best is None:
            return None
        _, pos, rot = best
        self._insert((pos[0], pos[1], pos[0] + pos[2], pos[1] + pos[3]))
        return (pos[0], pos[1], pos[2], pos[3], rot)


def pack_scenario(lock, scen):
    w, h = scen['board']
    bm = board_model(w, h)
    strad = straddle_layout(w, h)
    l0, l1 = model_items(lock, scen)

    # blockers per bin
    blockers = {'PRI': [], 'SEC': []}
    for (cx, cy) in bm['holes']:
        sq = (cx - HOLE_R_KEEPOUT, cy - HOLE_R_KEEPOUT, cx + HOLE_R_KEEPOUT, cy + HOLE_R_KEEPOUT)
        for z in ('PRI', 'SEC'):
            binr = bm['pri_bin'] if z == 'PRI' else bm['sec_bin']
            ix = (max(sq[0], binr[0]), max(sq[1], binr[1]), min(sq[2], binr[2]), min(sq[3], binr[3]))
            if ix[2] - ix[0] > 1e-6 and ix[3] - ix[1] > 1e-6:
                blockers[z].append({'des': 'HOLE@%g,%g' % (cx, cy), 'rect': ix})
    for des, r in strad.items():
        for z in ('PRI', 'SEC'):
            binr = bm['pri_bin'] if z == 'PRI' else bm['sec_bin']
            ix = (max(r[0], binr[0]), max(r[1], binr[1]), min(r[2], binr[2]), min(r[3], binr[3]))
            if ix[2] - ix[0] > 1e-6 and ix[3] - ix[1] > 1e-6:
                blockers[z].append({'des': des, 'rect': ix})

    placed, unplaced = [], []
    for z, binr in (('PRI', bm['pri_bin']), ('SEC', bm['sec_bin'])):
        W, H = binr[2] - binr[0], binr[3] - binr[1]
        mr = MaxRects(W, H)
        for b in blockers[z]:
            r = b['rect']
            mr.place_fixed(r[0] - binr[0], r[1] - binr[1], r[2] - r[0], r[3] - r[1])
        zone_items = [it for it in l0 if it['zone'] == z]
        zone_items.sort(key=lambda it: (-(it['env'][0] * it['env'][1]), it['des']))
        for it in zone_items:
            ww, hh = it['env']
            pos = mr.insert(ww, hh)
            if pos is None:
                unplaced.append({'des': it['des'], 'zone': z, 'env': [ww, hh], 'block': it['block']})
                continue
            x, y, pw, ph, rot = pos
            placed.append({'des': it['des'], 'zone': z, 'block': it['block'], 'rot': rot,
                           'rect': [binr[0] + x, binr[1] + y, binr[0] + x + pw, binr[1] + y + ph],
                           'env': [ww, hh]})
    # straddlers fixed
    for des, r in strad.items():
        placed.append({'des': des, 'zone': 'BAND', 'block': 'BAND', 'rot': 0,
                       'rect': list(r), 'env': None, 'fixed': True})
    res = {
        'scenario': scen['id'], 'board': [w, h],
        'placed': placed, 'unplaced': unplaced,
        'n_placed': len(placed), 'n_unplaced': len(unplaced),
        'unplaced_area_mm2': round(sum(u['env'][0] * u['env'][1] for u in unplaced), 1),
        'packing_fraction_of_l0_demand': None,
    }
    l0_area = sum(it['env'][0] * it['env'][1] for it in l0)
    placed_l0 = sum((p['rect'][2] - p['rect'][0]) * (p['rect'][3] - p['rect'][1]) for p in placed if not p.get('fixed'))
    res['packing_fraction_of_l0_demand'] = round(placed_l0 / l0_area, 4) if l0_area else None
    res['l1'] = [dict(des=it['des'], env=it['env']) for it in l1]
    return res


# ---------------------------------------------------------------------------
# validate placement（独立于 packer 的硬校验）
# ---------------------------------------------------------------------------
def validate_placement(pl, lock, scen):
    w, h = pl['board']
    bm = board_model(w, h)
    errs = []
    items = pl['placed']
    board_rect = (0.0, 0.0, float(w), float(h))
    strad_des = {'T1', 'U4', 'PS1'}
    # 1) bounds & band
    for it in items:
        r = it['rect']
        if r[0] < EDGE - 1e-6 or r[1] < EDGE - 1e-6 or r[2] > w - EDGE + 1e-6 or r[3] > h - EDGE + 1e-6:
            errs.append({'type': 'out_of_bounds', 'des': it['des'], 'rect': r})
        iv = inter_area(r, bm['band'])
        if iv > 1e-6 and not it.get('fixed'):
            errs.append({'type': 'band_intrusion', 'des': it['des'], 'area': round(iv, 2)})
        for (cx, cy) in bm['holes']:
            # circle vs rect intersection via closest point
            nx = min(max(cx, r[0]), r[2])
            ny = min(max(cy, r[1]), r[3])
            dist = math.hypot(cx - nx, cy - ny)
            if dist < HOLE_R_KEEPOUT - 1e-6:
                errs.append({'type': 'hole_keepout', 'des': it['des'], 'hole': [cx, cy], 'dist': round(dist, 2)})
    # 2) pairwise overlap (only items whose env declared; straddlers included)
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if overlap(a['rect'], b['rect'], tol=1e-4) and inter_area(a['rect'], b['rect']) > 1e-4:
                errs.append({'type': 'overlap', 'a': a['des'], 'b': b['des'],
                             'area': round(inter_area(a['rect'], b['rect']), 4)})
    return errs


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def run(write_placement=False):
    lock = json.load(io.open(LOCK, encoding='utf-8'))
    report = {
        'version': 'v1.6',
        'generated_by': 'tools/pcb/place_check.py',
        'lock': 'hardware/pcb/footprint_lock_v16.json',
        'gate': {'metric': '次级区占用率 = 次级区包络需求 / 次级区可用面积', 'limit': GATE_SEC, 'scope': 'L0 板面；不含走线通道；OLED 架高不计'},
        'straddle_audit': straddle_audit(lock),
        'scenarios': [],
    }
    pack_results = {}
    for scen in SCENARIOS:
        a = audit(lock, scen)
        p = pack_scenario(lock, scen)
        errs = validate_placement(p, lock, scen) if not p['unplaced'] else []
        a['packing'] = {k: p[k] for k in ('n_placed', 'n_unplaced', 'unplaced_area_mm2', 'packing_fraction_of_l0_demand')}
        a['packing']['unplaced'] = p['unplaced']
        a['packing']['violations'] = errs[:20]
        a['packing']['violations_total'] = len(errs)
        a['packing_pass'] = (p['n_unplaced'] == 0 and len(errs) == 0)
        report['scenarios'].append(a)
        pack_results[scen['id']] = p

    rec = [s for s in report['scenarios'] if s['scenario'] == RECOMMENDED][0]
    report['verdict'] = {
        'flat_160x110': 'FAIL' if not [s for s in report['scenarios'] if s['scenario'] == 'S0_flat_160x110'][0]['gate_sec_le_85'] else 'PASS',
        'recommended': RECOMMENDED,
        'recommended_reason': '平面摆位、不改电路；次级区 %.1f%%（≤85%% 门禁，余量 %.0f mm²；装箱 %d/%d 件，违规 %d）' % (
            rec['occupancy']['SEC'] * 100, rec['margin_sec_mm2'], rec['packing']['n_placed'], rec['packing']['n_placed'] + rec['packing']['n_unplaced'], rec['packing']['violations_total']),
    }
    with io.open(REPORT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
        f.write('\n')

    if write_placement:
        p = pack_results[RECOMMENDED]
        pl = {
            'version': 'v1.6', 'scenario': RECOMMENDED, 'board': p['board'],
            'note': '1:1 包络摆位（纯几何容量装箱，MaxRects；非最终电气布局：相邻/热回路/Kelvin/栅极就近等规则须在 EDA 布局阶段满足）。'
                    '坐标原点左下，mm；rect=[x0,y0,x1,y1]。对应 ECO-008 草案 A2（板框 180×120）。',
            'fixed_straddle': [x for x in p['placed'] if x.get('fixed')],
            'items': [x for x in p['placed'] if not x.get('fixed')],
            'l1': p['l1'],
        }
        with io.open(PLACEMENT, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(pl, f, ensure_ascii=False, indent=1)
            f.write('\n')

    # console
    print('%-20s %-9s %-8s %-8s %-6s %-8s %-8s %-10s %s' % ('scenario', 'board', 'PRI%', 'SEC%', 'gate', 'margin', 'packed', 'unplacedA', 'viol'))
    for s in report['scenarios']:
        print('%-20s %-9s %-8.2f %-8.2f %-6s %-8.1f %-8s %-10.1f %s' % (
            s['scenario'], '%dx%d' % tuple(s['board']), s['occupancy']['PRI'] * 100, s['occupancy']['SEC'] * 100,
            'PASS' if s['gate_sec_le_85'] else 'FAIL', s['margin_sec_mm2'],
            '%d/%d' % (s['packing']['n_placed'], s['packing']['n_placed'] + s['packing']['n_unplaced']),
            s['packing']['unplaced_area_mm2'], s['packing']['violations_total']))
    print('verdict:', json.dumps(report['verdict'], ensure_ascii=False))
    for k, v in report['straddle_audit'].items():
        print('  straddle %-4s cu_gap=%s mm (rule 6.0) meets=%s' % (k, v['cu_gap_mm'], v['meets_6mm_rule']))
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--write-placement', action='store_true')
    a = ap.parse_args()
    run(a.write_placement)
