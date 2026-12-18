const out = { lcsc: {}, search: {}, errs: [] };
const ids = ['C2960','C2967','C15219','C5804606','C2060768','C67470','C2566','C52191496','C142454','C970829','C49678','C22396880'];
for (const id of ids) {
  try {
    const r = await eda.lib_Device.getByLcscIds(id);
    const d = Array.isArray(r) ? r[0] : r;
    if (!d) { out.lcsc[id] = null; continue; }
    out.lcsc[id] = { keys: Object.keys(d), uuid: d.uuid, name: d.name || d.title || d.displayTitle, supplierId: d.supplierId };
  } catch(e) { out.lcsc[id] = 'ERR:' + (e && e.message || e); }
}
try {
  const g = await eda.lib_Device.batchSearchDevices({ queries: [{ wd: 'IR2104', limit: 2 }] });
  out.search.shape = JSON.stringify(g).slice(0, 3000);
} catch(e) { out.errs.push('batch:' + (e && e.message || e)); }
return out;
