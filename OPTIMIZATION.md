# Public constraint pruning and leak detection

Public-constraint pruning reduces expensive two-run queries when completed paths require incompatible public inputs. It preserves the original path exploration and independent concrete interpreter. The source code, tests, and experiment results are available in [trtrtz/two-executions](https://github.com/trtrtz/two-executions). `twoexec/baseline.py` preserves the original analyzer for comparison; `--baseline` disables pruning and caching in the instrumented analyzer.

## Pair construction and detection workflow

1. Parse and type-check the Tiny program. Give each input a symbolic value in namespace A.
2. Explore feasible branches and loops using symbolic environments. Each completed execution contributes a path condition PC and a trace of `(line, column, outcome)` events. Loop exits are events too. Infeasible branches are discarded; unknown answers and resource cutoffs record incompleteness.
3. Enumerate unordered pairs of distinct completed paths, skipping equal traces. There is no need to pair a path with itself because its trace is fixed. Candidate generation remains quadratic. The pair limit counts candidates before pruning, preserving the previous cutoff semantics.
4. Extract necessary public-only conjuncts from each path condition. Public means dependence on original public input symbols after symbolic substitution, not the spelling of a variable in source code. Discard mixed secret/public conjuncts entirely; do not delete secret terms inside a disjunction.
5. Reject a pair only if these necessary constraints are incompatible. Exact complementary predicates provide a cheap proof; otherwise ask Z3. Only UNSAT permits pruning. SAT permits the full query; UNKNOWN also permits it and is not cached. An unknown prefilter does not itself make the result inconclusive, since the full query can settle the pair.
6. For surviving pairs, rename every input in the second condition to namespace B and solve `PC_i(A) ∧ PC_j(B) ∧ ∧public x (x_A = x_B)`. Secrets in A and B remain independent. Different traces have already been established structurally.
7. On SAT, extract concrete inputs and run both through the separate interpreter. Require equal public inputs, completed execution, exact agreement with both symbolic traces, and differing traces. Report the first divergence only after these checks. Replay failure raises an error, never a leak verdict.

## Why pruning is sound

Write `C_i(P)` for the conjunction retained from `PC_i(P,S)`. Every retained conjunct is already a conjunct of PC, so `PC_i ⇒ C_i`. If `C_i(P) ∧ C_j(P)` is unsatisfiable, then the full pair formula with equal public inputs is also unsatisfiable. Removing that pair cannot remove a witness. This is a conservative relaxation, not exact existential elimination of secrets. Mixed predicates may imply useful public restrictions that this implementation misses; the full query handles those cases.

For each analysis invocation, cache compatibility by the unordered pair of sorted, simplified conjunct strings. Both SAT-compatible and UNSAT-incompatible answers can be reused; compatibility never replaces the full leak query. Cache renamed second-path conditions by AST identity. Cache lifetimes are restricted to one analysis, avoiding cross-program symbol or solver-setting contamination. Negated conjunct strings are precomputed per predicate. These caches do not merge paths. Syntactically different equivalent formulas may miss the cache. Storage can grow quadratically with unique signatures.

## Worked example

```text
public p: bool
secret s: bool
if p:
    if s:
        pass
```

There are three completed paths: A requires `¬p` and has trace `[(3,0,false)]`; B requires `p ∧ ¬s` and has trace `[(3,0,true),(4,4,false)]`; C requires `p ∧ s` and has trace `[(3,0,true),(4,4,true)]`.

The three unordered candidates are A–B, A–C, and B–C. A–B and A–C are impossible under equal public inputs: their public conditions contain both `p` and `¬p`. B–C survives with common public condition `p`. Its full query is satisfiable at `p_A=p_B=true`, `s_A=false`, `s_B=true`. Concrete replay produces the stated B and C traces, with the first divergence at event index 1, line 4. Thus the leak is variation with the secret while holding the public input fixed. The implementation's depth-first order can find B–C first and stop before visiting the other two candidates; the example lists the complete mathematical candidate set.

## Statistics and reproduction

`pairs` counts visited differing-trace candidates, `pairs_pruned` counts rejected candidates, and `pair_solver_calls` counts full two-run queries. `path_solver_calls` and `public_solver_calls` separate feasibility checks from public-filter queries; their sum with pair calls equals `solver_calls`. `public_cache_hits`, `public_literal_conflicts`, `public_unknown`, and `renamed_path_cache_hits` expose reuse and fallback behavior. `path_seconds` covers exploration; `pair_seconds` includes signature construction, pairing, and replay; `seconds` is total analyzer wall time. Early exit means these describe visited work, not all possible pairs.

From this project's directory:

```sh
python3 -m unittest discover -s tests -v
python3 -m benchmarks.compare
python3 -m twoexec benchmarks/public_branch.tiny
python3 -m twoexec benchmarks/public_branch.tiny --baseline
```

The comparison runs the untouched original analyzer and optimized analyzer on the same inputs and limits. It includes the original 32 fixed benchmark/bound combinations, five secret-branch sizes, five public-branch sizes, and one mixed case. Three repetitions per mode give 258 measurements. Ordering alternates within each case; parsing is outside the analyzer timer. Raw results retain witnesses, limits, reasons, and statistics. The report gives medians and observed ranges, not confidence intervals. Environment and source hashes are recorded. Historical `EVALUATION.md` and `benchmark-results.json` remain historical evidence; new results are under `experiment/`. The environment's installed solver differs from the historical pinned version; use the recorded environment when interpreting timing differences.

## Measured outcome

On December 8, 2026, 28 test methods passed. Across 43 configurations and three repetitions of both modes (258 measurements), baseline and optimized verdicts, reasons, and completed-path counts agreed. Every reported witness passed independent replay.

| Case | Baseline median | Optimized median | Interpretation |
|---|---:|---:|---|
| Six public branches | 1.645 s | 0.134 s | 12.2× faster; 2,016 pairs pruned |
| Eight public branches | 27.080 s | 0.668 s | 40.6× faster; 32,640 pairs pruned |
| Eight secret branches | 0.325 s | 0.491 s | 50.9% slower; first pair leaks |
| Six public branches plus a secret branch | 0.162 s | 0.254 s | 56.9% slower; first pair leaks |

For eight public branches, observed baseline range was 26.811–27.421 s and optimized range 0.666–0.678 s. Total solver calls fell from 33,150 to 510, all remaining calls being path feasibility checks. The 40.6× result comes from pruning complementary public constraints; this case has zero compatibility-cache hits. Caching is implemented and unit-tested, but these early-exit workloads do not establish an independent cache performance benefit. Eager signature construction explains overhead on immediately leaking cases; lazy construction is a possible later improvement. See `experiment/RESULTS.md` for all cases and `experiment/raw.json` for the complete records. `requirements-experiment.txt` pins the installed solver used here; the historical pin is preserved separately.

## Scope and limitations

A replayed leak is concrete evidence for this language's branch-trace observation model. `no_leak_within_bound` is not a claim about machine-code constant time, memory addresses, arithmetic latency, cache behavior, or arbitrary source languages. Only completed executions are paired. Infinite executions and divergent prefixes are not checked. A feasible loop cutoff, state/pair limit, or unknown full solver query produces `inconclusive` unless a valid leak is found elsewhere; a leak may coexist with cutoff reasons. A bound cannot establish unrestricted noninterference.

Public-only branching is intentionally favorable to this optimization. Path exploration still grows exponentially and candidate enumeration still grows quadratically. Secret-only leaking cases often find the first witness immediately, so precomputation can make them slower. Repeated public signatures are needed for compatibility-cache reuse; all-distinct public paths demonstrate pruning rather than cache-hit benefits. These measurements do not isolate cache-only speedup. Three repetitions, one machine, one solver environment, and generated Tiny programs limit performance generalization. The reported historical 25–26 seconds is feedback, not a controlled baseline for this run.

## Changes based on feedback

Based on the professor's feedback that pair collection and leak detection were unclear in the presentation, I expanded the workflow explanation to show how completed paths become candidate pairs, how equal public inputs constrain the two-run query, and how concrete replay validates a leak. I added the worked example above to trace these steps from path conditions to a concrete witness.

I adopted the peer suggestion to prune incompatible path pairs and focused the implementation on public-only constraints. I also added compatibility and renamed-path caching, statistics, and tests for sound pruning and solver-unknown fallback. To evaluate the concern about slow no-leak cases, I compared the original and optimized analyzers on public-only, secret-only, and mixed benchmarks. The eight-public-branch case improved from 27.080 s to 0.668 s, while immediately leaking cases showed additional overhead. I retained independent witness replay throughout.

Peer feedback also led me to clarify the limits of checking only completed executions and observing only branch traces. Partial-trace analysis, memory-access observations, and comparisons with production tools remain future work. The suggested comparison with security type systems is limited to a conceptual distinction: a sound type discipline can establish its specified property for all executions in its supported language, while this bounded search provides concrete counterexamples. I did not perform a head-to-head tool evaluation, and neither approach establishes hardware timing security without an appropriate observation model.
