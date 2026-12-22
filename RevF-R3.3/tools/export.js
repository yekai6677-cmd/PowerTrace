// R3.3: rebuild and SAVE only on a disposable, patched copy.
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
await openDoc(b.pcb.uuid)
const job={name:"PowerTrace"}
const b64=file=>new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(file)})
const poured=await eda.pcb_PrimitivePour.rebuildAllCopperRegions()
if(!(await eda.pcb_Document.save()))throw Error("Save failed")
const pcb=eda.pcb_Document
await pcb.zoomToBoardOutline()
const data={}
for(const c of await eda.pcb_PrimitiveComponent.getAll()){
 const ref=c.getState_Designator(),uid=c.getState_PrimitiveId()
 const pins=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(uid)
 const attrs=(await eda.pcb_PrimitiveAttribute.getAll(uid)).filter(a=>a.getState_Key()==='Designator').map(a=>[a.getState_Key(),a.getState_Value(),a.getState_PrimitiveId(),a.getState_ValueVisible(),a.getState_X(),a.getState_Y(),a.getState_FontSize(),a.getState_Rotation()])
 data[ref]={uid,x:c.getState_X(),y:c.getState_Y(),angle:c.getState_Rotation(),attrs,pads:pins.map(p=>[p.getState_PadNumber(),p.getState_Net(),p.getState_X(),p.getState_Y(),p.getState_Pad(),p.getState_Rotation(),p.getState_Layer(),p.getState_Hole()])}
}

await pcb.startCalculatingRatline()
const drc=await eda.pcb_Drc.checkDetailed({includeGroups:true}),rat=await pcb.getRatlines()
const raw=await eda.pcb_Drc.check(true,false,true)
const filled=(await eda.pcb_PrimitivePoured.getAll()).length
const res={state:drc.state,errors:drc.totalCount,open:rat.total,filled,groups:drc.groups,raw,drc,rat,data}
if(drc.state!=='passed'||rat.total||!filled)return res
const m=eda.pcb_ManufactureData
res.gerber=await b64(await m.getGerberFile(job.name,false,'mm'))
res.bom=await b64(await m.getBomFile('BOM','csv'))
res.cpl=await b64(await m.getPickAndPlaceFile('PickPlace','csv','mm'))
res.epro=await b64(await eda.sys_FileManager.getProjectFile(job.name,undefined,'epro'))
return res
