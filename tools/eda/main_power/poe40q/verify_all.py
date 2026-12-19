"""POE40Q-24ED project-library device: full acceptance run in a FRESH temp project copy.

Steps (all in one headless JLCEDA Pro session on a new PVPOE_* copy of main_power_v20):
  1. invoke _gen_create.js  -> project-library symbol + footprint + device (records UUIDs)
  2. place T1 on the last schematic page via sch_SourcePrimitiveComponent.add({libraryUuid:'project', name:'POE40Q-24ED'})
  3. read pins via sch_SourcePrimitiveComponent.get (sch_SourcePin.getGeometry returns [] for project-lib parts)
  4. DRC on the page
  5. wire 8 pins to net labels (PRI_DC/PRI_SW/AUX_A/PRI_GND/SEC_A/SEC_RT), export Protel2 netlist
  6. dmt_Board.createBoard + pcb_Document.importChanges -> T1 pads + nets on the PCB

Usage: python verify_all.py            -> writes results/acceptance.json, prints a summary
"""
import io, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import poe40q_run as R

PLACE_JS = r'''
const out = {};
const T = async (k, f) => { try { const r = await f(); out[k] = r === undefined ? 'UNDEFINED' : r; return r; } catch (e) { out[k] = 'THROW ' + String(e && e.message || e).slice(0, 200); return undefined; } };
const sleep = (ms) => new Promise(r => eda.sys_Timer.setTimeoutTimer('s' + Math.random(), ms, r));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
for (let i = 0; i < 40; i++) { const p = await eda.dmt_Project.getCurrentProjectInfo().catch(() => null); if (p && p.uuid) break; await sleep(300); }
const PU = (await eda.dmt_Project.getCurrentProjectInfo()).uuid;
let schs = [];
for (let i = 0; i < 60; i++) { schs = await eda.dmt_Schematic.getAllSchematicsInfo().catch(() => []); if (schs && schs.length && schs[0].page && schs[0].page.length) break; await sleep(500); }
const si = schs[0];
const pg = si.page[si.page.length - 1];
const identity = { projectId: PU, schematicName: si.name, pageName: pg.name };
out.page = pg.name;
const tab = await T('openPage', () => eda.dmt_EditorControl.openDocument(pg.uuid));
if (tab) await T('ready', () => eda.dmt_EditorControl.waitForDocumentReady(tab));
await sleep(600);

// --- place
const addRes = await T('add', () => eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: 'project', name: 'POE40Q-24ED', x: 400, y: 400, designator: 'T1', rotation: 0, mirror: false }));
if (!addRes || !addRes.ok) { out.addFail = addRes; return out; }
const pid = addRes.value.primitiveId;
out.add = addRes.value;
const comp = await T('compGet', () => eda.sch_SourcePrimitiveComponent.get({ ...identity, primitiveId: pid }));
out.comp = comp && comp.ok ? { designator: comp.value.designator, x: comp.value.x, y: comp.value.y, subPartName: comp.value.subPartName, pins: comp.value.pins, properties: comp.value.properties } : comp;
const gg = await T('getGeometry', () => eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pid }));
out.getGeometryCount = gg && gg.ok && Array.isArray(gg.value) ? gg.value.length : gg;

// --- DRC before wiring
const drc1 = await T('drcBeforeWiring', () => eda.sch_Drc.check(false, false, true));
out.drcBeforeWiring = Array.isArray(drc1) ? { n: drc1.length, rules: drc1.map(d => d.rule), t1: drc1.filter(d => /T1/.test(JSON.stringify(d))).map(d => ({ rule: d.rule, nPins: (d.primitives || []).length })) } : drc1;

// --- wires + net labels (8 pins)
const links = [
  { pin: '1', net: 'PRI_DC', x: 360, y: 440, dx: -20 },
  { pin: '3', net: 'PRI_SW', x: 360, y: 400, dx: -20 },
  { pin: '4', net: 'AUX_A', x: 360, y: 380, dx: -20 },
  { pin: '5', net: 'PRI_GND', x: 360, y: 360, dx: -20 },
  { pin: '10', net: 'SEC_A', x: 440, y: 440, dx: 20 },
  { pin: '9', net: 'SEC_A', x: 440, y: 420, dx: 20 },
  { pin: '6', net: 'SEC_RT', x: 440, y: 360, dx: 20 },
  { pin: '7', net: 'SEC_RT', x: 440, y: 380, dx: 20 },
];
out.wires = [];
for (const l of links) {
  const w = await T('wire_' + l.pin, () => eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[l.x, l.y], [l.x + l.dx, l.y]] }));
  const b = await T('label_' + l.pin, () => eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...identity, net: l.net, x: l.x + l.dx, y: l.y, rotation: 0, mirror: false }));
  out.wires.push({ pin: l.pin, net: l.net, wireOk: !!(w && w.ok), labelOk: !!(b && b.ok) });
}
await T('save', () => eda.sch_Document.save());
await sleep(1500);
const drc2 = await T('drcAfterWiring', () => eda.sch_Drc.check(false, false, true));
out.drcAfterWiring = Array.isArray(drc2) ? { n: drc2.length, rules: drc2.map(d => d.rule), t1: drc2.filter(d => /T1/.test(JSON.stringify(d))).map(d => ({ rule: d.rule, nPins: (d.primitives || []).length })) } : drc2;

// --- netlist
const net = await T('netlist', () => eda.sch_ManufactureData.getNetlistFile('Netlist_poe_test', 'Protel2'));
if (net && net.text) {
  const txt = await net.text();
  const m = txt.match(/\(\r?\nT1\r?\n[\s\S]*?\)/);
  out.netlistT1Block = m ? m[0].slice(0, 400) : null;
  out.netlistHasT1 = txt.indexOf('T1') >= 0;
}

// --- PCB import
let pcbs = [];
for (let i = 0; i < 20; i++) { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo().catch(() => [])) || []; if (pcbs.length) break; await sleep(400); }
const pcb = pcbs[0];
out.board = await T('createBoard', () => eda.dmt_Board.createBoard(si.uuid, pcb.uuid));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await sleep(1500);
const ptab = await T('openPcb', () => eda.dmt_EditorControl.openDocument(pcb.uuid));
if (ptab) { await eda.dmt_EditorControl.waitForDocumentReady(ptab); await eda.dmt_EditorControl.activateDocument(ptab); }
out.importOk = await T('importChanges', () => eda.pcb_Document.importChanges(si.uuid, true));
await sleep(4000);
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = ids.length ? await eda.pcb_PrimitiveComponent.get(ids) : [];
out.pcbComponentCount = comps.length;
const t1 = comps.find(c => c.getState_Designator() === 'T1');
if (t1) {
  out.pcbT1 = { x: t1.getState_X(), y: t1.getState_Y(), rotation: t1.getState_Rotation(), layer: t1.getState_Layer(), footprint: t1.getState_Footprint(), pads: t1.getState_Pads().map(p => ({ n: p.padNumber, net: p.net })) };
}
await T('savePcb', () => eda.pcb_Document.save());
await sleep(1500);
return out;
'''


def main():
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    name, path = R.new_project('PVPOE_ACC_' + time.strftime('%H%M%S'))
    sid = R.open_project(path)
    print('project', name, 'session', sid, flush=True)
    res = {'project': name, 'path': path}
    try:
        v = R.invoke(sid, os.path.join(HERE, '_gen_create.js'), 150000, 260)
        res['create'] = v
        if not v:
            print('CREATE FAILED'); return
        st = v.get('steps', {})
        print('create steps:', {k: str(x)[:26] for k, x in st.items() if k in ('symCreate', 'symCommit', 'symSave', 'symSrcLen', 'symGeo', 'fpCreate', 'fpCommit', 'fpSave', 'fpSrcLen', 'devCreate', 'devGet', 'devSearch')})
        print('uuids: sym=%s fp=%s dev=%s' % (v.get('symUuid'), v.get('fpUuid'), v.get('devUuid')))
        print('sym pins:', [(p['n'], p['x'], p['y'], p['side'], p['dir']) for p in (v.get('symPins') or [])])
        print('fp pads :', [(p['n'], p['x'], p['y'], p['w'], p['h']) for p in (v.get('fpPads') or [])])
        print('device  :', json.dumps(v.get('device'), ensure_ascii=False)[:300])
        p = os.path.join(HERE, '_gen_verify_place.js')
        io.open(p, 'w', encoding='utf-8', newline='\n').write(PLACE_JS)
        v2 = R.invoke(sid, p, 200000, 360)
        res['place'] = v2
        if v2:
            print('place:', json.dumps({k: v2[k] for k in ('page', 'add', 'getGeometryCount', 'drcBeforeWiring', 'drcAfterWiring', 'wires', 'netlistT1Block', 'board', 'importOk', 'pcbComponentCount') if k in v2}, ensure_ascii=False)[:1600])
            print('comp.pins:', json.dumps((v2.get('comp') or {}).get('pins'), ensure_ascii=False)[:700])
            print('comp.properties:', json.dumps((v2.get('comp') or {}).get('properties'), ensure_ascii=False)[:800])
            print('pcbT1:', json.dumps(v2.get('pcbT1'), ensure_ascii=False)[:900])
    finally:
        R.run(['session', 'close', sid], 60)
    io.open(os.path.join(HERE, 'results', 'acceptance.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(res, ensure_ascii=False, indent=1))
    print('saved results/acceptance.json')

if __name__ == '__main__':
    main()
