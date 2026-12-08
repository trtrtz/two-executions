import unittest
from unittest.mock import patch
import z3
from twoexec import parse, analyze, replay, Limits
from twoexec.analysis import PublicCompatibility
from twoexec.baseline import analyze as baseline

class OptimizationTests(unittest.TestCase):
    def test_differential_assignments_and_mixed_predicates(self):
        for source in (
            'public p: bool\nsecret s: bool\np = s\nif p:\n    pass',
            'public p: bool\nsecret s: bool\ns = p\nif s:\n    pass',
            'public p: bool\nsecret s: bool\nif p or s:\n    pass',
            'public p: int\nsecret s: int\nif p + s > 0:\n    pass',
            'public p: int\nsecret s: bool\nif p > 0:\n    if p < 2:\n        if s:\n            pass',
        ):
            p = parse(source)
            a,b = baseline(p), analyze(p)
            self.assertEqual(a['status'], b['status'])
            if b['witness']:
                self.assertTrue(b['witness']['replay_validated'])

    def test_public_scaling_and_accounting(self):
        p=parse('public p: bool\npublic q: bool\nif p:\n    pass\nif q:\n    pass')
        r=analyze(p)
        self.assertEqual(r['stats']['pairs_pruned'],6)
        self.assertEqual(r['stats']['pair_solver_calls'],0)
        self.assertEqual(r['stats']['solver_calls'],r['stats']['path_solver_calls'])
        self.assertEqual(analyze(p,Limits(max_pairs=1))['status'],'inconclusive')

    def test_projection_cache_and_solver_unsat(self):
        p,s=z3.Ints('p s')
        stats=dict.fromkeys(('public_cache_hits','public_literal_conflicts','public_solver_calls','solver_calls','public_unknown'),0)
        c=PublicCompatibility([p],1000,stats)
        a=c.signature(z3.And(p>5,s>0)); b=c.signature(z3.And(p<0,s<0))
        self.assertEqual(len(a),1)
        self.assertFalse(c.compatible(a,b))
        self.assertFalse(c.compatible(b,a))
        self.assertEqual(stats['public_solver_calls'],1)
        self.assertEqual(stats['public_cache_hits'],1)

    def test_unknown_filter_falls_back_without_cache(self):
        p=z3.Int('p'); stats=dict.fromkeys(('public_cache_hits','public_literal_conflicts','public_solver_calls','solver_calls','public_unknown'),0)
        c=PublicCompatibility([p],1000,stats)
        a,b=c.signature(p>5),c.signature(p<0)
        with patch('twoexec.analysis.z3.Solver') as cls:
            cls.return_value.check.return_value=z3.unknown
            self.assertTrue(c.compatible(a,b))
            self.assertTrue(c.compatible(a,b))
        self.assertEqual(stats['public_unknown'],2)
        self.assertEqual(stats['public_cache_hits'],0)

    def test_replay_mismatch_rejected(self):
        with patch('twoexec.analysis.replay', return_value={'complete':False}):
            with self.assertRaises(RuntimeError):
                analyze(parse('secret s: bool\nif s:\n    pass'))

    def test_baseline_switch(self):
        p=parse('public p: bool\nif p:\n    pass')
        r=analyze(p,optimize=False)
        self.assertEqual(r['status'],baseline(p)['status'])
        self.assertEqual(r['stats']['pair_solver_calls'],1)

    def test_documented_example(self):
        p=parse('public p: bool\nsecret s: bool\nif p:\n    if s:\n        pass')
        r=analyze(p)
        self.assertEqual(r['stats']['paths'],3)
        self.assertEqual(r['status'],'leak')
        self.assertEqual(r['witness']['first_divergence']['index'],1)
        self.assertTrue(r['witness']['inputs_a']['p'])
        self.assertTrue(r['witness']['inputs_b']['p'])

    def test_cache_is_per_invocation(self):
        p=parse('public p: bool\nif p:\n    pass')
        for _ in range(2):
            r=analyze(p)
            self.assertEqual(r['stats']['public_cache_hits'],0)
            self.assertEqual(r['stats']['public_literal_conflicts'],1)
