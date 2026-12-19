// ============================================================================
// AI_EDA Main Power — 24V isolated wide-output CNC supply
// v1.8 / ECO-010 (on top of v1.7/ECO-009 SCHEMA-V17 10-page layout):
//   ONLY 2 electrical changes relative to v1.7:
//   1) NEW D14 = SS36 (C52191496, SMA, same lib as D1-D4): A=5V_SEC, K=5V_MCU
//      (5V reverse-feed blocking between USB 5V and board 5V_SEC), placed on
//      09_MCU_HMI near U1-18.
//   2) U1-18 (+5V) and C_D1-1 move from 5V_SEC to new net 5V_MCU
//      (5V_MCU = {D14-K, U1-18, C_D1-1}); 5V_SEC keeps U7/U8/U11 loads.
// Counts: 140 parts / 75 nets / 363 pin connections / 28 NC pins. All other
// nets/parts untouched from v1.7; annotations updated for D14 / 5V_MCU /
// U1 H1/H2 (1x20P 2.54mm, 8.5mm) headers and v1.8 footer. v1.7 drawing:
// 10 pages (00 cover + 01..09 content), module frames + Chinese annotations,
// power/ground net symbols (POWER / GROUND / PROTECT_GROUND).
// Generated through the *real* JLCEDA Pro 4.1.128 CLI Source APIs:
//   - 1 schematic "Schematic_main_power", 10 pages
//   - all parts resolved from the client system library via LCSC ids
//   - per-pin stub (default 20 units, overridable per pin) + net label / net flag
//   - component Value/Name long text hidden via updateAttribute(valueVisible:false)
//     (display only; Value / MPN / LCSC properties are untouched)
// Returned object is the generation report (saved by the caller to gen_report.json).
// ============================================================================
const PAGE_NAMES = ["00_Block_Diagram", "01_Input_Protection", "02_FullBridge_Power", "03_GateDriver_IR2104", "04_Transformer_Rectifier_LC", "05_Boost_Stage", "06_Buck_Stage", "07_Sense_Protection", "08_Aux_Power_Isolation", "09_MCU_HMI"];
const report = { stages: [], warnings: [], errors: [], pages: [], placed: [], ncPins: [], collisions: [], labelCount: 0, flagCount: 0, wireCount: 0, textCount: 0, rectCount: 0, attrHidden: 0 };
const FLAG_TYPE = { GND: 'Ground', PGND: 'ProtectGround', '3V3': 'Power', '5V_SEC': 'Power', '5V_PRI': 'Power', '12V_SEC': 'Power', '12V_PRI': 'Power', '12V_RAW': 'Power' };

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

// add the remaining pages (10 total)
for (let i = 1; i < PAGE_NAMES.length; i++) {
  const pu = await eda.dmt_Schematic.createSchematicPage(schUuid);
  if (!pu) report.errors.push('createSchematicPage failed #' + i);
  await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
}
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('pg' + Math.random(), 700, r));
sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
for (let i = 0; i < sch.page.length && i < PAGE_NAMES.length; i++) {
  try {
    const ok = await eda.dmt_Schematic.modifySchematicPageName(sch.page[i].uuid, PAGE_NAMES[i]);
    if (!ok) report.warnings.push('pageRename returned false #' + i);
  } catch (e) { report.warnings.push('pageRename #' + i + ':' + (e && e.message || e)); }
}
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('pg2' + Math.random(), 700, r));
sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
if (sch.page.length !== PAGE_NAMES.length) report.errors.push('expected ' + PAGE_NAMES.length + ' pages, got ' + sch.page.length);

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
// Parts: d=designator, id=library LCSC (symbol), lcsc=MAP supplier LCSC, v=Value, mpn=MPN, ph=placeholder reason, old=previous LCSC,
//        p=page(0..9), x,y=final anchor (already on the pin lattice; Phase 1 re-checks),
//        stub={pin:len} per-pin stub override, forceLabel=[pins kept as net labels though their net is a flag net],
//        flagRot={pin:rot} net-flag rotation (default 0).
// PARTS values (id/lcsc/old/v/mpn/ph) are unchanged from v1.6; page/coords replaced by the SCHEMA-V17 layout.
// ---------------------------------------------------------------------------
const PARTS = [
  { d:"J1", id:"C430457", old:"C9900089420", v:"DB2EVC-5.08-2P-BK（5.08mm 2P 板端针座，闭口，黑色，15A/630V）", mpn:"DB2EVC-5.08-2P-BK（DORABO 地博）", p:1, x:160, y:955 },
  { d:"F1", id:"C3165649", lcsc:"C142702", v:"0218002.MXP（2A/250V 慢断/延时型玻璃管保险丝，5×20mm，Littelfuse 218 系列）", mpn:"0218002.MXP", ph:"MAP C142702 不在客户端系统库；保留原 C3165649（0251002.MXL 轴向）符号占位，属性按 MAP；PCB 阶段换 5×20 玻璃管+座(C206887)", p:1, x:450, y:950 },
  { d:"TVS1", id:"C178227", old:"C356769", v:"SMBJ28A（单向 TVS，28V 截止，SMB/DO-214AA，600W）", mpn:"SMBJ28A（Littelfuse）", p:1, x:740, y:950 },
  { d:"Q7", id:"C400894", old:"C2984007", v:"AOD4185（P-MOS −40V/40A/15mΩ，TO-252，AOS 原厂）", mpn:"AOD4185", p:1, x:1020, y:950, bend:["3"] },
  { d:"D12", id:"C541639", v:"BZT52C12（12V 稳压二极管，SOD-123，350mW 页面值/规格书 500mW）", mpn:"BZT52C12", p:1, x:420, y:790 },
  { d:"RQ7G", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:1, x:760, y:790 },
  { d:"C0", id:"C3291472", old:"C2992607", v:"220µF/50V 固态聚合物", mpn:"SVZ1HM221GCRE00RAXXX（AISHI 艾华，固态）", p:1, x:250, y:430 },
  { d:"C0B", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:1, x:640, y:430 },
  { d:"Q1", id:"C2566", v:"IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）", mpn:"IRF540NPBF", p:2, x:430, y:960, bend:["3"] },
  { d:"Q2", id:"C2566", v:"IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）", mpn:"IRF540NPBF", p:2, x:430, y:780 },
  { d:"Q3", id:"C2566", v:"IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）", mpn:"IRF540NPBF", p:2, x:1170, y:960, bend:["3"] },
  { d:"Q4", id:"C2566", v:"IRF540NPBF（100V/33A N-MOS，逆变全桥 ×4）", mpn:"IRF540NPBF", p:2, x:1170, y:780 },
  { d:"RG1", id:"C96347", v:"10Ω ±1% 0805（栅极串联电阻 ×6）", mpn:"RC0805FR-0710RL", p:3, x:290, y:660 },
  { d:"RG2", id:"C96347", v:"10Ω ±1% 0805（栅极串联电阻 ×6）", mpn:"RC0805FR-0710RL", p:3, x:600, y:660 },
  { d:"RG3", id:"C96347", v:"10Ω ±1% 0805（栅极串联电阻 ×6）", mpn:"RC0805FR-0710RL", p:3, x:1080, y:660 },
  { d:"RG4", id:"C96347", v:"10Ω ±1% 0805（栅极串联电阻 ×6）", mpn:"RC0805FR-0710RL", p:3, x:1390, y:660 },
  { d:"RGS1", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:2, x:160, y:960 },
  { d:"RGS2", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:2, x:160, y:780 },
  { d:"RGS3", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:2, x:900, y:960 },
  { d:"RGS4", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:2, x:900, y:780 },
  { d:"TVS2", id:"C143131", v:"SMAJ33A（单向 TVS，33V 截止，SMA ×4：TVS2–TVS5 逆变钳位，ECO-006 起不含 TVS6）", mpn:"SMAJ33A", p:2, x:700, y:960 },
  { d:"TVS3", id:"C143131", v:"SMAJ33A（单向 TVS，33V 截止，SMA ×4：TVS2–TVS5 逆变钳位，ECO-006 起不含 TVS6）", mpn:"SMAJ33A", p:2, x:700, y:780 },
  { d:"TVS4", id:"C143131", v:"SMAJ33A（单向 TVS，33V 截止，SMA ×4：TVS2–TVS5 逆变钳位，ECO-006 起不含 TVS6）", mpn:"SMAJ33A", p:2, x:1440, y:960 },
  { d:"TVS5", id:"C143131", v:"SMAJ33A（单向 TVS，33V 截止，SMA ×4：TVS2–TVS5 逆变钳位，ECO-006 起不含 TVS6）", mpn:"SMAJ33A", p:2, x:1440, y:780 },
  { d:"U2", id:"C2960", v:"IR2104STRPBF（半桥驱动，600V 浮动）", mpn:"IR2104STRPBF", p:3, x:450, y:870 },
  { d:"U3", id:"C2960", v:"IR2104STRPBF（半桥驱动，600V 浮动）", mpn:"IR2104STRPBF", p:3, x:1240, y:870 },
  { d:"D7", id:"C7437620", v:"1N4148（快恢复开关二极管，DO-35）", mpn:"1N4148", p:3, x:520, y:990 },
  { d:"C4", id:"C141772", v:"1µF/50V X7R 0805（自举电容）", mpn:"CT41G-0805-2X1-50V-1uF-K(N)", p:3, x:720, y:870, bend:["1"] },
  { d:"RIN1", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:3, x:170, y:860 },
  { d:"RSD1", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:3, x:170, y:990 },
  { d:"D8", id:"C7437620", v:"1N4148（快恢复开关二极管，DO-35）", mpn:"1N4148", p:3, x:1310, y:990 },
  { d:"C5", id:"C141772", v:"1µF/50V X7R 0805（自举电容）", mpn:"CT41G-0805-2X1-50V-1uF-K(N)", p:3, x:1520, y:870, bend:["1"] },
  { d:"RIN2", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:3, x:960, y:860 },
  { d:"RSD2", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:3, x:960, y:990 },
  { d:"C_DC1", id:"C3767651", lcsc:"C3775356", v:"4.7µF/63V film（±5%，P=22.5mm）", mpn:"R60DN44705030J（KEMET 基美）", ph:"MAP C3775356 不在客户端系统库；保留原 C3767651（TDK B32522 P=15）符号占位，属性按 MAP；PCB 阶段换 P=22.5 封装", p:2, x:200, y:430 },
  { d:"C_DC2", id:"C3767651", lcsc:"C3775356", v:"4.7µF/63V film（±5%，P=22.5mm）", mpn:"R60DN44705030J（KEMET 基美）", ph:"MAP C3775356 不在客户端系统库；保留原 C3767651（TDK B32522 P=15）符号占位，属性按 MAP；PCB 阶段换 P=22.5 封装", p:2, x:540, y:430 },
  { d:"R_DC", id:"C149504", v:"100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）", mpn:"0805W8F1003T5E", p:2, x:880, y:430 },
  { d:"T1", id:"C9900292356", lcsc:"自绕（外购磁材）", v:"EE30/PC40 20:20 0.6mm（自绕）", mpn:"占位（自绕：EE30/15/7 PC40 + 卧式骨架 5+5/6+6，20:20 0.6mm）", ph:"自绕磁件：保留占位符号 EE19-600:600-3+3；Value/属性按 MAP/BOM v1.6（EE30/PC40 20:20 0.6mm 自绕）；严禁按占位料号采购", p:4, x:280, y:870 },
  { d:"D1", id:"C52191496", v:"SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）", mpn:"SS36", p:4, x:590, y:980 },
  { d:"D2", id:"C52191496", v:"SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）", mpn:"SS36", p:4, x:800, y:980 },
  { d:"D3", id:"C52191496", v:"SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）", mpn:"SS36", p:4, x:590, y:820 },
  { d:"D4", id:"C52191496", v:"SS36（60V/3A 肖特基，SMA，副边全桥整流 ×4）", mpn:"SS36", p:4, x:800, y:820 },
  { d:"NTC1", id:"C54560843", v:"MF72 15D-15（15Ω 功率型 NTC，径向）", mpn:"MF72 15D-15", p:4, x:1040, y:1000 },
  { d:"Q8", id:"C400894", old:"C2984007", v:"AOD4185（P-MOS −40V/40A/15mΩ，TO-252，AOS 原厂）", mpn:"AOD4185", p:4, x:1100, y:840, bend:["3"] },
  { d:"RQ8GS", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:4, x:1290, y:1000 },
  { d:"Q9", id:"C727149", v:"2N7002（NMOS 60V/300mA，SOT-23，Q8 栅极电平转换）", mpn:"2N7002", p:4, x:1380, y:840 },
  { d:"RQ9G", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:4, x:1250, y:700 },
  { d:"RQ9PD", id:"C149504", v:"100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）", mpn:"0805W8F1003T5E", p:4, x:1500, y:700 },
  { d:"D13", id:"C541639", v:"BZT52C12（12V 稳压二极管，SOD-123，350mW 页面值/规格书 500mW）", mpn:"BZT52C12", p:4, x:1520, y:1000 },
  { d:"L1", id:"C17442802", lcsc:"自绕（外购磁材）", v:"220µH/Isat≥2A/DCR≤0.15Ω（自绕 T106-26 49T 0.8mm）", mpn:"占位（自绕：T106-26 49T/0.8mm）", ph:"自绕磁件：保留占位符号 CDRR157NP-221MC；Value/属性按 MAP/BOM v1.6（T106-26 49T 0.8mm）；严禁按占位料号采购", p:4, x:170, y:420 },
  { d:"C1", id:"C46550472", old:"C48970703", v:"470µF/35V 固态聚合物", mpn:"MA35V470M10X13（JIERR 捷而瑞，固态）", p:4, x:430, y:420 },
  { d:"L2", id:"C186779", lcsc:"自绕（外购磁材）", v:"1mH/Isat≥2.5A/DCR≤0.30Ω（自绕 T157-26 98T 1.2mm）", mpn:"占位（自绕：T157-26 98T/1.2mm）", ph:"自绕磁件：保留占位符号 AIAP-03-102K；Value/属性按 MAP/BOM v1.6（T157-26 98T 1.2mm）；严禁按占位料号采购", p:5, x:980, y:950 },
  { d:"Q5", id:"C2566", v:"IRF540NPBF（100V/33A N-MOS）", mpn:"IRF540NPBF", p:5, x:980, y:760 },
  { d:"RG5", id:"C96347", v:"10Ω ±1% 0805（栅极串联电阻 ×6）", mpn:"RC0805FR-0710RL", p:5, x:640, y:980 },
  { d:"RGS5", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:5, x:640, y:830 },
  { d:"D5", id:"C142454", v:"SS310（100V/3A 肖特基，SMA）", mpn:"SS310", p:5, x:1260, y:900 },
  { d:"C2", id:"C150382", lcsc:"C5178523", v:"220µF/100V 105℃ 高频低阻电解", mpn:"NXA100V220M16*20 LO（SAMYOUNG 三莹）", ph:"MAP C5178523 不在客户端系统库；采用系统库同规格 220µF/100V 16×25 P7.5（C150382）符号占位，属性按 MAP；PCB 阶段锁实封装", p:5, x:1255, y:760 },
  { d:"C2B", id:"C55565695", v:"10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）", mpn:"10uF100V5x11KM", p:5, x:1480, y:760 },
  { d:"R4", id:"C175352", v:"22kΩ/1W（2512 贴片，Vboost 泄放/预负载，ECO-001 E5）", mpn:"CRH2512F22K0E04Z", p:5, x:1480, y:900 },
  { d:"U6", id:"C5804606", v:"TC4427AEOA713-JSM（双路低边驱动）", mpn:"TC4427AEOA713-JSM", p:5, x:395, y:875 },
  { d:"C3", id:"C150382", lcsc:"C5178523", v:"220µF/100V 105℃ 高频低阻电解", mpn:"NXA100V220M16*20 LO（SAMYOUNG 三莹）", ph:"MAP C5178523 不在客户端系统库；采用系统库同规格 220µF/100V 16×25 P7.5（C150382）符号占位，属性按 MAP；PCB 阶段锁实封装", p:6, x:165, y:480 },
  { d:"C3B", id:"C55565695", v:"10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）", mpn:"10uF100V5x11KM", p:6, x:420, y:480 },
  { d:"Rsh", id:"C5127854", old:"C9900015239", v:"0.05Ω ±1% 1W 2512 合金采样电阻（温漂 ±15ppm/℃，≤50ppm）", mpn:"HoRR2512-1W-50mR-1%（Milliohm 毫欧）", p:7, x:170, y:990 },
  { d:"C3C", id:"C55565695", v:"10µF/100V（EDA 实产直插 5×11mm；BOM 原 1210 MLCC）", mpn:"10uF100V5x11KM", p:6, x:670, y:480 },
  { d:"F2", id:"C49326266", old:"C208481", v:"2920L200/60GR（60V/2.0A/4A trip，2920）", mpn:"2920L200/60GR（LUTE 陆特）", p:6, x:1420, y:480 },
  { d:"C3D", id:"C28233", v:"100nF/100V X7R 0805（输出高频去耦）", mpn:"CL21B104KCFNNNE", p:6, x:915, y:480 },
  { d:"J2", id:"C430457", old:"C9900089420", v:"DB2EVC-5.08-2P-BK（5.08mm 2P 板端针座，闭口，黑色，15A/630V）", mpn:"DB2EVC-5.08-2P-BK（DORABO 地博）", p:6, x:1300, y:345 },
  { d:"R5", id:"C175347", v:"10kΩ/1W（2512 贴片，输出泄放/预负载）", mpn:"CRH2512F10K0E04Z", p:6, x:1170, y:480 },
  { d:"D6", id:"C142454", v:"SS310（100V/3A 肖特基，SMA）", mpn:"SS310", p:6, x:1380, y:900 },
  { d:"L3", id:"C723860", lcsc:"自绕（外购磁材）", v:"2.2mH/Isat≥1.5A/DCR≤0.35Ω（自绕 T157-26 145T 1.2mm）", mpn:"占位（自绕：T157-26 145T/1.2mm）", ph:"自绕磁件：保留占位符号 LGA0410-222KP52E；Value/属性按 MAP/BOM v1.6（T157-26 145T 1.2mm）；严禁按占位料号采购", p:6, x:1050, y:730 },
  { d:"RG6", id:"C96347", v:"10Ω ±1% 0805（栅极串联电阻 ×6）", mpn:"RC0805FR-0710RL", p:6, x:720, y:1010 },
  { d:"Q6", id:"C2566", v:"IRF540NPBF（100V/33A N-MOS）", mpn:"IRF540NPBF", p:6, x:1050, y:920, bend:["3"] },
  { d:"D9", id:"C7437620", v:"1N4148（快恢复开关二极管，DO-35）", mpn:"1N4148", p:6, x:470, y:1010 },
  { d:"RSD3", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:6, x:190, y:1010 },
  { d:"RIN3", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:6, x:190, y:760 },
  { d:"RBP1", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:5, x:170, y:880 },
  { d:"C_DEC_U6", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:5, x:170, y:980 },
  { d:"RGS6", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:6, x:720, y:760 },
  { d:"C6", id:"C141772", v:"1µF/50V X7R 0805（自举电容）", mpn:"CT41G-0805-2X1-50V-1uF-K(N)", p:6, x:720, y:880, bend:["1"] },
  { d:"U5", id:"C2967", v:"IR2110PBF（Buck 高边驱动，ECO-001 E1）", mpn:"IR2110PBF", p:6, x:500, y:900, stub:{"2": 20, "3": 50, "9": 80, "10": 20, "11": 40, "12": 100, "13": 140}, flagRot:{"2": 180} },
  { d:"C_DEC_U5", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:6, x:190, y:880 },
  { d:"C_A1", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:8, x:650, y:990 },
  { d:"R9", id:"C175252", v:"22Ω ±1% 1W 2512（U9 输入串联电阻，ECO-005 E5-10 新增）", mpn:"CRH2512F22R0E04Z", p:8, x:150, y:990 },
  { d:"TVS6", id:"C283898", old:"C49242706", v:"SMAJ26A 26V TVS", mpn:"SMAJ26A（DOWO 东沃）", p:8, x:420, y:990 },
  { d:"U9", id:"C347282", v:"78M12（TO-252，初级 12V 稳压）", mpn:"78M12", p:8, x:200, y:820, stub:{"2": 70, "3": 20} },
  { d:"C_A2", id:"C15850", v:"10µF/25V X7R 0805（局部储能/去耦）", mpn:"CL21A106KAYNNNE", p:8, x:480, y:820 },
  { d:"C_A3", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:8, x:680, y:820 },
  { d:"U10", id:"C2992579", v:"78M05（TO-252，5V 稳压 ×2）", mpn:"78M05", p:8, x:200, y:700, stub:{"2": 70, "3": 20} },
  { d:"C_A4", id:"C15850", v:"10µF/25V X7R 0805（局部储能/去耦）", mpn:"CL21A106KAYNNNE", p:8, x:480, y:700 },
  { d:"C8", id:"C89632", old:"C3040898", v:"10µF/50V X7R 1206 多层陶瓷电容（CL31B106KBHNNNE；ECO-006 E6-06 由 C3040898 改）", mpn:"CL31B106KBHNNNE（SAMSUNG 三星）", p:1, x:1030, y:430 },
  { d:"PS1", id:"C970829", v:"B2412S-2WR3（金升阳 24V→12V 隔离辅助电源，2W）", mpn:"B2412S-2WR3", p:8, x:1080, y:920, stub:{"1": 20, "2": 30, "4": 15, "6": 50} },
  { d:"C_A7", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:1, x:1400, y:430 },
  { d:"L4", id:"C84608", old:"C9900015114", v:"10µH ±20% 屏蔽功率电感（SWPA5040S100MT，5×5×4mm 磁胶屏蔽）", mpn:"SWPA5040S100MT（Sunlord 顺络）", p:8, x:1320, y:920 },
  { d:"C7", id:"C15850", v:"10µF/25V X7R 0805（局部储能/去耦）", mpn:"CL21A106KAYNNNE", p:8, x:1130, y:990 },
  { d:"C_A8", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:8, x:1330, y:990 },
  { d:"C_A10", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:8, x:1520, y:990 },
  { d:"U11", id:"C2992579", v:"78M05（TO-252，5V 稳压 ×2）", mpn:"78M05", p:8, x:1180, y:760, stub:{"2": 70, "3": 20} },
  { d:"C_A11", id:"C15850", v:"10µF/25V X7R 0805（局部储能/去耦）", mpn:"CL21A106KAYNNNE", p:8, x:1380, y:760 },
  { d:"C_A12", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:8, x:1560, y:760 },
  { d:"C_A5", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:8, x:760, y:470 },
  { d:"U4", id:"C15219", v:"ADUM1200ARZ-RL7（双通道数字隔离器）", mpn:"ADUM1200ARZ-RL7", p:8, x:400, y:450, stub:{"1": 20, "8": 50, "4": 30, "5": 15} },
  { d:"C_A6", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:8, x:680, y:700 },
  { d:"R1", id:"C149504", v:"100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）", mpn:"0805W8F1003T5E", p:7, x:1030, y:990 },
  { d:"R6", id:"C27834", v:"5.1kΩ ±1% 0805（Vout 分压下臂）", mpn:"0805W8F5101T5E", p:7, x:1300, y:990 },
  { d:"RS1", id:"C17408", v:"100Ω ±1% 0805（采样滤波电阻 ×4）", mpn:"0805W8F1000T5E", p:7, x:1060, y:800 },
  { d:"C31", id:"C83170", v:"10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）", mpn:"CC0805KRX7R9BB103", p:7, x:1330, y:800 },
  { d:"R2", id:"C149504", v:"100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）", mpn:"0805W8F1003T5E", p:4, x:690, y:420 },
  { d:"R7", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:4, x:950, y:420 },
  { d:"RS2", id:"C17408", v:"100Ω ±1% 0805（采样滤波电阻 ×4）", mpn:"0805W8F1000T5E", p:4, x:1210, y:420 },
  { d:"C32", id:"C83170", v:"10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）", mpn:"CC0805KRX7R9BB103", p:4, x:1470, y:420 },
  { d:"R3", id:"C149504", v:"100kΩ ±1% 0805（分压上臂 R1–R3 + Q9 下拉 RQ9PD + 隔直电阻 R_DC）", mpn:"0805W8F1003T5E", p:5, x:260, y:380 },
  { d:"R8", id:"C17667", v:"4.3kΩ ±1% 0805（Vboost 分压下臂，ECO-005 E5-11）", mpn:"0805W8F4301T5E", p:5, x:650, y:380 },
  { d:"RS3", id:"C17408", v:"100Ω ±1% 0805（采样滤波电阻 ×4）", mpn:"0805W8F1000T5E", p:5, x:1040, y:380 },
  { d:"C33", id:"C83170", v:"10nF/50V X7R 0805（电压采样滤波，ECO-001 E7）", mpn:"CC0805KRX7R9BB103", p:5, x:1420, y:380 },
  { d:"U7", id:"C2060768", v:"INA240A2DR（电流检测放大器，增益 50）", mpn:"INA240A2DR", p:7, x:475, y:865, stub:{"2": 45, "3": 15, "6": 75, "7": 20}, forceLabel:["7"] },
  { d:"RS4", id:"C17408", v:"100Ω ±1% 0805（采样滤波电阻 ×4）", mpn:"0805W8F1000T5E", p:7, x:200, y:780 },
  { d:"C34", id:"C94121", v:"1nF/50V X7R 0805（Iout 采样滤波）", mpn:"CC0805KRX7R9BB102", p:7, x:740, y:990 },
  { d:"U8", id:"C67470", v:"LM393DR（双路开漏比较器）", mpn:"LM393DR", p:7, x:700, y:455 },
  { d:"RP1", id:"C48641779", v:"3296W-103（10kΩ 多圈可调电阻，直插）", mpn:"3296W-103", p:7, x:150, y:350 },
  { d:"C_OCP", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:7, x:360, y:350 },
  { d:"R_OCP", id:"C17414", v:"10kΩ ±1% 0805（18 位：栅极/使能偏置、分压、ECO-005 改值 RQ7G/RQ8GS/RSD3）", mpn:"0805W8F1002T5E", p:7, x:560, y:560 },
  { d:"C_BKIN", id:"C273672", v:"100pF/50V C0G 0805（BKIN 封波滤波，靠 U8-1）", mpn:"08055A101J4T2A（Kyocera AVX）", p:7, x:560, y:350, flagRot:{"2": 180}, bend:["1"] },
  { d:"RL10", id:"C17513", v:"1kΩ ±1% 0805（LED 限流 ×2）", mpn:"0805W8F1001T5E", p:9, x:1120, y:690 },
  { d:"D10", id:"C2295", old:"C9900066565", v:"LED 红色 0805（电源指示灯）", mpn:"KT-0805R（KENTO）", p:9, x:1360, y:704 },
  { d:"RL11", id:"C17513", v:"1kΩ ±1% 0805（LED 限流 ×2）", mpn:"0805W8F1001T5E", p:9, x:1120, y:540 },
  { d:"D11", id:"C2297", old:"C9900017027", v:"LED 绿色 0805（运行指示灯）", mpn:"KT-0805G（KENTO）", p:9, x:1360, y:540 },
  { d:"C_DEC_U7", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:7, x:420, y:990 },
  { d:"C_DEC_U8", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:7, x:770, y:560 },
  { d:"C_D1", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:9, x:150, y:960 },
  { d:"C_D2", id:"C49678", v:"100nF/50V X7R 0805（去耦，16 位：C0B + KIT-C1 15 位）", mpn:"CC0805KRX7R9BB104", p:9, x:420, y:960 },
  { d:"C_D3", id:"C15850", v:"10µF/25V X7R 0805（局部储能/去耦）", mpn:"CL21A106KAYNNNE", p:9, x:680, y:960 },
  { d:"J3", id:"C2691448", v:"PZ254V-11-04P（1×4P 2.54mm 直插排针）", mpn:"PZ254V-11-04P", p:9, x:1120, y:985, stub:{"3": 60, "4": 20}, forceLabel:["4"] },
  { d:"J4", id:"C2691448", v:"PZ254V-11-04P（1×4P 2.54mm 直插排针）", mpn:"PZ254V-11-04P", p:9, x:1300, y:985, stub:{"3": 70, "4": 20}, forceLabel:["4"] },
  { d:"J5", id:"C2691448", v:"PZ254V-11-04P（1×4P 2.54mm 直插排针）", mpn:"PZ254V-11-04P", p:9, x:1500, y:985, stub:{"2": 80, "1": 20, "3": 20, "4": 20} },
  { d:"K1", id:"C49023391", old:"C9900014294", v:"TS-1187UWS-6x6x5-160（轻触开关 6×6×5mm 贴片 160gf 无声海绵，CAX 创都）", mpn:"TS-1187UWS-6x6x5-160", p:9, x:1120, y:850 },
  { d:"K2", id:"C49023391", old:"C9900014294", v:"TS-1187UWS-6x6x5-160（轻触开关 6×6×5mm 贴片 160gf 无声海绵，CAX 创都）", mpn:"TS-1187UWS-6x6x5-160", p:9, x:1340, y:850 },
  { d:"U1", id:"C22396880", v:"STM32F103C8T6 最小系统板（Blue Pill，已有；EDA 按立创·地阔星 C22396880 40P 符号）", mpn:"LCKFB-DKX-STM32F103C8T6", p:9, x:420, y:635, stub:{"19": 40, "39": 55, "40": 85}, forceLabel:["20", "38"] },
  { d:"R10", id:"C17395", v:"1.74kΩ ±1% 0805（OVP 分压上臂）", mpn:"0805W8F1741T5E（UNI-ROYAL 厚声）", p:7, x:120, y:560 },
  { d:"R11", id:"C17414", v:"10kΩ ±1% 0805（OVP 分压下臂）", mpn:"0805W8F1002T5E（UNI-ROYAL 厚声）", p:7, x:360, y:560 },
  { d:"D14", id:"C52191496", v:"SS36（60V/3A 肖特基，SMA，5V_SEC→U1-18 防倒灌）", mpn:"SS36", p:9, x:170, y:500 },
];

// ---------------------------------------------------------------------------
// Nets per designator: keys are pin names (case-insensitive, trailing '#' ignored)
// or pin numbers. Pin-name lookup is tried first, then pin number.
// v1.6 NETS map copied VERBATIM (0 changes).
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
  D14: { A:'5V_SEC', K:'5V_MCU' },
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
  C3:  { '1':'VOUT_F', '2':'GND' },
  C3B: { '1':'VOUT_F', '2':'GND' },
  Rsh: { '1':'VOUT_F', '2':'VOUT' },
  C3C: { '1':'VOUT_F', '2':'GND' },
  F2:  { '1':'VOUT', '2':'VOUT_TERM' },
  C3D: { '1':'VOUT_F', '2':'GND' },
  J2:  { '1':'VOUT_TERM', '2':'GND' },
  R5:  { '1':'VOUT', '2':'GND' },
  D6:  { A:'GND', K:'SW_BUCK' },
  L3:  { '1':'SW_BUCK', '2':'VOUT_F' },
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
  U8:  { VCC:'5V_SEC', GND:'GND', '1IN+':'IOUT_ADC', '1IN-':'OCP_TH', '1OUT':'BKIN', '2IN+':'VOUT_ADC', '2IN-':'OVP_REF', '2OUT':'BKIN' },
  R10: { '1':'3V3', '2':'OVP_REF' },
  R11: { '1':'OVP_REF', '2':'GND' },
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
  C_D1:{ '1':'5V_MCU', '2':'GND' },
  C_D2:{ '1':'3V3', '2':'GND' },
  C_D3:{ '1':'3V3', '2':'GND' },
  J3:  { '3':'GND', '4':'3V3' },
  J4:  { '1':'USART2_TX', '2':'USART2_RX', '3':'GND', '4':'5V_SEC' },
  J5:  { '1':'3V3', '2':'GND', '3':'OLED_SCL', '4':'OLED_SDA' },
  K1:  { '1':'KEY_SET', '2':'GND' },
  K2:  { '1':'NRST', '2':'GND' },
  U1:  { PB12:'BKIN', PB13:'BKIN', PB14:'PB14', PA8:'PWM_A_MCU', PA9:'PWM_B_MCU', PA10:'PWM_BUCK', PA11:'PWM_BOOST',
         PB6:'OLED_SCL', PB7:'OLED_SDA', '+5V':'5V_MCU', 'GND':'GND', '+3.3V':'3V3', PC13:'PC13',
         PA0:'VOUT_ADC', PA1:'IOUT_ADC', PA2:'USART2_TX', PA3:'USART2_RX', PA4:'VBUS_ADC', PA5:'VBOOST_ADC', PB0:'KEY_SET', RESET:'NRST' }
};

// ---------------------------------------------------------------------------
// Drawing layout (v1.7): module frames + titles + notes, free texts, connector lines (drawn as thin rectangles)
// ---------------------------------------------------------------------------
const BOXES = {"01_Input_Protection": [{"x": 50, "y": 650, "w": 1575, "h": 440, "title": "A. 输入接口与防反接 / 过压保护", "notes": ["J1 输入 24V/5A（VIN 22–26V）；F1 2A/250V 慢断玻璃管（0218002.MXP）；TVS1 SMBJ28A 单向 28V 截止（VIN_F 对 PGND）", "Q7 AOD4185 P-MOS 防反接（D=VIN_F → S=VIN_PROT）；D12 BZT52C12 栅源 12V 钳位（C=VIN_PROT, A=Q7_G）；RQ7G 10k 栅极下拉至 PGND"], "bottom": []}, {"x": 50, "y": 300, "w": 1575, "h": 330, "title": "B. 输入储能 / 去耦（VIN_PROT ↔ PGND）", "notes": ["C0 220µF/50V 固态 + C0B 100nF/50V + C8 10µF/50V（1206）+ C_A7 100nF/50V，均跨接 VIN_PROT–PGND，靠近 Q7 源极 / 全桥输入端"], "bottom": ["C0 承担低频储能与输入纹波电流；C0B/C8/C_A7 为高频去耦，PCB 上紧靠 Q7 源极与 Q1/Q3 漏极（VIN_PROT 母线）。"]}], "02_FullBridge_Power": [{"x": 50, "y": 690, "w": 1575, "h": 400, "title": "A. 全桥功率级（Q1/Q2 = A 桥臂 → SW_A；Q3/Q4 = B 桥臂 → SW_B）", "notes": ["Q1–Q4 IRF540N 100V/33A N-MOS ×4；载波 50 kHz，全桥 D=0.5；漏源钳位 TVS2–TVS5 SMAJ33A（TVS2/4：VIN_PROT↔SW_A/B；TVS3/5：SW_A/B↔PGND）", "RGS1/RGS3 10k 栅-源偏置（G1↔SW_A、G3↔SW_B）；RGS2/RGS4 10k 栅-地（G2/G4↔PGND）；栅极节点 G1–G4 由 03 页 RG1–RG4 驱动"], "bottom": []}, {"x": 50, "y": 300, "w": 1575, "h": 360, "title": "B. 隔直电容与隔直 / 泄放电阻（SW_A ↔ T1_P）", "notes": ["C_DC1/C_DC2 2×4.7µF/63V film 并联隔直（防 T1 偏磁饱和）；R_DC 100k 并联于 C_DC 提供直流泄放 / 均压；T1_P 送 04 页 T1 原边"], "bottom": ["隔直作用：阻断 SW_A 的直流分量，避免 T1 单向磁化饱和；R_DC 100k 为 C_DC 提供直流泄放 / 均压通道（时间常数 ≈ 0.47 s）。"]}], "03_GateDriver_IR2104": [{"x": 50, "y": 300, "w": 775, "h": 790, "title": "A. A 桥臂驱动（U2 IR2104：Q1 高边 HO_A / Q2 低边 LO_A）", "notes": ["U2 IR2104STRPBF：600V 浮动半桥驱动，内置 520 ns 死区；VCC=12V_PRI，COM=PGND", "IN=PWM_A（RIN1 10k 下拉，默认关断）；SD#=SD_A（RSD1 10k 上拉使能）；自举 D7 1N4148 + C4 1µF（BST_A↔SW_A）"], "bottom": ["信号通路：PWM_A（08 页 U4-7）→ U2-2 IN；HO_A/LO_A → RG1/RG2 10Ω → G1/G2 → Q1/Q2 栅极", "自举 / 使能：D7+C4 由 12V_PRI 给 VB–VS 充电；SD# 经 RSD1 10k 上拉至 12V_PRI 使能；COM=PGND"]}, {"x": 840, "y": 300, "w": 785, "h": 790, "title": "B. B 桥臂驱动（U3 IR2104：Q3 高边 HO_B / Q4 低边 LO_B）", "notes": ["U3 IR2104STRPBF：600V 浮动半桥驱动，内置 520 ns 死区；VCC=12V_PRI，COM=PGND", "IN=PWM_B（RIN2 10k 下拉）；SD#=SD_B（RSD2 10k 上拉使能）；自举 D8 1N4148 + C5 1µF（BST_B↔SW_B）"], "bottom": ["信号通路：PWM_B（08 页 U4-6）→ U3-2 IN；HO_B/LO_B → RG3/RG4 10Ω → G3/G4 → Q3/Q4 栅极", "自举 / 使能：D8+C5 由 12V_PRI 给 VB–VS 充电；SD# 经 RSD2 10k 上拉至 12V_PRI 使能；COM=PGND"]}], "04_Transformer_Rectifier_LC": [{"x": 50, "y": 640, "w": 850, "h": 450, "title": "A. 隔离变压器与副边全桥整流（T1 EE30 + D1–D4 SS36）", "notes": ["T1 EE30/PC40 20:20 0.6mm 自绕（Lm 1.4–2.1 mH）；原边 1=T1_P / 3=SW_B（2 NC）；副边 4=SEC_A / 6=SEC_B（5 NC）", "D1–D4 SS36 60V/3A 肖特基全桥：D1/D2 上臂（SEC_A/B→RECT_P），D3/D4 下臂（GND→SEC_A/B）"], "bottom": []}, {"x": 920, "y": 640, "w": 705, "h": 450, "title": "B. 预充限流与旁路（RECT_P → NTC1 → V_NTC → L1；PB14 控制 Q9→Q8）", "notes": ["NTC1 MF72 15D-15（15Ω）限制上电浪涌；Q8 AOD4185 P-MOS 旁路（PB14 高 → Q9 2N7002 导通 → Q8_G 拉低 → Q8 导通）", "D13 BZT52C12 栅源 12V 钳位（C=RECT_P, A=Q8_G）；RQ8GS 10k 栅源偏置；RQ9G 10k 串联栅极；RQ9PD 100k 栅极下拉至 GND"], "bottom": []}, {"x": 50, "y": 250, "w": 1575, "h": 365, "title": "C. LC 滤波与 Vbus 采样（L1 → C1 → VBUS；R2/R7/RS2/C32 分压采样）", "notes": ["L1 220µH/Isat≥2A 自绕（T106-26 49T 0.8mm）；C1 470µF/35V 固态；VBUS≈21.5V（全桥整流后 LC 滤波）", "Vbus 分压 R2 100k / R7 10k（11:1）→ RS2 100Ω + C32 10nF → VBUS_ADC（U1-PA4，09 页）；分压点 VBUS_DIV"], "bottom": []}], "05_Boost_Stage": [{"x": 50, "y": 560, "w": 775, "h": 530, "title": "A. Boost 控制 / 驱动（U6 TC4427 双路低边驱动）", "notes": ["U6 TC4427AEOA：VDD=12V_SEC，GND；INA=PWM_BOOST（09 页 U1-PA11），OUTA=DRV_BOOST → RG5 10Ω → G5", "RBP1 10k 输入下拉（PWM_BOOST 默认低）；RGS5 10k 栅源下拉（Q5 默认关断）；C_DEC_U6 100nF 去耦；INB 接地、OUTB 悬空", "软启 K×18 + 守卫 + 轻载 burst（固件）；DRV_BOOST 为 50 kHz 级 PWM，占空比受 Vboost 设定 / 限幅约束"], "bottom": ["信号通路：U6-7 OUTA → RG5 10Ω → G5 → Q5 栅极；U6-2 INA ← PWM_BOOST（RBP1 10k 下拉）", "U6-3/4 GND、U6-6 VDD=12V_SEC；C_DEC_U6 紧靠 U6 电源脚；详见 docs/15 控制固件与 docs/21 导读"]}, {"x": 840, "y": 560, "w": 785, "h": 530, "title": "B. Boost 功率级（L2 → SW_BOOST → D5 → VBOOST）", "notes": ["L2 1mH/Isat≥2.5A 自绕（T157-26 98T 1.2mm）；Q5 IRF540N 低边开关；D5 SS310 100V/3A；C2 220µF/100V + C2B 10µF/100V", "Vboost 默认 65V（可设 30–65V，固件限幅）；R4 22k/1W 泄放 / 预负载（VBOOST↔GND）；VBOOST → 06 页 Buck 输入与 R3 采样", "功率通路：VBUS → L2 → Q5 漏极（D=SW_BOOST）→ D5 → VBOOST；Q5 栅极 G5 由 RG5/RGS5 驱动与下拉"], "bottom": ["读图：Q5 导通时 L2 储能（VBUS→L2→Q5→GND）；Q5 关断时 L2 经 D5 向 C2/C2B 释能，抬升 VBOOST。", "Vboost 65V 时占空比 D≈1−21.5/65≈0.67（CCM 估算）；轻载进入 burst，软启 K×18 由固件斜坡给定。"]}, {"x": 50, "y": 260, "w": 1575, "h": 280, "title": "C. Vboost 采样（R3 100k / R8 4.3k 分压 → RS3 100Ω → C33 10nF）", "notes": ["Vboost 分压 R3 100k / R8 4.3k（24.26:1）→ RS3 100Ω + C33 10nF → VBOOST_ADC（U1-PA5，09 页）；VBOOST_ADC 标度 16.61 mV/LSB", "Vboost 65V 时 VBOOST_ADC ≈ 2.68V；VBOOST 网同时送至 06 页 Q6 漏极（Buck 高边输入）与 R4 泄放"], "bottom": []}], "06_Buck_Stage": [{"x": 50, "y": 640, "w": 800, "h": 450, "title": "A. Buck 高边驱动（U5 IR2110 + SD 下拉 + 自举 C6/D9）", "notes": ["U5 IR2110PBF：VCC=12V_SEC，VDD=3V3，COM/VSS=GND；HIN=PWM_BUCK（LIN 接地），SD#=SD_BUCK（RSD3 10k 下拉使能）", "自举 D9 1N4148 + C6 1µF（BST_BUCK↔SW_BUCK）；HO=DRV_BUCK → RG6 10Ω → G6；VS=SW_BUCK；C_DEC_U5 100nF 去耦"], "bottom": ["读图：PWM_BUCK（09 页 U1-PA10）→ U5-10 HIN；HO → RG6 → G6（Q6 栅极）；VS 接 SW_BUCK 浮动参考。", "SD#（U5-11）经 RSD3 10k 下拉至 GND 使能；VDD=3V3 逻辑、VCC=12V_SEC 驱动电源；C_DEC_U5 紧靠 VCC。"]}, {"x": 870, "y": 640, "w": 755, "h": 450, "title": "B. Buck 功率级（Q6 高边开关 → L3 → VOUT_F；D6 续流）", "notes": ["Q6 IRF540N 100V/33A 高边开关（D=VBOOST，S=SW_BUCK，G=G6）；L3 2.2mH/Isat≥1.5A 自绕（T157-26 145T 1.2mm）", "D6 SS310 100V/3A 续流（A=GND，K=SW_BUCK）；输出滤波 / 保护 / 接口见 C 框（VOUT_F → 07 页 Rsh → F2 → J2）"], "bottom": ["拓扑：VBOOST（05 页 C2）→ Q6 → SW_BUCK → L3 → VOUT_F；D6 在 Q6 关断时续流；G6 由 U5 HO 经 RG6 驱动", "设计要点：输出 0.5–55V / 0–1A / 25W 可设（固件限幅）；L3 与 C3 组成 LC 滤波；RGS6 10k 保证 Q6 默认关断"]}, {"x": 50, "y": 250, "w": 1575, "h": 370, "title": "C. 输出电容 / 保护 / 接口（VOUT_F 滤波 → VOUT → F2 → J2）", "notes": ["C3 220µF/100V + C3B/C3C 10µF/100V ×2 + C3D 100nF/100V（VOUT_F↔GND）；R5 10k/1W 输出泄放 / 预负载", "F2 2920L200/60GR 60V/2A PTC（VOUT→VOUT_TERM，位于反馈点之后，脱扣不破坏电压环）；J2 输出 0.5–55V / 0–1A / 25W"], "bottom": []}], "07_Sense_Protection": [{"x": 50, "y": 650, "w": 800, "h": 440, "title": "A. 输出电流采样（Rsh 0.05Ω + U7 INA240A2 ×50）", "notes": ["Rsh 0.05Ω ±1% 1W 2512 合金采样电阻（VOUT_F→VOUT，高边采样，温漂 ±15ppm/℃）", "U7 INA240A2：增益 50，VS=5V_SEC；IN+=VOUT_F（引脚 8），IN−=VOUT（引脚 1）；REF1/REF2=GND；OUT=I_SENSE（引脚 5）", "Iout = 2.5 V/A（0.05Ω×50），ADC 0.32 mA/LSB；RS4 100Ω + C34 1nF → IOUT_ADC（U1-PA1、U8-3）；C_DEC_U7 100nF 去耦"], "bottom": []}, {"x": 870, "y": 650, "w": 755, "h": 440, "title": "B. Vout 反馈分压（R1 100k / R6 5.1k + 10nF）", "notes": ["Vout 分压 R1 100k / R6 5.1k（20.61:1）→ RS1 100Ω + C31 10nF → VOUT_ADC（U1-PA0、U8-5）", "Vout 标度 16.61 mV/LSB（3.3V/4096×20.61）；VOUT 取自 Rsh 之后、F2 之前（A 框 Rsh-2 / 06 页 F2-1）"], "bottom": ["VOUT → R1 → VOUT_DIV → RS1 → VOUT_ADC；R6、C31 下端均接 GND", "反馈点位于 PTC 之前：F2 脱扣后电压环仍闭合（固件 0.10Ω PTC 压降补偿）"]}, {"x": 50, "y": 250, "w": 1575, "h": 380, "title": "C. 硬件 OCP / OVP（U8 LM393 双路开漏比较器 → BKIN 封波）", "notes": ["OCP 阈值 2.9V ≈ 1.16A（RP1 10k 多圈可调，C_OCP 100nF 滤波）；C_BKIN 100pF → 封波 0.6–1.7 µs", "硬件 Vout OVP：R10 1.74k（3V3→OVP_REF）/ R11 10k（OVP_REF→GND）→ OVP_REF=2.811V → 57.9V 触发；U8 VCC=5V_SEC，C_DEC_U8 100nF"], "bottom": []}], "08_Aux_Power_Isolation": [{"x": 50, "y": 640, "w": 800, "h": 450, "title": "A. 初级辅助电源与 U9 输入钳位（VIN_PROT → R9 → VIN_U9 → 12V_PRI → 5V_PRI）", "notes": ["U9 78M12：输入 R9 22Ω/1W 限流 + TVS6 SMAJ26A + C_A1 100nF，钳位后 ≤32.7V；输出 12V_PRI（C_A2 10µF + C_A3 100nF）", "U10 78M05：12V_PRI → 5V_PRI（C_A4 10µF + C_A6 100nF）；GND 脚均接 PGND（初级地）；12V_PRI 供 03 页 IR2104 ×2 与自举"], "bottom": []}, {"x": 870, "y": 640, "w": 755, "h": 450, "title": "B. 隔离辅助电源（PS1 B2412S-2WR3 → L4 → U11 78M05）", "notes": ["PS1 B2412S-2WR3：隔离 24V→12V 2W（VIN_PROT/PGND 初级 → 12V_RAW/GND 次级）；L4 10µH + C7 10µF 滤波得 12V_SEC（C_A8/C_A10 去耦）", "U11 78M05：12V_SEC → 5V_SEC（C_A11 10µF + C_A12 100nF）；次级地 GND；5V_SEC 供 U7/U8/MCU 及数字接口"], "bottom": ["隔离边界：PS1（1.5kVDC）与后级 L4/U11 构成次级辅助电源；12V_SEC 供 05/06 页 U6/U5 驱动", "PS1 引脚：1=Vin(VIN_PROT) 2=GND(PGND) 4=0V(GND) 6=+VO(12V_RAW)；C_A7 100nF 在 01 页紧靠 PS1 输入"]}, {"x": 50, "y": 250, "w": 1575, "h": 370, "title": "C. PWM 数字隔离（U4 ADuM1200：PWM_A_MCU / PWM_B_MCU → PWM_A / PWM_B）", "notes": ["U4 ADUM1200ARZ-RL7 双通道数字隔离器：VDD1=3V3 / GND1=GND；VDD2=5V_PRI / GND2=PGND（3.3V 兼容输入）", "C_A5 100nF 3V3 去耦（U4-1 旁）；C_A6 100nF 5V_PRI 去耦（见 A 框）；PWM_A/PWM_B 送 03 页 U2/U3 IR2104"], "bottom": []}], "09_MCU_HMI": [{"x": 50, "y": 250, "w": 930, "h": 840, "title": "A. MCU 核心板（Blue Pill 40P，STM32F103C8T6 最小系统板 U1）", "notes": ["U1 由两排 1×20P 2.54mm 排母 H1/H2（8.5mm 高）承接、核心板自备；5 路 PWM / 4 路 ADC / BKIN / 预充旁路经标签引出；5V_MCU（U1-18，经 D14 防倒灌自 5V_SEC）、3V3（U1-20/38）、GND（U1-19/39/40）", "C_D1 100nF（5V_MCU，U1-18）与 C_D2 100nF + C_D3 10µF（3V3）为 U1 电源去耦，均接 GND；C_D1-1 随 U1-18 改接 5V_MCU", "D14 SS36（SMA，同 D1–D4）：A=5V_SEC、K=5V_MCU，串联在 5V_SEC→U1-18（+5V）之间防 USB 5V 与底板 5V_SEC 互灌；5V_MCU={D14-K, U1-18, C_D1-1}"], "bottom": []}, {"x": 1000, "y": 250, "w": 625, "h": 840, "title": "B. 接口 / 按键 / 指示灯（J3–J5、K1/K2、D10/D11）", "notes": ["J3 1×4P 排针：1/2 脚 NC、3=GND、4=3V3（SWD 用核心板自带 4P）；J4：1=USART2_TX、2=USART2_RX、3=GND、4=5V_SEC", "J5 OLED：1=3V3、2=GND、3=OLED_SCL（PB6）、4=OLED_SDA（PB7）；K1 SET（PB0）、K2 RESET（NRST）；D10 红=电源、D11 绿=运行（PC13）"], "bottom": []}], "00_Block_Diagram": [{"x": 50, "y": 815, "w": 140, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 215, "y": 815, "w": 160, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 400, "y": 815, "w": 175, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 600, "y": 815, "w": 160, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 785, "y": 815, "w": 185, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 995, "y": 815, "w": 175, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 1195, "y": 815, "w": 170, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 1390, "y": 815, "w": 170, "h": 175, "title": "", "notes": [], "bottom": []}, {"x": 50, "y": 530, "w": 760, "h": 240, "title": "辅助电源 / 隔离（Aux Power & Isolation）", "notes": ["初级：VIN_PROT → R9 → U9 78M12 → 12V_PRI → U10 78M05 → 5V_PRI（TVS6 + C_A1 输入钳位 ≤32.7V）", "次级：PS1 B2412S-2WR3（24V→12V 隔离 2W）→ L4 10µH → 12V_SEC → U11 78M05 → 5V_SEC", "信号隔离：U4 ADuM1200 双通道（PWM_A_MCU / PWM_B_MCU → PWM_A / PWM_B）；VDD1=3V3 兼容", "功率 / 地分区：初级 PGND（U9/U10/U2/U3/Q1–Q4 驱动侧）｜次级 GND（U5–U8/U11/U1 等）", "12V_PRI 供 IR2104 ×2 自举；12V_SEC 供 U6/U5 驱动；5V_SEC 供 U7/U8 与数字接口；经 D14（A=5V_SEC，K=5V_MCU）防倒灌供 U1"], "bottom": []}, {"x": 840, "y": 530, "w": 780, "h": 240, "title": "采样 / 保护（Sense & Protection）", "notes": ["Vout：R1 100k / R6 5.1k + C31 10nF → VOUT_ADC（16.61 mV/LSB）", "Vbus：R2 100k / R7 10k + C32 10nF → VBUS_ADC；Vboost：R3 100k / R8 4.3k + C33 10nF → VBOOST_ADC", "Iout：Rsh 0.05Ω + U7 INA240A2 ×50 → RS4 100Ω / C34 1nF → IOUT_ADC（2.5 V/A）", "U8 LM393 双路：OCP 0.2 ms 封波（RP1 可调 ≈1.16A）；硬件 Vout OVP 57.9V（R10 1.74k / R11 10k）→ BKIN", "BKIN 汇合：U8-1 + U8-7 开漏线与 + R_OCP 10k 上拉 + C_BKIN 100pF → U1-PB12/PB13（硬件封波）"], "bottom": []}, {"x": 50, "y": 372, "w": 760, "h": 130, "title": "MCU / 人机接口（MCU & HMI：Blue Pill 40P，U1）", "notes": ["PWM：PA8–PA11 → PWM_A_MCU / PWM_B_MCU / PWM_BUCK / PWM_BOOST；PB12/PB13 → BKIN 封波输入", "ADC：PA0/PA1/PA4/PA5 → Vout / Iout / Vbus / Vboost；PB14 → 预充旁路；PB6/PB7 → OLED；PB0=SET，PC13=LED", "接口：J4 USART2 / 5V_SEC / GND；J5 OLED；J3 3V3 / GND；K1 SET、K2 RESET；D10 电源红、D11 运行绿", "供电：5V_SEC→D14 SS36（A=5V_SEC，K=5V_MCU，防 USB 5V 与底板 5V_SEC 互灌）→ U1-18（+5V）；C_D1 100nF 在 5V_MCU；U1 由两排 1×20P 2.54mm 排母 H1/H2（8.5mm 高）承接，核心板自备"], "bottom": []}, {"x": 840, "y": 372, "w": 780, "h": 130, "title": "页清单（Schematic_main_power，10 页）", "notes": ["00 框图｜01 输入保护｜02 全桥功率｜03 栅极驱动｜04 变压器/整流/LC｜05 Boost", "06 Buck｜07 采样/保护｜08 辅助电源/隔离｜09 MCU/HMI", "图例：细线框=功能模块；蓝字=网络标签（同名互连）；红符号：POWER=电源、GROUND=次级地、PROTECT_GROUND=初级保护地 PGND"], "bottom": []}]};
const TEXTS = {"01_Input_Protection": [[60, 1120, "01 输入保护（Input Protection & Reverse Polarity）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"], [1250, 1010, "读图顺序（信号流）："], [1250, 994, "VIN → F1 → VIN_F → TVS1 对 PGND 钳位"], [1250, 978, "→ Q7（P-MOS 防反接）→ VIN_PROT"], [1250, 962, "Q7 栅极：RQ7G 10k 下拉至 PGND、D12 12V 钳位"], [1250, 946, "VIN_PROT 去向：02 页 Q1/Q3、TVS2/4；"], [1250, 930, "08 页 R9/PS1；本页 C0/C0B/C8/C_A7 去耦"]], "02_FullBridge_Power": [[60, 1120, "02 全桥功率级（Full-Bridge Power Stage，Q1–Q4 + 钳位/偏置）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"], [1040, 560, "读图：SW_A 取自 Q1 源极 / Q2 漏极中点（A 桥臂），"], [1040, 544, "经 C_DC1 ∥ C_DC2 ∥ R_DC 并联网 → T1_P（T1 原边 1 脚）。"], [1040, 528, "T1 原边另一端（3 脚）接 SW_B（Q3/Q4 中点）。"], [1040, 512, "母线：VIN_PROT 进 Q1/Q3 漏极；PGND 回 Q2/Q4 源极。"]], "03_GateDriver_IR2104": [[60, 1120, "03 栅极驱动（IR2104 Half-Bridge Gate Drivers ×2）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"], [70, 560, "U2 引脚（IR2104，左侧 1–4 / 右侧 5–8）："], [70, 544, "1 VCC=12V_PRI　2 IN=PWM_A　3 SD#=SD_A　4 COM=PGND"], [70, 528, "5 LO=LO_A　6 VS=SW_A　7 HO=HO_A　8 VB=BST_A"], [70, 512, "自举：VB–VS = C4 1µF（经 D7 由 12V_PRI 充电），随 SW_A 浮动；"], [70, 496, "HO_A / LO_A 与 IN 同相，SD# 低电平关断（RSD1 上拉使能）。"], [860, 560, "U3 引脚（IR2104，左侧 1–4 / 右侧 5–8）："], [860, 544, "1 VCC=12V_PRI　2 IN=PWM_B　3 SD#=SD_B　4 COM=PGND"], [860, 528, "5 LO=LO_B　6 VS=SW_B　7 HO=HO_B　8 VB=BST_B"], [860, 512, "自举：VB–VS = C5 1µF（经 D8 由 12V_PRI 充电），随 SW_B 浮动；"], [860, 496, "HO_B / LO_B 与 IN 同相，SD# 低电平关断（RSD2 上拉使能）。"]], "04_Transformer_Rectifier_LC": [[60, 1120, "04 变压器 / 副边全桥整流 / 预充旁路 / LC 滤波（T1 → RECT_P → Vbus）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"]], "05_Boost_Stage": [[60, 1120, "05 Boost 升压级（Vbus≈21.5V → Vboost 65V 可设 30–65V）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"]], "06_Buck_Stage": [[60, 1120, "06 Buck 降压级（Vboost → VOUT 0.5–55V / 0–1A / 25W）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"], [170, 345, "VOUT_F（L3-2）→［07 页 Rsh 0.05Ω 采样］→ VOUT（电压反馈点，F2 之前）→ F2 PTC → VOUT_TERM → J2 输出；"], [170, 328, "C3 组紧靠 VOUT_F 母线；R5 1 脚接 VOUT、2 脚接 GND；J2-1=VOUT_TERM，J2-2=GND；F2 两脚 1=VOUT、2=VOUT_TERM。"]], "07_Sense_Protection": [[60, 1120, "07 采样与保护（Sense & Hardware Protection：电流 / 电压 / OCP / OVP）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"], [560, 770, "读图：VOUT_F → Rsh（0.05Ω）→ VOUT"], [560, 754, "U7 高边采样：IN+ 接 Rsh 前（VOUT_F）"], [560, 738, "IN− 接 Rsh 后（VOUT）；REF1/REF2 接 GND"], [560, 722, "OUT = I_SENSE → RS4 100Ω + C34 1nF"], [560, 706, "→ IOUT_ADC（U1-PA1 / U8-3）"], [760, 352, "OCP：IOUT_ADC（2.5V/A）→ U8-3（1IN+）与 U8-2（1IN−=OCP_TH）比较 → U8-1 开漏拉低 BKIN（R_OCP 10k 上拉 3V3）"], [760, 336, "硬件 OVP：U8-5（2IN+=VOUT_ADC）与 U8-6（2IN−=OVP_REF）比较 → U8-7 开漏拉低 BKIN；双路开漏线与 + C_BKIN 滤波"], [760, 320, "U8 引脚：1=1OUT(BKIN) 2=1IN−(OCP_TH) 3=1IN+(IOUT_ADC) 4=GND ｜ 5=2IN+(VOUT_ADC) 6=2IN−(OVP_REF) 7=2OUT(BKIN) 8=VCC(5V_SEC)"]], "08_Aux_Power_Isolation": [[60, 1120, "08 辅助电源与隔离（78M12 / 78M05 / B2412S / ADuM1200）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"], [900, 470, "U4 ADuM1200ARZ 双通道数字隔离器：VDD1=3V3（MCU 侧，C_A5 100nF 去耦），VDD2=5V_PRI（驱动侧，C_A6 100nF 去耦）"], [900, 452, "通道 A：VIA=PWM_A_MCU（U1-PA8）→ VOA=PWM_A → 03 页 U2 IN；通道 B：VIB=PWM_B_MCU（U1-PA9）→ VOB=PWM_B → U3 IN"], [900, 434, "GND1=GND（次级 / MCU 地），GND2=PGND（初级功率地）；A 侧 3.3V 兼容，B 侧 5V_PRI 逻辑，隔离 2.5 kVrms"]], "09_MCU_HMI": [[60, 1120, "09 MCU 与人机接口（Blue Pill 40P · 按键 / 指示灯 / 接口 / 去耦）"], [64, 206, "图纸说明：① 同名网络标签跨页/跨框互连；电源/地采用网络符号（POWER / GROUND / PROTECT_GROUND），网络名与网表一致；"], [64, 192, "② 版式同 v1.7，器件 Value/MPN/LCSC 属性不变；v1.8/ECO-010 仅新增 D14 防倒灌并改 U1-18/C_D1-1 至 5V_MCU（140 器件 / 75 网 / 363 引脚）；"], [64, 178, "③ 模块细线框内为功能分区，框首“A./B./C.”为模块标题；详细导读见 docs/22-原理图导读v1.7.md，预览 PNG 见 hardware/eda/main_power_v18/preview/。"], [610, 725, "PWM 输出：PA8=PWM_A_MCU，PA9=PWM_B_MCU，PA10=PWM_BUCK，PA11=PWM_BOOST"], [610, 709, "ADC 输入：PA0=VOUT_ADC，PA1=IOUT_ADC，PA4=VBUS_ADC，PA5=VBOOST_ADC"], [610, 693, "保护 / 旁路：PB12、PB13 = BKIN（硬件封波输入）；PB14 = 预充旁路（→ RQ9G）"], [610, 677, "通信 / 人机：PA2/PA3=USART2_TX/RX；PB6/PB7=OLED_SCL/SDA；PB0=KEY_SET；PC13=LED11_A"], [610, 661, "电源：U1-18=5V_MCU（经 D14 防倒灌自 5V_SEC；U1 由两排 1×20P 2.54mm 排母 H1/H2（8.5mm 高）承接、核心板自备），U1-20/38=3V3，U1-19/39/40=GND；U1-37=RESET（NRST，K2）"], [70, 440, "U1 引脚速查（Blue Pill 40P，左排 1–20 自上而下 / 右排 21–40 自下而上）："], [70, 422, "1=PB12(BKIN)　2=PB13(BKIN)　3=PB14(预充旁路)　5=PA8(PWM_A_MCU)　6=PA9(PWM_B_MCU)　7=PA10(PWM_BUCK)　8=PA11(PWM_BOOST)"], [70, 406, "14=PB6(OLED_SCL)　15=PB7(OLED_SDA)　18=+5V(5V_MCU，D14 防倒灌)　19=GND　20=+3.3V(3V3)　22=PC13(LED11_A)　25=PA0(VOUT_ADC)　26=PA1(IOUT_ADC)"], [70, 390, "27=PA2(USART2_TX)　28=PA3(USART2_RX)　29=PA4(VBUS_ADC)　30=PA5(VBOOST_ADC)　33=PB0(KEY_SET)　37=RESET(NRST)　38=+3.3V(3V3)　39/40=GND"], [70, 374, "去耦：C_D1 100nF（5V_MCU，U1-18，由 D14 防倒灌自 5V_SEC）；C_D2 100nF + C_D3 10µF（3V3，U1-20/38）；未用 IO 保持 NC（28 个 NC 脚之一部分）。"], [1024, 450, "指示灯：D10 电源红（3V3→RL10→LED10_A）、D11 运行绿（PC13→RL11→LED11_A）"], [1024, 434, "按键：K1 SET（PB0=KEY_SET）、K2 RESET/NRST（U1-37）；按下均接地，低有效"], [1024, 418, "J3 仅 3V3/GND（1/2 脚 NC，SWD 用核心板自带 4P）；J4 串口/5V/GND；J5 OLED（I²C）"], [1024, 350, "J4 串口：1=USART2_TX（U1-27/PA2）　2=USART2_RX（U1-28/PA3）　3=GND　4=5V_SEC"], [1024, 334, "J5 OLED：1=3V3　2=GND　3=OLED_SCL（U1-14/PB6）　4=OLED_SDA（U1-15/PB7）"], [1024, 318, "K1 SET：1=KEY_SET（U1-33/PB0）　2=GND；K2 RESET：1=NRST（U1-37）　2=GND"], [1024, 302, "D10 红：3V3 → RL10 1k → LED10_A → GND；D11 绿：PC13 → RL11 1k → LED11_A → GND"], [70, 358, "防倒灌 D14 SS36（SMA，同 D1–D4）：A=5V_SEC、K=5V_MCU；5V_MCU 网={D14-K, U1-18(+5V), C_D1-1}（防 USB 5V 与底板 5V_SEC 互灌）"], [70, 342, "U1 安装：两排 1×20P 2.54mm 排母 H1/H2（塑高 8.5mm，直插，行距 15.24mm）承接 Blue Pill 核心板；核心板自备已有；H1/H2 为 PCB 结构件（非 EDA 器件）"]], "00_Block_Diagram": [[60, 1124, "主电源 24V 隔离宽输出数控电源（0.5–55V / 0–1A / 25W）— 系统框图与图纸封面"], [60, 1104, "Schematic_main_power · 10 页（00–09）· 140 器件 · 75 网络 · 363 引脚连接 · 28 NC 脚 · 电气拓扑同 v1.7 + ECO-010（D14 防倒灌 / 5V_MCU 两处）"], [60, 917, "24V / 5A"], [60, 899, "DC 输入"], [60, 881, "VIN 22–26V"], [225, 917, "输入保护"], [225, 899, "F1 / TVS1 / Q7"], [225, 881, "D12 / RQ7G"], [410, 917, "全桥逆变"], [410, 899, "Q1–Q4 + IR2104×2"], [410, 881, "50 kHz, D=0.5"], [610, 917, "T1 EE30/PC40"], [610, 899, "20:20 + 隔直"], [610, 881, "C_DC"], [795, 926, "全桥整流 D1–D4"], [795, 908, "预充 NTC/Q8"], [795, 890, "L1 / C1"], [795, 872, "Vbus≈21.5V"], [1005, 917, "Boost 65V"], [1005, 899, "可设 30–65V"], [1005, 881, "U6/Q5/L2/D5/C2"], [1205, 917, "Buck 0.5–55V"], [1205, 899, "0–1A / 25W"], [1205, 881, "U5/Q6/L3/D6/C3"], [1400, 917, "F2 PTC"], [1400, 899, "Rsh 0.05Ω"], [1400, 881, "J2 输出"], [60, 196, "版本 v1.8（ECO-010：D14 防倒灌 + U1 排母接口；电气同 v1.7 仅此 2 处）"], [60, 174, "自检统计：140 器件 · 75 网络 · 363 引脚连接 · DRC 0 error（5 warn = 4×ATTRMATCHCODE + 1×CHECKFLOATPIN）· 网表逐网络等价 v1.7 + ECO-010 两处（netlist_diff_v17_v18.json）"], [60, 152, "预览：hardware/eda/main_power_v18/preview/00_Block_Diagram.png … 09_MCU_HMI.png｜版式导读：docs/22-原理图导读v1.7.md｜生成：tools/eda/main_power/gen_main_power.js"]]};
const LINES = {"00_Block_Diagram": [[[50, 1092], [1620, 1092]], [[190, 902], [215, 902]], [[375, 902], [400, 902]], [[575, 902], [600, 902]], [[760, 902], [785, 902]], [[970, 902], [995, 902]], [[1170, 902], [1195, 902]], [[1365, 902], [1390, 902]]]};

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

const GRID = 10;
const mod10 = v => ((Math.round(v) % GRID) + GRID) % GRID;
const norm = s => String(s == null ? '' : s).toUpperCase().replace(/#+$/, '');
const endpointMap = {};
const placedInfo = [];
const pageNamesFinal = pageNames;
const gridReport = { grid: GRID, alignedParts: 0, shiftedParts: 0, partialParts: [], nominal: 'v1.7 hand layout (per-module grid)' };
const staged = [];

// ----- Phase 0: drawing aids (module frames, titles, notes, connector bars) -----
async function addText(idObj, x, y, text, tag) {
  const res = await eda.sch_SourcePrimitiveText.add({ ...idObj, text, x, y });
  if (!res || !res.ok) { report.errors.push({ step: 'text', text: String(text).slice(0, 30), err: res && res.error }); return; }
  report.textCount++;
}
for (const pg of PAGE_NAMES) {
  const idObj = { projectId: proj.uuid, schematicName: sch.name, pageName: pg };
  for (const b of (BOXES[pg] || [])) {
    if (b.w > 0 && b.h > 0) {
      const r = await eda.sch_SourcePrimitiveRectangle.add({ ...idObj, x: b.x, y: b.y, width: b.w, height: b.h });
      if (!r || !r.ok) report.errors.push({ step: 'rect', page: pg, title: b.title, err: r && r.error });
      else report.rectCount++;
    }
    if (b.title) await addText(idObj, b.x + 12, b.y + b.h - 18, b.title);
    (b.notes || []).forEach((n, i) => addText(idObj, b.x + 12, b.y + b.h - 34 - 14 * i, n));
    const nb = (b.bottom || []).length;
    (b.bottom || []).forEach((n, i) => addText(idObj, b.x + 12, b.y + 24 + 14 * (nb - 1 - i), n));
  }
  for (const t of (TEXTS[pg] || [])) await addText(idObj, t[0], t[1], t[2]);
  for (const l of (LINES[pg] || [])) {
    const x1 = Math.min(l[0][0], l[1][0]), x2 = Math.max(l[0][0], l[1][0]);
    const y1 = Math.min(l[0][1], l[1][1]), y2 = Math.max(l[0][1], l[1][1]);
    const w = Math.max(1, x2 - x1), h = Math.max(1, y2 - y1);
    const r = await eda.sch_SourcePrimitiveRectangle.add({ ...idObj, x: x1, y: y1, width: w, height: h });
    if (!r || !r.ok) report.errors.push({ step: 'line', page: pg, err: r && r.error });
    else report.rectCount++;
  }
}

// ----- Phase 1: place, measure, align -----
for (const part of PARTS) {
  const pageName = pageNamesFinal[part.p];
  const identity = { projectId: proj.uuid, schematicName: sch.name, pageName };
  let x = part.x, y = part.y;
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
    partial = true; // mixed pin residues inside the library symbol (Q9)
  }
  if (dx || dy) {
    const up = await eda.sch_SourcePrimitiveComponent.update({ ...identity, primitiveId: pid, x: x + dx, y: y + dy });
    if (!up || !up.ok) {
      report.errors.push({ step: 'gridShift', des: part.d, dx, dy, err: up && up.error });
    } else {
      x += dx; y += dy;
      gridReport.shiftedParts++;
      report.warnings.push('gridShift ' + part.d + ' by ' + dx + ',' + dy + ' (layout not lattice-aligned)');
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
  staged.push({ part, pageName, identity, x, y, pid, pins, dev });
}

// ----- Phase 2: stubs + net flags / net labels from final geometry -----
for (const st of staged) {
  const { part, pageName, identity, x, y, pid, pins, dev } = st;
  const np = NETS[part.d] || {};
  const normNets = {};
  for (const k of Object.keys(np)) normNets[norm(k)] = np[k];
  const stubMap = part.stub || {};
  const forceLabel = new Set((part.forceLabel || []).map(String));
  const bendSet = new Set((part.bend || []).map(String));
  const rotMap = part.flagRot || {};
  const pinLog = [];
  for (const g of pins) {
    const pn = norm(g.pinName), num = String(g.pinNumber);
    const net = normNets[pn] || normNets['#' + num] || normNets[num];
    if (!net) { report.ncPins.push(part.d + '.' + g.pinNumber + '(' + g.pinName + ')'); pinLog.push(g.pinNumber + ':' + g.pinName + '=NC'); continue; }
    const L = Number(stubMap[num] || 20);
    let x2, y2, bent = false;
    if (bendSet.has(num)) {
      // dogleg for top/bottom pins: vertical 30 then horizontal 40 to the right, so the label/flag sits on a horizontal wire end
      const sgn = g.side === 'top' ? 1 : -1;
      x2 = g.x + 40; y2 = g.y + sgn * 30; bent = true;
      const w = await eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[g.x, g.y], [g.x, y2], [x2, y2]] });
      if (!w || !w.ok) { report.errors.push({ step: 'wire-bend', des: part.d, pin: g.pinNumber, err: w && w.error }); continue; }
      report.wireCount++;
    } else {
      let dx = 0, dy = 0;
      if (g.side === 'left') dx = -L; else if (g.side === 'right') dx = L;
      else if (g.side === 'top') dy = L; else if (g.side === 'bottom') dy = -L;
      else { report.errors.push({ step: 'side', des: part.d, pin: g.pinNumber, side: g.side }); continue; }
      x2 = g.x + dx; y2 = g.y + dy;
      const w = await eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[g.x, g.y], [x2, y2]] });
      if (!w || !w.ok) { report.errors.push({ step: 'wire', des: part.d, pin: g.pinNumber, err: w && w.error }); continue; }
      report.wireCount++;
    }
    let how;
    if (FLAG_TYPE[net] && !forceLabel.has(num)) {
      const rotation = Number(rotMap[num] || 0);
      const fl = await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...identity, type: FLAG_TYPE[net], net, x: x2, y: y2, rotation });
      if (!fl || !fl.ok) { report.errors.push({ step: 'netflag', des: part.d, pin: g.pinNumber, net, type: FLAG_TYPE[net], err: fl && fl.error }); continue; }
      report.flagCount++;
      how = 'flag:' + FLAG_TYPE[net] + (rotation ? ':rot' + rotation : '');
    } else {
      const mirror = (g.side === 'left' && !bent);
      const lb = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...identity, net, x: x2, y: y2, rotation: 0, mirror });
      if (!lb || !lb.ok) { report.errors.push({ step: 'label', des: part.d, pin: g.pinNumber, net, err: lb && lb.error }); continue; }
      report.labelCount++;
      how = 'label' + (mirror ? ':m' : '');
    }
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
                 x, y, nominalX: part.x, nominalY: part.y, pid, pins: pinLog };
  placedInfo.push(info);
  report.placed.push({ des: part.d, lcsc: supplier, lib_lcsc: part.id, name: dev.name, mpn: part.mpn || dev.mpn, value: part.v, page: pageName,
                       x, y, nominalX: part.x, nominalY: part.y, pid });
}

// ----- Phase 3: hide long Value/Name text on symbols (display only; properties untouched) -----
for (const st of staged) {
  const { part, identity, pid } = st;
  for (const key of ['Value', 'Name']) {
    try {
      const u = await eda.sch_SourcePrimitiveComponent.updateAttribute({ ...identity, primitiveId: pid, key, valueVisible: false });
      if (u && u.ok) report.attrHidden++;
      else report.warnings.push('attrHide ' + part.d + '.' + key + ':' + JSON.stringify(u && u.error));
    } catch (e) { report.warnings.push('attrHide ' + part.d + '.' + key + ':' + (e && e.message || e)); }
  }
}
report.grid = gridReport;

// ECO-006 E6-04: LCSC sync summary (source = hardware/bom/LCSC_MAP_v1.6.json; unchanged in v1.7)
const lcscSync = { source: 'hardware/bom/LCSC_MAP_v1.6.json', map_version: 'v1.6', total: PARTS.length, matched: 0, replaced_from_lib: 0, placeholder: [], diff: [] };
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
report.layout = { pages: PAGE_NAMES, boxes: Object.values(BOXES).reduce((a, b) => a + b.length, 0), texts: report.textCount, rects: report.rectCount,
                  flagNets: Object.keys(FLAG_TYPE), labels: report.labelCount, flags: report.flagCount, wires: report.wireCount };

// barriers
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: proj.uuid, timeoutMs: 30000 }).catch(e => ({ ok: false, error: String(e) }));
let consistent = null;
try { consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }); } catch (e) { consistent = String(e); }
report.persisted = !!(persisted && persisted.ok);
report.consistent = consistent;
report.errorCount = report.errors.length;
report.collisionCount = report.collisions.length;
return report;
