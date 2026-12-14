if(!await eda.dmt_Project.waitForReady(undefined,25000))throw Error("Project not ready");
const boards=await eda.dmt_Board.getAllBoardsInfo();
if(boards.length!==1)throw Error("Board count");
const b=boards[0],pages=b.schematic.page;
if(pages.map(p=>p.name).sort().join(",")!=="P1,P2"||!b.pcb?.uuid)throw Error("Unexpected project structure");
const ed=eda.dmt_EditorControl;
async function openDoc(uuid){
 const tab=await ed.openDocument(uuid);
 if(!tab)throw Error("Open document");
 await ed.activateDocument(tab);
 if(!await ed.waitForDocumentReady(tab,25000))throw Error("Document not ready");
}
let checks=[];
for(const page of pages){
 await openDoc(page.uuid);
 const barrier=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:30000});
 if(!barrier.ok)throw Error("Schematic consistency");
 const errors=await eda.sch_Drc.check(true,false,true);
 if(!Array.isArray(errors))throw Error("No schematic result");
 checks.push({page:page.name,consistent:barrier.ok,diagnostics:errors});
}
await openDoc(b.pcb.uuid);
const drc=await eda.pcb_Drc.checkDetailed({includeGroups:true});
const ratlines=await eda.pcb_Document.getRatlines();
if(!drc.state||typeof ratlines.total!=="number")throw Error("No PCB result");
return {checks,drc,ratlines};