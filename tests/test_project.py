import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import z3
from twoexec import parse, replay, analyze, Limits, LanguageError

ROOT = Path(__file__).resolve().parents[1]


class LanguageTests(unittest.TestCase):
    def test_arithmetic_boolean(self):
        p = parse('public x: int\nsecret b: bool\ny = -(x + 2) * 3\nz = not b or (y <= 0)\n')
        r = replay(p, {'x': 4, 'b': True})
        self.assertEqual(r['environment']['y'], -18)
        self.assertTrue(r['environment']['z'])

    def test_rejections(self):
        bad = ['x = missing', 'x = 1\nx = True', 'x = True + 1', 'if 1:\n    pass',
               'public True: bool', 'import os', 'x = f()', 'x = 1 / 0', 'x = [1]', 'x = 1 < 2 < 3',
               'while True:\n    break', 'public x: int\nsecret x: bool',
               'if True:\n    x = 1\ny = x', 'while False:\n    x = 1\ny = x',
               'if True:\n    x = 1\nelse:\n    x = False',
               'while False:\n    pass\nelse:\n    pass', 'x = 1.2']
        for source in bad:
            with self.subTest(source=source), self.assertRaises(LanguageError):
                parse(source)

    def test_join(self):
        p = parse('secret b: bool\nif b:\n    x = 1\nelse:\n    x = 2\ny = x + 1')
        self.assertEqual(replay(p, {'b': False})['environment']['y'], 3)

    def test_input_validation(self):
        p = parse('secret x: int')
        for data in ({}, {'x': True}, {'x': 1, 'extra': 2}):
            with self.assertRaises(LanguageError): replay(p, data)

    def test_trace_locations(self):
        p = parse('# comment\nsecret x: int\nif x > 0:\n    if x > 1:\n        pass')
        self.assertEqual(replay(p, {'x': 3})['trace'], [(3, 0, True), (4, 4, True)])

    def test_exact_loop_boundary(self):
        p = parse('i = 0\nwhile i < 2:\n    i = i + 1')
        self.assertTrue(replay(p, {}, 2)['complete'])
        self.assertEqual(replay(p, {}, 1)['reason'], 'loop_bound')
        self.assertEqual(replay(p, {}, 2, 1)['reason'], 'step_limit')

    def test_nested_loops_reset(self):
        p = parse('i = 0\nwhile i < 2:\n    j = 0\n    while j < 2:\n        j = j + 1\n    i = i + 1')
        self.assertTrue(replay(p, {}, 2)['complete'])
        self.assertEqual(analyze(p, Limits(loop_bound=2))['status'], 'no_leak_within_bound')


class AnalysisTests(unittest.TestCase):
    def check_witness(self, p, result):
        w = result['witness']
        self.assertTrue(w['replay_validated'])
        for name, (visibility, _) in p.inputs.items():
            if visibility == 'public': self.assertEqual(w['inputs_a'][name], w['inputs_b'][name])
        for suffix in ('a', 'b'):
            r = replay(p, w['inputs_' + suffix], result['limits']['loop_bound'])
            self.assertTrue(r['complete'])
            self.assertEqual(r['trace'], w['trace_' + suffix])
        self.assertNotEqual(w['trace_a'], w['trace_b'])

    def test_benchmarks(self):
        leaking = {'secret_branch', 'secret_loop', 'early_exit', 'unbounded_loop'}
        for path in (ROOT / 'benchmarks').glob('*.tiny'):
            with self.subTest(name=path.stem):
                p = parse(path.read_text())
                r = analyze(p)
                self.assertEqual(r['status'], 'leak' if path.stem in leaking else 'no_leak_within_bound')
                if r['witness']: self.check_witness(p, r)

    def test_infeasible_branch(self):
        p = parse('secret x: int\nif (x > 1) and (x < 0):\n    pass')
        r = analyze(p)
        self.assertEqual(r['stats']['paths'], 1)
        self.assertEqual(r['status'], 'no_leak_within_bound')

    def test_public_coupling(self):
        p = parse('public x: int\nsecret y: int\nif x > 0:\n    pass')
        r = analyze(p)
        self.assertEqual(r['stats']['paths'], 2)
        self.assertEqual(r['status'], 'no_leak_within_bound')

    def test_no_inputs_and_large_integer(self):
        self.assertEqual(analyze(parse('if True:\n    pass'))['status'], 'no_leak_within_bound')
        p = parse('secret x: int\nif x > 100000000000000000000000000000000000000:\n    pass')
        r = analyze(p)
        self.assertEqual(r['status'], 'leak')
        self.check_witness(p, r)

    def test_limits(self):
        p = parse('while True:\n    pass')
        r = analyze(p, Limits(loop_bound=0))
        self.assertEqual(r['status'], 'inconclusive')
        self.assertIn('loop_bound', r['reasons'])
        r = analyze(parse('x = 1'), Limits(max_states=1))
        self.assertEqual(r['status'], 'inconclusive')
        self.assertIn('state_limit', r['reasons'])
        p = parse('public a: bool\npublic b: bool\nif a:\n    pass\nif b:\n    pass')
        r = analyze(p, Limits(max_pairs=1))
        self.assertEqual(r['status'], 'inconclusive')
        self.assertIn('pair_limit', r['reasons'])
        for kw in ({'loop_bound': -1}, {'max_pairs': 0}, {'solver_timeout_ms': 0}):
            with self.assertRaises(ValueError): Limits(**kw)

    def test_unknown_is_inconclusive(self):
        with patch('twoexec.analysis.z3.Solver') as cls:
            cls.return_value.check.return_value = z3.unknown
            cls.return_value.reason_unknown.return_value = 'test timeout'
            r = analyze(parse('secret b: bool\nif b:\n    pass'))
        self.assertEqual(r['status'], 'inconclusive')
        self.assertIn('solver_unknown: test timeout', r['reasons'])

    def test_exhaustive_boolean_oracle(self):
        # This domain is exhaustive, not sampled: all three inputs are Boolean.
        for condition in ('s', 's and p', 's or t', '(s == t) and p',
                          'p', 's or not s', '(s and t) == (t and s)'):
            p = parse(f'public p: bool\nsecret s: bool\nsecret t: bool\nif {condition}:\n    x = 1\nelse:\n    x = 0')
            observed = {}
            for pub, s, t in itertools.product((False, True), repeat=3):
                trace = tuple(replay(p, {'p': pub, 's': s, 't': t})['trace'])
                observed.setdefault(pub, set()).add(trace)
            expected = any(len(traces) > 1 for traces in observed.values())
            r = analyze(p)
            self.assertEqual(r['status'] == 'leak', expected, condition)
            if expected: self.check_witness(p, r)

    def test_exhaustive_loop_oracle(self):
        # Boolean secrets make every input enumerable; loops still mutate state.
        source = ('public p: bool\nsecret s: bool\nsecret t: bool\n'
                  'i = 0\nwhile (i < 2) and s:\n'
                  '    if p or t:\n        s = False\n    i = i + 1')
        program = parse(source)
        groups = {}
        for p, s, t in itertools.product((False, True), repeat=3):
            run = replay(program, {'p': p, 's': s, 't': t}, 2)
            self.assertTrue(run['complete'])
            groups.setdefault(p, set()).add(tuple(run['trace']))
        result = analyze(program, Limits(loop_bound=2))
        self.assertEqual(result['status'] == 'leak', any(len(v) > 1 for v in groups.values()))
        self.check_witness(program, result)

    def test_unknown_during_pair_query(self):
        real_solver = z3.Solver
        calls = 0
        def solver_factory():
            nonlocal calls
            calls += 1
            solver = real_solver()
            if calls == 3:
                from unittest.mock import Mock
                solver = Mock()
                solver.check.return_value = z3.unknown
                solver.reason_unknown.return_value = 'pair timeout'
            return solver
        with patch('twoexec.analysis.z3.Solver', side_effect=solver_factory):
            result = analyze(parse('secret s: bool\nif s:\n    pass'))
        self.assertEqual(result['status'], 'inconclusive')
        self.assertEqual(result['stats']['paths'], 2)
        self.assertIn('solver_unknown: pair timeout', result['reasons'])

    def test_secret_overwrite(self):
        r = analyze(parse('secret s: int\ns = 0\nif s > 0:\n    pass'))
        self.assertEqual(r['status'], 'no_leak_within_bound')

    def test_loop_exit_is_observed(self):
        p = parse('secret b: bool\nwhile b:\n    b = False')
        r = analyze(p, Limits(loop_bound=1))
        self.assertEqual(r['status'], 'leak')
        self.check_witness(p, r)


class CLITests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'twoexec', *args], cwd=ROOT,
                              text=True, capture_output=True)

    def test_exit_codes_and_json(self):
        for name, code in [('secret_branch', 1), ('public_branch', 0)]:
            r = self.run_cli(f'benchmarks/{name}.tiny')
            self.assertEqual(r.returncode, code, r.stderr)
            self.assertIn('stats', json.loads(r.stdout))
        r = self.run_cli('benchmarks/fixed_loop.tiny', '--loop-bound', '0')
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.run_cli('missing.tiny').returncode, 3)

    def test_cli_replay(self):
        r = self.run_cli('benchmarks/secret_branch.tiny', '--replay', '{"threshold": 0, "key": 1}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(r.stdout)['complete'])
        self.assertEqual(self.run_cli('benchmarks/secret_branch.tiny', '--replay', '[]').returncode, 3)


if __name__ == '__main__': unittest.main()
