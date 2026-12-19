#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
tools/eda/main_power/pcb_probe.py — v1.6 PCB 前置探针（嘉立创 EDA CLI，真实执行，不产 Gerber）

流程（全部在工程副本 D:/work/YJ/Lceda_Pro/projects/MainPower_PCB_probe 上做，不改已签核的
hardware/eda/main_power/MainPower_24V_Isolated）：
  1) pcb_10_link_import.js：dmt_Board.createBoard(sch, pcb) 把原理图与 PCB1 纳入同一 Board，
     再 pcb_Document.importChanges(schUuid, true) 无头导入 → 139 器件 / 74 网
  2) 由 hardware/pcb/placement_v16.json 生成 Step 2 的注入配置（占位框中心 → 封装原点，mm→mil，y 翻转），
     在 pcb_20_place.tmpl.js 里：4 层铜 + 板框层(11) 180×120 折线 + 139 件粗摆
  2.5) pcb_25_mech.tmpl.js：按 docs/21 §3 坐标试做机械要素——4×M3 非金属化安装孔（MULTI 焊盘 Ø3.2mm）、
     孔禁布圆 r=4.6mm（4 个 MULTI 禁止区域）、隔离带禁布 50..56mm×全高（MULTI 禁止区域）、
     隔离铣槽 52..54mm×全高引导线（机械层 14 闭合折线）
  2.6) pcb_26_copper.tmpl.js：走线/过孔/覆铜 能力探针——2 脚顶层网络 2 段狗腿走线（14mil 走廊）+
     GND 通孔 Ø12/24mil + 底层 GND 实心覆铜 55×43mm（rebuildAllCopperRegions），记录 DRC 前后摘要
  3) pcb_30_check.js：回读叠层/器件/板框/机械要素/铜层探针/网络/PCB 网表/PCB 级 DRC（未布线预期不通过）
最后把副本工程复制回 hardware/eda/main_power_pcb/MainPower_PCB_probe/ 并落 *_report.json 与 probe_summary.json

用法：python tools/eda/main_power/pcb_probe.py [--cli <lceda-pro>] [--workdir D:/work/YJ/Lceda_Pro/projects]
        [--board 180x120] [--keep-session]
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WORKDIR = 'D:/work/YJ/Lceda_Pro/projects'
PROJ = 'MainPower_PCB_probe'
SRC_PROJECT = os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'MainPower_24V_Isolated')
OUT_DIR = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb')
PLACEMENT = os.path.join(ROOT, 'hardware', 'pcb', 'placement_v16.json')
VERIFY = os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'verify_main.json')
TMP = os.path.join(ROOT, '.workbuddy', 'overnight', 'tmp_pcb', 'pcb_probe')
JS_LINK = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_10_link_import.js')
JS_PLACE_TPL = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_20_place.tmpl.js')
JS_MECH_TPL = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_25_mech.tmpl.js')
JS_COPPER_TPL = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_26_copper.tmpl.js')
JS_CHECK = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_30_check.js')
MECH = {
    'hole_d_mm': 3.2,              # 4×M3 安装孔（非金属化；docs/21 §3.2）
    'hole_inset_mm': 6.0,          # 孔心距板边
    'hole_keepout_r_mm': 4.6,      # 孔边 ≥3.0 无铜 → r = 3.2/2 + 3.0
    'region_rules': [2, 5, 6, 7, 8],  # NO_COMPONENTS / NO_WIRES / NO_FILLS / NO_POURS / NO_INNER_ELECTRICAL_LAYERS
    'region_line_mil': 10,
    'band_x0_mm': 50.0, 'band_x1_mm': 56.0,   # 隔离带 6.0 mm 全高（docs/21 §3.3）
    'slot_x0_mm': 52.0, 'slot_x1_mm': 54.0,   # 铣槽 2.0 mm 全高（机械层引导线）
    'slot_layer': 14, 'slot_width_mil': 10,
}
# Step 2.6 走线/过孔/覆铜能力探针参数（只做能力验证，不是正式布线）
COPPER = {
    'track_width_mil': 12,
    'track_margin_mil': 14,      # 线中心到异网焊盘外接圆的净空（RECT 用半对角线）
    'track_edge_mm': 0.4,
    'track_gap_step_mil': 10,
    'track_gap_max_mil': 2000,
    'via_net': 'GND',
    'via_hole_mil': 12, 'via_dia_mil': 24,
    'via_grid_mm': 2, 'via_margin_mm': 10, 'via_hole_clear_mm': 9.2,
    'pour_net': 'GND', 'pour_layer': 2, 'pour_name': 'PROBE_GND_POUR',
    'pour_fill': 'solid', 'pour_preserve_silos': False, 'pour_priority': 0, 'pour_line_mil': 10,
    'pour_rect_mm': [123.0, 63.0, 166.0, 118.0],   # SEC 区 55×43 mm（避开隔离带 50..56 与孔禁布）
}


def load_json(p):
    return json.loads(io.open(p, encoding='utf-8').read())


def write_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')


def run_cli(cli, args, timeout=120):
    r = subprocess.run([cli] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    return r


def parse_cli_json(txt):
    i = txt.find('{"ok"')
    if i < 0:
        return None
    try:
        return json.loads(txt[i:])
    except Exception:
        # 末尾可能有杂行，截到最后一个 }
        j = txt.rfind('}')
        try:
            return json.loads(txt[i:j + 1])
        except Exception:
            return None


def list_sessions(cli):
    r = run_cli(cli, ['session', 'list'], 60)
    j = parse_cli_json(r.stdout)
    return (j or {}).get('value') or []


def close_stale_sessions(cli, proj_path):
    norm = proj_path.replace('\\', '/')
    for s in list_sessions(cli):
        if s.get('status') == 'alive' and (s.get('path') or '').replace('\\', '/') == norm:
            run_cli(cli, ['session', 'close', s['sessionId']], 60)


def open_project(cli, proj_path):
    r = run_cli(cli, ['open', '--path', proj_path, '--headless', 'true'], 120)
    j = parse_cli_json(r.stdout)
    if not j or not j.get('ok') or not (j.get('value') or {}).get('sessionId'):
        raise RuntimeError('open failed: %s\n%s' % (r.stdout[-800:], r.stderr[-400:]))
    return j['value']['sessionId']


def invoke_js(session, js_path, timeout_s):
    r = run_cli(cli_global, ['invoke', '--session', session, '--code-file', js_path, '--timeout', str(timeout_s)], timeout_s / 1000.0 + 60)
    j = parse_cli_json(r.stdout)
    if not j:
        raise RuntimeError('invoke no json for %s:\n%s\n%s' % (os.path.basename(js_path), r.stdout[-1200:], r.stderr[-600:]))
    if not j.get('ok'):
        raise RuntimeError('invoke error for %s: %s' % (os.path.basename(js_path), json.dumps(j.get('error'), ensure_ascii=False)[:800]))
    return j.get('value')


def _rmtree(p):
    """删除本脚本自己生成的工程副本目录（可再生）。某些运行环境会拦截 shutil.rmtree（回收站失败），
    此处回退为自底向上逐文件删除。"""
    if not os.path.isdir(p):
        return
    try:
        shutil.rmtree(p)
        return
    except OSError:
        pass
    for base, dirs, files in os.walk(p, topdown=False):
        for fn in files:
            try:
                os.remove(os.path.join(base, fn))
            except OSError:
                pass
        for dn in dirs:
            try:
                os.rmdir(os.path.join(base, dn))
            except OSError:
                pass
    try:
        os.rmdir(p)
    except OSError:
        pass


def prepare_project(workdir, cli):
    target = os.path.join(workdir, PROJ)
    _rmtree(target)
    if os.path.isdir(target):
        # 上一次无头会话可能仍持有工程副本句柄 → 停掉 lceda-pro 服务后重试清理（副本可再生）
        run_cli(cli, ['stop'], 60)
        time.sleep(3)
        _rmtree(target)
    if os.path.isdir(target):
        raise SystemExit('cannot clean old probe project: %s' % target)
    shutil.copytree(SRC_PROJECT, target)
    old = os.path.join(target, 'MainPower_24V_Isolated.eprj3')
    new = os.path.join(target, PROJ + '.eprj3')
    if os.path.isfile(old):
        os.rename(old, new)
    # 改名（与目录/文件名一致，避免会话标题与工程树名称不一致）
    p = load_json(new)
    p['name'] = PROJ
    with io.open(new, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(p, ensure_ascii=False, indent=2))
    return target, new


def build_cfg(placement, w_mm, h_mm):
    items = []
    for it in placement.get('items', []):
        r = it['rect']
        items.append({
            'des': it['des'], 'zone': it.get('zone'), 'block': it.get('block'),
            'rot': int(round(float(it.get('rot', 0)))),
            'x_mm': round((r[0] + r[2]) / 2.0, 4), 'y_mm': round((r[1] + r[3]) / 2.0, 4),
            'env': it.get('env'), 'fixed': False,
        })
    for it in placement.get('fixed_straddle', []):
        r = it['rect']
        items.append({
            'des': it['des'], 'zone': it.get('zone'), 'block': it.get('block'),
            'rot': int(round(float(it.get('rot', 0)))),
            'x_mm': round((r[0] + r[2]) / 2.0, 4), 'y_mm': round((r[1] + r[3]) / 2.0, 4),
            'env': None, 'fixed': True,
        })
    bad = [it['des'] for it in items if not (0 <= it['x_mm'] <= w_mm and 0 <= it['y_mm'] <= h_mm)]
    if bad:
        raise SystemExit('placement out of board frame: %s' % bad[:8])
    return {'board': {'w_mm': w_mm, 'h_mm': h_mm}, 'outline_width_mil': 10, 'items': items}


def parse_board_arg(s):
    m = re.match(r'^(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)$', s.strip())
    if not m:
        raise SystemExit('bad --board %s (expect WxH mm, e.g. 180x120)' % s)
    return float(m.group(1)), float(m.group(2))


def build_mech_cfg(w_mm, h_mm):
    """Step 2.5 机械要素注入配置：4 角安装孔 + 孔禁布圆 + 隔离带禁布 + 铣槽引导线（全高）"""
    inset = MECH['hole_inset_mm']
    holes = [
        {'x_mm': inset, 'y_mm': inset},
        {'x_mm': w_mm - inset, 'y_mm': inset},
        {'x_mm': inset, 'y_mm': h_mm - inset},
        {'x_mm': w_mm - inset, 'y_mm': h_mm - inset},
    ]
    return {
        'board': {'w_mm': w_mm, 'h_mm': h_mm},
        'hole_d_mm': MECH['hole_d_mm'],
        'holes': holes,
        'hole_keepout_r_mm': MECH['hole_keepout_r_mm'],
        'hole_rules': list(MECH['region_rules']),
        'band': {'x0_mm': MECH['band_x0_mm'], 'y0_mm': 0.0, 'x1_mm': MECH['band_x1_mm'], 'y1_mm': h_mm},
        'band_rules': list(MECH['region_rules']),
        'region_line_mil': MECH['region_line_mil'],
        'slot': {'x0_mm': MECH['slot_x0_mm'], 'y0_mm': 0.0, 'x1_mm': MECH['slot_x1_mm'], 'y1_mm': h_mm},
        'slot_layer': MECH['slot_layer'],
        'slot_width_mil': MECH['slot_width_mil'],
    }


def build_copper_cfg(w_mm, h_mm):
    """Step 2.6 走线/过孔/覆铜 能力探针注入配置"""
    inset = MECH['hole_inset_mm']
    holes = [[inset, inset], [w_mm - inset, inset], [inset, h_mm - inset], [w_mm - inset, h_mm - inset]]
    return {
        'board': {'w_mm': w_mm, 'h_mm': h_mm},
        'band_x0_mm': MECH['band_x0_mm'], 'band_x1_mm': MECH['band_x1_mm'],
        'holes_mm': holes,
        'track': {'layer': 1, 'width_mil': COPPER['track_width_mil'], 'margin_mil': COPPER['track_margin_mil'],
                  'edge_mm': COPPER['track_edge_mm'], 'gap_step_mil': COPPER['track_gap_step_mil'],
                  'gap_max_mil': COPPER['track_gap_max_mil']},
        'via': {'net': COPPER['via_net'], 'hole_mil': COPPER['via_hole_mil'], 'dia_mil': COPPER['via_dia_mil'],
                'grid_mm': COPPER['via_grid_mm'], 'margin_mm': COPPER['via_margin_mm'],
                'hole_clear_mm': COPPER['via_hole_clear_mm']},
        'pour': {'net': COPPER['pour_net'], 'layer': COPPER['pour_layer'], 'name': COPPER['pour_name'],
                 'fill': COPPER['pour_fill'], 'preserve_silos': COPPER['pour_preserve_silos'],
                 'priority': COPPER['pour_priority'], 'line_mil': COPPER['pour_line_mil'],
                 'rect_mm': list(COPPER['pour_rect_mm'])},
    }


def _drc_summary(groups):
    """Step 2.6 DRC 摘要（[{name, subCount, leafCount, subs:[{name,n}]}]）→ 顶层字典"""
    res = {}
    for g in groups or []:
        res[g.get('name')] = g
    return res


cli_global = CLI


def main():
    global cli_global
    ap = argparse.ArgumentParser()
    ap.add_argument('--cli', default=CLI)
    ap.add_argument('--workdir', default=WORKDIR)
    ap.add_argument('--board', default='180x120')
    ap.add_argument('--keep-session', action='store_true')
    a = ap.parse_args()
    cli_global = a.cli
    w_mm, h_mm = parse_board_arg(a.board)
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    placement = load_json(PLACEMENT)
    verify = load_json(VERIFY)
    exp_comps = int(verify.get('components', 139))
    exp_nets = int(verify.get('nets_total', 74))
    cfg = build_cfg(placement, w_mm, h_mm)
    mech_cfg = build_mech_cfg(w_mm, h_mm)
    copper_cfg = build_copper_cfg(w_mm, h_mm)

    target, eprj = prepare_project(a.workdir, a.cli)
    close_stale_sessions(a.cli, eprj)
    sid = open_project(a.cli, eprj)
    print('[pcb_probe] session:', sid)
    try:
        rep1 = invoke_js(sid, JS_LINK, 240000)
        write_json(os.path.join(OUT_DIR, '01_link_import_report.json'), rep1)
        print('[pcb_probe] step1 link_import: linkedBefore=%s importOk=%s comps=%s nets=%s' % (
            rep1.get('linkedBefore'), rep1.get('importOk'), rep1.get('compsAfter'), rep1.get('netsAfter')))
        if rep1.get('importOk') is not True:
            raise RuntimeError('step1 link/import failed: %s' % json.dumps(rep1, ensure_ascii=False)[:500])

        tpl = io.open(JS_PLACE_TPL, encoding='utf-8').read()
        if '/*__CFG__*/null' not in tpl:
            raise RuntimeError('place template placeholder missing')
        js2 = tpl.replace('/*__CFG__*/null', json.dumps(cfg, ensure_ascii=False))
        js2_path = os.path.join(TMP, 'pcb_20_place_run.js')
        with io.open(js2_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(js2)
        rep2 = invoke_js(sid, js2_path, 300000)
        write_json(os.path.join(OUT_DIR, '02_place_report.json'), rep2)
        print('[pcb_probe] step2 place: setCopper=%s outline=%s placed=%s missing=%s' % (
            rep2.get('setCopperLayersOk'), (rep2.get('outline') or {}).get('layer'), rep2.get('placed'), rep2.get('missing')))

        tpl_m = io.open(JS_MECH_TPL, encoding='utf-8').read()
        if '/*__CFG__*/null' not in tpl_m:
            raise RuntimeError('mech template placeholder missing')
        js25 = tpl_m.replace('/*__CFG__*/null', json.dumps(mech_cfg, ensure_ascii=False))
        js25_path = os.path.join(TMP, 'pcb_25_mech_run.js')
        with io.open(js25_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(js25)
        rep25 = invoke_js(sid, js25_path, 180000)
        write_json(os.path.join(OUT_DIR, '02b_mech_report.json'), rep25)
        print('[pcb_probe] step2.5 mech: holes=%s keepouts=%s band=%s slot=%s saved=%s' % (
            len([h for h in (rep25.get('holes') or []) if h.get('padId')]),
            len([k for k in (rep25.get('keepouts') or []) if k.get('id')]),
            (rep25.get('bandRegion') or {}).get('id'), (rep25.get('slot') or {}).get('layer'), rep25.get('saved')))

        tpl_c = io.open(JS_COPPER_TPL, encoding='utf-8').read()
        if '/*__CFG__*/null' not in tpl_c:
            raise RuntimeError('copper template placeholder missing')
        js26 = tpl_c.replace('/*__CFG__*/null', json.dumps(copper_cfg, ensure_ascii=False))
        js26_path = os.path.join(TMP, 'pcb_26_copper_run.js')
        with io.open(js26_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(js26)
        rep26 = invoke_js(sid, js26_path, 240000)
        write_json(os.path.join(OUT_DIR, '02c_copper_report.json'), rep26)
        print('[pcb_probe] step2.6 copper: trackNet=%s segs=%s via=%s pour=%s poured=%s saved=%s' % (
            (rep26.get('trackPick') or {}).get('net'), len(rep26.get('lines') or []),
            (rep26.get('viaCreated') or {}).get('id'), (rep26.get('pourCreated') or {}).get('name'),
            rep26.get('pouredCount'), rep26.get('saved')))

        rep3 = invoke_js(sid, JS_CHECK, 300000)
        write_json(os.path.join(OUT_DIR, '03_check_report.json'), rep3)
        print('[pcb_probe] step3 check: comps=%s nNets=%s pcbNetComponents=%s pcbNetNets=%s drcPass=%s' % (
            len(rep3.get('comps') or []), rep3.get('nNets'), rep3.get('pcbNetlistComponents'), rep3.get('pcbNetlistNets'), rep3.get('drcPass')))
    finally:
        if not a.keep_session:
            run_cli(a.cli, ['session', 'close', sid], 60)

    # 工程副本复制回仓库
    dst_proj = os.path.join(OUT_DIR, PROJ)
    _rmtree(dst_proj)
    shutil.copytree(target, dst_proj)

    # 断言：核心事实
    problems = []
    if rep1.get('importOk') is not True:
        problems.append('importOk != true')
    if rep1.get('compsAfter') != exp_comps:
        problems.append('import comps %s != %s' % (rep1.get('compsAfter'), exp_comps))
    if rep1.get('netsAfter') != exp_nets:
        problems.append('import nets %s != %s' % (rep1.get('netsAfter'), exp_nets))
    if rep2.get('setCopperLayersOk') is not True:
        problems.append('setCopperLayersOk != true')
    if rep2.get('placed') != len(cfg['items']) or rep2.get('missing'):
        problems.append('placed %s/%s missing=%s' % (rep2.get('placed'), len(cfg['items']), rep2.get('missing')))
    if len(rep3.get('comps') or []) != exp_comps:
        problems.append('check comps %s != %s' % (len(rep3.get('comps') or []), exp_comps))
    if rep3.get('nNets') != exp_nets:
        problems.append('check nNets %s != %s' % (rep3.get('nNets'), exp_nets))
    outlines = rep3.get('outlines') or []
    if len(outlines) != 1:
        problems.append('expected 1 outline polyline on layer 11, got %d' % len(outlines))
    # Step 2.5 机械要素断言
    if rep25.get('saved') is not True:
        problems.append('mech saved != true')
    holes = rep25.get('holes') or []
    if len(holes) != len(mech_cfg['holes']) or any(h.get('error') or not h.get('padId') for h in holes):
        problems.append('mech holes invalid: %s' % json.dumps(holes, ensure_ascii=False)[:300])
    elif any(h.get('layer') != 12 or h.get('metallization') is not False for h in holes):
        problems.append('mech holes must be non-plated MULTI(12) pads')
    keepouts = rep25.get('keepouts') or []
    if len(keepouts) != len(mech_cfg['holes']) or any(k.get('error') or not k.get('id') for k in keepouts):
        problems.append('mech hole keepouts invalid: %s' % json.dumps(keepouts, ensure_ascii=False)[:300])
    band = rep25.get('bandRegion') or {}
    if not band.get('id'):
        problems.append('band keepout missing: %s' % json.dumps(band, ensure_ascii=False)[:300])
    slot = rep25.get('slot') or {}
    if not slot.get('id') or slot.get('layer') != MECH['slot_layer']:
        problems.append('slot guide invalid: %s' % json.dumps(slot, ensure_ascii=False)[:300])
    # Step 3 回读断言
    if len(rep3.get('mechPads') or []) != len(mech_cfg['holes']):
        problems.append('check mechPads %s != %s' % (len(rep3.get('mechPads') or []), len(mech_cfg['holes'])))
    if len(rep3.get('regions') or []) != len(mech_cfg['holes']) + 1:
        problems.append('check regions %s != %s' % (len(rep3.get('regions') or []), len(mech_cfg['holes']) + 1))
    if len(rep3.get('mechPolylines') or []) != 1:
        problems.append('check mechPolylines(layer 14) %s != 1' % len(rep3.get('mechPolylines') or []))
    straddle = sorted(it['des'] for it in placement.get('fixed_straddle', []))
    flagged = sorted(d.get('device') for d in (rep3.get('drcProhibitedDevices') or []))
    if flagged != straddle:
        problems.append('DRC prohibited devices %s != straddle parts %s' % (flagged, straddle))

    # Step 2.6 走线/过孔/覆铜 能力探针断言
    d0 = _drc_summary(rep26.get('drcBefore'))
    d1 = _drc_summary(rep26.get('drcAfter'))
    pick = rep26.get('trackPick') or {}
    lines26 = rep26.get('lines') or []
    vias26 = rep26.get('vias') or []
    pours26 = rep26.get('pours') or []
    ce0, ce1 = d0.get('Connection Error') or {}, d1.get('Connection Error') or {}
    cl0, cl1 = d0.get('Clearance Error') or {}, d1.get('Clearance Error') or {}
    if rep26.get('saved') is not True:
        problems.append('copper saved != true')
    if not pick.get('net') or len(lines26) != 2:
        problems.append('copper lines %s != 2 (pick=%s)' % (len(lines26), pick.get('net')))
    elif any(l.get('net') != pick['net'] or l.get('layer') != 1
             or abs(l.get('w', 0) - COPPER['track_width_mil']) > 1e-6 for l in lines26):
        problems.append('copper lines net/layer/width mismatch: %s' % json.dumps(lines26, ensure_ascii=False)[:300])
    if len(vias26) != 1 or vias26[0].get('net') != COPPER['via_net'] \
            or abs(vias26[0].get('hole', 0) - COPPER['via_hole_mil']) > 1e-6 \
            or abs(vias26[0].get('dia', 0) - COPPER['via_dia_mil']) > 1e-6:
        problems.append('copper via mismatch: %s' % json.dumps(vias26, ensure_ascii=False)[:300])
    if len(pours26) != 1 or pours26[0].get('net') != COPPER['pour_net'] \
            or pours26[0].get('layer') != COPPER['pour_layer'] or pours26[0].get('name') != COPPER['pour_name']:
        problems.append('copper pour mismatch: %s' % json.dumps(pours26, ensure_ascii=False)[:300])
    if rep26.get('pouredCount') != 1:
        problems.append('copper pouredCount %s != 1' % rep26.get('pouredCount'))
    if ce0.get('subCount') != exp_nets or ce1.get('subCount') != exp_nets - 1:
        problems.append('copper connection nets %s -> %s (expect %s -> %s)' % (
            ce0.get('subCount'), ce1.get('subCount'), exp_nets, exp_nets - 1))
    elif any(s.get('name') == pick.get('net') for s in (ce1.get('subs') or [])):
        problems.append('copper track did not clear Connection Error for %s' % pick.get('net'))
    if cl0.get('leafCount') != cl1.get('leafCount'):
        problems.append('copper introduced clearance errors: %s -> %s' % (cl0.get('leafCount'), cl1.get('leafCount')))
    if len(rep3.get('copperLines') or []) != 2:
        problems.append('check copperLines %s != 2' % len(rep3.get('copperLines') or []))
    if len(rep3.get('copperVias') or []) != 1:
        problems.append('check copperVias %s != 1' % len(rep3.get('copperVias') or []))
    if len(rep3.get('copperPours') or []) != 1:
        problems.append('check copperPours %s != 1' % len(rep3.get('copperPours') or []))

    summary = {
        'schema': 'ai_eda.pcb_probe_summary.v1',
        'version': 'v1.6',
        'scenario': 'pcb_probe_%gx%g' % (w_mm, h_mm),
        'status': 'PASS' if not problems else 'FAIL',
        'problems': problems,
        'board': {'w_mm': w_mm, 'h_mm': h_mm, 'copper_layers': 4, 'outline_layer': 11, 'outline_width_mil': cfg['outline_width_mil']},
        'project_dir': 'hardware/eda/main_power_pcb/' + PROJ,
        'source_placement': 'hardware/pcb/placement_v16.json',
        'mech': {
            'hole_d_mm': mech_cfg['hole_d_mm'],
            'hole_count': len(holes),
            'holes_mm': [{'x': h['x_mm'], 'y': h['y_mm']} for h in holes],
            'hole_metallization': False,
            'hole_keepout_r_mm': mech_cfg['hole_keepout_r_mm'],
            'hole_keepout_circles': len(keepouts),
            'band_mm': [mech_cfg['band']['x0_mm'], mech_cfg['band']['x1_mm'], mech_cfg['band']['y0_mm'], mech_cfg['band']['y1_mm']],
            'region_rules': list(MECH['region_rules']),
            'slot_mm': [mech_cfg['slot']['x0_mm'], mech_cfg['slot']['x1_mm'], mech_cfg['slot']['y0_mm'], mech_cfg['slot']['y1_mm']],
            'slot_layer': slot.get('layer'),
            'slot_width_mil': slot.get('lineWidth'),
        },
        'counts': {
            'placement_items': len(cfg['items']),
            'pcb_components_before': rep1.get('compsBefore'),
            'pcb_components_after_import': rep1.get('compsAfter'),
            'nets_after_import': rep1.get('netsAfter'),
            'placed': rep2.get('placed'),
            'missing': rep2.get('missing'),
            'mech_holes': len([h for h in holes if h.get('padId')]),
            'mech_keepout_regions': len([k for k in keepouts if k.get('id')]) + (1 if band.get('id') else 0),
            'mech_slot_polylines': 1 if slot.get('id') else 0,
            'check_components': len(rep3.get('comps') or []),
            'check_nets': rep3.get('nNets'),
            'check_mech_pads': len(rep3.get('mechPads') or []),
            'check_regions': len(rep3.get('regions') or []),
            'check_mech_polylines_layer14': len(rep3.get('mechPolylines') or []),
            'pcb_netlist_components': rep3.get('pcbNetlistComponents'),
            'pcb_netlist_nets': rep3.get('pcbNetlistNets'),
            'outline_polylines_layer11': len(outlines),
            'copper_lines': len(lines26),
            'copper_vias': len(vias26),
            'copper_pours': len(pours26),
        },
        'copper': {
            'track': {
                'net': pick.get('net'),
                'dogleg_offset_mil': pick.get('doglegOffsetMil'),
                'candidates_tried': pick.get('candidatesTried'),
                'segments': len(lines26),
                'width_mil': COPPER['track_width_mil'],
                'layer': 1,
                'endpoints_mil': {
                    'a': pick.get('a'), 'm': pick.get('m'), 'b': pick.get('b'),
                },
            },
            'via': {
                'net': COPPER['via_net'],
                'hole_mil': vias26[0].get('hole') if vias26 else None,
                'dia_mil': vias26[0].get('dia') if vias26 else None,
                'x_mm': (rep26.get('viaSpot') or {}).get('x_mm'),
                'y_mm': (rep26.get('viaSpot') or {}).get('y_mm'),
                'nearest_pad_clearance_mil': (rep26.get('viaSpot') or {}).get('dmin'),
            },
            'pour': {
                'net': COPPER['pour_net'], 'layer': COPPER['pour_layer'], 'name': COPPER['pour_name'],
                'method': COPPER['pour_fill'], 'rect_mm': list(COPPER['pour_rect_mm']),
                'poured_count': rep26.get('pouredCount'),
                'fill_count': (rep26.get('pouredSample') or {}).get('fillCount'),
                'rebuild_ms': rep26.get('rebuildMs'),
            },
            'drc': {
                'connection_nets_before': ce0.get('subCount'), 'connection_nets_after': ce1.get('subCount'),
                'connection_leafs_before': ce0.get('leafCount'), 'connection_leafs_after': ce1.get('leafCount'),
                'clearance_leafs_before': cl0.get('leafCount'), 'clearance_leafs_after': cl1.get('leafCount'),
                'gnd_connection_after': next((s.get('n') for s in (ce1.get('subs') or []) if s.get('name') == 'GND'), None),
            },
            'via_pour_connectivity': ('EDA 4.1.128 无头实测：覆铜填充持久化且几何覆盖过孔，但 DRC 仍报 Via(GND) e0 未连接'
                                      '（rebuild 后再重开复测一致）→ 过孔经覆铜连地未获 DRC 认可，正式布线阶段需另验'),
            'note': '仅能力探针：单 2 脚网络 2 段狗腿走线 + 1 过孔 + 底层 55x43mm GND 覆铜；不是正式布线/铺铜，不产 Gerber',
        },
        'drc': {
            'pcb_drc_pass': rep3.get('drcPass'),
            'violation_groups': rep3.get('drcViolationGroups'),
            'obj_types': rep3.get('drcObjTypes'),
            'prohibited_devices': rep3.get('drcProhibitedDevices'),
            'note': ('PCB 未布线/未铺铜，PCB 级 DRC 不通过属预期；隔离带禁止区域按 docs/21 §3.3 全规则 [2,5,6,7,8] '
                     '会把骑跨件 T1/U4/PS1 标为 Device to Prohibited Region（与 ECO-008 E8-04 需“仅这 3 件例外”一致；探针未加例外）；'
                     '本探针不产出 Gerber/不打板'),
        },
        'gerber_generated': False,
        'notes': [
            '仅可行性探针：建 PCB/板框/网络导入/1:1 包络粗摆（封装原点=占位框中心）+ 机械要素（安装孔/孔禁布/隔离带禁布/铣槽引导线）'
            ' + 铜层能力（单网络 2 段走线/1 过孔/底层 GND 覆铜），非最终电气布局',
            '板框 180x120 与安装孔/隔离带/槽坐标取 docs/ECO/ECO-008-草案.md 方案 A2 与 docs/21 §3，签核前不代表 v1.6 已生效数值',
            '未做：精布局（原点偏移/热回路/Kelvin）、隔离带 3 件例外规则、整板布线/铺铜、PCB DRC 清零、DFM、Gerber',
        ],
        'executed_at': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    write_json(os.path.join(OUT_DIR, 'probe_summary.json'), summary)
    print('[pcb_probe] summary:', json.dumps({k: summary[k] for k in ('status', 'problems', 'counts', 'drc')}, ensure_ascii=False))
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
