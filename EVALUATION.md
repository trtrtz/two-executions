# MVP evaluation

Measured on November 10, 2026. These are smoke-scale experiments, not a
statistically controlled performance study. Timings are single runs and can
vary with machine load, solver version, and path order.

## Verification

20 unittest methods passed, including multiple benchmark cases, exhaustive
Boolean-domain relational oracles (with and without loops), replay equality,
public-input coupling, unreachable branches, nested-loop bounds, state/pair
limits, mocked solver-unknown outcomes, parser rejection, and CLI behavior.
A fresh virtual environment successfully built and installed the package;
the installed command produced a validated secret-branch counterexample.

The final suite used Python 3.15.1 and Z3 5.4.1 on macOS-27.0.1-arm64-arm-64bit-Mach-O.
Use `requirements-tested.txt` to reproduce the tested solver version, or
`requirements.txt` for the supported version range.

## Benchmarks at loop bound 8

| Program | Result | Completed paths | Time (ms) | Replay |
| --- | --- | ---: | ---: | --- |
| early_exit | leak | 4 | 11.91 | validated |
| early_exit_repaired | no_leak_within_bound | 1 | 0.16 | n/a |
| fixed_loop | no_leak_within_bound | 1 | 4.46 | n/a |
| public_branch | no_leak_within_bound | 2 | 4.46 | n/a |
| repaired | no_leak_within_bound | 1 | 0.05 | n/a |
| secret_branch | leak | 2 | 4.57 | validated |
| secret_loop | leak | 5 | 18.77 | validated |
| unbounded_loop | leak | 9 | 31.90 | validated |

The early-exit comparison uses three scalar secret characters and three public
guesses. Nested branches model skipping later comparisons after a mismatch.
The repair evaluates all comparisons as pure Boolean expressions, which do not
emit trace events under the specified language semantics.

The fixed-loop example is inconclusive at bounds 0 and 2, and completes at
bounds 4 and 8. The capped secret loop exposes different loop counts once
at least one iteration is permitted. The unbounded secret loop can still yield
a replayed witness among terminating paths, while retaining `loop_bound` in
its reasons because other paths exceed the bound.

## Scaling independent secret branches

| Branch sites | Completed paths | Time (ms) |
| ---: | ---: | ---: |
| 1 | 2 | 1.96 |
| 2 | 4 | 4.33 |
| 4 | 16 | 18.67 |
| 6 | 64 | 75.50 |
| 8 | 256 | 308.11 |

The experiment contains 37 runs: eight fixed programs at four bounds, plus
five program sizes. All reported counterexamples passed concrete replay.
Path counts grow exponentially with independent branch sites. Pair checks may
be quadratic in completed paths when no witness is found; these leaking size
benchmarks usually find a witness early and do not measure worst-case pairing.

`benchmark-results.json` contains per-run limits, counts, timings, reasons,
complete input witnesses and traces, plus environment metadata. Regenerate it
with `python -m benchmarks.run --output benchmark-results.json`.

## Interpretation and next steps

This is evidence that the implemented relational analysis detects the intended
small examples and validates its models. It is not a proof of implementation
correctness, unrestricted program security, or hardware timing behavior.
Only completed executions are paired; cut-off paths are disclosed as incomplete.
Solver timeouts are tested deterministically through mocks, rather than relying
on a fragile machine-specific hard instance.

Potential extensions are prefix-trace witnesses for nonterminating executions,
constraint reuse, merging states, array-address observations, larger generated
benchmarks, repeated timing trials, and a course-format report and presentation.
