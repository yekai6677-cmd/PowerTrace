"""Small, deterministic Chinese intent adapter for the PowerTrace product family."""
from pathlib import Path
import hashlib,tempfile
if __package__:
    from . import model, preflight
    from .requirements import normalize, conflicts
else:
    import model, preflight
    from requirements import normalize, conflicts
import sys,re,os,subprocess,json,argparse
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.stdout.reconfigure(encoding='utf8')
def design(name,ch):
    code=f"JSON.stringify(require('./agent/design')('{name}',{ch}).parts)"
    return json.loads(subprocess.check_output(['node','-p',code]))
def plan(text, intent=None):
    if not text.strip() or len(text)>4096:
        raise ValueError('请提供不超过 4096 字符的非空需求')
    t = normalize(text)
    task = None
    if intent is not None:
        issues = model.review_reasons(text, intent)
        task = intent['task']
        if issues:
            issues.extend(conflicts(t, task == 'upgrade', task == 'source'))
            return dict(status='blocked', reasons=issues, wish=text)
    revisions = re.findall(r'rev[a-z](?![a-z])|r\d+(?:\.\d+)*', t)
    for revision in revisions:
        if revision not in ('r2', 'revf') or (revision == 'revf' and 'r2' not in revisions):
            raise ValueError(f'{revision.upper()} 不在分板模板范围内，合板只支持 R2 原版只读审查')
    review = 'r2' in revisions and re.search('检查|核对|审查|评估|查验|复核|风险|只读',t)
    if task=='review_r2' or (not task and review):
        if not review or re.search('生成|改版|重新布|加一路|更换|下单|改成', t):
            raise ValueError('只允许明确检查现有 R2，不执行改板或下单')
        return preflight.review(text)
    if review:
        raise ValueError('原文要求检查 R2，模型未选择只读审查')
    compare_ends = ('电源端' in t or '供电端' in t) and '负载端' in t and re.search('比较|对比|对照|同时测', t)
    second = bool(compare_ends or re.search('双路|双通道|第二路|加一路|增一路|两路|2路|2通道|ch2|新通道', t))
    single = re.search('单路|单通道|(?:只|仅)(?:用|记录|测量)?(?:一路|1路|一个通道)', t)
    if single and second:
        raise ValueError('同时要求单通道和双路对照，请明确使用几个通道')
    fault = bool(re.search('故障源|故障盒|faultbox|跌落源', t))
    reasons = conflicts(t, second or task=='upgrade', fault or task=='source')
    if task:
        if task=='source' and not fault and re.search('记录|检测|监测|测量|采集|复位',t):
            reasons.append('原文要求记录或测量，不能改为故障源')
        if (second and task!='upgrade') or (fault and task!='source') or (
                task!='base' and single):
            reasons.append('模型任务与原文指定的通道或故障源不符')
        second, fault = task=='upgrade', task=='source'
    if not reasons and not task and not second and not fault and not re.search('powertrace|记录|跌落|供电|复位|电压', t):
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


def make_plan(text, intent=None):
    spec = plan(text, intent)
    if intent is not None:
        spec['intent'] = intent
        spec['origin'] = 'host'
    spec['input_hash'] = input_hash(text)
    return spec


class PlannerParser(argparse.ArgumentParser):
    def error(self, message):
        save(dict(status='blocked',reasons=['命令行参数错误']))
        super().error(message)


def main():
    parser = PlannerParser(allow_abbrev=False)
    parser.add_argument('text', help='一句愿望或 examples 下的案例编号')
    parser.add_argument('--eda',action='store_true',help='在嘉立创 EDA 专业版生成独立工程与制造包')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--provider',choices=model.ENDPOINTS,help='仅显式指定时联网')
    source.add_argument('--prompt',action='store_true',help='生成宿主大模型所需的消息')
    parser.add_argument('--model', help='API 模型 ID')
    source.add_argument('--intent',metavar='JSON',help='宿主模型输出文件，- 从 stdin 读取')
    opts = parser.parse_args()
    examples = json.loads(Path('examples/cases.json').read_text(encoding='utf8'))
    text = examples.get(opts.text,{}).get('wish',opts.text)
    key = input_hash(text)
    save(dict(status='pending', input_hash=key))
    try:
        intent = None
        if opts.model and not opts.provider:
            raise ValueError('--model 必须与 --provider 一起指定')
        if opts.eda and (opts.prompt or opts.provider):
            raise ValueError('联网规划或生成提示词时禁止同时运行 EDA')
        if opts.prompt:
            result = dict(status='awaiting_model',input_hash=key,messages=model.prompt(text))
            save(result)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0
        if opts.provider:
            intent, actual = model.ask(opts.provider,opts.model,text)
        elif opts.intent is not None:
            intent = model.read_intent(opts.intent)
        if opts.intent is not None and intent is None:
            raise ValueError('模型没有给出任务')
        spec = make_plan(text, intent)
        if opts.provider:
            spec.update(origin=opts.provider,requested_model=opts.model,returned_model=actual)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        reason = str(exc) if type(exc) is ValueError else '无法获取有效的计划或 JSON，已停止'
        spec = dict(status='blocked',wish=text,input_hash=key,reasons=[reason])
    save(spec)
    print(json.dumps({k:v for k,v in spec.items() if k!='parts'},ensure_ascii=False,indent=2),flush=True)
    if spec['status']=='hold':
        return 3
    if spec['status']!='ready':
        return 2
    if opts.eda:
        subprocess.run([sys.executable,'agent/execute.py',key],check=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
