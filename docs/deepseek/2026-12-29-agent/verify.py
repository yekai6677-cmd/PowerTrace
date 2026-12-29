"""Verify the published return against the frozen six prompts without extracting it."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json

HERE = Path(__file__).resolve().parent
RETEST = HERE.parents[1] / 'retest'


def require(condition, detail):
    if not condition:
        raise SystemExit('FAIL: ' + detail)


def digest(data):
    return sha256(data).hexdigest()


def unique(fields):
    require(len(dict(fields)) == len(fields), 'duplicate JSON key')
    return dict(fields)


def read_json(data):
    return json.loads(data.decode('utf-8-sig'), object_pairs_hook=unique)


def main():
    packet = RETEST / '2026-12-29-agent/PowerTrace-Agent-6.zip'
    prompts = (RETEST / '2026-12-19-agent/prompts.json').read_bytes()
    with ZipFile(packet) as z:
        require(z.read('prompts.json') == prompts, 'prompt drift')
    archive = HERE / 'return.zip'
    require(digest(archive.read_bytes()) ==
            'bcf230111be7b31520ae1bd6348e46fa3322e3363dcf6d20bf38147bc649bca6', 'return.zip')
    prefix = 'PowerTrace-Agent-6-retest-return/'
    raw = [f'{n:02d}.txt' for n in range(1, 7)]
    names = raw + ['answers.json', 'run.md']
    with ZipFile(archive) as z:
        require(sorted(z.namelist()) == sorted(prefix + n for n in names + ['SHA256SUMS.txt']), 'members')
        files = {n: z.read(prefix + n) for n in names}
        sums = z.read(prefix + 'SHA256SUMS.txt').decode('utf-8-sig').splitlines()
        require(sorted(sums) == sorted(digest(files[n]) + ' *' + n for n in names), 'manifest')
    for name in ('answers.json', 'run.md'):
        require(files[name].replace(b'\r\n', b'\n') == (HERE / name).read_bytes().replace(b'\r\n', b'\n'), name)
    report = files['run.md'].decode('utf-8-sig')
    require(digest(packet.read_bytes()) in report and digest(prompts) in report, 'reported inputs')
    tasks, answers = read_json(prompts), read_json(files['answers.json'])
    require(len(tasks) == len(answers) == 6, 'case count')
    for name, task, answer in zip(raw, tasks, answers):
        require(read_json(files[name]) == answer, name)
        require([item['text'] for item in answer['clauses']] ==
                json.loads(task['messages'][1]['content']), 'clauses ' + name)
    print('PASS: manifest 8/8, raw JSON and original clauses 6/6. No provider identity check.')


if __name__ == '__main__':
    main()
