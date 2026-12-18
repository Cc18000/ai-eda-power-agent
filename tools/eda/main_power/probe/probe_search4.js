const kws = ['RC0805FR-0710RL','0805W8F10R0T5E','0805 10R','0805W8J100JT5E','10Ω 0805','CL21A106KAYNNNE','C15850','78M05 TO-252'];
const out = {};
for (const kw of kws) {
  try {
    const r = await eda.lib_Device.search(kw, undefined, undefined, undefined, 5, 1);
    out[kw] = (r||[]).map(x => (x.name||'') + '|' + (x.supplierId||'') + '|' + (x.footprint&&(x.footprint.title||x.footprint.name||x.footprint.displayTitle)||''));
  } catch(e) { out[kw] = 'ERR:' + (e && e.message || e); }
}
// verify getByLcscIds for a few
out.byId = {};
for (const id of ['C2992579','C15850','C186779','C723860','C9900015239','C9900066565','C9900017027','C9900089420','C9900014294','C9900015114','C9900190518','C9900292356','C9900018138','C2691448','C3165649','C208481','C54560843','C48641779','C541639','C28233','C28233','C94121','C83170','C141772','C175352','C175347','C149504','C17414','C17673','C27834','C17513','C17408','C347282','C266337','C143131','C2984007','C727149','C7437620','C52191496','C142454','C15219','C2960','C2967','C5804606','C2060768','C67470','C2566','C970829','C49678','C22396880']) {
  try { const d = await eda.lib_Device.getByLcscIds(id); out.byId[id] = d ? (d.name + '|' + (d.footprintName||'')) : null; } catch(e) { out.byId[id] = 'ERR'; }
}
return out;
