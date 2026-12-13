// Runs inside lceda-pro invoke. 'job' contains only design data.
if(!await eda.dmt_Project.waitForReady(undefined,25000))throw Error('Project failed to open')
const project=await eda.dmt_Project.getCurrentProjectInfo()
const board=(await eda.dmt_Board.getAllBoardsInfo())?.[0]
if(!board)throw Error('Board missing in '+project?.name)
const page=board.schematic.page[0],id={projectId:project.uuid,schematicName:board.schematic.name,pageName:page.name}
if(!project || project.name.split('/').pop()!==job.project)throw Error('Expected '+job.name+', got '+project?.name)
const check=async q=>{const r=await q;if(!r.ok)throw Error(JSON.stringify(r));return r.value}
async function open(uuid){
 const tab=await eda.dmt_EditorControl.openDocument(uuid)||uuid+'@'+project.uuid
 await eda.dmt_EditorControl.activateDocument(tab)
 if(!await eda.dmt_EditorControl.waitForDocumentReady(tab,10000))throw Error('Tab not ready')
 return tab
}
async function sync(){
 await check(eda.sch_SourceDocument.waitForPersistReady({projectId:project.uuid}))
 const s=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:30000})
 if(!s.ok)throw Error(JSON.stringify(s))
}
const b64=file=>new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(file)})
const tab=await open(job.section==='sch'?page.uuid:board.pcb.uuid)
