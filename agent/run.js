// node agent/run.js <name> <session> <action> [channels]
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process')
const [name,session,action,channels='1']=process.argv.slice(2)
const root=path.join(__dirname,'..'), dir=path.join(root,'build',name)
const job=require('./design')(name,+channels)
fs.mkdirSync(dir,{recursive:true})
job.project=process.env.PT_PROJECT||name
job.path=process.env.PT_OPEN
const section=['generate','inspect','extend'].includes(action)?'sch':'pcb'
Object.assign(job,{section,action,lib:require('../hardware/parts.json')})
if(section==='pcb')job.plan=require('./layout')[name]
if(['route','patch'].includes(action))job.copper=require(path.join(dir,'copper.json'))
if(action==='extend'){
 if(name!=='PowerTrace'||+channels!==2)throw Error('Only PowerTrace A to B')
 const base=require('./design')(name,1)
 const source=process.env.PT_SOURCE||path.join(root,'hardware',name)
 const records=require('./records')(path.join(source,'sch/Schematic1/P1.esch2'),'SCH_PAGE')
 job.remove=records.filter(([h,d])=>h.type==='TEXT'&&base.notes.slice(-4).some(([x,y,t])=>x===d.x&&y===d.y&&t===d.value)).map(([h])=>h.id)
 if(job.remove.length!==4)throw Error('Unexpected original notes')
}
const script=path.join(dir,action+'.js')
const read=f=>fs.readFileSync(path.join(__dirname,f+'.js'),'utf8')
fs.writeFileSync(script,'const job='+JSON.stringify(job)+'\n'+read('eda')+'\n'+read(section))
const command=process.env.LCEDA_CLI||'lceda-pro'
const p=cp.spawnSync(command,['invoke','--session',session,'--timeout','150000','--code-file',script],{encoding:'utf8',maxBuffer:64<<20,windowsHide:true})
if(p.error)throw p.error
const result=JSON.parse(p.stdout)
if(!result.ok)throw Error(JSON.stringify(result.error).slice(0,1400))
const out=result.value
for(const k of ['png','shot','gerber','bom','cpl'])if(out[k]){
 fs.writeFileSync(path.join(dir,action+'-'+k),Buffer.from(out[k],'base64'))
 delete out[k]
}
fs.writeFileSync(path.join(dir,action+'.json'),JSON.stringify(out,null,1))
console.log(name,action,JSON.stringify(out).slice(0,300))
