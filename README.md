# Two Executions, One Secret

This tool detects secret-dependent control flow in a small imperative language. It searches for two completed executions with **the same public inputs but different branch traces**, then validates the counterexample with a concrete interpreter. The implementation uses bounded symbolic execution and Z3, with public-constraint pruning to reduce unnecessary path-pair queries.

## Setup

Requires Python 3.10 or newer and the `z3-solver` package. This is a Python project; no separate compilation step is needed. Unzip the submission, open a terminal in the `two-executions` directory, and run:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-experiment.txt
```

On Windows, use `py -m venv .venv` and `.venv\Scripts\activate` in Command Prompt. Run all commands below from the project directory. Installation requires access to the Python package index. The recorded experiments used Python 3.15.1 and Z3 5.3.2 on macOS ARM64; `requirements-experiment.txt` pins that solver version.

## Run the tool

```sh
python -m twoexec benchmarks/secret_branch.tiny
python -m twoexec benchmarks/public_branch.tiny
python -m twoexec benchmarks/fixed_loop.tiny --loop-bound 0
```

These commands should produce `leak`, `no_leak_within_bound`, and `inconclusive`, respectively. Output is JSON containing the verdict, witness inputs and traces, first divergence, replay validation, limits, and statistics.

| Result | Meaning | Exit code |
|---|---|---:|
| `leak` | Two differing traces were validated by concrete replay. | 1 |
| `no_leak_within_bound` | Exploration and pair checks finished without a leak or cutoff. | 0 |
| `inconclusive` | No witness was found, but a cutoff or unresolved solver query prevented a complete answer. | 2 |
| Input error | Invalid program, arguments, or missing file. | 3 |

Exit code 1 is an expected successful leak detection, not a tool failure.

```sh
# Replay one concrete execution.
python -m twoexec benchmarks/secret_branch.tiny --replay '{"threshold": 0, "key": 1}'

# Set resource limits.
python -m twoexec benchmarks/secret_loop.tiny --loop-bound 4 --max-states 10000 --max-pairs 100000 --timeout-ms 1000

# Disable pruning and caching for comparison.
python -m twoexec benchmarks/public_branch.tiny --baseline
```

The replay command above uses POSIX shell quoting. In Windows Command Prompt, pass the JSON as `"{\"threshold\": 0, \"key\": 1}"`.

Defaults are 8 loop iterations per dynamic invocation, 10,000 explored states, 100,000 candidate pairs, and 1,000 ms per solver query. A loop's final false guard is observed. A feasible continuation past the loop bound records a cutoff. A validated leak takes precedence over cutoffs elsewhere, which remain listed in `reasons`.

## How pairs are constructed and leaks are detected

1. Symbolically execute feasible branches. Each completed path stores a path condition and a trace of `(line, column, outcome)` events for `if` and `while` guards.
2. Enumerate unordered pairs of completed paths with different traces. Pairing a path with itself is unnecessary because its trace is fixed.
3. Extract public-only conjuncts from each path condition after symbolic substitution. Reject a pair only when those constraints are provably incompatible. Cache compatibility results and renamed path conditions within the analysis.
4. For each remaining pair, rename the second path's inputs and ask Z3 to solve:

   ```text
   PC_A(public_A, secret_A) AND PC_B(public_B, secret_B)
   AND public_A = public_B
   ```

   Secrets remain independent. A satisfying model supplies two concrete input assignments.
5. Replay both assignments through the separate concrete control-flow interpreter. Require equal public inputs, completed runs, exact agreement with the symbolic traces, and differing traces before reporting a leak.

Pruning is sound because every retained public constraint is necessary for its path. Incompatible necessary constraints imply an impossible full pair. Mixed public/secret predicates are retained in the full query but omitted from the filter. An unknown filter result falls back to the full query; it never justifies pruning. The symbolic and concrete engines share expression evaluation but implement control flow separately.

### Worked example

```text
public p: bool
secret s: bool
if p:
    if s:
        pass
```

The completed paths require `not p`, `p and not s`, and `p and s`. The first cannot pair with either of the others under equal public inputs. The remaining pair is feasible at `p = True`, with `s = False` in one run and `s = True` in the other. Both runs take the outer branch, then differ at line 4. Replay confirms this leak. The analyzer stops at its first validated witness, so it need not visit every candidate.

## Tests and experiments

```sh
python -m unittest discover -s tests -v
python -m benchmarks.compare
```

The test suite passed **28 test methods**, covering parsing and typing, exhaustive Boolean-input oracles, loops and resource limits, public coupling, mixed predicates, reassignment, caching, solver-unknown fallback, replay mismatch rejection, and CLI behavior.

The supplied benchmark files have these expected results at the default bound:

| Expected result | Files in `benchmarks/` |
|---|---|
| `leak` | `secret_branch.tiny`, `secret_loop.tiny`, `early_exit.tiny`, `unbounded_loop.tiny` |
| `no_leak_within_bound` | `public_branch.tiny`, `fixed_loop.tiny`, `repaired.tiny`, `early_exit_repaired.tiny` |

`unbounded_loop.tiny` has a witness among completed executions even though other paths exceed the bound. Lower bounds can change results to `inconclusive`.

The comparison runner uses the untouched original analyzer in `twoexec/baseline.py` and the optimized analyzer on 43 configurations, three times each: **258 measured runs**. Verdicts, incompleteness reasons, and completed-path counts agreed throughout. All reported witnesses passed replay.

| Generated case | Baseline median | Optimized median | Finding |
|---|---:|---:|---|
| 6 public branches | 1.645 s | 0.134 s | 12.2× faster |
| 8 public branches | 27.080 s | 0.668 s | 40.6× faster; all 32,640 pairs pruned |
| 8 secret branches | 0.325 s | 0.491 s | 50.9% slower |
| 6 public branches plus 1 secret branch | 0.162 s | 0.254 s | 56.9% slower |

Public-only cases benefit because incompatible pairs never reach the full solver query. Cases that immediately find a leak can become slower because public signatures are computed before pairing. The public-only speedup demonstrates pruning, not cache reuse: that case had no compatibility-cache hits.

The runner alternates mode order and measures analyzer wall time, including replay but excluding parsing. It overwrites `experiment/` results. Three repetitions on one machine are not a broad performance study. See [all measured results](experiment/RESULTS.md), [raw runs](experiment/raw.json), and [environment and source hashes](experiment/summary.json). The original `EVALUATION.md` and `benchmark-results.json` contain historical results, not this comparison.

## Language and limitations

Inputs are declared `public` or `secret`, with `int` or `bool` types. Supported statements are assignment, `if`/`elif`/`else`, `while`, and `pass`. Expressions support integer `+`, `-`, `*`, comparisons, and Boolean `and`, `or`, `not`. Integers are unbounded; conditions must be Boolean; assignment cannot change types; locals must be defined before use. Calls, arrays, division, chained comparisons, and `break` are unsupported.

Only explicit branch and loop guards are observed. Boolean expressions are evaluated eagerly and add no trace events. Equal traces therefore do not establish hardware constant time or security of output values. Memory accesses, caches, arithmetic timing, and compilation effects are outside the model.

Only completed executions are paired. Nonterminating executions and traces beyond a cutoff are not checked. Path exploration can grow exponentially, pair enumeration remains quadratic, and caches can grow with the number of pairs. Per-query timeouts do not impose a total runtime limit. Possible improvements include lazy signature construction, partial-trace analysis, and memory-access observations.

## Source layout

| File | Purpose |
|---|---|
| `twoexec/language.py` | Parser, type checks, expression semantics |
| `twoexec/analysis.py` | Symbolic execution, pruning, caching, pair queries, witness checks |
| `twoexec/concrete.py` | Concrete interpreter and traces |
| `twoexec/cli.py` | Command-line interface |
| `twoexec/baseline.py` | Preserved original analyzer |
| `tests/` | Original and optimization tests |
| `benchmarks/` | Test programs and experiment runners |
| `experiment/` | Measured comparison and raw evidence |

[OPTIMIZATION.md](OPTIMIZATION.md) gives the detailed soundness argument, statistics definitions, and additional workflow notes.
