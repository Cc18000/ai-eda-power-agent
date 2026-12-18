// ============================================================================
// AI_EDA Main Power — 24V isolated wide-output CNC supply (BOM v1.5 / ECO-006; LCSC synced to hardware/bom/LCSC_MAP_v1.5.json)
// Generates the schematic through the *real* JLCEDA Pro 4.1.128 CLI Source APIs:
//   - 1 schematic "Schematic_main_power", 4 pages (module split)
//   - all parts resolved from the client system library via LCSC ids
//   - every connected pin gets a 20-unit stub + net label (same-name labels tie pages)
// Returned object is the generation report (saved by the caller to gen_report.json).
// ============================================================================
const PAGE_NAMES = ['01_Input_Inv_T1', '02_Rect_Boost_Buck_Out', '03_Aux_Isolated_Power', '04_Sense_Protect_MCU'];
const report = { stages: [], warnings: [], errors: [], pages: [], placed: [], ncPins: [], collisions: [], labelCount: 0, wireCount: 0 };

await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
for (const s of (schs || [])) {
  try { await eda.dmt_Schematic.deleteSchematic(s.uuid); } catch (e) { report.warnings.push('delSch:' + (e && e.message || e)); }
}
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('d0' + Math.random(), 400, r));
const schUuid = await eda.dmt_Schematic.createSchematic();
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
const proj = await eda.dmt_Project.getCurrentProjectInfo();
let sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
report.stages.push({ createSchematic: schUuid });

// add 3 more pages
for (let i = 1; i < 4; i++) {
  const pu = await eda.dmt_Schematic.createSchematicPage(schUuid);
  if (!pu) report.errors.push('createSchematicPage failed #' + i);
  await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
}
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('pg' + Math.random(), 600, r));
sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
for (let i = 0; i < sch.page.length && i < PAGE_NAMES.length; i++) {
  try {
    const ok = await eda.dmt_Schematic.modifySchematicPageName(sch.page[i].uuid, PAGE_NAMES[i]);
    if (!ok) report.warnings.push('pageRename returned false #' + i);
  } catch (e) { report.warnings.push('pageRename #' + i + ':' + (e && e.message || e)); }
}
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('pg2' + Math.random(), 600, r));
sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
if (sch.page.length !== 4) report.errors.push('expected 4 pages, got ' + sch.page.length);

// rename schematic (needs a page opened + settle time; verified by read-back); non-fatal
try {
  const tab = await eda.dmt_EditorControl.openDocument(sch.page[0].uuid);
  if (tab && await eda.dmt_EditorControl.waitForDocumentReady(tab)) {
    await eda.dmt_Schematic.modifySchematicName(schUuid, 'Schematic_main_power');
    await eda.dmt_Project.waitForReady(undefined, 30000);
    await new Promise(r => eda.sys_Timer.setTimeoutTimer('rn' + Math.random(), 1500, r));
    const fresh = await eda.dmt_Schematic.getAllSchematicsInfo();
    const me = (fresh || []).find(x => x.uuid === schUuid);
    if (me) sch = me;
  }
} catch (e) { report.warnings.push('renameSch:' + (e && e.message || e)); }
if (sch.name !== 'Schematic_main_power') report.warnings.push('schematic name after rename: ' + sch.name);
const pageNames = sch.page.map(p => p.name);
report.schematic = { uuid: schUuid, name: sch.name, pages: pageNames };
report.stages.push({ pages: pageNames });

// ---------------------------------------------------------------------------
// Parts: d=designator, id=library LCSC (symbol), lcsc=MAP supplier LCSC, v=Value, mpn=MPN, ph=placeholder reason, old=previous LCSC, p=page(0..3), c=column(0..10), r=row(0..10)
// nominal placement x = 100 + 140*c, y = 100 + 100*r  (A4 landscape 1655 x 1170),
// then per-part 0/5-unit nudge so pins land on the 10-unit grid (see Phase 1).
// ---------------------------------------------------------------------------
const PARTS = [
  // ===== PAGE 1: input protection + full bridge inverter + drivers + T1 =====
  { d:'J1', id:'C430457', lcsc:'C430457', old:'C9900089420', v:'DB2EVC-5.08-2P-BK', mpn:'DB2EVC-5.08-2P-BK（DORABO 地博）', p:0, c:0, r:0 },
  { d:'F1', id:'C3165649', lcsc:'C142702', v:'2A/250V slow（5×20 慢断）', mpn:'0218002.MXP（Littelfuse）', ph:'MAP C142702 不在客户端系统库；保留原 C3165649（0251002.MXL 轴向）符号占位，属性按 MAP；PCB 阶段换 5×20 玻璃管+座(C206887)', p:0, c:1, r:0 },
  { d:'TVS1', id:'C178227', lcsc:'C178227', old:'C356769', v:'SMBJ28A（单向 TVS，28V 截止，SMB/DO-214AA，600W）', mpn:'SMBJ28A（Littelfuse）', p:0, c:2, r:0 },
  { d:'Q7', id:'C400894', lcsc:'C400894', old:'C2984007', v:'AOD4185', mpn:'AOD4185（AOS 原厂）', p:0, c:4, r:0 },
  { d:'D12', id:'C541639', v:'BZT52C12', mpn:'BZT52C12（AnBon 安邦）', p:0, c:5, r:0 },
  { d:'RQ7G', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:6, r:0 },
  { d:'C0', id:'C3291472', lcsc:'C3291472', old:'C2992607', v:'220µF/50V 固态聚合物', mpn:'SVZ1HM221GCRE00RAXXX（AISHI 艾华，固态）', p:0, c:7, r:0 },
  { d:'C0B', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:0, c:8, r:0 },
  { d:'Q1', id:'C2566', v:'IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）', mpn:'IRF540NPBF', p:0, c:1, r:3 },
  { d:'Q2', id:'C2566', v:'IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）', mpn:'IRF540NPBF', p:0, c:3, r:3 },
  { d:'Q3', id:'C2566', v:'IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）', mpn:'IRF540NPBF', p:0, c:5, r:3 },
  { d:'Q4', id:'C2566', v:'IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）', mpn:'IRF540NPBF', p:0, c:7, r:3 },
  { d:'RG1', id:'C96347', v:'10Ω ±1% 0805（栅极串联电阻 ×6）', mpn:'RC0805FR-0710RL', p:0, c:0, r:3 },
  { d:'RG2', id:'C96347', v:'10Ω ±1% 0805（栅极串联电阻 ×6）', mpn:'RC0805FR-0710RL', p:0, c:2, r:3 },
  { d:'RG3', id:'C96347', v:'10Ω ±1% 0805（栅极串联电阻 ×6）', mpn:'RC0805FR-0710RL', p:0, c:4, r:3 },
  { d:'RG4', id:'C96347', v:'10Ω ±1% 0805（栅极串联电阻 ×6）', mpn:'RC0805FR-0710RL', p:0, c:6, r:3 },
  { d:'RGS1', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:1, r:2 },
  { d:'RGS2', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:3, r:2 },
  { d:'RGS3', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:5, r:2 },
  { d:'RGS4', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:7, r:2 },
  { d:'TVS2', id:'C143131', v:'SMAJ33A（单向 TVS，33V 截止，SMA ×5：TVS2–TVS5 逆变钳位 + TVS6 U9 局部钳位）', mpn:'SMAJ33A', p:0, c:1, r:4 },
  { d:'TVS3', id:'C143131', v:'SMAJ33A（单向 TVS，33V 截止，SMA ×5：TVS2–TVS5 逆变钳位 + TVS6 U9 局部钳位）', mpn:'SMAJ33A', p:0, c:3, r:4 },
  { d:'TVS4', id:'C143131', v:'SMAJ33A（单向 TVS，33V 截止，SMA ×5：TVS2–TVS5 逆变钳位 + TVS6 U9 局部钳位）', mpn:'SMAJ33A', p:0, c:5, r:4 },
  { d:'TVS5', id:'C143131', v:'SMAJ33A（单向 TVS，33V 截止，SMA ×5：TVS2–TVS5 逆变钳位 + TVS6 U9 局部钳位）', mpn:'SMAJ33A', p:0, c:7, r:4 },
  { d:'U2', id:'C2960', v:'IR2104STRPBF（半桥驱动，600V 浮动）', mpn:'IR2104STRPBF', p:0, c:1, r:6 },
  { d:'U3', id:'C2960', v:'IR2104STRPBF（半桥驱动，600V 浮动）', mpn:'IR2104STRPBF', p:0, c:5, r:6 },
  { d:'D7', id:'C7437620', v:'1N4148（快恢复开关二极管，DO-35）', mpn:'1N4148', p:0, c:0, r:5 },
  { d:'C4', id:'C141772', v:'1µF/50V X7R 0805（自举电容）', mpn:'CT41G-0805-2X1-50V-1uF-K(N)', p:0, c:1, r:5 },
  { d:'RIN1', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:2, r:5 },
  { d:'RSD1', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:3, r:5 },
  { d:'D8', id:'C7437620', v:'1N4148（快恢复开关二极管，DO-35）', mpn:'1N4148', p:0, c:4, r:5 },
  { d:'C5', id:'C141772', v:'1µF/50V X7R 0805（自举电容）', mpn:'CT41G-0805-2X1-50V-1uF-K(N)', p:0, c:5, r:5 },
  { d:'RIN2', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:6, r:5 },
  { d:'RSD2', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:0, c:7, r:5 },
  { d:'C_DC1', id:'C3767651', lcsc:'C3775356', v:'4.7µF/63V film（±5%，P=22.5mm）', mpn:'R60DN44705030J（KEMET 基美）', ph:'MAP C3775356 不在客户端系统库；保留原 C3767651（TDK B32522 P=15）符号占位，属性按 MAP；PCB 阶段换 P=22.5 封装', p:0, c:0, r:1 },
  { d:'C_DC2', id:'C3767651', lcsc:'C3775356', v:'4.7µF/63V film（±5%，P=22.5mm）', mpn:'R60DN44705030J（KEMET 基美）', ph:'MAP C3775356 不在客户端系统库；保留原 C3767651（TDK B32522 P=15）符号占位，属性按 MAP；PCB 阶段换 P=22.5 封装', p:0, c:1, r:1 },
  { d:'R_DC', id:'C149504', v:'100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）', mpn:'0805W8F1003T5E', p:0, c:2, r:1 },
  { d:'T1', id:'C9900292356', lcsc:'自绕（外购磁材）', v:'EE30/PC40 20:20 0.6mm（自绕）', mpn:'占位（自绕：EE30/15/7 PC40 + 卧式骨架 5+5/6+6，20:20 0.6mm）', ph:'自绕磁件：保留占位符号 EE19-600:600-3+3；Value/属性按 MAP/BOM v1.5（EE30/PC40 20:20 0.6mm 自绕）；严禁按占位料号采购', p:0, c:4, r:8 },

  // ===== PAGE 2: rectifier + precharge bypass + Boost + Buck + output =====
  { d:'D1', id:'C52191496', v:'SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）', mpn:'SS36', p:1, c:0, r:0 },
  { d:'D2', id:'C52191496', v:'SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）', mpn:'SS36', p:1, c:1, r:0 },
  { d:'D3', id:'C52191496', v:'SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）', mpn:'SS36', p:1, c:2, r:0 },
  { d:'D4', id:'C52191496', v:'SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）', mpn:'SS36', p:1, c:3, r:0 },
  { d:'NTC1', id:'C54560843', v:'MF72 15D-15（15Ω 功率型 NTC，径向）', mpn:'MF72 15D-15', p:1, c:4, r:0 },
  { d:'Q8', id:'C400894', lcsc:'C400894', old:'C2984007', v:'AOD4185', mpn:'AOD4185（AOS 原厂）', p:1, c:5, r:0 },
  { d:'RQ8GS', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:1, c:6, r:0 },
  { d:'Q9', id:'C727149', v:'2N7002（NMOS 60V/300mA，SOT-23，Q8 栅极电平转换）', mpn:'2N7002', p:1, c:7, r:0 },
  { d:'RQ9G', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:1, c:8, r:0 },
  { d:'RQ9PD', id:'C149504', v:'100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）', mpn:'0805W8F1003T5E', p:1, c:9, r:0 },
  { d:'D13', id:'C541639', v:'BZT52C12', mpn:'BZT52C12（AnBon 安邦）', p:1, c:10, r:0 },
  { d:'L1', id:'C17442802', lcsc:'自绕（外购磁材）', v:'220µH/Isat≥2A/DCR≤0.15Ω（自绕 T106-26 49T 0.8mm）', mpn:'占位（自绕：T106-26 49T/0.8mm）', ph:'自绕磁件：保留占位符号 CDRR157NP-221MC；Value/属性按 MAP/BOM v1.5（T106-26 49T 0.8mm）；严禁按占位料号采购', p:1, c:0, r:1 },
  { d:'C1', id:'C46550472', lcsc:'C46550472', old:'C48970703', v:'470µF/35V 固态聚合物', mpn:'MA35V470M10X13（JIERR 捷而瑞，固态）', p:1, c:2, r:1 },
  { d:'L2', id:'C186779', lcsc:'自绕（外购磁材）', v:'1mH/Isat≥2.5A/DCR≤0.30Ω（自绕 T157-26 98T 1.2mm）', mpn:'占位（自绕：T157-26 98T/1.2mm）', ph:'自绕磁件：保留占位符号 AIAP-03-102K；Value/属性按 MAP/BOM v1.5（T157-26 98T 1.2mm）；严禁按占位料号采购', p:1, c:0, r:2 },
  { d:'Q5', id:'C2566', v:'IRF540NPBF（100V/33A N-MOS）', mpn:'IRF540NPBF', p:1, c:1, r:2 },
  { d:'RG5', id:'C96347', v:'10Ω ±1% 0805（栅极串联电阻 ×6）', mpn:'RC0805FR-0710RL', p:1, c:2, r:2 },
  { d:'RGS5', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:1, c:3, r:2 },
  { d:'D5', id:'C142454', v:'SS310（100V/3A 肖特基，SMA）', mpn:'SS310', p:1, c:4, r:2 },
  { d:'C2', id:'C150382', lcsc:'C5178523', v:'220µF/100V 105℃ 高频低阻电解', mpn:'NXA100V220M16*20 LO（SAMYOUNG 三莹）', ph:'MAP C5178523 不在客户端系统库；采用系统库同规格 220µF/100V 16×25 P7.5（C150382）符号占位，属性按 MAP；PCB 阶段锁实封装', p:1, c:5, r:2 },
  { d:'C2B', id:'C55565695', v:'10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）', mpn:'10uF100V5x11KM', p:1, c:6, r:2 },
  { d:'R4', id:'C175352', v:'22kΩ/1W（2512 贴片，Vboost 泄放/预负载，ECO-001 E5）', mpn:'CRH2512F22K0E04Z', p:1, c:7, r:2 },
  { d:'U6', id:'C5804606', v:'TC4427AEOA713-JSM（双路低边驱动）', mpn:'TC4427AEOA713-JSM', p:1, c:9, r:2 },
  { d:'C3', id:'C150382', lcsc:'C5178523', v:'220µF/100V 105℃ 高频低阻电解', mpn:'NXA100V220M16*20 LO（SAMYOUNG 三莹）', ph:'MAP C5178523 不在客户端系统库；采用系统库同规格 220µF/100V 16×25 P7.5（C150382）符号占位，属性按 MAP；PCB 阶段锁实封装', p:1, c:0, r:3 },
  { d:'C3B', id:'C55565695', v:'10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）', mpn:'10uF100V5x11KM', p:1, c:1, r:3 },
  { d:'Rsh', id:'C5127854', lcsc:'C5127854', old:'C9900015239', v:'0.05Ω ±1% 1W 2512 合金采样电阻（温漂 ±15ppm/℃，≤50ppm）', mpn:'HoRR2512-1W-50mR-1%（Milliohm 毫欧）', p:1, c:2, r:3 },
  { d:'C3C', id:'C55565695', v:'10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）', mpn:'10uF100V5x11KM', p:1, c:3, r:3 },
  { d:'F2', id:'C49326266', lcsc:'C49326266', old:'C208481', v:'2920L200/60GR（60V/2.0A/4A trip，2920）', mpn:'2920L200/60GR（LUTE 陆特）', p:1, c:4, r:3 },
  { d:'C3D', id:'C28233', v:'100nF/100V X7R 0805（输出高频去耦）', mpn:'CL21B104KCFNNNE', p:1, c:5, r:3 },
  { d:'J2', id:'C430457', lcsc:'C430457', old:'C9900089420', v:'DB2EVC-5.08-2P-BK', mpn:'DB2EVC-5.08-2P-BK（DORABO 地博）', p:1, c:6, r:3 },
  { d:'R5', id:'C175347', v:'10kΩ/1W（2512 贴片，输出泄放/预负载）', mpn:'CRH2512F10K0E04Z', p:1, c:7, r:3 },
  { d:'D6', id:'C142454', v:'SS310（100V/3A 肖特基，SMA）', mpn:'SS310', p:1, c:0, r:4 },
  { d:'L3', id:'C723860', lcsc:'自绕（外购磁材）', v:'2.2mH/Isat≥1.5A/DCR≤0.35Ω（自绕 T157-26 145T 1.2mm）', mpn:'占位（自绕：T157-26 145T/1.2mm）', ph:'自绕磁件：保留占位符号 LGA0410-222KP52E；Value/属性按 MAP/BOM v1.5（T157-26 145T 1.2mm）；严禁按占位料号采购', p:1, c:1, r:4 },
  { d:'RG6', id:'C96347', v:'10Ω ±1% 0805（栅极串联电阻 ×6）', mpn:'RC0805FR-0710RL', p:1, c:2, r:4 },
  { d:'Q6', id:'C2566', v:'IRF540NPBF（100V/33A N-MOS）', mpn:'IRF540NPBF', p:1, c:3, r:4 },
  { d:'D9', id:'C7437620', v:'1N4148（快恢复开关二极管，DO-35）', mpn:'1N4148', p:1, c:5, r:4 },
  { d:'RSD3', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:1, c:6, r:4 },
  { d:'RIN3', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:1, c:8, r:4 },
  { d:'RBP1', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:1, c:9, r:4 },
  { d:'C_DEC_U6', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:1, c:10, r:4 },
  { d:'RGS6', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:1, c:3, r:5 },
  { d:'C6', id:'C141772', v:'1µF/50V X7R 0805（自举电容）', mpn:'CT41G-0805-2X1-50V-1uF-K(N)', p:1, c:4, r:5 },
  { d:'U5', id:'C2967', v:'IR2110PBF（Buck 高边驱动，ECO-001 E1）', mpn:'IR2110PBF', p:1, c:5, r:5 },
  { d:'C_DEC_U5', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:1, c:6, r:5 },

  // ===== PAGE 3: auxiliary supplies + digital isolation =====
  { d:'C_A1', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:0, r:0 },
  { d:'R9', id:'C175252', v:'22Ω ±1% 1W 2512（U9 输入串联电阻，ECO-005 E5-10 新增）', mpn:'CRH2512F22R0E04Z', p:2, c:1, r:2 },
  { d:'TVS6', id:'C48580927', lcsc:'C49242706', v:'1SMA4752A 33V/1W zener', mpn:'1SMA4752A（PDW 芯格诺）', ph:'MAP C49242706 不在客户端系统库；采用系统库同型号 1SMA4752A（C48580927，SMA，1=K/2=A）符号占位，属性按 MAP；封装 SMA 与 MAP 一致', p:2, c:2, r:2 },
  { d:'U9', id:'C347282', v:'78M12（TO-252，初级 12V 稳压）', mpn:'78M12', p:2, c:1, r:0 },
  { d:'C_A2', id:'C15850', v:'10µF/25V X7R 0805（局部储能/去耦）', mpn:'CL21A106KAYNNNE', p:2, c:2, r:0 },
  { d:'C_A3', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:3, r:0 },
  { d:'U10', id:'C2992579', v:'78M05（TO-252，5V 稳压 ×2）', mpn:'78M05', p:2, c:4, r:0 },
  { d:'C_A4', id:'C15850', v:'10µF/25V X7R 0805（局部储能/去耦）', mpn:'CL21A106KAYNNNE', p:2, c:5, r:0 },
  { d:'C8', id:'C89632', lcsc:'C89632', old:'C3040898', v:'10µF/50V X7R 1206', mpn:'CL31B106KBHNNNE（SAMSUNG 三星）', p:2, c:0, r:1 },
  { d:'PS1', id:'C970829', v:'B2412S-2WR3（金升阳 24V→12V 隔离辅助电源，2W）', mpn:'B2412S-2WR3', p:2, c:1, r:1 },
  { d:'C_A7', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:2, r:1 },
  { d:'L4', id:'C84608', lcsc:'C84608', old:'C9900015114', v:'10µH ±20% 屏蔽功率电感（5×5×4mm）', mpn:'SWPA5040S100MT（Sunlord 顺络）', p:2, c:4, r:1 },
  { d:'C7', id:'C15850', v:'10µF/25V X7R 0805（局部储能/去耦）', mpn:'CL21A106KAYNNNE', p:2, c:5, r:1 },
  { d:'C_A8', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:6, r:1 },
  { d:'C_A10', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:7, r:1 },
  { d:'U11', id:'C2992579', v:'78M05（TO-252，5V 稳压 ×2）', mpn:'78M05', p:2, c:8, r:1 },
  { d:'C_A11', id:'C15850', v:'10µF/25V X7R 0805（局部储能/去耦）', mpn:'CL21A106KAYNNNE', p:2, c:9, r:1 },
  { d:'C_A12', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:10, r:1 },
  { d:'C_A5', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:0, r:3 },
  { d:'U4', id:'C15219', v:'ADUM1200ARZ-RL7（双通道数字隔离器）', mpn:'ADUM1200ARZ-RL7', p:2, c:2, r:3 },
  { d:'C_A6', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:2, c:4, r:3 },

  // ===== PAGE 4: sensing + HW OCP + LEDs + MCU + connectors =====
  { d:'R1', id:'C149504', v:'100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）', mpn:'0805W8F1003T5E', p:3, c:0, r:0 },
  { d:'R6', id:'C27834', v:'5.1kΩ ±1% 0805（Vout 分压下臂）', mpn:'0805W8F5101T5E', p:3, c:1, r:0 },
  { d:'RS1', id:'C17408', v:'100Ω ±1% 0805（采样滤波电阻 ×4）', mpn:'0805W8F1000T5E', p:3, c:2, r:0 },
  { d:'C31', id:'C83170', v:'10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）', mpn:'CC0805KRX7R9BB103', p:3, c:3, r:0 },
  { d:'R2', id:'C149504', v:'100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）', mpn:'0805W8F1003T5E', p:3, c:4, r:0 },
  { d:'R7', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:3, c:5, r:0 },
  { d:'RS2', id:'C17408', v:'100Ω ±1% 0805（采样滤波电阻 ×4）', mpn:'0805W8F1000T5E', p:3, c:6, r:0 },
  { d:'C32', id:'C83170', v:'10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）', mpn:'CC0805KRX7R9BB103', p:3, c:7, r:0 },
  { d:'R3', id:'C149504', v:'100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）', mpn:'0805W8F1003T5E', p:3, c:8, r:0 },
  { d:'R8', id:'C17667', v:'4.3kΩ ±1% 0805（Vboost 分压下臂，ECO-005 E5-11）', mpn:'0805W8F4301T5E', p:3, c:9, r:0 },
  { d:'RS3', id:'C17408', v:'100Ω ±1% 0805（采样滤波电阻 ×4）', mpn:'0805W8F1000T5E', p:3, c:10, r:0 },
  { d:'C33', id:'C83170', v:'10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）', mpn:'CC0805KRX7R9BB103', p:3, c:0, r:1 },
  { d:'U7', id:'C2060768', v:'INA240A2DR（电流检测放大器，增益 50）', mpn:'INA240A2DR', p:3, c:2, r:1 },
  { d:'RS4', id:'C17408', v:'100Ω ±1% 0805（采样滤波电阻 ×4）', mpn:'0805W8F1000T5E', p:3, c:4, r:1 },
  { d:'C34', id:'C94121', v:'1nF/50V X7R 0805（Iout 采样滤波）', mpn:'CC0805KRX7R9BB102', p:3, c:5, r:1 },
  { d:'U8', id:'C67470', v:'LM393DR（双路开漏比较器）', mpn:'LM393DR', p:3, c:7, r:1 },
  { d:'RP1', id:'C48641779', v:'3296W-103（10kΩ 多圈可调电阻，直插）', mpn:'3296W-103', p:3, c:9, r:1 },
  { d:'C_OCP', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:3, c:10, r:1 },
  { d:'R_OCP', id:'C17414', v:'10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）', mpn:'0805W8F1002T5E', p:3, c:0, r:2 },
  { d:'C_BKIN', id:'C273672', v:'100pF/50V C0G 0805（BKIN 封波滤波，靠 U8-1）', mpn:'08055A101J4T2A（Kyocera AVX）', p:3, c:1, r:2 },
  { d:'RL10', id:'C17513', v:'1kΩ ±1% 0805（LED 限流 ×2）', mpn:'0805W8F1001T5E', p:3, c:2, r:2 },
  { d:'D10', id:'C2295', lcsc:'C2295', old:'C9900066565', v:'LED 红色 0805（电源指示灯）', mpn:'KT-0805R（KENTO）', p:3, c:3, r:2 },
  { d:'RL11', id:'C17513', v:'1kΩ ±1% 0805（LED 限流 ×2）', mpn:'0805W8F1001T5E', p:3, c:4, r:2 },
  { d:'D11', id:'C2297', lcsc:'C2297', old:'C9900017027', v:'LED 绿色 0805（运行指示灯）', mpn:'KT-0805G（KENTO）', p:3, c:5, r:2 },
  { d:'C_DEC_U7', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:3, c:6, r:2 },
  { d:'C_DEC_U8', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:3, c:7, r:2 },
  { d:'C_D1', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:3, c:8, r:2 },
  { d:'C_D2', id:'C49678', v:'100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）', mpn:'CC0805KRX7R9BB104', p:3, c:9, r:2 },
  { d:'C_D3', id:'C15850', v:'10µF/25V X7R 0805（局部储能/去耦）', mpn:'CL21A106KAYNNNE', p:3, c:10, r:2 },
  { d:'J3', id:'C2691448', v:'PZ254V-11-04P（1×4P 2.54mm 直插排针）', mpn:'PZ254V-11-04P', p:3, c:0, r:3 },
  { d:'J4', id:'C2691448', v:'PZ254V-11-04P（1×4P 2.54mm 直插排针）', mpn:'PZ254V-11-04P', p:3, c:1, r:3 },
  { d:'J5', id:'C2691448', v:'PZ254V-11-04P（1×4P 2.54mm 直插排针）', mpn:'PZ254V-11-04P', p:3, c:2, r:3 },
  { d:'K1', id:'C49023391', lcsc:'C49023391', old:'C9900014294', v:'TS-1187UWS-6x6x5-160（轻触开关 6×6×5mm 贴片 160gf 无声海绵，CAX 创都）', mpn:'TS-1187UWS-6x6x5-160', p:3, c:3, r:3 },
  { d:'K2', id:'C49023391', lcsc:'C49023391', old:'C9900014294', v:'TS-1187UWS-6x6x5-160（轻触开关 6×6×5mm 贴片 160gf 无声海绵，CAX 创都）', mpn:'TS-1187UWS-6x6x5-160', p:3, c:4, r:3 },
  { d:'U1', id:'C22396880', v:'STM32F103C8T6 最小系统板（Blue Pill，已有；EDA 按立创·地阔星 C22396880 40P 符号）', mpn:'LCKFB-DKX-STM32F103C8T6', p:3, c:1, r:5 },
];

// ---------------------------------------------------------------------------
// Nets per designator: keys are pin names (case-insensitive, trailing '#' ignored)
// or pin numbers. Pin-name lookup is tried first, then pin number.
// ---------------------------------------------------------------------------
const NETS = {
  // ---- page 1 ----
  J1:  { '1':'VIN', '2':'PGND' },
  F1:  { '1':'VIN', '2':'VIN_F' },
  TVS1:{ C:'VIN_F', A:'PGND' },                         // C178227 SMBJ28A symbol: 1=C/K(cathode)->VIN_F, 2=A(anode)->PGND
  Q7:  { D:'VIN_F', S:'VIN_PROT', G:'Q7_G' },
  D12: { C:'VIN_PROT', A:'Q7_G' },
  RQ7G:{ '1':'Q7_G', '2':'PGND' },
  C0:  { '1':'VIN_PROT', '2':'PGND' },
  C0B: { '1':'VIN_PROT', '2':'PGND' },
  Q1:  { D:'VIN_PROT', S:'SW_A', G:'G1' },
  Q2:  { D:'SW_A', S:'PGND', G:'G2' },
  Q3:  { D:'VIN_PROT', S:'SW_B', G:'G3' },
  Q4:  { D:'SW_B', S:'PGND', G:'G4' },
  TVS2:{ '1':'VIN_PROT', '2':'SW_A' },
  TVS3:{ '1':'SW_A', '2':'PGND' },
  TVS4:{ '1':'VIN_PROT', '2':'SW_B' },
  TVS5:{ '1':'SW_B', '2':'PGND' },
  RG1: { '1':'HO_A', '2':'G1' },
  RG2: { '1':'LO_A', '2':'G2' },
  RG3: { '1':'HO_B', '2':'G3' },
  RG4: { '1':'LO_B', '2':'G4' },
  RGS1:{ '1':'G1', '2':'SW_A' },
  RGS2:{ '1':'G2', '2':'PGND' },
  RGS3:{ '1':'G3', '2':'SW_B' },
  RGS4:{ '1':'G4', '2':'PGND' },
  U2:  { VCC:'12V_PRI', IN:'PWM_A', 'SD':'SD_A', COM:'PGND', LO:'LO_A', VS:'SW_A', HO:'HO_A', VB:'BST_A' },
  U3:  { VCC:'12V_PRI', IN:'PWM_B', 'SD':'SD_B', COM:'PGND', LO:'LO_B', VS:'SW_B', HO:'HO_B', VB:'BST_B' },
  D7:  { A:'12V_PRI', C:'BST_A' },
  C4:  { '1':'BST_A', '2':'SW_A' },
  RSD1:{ '1':'12V_PRI', '2':'SD_A' },
  RIN1:{ '1':'PWM_A', '2':'PGND' },
  D8:  { A:'12V_PRI', C:'BST_B' },
  C5:  { '1':'BST_B', '2':'SW_B' },
  RSD2:{ '1':'12V_PRI', '2':'SD_B' },
  RIN2:{ '1':'PWM_B', '2':'PGND' },
  C_DC1:{ '1':'SW_A', '2':'T1_P' },
  C_DC2:{ '1':'SW_A', '2':'T1_P' },
  R_DC: { '1':'T1_P', '2':'SW_A' },
  T1:  { '1':'T1_P', '3':'SW_B', '4':'SEC_A', '6':'SEC_B' },

  // ---- page 2 ----
  D1:  { A:'SEC_A', K:'RECT_P' },
  D2:  { A:'SEC_B', K:'RECT_P' },
  D3:  { A:'GND', K:'SEC_A' },
  D4:  { A:'GND', K:'SEC_B' },
  NTC1:{ '1':'RECT_P', '2':'V_NTC' },
  Q8:  { S:'RECT_P', D:'V_NTC', G:'Q8_G' },
  RQ8GS:{ '1':'Q8_G', '2':'RECT_P' },
  D13: { C:'RECT_P', A:'Q8_G' },
  Q9:  { D:'Q8_G', S:'GND', G:'Q9_G' },
  RQ9G:{ '1':'PB14', '2':'Q9_G' },
  RQ9PD:{ '1':'Q9_G', '2':'GND' },
  L1:  { '1':'V_NTC', '2':'VBUS' },
  C1:  { '1':'VBUS', '2':'GND' },
  L2:  { '1':'VBUS', '2':'SW_BOOST' },
  Q5:  { D:'SW_BOOST', S:'GND', G:'G5' },
  RG5: { '1':'DRV_BOOST', '2':'G5' },
  RGS5:{ '1':'G5', '2':'GND' },
  D5:  { A:'SW_BOOST', K:'VBOOST' },
  C2:  { '1':'VBOOST', '2':'GND' },
  C2B: { '1':'VBOOST', '2':'GND' },
  R4:  { '1':'VBOOST', '2':'GND' },
  U6:  { VDD:'12V_SEC', GND:'GND', INA:'PWM_BOOST', INB:'GND', OUTA:'DRV_BOOST' },
  RBP1:{ '1':'PWM_BOOST', '2':'GND' },
  C3:  { '1':'VOUT_PRE', '2':'GND' },
  C3B: { '1':'VOUT_PRE', '2':'GND' },
  Rsh: { '1':'VOUT_F', '2':'VOUT' },
  C3C: { '1':'VOUT_PRE', '2':'GND' },
  F2:  { '1':'VOUT_PRE', '2':'VOUT_F' },
  C3D: { '1':'VOUT_PRE', '2':'GND' },
  J2:  { '1':'VOUT', '2':'GND' },
  R5:  { '1':'VOUT', '2':'GND' },
  D6:  { A:'GND', K:'SW_BUCK' },
  L3:  { '1':'SW_BUCK', '2':'VOUT_PRE' },
  RG6: { '1':'DRV_BUCK', '2':'G6' },
  Q6:  { D:'VBOOST', S:'SW_BUCK', G:'G6' },
  D9:  { A:'12V_SEC', C:'BST_BUCK' },
  RSD3:{ '1':'GND', '2':'SD_BUCK' },
  RIN3:{ '1':'PWM_BUCK', '2':'GND' },
  C_DEC_U6:{ '1':'12V_SEC', '2':'GND' },
  RGS6:{ '1':'G6', '2':'SW_BUCK' },
  C6:  { '1':'BST_BUCK', '2':'SW_BUCK' },
  U5:  { VCC:'12V_SEC', VDD:'3V3', VSS:'GND', COM:'GND', HIN:'PWM_BUCK', LIN:'GND', SD:'SD_BUCK', HO:'DRV_BUCK', VS:'SW_BUCK', VB:'BST_BUCK' },
  C_DEC_U5:{ '1':'12V_SEC', '2':'GND' },

  // ---- page 3 ----
  C_A1:{ '1':'VIN_U9', '2':'PGND' },
  R9:  { '1':'VIN_PROT', '2':'VIN_U9' },
  TVS6:{ '1':'VIN_U9', '2':'PGND' },
  U9:  { IN:'VIN_U9', GND:'PGND', OUT:'12V_PRI' },
  C_A2:{ '1':'12V_PRI', '2':'PGND' },
  C_A3:{ '1':'12V_PRI', '2':'PGND' },
  U10: { IN:'12V_PRI', GND:'PGND', OUT:'5V_PRI' },
  C_A4:{ '1':'5V_PRI', '2':'PGND' },
  C8:  { '1':'VIN_PROT', '2':'PGND' },
  PS1: { VIN:'VIN_PROT', GND:'PGND', '0V':'GND', '+VO':'12V_RAW' },
  C_A7:{ '1':'VIN_PROT', '2':'PGND' },
  L4:  { '1':'12V_RAW', '2':'12V_SEC' },
  C7:  { '1':'12V_SEC', '2':'GND' },
  C_A8:{ '1':'12V_SEC', '2':'GND' },
  C_A10:{ '1':'12V_SEC', '2':'GND' },
  U11: { IN:'12V_SEC', GND:'GND', OUT:'5V_SEC' },
  C_A11:{ '1':'5V_SEC', '2':'GND' },
  C_A12:{ '1':'5V_SEC', '2':'GND' },
  C_A5:{ '1':'3V3', '2':'GND' },
  U4:  { VDD1:'3V3', VIA:'PWM_A_MCU', VIB:'PWM_B_MCU', GND1:'GND', VDD2:'5V_PRI', GND2:'PGND', VOA:'PWM_A', VOB:'PWM_B' },
  C_A6:{ '1':'5V_PRI', '2':'PGND' },

  // ---- page 4 ----
  R1:  { '1':'VOUT', '2':'VOUT_DIV' },
  R6:  { '1':'VOUT_DIV', '2':'GND' },
  RS1: { '1':'VOUT_DIV', '2':'VOUT_ADC' },
  C31: { '1':'VOUT_ADC', '2':'GND' },
  R2:  { '1':'VBUS', '2':'VBUS_DIV' },
  R7:  { '1':'VBUS_DIV', '2':'GND' },
  RS2: { '1':'VBUS_DIV', '2':'VBUS_ADC' },
  C32: { '1':'VBUS_ADC', '2':'GND' },
  R3:  { '1':'VBOOST', '2':'VBOOST_DIV' },
  R8:  { '1':'VBOOST_DIV', '2':'GND' },
  RS3: { '1':'VBOOST_DIV', '2':'VBOOST_ADC' },
  C33: { '1':'VBOOST_ADC', '2':'GND' },
  U7:  { 'IN+':'VOUT_F', 'IN-':'VOUT', GND:'GND', VS:'5V_SEC', REF1:'GND', REF2:'GND', OUT:'I_SENSE' },
  RS4: { '1':'I_SENSE', '2':'IOUT_ADC' },
  C34: { '1':'IOUT_ADC', '2':'GND' },
  U8:  { VCC:'5V_SEC', GND:'GND', '1IN+':'IOUT_ADC', '1IN-':'OCP_TH', '1OUT':'BKIN', '2IN+':'GND', '2IN-':'GND' },
  RP1: { '1':'3V3', '2':'OCP_TH', '3':'GND' },
  C_OCP:{ '1':'OCP_TH', '2':'GND' },
  R_OCP:{ '1':'3V3', '2':'BKIN' },
  C_BKIN:{ '1':'BKIN', '2':'GND' },
  RL10:{ '1':'3V3', '2':'LED10_A' },
  D10: { A:'LED10_A', K:'GND' },
  RL11:{ '1':'PC13', '2':'LED11_A' },
  D11: { A:'LED11_A', K:'GND' },
  C_DEC_U7:{ '1':'5V_SEC', '2':'GND' },
  C_DEC_U8:{ '1':'5V_SEC', '2':'GND' },
  C_D1:{ '1':'5V_SEC', '2':'GND' },
  C_D2:{ '1':'3V3', '2':'GND' },
  C_D3:{ '1':'3V3', '2':'GND' },
  J3:  { '3':'GND', '4':'3V3' },
  J4:  { '1':'USART2_TX', '2':'USART2_RX', '3':'GND', '4':'5V_SEC' },
  J5:  { '1':'3V3', '2':'GND', '3':'OLED_SCL', '4':'OLED_SDA' },
  K1:  { '1':'KEY_SET', '2':'GND' },
  K2:  { '1':'NRST', '2':'GND' },
  U1:  { PB12:'BKIN', PB13:'BKIN', PB14:'PB14', PA8:'PWM_A_MCU', PA9:'PWM_B_MCU', PA10:'PWM_BUCK', PA11:'PWM_BOOST',
         PB6:'OLED_SCL', PB7:'OLED_SDA', '+5V':'5V_SEC', 'GND':'GND', '+3.3V':'3V3', PC13:'PC13',
         PA0:'VOUT_ADC', PA1:'IOUT_ADC', PA2:'USART2_TX', PA3:'USART2_RX', PA4:'VBUS_ADC', PA5:'VBOOST_ADC', PB0:'KEY_SET', RESET:'NRST' }
};

// ---------------------------------------------------------------------------
// Resolve devices (cached by LCSC id)
// ---------------------------------------------------------------------------
const devCache = {};
async function resolve(id) {
  if (devCache[id]) return devCache[id];
  let d = await eda.lib_Device.getByLcscIds(id);
  if (Array.isArray(d)) d = d[0];
  if (!d) throw new Error('device not found for LCSC ' + id);
  const mpn = (d.otherProperty && (d.otherProperty['Manufacturer Part'] || d.otherProperty['LCSC Part Name'])) || d.name;
  devCache[id] = { uuid: d.uuid, libraryUuid: d.libraryUuid, name: d.name, mpn, footprint: d.footprintName || (d.footprint && d.footprint.name) || '', other: d.otherProperty || {} };
  return devCache[id];
}

// ---------------------------------------------------------------------------
// Place + grid-align + wire + label (two phases)
// Phase 1: place at nominal lattice (x=100+140c, y=100+100r, all multiples of 10),
//          read real pin geometry, then shift the component by 0/5 units via
//          sch_SourcePrimitiveComponent.update so every pin lands on the 10-unit
//          grid. System-library symbols have pin offsets on a 10- or 5-unit
//          lattice; symbols with mixed pin residues (e.g. Q9 2N7002 G pin at -25)
//          cannot be fully aligned and are recorded in report.grid.partialParts.
// Phase 2: draw 20-unit stubs + net labels from the final aligned geometry.
// ---------------------------------------------------------------------------
const GRID = 10;
const mod10 = v => ((Math.round(v) % GRID) + GRID) % GRID;
const norm = s => String(s == null ? '' : s).toUpperCase().replace(/#+$/, '');
const endpointMap = {};
const placedInfo = [];
let pageNamesFinal = pageNames;
const gridReport = { grid: GRID, alignedParts: 0, shiftedParts: 0, partialParts: [], nominal: 'x=100+140c, y=100+100r' };
const staged = [];

// ----- Phase 1: place, measure, align -----
for (const part of PARTS) {
  const pageName = pageNamesFinal[part.p];
  const identity = { projectId: proj.uuid, schematicName: sch.name, pageName };
  const nominalX = 100 + 140 * part.c, nominalY = 100 + 100 * part.r;
  let x = nominalX, y = nominalY;
  let dev;
  try { dev = await resolve(part.id); } catch (e) { report.errors.push({ step: 'resolve', des: part.d, id: part.id, err: String(e && e.message || e) }); continue; }
  const res = await eda.sch_SourcePrimitiveComponent.add({
    ...identity, libraryUuid: dev.libraryUuid, name: dev.name, x, y, designator: part.d,
    rotation: 0, mirror: false,
    properties: { Value: part.v, 'Manufacturer Part': part.mpn || dev.mpn, 'Supplier Part': part.lcsc || part.id, 'LCSC': part.lcsc || part.id }
  });
  if (!res || !res.ok) { report.errors.push({ step: 'place', des: part.d, err: res && res.error }); continue; }
  const pid = res.value.primitiveId;
  let geoRes = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pid });
  if (!geoRes || !geoRes.ok) { report.errors.push({ step: 'geometry', des: part.d, err: geoRes && geoRes.error }); continue; }
  let pins = geoRes.value || [];
  const dxs = new Set(pins.map(g => mod10(g.x - x)));
  const dys = new Set(pins.map(g => mod10(g.y - y)));
  let partial = false, dx = 0, dy = 0;
  if (dxs.size === 1 && dys.size === 1) {
    const ox = [...dxs][0], oy = [...dys][0];
    dx = mod10(-(x + ox));
    dy = mod10(-(y + oy));
  } else {
    partial = true; // mixed pin residues inside the library symbol: align the majority (shift 0)
  }
  if (dx || dy) {
    const up = await eda.sch_SourcePrimitiveComponent.update({ ...identity, primitiveId: pid, x: x + dx, y: y + dy });
    if (!up || !up.ok) {
      report.errors.push({ step: 'gridShift', des: part.d, dx, dy, err: up && up.error });
    } else {
      x += dx; y += dy;
      gridReport.shiftedParts++;
      geoRes = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pid });
      if (!geoRes || !geoRes.ok) { report.errors.push({ step: 'geometry2', des: part.d, err: geoRes && geoRes.error }); continue; }
      pins = geoRes.value || [];
    }
  }
  const offgridPins = pins.filter(g => mod10(g.x) !== 0 || mod10(g.y) !== 0).map(g => g.pinNumber + ':' + g.pinName);
  if (partial || offgridPins.length) {
    gridReport.partialParts.push({ des: part.d, page: pageName, x, y, pins: pins.length, offgridPins });
  } else {
    gridReport.alignedParts++;
  }
  staged.push({ part, pageName, identity, x, y, nominalX, nominalY, pid, pins, dev });
}

// ----- Phase 2: stubs + net labels from final geometry -----
for (const st of staged) {
  const { part, pageName, identity, x, y, pid, pins, dev } = st;
  const np = NETS[part.d] || {};
  const normNets = {};
  for (const k of Object.keys(np)) normNets[norm(k)] = np[k];
  const pinLog = [];
  for (const g of pins) {
    const pn = norm(g.pinName), num = String(g.pinNumber);
    const net = normNets[pn] || normNets['#' + num] || normNets[num];
    if (!net) { report.ncPins.push(part.d + '.' + g.pinNumber + '(' + g.pinName + ')'); pinLog.push(g.pinNumber + ':' + g.pinName + '=NC'); continue; }
    const L = 20;
    let dx = 0, dy = 0;
    if (g.side === 'left') dx = -L; else if (g.side === 'right') dx = L;
    else if (g.side === 'top') dy = L; else if (g.side === 'bottom') dy = -L;
    else { report.errors.push({ step: 'side', des: part.d, pin: g.pinNumber, side: g.side }); continue; }
    const x2 = g.x + dx, y2 = g.y + dy;
    const w = await eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[g.x, g.y], [x2, y2]] });
    if (!w || !w.ok) { report.errors.push({ step: 'wire', des: part.d, pin: g.pinNumber, err: w && w.error }); continue; }
    report.wireCount++;
    const lb = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...identity, net, x: x2, y: y2, rotation: 0, mirror: false });
    if (!lb || !lb.ok) { report.errors.push({ step: 'label', des: part.d, pin: g.pinNumber, net, err: lb && lb.error }); continue; }
    report.labelCount++;
    pinLog.push(g.pinNumber + ':' + g.pinName + '=' + net);
    const key = pageName + '@' + Math.round(x2) + ',' + Math.round(y2);
    if (endpointMap[key] && endpointMap[key].net !== net) {
      report.collisions.push({ at: key, netA: endpointMap[key].net, refA: endpointMap[key].des + '.' + endpointMap[key].pin, netB: net, refB: part.d + '.' + g.pinNumber });
    } else if (!endpointMap[key]) {
      endpointMap[key] = { net, des: part.d, pin: g.pinNumber };
    }
  }
  const supplier = part.lcsc || part.id;
  const info = { des: part.d, lcsc: supplier, lib_lcsc: part.id, name: dev.name, mpn: part.mpn || dev.mpn, value: part.v, page: pageName,
                 x, y, nominalX: st.nominalX, nominalY: st.nominalY, pid, pins: pinLog };
  placedInfo.push(info);
  report.placed.push({ des: part.d, lcsc: supplier, lib_lcsc: part.id, name: dev.name, mpn: part.mpn || dev.mpn, value: part.v, page: pageName,
                       x, y, nominalX: st.nominalX, nominalY: st.nominalY, pid });
}
report.grid = gridReport;

// ECO-006 E6-04: LCSC sync summary (source = hardware/bom/LCSC_MAP_v1.5.json)
const lcscSync = { source: 'hardware/bom/LCSC_MAP_v1.5.json', map_version: 'v1.5', total: PARTS.length, matched: 0, replaced_from_lib: 0, placeholder: [], diff: [] };
for (const p of PARTS) {
  const supplier = p.lcsc || p.id;
  if (p.ph) lcscSync.placeholder.push({ des: p.d, reason: p.ph, lib_lcsc: p.id, map_lcsc: supplier });
  else if (p.old) lcscSync.replaced_from_lib++;
  else lcscSync.matched++;
  const st = staged.find(x => x.part.d === p.d);
  if (!p.v || !p.mpn || !supplier) lcscSync.diff.push({ des: p.d, reason: 'missing value/mpn/lcsc' });
  else if (!st) lcscSync.diff.push({ des: p.d, reason: 'not placed' });
}
report.lcsc_sync = lcscSync;

report.parts = placedInfo;
report.devices = devCache;
report.pageCount = pageNamesFinal.length;
report.partCount = report.placed.length;
report.schematicName = sch.name;

// barriers
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: proj.uuid, timeoutMs: 30000 }).catch(e => ({ ok: false, error: String(e) }));
let consistent = null;
try { consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }); } catch (e) { consistent = String(e); }
report.persisted = !!(persisted && persisted.ok);
report.consistent = consistent;
report.errorCount = report.errors.length;
report.collisionCount = report.collisions.length;
return report;
