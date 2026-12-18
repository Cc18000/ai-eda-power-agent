#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
tools/pcb/build_lock.py — v1.6 PCB 前置：生成 hardware/pcb/footprint_lock_v16.json（封装/焊盘/限高锁实表）

数据来源（两级，可核对）：
  1) eda_footprint_probe_v16.json：嘉立创 EDA 4.1.128 客户端库真实封装几何（lib_Footprint.getGeometry，fullBBox，mil→mm）
     → 占位矩形 = (fullBBox, bodyBBox) 外接盒 + 2×guard(0.25mm)（guard = 贴片/插件装配间隙，IPC 常用 0.25mm 档）
  2) 本文件 OVERRIDES / HEIGHT_OVERRIDES：库几何缺失（3 个 LCSC 不在系统库）或库几何不是“成品占位”的件
     （自绕磁环/EE30/薄膜电容/电解/保险丝座/TO-220+散热片/核心板+母座）→ 按规格书/机械尺寸手填，逐条注明来源与置信度。

输出 items[]：des / lcsc / kat（类别）/ zone（PRI|SEC|BAND）/ block / env_mm [w,d] / h_mm / h_src / src /
              mount / counted（是否计入板面 L0 占用）/ level（L0|L1-stack|L1-elev）/ straddle（骑跨器件参数）
用法：python tools/pcb/build_lock.py
"""
import csv
import io
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PROBE = os.path.join(ROOT, 'hardware', 'pcb', 'eda_footprint_probe_v16.json')
BOM = os.path.join(ROOT, 'hardware', 'bom', 'BOM_v1.6.csv')
OUT = os.path.join(ROOT, 'hardware', 'pcb', 'footprint_lock_v16.json')

GUARD = 0.25  # mm, 每侧

# 插件件（库封装为 THT）——mount 字段用；override 件各自带 mount
THT_LCSC = {'C22396880', 'C2967', 'C970829', 'C2566', 'C7437620', 'C206887', 'C54560843',
            'C430457', 'C2691448', 'C2977589', 'C48641779', 'C55565695'}

# ---------------------------------------------------------------------------
# 1) 分区 / 功能块（与 docs/19 §3 的 A–H 块一致；STRADDLE = 跨隔离带）
# ---------------------------------------------------------------------------
BLOCKS = {
    'PRI-A': 'J1 F1 TVS1 Q7 D12 RQ7G C0 C0B C8 C_A7',
    'PRI-B': 'Q1 Q2 Q3 Q4 U2 U3 D7 D8 C4 C5 RG1 RG2 RG3 RG4 RGS1 RGS2 RGS3 RGS4 RIN1 RIN2 RSD1 RSD2 TVS2 TVS3 TVS4 TVS5 C_A2 C_A3 C_DC1 C_DC2 R_DC',
    'PRI-C': 'R9 TVS6 C_A1 U9 C_A6 U10 C_A4',
    'SEC-D': 'D1 D2 D3 D4 NTC1 Q8 Q9 D13 RQ8GS RQ9G RQ9PD L1 C1',
    'SEC-E': 'L2 Q5 D5 C2 C2B R4 U6 RG5 RGS5 RBP1 C_DEC_U6',
    'SEC-F': 'Q6 D6 L3 C3 C3B C3C C3D U5 D9 C6 RG6 RGS6 RIN3 RSD3 C_DEC_U5 Rsh F2 R5',
    'SEC-G': 'U1 U7 U8 RP1 R10 R11 C_BKIN C_OCP R_OCP C_DEC_U8 C_DEC_U7 RS4 C34 R1 R6 RS1 C31 R2 R7 RS2 C32 R3 R8 RS3 C33 C_D1 C_D2 C_D3 J2 J3 J4 J5 K1 K2 D10 RL10 D11 RL11',
    'SEC-H': 'L4 C7 C_A8 C_A10 C_A11 C_A12 U11 C_A5',
    'BAND': 'T1 U4 PS1',
}
BLOCK_DESC = {
    'PRI-A': '输入/防反接（初级左上，靠 J1）',
    'PRI-B': '全桥逆变 + 驱动 + 隔直电容（初级中上）',
    'PRI-C': '初级辅助电源 U9/U10（初级下段）',
    'SEC-D': '整流 + 预充旁路 + L1/C1（次级上方，紧邻 T1 副边）',
    'SEC-E': 'Boost（L2/Q5/D5/C2 簇）',
    'SEC-F': 'Buck + 输出链（L3/Q6/D6/C3 → Rsh → F2 → J2）',
    'SEC-G': '采样/U8 保护/核心板 U1/接口（次级右下安静区）',
    'SEC-H': '次级辅助电源（L4/U11/去耦，贴 PS1 输出）',
    'BAND': '跨隔离带三器件（仅 T1/U4/PS1）',
}

# ---------------------------------------------------------------------------
# 2) 占位矩形覆盖（显式尺寸 → 不用库 fullBBox 的件；改的是“成品包络”）
#    env=(w,d) mm；h=mm；src=来源说明；conf=置信度（high/med/low）
# ---------------------------------------------------------------------------
OVERRIDES = {
    # 9 位占位 / 自绕 / 成品包络与库占位不同
    'F1': dict(env=(26.79, 10.03), h=22.0, conf='med',
               src='保险丝座 C206887(64600001003) 库封装 fullBBox 26.29×9.53 + 0.5 guard；F1 玻璃管 Ø5.2×20 装在座内，不另占位',
               mount='THT', note='BOM 行 F1 + F1-SOCKET 合并为一个占位（EDA 139 件中只有 F1）'),
    'C_DC1': dict(env=(27.0, 7.5), h=16.0, conf='high',
                  src='KEMET R60DN44705030J（C3775356）规格书：L26.5×W7.0×H16.0，P=22.5', mount='THT',
                  note='库无此 LCSC（EDA 仍为 TDK P=15 占位 C3767651）；按成品盒式 26.5×7.0 + 0.25 guard'),
    'C_DC2': dict(env=(27.0, 7.5), h=16.0, conf='high',
                  src='同 C_DC1（KEMET R60，C3775356）', mount='THT'),
    'C2': dict(env=(17.0, 17.0), h=20.5, conf='med',
               src='D16×20 P=7.5（C5178523，EDA 占位 C150382）；D16 标称 +1.0 套管/公差 → 17.0 方包络', mount='THT'),
    'C3': dict(env=(17.0, 17.0), h=20.5, conf='med',
               src='同 C2（D16×20 P=7.5）', mount='THT'),
    'T1': dict(env=(35.0, 27.0), h=18.0, conf='low',
               src='EE30/15/7 卧式骨架 5+5（P5.0/行距 25.0，ORDER_CHECKLIST §B）；EDA 现为 EE19 占位。待买 1 套骨架实测后锁定',
               mount='THT', note='跨隔离带；原边引脚朝左、副边朝右；本体下全层无铜 + 中心开槽'),
    'L1': dict(env=(30.0, 30.0), h=13.5, conf='med',
               src='T106-26 OD26.9×ID14.5×H11.1 + 49T×0.8mm 单层绕线（成品外径≈28.6）+1.4 引脚/间隙', mount='THT'),
    'L2': dict(env=(46.5, 46.5), h=17.5, conf='med',
               src='T157-26 OD39.9×ID24.1×H14.5 + 98T×1.2mm 2 层（窗口 41.6% 填充、径向 build≈2.6 → 成品 OD≈45.1）+1.4 引脚/间隙', mount='THT'),
    'L3': dict(env=(49.0, 49.0), h=18.5, conf='med',
               src='T157-26 OD39.9×ID24.1×H14.5 + 145T×1.2mm 3 层（径向 build≈4.0 → 成品 OD≈47.8）+1.2 引脚/间隙', mount='THT'),
    # TO-220 立式 + 15×10×20 散热片（HS1–HS6）合并包络
    'Q1': dict(env=(15.5, 17.5), h=20.5, conf='med', hs=True,
               src='TO-220 立式（库 fullBBox 10.86×6.15）+ HS 15×10×20 U 型带针（片厚 10 沿板面方向、间隙 1.0）→ 15.0×17.15 + guard', mount='THT'),
    'Q2': dict(env=(15.5, 17.5), h=20.5, conf='med', hs=True, src='同 Q1（HS2）', mount='THT'),
    'Q3': dict(env=(15.5, 17.5), h=20.5, conf='med', hs=True, src='同 Q1（HS3）', mount='THT'),
    'Q4': dict(env=(15.5, 17.5), h=20.5, conf='med', hs=True, src='同 Q1（HS4）', mount='THT'),
    'Q5': dict(env=(15.5, 17.5), h=20.5, conf='med', hs=True, src='同 Q1（HS5）', mount='THT'),
    'Q6': dict(env=(15.5, 17.5), h=20.5, conf='med', hs=True, src='同 Q1（HS6）', mount='THT'),
    # 核心板 + 母座：只占一个 U1 包络；H1/H2 在包络内（架高 8.5），不单独摆位
    'U1': dict(env=(54.09, 23.61), h=10.1, conf='high', mount='THT-HDR',
               src='库封装 LCKFB-DKX-STM32F103C8T6 40P fullBBox 53.59×23.11 + 0.5 guard；H1/H2 母座 2×20P 立高 8.5（C2977589）+ 核心板 1.6 = 10.1',
               note='核心板架在 H1/H2 上；其下方 8.5mm 净空可用于低矮贴片（方案 C，见 docs/21 §6）'),
}

# ---------------------------------------------------------------------------
# 3) 高度表（mm）：库件按封装典型值/规格书；h_src 注明
# ---------------------------------------------------------------------------
H_BY_LCSC = {
    'C22396880': (10.1, 'H1/H2 立高 8.5 + 核心板 1.6'),
    'C2960': (1.75, 'SOIC-8 典型 1.75'),
    'C15219': (1.75, 'SOIC-8 典型 1.75'),
    'C2967': (4.2, 'DIP-14 直插（不配座）本体 3.3 + 引脚弯 0.9'),
    'C5804606': (1.75, 'SOIC-8 典型 1.75'),
    'C2060768': (1.75, 'SOIC-8 典型 1.75'),
    'C67470': (1.75, 'SOIC-8 典型 1.75'),
    'C347282': (2.4, 'TO-252 典型 2.3–2.4'),
    'C2992579': (2.4, 'TO-252 典型 2.3–2.4'),
    'C970829': (10.2, 'B2412S-2WR3 SIP 规格书高 10.2'),
    'C2566': (20.5, 'TO-220 立式 + HS 15×10×20（高 20 + 引脚/装配 0.5）'),
    'C400894': (2.4, 'TO-252 典型 2.3–2.4'),
    'C727149': (1.1, 'SOT-23 典型 1.1'),
    'C52191496': (2.6, 'SMA 塑封 2.3 + 焊端 0.3'),
    'C142454': (2.6, 'SMA 塑封 2.3 + 焊端 0.3'),
    'C7437620': (2.2, 'DO-35 玻封 Ø2.0'),
    'C2295': (1.1, '0805 LED 典型 1.1'),
    'C2297': (1.1, '0805 LED 典型 1.1'),
    'C541639': (1.2, 'SOD-123 典型 1.2'),
    'C178227': (2.6, 'SMB 塑封 2.3 + 焊端 0.3'),
    'C143131': (2.6, 'SMA 塑封 2.3 + 焊端 0.3'),
    'C283898': (2.6, 'SMA 塑封 2.3 + 焊端 0.3'),
    'C206887': (22.0, '5×20 保险丝座带防护盖估 22（含盖）；到料实测'),
    'C49326266': (1.4, '2920 PTC 规格书 1.4'),
    'C54560843': (17.5, 'MF72 15D-15 圆片 Ø17.5 立贴（片厚 6）'),
    'C84608': (4.2, 'SWPA5040 规格书高 4.0 + 焊端'),
    'C3291472': (13.0, 'D10×12.5 固态 + 底座 0.5'),
    'C49678': (1.25, '0805 X7R 100nF/50V 典型 1.25'),
    'C46550472': (13.5, 'D10×13 固态 + 底座 0.5'),
    'C55565695': (11.5, '5×11 直插电解'),
    'C83170': (1.25, '0805 典型 1.25'),
    'C94121': (1.25, '0805 典型 1.25'),
    'C28233': (1.25, '0805 典型 1.25'),
    'C141772': (1.25, '0805 1µF/50V 典型 1.25'),
    'C15850': (1.6, '0805 10µF/25V 典型 1.6'),
    'C89632': (2.0, '1206 10µF/50V 典型 1.8–2.0'),
    'C273672': (1.0, '0805 100pF C0G 典型 1.0'),
    'C5127854': (0.7, '2512 合金电阻典型 0.6–0.7'),
    'C175352': (0.7, '2512 典型 0.6–0.7'),
    'C175347': (0.7, '2512 典型 0.6–0.7'),
    'C175252': (0.7, '2512 典型 0.6–0.7'),
    'C149504': (0.6, '0805 厚膜 0.5–0.6'),
    'C27834': (0.6, '0805 厚膜 0.5–0.6'),
    'C17414': (0.6, '0805 厚膜 0.5–0.6'),
    'C17667': (0.6, '0805 厚膜 0.5–0.6'),
    'C17395': (0.6, '0805 厚膜 0.5–0.6'),
    'C17408': (0.6, '0805 厚膜 0.5–0.6'),
    'C96347': (0.6, '0805 厚膜 0.5–0.6'),
    'C17513': (0.6, '0805 厚膜 0.5–0.6'),
    'C48641779': (10.0, '3296W 多圈 3/8" 方形高 9.53 + 螺杆'),
    'C430457': (13.0, 'DB2EVC-5.08 板端座高估 13（到料实测）'),
    'C2691448': (8.5, '1×4P 2.54 排针立高 8.5'),
    'C49023391': (5.0, 'TS-1187 6×6×5'),
    'C2977589': (8.5, '2×20P 母座立高 8.5（BOM 标注）'),
}

# 并入主包络的 BOM 伴随件（不进 EDA 139，不单独摆位；只在表里留档）
MERGED = [
    dict(des='F1-SOCKET', merged_into='F1', src='保险丝座 C206887 即 F1 占位（座体 26.29×9.53 + 0.5 guard）'),
    dict(des='H1', merged_into='U1', src='2×20P 母座一排（库 fullBBox 51.31×5.33），投影在 U1 包络内；立高 8.5'),
    dict(des='H2', merged_into='U1', src='同 H1'),
]

# 板面之外的结构/机械件（不进 139，但进占位/限高表）
MECH_ITEMS = [
    dict(des='OLED', env_mm=(27.0, 27.0), h=4.0, level='L1-elev', counted=False, mount='MODULE-STANDOFF',
         src='OLED 模块 27×27 投影（docs/19 §1.2）；ST5–ST8 尼龙柱 5+6=11mm 架高',
         note='架高件不计板面 L0 占用；顶面高 ≈ 11+1.6+2 ≈ 15；与核心板顶面器件干涉见 docs/21 §5 (H-01)'),
    dict(des='HS7', env_mm=(15.5, 10.5), h=20.0, level='L1-spare', counted=False, mount='SPARE',
         src='HS7/HS8 为 8 只中的 2 只备件（Q1–Q6 只用 HS1–HS6）', note='不落板'),
    dict(des='HS8', env_mm=(15.5, 10.5), h=20.0, level='L1-spare', counted=False, mount='SPARE',
         src='同 HS7', note='不落板'),
]


def load_probe():
    with io.open(PROBE, encoding='utf-8') as f:
        d = json.load(f)
    return {it['lcsc']: it for it in d['items']}


def load_bom_rows():
    rows = list(csv.DictReader(io.open(BOM, encoding='utf-8-sig')))
    by_des = {}
    for r in rows:
        for d in [x.strip() for x in r['Designator'].split(',') if x.strip()]:
            by_des[d] = r
    return rows, by_des


def main():
    probe = load_probe()
    rows, by_des = load_bom_rows()

    des2block = {}
    for b, s in BLOCKS.items():
        for d in s.split():
            if d in des2block:
                raise SystemExit('duplicate block assignment: ' + d)
            des2block[d] = b
    zone_of_block = lambda b: 'PRI' if b.startswith('PRI') else ('SEC' if b.startswith('SEC') else 'BAND')

    # EDA 139 件（与 hardware/eda/main_power/BOM_main_power.csv 对照过）
    eda = []
    for r in csv.DictReader(io.open(os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'BOM_main_power.csv'), encoding='utf-8-sig')):
        eda += [x.strip() for x in r['Designators'].split(',') if x.strip()]
    eda = sorted(eda)
    missing = [d for d in eda if d not in des2block]
    extra = [d for d in des2block if d not in eda]
    if missing or extra:
        raise SystemExit('block table != EDA 139 parts: missing=%s extra=%s' % (missing, extra))

    items = []
    for des in eda:
        blk = des2block[des]
        r = by_des[des]
        lcsc = (r['LCSC'] or '').strip()
        ovr = OVERRIDES.get(des)
        rec = {'des': des, 'lcsc': lcsc, 'zone': zone_of_block(blk), 'block': blk,
               'kat': r['Category'], 'value': r['Value_or_Spec'][:60]}
        if ovr and 'merged' in ovr:
            rec.update({'merged_into': ovr['merged'], 'src': ovr['src'], 'h_mm': ovr.get('h'), 'counted': False})
            items.append(rec)
            continue
        if ovr and 'env' in ovr:
            w, d = ovr['env']
            rec.update({'env_mm': [w, d], 'h_mm': ovr['h'], 'h_src': ovr['src'], 'src': 'override', 'src_note': ovr['src'],
                        'conf': ovr['conf'], 'mount': ovr.get('mount', 'SMD'), 'counted': True})
            rec['note'] = ovr.get('note', '')
        else:
            p = probe.get(lcsc)
            if not p or p['status'] != 'ok':
                raise SystemExit('no geometry for %s (%s) — add OVERRIDES entry' % (des, lcsc))
            fb, bb = p['fullBBox_mm'], p['bodyBBox_mm']
            x0, x1 = min(fb['minX'], bb['minX']), max(fb['maxX'], bb['maxX'])
            y0, y1 = min(fb['minY'], bb['minY']), max(fb['maxY'], bb['maxY'])
            w, d = round((x1 - x0) + 2 * GUARD, 3), round((y1 - y0) + 2 * GUARD, 3)
            hs = H_BY_LCSC.get(lcsc)
            if not hs:
                raise SystemExit('no height for %s (%s) — add H_BY_LCSC entry' % (des, lcsc))
            rec.update({'env_mm': [w, d], 'h_mm': hs[0], 'h_src': hs[1], 'src': 'eda_lib',
                        'fp': p.get('footprintName') or '', 'fp_name': p.get('name') or '',
                        'mount': 'THT' if lcsc in THT_LCSC else 'SMD',
                        'counted': True})
        rec.setdefault('conf', 'high')
        rec['pads'] = (probe.get(lcsc) or {}).get('padCount') if rec['src'] == 'eda_lib' else len(des)
        items.append(rec)

    for m in MECH_ITEMS:
        mm = dict(m, lcsc='', zone='SEC', block='SEC-G', kat='结构/机械', src_type='mech')
        mm['h_mm'] = mm.pop('h')
        mm['env_mm'] = list(mm['env_mm'])
        items.append(mm)
    merged_list = [dict(m) for m in MERGED]

    lock = {
        'version': 'v1.6',
        'generated_by': 'tools/pcb/build_lock.py',
        'probe': 'hardware/pcb/eda_footprint_probe_v16.json',
        'guard_mm': GUARD,
        'env_rule': 'env_mm = (fullBBox ∪ bodyBBox) 外接盒 + 2×guard（eda_lib）；override 件按 src_note',
        'board': {'w': 160, 'h': 110, 'origin': 'bottom-left, X→右, Y→上, 单位 mm'},
        'band': {'x0': 50.0, 'x1': 56.0, 'slot_x0': 52.0, 'slot_x1': 54.0, 'note': '6mm 隔离带（全层无铜）；中心 2mm 铣槽（槽边到铜 ≥2.0mm）'},
        'blocks': [{'id': b, 'desc': BLOCK_DESC[b], 'zone': zone_of_block(b)} for b in BLOCKS],
        'merged_items': merged_list,
        'items': items,
    }
    with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(lock, f, ensure_ascii=False, indent=1)
        f.write('\n')

    # ---- console summary ----
    counted = [it for it in items if it.get('counted')]
    print('lock written: %s' % OUT)
    print('items=%d (EDA 139 + mech %d); counted(L0)=%d; merged_into=%s' % (
        len(items), len(MECH_ITEMS), len(counted), ['%s->%s' % (m['des'], m['merged_into']) for m in merged_list]))
    for b in BLOCKS:
        xs = [it for it in items if it['block'] == b and it.get('counted')]
        area = sum(it['env_mm'][0] * it['env_mm'][1] for it in xs)
        print('  %-6s %2d 件  env 合计 %8.1f mm2  max h=%.1f' % (b, len(xs), area, max(it['h_mm'] for it in xs)))
    from collections import Counter
    print('src:', dict(Counter(it.get('src', 'merged') for it in items if it.get('counted'))))


if __name__ == '__main__':
    sys.exit(main())
