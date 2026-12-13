// Compare native object identity, including the complete geometry of existing copper.
const assert=require('node:assert/strict'),fs=require('node:fs')
const read=b=>require('../agent/records')((b&&process.argv[2]?process.argv[2]:__dirname+'/../hardware/PowerTrace'+b)+'/pcb/PCB1.epcb2','PCB')
const a=read(''),b=read('-B')
function locked(section){
 const from=a.filter(([h])=>h.type===section)
 const to=new Map(b.filter(([h])=>h.type===section).map(([h,d])=>[h.id,d]))
 const changes=[]
 for(const [h,d] of from){
  if(section==='PAD_NET'&&d.padNet!==to.get(h.id)?.padNet){
   assert.equal(JSON.parse(h.id)[2],'12')
   assert.equal(d.padNet,'')
   assert.equal(to.get(h.id).padNet,'AN2')
   changes.push(h.id)
  }else assert.deepEqual(to.get(h.id),d,h.id)
 }
 if(section==='PAD_NET')assert.equal(changes.length,1)
 return {original:from.length,added:to.size-from.length,changed:changes}
}
const report=Object.fromEntries(['COMPONENT','POLY','VIA','LINE','PAD_NET','STRING'].map(t=>[t,locked(t)]))
assert.equal(report.COMPONENT.original,29)
assert.equal(report.COMPONENT.added,5)
assert.equal(report.POLY.original,1)
assert.equal(report.POLY.added,0)
for(const b of ['PowerTrace','PowerTrace-B','FaultBox']){
 const folder=__dirname+'/../fabrication/'+b+'/'
 const v=JSON.parse(fs.readFileSync(folder+'verification.json'))
 for(const [f,hash] of Object.entries(v.sha256))
  assert.equal(require('node:crypto').createHash('sha256').update(fs.readFileSync(folder+f)).digest('hex'),hash)
 assert.equal(v.drc.state,'passed')
 assert.equal(v.ratlines,0)
 assert.deepEqual(v.schematic,[])
}
console.log(JSON.stringify(report,null,2))
