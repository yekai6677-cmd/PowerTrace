// Read-only lceda-pro invocation on the validated Rev F R3.1 copy.
if(!await eda.dmt_Project.waitForReady(undefined,25000))throw Error("Project not ready")
const boards=await eda.dmt_Board.getAllBoardsInfo()
if(boards.length!==1)throw Error("Board count")
const b=boards[0], pages=b.schematic.page, ed=eda.dmt_EditorControl
if(pages.map(p=>p.name).sort().join(",")!=="P1,P2" || !b.pcb?.uuid)throw Error("Unexpected documents")
async function openDoc(uuid) {
 const tab=await ed.openDocument(uuid)
 if(!tab)throw Error("Open document")
 await ed.activateDocument(tab)
 if(!await ed.waitForDocumentReady(tab,25000))throw Error("Document not ready")
}
const checks=[]
for(const page of pages) {
 await openDoc(page.uuid)
 const barrier=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:30000})
 if(!barrier.ok)throw Error("Schematic consistency")
 const diagnostics=await eda.sch_Drc.check(true,false,true)
 if(!Array.isArray(diagnostics))throw Error("No schematic result")
 const scan=await eda.sch_Document.checkComponentOverlaps()
 checks.push({page:page.name,consistent:barrier.ok,diagnostics,scan})
}
const data=JSON.parse(await (await eda.sch_ManufactureData.getNetlistFile()).text())
const sch=Object.fromEntries(Object.values(data.components).map(c=>[c.props.Designator,c]))
if(sch.SW1?.props['Supplier Part']!=='C609822'||sch.D6?.props['Supplier Part']!=='C85378'||sch.J6||sch.J7)throw Error("Not the specified F snapshot")
await openDoc(b.pcb.uuid)
const diff=[],counts={},pcbRefs=[],pinMap=[]
const comp=eda.pcb_PrimitiveComponent
for(const c of await comp.getAll()){
 const r=c.getState_Designator(), pins=await comp.getAllPinsByPrimitiveId(c.getState_PrimitiveId())
 pcbRefs.push(r)
 for(const pad of pins){
  const n=pad.getState_PadNumber(), pcb=pad.getState_Net()||""
  const info=sch[r]?.pinInfoMap?.[n]
  const matching=info?(info.net||""):null
  const row=[r,n,matching,pcb]
  pinMap.push(row)
  if(matching!==pcb)diff.push(row)
  if(pcb)counts[pcb]=(counts[pcb]||0)+1
 }
 if(pins.length!==Object.keys(sch[r]?.pinInfoMap||{}).length)diff.push([r,"count"])
}
for(const r of Object.keys(sch))if(!pcbRefs.includes(r))diff.push([r,"missing"])
const drc=await eda.pcb_Drc.checkDetailed({includeGroups:true})
const ratlines=await eda.pcb_Document.getRatlines()
if(!drc.state||typeof ratlines.total!=="number")throw Error("Missing PCB result")
// This only queries local support. Do not submit a design to a fabricator.
const dfmAvailability=typeof eda.pcb_Dfm?.getDfmAvailability==='function'
 ? await eda.pcb_Dfm.getDfmAvailability()
 : {available:false,reason:"API unavailable",buildType:"unknown"}
return {dfmAvailability,checks,schematicCount:Object.keys(sch).length,pcbCount:pcbRefs.length,pinMap,diff,netCount:Object.keys(counts).length,drc,ratlines}
