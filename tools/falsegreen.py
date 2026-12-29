
"""FalseGreen compares Python syntax trees without importing project code."""

import argparse
import ast
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args])


def truth(node):
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return any(not isinstance(x, ast.Starred) for x in node.elts)
    if isinstance(node, ast.Dict):
        return any(k is not None for k in node.keys)
    if isinstance(node, ast.Constant):
        return bool(node.value)
    return isinstance(node, (ast.Lambda, ast.GeneratorExp))


MOCK_METHODS = {
    "assert_called", "assert_called_once", "assert_called_with",
    "assert_called_once_with", "assert_any_call", "assert_has_calls",
    "assert_not_called", "assert_awaited", "assert_awaited_once",
    "assert_awaited_with", "assert_awaited_once_with", "assert_any_await",
    "assert_has_awaits", "assert_not_awaited",
}


def mock_references(body, inherited=None):
    """Follow simple imports and bindings in a single straight-line scope."""
    bindings = dict(inherited or {})

    for stmt in body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bindings.pop(stmt.name, None)
            child = {k: v for k, v in bindings.items() if v != "instance"}

            if not isinstance(stmt, ast.ClassDef):
                for arg in ast.walk(stmt.args):
                    if isinstance(arg, ast.arg):
                        child.pop(arg.arg, None)

            yield from mock_references(stmt.body, child)

        elif isinstance(stmt, (ast.ImportFrom, ast.Import)):
            for item in stmt.names:
                name = item.asname or item.name.split(".")[0]
                bindings.pop(name, None)

                if isinstance(stmt, ast.ImportFrom) and not stmt.level:
                    if (
                        stmt.module == "unittest.mock"
                        and item.name in {"Mock", "MagicMock", "AsyncMock"}
                    ):
                        bindings[name] = "factory"
                    elif stmt.module == "unittest" and item.name == "mock":
                        bindings[name] = "module"

                elif item.name == "unittest.mock" and item.asname:
                    bindings[name] = "module"

        elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            fn = stmt.value.func if isinstance(stmt.value, ast.Call) else None

            factory = (
                isinstance(fn, ast.Name)
                and bindings.get(fn.id) == "factory"
            ) or (
                isinstance(fn, ast.Attribute)
                and isinstance(fn.value, ast.Name)
                and bindings.get(fn.value.id) == "module"
                and fn.attr in {"Mock", "MagicMock", "AsyncMock"}
            )

            for target in targets:
                if isinstance(target, ast.Name) and factory:
                    bindings[target.id] = "instance"
                else:
                    for name in ast.walk(target):
                        if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store):
                            bindings.pop(name.id, None)

        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Attribute):
            attr = stmt.value

            if (
                attr.attr in MOCK_METHODS
                and isinstance(attr.value, ast.Name)
                and bindings.get(attr.value.id) == "instance"
            ):
                yield attr.lineno, "FG04", ast.dump(attr)

        else:
            # Drop uncertain bindings after branches, deletes or named expressions.
            for item in ast.walk(stmt):
                if isinstance(item, ast.Name) and isinstance(item.ctx, (ast.Store, ast.Del)):
                    bindings.pop(item.id, None)


def assertions(data, path):
    tree = ast.parse(data, filename=path)

    yield from mock_references(tree.body)

    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            test = node.test

        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "self"
            and node.func.attr in ("assertTrue", "assertIsNotNone")
            and node.args
        ):
            test = node.args[0]

            if node.func.attr == "assertIsNotNone":
                if isinstance(test, ast.Compare):
                    yield node.lineno, "FG03", ast.dump(test)
                continue

        else:
            continue

        if truth(test):
            yield test.lineno, "FG01", ast.dump(test)

        elif isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
            for term in test.values:
                if truth(term):
                    yield term.lineno, "FG02", ast.dump(test)
                    break


def assertion_records(data, path):
    """Collect comparable assertions, grouped by their containing function."""
    tree = ast.parse(data, filename=path)
    records = []

    def visit_scope(statements, function_name):
        for node in statements:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit_scope(node.body, node.name)
                continue

            if isinstance(node, ast.ClassDef):
                visit_scope(node.body, function_name)
                continue

            if isinstance(node, ast.Assert):
                test = node.test

                if (
                    isinstance(test, ast.Compare)
                    and len(test.ops) == 1
                    and len(test.comparators) == 1
                    and isinstance(test.ops[0], ast.Eq)
                    and isinstance(test.comparators[0], ast.Constant)
                ):
                    records.append((
                        function_name,
                        "strong",
                        ast.dump(test.left),
                        node.lineno,
                    ))

                elif (
                    isinstance(test, ast.Compare)
                    and len(test.ops) == 1
                    and len(test.comparators) == 1
                    and isinstance(test.ops[0], ast.IsNot)
                    and isinstance(test.comparators[0], ast.Constant)
                    and test.comparators[0].value is None
                ):
                    records.append((
                        function_name,
                        "weak",
                        ast.dump(test.left),
                        node.lineno,
                    ))

            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                call = node.value
                func = call.func

                if (
                    isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "self"
                    and len(call.args) >= 1
                ):
                    if (
                        func.attr == "assertEqual"
                        and len(call.args) >= 2
                        and isinstance(call.args[1], ast.Constant)
                    ):
                        records.append((
                            function_name,
                            "strong",
                            ast.dump(call.args[0]),
                            node.lineno,
                        ))

                    elif func.attr == "assertIsNotNone":
                        records.append((
                            function_name,
                            "weak",
                            ast.dump(call.args[0]),
                            node.lineno,
                        ))

            # Visit control-flow blocks without entering nested functions.
            elif isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While)):
                visit_scope(node.body, function_name)
                visit_scope(node.orelse, function_name)

            elif isinstance(node, (ast.With, ast.AsyncWith)):
                visit_scope(node.body, function_name)

            elif isinstance(node, (ast.Try,)):
                visit_scope(node.body, function_name)
                visit_scope(node.orelse, function_name)
                visit_scope(node.finalbody, function_name)
                for handler in node.handlers:
                    visit_scope(handler.body, function_name)

    visit_scope(tree.body, "<module>")
    return records


def weakened_assertions(old_data, new_data, path):
    """Find equality assertions replaced by non-None assertions."""
    if not old_data or not new_data:
        return []

    old_records = assertion_records(old_data, path)
    new_records = assertion_records(new_data, path)

    strong = Counter(
        (function_name, expression)
        for function_name, kind, expression, line in old_records
        if kind == "strong"
    )

    findings = []

    for function_name, kind, expression, line in new_records:
        if kind != "weak":
            continue

        key = (function_name, expression)

        if strong[key] > 0:
            findings.append((line, "FG05", expression))
            strong[key] -= 1

    return findings


FIX = {
    "FG01": "Always truthy. Assert the condition directly and put any message outside the tuple.",
    "FG02": "A truthy OR fallback hides failure. Remove it and use a separate assertion message.",
    "FG03": "A comparison can return False and still be non-None. Use assertTrue for the condition.",
    "FG04": "Mock assertion referenced but never called. Call the method with the expected arguments.",
    "FG05": "Assertion weakened. The original equality check was replaced by a weaker non-None check.",
}


def scan(base):
    old = {}

    if base:
        revision = git(
            "rev-parse", "--verify", "--end-of-options",
            base + "^{commit}"
        ).strip().decode()

        changed = set(
            git(
                "diff", "--no-ext-diff", "--no-renames",
                "--name-only", "-z", revision, "--", "*.py"
            ).split(b"\0")
        )

        for entry in git("ls-tree", "-rz", revision).split(b"\0"):
            if entry:
                meta, name = entry.split(b"\t", 1)

                if meta.startswith(b"100"):
                    old[os.fsdecode(name)] = meta.split()[2].decode()

    hits = []
    count = 0

    for raw in git("ls-files", "-z", "--", "*.py").split(b"\0"):
        if base and raw not in changed:
            continue

        path = os.fsdecode(raw)
        file = Path(path)

        if (
            not path
            or file.is_symlink()
            or any(p.is_symlink() for p in file.parents)
            or not file.is_file()
        ):
            continue

        data = file.read_bytes()

        prior = (
            git("cat-file", "blob", old[path])
            if path in old
            else b""
        )

        if prior == data:
            continue

        count += 1

        try:
            previous_assertions = Counter(
                (rule, key)
                for _, rule, key in assertions(prior, path)
            )
        except SyntaxError:
            previous_assertions = Counter()

        for line, rule, key in assertions(data, path):
            if previous_assertions[rule, key] <= 0:
                hits.append((path, line, rule))

            previous_assertions[rule, key] -= 1

        try:
            fg05_findings = weakened_assertions(prior, data, path)
            for line, rule, key in fg05_findings:
                hits.append((path, line, rule))
        except SyntaxError:
            pass

    return count, sorted(hits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--base",
        default=os.getenv("CHAINGUARD_BASE_REVISION"),
    )

    mode.add_argument(
        "--all",
        action="store_true",
        help="audit all tracked Python files",
    )

    args = parser.parse_args()
    count, hits = scan(None if args.all else args.base)

    for i, (path, line, rule) in enumerate(hits):
        safe = re.sub(
            r"[^a-zA-Z0-9_./ +@-]",
            lambda m: "%%%02X" % ord(m[0]),
            path,
        )

        if i >= len(hits) - 50:
            print(
                f"::error file={safe},line={line},"
                f"title=FalseGreen {rule}::{FIX[rule]}"
            )
        else:
            print(f"{safe}:{line} {rule} {FIX[rule]}")

    print("::sandbox-summary::")
    print(
        f"FalseGreen {'FAIL' if hits else 'PASS'} | "
        f"{len(hits)} finding{'s' if len(hits) != 1 else ''} | "
        f"{count} Python file{'s' if count != 1 else ''} analyzed"
    )

    for rule, total in sorted(Counter(h[2] for h in hits).items()):
        print(f"- {rule} x {total} - {FIX[rule]}")

    print("::end-sandbox-summary::")
    return int(bool(hits))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (SyntaxError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        print("FalseGreen could not finish", ascii(str(exc)), file=sys.stderr)
        sys.exit(2)

