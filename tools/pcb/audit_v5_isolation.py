#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_v5_isolation.py — v5.0 布局（v4.2，129 件）隔离域审计（只读）

做三件事（全部基于真实 EDA 焊盘几何 geom_v5.json + placement_v5.json + 网表网络名）：
  1. 由网表连通性（跳过隔离器件 T1/PS1/U4）从 PGND / GND 出发传播出 PRI / SEC 两个域；
     检查是否有网同时属于两域（原理图隔离 breach）、是否有网无法归类。
  2. 逐器件按引脚网络判定所属域；与 placement_v5 的 role 对比；
     列出所有「跨域器件」（引脚同时落在 PRI 与 SEC 的器件）。
  3. 焊盘级隔离带审计：对每个焊盘算绝对矩形，检查
       - PRI 域焊盘是否有 x_max > 37.5（侵入隔离带或落到次级侧）；
       - SEC 域焊盘是否有 x_min < 43.5（侵入隔离带或落到初级侧）；
     并把跨域器件（T1/PS1/U4）各引脚的域别、x 范围、距带边距离逐脚列出。
     最后给出「可布线性」判据：同一网络若同时有 PRI 侧与 SEC 侧的焊盘落在带两侧，
     且网络本身不属于跨域器件的合法桥接引脚 → 该网络必然需要走线穿过 6mm 全层禁铜带 → 无法布线。

输出：hardware/pcb/isolation_audit_v5.json + docs/research/isolation_audit_v5.md
用法：python tools/pcb/audit_v5_isolation.py [v5|v51]  (默认 v5)
"""
from __future__ import annotations
import json, os, collections, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
GEOM = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v42', 'reports', 'geom_v5.json')
TAG = sys.argv[1] if len(sys.argv) > 1 else 'v5'
PLACE = os.path.join(ROOT, 'hardware', 'pcb', 'placement_%s.json' % TAG)
OUT_JSON = os.path.join(ROOT, 'hardware', 'pcb', 'isolation_audit_%s.json' % TAG)
DOC = os.path.join(ROOT, 'docs', 'research', 'isolation_audit_v5.md')

BAND = (37.5, 43.5)
ISOLATORS = ('T1', 'PS1', 'U4')
EPS = 1e-6


def rot_xy(dx, dy, w, h, rot):
    if rot == 90:
        return dy, -dx, h, w
    if rot == 180:
        return -dx, -dy, w, h
    if rot == 270:
        return -dy, dx, h, w
    return dx, dy, w, h


def pad_abs(it, p):
    dx, dy, w, h = rot_xy(p['dx'], p['dy'], p['w'], p['h'], it['rot'])
    cx, cy = it['x_mm'] + dx, it['y_mm'] + dy
    return [round(cx - w / 2, 4), round(cy - h / 2, 4), round(cx + w / 2, 4), round(cy + h / 2, 4)]


def main():
    geom = json.load(open(GEOM, encoding='utf-8'))
    pl = json.load(open(PLACE, encoding='utf-8'))
    items = {it['des']: it for it in pl['items']}

    allnets = collections.defaultdict(set)
    for d, gd in geom.items():
        for p in gd['pads']:
            if p['net']:
                allnets[p['net']].add(d)

    def reach(seed):
        nets, parts = {seed}, set()
        stack = [seed]
        while stack:
            n = stack.pop()
            for d in allnets[n]:
                if d in ISOLATORS or d in parts:
                    continue
                parts.add(d)
                for p in geom[d]['pads']:
                    if p['net'] and p['net'] not in nets:
                        nets.add(p['net'])
                        stack.append(p['net'])
        return nets, parts

    pri_nets, pri_parts = reach('PGND')
    sec_nets, sec_parts = reach('GND')
    overlap = sorted(pri_nets & sec_nets)
    unclassified = sorted(set(allnets) - pri_nets - sec_nets)

    def domain_of_net(n):
        if n in pri_nets and n in sec_nets:
            return 'BOTH'
        if n in pri_nets:
            return 'PRI'
        if n in sec_nets:
            return 'SEC'
        return ''

    # 器件域别
    dev_domain = {}
    for d, gd in geom.items():
        doms = {domain_of_net(p['net']) for p in gd['pads'] if p['net']}
        dev_domain[d] = ','.join(sorted(x for x in doms if x))

    crossers = sorted(d for d in geom if ',' in dev_domain[d] or 'BOTH' in dev_domain[d])
    role_mismatch = []
    for d, it in items.items():
        role = it.get('role', '')
        dom = dev_domain.get(d, '')
        exp = ''
        if role in ('primary',):
            exp = 'PRI'
        elif role in ('secondary',):
            exp = 'SEC'
        elif role == 'crosser':
            exp = ','.join(sorted(['PRI', 'SEC'])) if d in ISOLATORS else ''
        if role in ('primary', 'secondary') and dom != exp:
            role_mismatch.append({'des': d, 'role': role, 'placement_domain': dom})

    # 焊盘审计
    pad_viol = []
    crosser_pins = {}
    for d, gd in geom.items():
        it = items[d]
        for p in gd['pads']:
            if not p['net']:
                continue
            r = pad_abs(it, p)
            dom = domain_of_net(p['net'])
            rec = {'des': d, 'pin': p['num'], 'net': p['net'], 'domain': dom,
                   'side': it['side'], 'x0': r[0], 'x1': r[2]}
            if dom == 'PRI':
                if r[2] > BAND[0] + EPS:
                    pad_viol.append(dict(rec, reason='PRI pad x1 %.2f > band left %.1f' % (r[2], BAND[0])))
            elif dom == 'SEC':
                if r[0] < BAND[1] - EPS:
                    pad_viol.append(dict(rec, reason='SEC pad x0 %.2f < band right %.1f' % (r[0], BAND[1])))
            if d in ISOLATORS:
                if dom == 'PRI':
                    side_ok = r[2] <= BAND[0] or (r[0] < BAND[1] and r[2] > BAND[0])
                else:
                    side_ok = r[0] >= BAND[1] or (r[0] < BAND[1] and r[2] > BAND[0])
                crosser_pins.setdefault(d, []).append(dict(rec, rect=r, side_ok=side_ok))

    # 同网络焊盘跨带可达性：网内 PRI/SEC 焊盘落在同一侧？
    stranded_nets = []
    for n, devs in sorted(allnets.items()):
        pads = []
        for d in devs:
            it = items[d]
            for p in geom[d]['pads']:
                if p['net'] != n:
                    continue
                r = pad_abs(it, p)
                pads.append((d, p['num'], it['side'], r))
        # 初级域根网或次级域根网不需要跨带；跨带器件（T1/PS1/U4）的引脚网络按其引脚所在侧判定
        dom = domain_of_net(n)
        if dom == 'PRI':
            bad = [x for x in pads if x[3][2] > BAND[0] + EPS]
        elif dom == 'SEC':
            bad = [x for x in pads if x[3][0] < BAND[1] - EPS]
        else:
            continue
        if bad:
            stranded_nets.append({'net': n, 'domain': dom,
                                  'pads_wrong_side': [{'des': x[0], 'pin': x[1], 'side': x[2],
                                                       'x0': x[3][0], 'x1': x[3][2]} for x in bad]})

    # 汇总
    res = {
        'version': ('v5.0' if TAG == 'v5' else 'v5.1') + ' (v4.2 schematic: 129 parts / 65 nets)',
        'band_x_mm': list(BAND),
        'isolators_assumed': list(ISOLATORS),
        'domains': {
            'pri_nets': sorted(pri_nets), 'sec_nets': sorted(sec_nets),
            'overlap_nets': overlap, 'unclassified_nets': unclassified,
            'pri_parts': len(pri_parts), 'sec_parts': len(sec_parts),
        },
        'crossers_detected': crossers,
        'crosser_pins': crosser_pins,
        'role_mismatch': role_mismatch,
        'pad_violations': pad_viol,
        'stranded_nets': stranded_nets,
        'counts': {
            'pad_violations': len(pad_viol),
            'components_with_wrong_side_pads': len({v['des'] for v in pad_viol}),
            'stranded_nets': len(stranded_nets),
        },
    }
    json.dump(res, open(OUT_JSON, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('PRI nets %d / SEC nets %d / overlap %s / unclassified %s' % (len(pri_nets), len(sec_nets), overlap, unclassified))
    print('crossers detected:', crossers)
    print('role mismatch:', role_mismatch)
    print('pad violations: %d (components %d)' % (len(pad_viol), res['counts']['components_with_wrong_side_pads']))
    for v in pad_viol:
        print('  ', v['des'], 'pin', v['pin'], v['net'], v['domain'], v['side'],
              'x[%.2f,%.2f]' % (v['x0'], v['x1']), '|', v['reason'])
    print('stranded nets: %d' % len(stranded_nets))
    for s in stranded_nets:
        print('  ', s['net'], s['domain'], [(x['des'], x['pin'], x['x1']) for x in s['pads_wrong_side']])


if __name__ == '__main__':
    main()
