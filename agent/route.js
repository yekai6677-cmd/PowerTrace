// Two-layer lattice router. Uses the pad geometry actually imported by EDA.
// Rerun DRC in the native application after every layout change.
const fs=require('node:fs'),path=require('node:path')
const [name,mode='place']=process.argv.slice(2)
const folder=path.join(__dirname,'..','build',name)
const {data}=require(path.join(folder,mode+'.json'))
const {w,h}=require('./layout')[name]
const pitch=2.5,cols=Math.floor(w/pitch),rows=Math.floor(h/pitch),L=cols*rows
const X=i=>i%cols,Y=i=>Math.floor(i%L/cols),Z=i=>+(i>=L)
const at=(x,y,z=0)=>Math.round(x/pitch)+Math.round(y/pitch)*cols+z*L
const nets={},pads=[],copper=[],lines=[],vias=[]
// Native import order can differ by session. Preserve the original traversal order.
const sequence=require('../hardware/pad-order.json')[name]
const sorted=Object.entries(data).sort(([a],[b])=>sequence.indexOf(a)-sequence.indexOf(b))
for(const [ref,p] of sorted)for(let [pin,net,x,y,shape,angle,layer] of p.pads){
 let [kind,a,b]=shape
 if(kind==='POLYGON'){
  let v=a.filter(Number.isFinite)
  const size=k=>{const t=v.filter((_,i)=>i%2===k);return Math.max(...t)-Math.min(...t)}
  a=size(0);b=size(1)
 }else if(angle%180)[a,b]=[b,a]
 if(!(a>0&&b>0))throw Error('pad '+ref+pin)
 const pad={ref,pin,net,x,y,a:a/2,b:b/2,both:layer===12,i:at(x,y)}
 pads.push(pad)
 if(net)(nets[net]??=[]).push(pad)
}
// Two non-plated locator holes, encoded as FILL on multilayer in TYPE-C-31-M-12.
if(name==='PowerTrace')for(let d of [-1,1])pads.push({x:data.J1.x+d*114.17,y:data.J1.y+47.465,a:14.5,b:14.5,both:true})
const walls=new Uint8Array(L*2),holes=new Uint8Array(L)
const parent=new Int32Array(L*2),cost=new Float32Array(L*2),goal=new Uint8Array(L*2)
const steps=[1,-1,cols,-cols,cols-1,cols+1,-cols-1,-cols+1]
function mark(x,y,rx,ry,r,layer,via=false){
 const x0=Math.max(0,Math.floor((x-rx-r)/pitch)),x1=Math.min(cols-1,Math.ceil((x+rx+r)/pitch))
 const y0=Math.max(0,Math.floor((y-ry-r)/pitch)),y1=Math.min(rows-1,Math.ceil((y+ry+r)/pitch))
 for(let j=y0;j<=y1;j++)for(let i=x0;i<=x1;i++){
  const dx=Math.max(0,Math.abs(i*pitch-x)-rx),dy=Math.max(0,Math.abs(j*pitch-y)-ry)
  if(dx*dx+dy*dy<r*r){
   const k=j*cols+i
   if(via)holes[k]=1
   else{if(layer!==2)walls[k]=1;if(layer!==1)walls[k+L]=1}
  }
 }
}
function obstacles(net,width){
 walls.fill(0);holes.fill(0)
 for(const {x,y,a,b,both,net:n} of pads){
  if(n!==net)mark(x,y,a,b,6.7+width/2,both?0:1)
  mark(x,y,a,b,20,0,true)
 }
 for(const {i,r,n} of copper){
  if(n===net)continue
  mark(X(i)*pitch,Y(i)*pitch,0,0,r+width/2+6.7,1+Z(i))
  mark(X(i)*pitch,Y(i)*pitch,0,0,r+20,0,true)
 }
 for(const [n,x,y] of vias){
  if(n!==net)mark(x,y,0,0,20+width/2,0)
  mark(x,y,0,0,33,0,true)
 }
}
function distance(i,j){
 const dx=Math.abs(X(i)-X(j)),dy=Math.abs(Y(i)-Y(j))
 return Math.max(dx,dy)+0.414*Math.min(dx,dy)
}
function connect(p,tree,target,ground=false){
 goal.fill(0);cost.fill(Infinity)
 for(const i of tree)goal[i]=1
 let q=[]
 function push(i,g,prev){
  if(g>=cost[i]-0.001||walls[i])return
  cost[i]=g;parent[i]=prev
  const k=[i,g+(ground?0:1.13*distance(i,target)),g]
  let a=q.length
  while(a>0&&q[(a-1)>>1][1]>k[1]){q[a]=q[(a-1)>>1];a=(a-1)>>1}
  q[a]=k
 }
 push(p.i,0,-1)
 if(p.both)push(p.i+L,0,-1)
 while(q.length){
  const [i,,g]=q[0],last=q.pop()
  if(q.length){
   let a=0
   while(a*2+1<q.length){
    let b=a*2+1
    if(b+1<q.length&&q[b+1][1]<q[b][1])b++
    if(q[b][1]>=last[1])break
    q[a]=q[b];a=b
   }
   q[a]=last
  }
  if(cost[i]+0.001<g)continue
  if(goal[i]||(ground&&i>=L)){
   const chain=[]
   for(let j=i;j!==-1;j=parent[j])chain.push(j)
   return chain.reverse()
  }
  if(X(i)<9||Y(i)<9||X(i)>cols-9||Y(i)>rows-9)continue
  for(let d=0;d<8;d++){
   const s=steps[d],bend=parent[i]===-1||i-parent[i]===s?0:3.2
   push(i+s,g+(d<4?1:1.414)*(Z(i)?1.14:1)+bend,i)
  }
  if(!holes[i%L]&&X(i)>13&&Y(i)>13&&X(i)<cols-13&&Y(i)<rows-13)
    push(Z(i)?i-L:i+L,g+(ground?24:nets.DN?.includes(p)?18:90),i)
 }
 throw Error('unrouted '+p.net+' '+p.ref+'.'+p.pin)
}
function record(n,width,chain){
 for(let i of chain)copper.push({i,r:width/2,n})
 for(let j=1;j<chain.length;){
  const a=chain[j-1],d=chain[j]-a
  while(chain[j+1]-chain[j]===d)j++
  const b=chain[j++]
  if(Z(a)!==Z(b)){
   const x=X(a)*pitch,y=Y(a)*pitch
   vias.push([n,x,y,12,26]);mark(x,y,0,0,33,0,true)
  }else lines.push([n,1+Z(a),X(a)*pitch,Y(a)*pitch,X(b)*pitch,Y(b)*pitch,width])
 }
}
function route(n){
 const wait=nets[n].slice(),ground=n==='GND',width=n==='VBUS'?12:n==='V33'||ground?10:8
 obstacles(n,width)
 let tree=[]
 const add=p=>{tree.push(p.i);if(p.both)tree.push(p.i+L)}
 if(ground){
  for(let k=wait.length-1;k>=0;k--)if(wait[k].both)add(wait.splice(k,1)[0])
 }else add(wait.shift())
 while(wait.length){
  let best=Infinity,k=0,target
  for(let i=0;i<wait.length;i++)for(let j of tree){
   let d=distance(wait[i].i,j)
   if(d<best){best=d;k=i;target=j}
  }
  const p=wait.splice(k,1)[0],chain=connect(p,tree,target,ground)
  record(n,width,chain);tree.push(...chain);add(p)
 }
}
const first=['DP','DN','CC1','CC2','AN1','AN2','IN1','IN2','MISO','SCK','CS','MOSI','VBUS','V33','NRST','TX','RX']
if(name==='PowerTrace')first.splice(4,0,'GND','RX','TX')
const order=[...new Set(first.concat(Object.keys(nets).filter(n=>n!=='GND'),'GND'))]
let originalVias=0
if(mode==='expand'){
 const source=process.env.PT_SOURCE||path.join(__dirname,'..','hardware',name)
 const old=require('./records')(path.join(source,'pcb/PCB1.epcb2'),'PCB')
 for(const [h,d] of old){
  if(h.type==='LINE'){
   const a=at(d.startX,d.startY,d.layerId-1),b=at(d.endX,d.endY,d.layerId-1)
   const count=Math.max(1,Math.abs(X(a)-X(b)),Math.abs(Y(a)-Y(b)))
   for(let k=0;k<=count;k++)copper.push({i:Math.round(a+(b-a)*k/count),r:d.width/2,n:d.netName})
  }else if(h.type==='VIA')vias.push([d.netName,d.centerX,d.centerY,d.holeDiameter,d.viaDiameter])
 }
 originalVias=vias.length
 if(!originalVias)throw Error('Expected routed V1')
 route('AN2');route('IN2')
 for(const net of ['GND','V33']){
  const add=new Set(['J5','R9','R10','C10','D3'])
  const tree=nets[net].filter(p=>!add.has(p.ref)).map(p=>p.i)
  for(const p of nets[net].filter(p=>add.has(p.ref)&&!p.both)){
   obstacles(net,10)
   const nearest=tree.reduce((a,b)=>distance(a,p.i)<distance(b,p.i)?a:b)
   const way=connect(p,tree,nearest,net==='GND')
   record(net,10,way)
   tree.push(...way)
  }
 }
 vias.splice(0,originalVias)
}else for(let n of order)if(nets[n])route(n)
// Narrow the VBUS escape between alignment holes to 10 mil.
if(name==='PowerTrace')for(const l of lines)if(l[0]==='VBUS'&&l[1]===1&&Math.min(l[2],l[4])<500)l[6]=10
console.log(name,lines.length,'segments,',vias.length,'vias')
fs.writeFileSync(path.join(folder,'copper.json'),JSON.stringify({lines,vias}))
