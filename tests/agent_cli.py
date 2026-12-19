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


if __name__ == '__main__':
    unittest.main(verbosity=2)
