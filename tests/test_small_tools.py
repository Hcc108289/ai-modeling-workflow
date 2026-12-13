#!/usr/bin/env python3
"""Portable offline tests for the delivered CLI. Synthetic input fixtures, not a real host or modeling run."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aY9sAAAAASUVORK5CYII=')

class Check(unittest.TestCase):
    def cli(self, name, args, expected, env=None):
        r = subprocess.run([sys.executable, '-B', str(SCRIPTS / name), *map(str, args)], capture_output=True, text=True, env=env, timeout=10)
        self.assertEqual(r.returncode, expected, (r.stdout, r.stderr))
        return json.loads(r.stdout) if r.stdout else {}

    def test_no_texture_no_claim(self):
        d = self.cli('preflight.py', [], 0)
        self.assertIsNone(d['texture']['estimated_bytes'])
        self.assertIn('tool launch', d['not_tested'])

    def test_three_4k_over_and_three_2k_under(self):
        d = self.cli('preflight.py', ['--texture', '4096x4096x3', '--budget-mib', '128'], 1)
        self.assertEqual(d['texture']['estimated_bytes'], 268435452)
        d = self.cli('preflight.py', ['--texture', '2048x2048x3', '--budget-mib', '128'], 0)
        self.assertEqual(d['texture']['estimated_bytes'], 67108860)

    def test_nonsquare_odd_and_strip(self):
        d = self.cli('preflight.py', ['--texture', '3x7', '--texture', '1x6x2'], 0)
        self.assertEqual(d['texture']['estimated_bytes'], (3*7+1*3+1)*4 + 2*(6+3+1)*4)

    def test_exact_cap_without_mips(self):
        self.assertFalse(self.cli('preflight.py', ['--texture', '512x512', '--no-mips', '--budget-mib', '1.0'], 0)['texture']['over_budget'])

    def test_budget_without_texture_and_invalid_input(self):
        for args in [['--budget-mib','1'],['--texture','0x2'],['--texture','4096x16x0'],['--texture','1x1','--budget-mib','NaN'],['--texture','1x1','--budget-mib','-1']]:
            with self.subTest(args=args):
                self.cli('preflight.py', args, 2)

    def test_simulated_missing_renderer(self):
        with tempfile.TemporaryDirectory() as t:
            d = self.cli('preflight.py', ['--require', 'blender'], 1, dict(os.environ, PATH=t))
            self.assertFalse(d['tool_presence_on_PATH_not_execution']['blender'])

    def project(self, td):
        d = Path(td)
        (d/'正.png').write_bytes(PNG)
        (d/'封面副本.png').write_bytes(PNG)
        (d/'logs.jsonl').write_text('{"actual":"ok"}\n{"actual":"timeout"}\n{"actual":"not launched"}\n', encoding='utf-8')
        return d, {'scope':'synthetic QA manifest','images':[{'file':'正.png','label':'图','role':'成品'},{'file':'封面副本.png','label':'副本','role':'封面'}],
         'runs':[{'id':'r01','stage':'render','state':'ok','proof':'logs.jsonl','line':1},
                 {'id':'r02','stage':'render','state':'timeout','proof':'logs.jsonl','line':2},
                 {'id':'r03','stage':'render','state':'not_launched','proof':'logs.jsonl','line':3}]}

    def ev(self, d, data, code):
        path = d/'manifest.json'
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        return self.cli('check_evidence.py', [path], code)

    def test_image_alias_and_failed_run_not_erased(self):
        with tempfile.TemporaryDirectory() as td:
            d, m = self.project(td)
            r = self.ev(d,m,0)
            self.assertEqual((r['declared_image_rows'],r['byte_distinct_images']), (2,1))
            self.assertEqual(r['images'][1]['same_bytes_as'],'正.png')
            self.assertEqual(r['listed_starts_by_state'], {'ok':1,'timeout':1})
            self.assertEqual(r['listed_not_launched_separate'],1)

    def test_empty_manifest_fails(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertTrue(self.ev(Path(td),{'scope':'declared'},1)['issues'])

    def test_missing_image_and_invalid_signature(self):
        with tempfile.TemporaryDirectory() as td:
            d, m = self.project(td)
            for name in ('missing.jpg','logs.jsonl'):
                m['images'][0]['file'] = name
                self.assertEqual(self.ev(d,m,1)['readable_image_rows'],1)

    def test_traversal_external_and_absolute_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            d,m = self.project(td)
            for name in ('../outside.png', 'https://example.invalid/foo.png', str((d/'正.png').resolve()), 'C:\\outside\\x.png'):
                m['images'][0]['file'] = name
                self.assertTrue(self.ev(d,m,1)['issues'])

    def test_reused_receipt_or_duplicate_id_and_absent_line(self):
        with tempfile.TemporaryDirectory() as td:
            d, original = self.project(td)
            for mutation in ({'id':'r01'},{'line':1},{'line':None},{'line':99},{'stage':'pictures'}):
                m=json.loads(json.dumps(original));m['runs'][1].update(mutation)
                self.assertEqual(self.ev(d,m,1)['listed_starts_with_reference'],1)

if __name__ == '__main__':
    unittest.main(verbosity=2)
