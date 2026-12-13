const pcb=eda.pcb_Document,comp=eda.pcb_PrimitiveComponent
if(['import','append'].includes(job.action)){
 if(job.action==='import'&&(await comp.getAll()).length)throw Error('not empty')
 if(!await pcb.importChanges(undefined,true))throw Error('import')
}
if(['place','expand'].includes(job.action)){
 const {layout,w,h}=job.plan
 const targets=await comp.getAll()
 if(targets.length!==Object.keys(job.parts).length)throw Error('part count')
 for(const c of targets){
  const ref=c.getState_Designator(),uid=c.getState_PrimitiveId()
  if(job.action==='expand'&&!['J5','R9','R10','D3','C10'].includes(ref))continue
  const [x,y,rotation,ax,ay,ar=0]=layout[ref]
  if(!await comp.modify(uid,{x,y,rotation}))throw Error(ref)
  const label=(await eda.pcb_PrimitiveAttribute.getAll(uid)).find(a=>a.getState_Key()==='Designator')
  if(!label||!await eda.pcb_PrimitiveAttribute.modify(label.getState_PrimitiveId(),{x:ax,y:ay,rotation:ar,fontSize:30,lineWidth:6,alignMode:5}))throw Error('label '+ref)
 }
 if(job.action==='place'&&!(await eda.pcb_PrimitivePolyline.getAll(undefined,11)).length){
  const outline=eda.pcb_MathPolygon.createPolygon(['R',0,h,w,h,0,70])
  if(!await eda.pcb_PrimitivePolyline.create('',11,outline,5,false))throw Error('outline')
 }
}
if(['route','patch'].includes(job.action)){
 const {w,h}=job.plan
 if(job.action==='route'&&((await eda.pcb_PrimitiveLine.getAll()).length||(await eda.pcb_PrimitiveVia.getAll()).length))throw Error('existing wiring')
 for(const line of job.copper.lines)if(!await eda.pcb_PrimitiveLine.create(...line))throw Error('line '+line)
 for(const via of job.copper.vias)if(!await eda.pcb_PrimitiveVia.create(...via))throw Error('via '+via)
 if(!(await eda.pcb_PrimitivePour.getAll('GND',2)).length){
  const shape=eda.pcb_MathPolygon.createPolygon(['R',0,h,w,h,0,70])
  if(!await eda.pcb_PrimitivePour.create('GND',2,shape,'solid',false,'GND_B',0,10,false))throw Error('pour')
 }
 await eda.pcb_PrimitivePour.rebuildAllCopperRegions()
}
if(['print','mark'].includes(job.action)){
 const items=job.action==='print'?job.plan.silk:job.plan.extra
 for(const [x,y,str,size,line,layer=3] of items)
  if(!await eda.pcb_PrimitiveString.create(layer,x,y,str,'default',size,line,5,0,false,0,false,false)) throw Error(str)
}
if(!await pcb.save())throw Error('save')
if(job.action!=='import')await pcb.zoomToBoardOutline()
await pcb.startCalculatingRatline()
const drc=await eda.pcb_Drc.checkDetailed({includeGroups:true}),rat=await pcb.getRatlines()
const exports={}
if(job.action==='export'){
 if(drc.state!=='passed'||rat.total)throw Error('DRC or ratlines')
 const m=eda.pcb_ManufactureData
 exports.gerber=await b64(await m.getGerberFile(job.name,false,'mm'))
 exports.bom=await b64(await m.getBomFile('BOM','csv'))
 exports.cpl=await b64(await m.getPickAndPlaceFile('PickPlace','csv','mm'))
}
if(job.action==='preview'){
 const pr=await eda.dmt_EditorControl.openPcb2DPreview(tab)
 if(!await eda.dmt_EditorControl.waitForDocumentReady(pr,15000))throw Error('preview')
 exports.shot=await b64(await eda.dmt_EditorControl.getCurrentRenderedAreaImage(pr))
 await eda.dmt_EditorControl.closeDocument(pr)
 return exports
}
const data={}
for(const c of await eda.pcb_PrimitiveComponent.getAll()){
 const ref=c.getState_Designator(),uid=c.getState_PrimitiveId()
 const pins=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(uid)
 const attrs=(await eda.pcb_PrimitiveAttribute.getAll(uid)).filter(a=>a.getState_ValueVisible()).map(a=>[a.getState_Key(),a.getState_Value(),a.getState_PrimitiveId(),a.getState_FontFamily()])
 data[ref]={uid,x:c.getState_X(),y:c.getState_Y(),angle:c.getState_Rotation(),attrs,pads:pins.map(p=>[p.getState_PadNumber(),p.getState_Net(),p.getState_X(),p.getState_Y(),p.getState_Pad(),p.getState_Rotation(),p.getState_Layer(),p.getState_Hole()])}
}
return {state:drc.state,errors:drc.totalCount,open:rat.total,drc,rat,...exports,count:Object.keys(data).length,nets:await eda.pcb_Net.getAllNetsName(),data}
