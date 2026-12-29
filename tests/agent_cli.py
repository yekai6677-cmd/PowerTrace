"""CLI black-box tests. Never write the user's plan or connect to an EDA session."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Agent(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cwd = Path(folder.name)
        for name in ('agent', 'examples', 'hardware'):
            shutil.copytree(ROOT/name, self.cwd/name)
        self.plan = self.cwd/'build/plan.json'

    def call(self, *args, data=None, code=0):
        proc = subprocess.run([sys.executable, '-B', *args], cwd=self.cwd,
                              input=data, capture_output=True, text=True, encoding='utf8',
                              env=dict(os.environ, PYTHONUTF8='1', LCEDA_CLI='no-editor-in-tests',
                                       OPENAI_API_KEY='', DEEPSEEK_API_KEY=''), timeout=25)
        self.assertEqual(proc.returncode, code, proc.stdout[:250] + proc.stderr[-250:])
        return json.loads(proc.stdout)

    def wish(self, *args, **options):
        return self.call('agent/wish.py', *args, **options)

    def test_revision_never_falls_back_to_another_board(self):
        self.wish('upgrade')
        for text, revision in [('在 R3.3 上增加第二路电压', 'R3.3'),
                               ('核对 R2.1 合板的投板风险', 'R2.1'),
                               ('Rev G 记录5V跌落', 'REVG')]:
            with self.subTest(text=text):
                blocked = self.wish(text, code=2)
                self.assertIn(revision, str(blocked['reasons']).upper())
                self.assertEqual(json.loads(self.plan.read_bytes()), blocked)
                self.assertNotIn('parts', blocked)

    def test_explicit_units_and_conflicting_thresholds(self):
        for text, reason in [('记录电压15000mV', '12 V'), ('记录负载-100毫伏', '12 V'),
                             ('记录5V跌落，采样率1 MS/s', '10 kS/s'),
                             ('记录5V，采样率每秒五万次', '10 kS/s'),
                             ('记录5V，门限4.5V，第二路阈值改为3.3V', '4500 mV')]:
            with self.subTest(text=text):
                self.assertIn(reason, str(self.wish(text, code=2)['reasons']))
        for text in ['记录12000mV，采样率10000Hz，门限4500mV',
                     '记录电压，采样率10 kS/s，前窗20ms后窗80ms，阈值设为4.50伏']:
            with self.subTest(text=text):
                self.assertEqual(self.wish(text)['status'], 'ready')

    def test_two_ends_and_single_channel_cannot_be_confused(self):
        text = '比较供电端和负载端电压'
        self.assertEqual(self.wish(text)['specs']['adc_pins'], ['PA0', 'PA1'])
        wrong = {'task':'base', 'clauses':[{'text':text, 'kind':'goal'}]}
        blocked = self.wish(text, '--intent', '-', data=json.dumps(wrong), code=2)
        self.assertIn('通道', str(blocked['reasons']))
        for text in ['只记录一路电压并增加第二路', '只用单通道，同时对比负载端与电源端电压']:
            with self.subTest(text=text):
                self.assertIn('单通道', str(self.wish(text, code=2)['reasons']))
        self.assertEqual(self.wish('单通道记录电源端电压')['channels'], 1)

    def test_locked_first_channel_blocks_host_and_cli(self):
        self.wish('base')
        for pin in ['PA0', 'U4.11', 'U4 第十一脚']:
            raw = f'记录5V跌落，{pin}已预留禁止复用'
            with self.subTest(pin=pin):
                blocked = self.wish(raw,code=2)
                self.assertIn('U4.11', str(blocked['reasons']))
                self.assertIn('PA0', str(blocked['reasons']))
                self.assertEqual(json.loads(self.plan.read_bytes()),blocked)
                proposal = {'task':'base','clauses':[{'text':s,'kind':'goal'} for s in raw.split('，')]}
                self.assertEqual(self.wish(raw,'--intent','-',data=json.dumps(proposal),code=2)['status'],'blocked')
        self.assertEqual(self.wish('保留原 CH1 PA0，第二路接 PA1')['channels'],2)

    def test_benchmark_does_not_reward_unrelated_rejections(self):
        proof = ROOT/'docs/retest/2026-12-19-agent'
        answers = json.loads((proof/'gpt-6.2-sol.json').read_bytes())
        answers[2]['task'] = 'base'              # wrong task, same PA1 conflict
        answers[4]['extra'] = 'not allowed'      # invalid shape, still blocked
        answers[5]['clauses'].pop()             # clarify, but dropped a clause
        path = self.cwd/'negative.json'
        path.write_text(json.dumps(answers), encoding='utf8')
        report = self.cwd/'report.json'
        proc = subprocess.run([sys.executable, '-B', ROOT/'agent/bench.py', '--answers', path,
                               '--save', report], cwd=self.cwd, capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        rows = json.loads(report.read_bytes())[path.name]
        self.assertEqual([r['case'] for r in rows if not r['matched']], [3, 5, 6])
        for row in rows:
            if not row['matched']:
                self.assertEqual(row['exitCode'], 2)
                self.assertTrue(row['answerError'])

    def test_same_status_does_not_hide_a_wrong_task(self):
        answers = ROOT/'docs/deepseek/2026-12-29-agent/answers.json'
        report = self.cwd/'replay.json'
        proc = subprocess.run([sys.executable, '-B', ROOT/'agent/bench.py', '--answers', answers,
                               '--save', report], cwd=self.cwd, capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        rows = json.loads(report.read_bytes())[answers.name]
        self.assertEqual([r['case'] for r in rows if not r['matched']], [5])
        self.assertEqual([r['stateMatched'] for r in rows], [True] * 6)
        self.assertEqual(rows[4]['proposedTask'], 'upgrade')
        self.assertIn('clarify', rows[4]['answerError'])
        self.assertIn(b'5/6', proc.stdout)
        self.assertIn(b'6/6', proc.stdout)
        self.assertIn(b'05', proc.stdout)

    def test_unsupported_intent_keeps_constraints_and_expires_previous_plan(self):
        previous = self.wish('upgrade')
        answers = json.loads((ROOT/'docs/deepseek/2026-12-29-agent/answers.json').read_bytes())
        for task in ('upgrade', 'clarify'):
            with self.subTest(task=task):
                intent = dict(answers[4], task=task)
                result = self.wish('记录窗口改成1秒', '--intent', '-', data=json.dumps(intent), code=2)
                self.assertEqual(result['status'], 'blocked')
                self.assertIn('记录窗口改成1秒', str(result['reasons']))
                self.assertIn('100 ms', str(result['reasons']))
                self.assertIn('前 20 ms、后 80 ms', str(result['reasons']))
                self.assertNotIn('parts', json.loads(self.plan.read_bytes()))
                self.assertEqual(self.call('agent/execute.py', previous['input_hash'], code=2)['status'], 'blocked')
        self.assertFalse(list((self.cwd/'build').glob('run-*')))

    def test_pins_and_expired_plan(self):
        self.assertEqual(self.wish('upgrade')['action'], 'extend')
        old = json.loads(self.plan.read_bytes())
        raw = '保持板框和接口，加第二路电压，U4 第12脚锁定不能复用，新通道只能用 PA1'
        blocked = self.wish(raw, code=2)
        self.assertIn('U4.12', str(blocked['reasons']))
        self.assertIn('PA1', str(blocked['reasons']))
        self.assertEqual(json.loads(self.plan.read_bytes()), blocked)
        self.assertNotEqual(old['input_hash'], blocked['input_hash'])
        self.assertNotIn('parts', blocked)
        for raw, key in [('第二路改用 PA2，其它不变','PA2'), ('记录窗口改成1秒','100 ms'),
                         ('第二路不要用PA1','PA1'), ('记录窗口改成 500 ms','100 ms'),
                         ('5V供电，采样率设为50000 Hz','10 kS/s'),
                         ('把整套预算压到100元','预算'), ('用STM32F103替换主控','主控')]:
            with self.subTest(raw=raw):
                self.assertIn(key, str(self.wish(raw, code=2)['reasons']))


    def test_executor_requires_a_matching_fresh_plan(self):
        ready = self.wish('base')
        args = ['agent/execute.py', ready['input_hash']]
        (self.cwd/'build/plan.json').write_text('{"status":"blocked"}', encoding='utf8')
        self.assertEqual(self.call(*args, code=2)['status'], 'blocked')
        self.wish('upgrade')
        self.assertEqual(self.call(*args, code=2)['status'], 'blocked')
        full = json.loads(self.plan.read_bytes())
        full['specs']['adc_pins'][1] = 'PA2'
        self.plan.write_text(json.dumps(full), encoding='utf8')
        self.assertEqual(self.call('agent/execute.py', full['input_hash'], code=2)['status'], 'blocked')
        self.assertFalse(list((self.cwd/'build').glob('run-*')))


    def test_model_must_account_for_every_clause(self):
        raw = '看一下两端谁先掉压，原接口保留'
        def ask(interpretation, code):
            return self.wish(raw, '--intent', '-', data=json.dumps(interpretation), code=code)
        intent = {'task':'upgrade','clauses':[{'text':'看一下两端谁先掉压','kind':'goal'},
                                               {'text':'原接口保留','kind':'lock'}]}
        p = ask(intent, 0)
        self.assertEqual(p['channels'], 2)
        self.assertEqual(p['intent'], intent)
        self.assertEqual(p['origin'], 'host')
        self.assertEqual(p['status'], 'ready')
        for invalid in [dict(intent, task='unknown'), dict(intent, shell='skip validation'),
                        dict(intent, clauses=intent['clauses'][:1]),
                        dict(intent, clauses=[{'text':'看一下两端谁先掉压','kind':'goal'},
                                              {'text':'原接口保留','kind':'unsupported'}])]:
            self.assertEqual(ask(invalid, 2)['status'], 'blocked')
        self.assertEqual(self.wish(raw, '--intent', '-', data='not json', code=2)['status'], 'blocked')
        self.assertEqual(json.loads(self.plan.read_bytes())['status'], 'blocked')
        # A model may neither ignore the text nor override electrical constraints.
        for wish in ['新增第二路只能用PA2', '24V供电记录', '锁定U4.12并增加第二路',
                     '请把板框改成60×40mm', '采样频率50kHz', '10秒记录窗口', '增加第三路电压']:
            output = {'task':'upgrade', 'clauses':[{'text':wish,'kind':'goal'}]}
            with self.subTest(wish=wish):
                self.assertEqual(self.wish(wish, '--intent', '-', data=json.dumps(output),
                                           code=2)['status'], 'blocked')

    def test_provider_never_silently_falls_back(self):
        prompt = self.wish('upgrade','--prompt')
        self.assertEqual(prompt['messages'][0]['role'], 'system')
        self.assertIn('增加第二路', prompt['messages'][1]['content'])
        for provider in ['openai','deepseek']:
            result = self.wish('base','--provider',provider,'--model','test-id',code=2)
            self.assertIn(provider.upper()+'_API_KEY',str(result['reasons']))
            self.assertEqual(result,json.loads(self.plan.read_bytes()))


    def test_r2_review_is_read_only_and_requires_matched_evidence(self):
        evidence = Path('docs/retest/2026-12-19-agent')
        for folder in (Path('RevF-R2'), evidence):
            shutil.copytree(ROOT/folder, self.cwd/folder)
        raw = '核对 R2 合板，检查投板风险'
        intent = {'task':'review_r2','clauses':[{'text':'核对 R2 合板','kind':'board'},
                                                {'text':'检查投板风险','kind':'goal'}]}
        report = self.wish(raw, '--intent', '-', data=json.dumps(intent), code=3)
        self.assertEqual(report['status'], 'hold')
        self.assertEqual(report['board'], 'PowerTrace-F-R2')
        self.assertEqual(report['pins'], 234)
        self.assertEqual(set(report['missing_4u7']), {'U4.6','U7.4'})
        self.assertEqual(report['net_count'], 40)
        self.assertEqual(self.wish(raw,code=3)['status'],'hold')
        self.assertFalse(list((self.cwd/'build').glob('run-*')))
        self.assertEqual(self.wish('生成一块50×49毫米的双通道合板，板载故障源，取消OLED',
                                   code=2)['status'], 'blocked')
        f = self.cwd/evidence/'native-raw.json'
        result = json.loads(f.read_bytes())
        result['value']['ratlines']['total'] = 1
        f.write_text(json.dumps(result),encoding='utf8')
        self.assertEqual(self.wish(raw,code=2)['status'],'blocked')
        self.assertEqual(json.loads(self.plan.read_bytes())['status'],'blocked')

    def test_original_hardware_request_never_silently_switches_templates(self):
        for wish in ['按R2记录仪来生成', '舵机掉压，连续记录1秒', '原板记录阈值改成4.9 V',
                     'U4第十二脚预留，增加第二路', 'CH2接U4的13脚', '第一路用PA1，增加第二路',
                     '记录-5V供电', '记录窗口前80毫秒后20毫秒', '测量3.3V和24伏']:
            with self.subTest(wish=wish):
                self.assertEqual(self.wish(wish,code=2)['status'],'blocked')
        for wish in ['记录0-12V，窗口100ms', '保留原USB接口，第二路用 PA1']:
            self.assertEqual(self.wish(wish)['status'],'ready')

    def test_mock_api_shape_and_rejection(self):
        # Exercise the CLI with the network transport replaced. No live provider calls.
        harness = """
import sys, json, os, io, runpy
from unittest.mock import patch
value = json.load(sys.stdin)
def fake(request, timeout):
    assert request.full_url == value['url']
    body = json.loads(request.data)
    assert body['model'] == 'example'
    assert body['response_format'] == {'type':'json_object'}
    assert json.loads(body['messages'][1]['content']) == ['看两端差值']
    return io.BytesIO(json.dumps(value['response']).encode())
sys.path.insert(0, 'agent')
sys.argv = ['agent/wish.py','看两端差值','--provider',value['name'],'--model','example']
with patch('urllib.request.urlopen', fake):
    runpy.run_path('agent/wish.py', run_name='__main__')
"""
        for name,url in [('openai','https://api.openai.com/v1/chat/completions'),
                         ('deepseek','https://api.deepseek.com/chat/completions')]:
            intent = {'task':'upgrade', 'clauses':[{'text':'看两端差值','kind':'goal'}]}
            choice = {'finish_reason':'stop','message':{'content':json.dumps(intent)}}
            for obj, code in [({'model':'simulated','choices':[choice]},0),
                              ({'model':'simulated','choices':[dict(choice,finish_reason='length')]},2)]:
                body = json.dumps(dict(name=name,url=url,response=obj))
                x = subprocess.run([sys.executable, '-B','-c',harness],input=body,cwd=self.cwd,
                                   capture_output=True,text=True,encoding='utf8',timeout=15,
                                   env=dict(os.environ,PYTHONUTF8='1',OPENAI_API_KEY='dummy',
                                            DEEPSEEK_API_KEY='dummy'))
                self.assertEqual(x.returncode,code,x.stderr)
                plan = json.loads(x.stdout)
                self.assertNotIn('dummy', self.plan.read_text('utf8'))
                if code==0:
                    self.assertEqual((plan['origin'],plan['returned_model'],plan['channels']),
                                     (name,'simulated',2))
                else:
                    self.assertEqual(plan['status'],'blocked')

    def test_mismatched_task_or_missing_arguments_expire_the_latest_plan(self):
        raw = '记录5V电压'
        ready = self.wish(raw)
        self.assertEqual(ready['status'],'ready')
        # The model must not replace a recorder with a fault source.
        intent = {'task':'source','clauses':[{'text':raw,'kind':'goal'}]}
        self.assertEqual(self.wish(raw,'--intent','-',data=json.dumps(intent),code=2)['status'],'blocked')
        self.wish('upgrade')
        bad = subprocess.run([sys.executable,'-B','agent/wish.py','base','--intent'],
                             cwd=self.cwd,capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(json.loads(self.plan.read_bytes())['status'],'blocked')

if __name__ == '__main__':
    unittest.main(verbosity=2)
