"""Small, deterministic Chinese intent adapter for the PowerTrace product family."""
from pathlib import Path
import sys,re,os,subprocess,json,argparse
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.stdout.reconfigure(encoding='utf8')
def design(name,ch):
    code=f"JSON.stringify(require('./agent/design')('{name}',{ch}).parts)"
    return json.loads(subprocess.check_output(['node','-p',code]))
def plan(text):
    normalized=re.sub(r'\s+','',text.lower())
    reasons=[]
    if re.search(r'(移动|挪动|调整|更换|换掉|取消|删除|改变|改小|缩小|加宽|重新布局)(原有|原来|原|旧)?(的)?(板框|安装孔|接口|usb|type-c|j[1-4]|探头|主控|swd|屏幕|ch1)',normalized):
        reasons.append('板框、原接口和 CH1 已锁定')
    if re.search('市电|交流|高压|负压|隔离测量|锂电池充电',normalized):reasons.append('仅支持共地直流 0–12 V')
    if re.search('三路|四路|[3-9]路|[3-9]通道|电流采样|电流测量',normalized):reasons.append('本版只有两路电压输入模板')
    if any(float(x)>12 for x in re.findall(r'(\d+(?:\.\d+)?)v',normalized)):reasons.append('量程超过 12 V')
    if any(x!='10' for x in re.findall(r'(\d+)k(?:s/s|hz)',normalized)):reasons.append('采样率固定为每通道 10 kS/s')
    second=bool(re.search('双路|双通道|第二路|增加一路|新增一路|再加一路|两路|2路|2通道|ch2',normalized))
    fault=bool(re.search('故障源|故障盒|faultbox|跌落源',normalized))
    if not second and not fault and not re.search('powertrace|记录|跌落|供电|复位|电压',normalized):
        reasons.append('需要明确记录仪、增设第二路或故障源')
    if reasons:return dict(status='blocked',reasons=reasons,wish=text)
    if second and fault:return dict(status='blocked',reasons=['一次生成一个工程，请分别提交主机和故障源需求'],wish=text)
    ch=2 if second else 1
    name='FaultBox' if fault else 'PowerTrace'
    rec,box=design('PowerTrace',ch),design('FaultBox',1)
    baseline=design('PowerTrace',1)
    table=json.loads(Path('hardware/budget.json').read_text(encoding='utf8'))
    cost=lambda parts:sum(table['part_estimates'].get(p['sku'],table['passive']) for p in parts.values())
    estimate=[round(cost(rec)+cost(box)+sum(x[i] for x in table['shared'].values()),2) for i in (0,1)]
    delta=sorted(set(rec)-set(baseline))
    return dict(status='ready',wish=text,action='extend' if second else 'generate',name=name,
        channels=ch,dimensions_mm=[50,35] if fault else [56,40],
        specs={'mcu':'STM32G030F6P6','keys':5,'pulse_ms':[5,20,3000]} if fault else
            {'mcu':'STM32G030C8T6','adc_pins':['PA0','PA1'][:ch],'range_V':[0,12],
             'mV_at_adc_for_12V':round(12000/4.3),'per_channel_Hz':10000,'window_ms':[20,80],
             'threshold_mV':4500,'DMA_bytes':2048*ch,'flash_record_bytes':32+2000*ch},
        locked=['outline','existing placement','existing copper','CH1'] if second else [],
        added=delta,added_CNY=round(cost(rec)-cost(baseline),2),kit_CNY=estimate,
        confirm_if_quote_above_CNY=200,parts=box if fault else rec)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('text',help='一句愿望或 examples 下的案例编号')
    parser.add_argument('--eda',action='store_true',help='在嘉立创 EDA 专业版生成独立工程与制造包')
    opts=parser.parse_args()
    examples=json.loads(Path('examples/cases.json').read_text(encoding='utf8'))
    spec=plan(examples.get(opts.text,{}).get('wish',opts.text))
    print(json.dumps({k:v for k,v in spec.items() if k!='parts'},ensure_ascii=False,indent=2),flush=True)
    if spec['status']!='ready':sys.exit(2)
    Path('build').mkdir(exist_ok=True)
    Path('build/plan.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf8')
    if opts.eda:
        subprocess.run([sys.executable,'agent/execute.py',spec['name'],str(spec['channels'])],check=True)
