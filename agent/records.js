const fs=require('node:fs')
module.exports=(file,section)=>{
 let found=false,result=[]
 for(let line of fs.readFileSync(file,'utf8').split(/\r?\n/)){
  const i=line.indexOf('||')
  if(i<0)continue
  const head=JSON.parse(line.slice(0,i)),text=line.slice(i+2).replace(/\|$/,'')
  if(head.type==='DOCHEAD')found=JSON.parse(text).docType===section
  if(found&&text)result.push([head,JSON.parse(text)])
 }
 return result
}
