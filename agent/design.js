// Coordinates are schematic units. Net names are shared with PCB and firmware tests.
function design(name, channels=1) {
 const main=name==='PowerTrace'
 if(!main && name!=='FaultBox') throw Error(name)
 const parts={}, boxes=[], notes=[]
 function add(ref,sku,x,y,nets) {
   if(parts[ref])throw Error('duplicate '+ref)
   if(typeof nets==='string')nets=Object.fromEntries(nets.split(' ').map((n,i)=>[i+1,n]))
   parts[ref]={sku:'C'+sku,x,y,nets}
 }
 function box(x,y,w,h,title){boxes.push([x,y,w,h]);notes.push([x+10,y+h-16,title])}
 const v='V33', g='GND'
 if(main){
  box(35,590,405,205,'01     USB-C    /    5 V + UART')
  add('J1',165948,140,680,{A1B12:g,B1A12:g,A4B9:'VBUS',B4A9:'VBUS',A5:'CC1',B5:'CC2',B7:'DN',A7:'DN',A6:'DP',B6:'DP',1:g,2:g,3:g,4:g})
  add('U2',2687116,325,705,'DP GND DN DN VBUS DP')
  add('U3',2977777,325,625,'DP DN GND - V33 RX TX V33')
  box(35,390,405,190,'02     ME6211    /    3.3 V')
  add('R1',23186,110,515,'CC1 GND')
  add('R2',23186,110,455,'CC2 GND')
  add('U1',82942,310,510,'VBUS GND VBUS - V33')
  add('C1',15849,255,430,'VBUS GND')
  add('C2',15849,380,430,'V33 GND')
  box(35,200,405,180,'03     0–12 V    /    4.3 : 1    /    共地输入')
  function input(ch,y){
   const a=ch===1, n='AN'+ch
   add(a?'J4':'J5',124375,115,y,'IN'+ch+' GND')
   add(a?'R7':'R9',4216,205,y,'IN'+ch+' '+n)
   add(a?'R8':'R10',25804,325,y,n+' GND')
   add(a?'C9':'C10',1588,210,y-70,n+' GND')
   add(a?'D2':'D3',266597,350,a?y-75:y-50,{1:g,2:v,3:n})
  }
  input(1,320)
  box(35,45,405,145,channels===2?'06     CH2     /     电源端同步对照':'06     PowerTrace    /    单通道记录仪')
  if(channels===2)input(2,140)
  else notes.push([50,133,'J4    1 = IN1      2 = GND       先接地线，测量时保持供电。'],[50,105,'J3    OLED 3.3 V     GND  /  V33  /  SCL  /  SDA'],[50,77,'ADC     10 kS/s     |     20 ms PRE     +     80 ms POST'])
  box(450,200,342,595,'04     STM32G030C8T6    /    ADC + DMA')
  add('U4',529329,620,495,{4:v,5:v,6:v,7:g,10:'NRST',11:'AN1',...(channels===2?{12:'AN2'}:{}),15:'CS',16:'SCK',17:'MISO',18:'MOSI',28:'LED',29:'TX',32:'RX',35:'DIO',36:'CLK',45:'SCL',46:'SDA'})
  box(802,200,338,595,'05     SWD    /    OLED    /    SPI NOR')
  add('J2',124379,905,715,'V33 DIO CLK NRST GND')
  add('J3',124378,1060,715,'GND V33 SCL SDA')
  add('R3',25804,875,640,'NRST V33')
  add('C6',14663,1050,640,'NRST GND')
  add('R4',23186,875,580,'SCL V33')
  add('R5',23186,1050,580,'SDA V33')
  add('U5',179173,970,500,'CS MISO V33 GND MOSI SCK V33 V33')
  add('R6',21190,875,430,'LED ACT')
  add('D1',72037,1040,438,'ACT GND')
  for(const [i,x,y] of [[3,875,360],[4,1050,360],[5,875,300],[7,1050,300],[8,875,240]])add('C'+i,i===5?15849:14663,x,y,'V33 GND')
  add('R11',25804,1050,240,'CS V33')
 }else{
  box(35,550,400,245,'01     USB-C    /    5 V')
  add('J1',283540,140,690,{0:g,1:g,2:'VBUS',3:'CC1',4:'CC2',5:'VBUS',6:g})
  add('R1',23186,340,725,'CC1 GND')
  add('R2',23186,340,655,'CC2 GND')
  add('C1',15849,125,590,'VBUS GND')
  add('C2',15849,330,590,'V33 GND')
  box(445,550,690,245,'02     STM32G030F6P6    /    16 MHz HSI')
  add('U1',82942,580,690,'VBUS GND VBUS - V33')
  add('U2',724040,930,680,{4:v,5:g,6:'NRST',7:'K1',8:'K2',9:'K3',10:'K4',11:'K5',12:'LED',13:'GA',14:'GB',18:'DIO',19:'CLK'})
  add('R3',25804,550,590,'NRST V33')
  add('C3',14663,755,590,'V33 GND')
  add('C4',14663,970,590,'NRST GND')
  box(35,200,400,340,'03     控制面板    /    按下接地')
  for(let i=0;i<5;i++)add('K'+(i+1),318884,i%2?325:130,465-95*Math.floor(i/2),{1:'K'+(i+1),4:g})
  add('J2',124379,345,275,'V33 DIO CLK NRST GND')
  box(445,200,690,340,'04     测试输出    /    不可带负载')
  add('R4',22775,540,455,'VBUS OUT')
  add('R5',23193,760,455,'OUT DA')
  add('R6',8218,970,455,'OUT DB')
  add('Q1',20917,770,360,'GA GND DA')
  add('Q2',20917,980,360,'GB GND DB')
  add('R7',25803,760,260,'GA GND')
  add('R8',25803,970,260,'GB GND')
  add('R9',21190,545,335,'LED ACT')
  add('D1',72037,545,268,'ACT GND')
  add('J3',124375,1090,360,'OUT GND')
  box(35,45,400,140,'05     FaultBox    /    只接高阻输入和万用表')
  notes.push([45,133,'K1   复位至正常输出      K2   5 ms      K3   20 ms'],[45,105,'K4   3 s 或按住维持      K5   100 次混合测试'],[45,77,'J3   1 = OUT    2 = GND     电压跟随 USB 实际电压'])
 }
 return {name,parts,boxes,notes,channels:main?channels:0}
}
module.exports=design
