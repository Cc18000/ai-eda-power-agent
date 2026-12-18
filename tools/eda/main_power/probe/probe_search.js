const kws = ['1N4148','SMBJ30A','SMAJ33A','78M12','78M05','AOD4185','AO4407','2N7002','LED 0805','0805W8F1001T5E','0805W8F1003T5E','0805W8F4701T5E','0805W8F5101T5E','0805W8F2202T5E','0805W8F1000T5E','10R 0805','22k 1W','10k 1W','0.05R 2512','220uF 35V','470uF 35V','220uF 100V','1uF 25V 0805','10nF 50V 0805','1nF 50V 0805','10uF 25V 0805','10uF 100V','100nF 100V','220uH','1mH','2.2mH','10uH','NTC 15D','MF72','fuse 2A','PTC 1A','3296W','5.08 2P','1x4P 2.54','6x6 轻触','EE30','transformer'];
const out = {};
for (const kw of kws) {
  try {
    const r = await eda.lib_Device.search(kw, undefined, undefined, undefined, 4, 1);
    out[kw] = (r||[]).map(x => (x.name||'') + '|' + (x.supplierId||'') + '|' + (x.footprint&&(x.footprint.title||x.footprint.name||x.footprint.displayTitle)||''));
  } catch(e) { out[kw] = 'ERR:' + (e && e.message || e); }
}
return out;
