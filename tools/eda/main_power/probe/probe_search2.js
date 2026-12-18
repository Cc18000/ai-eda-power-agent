const kws = ['0805W8F10R0T5E','CC0805KRX7R9BB102','CC0805KRX7R9BB103','CC0805KRX5R8BB105','CC0805KRX7R0BB104','10nF 0805','1nF 0805','1uF 0805','10uF 1206','10uF 1210 100V','220uF 100V 电解','470uF 35V 电解','220uF 35V 电解','22k 2512','10k 2512','BZT52C12','3296W-103','MF72 15','15D-9','2A 保险丝','保险丝 2A 250V','自恢复保险丝 1A','1812 1A','PZ254V-11-04P','KF2EDGK-5.08-2P','EE16','EE25 变压器','变压器','AOD4185_C2984007','X322508MSB2MS','10k 3296'];
const out = {};
for (const kw of kws) {
  try {
    const r = await eda.lib_Device.search(kw, undefined, undefined, undefined, 4, 1);
    out[kw] = (r||[]).map(x => (x.name||'') + '|' + (x.supplierId||'') + '|' + (x.footprint&&(x.footprint.title||x.footprint.name||x.footprint.displayTitle)||''));
  } catch(e) { out[kw] = 'ERR:' + (e && e.message || e); }
}
return out;
