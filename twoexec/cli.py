import argparse
import json
import sys
from pathlib import Path
from . import parse, replay, analyze, Limits, LanguageError


def main(argv=None):
    parser = argparse.ArgumentParser(description='Find secret-dependent branch traces.')
    parser.add_argument('program', type=Path)
    parser.add_argument('--loop-bound', type=int, default=8)
    parser.add_argument('--max-states', type=int, default=10000)
    parser.add_argument('--max-pairs', type=int, default=100000)
    parser.add_argument('--timeout-ms', type=int, default=1000)
    parser.add_argument('--baseline', action='store_true', help='disable pair optimization')
    parser.add_argument('--replay', metavar='JSON', help='concrete input object')
    args = parser.parse_args(argv)
    try:
        program = parse(args.program.read_text())
        limits = Limits(args.loop_bound, args.max_states, args.max_pairs, args.timeout_ms)
        if args.replay is not None:
            inputs = json.loads(args.replay)
            if not isinstance(inputs, dict):
                raise ValueError('replay inputs must be a JSON object')
            result = replay(program, inputs, limits.loop_bound)
            code = 0 if result['complete'] else 2
        else:
            result = analyze(program, limits, optimize=not args.baseline)
            code = {'leak': 1, 'no_leak_within_bound': 0, 'inconclusive': 2}[result['status']]
        print(json.dumps(result, indent=2))
        return code
    except (OSError, ValueError, LanguageError) as e:
        print(f'error: {e}', file=sys.stderr)
        return 3
