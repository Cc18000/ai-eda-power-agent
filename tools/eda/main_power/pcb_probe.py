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
  3) pcb_30_check.js：回读叠层/器件/板框/网络/PCB 网表/PCB 级 DRC（未布线预期不通过）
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
JS_CHECK = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_30_check.js')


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

    summary = {
        'schema': 'ai_eda.pcb_probe_summary.v1',
        'version': 'v1.6',
        'scenario': 'pcb_probe_%gx%g' % (w_mm, h_mm),
        'status': 'PASS' if not problems else 'FAIL',
        'problems': problems,
        'board': {'w_mm': w_mm, 'h_mm': h_mm, 'copper_layers': 4, 'outline_layer': 11, 'outline_width_mil': cfg['outline_width_mil']},
        'project_dir': 'hardware/eda/main_power_pcb/' + PROJ,
        'source_placement': 'hardware/pcb/placement_v16.json',
        'counts': {
            'placement_items': len(cfg['items']),
            'pcb_components_before': rep1.get('compsBefore'),
            'pcb_components_after_import': rep1.get('compsAfter'),
            'nets_after_import': rep1.get('netsAfter'),
            'placed': rep2.get('placed'),
            'missing': rep2.get('missing'),
            'check_components': len(rep3.get('comps') or []),
            'check_nets': rep3.get('nNets'),
            'pcb_netlist_components': rep3.get('pcbNetlistComponents'),
            'pcb_netlist_nets': rep3.get('pcbNetlistNets'),
            'outline_polylines_layer11': len(outlines),
        },
        'drc': {
            'pcb_drc_pass': rep3.get('drcPass'),
            'violation_groups': rep3.get('drcViolationGroups'),
            'note': 'PCB 未布线/未铺铜，PCB 级 DRC 不通过属预期；本探针不产出 Gerber/不打板',
        },
        'gerber_generated': False,
        'notes': [
            '仅可行性探针：建 PCB/板框/网络导入/1:1 包络粗摆（封装原点=占位框中心），非最终电气布局',
            '板框 180x120 为 docs/ECO/ECO-008-草案.md 推荐方案，签核前不代表 v1.6 已生效数值',
            '未做：隔离带 keepout/开槽、过孔/走线/铺铜、PCB DRC 清零、DFM、Gerber',
        ],
        'executed_at': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    write_json(os.path.join(OUT_DIR, 'probe_summary.json'), summary)
    print('[pcb_probe] summary:', json.dumps({k: summary[k] for k in ('status', 'problems', 'counts', 'drc')}, ensure_ascii=False))
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
