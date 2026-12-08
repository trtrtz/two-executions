"""Independent concrete control-flow interpreter."""
import ast
from .language import evaluate, LanguageError


def replay(program, inputs, loop_bound=8, max_steps=10000):
    if loop_bound < 0 or max_steps < 1:
        raise ValueError('invalid replay limits')
    if set(inputs) != set(program.inputs):
        raise LanguageError('provide exactly the declared inputs')
    for name, (_, kind) in program.inputs.items():
        if type(inputs[name]) is not (int if kind == 'int' else bool):
            raise LanguageError(f'wrong input type for {name}')
    env, trace, steps = dict(inputs), [], 0

    def run(body):
        nonlocal steps
        for node in body:
            steps += 1
            if steps > max_steps:
                raise RuntimeError('step_limit')
            if isinstance(node, ast.Assign):
                env[node.targets[0].id] = evaluate(node.value, env)
            elif isinstance(node, ast.If):
                outcome = evaluate(node.test, env)
                trace.append((node.lineno, node.col_offset, outcome))
                run(node.body if outcome else node.orelse)
            elif isinstance(node, ast.While):
                count = 0
                while True:
                    steps += 1
                    if steps > max_steps:
                        raise RuntimeError('step_limit')
                    outcome = evaluate(node.test, env)
                    trace.append((node.lineno, node.col_offset, outcome))
                    if not outcome:
                        break
                    if count >= loop_bound:
                        raise RuntimeError('loop_bound')
                    count += 1
                    run(node.body)
    reason = None
    try:
        run(program.body)
    except RuntimeError as e:
        reason = str(e)
    return {'environment': env, 'trace': trace, 'complete': reason is None, 'reason': reason}
