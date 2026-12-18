// Case 1: 555 breathing LED — generated through JLCEDA Pro CLI Source APIs.
// Every placed component comes from the client's system library; all wires/labels are real Source records.
const LIB = '0819f05c4eef4c71ace90d822a990e87';

// 1. Clean schematics, create one fresh schematic
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
for (const s of schs) { await eda.dmt_Schematic.deleteSchematic(s.uuid); }
await eda.dmt_Project.waitForReady(undefined, 30000);
const schUuid = await eda.dmt_Schematic.createSchematic();
await eda.dmt_Project.waitForReady(undefined, 30000);
let sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
// try rename (needs page opened); non-fatal
try {
  const tab = await eda.dmt_EditorControl.openDocument(sch.page[0].uuid);
  if (tab && await eda.dmt_EditorControl.waitForDocumentReady(tab)) {
    await eda.dmt_Schematic.modifySchematicName(schUuid, '555_Breathing_LED');
    await eda.dmt_Project.waitForReady(undefined, 30000);
    await new Promise(r=>eda.sys_Timer.setTimeoutTimer('rn'+Math.random(), 800, r));
    const fresh = await eda.dmt_Schematic.getAllSchematicsInfo();
    sch = fresh.find(x=>x.uuid===schUuid) || sch;
  }
} catch (e) {}
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const identity = { projectId: proj.uuid, schematicName: sch.name, pageName: sch.page[0].name };

// 2. Components (anchor x,y; rotation 0; probe-verified pin geometry)
const parts = [
  {des:'U1', key:'NE555',    name:'NE555',                        x:600, y:400, val:'NE555'},
  {des:'R1', key:'R10K',     name:'0805W8F1002T5E_C17414',        x:800, y:500, val:'10k'},
  {des:'R2', key:'R100K',    name:'TP0805T100KP0505Z',            x:800, y:560, val:'100k'},
  {des:'R3', key:'R10K_B',   name:'0805W8F1002T5E_C17414',        x:400, y:500, val:'10k'},
  {des:'R4', key:'R1K',      name:'0805W8F1001T5E',               x:320, y:460, val:'1k'},
  {des:'C1', key:'C10U',     name:'CL21A106KAYNNNE_C15850',       x:800, y:440, val:'10uF/25V'},
  {des:'C2', key:'C100N',    name:'CC0805KRX7R9BB104',            x:800, y:340, val:'100nF'},
  {des:'C3', key:'C47U',     name:'CAP-SVP5*5.4-SMD 47uF/16V',    x:400, y:420, val:'47uF/16V'},
  {des:'C4', key:'C100N_B',  name:'CC0805KRX7R9BB104',            x:800, y:280, val:'100nF'},
  {des:'D1', key:'LED',      name:'KT-0603R',                     x:500, y:460, val:'RED'},
  {des:'J1', key:'HDR',      name:'PH2.0-2P',                     x:300, y:580, val:'5V_IN'}
];

// net per pin: key -> {pinNumber: net}
const pinNets = {
  U1: { '8':'VCC', '7':'DIS', '6':'THR', '5':'CV', '4':'VCC', '3':'OUT', '2':'THR', '1':'GND' },
  R1: { '1':'VCC', '2':'DIS' },
  R2: { '1':'DIS', '2':'THR' },
  R3: { '1':'OUT', '2':'RC' },
  R4: { '1':'RC',  '2':'LEDA' },
  C1: { '1':'THR', '2':'GND' },
  C2: { '1':'CV',  '2':'GND' },
  C3: { '1':'RC',  '2':'GND' },   // polarized: pin1 = + (right side), pin2 = - (left side)
  C4: { '1':'VCC', '2':'GND' },
  D1: { '1':'LEDA','2':'GND' },   // K = cathode = pin2 (left), A = anode = pin1 (right)
  J1: { '1':'VCC', '2':'GND' }
};

const report = { schName: sch.name, page: identity.pageName, placed: [], wires: [], labels: [], errors: [] };
const placed = {};
for (const p of parts) {
  const res = await eda.sch_SourcePrimitiveComponent.add({
    ...identity, libraryUuid: LIB, name: p.name, x: p.x, y: p.y,
    designator: p.des, rotation: 0, mirror: false,
    properties: { Value: p.val }
  });
  if (!res.ok) { report.errors.push({step:'place', des:p.des, err:res.error}); continue; }
  placed[p.key] = { ...p, pid: res.value.primitiveId };
  report.placed.push({ des:p.des, pid:res.value.primitiveId, name:p.name });
}

// 3. Stub wire + net label for every pin (Manhattan, outward from pin side)
for (const p of parts) {
  const pl = placed[p.key];
  if (!pl) continue;
  const geoRes = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pl.pid });
  if (!geoRes.ok) { report.errors.push({step:'geometry', des:p.des, err:geoRes.error}); continue; }
  for (const g of geoRes.value) {
    const net = pinNets[p.des] && pinNets[p.des][g.pinNumber];
    if (!net) { report.errors.push({step:'netmap', des:p.des, pin:g.pinNumber}); continue; }
    const L = 20 + (g.length || 0) * 0; // fixed 20-unit stub
    let dx = 0, dy = 0;
    if (g.side === 'left') dx = -L; else if (g.side === 'right') dx = L;
    else if (g.side === 'top') dy = L; else if (g.side === 'bottom') dy = -L;
    const x2 = g.x + dx, y2 = g.y + dy;
    const w = await eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[g.x, g.y], [x2, y2]] });
    if (!w.ok) { report.errors.push({step:'wire', des:p.des, pin:g.pinNumber, err:w.error}); continue; }
    report.wires.push(w.value);
    const lb = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...identity, net, x: x2, y: y2, rotation: 0, mirror: false });
    if (!lb.ok) { report.errors.push({step:'label', des:p.des, pin:g.pinNumber, net, err:lb.error}); continue; }
    report.labels.push({net, des:p.des, pin:g.pinNumber, x:x2, y:y2});
  }
}

// 4. Barriers
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: proj.uuid, timeoutMs: 30000 }).catch(e=>({ok:false,error:String(e)}));
let consistent = null;
try { consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }); } catch(e) { consistent = String(e); }
report.persisted = persisted && persisted.ok;
report.consistent = consistent;
report.errorCount = report.errors.length;
return report;
