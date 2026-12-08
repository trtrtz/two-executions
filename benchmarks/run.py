"""Run from the project root: python -m benchmarks.run --output results.json"""
import argparse
import json
import platform
from pathlib import Path
import z3
from twoexec import parse, analyze, Limits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', type=Path, default=Path('benchmark-results.json'))
    args = ap.parse_args()
    rows = []
    expected = {'secret_branch': 'leak', 'public_branch': 'no_leak_within_bound',
                'repaired': 'no_leak_within_bound', 'secret_loop': 'leak',
                'fixed_loop': 'no_leak_within_bound', 'early_exit': 'leak',
                'early_exit_repaired': 'no_leak_within_bound', 'unbounded_loop': 'leak'}
    for path in sorted(Path(__file__).parent.glob('*.tiny')):
        for bound in (0, 2, 4, 8):
            result = analyze(parse(path.read_text()), Limits(loop_bound=bound))
            if bound == 8 and result['status'] != expected[path.stem]:
                raise AssertionError(f'{path.stem}: {result["status"]}')
            rows.append({'name': path.stem, 'size': None, **result})
    # Scale the number of independent secret-dependent branch sites.
    for size in (1, 2, 4, 6, 8):
        source = '\n'.join(f'secret s{i}: bool' for i in range(size)) + '\n'
        source += '\n'.join(f'if s{i}:\n    x = 1\nelse:\n    x = 0' for i in range(size))
        rows.append({'name': 'independent_branches', 'size': size,
                     **analyze(parse(source))})
    payload = {'python': platform.python_version(), 'z3': z3.get_version_string(),
               'platform': platform.platform(), 'runs': rows}
    args.output.write_text(json.dumps(payload, indent=2) + '\n')
    for row in rows:
        print(f'{row["name"]:24} bound={row["limits"]["loop_bound"]} '
              f'size={str(row["size"]):4} {row["status"]:22} '
              f'paths={row["stats"]["paths"]:4} seconds={row["stats"]["seconds"]:.4f}')


if __name__ == '__main__':
    main()
