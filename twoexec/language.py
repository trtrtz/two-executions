"""A typed imperative subset of Python syntax; never executes Python code."""
import ast
import keyword
import re
from dataclasses import dataclass


class LanguageError(ValueError):
    pass


@dataclass
class Program:
    inputs: dict
    body: list


def parse(source):
    inputs = {}
    lines = source.splitlines()
    for i, line in enumerate(lines):
        m = re.fullmatch(r'(public|secret)\s+([A-Za-z_]\w*)\s*:\s*(int|bool)\s*(?:#.*)?', line)
        if m:
            visibility, name, kind = m.groups()
            if keyword.iskeyword(name):
                raise LanguageError(f'line {i + 1}: reserved input name {name}')
            if name in inputs:
                raise LanguageError(f'line {i + 1}: duplicate input {name}')
            inputs[name] = (visibility, kind)
            lines[i] = 'pass'  # Preserve original source locations.
    try:
        tree = ast.parse('\n'.join(lines))
    except SyntaxError as e:
        raise LanguageError(f'line {e.lineno}: {e.msg}') from e
    env = {n: k for n, (_, k) in inputs.items()}
    validate_block(tree.body, env)
    return Program(inputs, tree.body)


def fail(node, message):
    raise LanguageError(f'line {node.lineno}: {message}')


def expr_type(node, env):
    if isinstance(node, ast.Constant) and type(node.value) in (int, bool):
        return 'bool' if type(node.value) is bool else 'int'
    if isinstance(node, ast.Name):
        if node.id not in env:
            fail(node, f'variable {node.id!r} is not definitely assigned')
        return env[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
        if expr_type(node.left, env) == expr_type(node.right, env) == 'int':
            return 'int'
    elif isinstance(node, ast.UnaryOp):
        kind = expr_type(node.operand, env)
        if isinstance(node.op, ast.Not) and kind == 'bool':
            return 'bool'
        if isinstance(node.op, (ast.USub, ast.UAdd)) and kind == 'int':
            return 'int'
    elif isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        if all(expr_type(x, env) == 'bool' for x in node.values):
            return 'bool'
    elif isinstance(node, ast.Compare) and len(node.ops) == 1:
        left, right = expr_type(node.left, env), expr_type(node.comparators[0], env)
        if left == right and (isinstance(node.ops[0], (ast.Eq, ast.NotEq)) or
                              left == 'int' and isinstance(node.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE))):
            return 'bool'
    fail(node, 'unsupported expression or incompatible operand types')


def validate_block(body, env):
    for node in body:
        if isinstance(node, ast.Pass):
            continue
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            kind = expr_type(node.value, env)
            if name in env and env[name] != kind:
                fail(node, 'assignment changes variable type')
            env[name] = kind
        elif isinstance(node, (ast.If, ast.While)):
            if expr_type(node.test, env) != 'bool':
                fail(node, 'condition must be Boolean')
            a, b = env.copy(), env.copy()
            validate_block(node.body, a)
            if isinstance(node, ast.While):
                if node.orelse:
                    fail(node, 'while-else is unsupported')
            else:
                validate_block(node.orelse, b)
                for name in a.keys() & b.keys():
                    if a[name] != b[name]:
                        fail(node, f'inconsistent type for {name}')
                    env[name] = a[name]
        else:
            fail(node, 'unsupported statement')


def evaluate(node, env, symbolic=False):
    """Pure total expressions; Boolean connectives add no trace events."""
    if isinstance(node, ast.Constant):
        if symbolic:
            import z3
            return z3.BoolVal(node.value) if type(node.value) is bool else z3.IntVal(node.value)
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.UnaryOp):
        x = evaluate(node.operand, env, symbolic)
        if isinstance(node.op, ast.Not):
            if symbolic:
                import z3
                return z3.Not(x)
            return not x
        return -x if isinstance(node.op, ast.USub) else x
    if isinstance(node, ast.BoolOp):
        xs = [evaluate(x, env, symbolic) for x in node.values]
        if symbolic:
            import z3
            return z3.And(*xs) if isinstance(node.op, ast.And) else z3.Or(*xs)
        return all(xs) if isinstance(node.op, ast.And) else any(xs)
    left = evaluate(node.left, env, symbolic)
    if isinstance(node, ast.BinOp):
        right = evaluate(node.right, env, symbolic)
        if isinstance(node.op, ast.Add): return left + right
        if isinstance(node.op, ast.Sub): return left - right
        return left * right
    right = evaluate(node.comparators[0], env, symbolic)
    op = node.ops[0]
    if isinstance(op, ast.Eq): return left == right
    if isinstance(op, ast.NotEq): return left != right
    if isinstance(op, ast.Lt): return left < right
    if isinstance(op, ast.LtE): return left <= right
    if isinstance(op, ast.Gt): return left > right
    return left >= right
