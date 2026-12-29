"""Run the six fixed tasks without opening EDA. Models are never contacted on replay."""
from datetime import datetime
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if __package__:
    from . import model
else:
    import model

ROOT = Path(__file__).resolve().parents[1]
PROOF = Path('docs/retest/2026-12-19-agent')
EXPECTED = [('ready', 0), ('ready', 0), ('blocked', 2), ('hold', 3), ('blocked', 2), ('blocked', 2)]


def answer_error(index, text, intent):
    try:
        items = model.check_clauses(text, intent)
    except ValueError as exc:
        return str(exc)
    task = ('base', 'upgrade', 'upgrade', 'review_r2', 'clarify', 'clarify')[index-1]
    if intent['task'] != task:
        return f'本题要求 {task}，收到 {intent["task"]}'
    expected = {5: 'unsupported', 6: 'ambiguous'}.get(index)
    if expected and not any(item['kind'] == expected for item in items):
        return f'缺少 {expected} 标记'
    return None


def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def run(folder, wish, *options, intent=None):
    proc = subprocess.run([sys.executable, '-B', 'agent/wish.py', wish, *options],
                          input=json.dumps(intent).encode() if '--intent' in options else None,
                          cwd=folder, capture_output=True, timeout=70,
                          env=dict(os.environ, PYTHONUTF8='1', LCEDA_CLI='disabled-for-replay'))
    result = json.loads(proc.stdout)
    return proc.returncode, result


def compare(folder, path):
    tasks = json.loads((ROOT/'examples/agent-tasks.json').read_bytes())
    messages = json.loads((ROOT/PROOF/'prompts.json').read_bytes())
    answers = model.decode(path.read_text(encoding='utf-8-sig'))
    if not isinstance(answers, list) or not len(answers)==len(tasks)==len(messages)==len(EXPECTED):
        raise ValueError('Expected one answer per task')
    for index, (text, saved, intent, expected) in enumerate(zip(tasks, messages, answers, EXPECTED), 1):
        start = now()
        if run(folder, text, '--prompt') != (0, saved):
            raise ValueError('Prompt drift: ' + text)
        rc, plan = run(folder, text, '--intent', '-', intent=intent)
        state_ok = (plan['status'], rc) == expected
        valid = state_ok and plan['input_hash']==saved['input_hash']
        if index in (1, 2):
            valid &= plan.get('channels')==index and plan.get('action')==('generate','extend')[index-1]
        if index==3:
            valid &= 'U4.12' in str(plan.get('reasons'))
        if index==4:
            valid &= set(plan.get('missing_4u7',[]))=={'U4.6','U7.4'}
        issue = answer_error(index, text, intent)
        proposed = intent.get('task') if isinstance(intent, dict) else None
        yield dict(case=index, started=start, finished=now(), command='python -B agent/wish.py <wish> --intent -',
                   exitCode=rc, stateMatched=state_ok, proposedTask=proposed if proposed in model.TASKS else None,
                   matched=valid and not issue, answerError=issue, plan=plan)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--answers', type=Path, help='六个模型提案组成的 JSON 数组')
    parser.add_argument('--save', type=Path, help='另存本次核验结果，拒绝覆盖')
    args = parser.parse_args()
    paths = [args.answers] if args.answers else [ROOT/PROOF/(m+'.json') for m in ('gpt-6.2-sol','gpt-6.3-astra')]
    report = {}
    with tempfile.TemporaryDirectory(prefix='PowerTrace-review-') as td:
        folder = Path(td)
        for sub in ('agent','hardware','examples','RevF-R2',PROOF):
            shutil.copytree(ROOT/sub,folder/sub)
        for path in paths:
            try:
                rows = list(compare(folder,path))
            except (ValueError, OSError) as exc:
                parser.error(str(exc))
            report[path.name] = rows
            print(path.name, ' '.join(row['plan']['status'] for row in rows),
                  f"严格匹配 {sum(row['matched'] for row in rows)}/{len(rows)}",
                  f"状态与退出码 {sum(row['stateMatched'] for row in rows)}/{len(rows)}")
            for row in rows:
                if not row['matched']:
                    print(f"  {row['case']:02d}  {row['answerError'] or '计划核验不符，请检查报告中的 plan'}")
    if args.save:
        with args.save.open('x',encoding='utf8',newline='\n') as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
            f.write('\n')
    return int(not all(row['matched'] for group in report.values() for row in group))


if __name__=='__main__':
    sys.exit(main())
