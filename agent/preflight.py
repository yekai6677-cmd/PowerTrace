"""Offline R2 gate. Compare the six project files, native capture, materials and pin map."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
R2 = ROOT / 'RevF-R2'
RECORD = ROOT / 'docs/retest/2026-12-19-agent'


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def require(condition, what):
    if not condition:
        raise ValueError('R2 证据缺失或不一致：' + what)


def review(text):
    run = json.loads((RECORD/'run.json').read_bytes())
    native = json.loads((RECORD/'native-raw.json').read_bytes())
    base = R2/'hardware/PowerTrace-F-R2'
    source = {p.relative_to(base).as_posix():digest(p) for p in base.rglob('*') if p.is_file()}
    require(run['passed'] and run['closed'] and run['copyUnchanged'] and len(source)==6
            and source==run['before']==run['after'], '原生检查副本')
    require(native['ok'], '原生返回值')
    v = native['value']
    require({c['page']:c['scan']['checkedCount'] for c in v['checks']}=={'P1':31,'P2':24}
            and all(c['consistent'] and not c['diagnostics'] and not c['scan']['overlaps']
                    and not c['scan']['uncheckedComponents'] for c in v['checks']), '两页 ERC')
    require(v['drc']['state']=='passed' and v['drc']['totalCount']==v['drc']['failedItems']==0
            and v['ratlines']['total']==0 and not v['ratlines']['hasMore'], 'DRC 或飞线')
    pins = {(ref,pin):pcb for ref,pin,sch,pcb in v['pinMap'] if sch==pcb}
    require(len(pins)==len(v['pinMap'])==234 and not v['diff']
            and v['netCount']==len(set(pins.values())-{''})==40
            and v['pcbCount']==v['schematicCount']==55, '焊盘与网络')
    require(digest(R2/'BOM.csv')=='f8c455c966b76dad55bdd6854277679e26653ae171382a37061c485f91467e21'
            and digest(RECORD/'native-raw.json')=='0b9e8007a294ea0c53f658a9d193f095c14040da0e23c132f68219903cc6ea44'
            and digest(RECORD/'run.json')=='766f7db8953e7e61ca28abf37484d1602e204d3f082fad65c555ea8a8a87711b',
            'BOM 或原生记录散列')
    result = subprocess.run([sys.executable,'-B',str(R2/'tools/verify.py')], capture_output=True, timeout=60)
    require(result.returncode==0, 'R2 制造包、料号或工程核对未通过')
    with (R2/'BOM.csv').open(encoding='utf-8-sig') as f:
        caps = {row['位号']:row['参数'].split(';')[0].split(':')[-1]
                for row in csv.DictReader(f) if row['位号'].startswith('C')}
    rails = {}
    missing = []
    for ref,pin in [('U4','6'),('U7','4')]:
        rail = pins[ref,pin]
        rails[rail] = {c:value for c,value in caps.items()
                       if {pins[c,'1'],pins[c,'2']}=={rail,'GND'}}
        if '4.7uF' not in rails[rail].values():
            missing.append(ref+'.'+pin)
    # A match alone does not prove placement or authorize manufacturing.
    return dict(status='hold',action='review_r2',board='PowerTrace-F-R2',wish=text,
                evidence='archived_native',checked_at=run['finish'],pins=len(pins),
                net_count=v['netCount'],drc_errors=0,ratlines=0,rail_caps=rails,
                missing_4u7=missing,release_allowed=False,
                reasons=['暂停投板：核对 ST DS12991 图 9 的近脚 100 nF 和 4.7 µF 组合',
                         '待确认 SW1 实物触点、ST-Link 目标电压参考、接口安全和板厂 DFM'],
                report='docs/retest/2026-12-19-agent/README.md')
