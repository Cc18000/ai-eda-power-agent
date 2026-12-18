const kws = ['CL21B104KCFNNNE','100nF 100V 0805','CRH2512F10K0E04Z','2512 10k 1W','0.05R 2512 1%','2A 250V 5*20','5x20 2A','0251002','MF-R110','MF-MSMF110','1812L110','JK60-110','自恢复保险丝','EE22','EE25','EE30','脉冲变压器','1:1 变压器','EE19','EE16-210112','C14663','LED 绿色 0805','KT-0603G'];
const out = {};
for (const kw of kws) {
  try {
    const r = await eda.lib_Device.search(kw, undefined, undefined, undefined, 4, 1);
    out[kw] = (r||[]).map(x => (x.name||'') + '|' + (x.supplierId||'') + '|' + (x.footprint&&(x.footprint.title||x.footprint.name||x.footprint.displayTitle)||''));
  } catch(e) { out[kw] = 'ERR:' + (e && e.message || e); }
}
return out;
