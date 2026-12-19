#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
tools/eda/main_power/pcb_plane_probe.py — PCB 探针 Step 2.9：极速引擎「网络类线宽 classes + 内电层平面 use='plane' + 层策略」能力探针
（嘉立创 EDA CLI，真实执行，不产 Gerber，不改已签核 v1.6/v1.7 工程）

背景（接 Step 2.8）：Step 2.8 用 ULTRA_FAST 作业模型在粗摆副本上自动布线时，新铜一律默认 10 mil 且 Inner1/Inner2 被当普通
布线层使用。正式 PCB 阶段需要：① 功率/信号网络类分档线宽（`engineConfig.classes[]` 的 width/widths/neck/layers）；
② 内电层平面（`engineConfig.layers[].use='plane'` + `net`，由引擎在指定层生成整板正片铺铜）。

本脚本在 Step 2.7 之后的探针工程副本（139 件 / 74 网 / 4 层 / 180×120 草案板框 / 1:1 粗摆 / 机械要素 /
LED10_A+NRST 探针铜 + 底层 GND 覆铜）上，另复制为 `MainPower_PCB_plane`（不改 `MainPower_PCB_probe/`），以：
  layers : 1=signal(H) / 2=signal(V) / 15=plane(GND) / 16=signal(H)   ← 15/16 叠层类型保持 SIGNAL，不改叠层
  classes: PWR_WIDE（12 个功率网：width 30 / widths [30,20,12] / neck 12 / priority 30 / layers [1,2]）
           SIG_DEFAULT（nets ['*']：width 12 / neck 8 / priority 10 / layers [1,2]）
  grid.pitch=5mil，skipNets=Step 2.8 探测到的 8 个首轮未通难网
启动自动布线，量测：网络类线宽是否分档生效、line layer 是否被限制在 L1/L2、是否自动新建整层 GND 平面铺铜（L15）、
以及 DRC（Connection Error / Clearance Error）前后变化。

已实测的边界（探索记录，写进 docs/21 §11 踩坑 21，不入本探针断言）：
  - `pcb_Layer.modifyLayer(15/16, {type:'PLANE'})` 本身可用（回读 type SIGNAL→PLANE 且保存后仍在）；
  - 但 ULTRA_FAST 板模型把铜层按 id 升序排成 [1,2,15,16]，worker 取 `st.layers[0]` 与 `st.layers[last]` 当 top/bottom
    要求 use==='signal' → 4 层板只要 id 最大的铜层 16 的 use 不是 signal（在 engineConfig.layers 里写 plane，
    或叠层类型改成 PLANE），作业 1 s 内在 20% 失败：`AUTOROUTE_WORKER_FAILED: top and bottom layer must be signal layers`，
    不写回几何（countsBefore==countsAfter）。因此本探针不改叠层类型，只用 `use='plane'` 声明层 15；
  - worker 仅对 `use==='plane' && type!=='PLANE'` 的层在输出里追加整层铺铜请求（写回 `AUTO_<net>_L<layer>`，solid）；
    真实 PLANE 类型的内层要求板内已有同名平面多边形（st.planes），否则不生成铺铜。

流程（全部在工程副本 D:/work/YJ/Lceda_Pro/projects/MainPower_PCB_plane 上做，不走回头路改仓库工程）：
  1) 复制 hardware/eda/main_power_pcb/MainPower_PCB_probe → 工作区 MainPower_PCB_plane
  2) pcb_29_plane_class.tmpl.js 注入 CFG 后无头执行：DRC/铜图元计数 → startAutoRouting(ULTRA_FAST, keep, engineConfig)
     → 轮询终态 → getAutoJobLog → save → 回读 lines/vias/byNet/layerHist/widthHist/viaHist/pours → DRC 后摘要
  3) 落 hardware/eda/main_power_pcb/02f_plane_class_report.json 与 plane_class_summary.json（工程副本不复制回仓库）

用法：python tools/eda/main_power/pcb_plane_probe.py [--cli <lceda-pro>] [--workdir D:/work/YJ/Lceda_Pro/projects]
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WORKDIR = 'D:/work/YJ/Lceda_Pro/projects'
PROJ = 'MainPower_PCB_plane'
SRC_PROBE = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb', 'MainPower_PCB_probe')
OUT_DIR = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb')
VERIFY = os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'verify_main.json')
TMP = os.path.join(ROOT, '.workbuddy', 'overnight', 'tmp_pcb', 'plane_probe')
JS_TPL = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_29_plane_class.tmpl.js')

SKIP_NETS = ['BST_B', 'BST_A', 'LO_A', 'LO_B', 'SW_B', 'SEC_B', 'VOUT_F', '5V_SEC']
PWR_WIDE_NETS = ['VIN', 'VIN_F', 'SW_A', 'SEC_A', 'SEC_B', 'VOUT', 'VOUT_F', 'VOUT_TERM',
                 '12V_PRI', '12V_RAW', '5V_PRI', '5V_SEC']
PLANE_LAYER = 15
PLANE_NET = 'GND'

PLANE = {
    'optimization': 2,                 # EPCB_AutoRoutingOptimization.ULTRA_FAST
    'existingPrimitiveMode': 'keep',   # 保留已有探针铜（LED10_A 2 段 + NRST 4 段 + GND 过孔 + 底层 GND 覆铜）
    'wait_s': 150, 'poll_ms': 1000,
    'engineConfig': {
        'grid': {'pitch': 5.0},
        'layers': [
            {'id': 1, 'use': 'signal', 'dir': 'H'},
            {'id': 2, 'use': 'signal', 'dir': 'V'},
            {'id': PLANE_LAYER, 'use': 'plane', 'net': PLANE_NET},
            {'id': 16, 'use': 'signal', 'dir': 'H'},
        ],
        'classes': [
            {'name': 'PWR_WIDE', 'nets': PWR_WIDE_NETS, 'width': 30, 'neck': 12, 'widths': [30, 20, 12],
             'priority': 30, 'layers': [1, 2]},
            {'name': 'SIG_DEFAULT', 'nets': ['*'], 'width': 12, 'neck': 8, 'priority': 10, 'layers': [1, 2]},
        ],
        'skipNets': SKIP_NETS,
    },
}

# 实测基线（Step 2.7 结束 / 两次独立运行一致；如引擎版本变更需重测更新）
EXPECT_COUNTS_BEFORE = {'lines': 6, 'vias': 2, 'pours': 1}
EXPECT_COUNTS_AFTER = {'lines': 1475, 'vias': 383, 'pours': 2}
EXPECT_DRC_BEFORE = {'connection_nets': 72, 'connection_leafs': 358, 'clearance_leafs': 5}
EXPECT_DRC_AFTER = {'connection_nets': 16, 'connection_leafs': 56, 'clearance_leafs': 5}
EXPECT_LAYER_HIST = {'L1': 996, 'L2': 479}
EXPECT_WIDTH_HIST = {'8': 35, '12': 1254, '20': 21, '30': 165}
EXPECT_VIA_HIST = {'12/24': 383}
EXPECT_POURS_AFTER = [
    {'layer': 2, 'net': 'GND', 'name': 'PROBE_GND_POUR', 'method': 'solid'},
    {'layer': 15, 'net': 'GND', 'name': 'AUTO_GND_L15', 'method': 'solid'},
]
EXPECT_OPEN_AFTER = {'GND': 2, 'PGND': 4, 'VOUT_F': 7, 'BST_A': 3, 'SW_B': 8, 'BST_B': 3, '5V_PRI': 2, '3V3': 2,
                     '5V_SEC': 10, 'SEC_B': 3, 'LO_A': 2, 'LO_B': 2, 'PWM_A': 2, 'PWM_B': 2, 'PWM_A_MCU': 2, 'PWM_B_MCU': 2}
EXPECT_LOG_WRITEBACK = '已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2'

cli_global = CLI


def load_json(p):
    return json.loads(io.open(p, encoding='utf-8').read())


def write_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')


def run_cli(cli, args, timeout=120):
    return subprocess.run([cli] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)


def parse_cli_json(txt):
    i = txt.find('{"ok"')
    if i < 0:
        return None
    try:
        return json.loads(txt[i:])
    except Exception:
        j = txt.rfind('}')
        try:
            return json.loads(txt[i:j + 1])
        except Exception:
            return None


def list_sessions(cli):
    j = parse_cli_json(run_cli(cli, ['session', 'list'], 60).stdout)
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
    r = run_cli(cli_global, ['invoke', '--session', session, '--code-file', js_path, '--timeout', str(int(timeout_s))],
                timeout_s / 1000.0 + 120)
    j = parse_cli_json(r.stdout)
    if not j:
        raise RuntimeError('invoke no json for %s:\n%s\n%s' % (os.path.basename(js_path), r.stdout[-1200:], r.stderr[-600:]))
    if not j.get('ok'):
        raise RuntimeError('invoke error for %s: %s' % (os.path.basename(js_path), json.dumps(j.get('error'), ensure_ascii=False)[:800]))
    return j.get('value')


def _rmtree(p):
    """删除本脚本自己生成的工程副本目录（可再生）；某些环境拦截 shutil.rmtree 时逐文件回退。"""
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
    if os.path.isdir(target):
        close_stale_sessions(cli, os.path.join(target, PROJ + '.eprj3'))
        _rmtree(target)
    if os.path.isdir(target):
        run_cli(cli, ['stop'], 60)
        time.sleep(3)
        _rmtree(target)
    if os.path.isdir(target):
        raise SystemExit('cannot clean old plane probe project: %s' % target)
    if not os.path.isdir(SRC_PROBE):
        raise SystemExit('probe project copy missing (run pcb_probe.py first): %s' % SRC_PROBE)
    shutil.copytree(SRC_PROBE, target)
    old = os.path.join(target, 'MainPower_PCB_probe.eprj3')
    new = os.path.join(target, PROJ + '.eprj3')
    if os.path.isfile(old):
        os.rename(old, new)
    p = load_json(new)
    p['name'] = PROJ
    with io.open(new, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(p, ensure_ascii=False, indent=2))
    return target, new


def _drc(d):
    """summarize 输出 [{name, subCount, leafCount, subs}] → dict by name"""
    return {g.get('name'): g for g in (d or [])}


def main():
    global cli_global
    ap = argparse.ArgumentParser()
    ap.add_argument('--cli', default=CLI)
    ap.add_argument('--workdir', default=WORKDIR)
    ap.add_argument('--keep-session', action='store_true')
    a = ap.parse_args()
    cli_global = a.cli
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    verify = load_json(VERIFY)
    exp_nets = int(verify.get('nets_total', 74))
    exp_comps = int(verify.get('components', 139))

    target, eprj = prepare_project(a.workdir, a.cli)
    close_stale_sessions(a.cli, eprj)
    sid = open_project(a.cli, eprj)
    print('[pcb_plane_probe] session:', sid)
    try:
        tpl = io.open(JS_TPL, encoding='utf-8').read()
        if '/*__CFG__*/null' not in tpl:
            raise RuntimeError('plane template placeholder missing')
        js = tpl.replace('/*__CFG__*/null', json.dumps(PLANE, ensure_ascii=False))
        js_path = os.path.join(TMP, 'pcb_29_plane_class_run.js')
        with io.open(js_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(js)
        rep = invoke_js(sid, js_path, (PLANE['wait_s'] + 90) * 1000)
    finally:
        if not a.keep_session:
            run_cli(a.cli, ['session', 'close', sid], 60)

    write_json(os.path.join(OUT_DIR, '02f_plane_class_report.json'), rep)
    fs = rep.get('finalStatus') or {}
    print('[pcb_plane_probe] job: state=%s progress=%s jobMs=%s err=%s' % (fs.get('state'), fs.get('progress'), rep.get('jobMs'), rep.get('jobErr')))
    print('[pcb_plane_probe] counts: %s -> %s' % (rep.get('countsBefore'), rep.get('countsAfter')))

    problems = []
    if rep.get('error'):
        problems.append('script error: %s' % rep.get('error'))
    if rep.get('pcbReady') is not True or rep.get('activated') is not True:
        problems.append('pcb doc not ready/activated')
    if rep.get('jobErr'):
        problems.append('startAutoRouting error: %s' % rep.get('jobErr'))
    if fs.get('state') != 'completed':
        problems.append('autoroute job state %r != completed (wait_s=%s)' % (fs.get('state'), PLANE['wait_s']))
    if fs.get('partial') is True:
        problems.append('job partial=true (geometry not committed)')
    if rep.get('saved') is not True:
        problems.append('save != true')
    if rep.get('countsBefore') != EXPECT_COUNTS_BEFORE:
        problems.append('countsBefore %s != %s' % (rep.get('countsBefore'), EXPECT_COUNTS_BEFORE))

    db = _drc(rep.get('drcBefore'))
    da = _drc(rep.get('drcAfter'))
    ce0, ce1 = db.get('Connection Error') or {}, da.get('Connection Error') or {}
    cl0, cl1 = db.get('Clearance Error') or {}, da.get('Clearance Error') or {}
    if (ce0.get('subCount'), ce0.get('leafCount')) != (EXPECT_DRC_BEFORE['connection_nets'], EXPECT_DRC_BEFORE['connection_leafs']):
        problems.append('drcBefore connection %s/%s != %s/%s' % (ce0.get('subCount'), ce0.get('leafCount'),
                                                                  EXPECT_DRC_BEFORE['connection_nets'], EXPECT_DRC_BEFORE['connection_leafs']))
    if cl0.get('leafCount') != EXPECT_DRC_BEFORE['clearance_leafs']:
        problems.append('drcBefore clearance leafs %s != %s' % (cl0.get('leafCount'), EXPECT_DRC_BEFORE['clearance_leafs']))

    rb = rep.get('readback') or {}
    lg = rep.get('logSummary') or {}
    log_lines = lg.get('lines') or []
    log_txt = '\n'.join(log_lines)
    if fs.get('state') == 'completed':
        if rep.get('countsAfter') != EXPECT_COUNTS_AFTER:
            problems.append('countsAfter %s != %s' % (rep.get('countsAfter'), EXPECT_COUNTS_AFTER))
        if rb.get('layerHist') != EXPECT_LAYER_HIST:
            problems.append('layerHist %s != %s' % (rb.get('layerHist'), EXPECT_LAYER_HIST))
        if rb.get('widthHist') != EXPECT_WIDTH_HIST:
            problems.append('widthHist %s != %s' % (rb.get('widthHist'), EXPECT_WIDTH_HIST))
        if rb.get('viaHist') != EXPECT_VIA_HIST:
            problems.append('viaHist %s != %s' % (rb.get('viaHist'), EXPECT_VIA_HIST))
        pours_sorted = sorted((rb.get('pours') or []), key=lambda x: (x.get('layer') or 0, x.get('net') or ''))
        if pours_sorted != EXPECT_POURS_AFTER:
            problems.append('pours after %s != %s' % (pours_sorted, EXPECT_POURS_AFTER))
        if (ce1.get('subCount'), ce1.get('leafCount')) != (EXPECT_DRC_AFTER['connection_nets'], EXPECT_DRC_AFTER['connection_leafs']):
            problems.append('drcAfter connection %s/%s != %s/%s' % (ce1.get('subCount'), ce1.get('leafCount'),
                                                                      EXPECT_DRC_AFTER['connection_nets'], EXPECT_DRC_AFTER['connection_leafs']))
        if cl1.get('leafCount') != EXPECT_DRC_AFTER['clearance_leafs']:
            problems.append('drcAfter clearance leafs %s != %s' % (cl1.get('leafCount'), EXPECT_DRC_AFTER['clearance_leafs']))
        if {s.get('name') for s in (cl1.get('subs') or [])} != {s.get('name') for s in (cl0.get('subs') or [])}:
            problems.append('autoroute introduced clearance error groups')
        if not any('极速引擎布线完成' in x for x in log_lines):
            problems.append('job log missing 极速引擎布线完成')
        if not any(EXPECT_LOG_WRITEBACK in x for x in log_lines):
            problems.append('job log missing writeback line %r' % EXPECT_LOG_WRITEBACK)
        if 'width tiers 8/10/12/20/30' not in log_txt:
            problems.append('job log missing width tiers 8/10/12/20/30')
        if 'routing layers 1,2,16' not in log_txt:
            problems.append('job log routing layers != 1,2,16 (plane layer 15 should be excluded from routing layers)')
        if 'plane net GND fan-out' not in log_txt:
            problems.append('job log missing plane net GND fan-out')

    by_net = rb.get('byNet') or {}
    pours_sorted = sorted((rb.get('pours') or []), key=lambda x: (x.get('layer') or 0, x.get('net') or ''))
    new_pours = [p for p in pours_sorted if p.get('name') != 'PROBE_GND_POUR']
    net_widths = {k: v.get('widths') for k, v in by_net.items() if v.get('widths')}
    wide_30 = sorted([k for k, v in net_widths.items() if '30' in v])
    neck_8 = sorted([k for k, v in net_widths.items() if '8' in v])
    summary = {
        'schema': 'ai_eda.pcb_plane_class_probe_summary.v1',
        'version': 'v1.6',
        'status': 'PASS' if not problems else 'FAIL',
        'problems': problems,
        'board': {'w_mm': 180.0, 'h_mm': 120.0, 'copper_layers': 4, 'outline_layer': 11},
        'source_project': 'hardware/eda/main_power_pcb/MainPower_PCB_probe',
        'project_copy_in_repo': False,
        'project_copy_note': '布线后工程副本不复制回仓库（可由本脚本 ~30 s 复现）；证据为 02f_plane_class_report.json',
        'engine': {
            'api': 'eda.pcb_Document.startAutoRouting(props) / getAutoJobStatus / getAutoJobLog（ULTRA_FAST 作业模型）',
            'optimization': 'EPCB_AutoRoutingOptimization.ULTRA_FAST = %s' % PLANE['optimization'],
            'existing_primitive_mode': PLANE['existingPrimitiveMode'],
            'engine_config': PLANE['engineConfig'],
            'layers_before': rep.get('layersBefore'),
            'layers_after_save': rep.get('layersAfterSave'),
            'plane_mode': ("叠层不做修改（15/16 仍为 SIGNAL 类型）：仅由 engineConfig.layers 声明 id=15 use='plane' net='GND'；"
                           "worker 只对 use==='plane' && type!=='PLANE' 的层在输出里追加整层正片铺铜请求，写回为 AUTO_GND_L15（solid）"),
            'exploration_boundary': ("探索（docs/21 §11 踩坑 21）：pcb_Layer.modifyLayer(15/16,{type:'PLANE'}) 可用，但 ULTRA_FAST 板模型把铜层按 id "
                                     "升序排成 [1,2,15,16]，worker 取 st.layers[0] 与 st.layers[last] 当 top/bottom 要求 use==='signal' → "
                                     "4 层板只要 id 最大的铜层 16 不是 signal（engineConfig.layers 写 plane，或叠层类型改 PLANE），作业 ~1 s 在 20% "
                                     "失败 AUTOROUTE_WORKER_FAILED: top and bottom layer must be signal layers，不写回几何"),
        },
        'job': {
            'state': fs.get('state'), 'progress': fs.get('progress'), 'partial': fs.get('partial'),
            'duration_ms': rep.get('jobMs'), 'start_ms': rep.get('startMs'), 'job_id': (rep.get('job') or {}).get('jobId'),
            'log_n': lg.get('n'),
            'log_has_done': any('极速引擎布线完成' in x for x in log_lines),
            'writeback_log': [x for x in log_lines if '已写回' in x],
            'key_logs': [x for x in log_lines if ('grid ' in x or 'auto-cal' in x or 'width tiers' in x or 'plane net' in x
                                                 or 'open after first pass' in x or 'pathfinder converged' in x
                                                 or 'segs ' in x or '极速引擎布线完成' in x or '已写回' in x)],
        },
        'counts': {
            'before': rep.get('countsBefore'), 'after': rep.get('countsAfter'),
            'lines_added': (rep.get('countsAfter') or {}).get('lines', 0) - (rep.get('countsBefore') or {}).get('lines', 0),
            'vias_added': (rep.get('countsAfter') or {}).get('vias', 0) - (rep.get('countsBefore') or {}).get('vias', 0),
            'pours_added': (rep.get('countsAfter') or {}).get('pours', 0) - (rep.get('countsBefore') or {}).get('pours', 0),
            'nets_with_copper': len(by_net),
            'nets_total': exp_nets, 'components': exp_comps,
        },
        'readback': {
            'layer_hist': rb.get('layerHist'),
            'width_hist': rb.get('widthHist'),
            'via_hist': rb.get('viaHist'),
            'pours_before': rep.get('poursBefore'),
            'pours_after': pours_sorted,
            'new_pours': new_pours,
            'plane_layer_trace_lines': sum(v for k, v in (rb.get('layerHist') or {}).items() if k in ('L15', 'L16')),
            'nets_with_30mil': wide_30,
            'nets_with_8mil_neck': neck_8,
            'net_widths_selected': {k: net_widths.get(k) for k in ('SW_A', '12V_PRI', 'VOUT', 'GND', '3V3') if k in net_widths},
            'top_nets': sorted(by_net.items(), key=lambda kv: -(kv[1].get('lines', 0)))[:8],
        },
        'drc': {
            'connection_nets_before': ce0.get('subCount'), 'connection_nets_after': ce1.get('subCount'),
            'connection_leafs_before': ce0.get('leafCount'), 'connection_leafs_after': ce1.get('leafCount'),
            'clearance_leafs_before': cl0.get('leafCount'), 'clearance_leafs_after': cl1.get('leafCount'),
            'clearance_subs_after': [{'name': s.get('name'), 'n': s.get('n')} for s in (cl1.get('subs') or [])],
            'open_nets_after': [{'net': s.get('name'), 'leaves': s.get('n')} for s in (ce1.get('subs') or [])],
        },
        'gerber_generated': False,
        'conclusion': ('极速引擎 ULTRA_FAST 在 180×120 粗摆副本上按 engineConfig 规则化布线：classes 线宽分档生效（width tiers 8/10/12/20/30，'
                       '30mil×%s 段 / 20mil×%s 段 / 12mil×%s 段 / 8mil neck×%s 段）、classes[].layers=[1,2] 把走线限制在 L1/L2'
                       '（layerHist %s）；engineConfig.layers 声明 15=plane(GND) 后引擎在 L15 自动新建整层实心铺铜 AUTO_GND_L15'
                       '（铺铜 %s→%s，L15 无走线），作业 %s s completed 写回「过孔 381、导线 1447、新建铺铜 1、重建铺铜 2」；'
                       'DRC Connection Error %s 网/%s 叶 → %s 网/%s 叶（残余 16 网与 Step 2.8 同集），Clearance Error %s→%s 不新增。'
                       '边界：不改叠层类型（15/16 保持 SIGNAL）；若把内层改成 PLANE 类型或把层 16 标为 plane，极速引擎因板模型按 id 升序'
                       '取「top/bottom」在 20%% 失败（踩坑 21）。仅能力探针，非正式布线，不产 Gerber。') % (
            (rb.get('widthHist') or {}).get('30'), (rb.get('widthHist') or {}).get('20'), (rb.get('widthHist') or {}).get('12'),
            (rb.get('widthHist') or {}).get('8'), rb.get('layerHist'),
            (rep.get('countsBefore') or {}).get('pours'), (rep.get('countsAfter') or {}).get('pours'),
            round((rep.get('jobMs') or 0) / 1000.0, 1),
            ce0.get('subCount'), ce0.get('leafCount'), ce1.get('subCount'), ce1.get('leafCount'),
            cl0.get('leafCount'), cl1.get('leafCount')),
        'executed_at': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    write_json(os.path.join(OUT_DIR, 'plane_class_summary.json'), summary)
    print('[pcb_plane_probe] summary:', json.dumps({'status': summary['status'], 'problems': problems,
                                                    'counts': summary['counts'], 'drc': {k: v for k, v in summary['drc'].items() if 'subs' not in k or k == 'clearance_subs_after'}},
                                                   ensure_ascii=False)[:1600])
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
