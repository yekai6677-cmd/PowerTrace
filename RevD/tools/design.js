// Overlay on PowerTrace Rev C. Keep U4, U7 pin mappings and HAL binaries unchanged.
const p=require('../../agent/design')('PowerTrace',2).parts
const f=require('../../agent/design')('FaultBox').parts
for(let [r,k] of Object.entries({R7:'C705768',R8:'C95204',R9:'C705768',R10:'C95204'}))p[r].sku=k
const rename={U1:'U6',U2:'U7',J2:'J8',J3:'J7',D1:'D4',C1:'C11',C2:'C12',C3:'C13',C4:'C14',R3:'R12',R4:'R13',R5:'R14',R6:'R15',R7:'R16',R8:'R17',R9:'R18'}
const nets={V33:'F33',DIO:'FDIO',CLK:'FCLK',NRST:'FRST',LED:'FLED',ACT:'FACT'}
const second={}
for(let [r,c] of Object.entries(f)){
 if(['J1','R1','R2'].includes(r))continue
 let sku=({R4:'C122970',R5:'C861453',R6:'C861216'})[r]||c.sku
 let [x,y]=({U1:[160,695],C1:[105,595],C2:[315,595],C3:[535,680],C4:[685,580],R3:[495,580],J2:[330,275],J3:[1095,385]})[r]||[c.x,c.y]
 second[rename[r]||r]={sku,x,y,nets:Object.fromEntries(Object.entries(c.nets).map(([pin,n])=>[pin,nets[n]||n])),old:r}
}
second.J6={sku:'C124378',x:150,y:110,nets:{1:'IN1',2:'OUT',3:'OUT',4:'IN2'}}
second.J9={sku:'C124375',x:330,y:110,nets:{1:'DB',2:'GND'}}
const boxes=[[35,545,375,250],[420,545,720,250],[35,200,375,335],[420,200,720,335],[35,45,400,145]]
const notes=[[90,772,'07    VBUS   /   独立稳压 · F33'],[620,772,'08    FaultBox     /     STM32G030F6P6'],[100,515,'09    按键    /    J8   SWD-B'],[615,515,'10    OUT   /   0.1%    ·    仅接高阻输入'],[55,162,'11    J6   双路回送'],[245,162,'J9    低档保持'],[490,735,'C13    /   MCU 去耦'],[470,625,'复位滤波    /    FRST'],[725,300,'5 ms / HOLD'],[945,300,'20 ms'],[285,690,'5 V    →    F33']]
module.exports={p,second,parts:{...p,...second},boxes,notes}
