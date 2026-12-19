"""Small, deterministic Chinese intent adapter for the PowerTrace product family."""
from pathlib import Path
import hashlib,tempfile
if __package__:
    from .requirements import normalize, conflicts
else:
    from requirements import normalize, conflicts
import sys,re,os,subprocess,json,argparse
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.stdout.reconfigure(encoding='utf8')
def design(name,ch):
    code=f"JSON.stringify(require('./agent/design')('{name}',{ch}).parts)"
    return json.loads(subprocess.check_output(['node','-p',code]))
def plan(text):
    t = normalize(text)
    second = bool(re.search('双路|双通道|第二路|加一路|增一路|两路|2路|2通道|ch2|新通道', t))
    fault = bool(re.search('故障源|故障盒|faultbox|跌落源', t))
    reasons = conflicts(t, second, fault)
    if not reasons and not second and not fault and not re.search('powertrace|记录|跌落|供电|复位|电压', t):
        reasons.append('需要明确记录仪、增设第二路或故障源')
    if reasons:
        return dict(status='blocked',reasons=reasons,wish=text)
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
def input_hash(text):
    return hashlib.sha256(text.encode('utf8')).hexdigest()


def save(spec):
    dest = ROOT/'build/plan.json'
    dest.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False, mode='w', encoding='utf8') as f:
        json.dump(spec, f, ensure_ascii=False, indent=2)
    os.replace(f.name, dest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('text', help='一句愿望或 examples 下的案例编号')
    parser.add_argument('--eda',action='store_true',help='在嘉立创 EDA 专业版生成独立工程与制造包')
    opts = parser.parse_args()
    examples = json.loads(Path('examples/cases.json').read_text(encoding='utf8'))
    text = examples.get(opts.text,{}).get('wish',opts.text)
    key = input_hash(text)
    save(dict(status='pending', input_hash=key))
    spec = plan(text)
    spec['input_hash'] = key
    save(spec)
    print(json.dumps({k:v for k,v in spec.items() if k!='parts'},ensure_ascii=False,indent=2),flush=True)
    if spec['status']!='ready':
        return 2
    if opts.eda:
        subprocess.run([sys.executable,'agent/execute.py',key],check=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
