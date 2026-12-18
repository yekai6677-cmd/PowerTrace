"""Verify the immutable R2.1 input and returned evidence offline using Python 3.10+."""
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

here = Path(__file__).resolve().parent
docs = here.parents[1]
source = docs / 'PowerTrace-RevF-R2.1-DeepSeek.zip'
result = here / 'return.zip'


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


check(digest(source.read_bytes()) == '72ca958a34d45aa0675e6b60a303db899e0b41e719d06d6b43b45de61b737816', 'input')
check(digest(result.read_bytes()) == 'b690807e614094f10553bb1cd8f8ae866b94e6b584c8602f6d410de31ec7cbb5', 'return')
with ZipFile(source) as src, ZipFile(result) as ret:
    entries = src.read('SHA256SUMS').decode().splitlines()
    check(len(entries) == 289 and len(src.namelist()) == 290, 'input count')
    for row in entries:
        sha, path = row.split('  ', 1)
        check(digest(src.read(path)) == sha, path)
    check(len(ret.namelist()) == 36 and ret.testzip() is None, 'return members')
    check(ret.read('PowerTrace-RevF-R2.1-独立复测报告.md') == (here/'REPORT.md').read_bytes(), 'report')
    commands = re.findall(r'^\d+\. (python .+)$', src.read('TASK.txt').decode(), re.M)
    check(len(commands) == 8, 'task')
    local = (docs/'retest/2026-12-18-revf-r21/packet-run.txt').read_text(encoding='utf8')
    outputs = local.strip().split('\n\n20')
    check(len(outputs) == 8, 'local results')

    def text(path):
        return ret.read(path).decode('utf-8-sig').replace('\r', '').strip()

    def normalize(msg):
        return re.sub(r'Ran 2 tests in [0-9.]+s', 'Ran 2 tests', msg.replace('<WORK>', '<work>'))

    for n in ['1', '2', '3', '4', '5', '6', '6-retry', '7', '8']:
        i = int(n[0]) - 1
        base = 'logs/cmd' + n
        cmd, start, end, status = text(base+'.meta').splitlines()
        check(cmd.replace('<ALT_PY>/python/python.exe', 'python') == 'CMD: ' + commands[i], cmd)
        check(start[7:] <= end[5:], start)
        check(status == ('EXIT: 1' if n == '6' else 'EXIT: 0'), status)
        out, err = text(base+'.out'), text(base+'.err')
        if n == '6':
            check("No module named 'tkinter'" in err, 'initial Tk failure')
        else:
            check(normalize(out + err) == normalize(outputs[i].split('\n', 1)[1]), base)
    build = text('out/compile-summary.txt')
    check('0 Error(s), 0 Warning(s)' in build and 'UV4 exit: 0' in build, 'Keil')
    rebuilt = build.split('-- sha256 rebuilt --')[1].split('-- sha256 archive --')[0]
    for ext in ['bin', 'hex']:
        sha = digest(src.read('RevF-R2.1/Images/PowerTrace-R2.1.' + ext))
        check(any(line.startswith(sha+' ') and line.endswith('.'+ext) for line in rebuilt.splitlines()), ext)
    check(digest(ret.read('out/r21build.log')) in rebuilt, 'build log')

events = (here/'events.json').read_bytes()
check(digest(events) == '2dd67ea1676adeda94e8f53add401793536e58ffdf6f505e91c8972fcf5f29e0', 'event archive')
timeline = json.loads(events)
check(timeline['requestModelId'] == 'deepseek-v4.1-flash', 'host model')
check([v['seq'] for v in timeline['calls']] == list(range(1, 65)), 'tool calls')
print('OK: R2.1 289 inputs, 36 returned files, 64 calls, 7 first passes + Tk retry, 8 outputs, BIN/HEX')
