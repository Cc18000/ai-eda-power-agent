const out = {};
for (const id of ['C2960','C2566','C142454','C970829','C49678']) {
  const d = await eda.lib_Device.getByLcscIds(id);
  out[id] = { name:d.name, symbolName:d.symbolName, symbolUuid:d.symbolUuid, footprintName:d.footprintName, lib:d.libraryUuid, cls:d.classification, other:d.otherProperty, symKeys: d.symbol ? Object.keys(d.symbol) : null, symTitle: d.symbol && (d.symbol.title||d.symbol.name||d.symbol.displayTitle) };
}
// test search
try {
  const s = await eda.lib_Device.search('IR2104', undefined, undefined, undefined, 5, 1);
  out.searchIR2104 = (s||[]).map(x=>({keys:Object.keys(x), name:x.name||x.title||x.displayTitle, uuid:x.uuid, supplierId:x.supplierId||x.supplierPart||x.lcsc}));
} catch(e) { out.searchErr = String(e && e.message || e); }
return out;
