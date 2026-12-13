const C=eda.sch_SourcePrimitiveComponent, P=eda.sch_SourcePin
async function wire(pin,net){
 const {x,y,side}=pin
 const [dx,dy]={left:[job.name==='PowerTrace'&&x===105&&y>600?-60:-35,0],right:[35,0],top:[0,x===350&&y===120?10:20],bottom:[0,-20]}[side]
 return check(eda.sch_SourcePrimitiveWire.add({...id,line:[x,y,x+dx,y+dy],net}))
}
if(job.action==='extend'){
 if((await C.get({...id,designator:'J5'})).ok)throw Error('Input already present')
 const {primitiveId}=await check(C.get({...id,designator:'U4'}))
 const pin=(await check(P.getGeometry({...id,primitiveId}))).find(p=>p.pinNumber==='12'&&p.pinName==='PA1')
 if(!pin)throw Error('PA1 missing')
 const netlist=JSON.parse(await (await eda.sch_ManufactureData.getNetlistFile()).text())
 const mcu=Object.values(netlist.components).find(v=>v.props.Designator==='U4')
 if(mcu.pinInfoMap['12'].net||mcu.props['Supplier Part']!=='C529329')throw Error('PA1 occupied or different MCU')
 await check(P.setNoConnect({...id,primitiveId,pinId:pin.pinId,noConnect:false}))
 await wire(pin,'AN2')
 for(const primitiveId of job.remove)await check(eda.sch_SourcePrimitiveText.remove({...id,primitiveId}))
 job.parts=Object.fromEntries(Object.entries(job.parts).filter(([r])=>['R9','R10','D3','J5','C10'].includes(r)))
 job.boxes=[]
 job.notes=job.notes.slice(-1)
}
if(['generate','extend'].includes(job.action)){
 if(job.action==='generate'&&(await C.get({...id,designator:'J1'})).ok)throw Error('Use a fresh project')
 for(const [designator,{sku,x,y,nets}] of Object.entries(job.parts)){
  const {name,libraryUuid,value}=job.lib[sku]
  const {primitiveId}=await check(C.add({...id,libraryUuid,name,x,y,designator,...(sku==='C2977777'?{properties:{Name:'CH340N'}}:value?{properties:{Name:'={Value}'}}:{})}))
  const pins=await check(P.getGeometry({...id,primitiveId}))
  if(!pins.length)throw Error('missing pins '+designator)
  for(const pin of pins){
   const net=nets[pin.pinNumber]
   if(net&&net!=='-')await wire(pin,net)
   else await check(P.setNoConnect({...id,primitiveId,pinId:pin.pinId}))
  }
  if(designator[0]==='C')await check(C.updateAttribute({...id,primitiveId,key:'Name',valueVisible:true,x:x-12,y:y-16}))
 }
 for(const [x,y,width,height] of job.boxes)await check(eda.sch_SourcePrimitiveRectangle.add({...id,x,y,width,height}))
 for(const [x,y,text] of job.notes)await check(eda.sch_SourcePrimitiveText.add({...id,x,y,text}))
}
await sync()
const saved=await eda.sch_Document.save()
await sync()
const drc=await eda.sch_Drc.check(true,false,true)
const overlaps=await eda.sch_Document.checkComponentOverlaps()
const file=await eda.sch_ManufactureData.getNetlistFile()
const png=await eda.sch_ManufactureData.getPngFile(job.name,{width:3200})
return {saved,drc,overlaps,netlist:await file.text(),png:await b64(png)}
