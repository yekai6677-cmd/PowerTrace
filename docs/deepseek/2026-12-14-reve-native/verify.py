"""Check the DeepSeek retest archive without opening EDA or changing any files."""
from pathlib import Path
import hashlib
import io
import json
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / '2026-12-14-reve-review'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_manifest(data):
    pairs = [line.split('  ', 1) for line in data.decode('utf8').splitlines()]
    result = {name: digest for digest, name in pairs}
    check(len(result) == len(pairs), 'duplicate paths')
    return result


def verify():
    for path, h in read_manifest((HERE / 'SHA256SUMS').read_bytes()).items():
        check(sha((HERE / path).read_bytes()) == h, path)
    info = json.loads((HERE / 'input.json').read_bytes())
    trace = json.loads((HERE / 'events.json').read_bytes())
    events = trace['events']
    check([e['seq'] for e in events] == list(range(1, 44)), 'tool pairs')
    check(events[0]['zip_sha256'] == events[33]['zip_sha256'] == info['zip_sha256'], 'ZIP')
    check(events[7]['manifest_result'] == events[33]['manifest_result'] == 'OK: 323 SHA-256 checks', 'T0/T1')
    check(events[15]['new_session'] and events[15]['path_matches'] and
          events[32]['new_session_status'] == 'closed' and events[32]['user_session_still_alive'], 'session')
    manifest = (HERE / 'input-SHA256SUMS').read_bytes()
    check(sha(manifest) == info['manifest_sha256'], 'input manifest')
    files = read_manifest(manifest)
    check(len(files) == 323 and files['native.js'] == info['native_js_sha256'], 'input size or script')
    check({p: h for p, h in files.items() if p.startswith('RevE/hardware/')} ==
          info['hardware_sha256'] and len(info['hardware_sha256']) == 7, 'hardware')
    # Read bytes from the pinned Git tree to avoid checkout newline conversion.
    if len(sys.argv) == 2:
        data = Path(sys.argv[1]).read_bytes()
        check(sha(data) == info['zip_sha256'], 'provided ZIP hash')
        archive = io.BytesIO(data)
    else:
        archive = io.BytesIO(subprocess.check_output(
            ['git', 'archive', '--format=zip', info['commit'], 'RevE', 'RevC', 'RevD', 'studio'], cwd=HERE.parents[2]))
    with zipfile.ZipFile(archive) as z:
        if len(sys.argv) == 2:
            check(z.read('SHA256SUMS') == manifest, 'ZIP manifest')
        for p, h in files.items():
            data = z.read(p) if '/' in p or len(sys.argv) == 2 else (PRIOR / p).read_bytes()
            check(sha(data) == h, p)
        stored = json.loads(z.read('RevE/fabrication/PowerTrace-E/verification.json'))
    raw = (HERE / 'native-raw.json').read_bytes()
    check(sha(raw) == info['raw_sha256'], 'native return hash')
    response = json.loads(raw)
    check(response['ok'] and response['durationMs'] == 7825, 'native invocation')
    now = response['value']
    earlier = json.loads((PRIOR / 'native.json').read_bytes())['result']
    times = [doc['drc']['checkedAt'] for doc in (stored, earlier, now)]
    check(times == [info['checkedAt_ms'][k] for k in ('fabrication', 'codex', 'deepseek')]
          and times[0] < times[1] < times[2], 'timestamps')
    check(sorted(p['page'] for p in now['checks']) == ['P1', 'P2'] and all(
        p['consistent'] and p['diagnostics'] == [] for p in now['checks']), 'schematic')
    drc = now['drc']
    check(drc['state'] == 'passed' and drc['totalCount'] == drc['failedItems'] == 0
          and drc['violations'] == [] and len(drc['groups']) == 8
          and all(g['count'] == 0 for g in drc['groups']), 'DRC')
    check(now['ratlines'] == {'total': 0, 'items': [], 'hasMore': False}, 'ratlines')
    for result in (now, earlier):
        del result['drc']['checkedAt']
    check(earlier == now, 'previous native result differs')
    print('OK: 323 inputs, 43 tool pairs, distinct check times, P1/P2 clean, 8 DRC groups and 0 ratlines.')


if __name__ == '__main__':
    verify()
