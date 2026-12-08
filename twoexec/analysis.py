"""Enumerate feasible paths, couple public inputs, and replay witnesses."""
import ast
from dataclasses import dataclass
from itertools import combinations
from time import perf_counter
import z3
from z3.z3util import get_vars
from .language import evaluate
from .concrete import replay


@dataclass
class Limits:
    loop_bound: int = 8
    max_states: int = 10000
    max_pairs: int = 100000
    solver_timeout_ms: int = 1000

    def __post_init__(self):
        if self.loop_bound < 0 or min(self.max_states, self.max_pairs, self.solver_timeout_ms) < 1:
            raise ValueError('loop bound must be nonnegative; other limits must be positive')


class PublicCompatibility:
    """Necessary public-only conjuncts; never project mixed predicates unsafely."""
    def __init__(self, public, timeout, stats):
        self.public = {v.get_id() for v in public}
        self.timeout, self.stats = timeout, stats
        self.cache = {}
        self.negations = {}

    def signature(self, pc):
        terms = {}
        def collect(expr):
            if z3.is_and(expr):
                for child in expr.children():
                    collect(child)
            elif all(v.get_id() in self.public for v in get_vars(expr)):
                term = z3.simplify(expr)
                if not z3.is_true(term):
                    key = term.sexpr()
                    terms[key] = term
                    if key not in self.negations:
                        self.negations[key] = z3.simplify(z3.Not(term)).sexpr()
        collect(pc)
        return terms

    def compatible(self, a, b):
        key = tuple(sorted((tuple(sorted(a)), tuple(sorted(b)))))
        if key in self.cache:
            self.stats['public_cache_hits'] += 1
            return self.cache[key]
        terms = {**a, **b}
        # Exact complementary predicates are already a proof of inconsistency.
        conflict = any(self.negations[k] in terms for k in terms)
        if conflict:
            self.stats['public_literal_conflicts'] += 1
            answer = False
        elif not a or not b or a.keys() == b.keys():
            answer = True
        else:
            solver = z3.Solver()
            solver.set(timeout=self.timeout)
            solver.add(*terms.values())
            self.stats['public_solver_calls'] += 1
            self.stats['solver_calls'] += 1
            status = solver.check()
            answer = status != z3.unsat
            if status == z3.unknown:
                self.stats['public_unknown'] += 1
                return True  # Fall through to the full query; do not cache unknown.
        self.cache[key] = answer
        return answer


def analyze(program, limits=None, *, optimize=True):
    limits = limits or Limits()
    started = perf_counter()
    reasons, paths = set(), []
    stats = dict.fromkeys(('states', 'paths', 'pairs', 'solver_calls', 'path_solver_calls',
                          'pair_solver_calls', 'public_solver_calls', 'public_cache_hits',
                          'public_literal_conflicts', 'public_unknown', 'pairs_pruned',
                          'renamed_path_cache_hits'), 0)
    symbols = {n: (z3.Int(n + '@A') if k == 'int' else z3.Bool(n + '@A'))
               for n, (_, k) in program.inputs.items()}
    other = {n: (z3.Int(n + '@B') if k == 'int' else z3.Bool(n + '@B'))
             for n, (_, k) in program.inputs.items()}
    substitutions = [(symbols[n], other[n]) for n in symbols]

    def solve(constraint, phase="path"):
        solver = z3.Solver()
        solver.set(timeout=limits.solver_timeout_ms)
        solver.add(constraint)
        stats['solver_calls'] += 1
        stats[phase + '_solver_calls'] += 1
        status = solver.check()
        if status == z3.unknown:
            reasons.add('solver_unknown: ' + solver.reason_unknown())
        return status, solver

    # Tasks carry a fresh iteration count for every dynamic loop invocation.
    stack = [(list(program.body), symbols.copy(), z3.BoolVal(True), [])]
    while stack:
        if stats['states'] >= limits.max_states:
            reasons.add('state_limit')
            break
        tasks, env, pc, trace = stack.pop()
        stats['states'] += 1
        if not tasks:
            paths.append((pc, trace))
            continue
        task, *rest = tasks
        node, count = task if isinstance(task, tuple) else (task, 0)
        if isinstance(node, ast.Pass):
            stack.append((rest, env, pc, trace))
        elif isinstance(node, ast.Assign):
            updated = env.copy()
            updated[node.targets[0].id] = evaluate(node.value, env, True)
            stack.append((rest, updated, pc, trace))
        else:
            condition = evaluate(node.test, env, True)
            for outcome in (False, True):
                next_pc = z3.And(pc, condition if outcome else z3.Not(condition))
                status, _ = solve(next_pc)
                if status != z3.sat:
                    continue
                next_trace = trace + [(node.lineno, node.col_offset, outcome)]
                if isinstance(node, ast.If):
                    next_tasks = list(node.body if outcome else node.orelse) + rest
                elif outcome:
                    if count >= limits.loop_bound:
                        reasons.add('loop_bound')
                        continue
                    next_tasks = list(node.body) + [(node, count + 1)] + rest
                else:
                    next_tasks = rest
                stack.append((next_tasks, env.copy(), next_pc, next_trace))
    stats['paths'] = len(paths)
    equal_public = [symbols[n] == other[n] for n, (v, _) in program.inputs.items() if v == 'public']
    stats['path_seconds'] = perf_counter() - started
    pair_started = perf_counter()
    compatibility = PublicCompatibility(
        [symbols[n] for n, (v, _) in program.inputs.items() if v == 'public'],
        limits.solver_timeout_ms, stats)
    signatures = {pc.get_id(): compatibility.signature(pc) for pc, _ in paths} if optimize else {}
    renamed_cache = {}
    witness = None
    for (pc_a, trace_a), (pc_b, trace_b) in combinations(paths, 2):
        if trace_a == trace_b:
            continue
        if stats['pairs'] >= limits.max_pairs:
            reasons.add('pair_limit')
            break
        stats['pairs'] += 1
        if optimize and not compatibility.compatible(signatures[pc_a.get_id()], signatures[pc_b.get_id()]):
            stats['pairs_pruned'] += 1
            continue
        key = pc_b.get_id()
        if optimize and key in renamed_cache:
            stats['renamed_path_cache_hits'] += 1
            renamed = renamed_cache[key]
        else:
            renamed = z3.substitute(pc_b, *substitutions) if substitutions else pc_b
            if optimize:
                renamed_cache[key] = renamed
        status, solver = solve(z3.And(pc_a, renamed, *equal_public), 'pair')
        if status != z3.sat:
            continue
        model = solver.model()

        def values(syms):
            return {n: (z3.is_true(model.eval(s, model_completion=True)) if k == 'bool'
                        else model.eval(s, model_completion=True).as_long())
                    for n, s in syms.items() for _, k in [program.inputs[n]]}
        a, b = values(symbols), values(other)
        ra = replay(program, a, limits.loop_bound, max_steps=10**9)
        rb = replay(program, b, limits.loop_bound, max_steps=10**9)
        if not (all(a[n] == b[n] for n, (v, _) in program.inputs.items() if v == 'public') and ra['complete'] and rb['complete'] and ra['trace'] == trace_a and
                rb['trace'] == trace_b and ra['trace'] != rb['trace']):
            raise RuntimeError('symbolic/concrete replay mismatch')
        index = next((i for i, (x, y) in enumerate(zip(trace_a, trace_b)) if x != y),
                     min(len(trace_a), len(trace_b)))
        witness = {'inputs_a': a, 'inputs_b': b, 'trace_a': trace_a, 'trace_b': trace_b,
                   'first_divergence': {'index': index,
                       'a': trace_a[index] if index < len(trace_a) else None,
                       'b': trace_b[index] if index < len(trace_b) else None},
                   'replay_validated': True}
        break
    stats['pair_seconds'] = perf_counter() - pair_started
    stats['seconds'] = perf_counter() - started
    return {'status': 'leak' if witness else 'inconclusive' if reasons else 'no_leak_within_bound',
            'witness': witness, 'reasons': sorted(reasons), 'stats': stats,
            'limits': vars(limits)}
