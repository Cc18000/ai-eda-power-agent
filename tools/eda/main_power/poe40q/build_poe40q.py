"""Build the POE40Q-24ED custom project-library device script for JLCEDA Pro 4.1.128.

Writes `_gen_create.js` next to this file. Run it inside an open (headless OK) project
session:

    lceda-pro invoke --session <sid> --code-file tools/eda/main_power/poe40q/_gen_create.js --timeout 180000

What the JS does (all through the official `eda.*` API, no disk hacks):
  1. lib_Symbol.create('project', 'POE40Q-24ED', [], 2, desc)      -> new project-library symbol uuid
  2. dmt_EditorControl.openLibraryDocument(<project uuid>, '2', symUuid)  (the real project-library
     uuid is the PROJECT uuid; the literal 'project' only works for create/get, not for opening docs)
  3. sys_FileManager.getDocumentSource()                          -> live editor skeleton (DOCHEAD/CANVAS/PART)
  4. rebuild the source: skeleton + 10 PIN + 30 pin-ATTR + RECT + 2 symbol-ATTR
  5. lib_Symbol.updateDocumentSource(symUuid, <project uuid>, src) -> true, then sch_Document.save()
     to persist it into the project-library item (without save() the item reverts to the empty shell
     when the document is closed). The source must end with a trailing newline or it is rejected.
  6. closeDocument; same open/commit/save for the footprint (pcb_Document.save(); source built by
     build_footprint_source)
  7. lib_Device.create('project', 'POE40Q-24ED', [], {symbolUuid, footprintUuid}, desc, property)

Geometry (Coilcraft POE40Q-24ED, Document 1468):
  Land pattern: 5 pads/side, pitch 2.50 mm, pad 1.55 x 1.23 mm, column centres 14.99 mm,
                pin 1 top-left, left column 1..5 top->bottom, right column 10..6 top->bottom.
  Body: 14.5 x 13.0 mm, height 14.0 mm.
  Symbol: simple box, left pins 1..5, right pins 10..6 (top->bottom), all Passive.

Usage:  python build_poe40q.py            (writes _gen_create.js)
"""
import io, json, os, time

HERE = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------------------- parameters
DEVICE_NAME = "POE40Q-24ED"
SYMBOL_NAME = "POE40Q-24ED"            # symbol name == device name (system-library convention)
FOOTPRINT_NAME = "XFMR-SMD_L14.5-W13.0-P2.50"
VALUE_TEXT = "POE40Q-24ED PoE Flyback Transformer 40W 1:1:0.5 Lm 27.8uH Lk 0.14uH Isat 3.7A 1500Vrms"
DESCRIPTION = VALUE_TEXT
MPN = "POE40Q-24ED"
MANUFACTURER = "Coilcraft"
LCSC = "C39327599"
SUPPLIER_FOOTPRINT = "SMD-10P_14.5x13.0mm_P2.50mm"
DATASHEET = "https://www.coilcraft.com/getmedia/71a3c6d3-d040-4587-8bbd-dd1492f81afc/poexxq.pdf"

MIL = 39.3701  # 1 mm in mil (PCB source unit)
PAD_W_MM, PAD_H_MM = 1.55, 1.23
PITCH_MM = 2.50
COL_MM = 14.99
BODY_W_MM, BODY_H_MM = 14.5, 13.0


def r3(v):
    return round(v, 3)


def dumps(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


# ----------------------------------------------------------------------------- efoo (footprint)
SYM_HEAD_CLIENT = "81f75dc3b97b5fce"
FP_CLIENT = "4014a184d3940f03"


def build_footprint_source(fp_uuid, ts_ms):
    """Footprint source (stored efoo format, accepted by lib_Footprint.updateDocumentSource).

    Boilerplate (CANVAS, LAYER*, ACTIVE_LAYER, PREFERENCE, LAYER_PHYS*, NET, PRIMITIVE*) is taken
    from templates/ref_fp_template.efoo (captured from the system-library PER1405 footprint);
    pads / silkscreen / courtyard are ours."""
    tpl = io.open(os.path.join(HERE, "templates", "ref_fp_template.efoo"), encoding="utf-8").read().split("\n")
    tpl = [l for l in tpl if l.strip()]

    def typ(l):
        return json.loads(l.split("||")[0]).get("type")

    def body(l):
        return json.loads(l.split("||")[1].rstrip("|"))

    head = []   # CANVAS + LAYER* + ACTIVE_LAYER + PREFERENCE + LAYER_PHYS*
    tail = []   # NET + ATTR(Footprint) + PRIMITIVE*
    seen_prim = False
    for l in tpl:
        t = typ(l)
        if t in ("DOCHEAD", "META", "ELE_PLACEHOLDER", "ATTR", "FILL", "PAD", "POLY"):
            if t == "ATTR" and body(l).get("key") == "Footprint":
                tail.append(l)
            continue
        if t == "NET":
            tail.append(l)
            seen_prim = True
        elif seen_prim:
            tail.append(l)
        else:
            head.append(l)

    out = []
    out.append(dumps({"type": "DOCHEAD"}) + "||" + dumps({"docType": "FOOTPRINT", "client": SYM_HEAD_CLIENT,
                 "uuid": fp_uuid, "updateTime": ts_ms, "version": str(ts_ms), "editVersion": "4.1.128", "user": {}}) + "|")
    out.extend(head)

    ticket = 0

    def emit(t, id_, b, client=FP_CLIENT):
        nonlocal ticket
        ticket += 1
        out.append(dumps({"type": t, "ticket": ticket, "id": id_, "client": client}) + "||" + dumps(b) + "|")

    def placeholder(dt, mx):
        nonlocal ticket
        ticket += 1
        n = sum(1 for l in out if '"type":"ELE_PLACEHOLDER"' in l) + 1
        out.append(dumps({"type": "ELE_PLACEHOLDER", "ticket": ticket, "id": "placeholder%d" % n, "client": FP_CLIENT})
                   + "||" + dumps({"dataType": dt, "max": mx}) + "|")

    # ---- geometry in mil
    pw, ph = r3(PAD_W_MM * MIL), r3(PAD_H_MM * MIL)
    col = r3(COL_MM / 2 * MIL)
    pitch = r3(PITCH_MM * MIL)
    pad_x = col
    pad_y = [r3(2 * pitch), r3(pitch), 0, r3(-pitch), r3(-2 * pitch)]  # top -> bottom
    # silkscreen outline: just outside the pads (X) and 0.25 mm outside the 13.0 mm body (Y)
    sx, sy = r3(pad_x + pw / 2 + 18), r3(BODY_H_MM / 2 * MIL + 10)
    cx, cy = r3(sx + 10), r3(sy + 10)                                    # courtyard

    eid = 0
    z = 0

    def nid():
        nonlocal eid
        eid += 1
        return "e%d" % eid

    # ATTRs
    placeholder("ATTR", 1)
    z += 1
    emit("ATTR", nid(), {"groupId": 0, "parentId": "", "layerId": 3, "x": None, "y": None, "key": "Name",
                         "value": FOOTPRINT_NAME, "keyVisible": False, "valueVisible": False, "fontFamily": "default",
                         "fontSize": 67.5, "strokeWidth": 6, "bold": False, "italic": False, "origin": "LEFT_BOTTOM",
                         "angle": 0, "reverse": False, "expansion": 0, "mirror": False, "locked": False, "zIndex": z})
    z += 1
    emit("ATTR", nid(), {"groupId": 0, "parentId": "", "layerId": 3, "x": None, "y": None, "key": "Designator",
                         "value": "?", "keyVisible": False, "valueVisible": False, "fontFamily": "default",
                         "fontSize": 67.5, "strokeWidth": 6, "bold": False, "italic": False, "origin": "LEFT_BOTTOM",
                         "angle": 0, "reverse": False, "expansion": 0, "mirror": False, "locked": False, "zIndex": z})

    # FILL: pin-1 dot (top silkscreen, next to pad 1) + courtyard rectangle (component shape layer 48)
    placeholder("FILL", z + 1)
    z += 1
    dot_x, dot_y = r3(-pad_x + 16), r3(sy - 22)
    emit("FILL", nid(), {"groupId": 0, "netName": "", "layerId": 3, "width": 6, "fillStyle": "SOLID",
                         "path": [["CIRCLE", dot_x, dot_y, 7]], "locked": False, "zIndex": z,
                         "isBridgingCopper": False, "networkList": [], "refs": []})
    z += 1
    emit("FILL", nid(), {"groupId": 0, "netName": "", "layerId": 48, "width": 0.2, "fillStyle": "SOLID",
                         "path": [[cx, -cy, "L", cx, cy, -cx, cy, -cx, -cy, cx, -cy]], "locked": False, "zIndex": z,
                         "isBridgingCopper": False, "networkList": [], "refs": []})

    # PADs: left column 1..5 top->bottom at x=-col, right column 10..6 top->bottom at x=+col
    placeholder("PAD", z + 1)
    pads = []
    for i, num in enumerate([1, 2, 3, 4, 5]):
        pads.append((num, -pad_x, pad_y[i]))
    for i, num in enumerate([10, 9, 8, 7, 6]):
        pads.append((num, pad_x, pad_y[i]))
    pads.sort(key=lambda p: p[0])
    for (num, x, y) in pads:
        z += 1
        emit("PAD", nid(), {"groupId": 0, "netName": "", "layerId": 1, "num": str(num), "centerX": x, "centerY": y,
                            "padAngle": 0, "hole": {"holeType": "ROUND", "width": 0, "height": 0},
                            "defaultPad": {"padType": "RECT", "width": pw, "height": ph, "radius": 0},
                            "specialPad": [], "padOffsetX": 0, "padOffsetY": 0, "relativeAngle": 0, "plated": True,
                            "padType": "NORMAL", "topSolderExpansion": 2, "bottomSolderExpansion": 2,
                            "topPasteExpansion": 0, "bottomPasteExpansion": 0, "locked": False, "zIndex": z,
                            "connectMode": None, "spokeSpace": None, "spokeWidth": None, "spokeAngle": None,
                            "padLen": 0})

    # POLY: top silkscreen outline
    placeholder("POLY", z + 1)
    z += 1
    emit("POLY", nid(), {"groupId": 0, "netName": "", "layerId": 3, "width": 6,
                         "path": [-sx, -sy, "L", -sx, sy, sx, sy, sx, -sy, -sx, -sy], "locked": False, "zIndex": z,
                         "polyType": "NORMAL"})

    out.extend(tail)
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------- JS generator
JS_TEMPLATE = r"""
const out = { steps: {} };
const dump = (e) => { try { const o = { str: String(e).slice(0, 240) }; try { o.json = JSON.stringify(e).slice(0, 300); } catch (x) {} return o; } catch (x) { return String(x); } };
const T = async (k, f) => { try { const r = await f(); out.steps[k] = r === undefined ? 'UNDEFINED' : r; return r; } catch (e) { out.steps[k] = 'THROW ' + JSON.stringify(dump(e)); return undefined; } };
const sleep = (ms) => new Promise(r => eda.sys_Timer.setTimeoutTimer('s' + Math.random(), ms, r));
const SYM = __SYM_PARAMS__;
const FP_SRC = __FP_SRC__;
const META = __META__;

await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
for (let i = 0; i < 40; i++) { const p = await eda.dmt_Project.getCurrentProjectInfo().catch(() => null); if (p && p.uuid) break; await sleep(300); }
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const PU = proj && proj.uuid;
out.project = { name: proj && proj.friendlyName, uuid: PU };
if (!PU) { out.error = 'no project'; return out; }
const LIB = 'project';
const J = JSON.stringify;

// ---- live-format symbol source: skeleton (DOCHEAD/CANVAS/PART) from the editor + our geometry
function buildSymSource(liveSrc) {
  const lines = liveSrc.split('\n').map(s => s.trim()).filter(Boolean);
  const parts = lines.map(l => { const i = l.indexOf('||'); return [JSON.parse(l.slice(0, i)), JSON.parse(l.slice(i + 2).replace(/\|\s*$/, ''))]; });
  const dochead = lines[0];
  const canvas = lines.find(l => l.indexOf('"type":"CANVAS"') > 0) || (J({ type: 'CANVAS', ticket: 1, id: 'CANVAS' }) + '||' + J({ originX: 0, originY: 0 }) + '|');
  const part = parts.find(p => p[0].type === 'PART');
  const partId = part[0].id;
  const partTitle = SYM.symbolName + '.1';
  const outLines = [];
  outLines.push(dochead);
  outLines.push(canvas);
  outLines.push(J({ type: 'PART', ticket: 2, id: partId }) + '||' + J({ title: partTitle, Footprints: [] }) + '|');
  let ticket = 2, eid = 0, z = 0;
  const add = (type, body) => { ticket++; eid++; outLines.push(J({ type, ticket, id: 'e' + eid }) + '||' + J(body) + '|'); return 'e' + eid; };
  const pinAttr = (pid, key, value, visible, x, y, fs, align) => ({
    x, y, rotation: 0, color: null, fontFamily: null, fontSize: fs, fontWeight: false, italic: false, underline: false, strikeout: false,
    align, value, keyVisible: false, valueVisible: visible, key, fillColor: null, parentId: pid, zIndex: ++z, locked: false, partId
  });
  for (const p of SYM.pins) {
    z++;
    const pid = add('PIN', { display: true, x: p.x, y: p.y, length: SYM.pinLength, rotation: p.rot, color: null, pinShape: 'NONE', zIndex: z, locked: false, partId });
    add('ATTR', pinAttr(pid, 'Pin Name', String(p.num), false, null, null, 9.72222, 'RIGHT_BOTTOM'));
    add('ATTR', pinAttr(pid, 'Pin Number', String(p.num), true, p.x + (p.rot === 0 ? 15 : -15), p.y - 1, 9.72222, 'LEFT_BOTTOM'));
    add('ATTR', pinAttr(pid, 'Pin Type', SYM.pinType, false, null, null, 6.75, 'LEFT_BOTTOM'));
  }
  z++;
  add('RECT', { radiusX: 0, radiusY: 0, dotX1: -SYM.halfW, dotX2: SYM.halfW, dotY1: -SYM.halfH, dotY2: SYM.halfH, strokeColor: null, strokeStyle: 'SOLID', fillColor: null, strokeWidth: 1, fillStyle: 'NONE', rotation: 0, text: { x: 0, y: 0, align: null, zIndex: null, locked: null, groupId: null, fillColor: null, strikeout: null, color: null, rotation: 0 }, zIndex: z, locked: false, partId });
  add('ATTR', { ...pinAttr(partId, 'Name', SYM.symbolName, false, null, null, 6.75, 'LEFT_BOTTOM'), parentId: partId });
  add('ATTR', { ...pinAttr(partId, 'Designator', SYM.designator, false, null, null, 6.75, 'LEFT_BOTTOM'), parentId: partId });
  return outLines.join('\n') + '\n';
}

// 1) SYMBOL: create shell -> open in editor (project uuid is the project-library uuid) -> commit source -> close
const symUuid = await T('symCreate', () => eda.lib_Symbol.create(LIB, SYM.symbolName, [], 2, META.description));
out.symUuid = symUuid;
if (typeof symUuid === 'string') {
  const tabS = await T('symOpenDoc', () => eda.dmt_EditorControl.openLibraryDocument(PU, '2', symUuid));
  if (tabS) {
    await T('symReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabS));
    await sleep(250);
    const live = await T('symLive', () => eda.sys_FileManager.getDocumentSource());
    if (typeof live === 'string') {
      const src = buildSymSource(live);
      out.steps.symSrcLen = src.length;
      await T('symCommit', () => eda.lib_Symbol.updateDocumentSource(symUuid, PU, src));
      await sleep(300);
      // commit to the library item: sch_Document.save() acts on the active (symbol) document
      await T('symSave', () => eda.sch_Document.save());
      await sleep(1200);
      await T('symClose', () => eda.dmt_EditorControl.closeDocument(tabS));
      await sleep(600);
    }
  }
  await T('symGet', () => eda.lib_Symbol.get(symUuid, LIB));
  await T('symSrcLen', () => eda.lib_Symbol.getDocumentSource(symUuid, LIB).then(s => s ? s.length : s));
  const g = await T('symGeo', () => eda.lib_Symbol.getGeometry(symUuid, LIB));
  out.symPins = g && g.pins ? g.pins.map(p => ({ n: p.pinNumber, name: p.pinName, x: p.x, y: p.y, rot: p.rotation, side: p.side, len: p.length, dir: p.direction })) : g;
  if (g && g.bodyBBox) out.symBody = g.bodyBBox;
}

// 2) FOOTPRINT: create shell -> open in editor -> commit our efoo source -> close
const fpUuid = await T('fpCreate', () => eda.lib_Footprint.create(LIB, META.footprintName, [], META.description));
out.fpUuid = fpUuid;
if (typeof fpUuid === 'string') {
  const tabF = await T('fpOpenDoc', () => eda.dmt_EditorControl.openLibraryDocument(PU, '4', fpUuid));
  if (tabF) {
    await T('fpReady', () => eda.dmt_EditorControl.waitForDocumentReady(tabF));
    await sleep(250);
    await T('fpCommit', () => eda.lib_Footprint.updateDocumentSource(fpUuid, PU, FP_SRC.replace(/__FP_UUID__/g, fpUuid)));
    await sleep(300);
    // commit to the library item: pcb_Document.save() acts on the active (footprint) document
    await T('fpSave', () => eda.pcb_Document.save());
    await sleep(1200);
    await T('fpClose', () => eda.dmt_EditorControl.closeDocument(tabF));
    await sleep(600);
  }
  await T('fpGet', () => eda.lib_Footprint.get(fpUuid, LIB));
  await T('fpSrcLen', () => eda.lib_Footprint.getDocumentSource(fpUuid, LIB).then(s => s ? s.length : s));
  const fg = await T('fpGeo', () => eda.lib_Footprint.getGeometry(fpUuid, LIB));
  out.fpPads = fg && fg.pads ? fg.pads.map(p => ({ n: p.padNumber, x: p.x, y: p.y, w: p.width, h: p.height, rot: p.rotation, shape: p.shape, type: p.type })) : fg;
  if (fg && fg.bodyBBox) out.fpBody = fg.bodyBBox;
  if (fg && fg.courtyardBBox) out.fpCourt = fg.courtyardBBox;
}

// 3) DEVICE bound to the symbol + footprint
if (typeof symUuid === 'string' && typeof fpUuid === 'string') {
  const devUuid = await T('devCreate', () => eda.lib_Device.create(LIB, META.deviceName, [], { symbolUuid: symUuid, footprintUuid: fpUuid }, META.description, META.property));
  out.devUuid = devUuid;
  if (typeof devUuid === 'string') {
    // NOTE: lib_Device.get() throws for project-library devices in 4.1.128; search() is the working lookup
    await T('devGet', () => eda.lib_Device.get(devUuid, LIB));
    const found = await T('devSearch', () => eda.lib_Device.search(META.deviceName, LIB, undefined, undefined, 5, 1));
    const hit = Array.isArray(found) ? found.find(d => d.uuid === devUuid) : null;
    out.device = hit ? { uuid: hit.uuid, name: hit.name, symbolUuid: hit.symbolUuid, footprintUuid: hit.footprintUuid, footprintName: hit.footprintName, supplierId: hit.supplierId, manufacturer: hit.manufacturer, manufacturerId: hit.manufacturerId, otherProperty: hit.otherProperty } : found;
  }
}
return out;
"""


def main():
    ts = int(time.time() * 1000)
    fp_src = build_footprint_source("__FP_UUID__", ts)
    half_w, half_h = 20, 50
    pins = []
    for i, num in enumerate([1, 2, 3, 4, 5]):       # left, top -> bottom
        pins.append({"num": num, "x": -40, "y": -40 + i * 20, "rot": 0})
    for i, num in enumerate([10, 9, 8, 7, 6]):      # right, top -> bottom
        pins.append({"num": num, "x": 40, "y": -40 + i * 20, "rot": 180})
    sym = {"symbolName": SYMBOL_NAME, "designator": "T?", "pinLength": 20, "pinType": "Passive",
           "halfW": half_w, "halfH": half_h, "pins": pins}
    meta = {
        "deviceName": DEVICE_NAME, "symbolName": SYMBOL_NAME, "footprintName": FOOTPRINT_NAME,
        "description": DESCRIPTION,
        "property": {
            "designator": "T", "addIntoBom": True, "addIntoPcb": True,
            "manufacturer": MANUFACTURER, "manufacturerId": MPN, "supplier": "LCSC", "supplierId": LCSC,
            "otherProperty": {
                "Value": VALUE_TEXT, "Description": DESCRIPTION, "Manufacturer": MANUFACTURER,
                "Manufacturer Part": MPN, "Supplier": "LCSC", "Supplier Part": LCSC,
                "Supplier Footprint": SUPPLIER_FOOTPRINT, "Datasheet": DATASHEET,
                "Add into BOM": "yes", "Convert to PCB": "yes",
            },
        },
    }
    js = (JS_TEMPLATE.replace("__SYM_PARAMS__", dumps(sym)).replace("__FP_SRC__", dumps(fp_src))
          .replace("__META__", dumps(meta)))
    p = os.path.join(HERE, "_gen_create.js")
    io.open(p, "w", encoding="utf-8", newline="\n").write(js)
    print("wrote", p, len(js), "bytes; fp src", len(fp_src))


if __name__ == "__main__":
    main()
