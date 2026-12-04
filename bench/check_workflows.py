#!/usr/bin/env python3
"""bench/check_workflows.py: each workflow only arranges components (see DEVELOPING.md).

A file of workflows/ may have a docstring, imports, and functions whose body is one
`return pipeline(...)`. Any other statement fails the check: it is logic that belongs in a
component.
"""
import ast
import pathlib
import sys

problems = []
for path in sorted((pathlib.Path(__file__).resolve().parent.parent / "workflows").glob("*.py")):
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue
        if isinstance(node, ast.FunctionDef):
            body = [s for s in node.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
            if (len(body) == 1 and isinstance(body[0], ast.Return) and isinstance(body[0].value, ast.Call)
                    and getattr(body[0].value.func, "id", "") == "pipeline"):
                continue
            problems.append(f"{path.name}:{node.lineno}: {node.name} does more than return one pipeline(...)")
            continue
        problems.append(f"{path.name}:{node.lineno}: a statement that is not an import, a docstring or a workflow")
for p in problems:
    print(p)
print("workflows: only arrangements" if not problems else f"workflows: {len(problems)} problems")
sys.exit(1 if problems else 0)
