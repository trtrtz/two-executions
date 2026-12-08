# Measured baseline versus optimized results

Sequential in one process, alternating mode order by repetition; no warmup exclusion; analyzer wall time includes replay, excludes parsing; no confidence intervals.

Python 3.15.1; Z3 5.3.2; macOS-27.0.1-arm64-arm-64bit-Mach-O.

| Case | Status | Baseline median ms (min–max) | Optimized median ms (min–max) | Speedup | Candidate pairs | Pruned | Full queries, baseline → optimized |
|---|---|---:|---:|---:|---:|---:|---:|
| early_exit/bound=0 | leak | 12.50 (12.31–18.15) | 15.16 (15.01–15.33) | 0.82× | 1 | 0 | 1 → 1 |
| early_exit/bound=2 | leak | 11.85 (11.75–12.25) | 14.74 (14.50–14.77) | 0.80× | 1 | 0 | 1 → 1 |
| early_exit/bound=4 | leak | 11.58 (11.56–11.72) | 14.25 (14.23–14.78) | 0.81× | 1 | 0 | 1 → 1 |
| early_exit/bound=8 | leak | 11.67 (11.60–12.80) | 14.65 (14.16–14.81) | 0.80× | 1 | 0 | 1 → 1 |
| early_exit_repaired/bound=0 | no_leak_within_bound | 0.16 (0.15–0.23) | 0.20 (0.19–0.22) | 0.77× | 0 | 0 | 0 → 0 |
| early_exit_repaired/bound=2 | no_leak_within_bound | 0.15 (0.15–0.16) | 0.19 (0.19–0.20) | 0.80× | 0 | 0 | 0 → 0 |
| early_exit_repaired/bound=4 | no_leak_within_bound | 0.15 (0.15–0.17) | 0.19 (0.19–0.20) | 0.79× | 0 | 0 | 0 → 0 |
| early_exit_repaired/bound=8 | no_leak_within_bound | 0.15 (0.15–0.16) | 0.19 (0.19–0.19) | 0.81× | 0 | 0 | 0 → 0 |
| fixed_loop/bound=0 | inconclusive | 0.97 (0.95–1.06) | 0.94 (0.91–0.97) | 1.03× | 0 | 0 | 0 → 0 |
| fixed_loop/bound=2 | inconclusive | 2.97 (2.78–3.02) | 3.06 (2.90–3.60) | 0.97× | 0 | 0 | 0 → 0 |
| fixed_loop/bound=4 | no_leak_within_bound | 4.78 (4.74–4.79) | 5.95 (5.66–6.00) | 0.80× | 0 | 0 | 0 → 0 |
| fixed_loop/bound=8 | no_leak_within_bound | 4.80 (4.74–4.80) | 5.63 (5.58–5.66) | 0.85× | 0 | 0 | 0 → 0 |
| public_branch/bound=0 | no_leak_within_bound | 5.29 (4.88–5.30) | 4.10 (4.00–4.28) | 1.29× | 1 | 1 | 1 → 0 |
| public_branch/bound=2 | no_leak_within_bound | 4.94 (4.89–4.95) | 3.90 (3.90–3.93) | 1.27× | 1 | 1 | 1 → 0 |
| public_branch/bound=4 | no_leak_within_bound | 4.85 (4.80–4.91) | 3.95 (3.91–4.00) | 1.23× | 1 | 1 | 1 → 0 |
| public_branch/bound=8 | no_leak_within_bound | 4.94 (4.84–4.94) | 4.24 (4.22–4.59) | 1.17× | 1 | 1 | 1 → 0 |
| repaired/bound=0 | no_leak_within_bound | 0.04 (0.04–0.10) | 0.09 (0.08–0.13) | 0.47× | 0 | 0 | 0 → 0 |
| repaired/bound=2 | no_leak_within_bound | 0.04 (0.04–0.05) | 0.08 (0.08–0.09) | 0.53× | 0 | 0 | 0 → 0 |
| repaired/bound=4 | no_leak_within_bound | 0.04 (0.04–0.05) | 0.08 (0.08–0.09) | 0.54× | 0 | 0 | 0 → 0 |
| repaired/bound=8 | no_leak_within_bound | 0.04 (0.04–0.05) | 0.08 (0.08–0.08) | 0.53× | 0 | 0 | 0 → 0 |
| secret_branch/bound=0 | leak | 4.99 (4.98–5.79) | 5.73 (5.63–5.84) | 0.87× | 1 | 0 | 1 → 1 |
| secret_branch/bound=2 | leak | 5.01 (5.01–5.07) | 5.66 (5.63–5.92) | 0.88× | 1 | 0 | 1 → 1 |
| secret_branch/bound=4 | leak | 5.09 (4.93–5.55) | 5.76 (5.72–5.79) | 0.88× | 1 | 0 | 1 → 1 |
| secret_branch/bound=8 | leak | 4.94 (4.92–4.98) | 5.74 (5.68–5.83) | 0.86× | 1 | 0 | 1 → 1 |
| secret_loop/bound=0 | inconclusive | 3.32 (3.32–3.34) | 3.74 (3.71–3.76) | 0.89× | 0 | 0 | 0 → 0 |
| secret_loop/bound=2 | leak | 12.77 (12.70–13.38) | 15.37 (15.12–15.49) | 0.83× | 1 | 0 | 1 → 1 |
| secret_loop/bound=4 | leak | 20.51 (19.78–20.75) | 27.47 (26.84–27.89) | 0.75× | 1 | 0 | 1 → 1 |
| secret_loop/bound=8 | leak | 21.21 (20.60–22.18) | 29.68 (27.83–29.92) | 0.71× | 1 | 0 | 1 → 1 |
| unbounded_loop/bound=0 | inconclusive | 4.34 (4.10–4.43) | 4.40 (4.34–4.49) | 0.99× | 0 | 0 | 0 → 0 |
| unbounded_loop/bound=2 | leak | 18.11 (17.95–18.22) | 19.76 (19.67–20.43) | 0.92× | 1 | 0 | 1 → 1 |
| unbounded_loop/bound=4 | leak | 42.55 (34.22–45.29) | 42.88 (42.18–48.66) | 0.99× | 1 | 0 | 1 → 1 |
| unbounded_loop/bound=8 | leak | 34.50 (33.71–53.46) | 46.34 (45.70–47.87) | 0.74× | 1 | 0 | 1 → 1 |
| public_branches/1 | no_leak_within_bound | 1.82 (1.82–2.17) | 1.70 (1.67–1.74) | 1.07× | 1 | 1 | 1 → 0 |
| public_branches/2 | no_leak_within_bound | 7.82 (7.70–8.18) | 5.20 (4.90–6.11) | 1.50× | 6 | 6 | 6 → 0 |
| public_branches/4 | no_leak_within_bound | 106.25 (105.58–113.00) | 27.28 (27.06–27.43) | 3.90× | 120 | 120 | 120 → 0 |
| public_branches/6 | no_leak_within_bound | 1644.65 (1626.52–1838.18) | 134.31 (134.11–137.39) | 12.24× | 2016 | 2016 | 2016 → 0 |
| public_branches/8 | no_leak_within_bound | 27079.97 (26811.38–27421.26) | 667.56 (665.97–677.72) | 40.57× | 32640 | 32640 | 32640 → 0 |
| secret_branches/1 | leak | 1.97 (1.86–2.50) | 2.17 (2.15–2.35) | 0.91× | 1 | 0 | 1 → 1 |
| secret_branches/2 | leak | 4.44 (4.41–4.45) | 5.20 (5.19–5.32) | 0.85× | 1 | 0 | 1 → 1 |
| secret_branches/4 | leak | 19.66 (19.49–19.74) | 25.20 (25.19–25.29) | 0.78× | 1 | 0 | 1 → 1 |
| secret_branches/6 | leak | 80.84 (80.67–80.87) | 112.18 (112.07–112.23) | 0.72× | 1 | 0 | 1 → 1 |
| secret_branches/8 | leak | 325.23 (324.27–326.58) | 490.66 (490.15–492.84) | 0.66× | 1 | 0 | 1 → 1 |
| mixed_public_secret/6 | leak | 162.03 (161.70–162.27) | 254.22 (254.02–254.52) | 0.64× | 1 | 0 | 1 → 1 |
