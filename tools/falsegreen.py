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
                    if stmt.module == "unittest.mock" and item.name in {"Mock", "MagicMock", "AsyncMock"}:
                        bindings[name] = "factory"
                    elif stmt.module == "unittest" and item.name == "mock":
                        bindings[name] = "module"
                elif item.name == "unittest.mock" and item.asname:
                    bindings[name] = "module"
        elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            fn = stmt.value.func if isinstance(stmt.value, ast.Call) else None
            factory = (isinstance(fn, ast.Name) and bindings.get(fn.id) == "factory") or (
                isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name)
                and bindings.get(fn.value.id) == "module"
                and fn.attr in {"Mock", "MagicMock", "AsyncMock"})
            for target in targets:
                if isinstance(target, ast.Name) and factory:
                    bindings[target.id] = "instance"
                else:
                    for name in ast.walk(target):
                        if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store):
                            bindings.pop(name.id, None)
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Attribute):
            attr = stmt.value
            if (attr.attr in MOCK_METHODS and isinstance(attr.value, ast.Name)
                    and bindings.get(attr.value.id) == "instance"):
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
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and isinstance(node.func.value, ast.Name) and node.func.value.id == "self"
              and node.func.attr in ("assertTrue", "assertIsNotNone") and node.args):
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


FIX = {
    "FG04": "Mock assertion referenced but never called. Call the method with the expected arguments.",
    "FG01": "Always truthy. Assert the condition directly and put any message outside the tuple.",
    "FG02": "A truthy OR fallback hides failure. Remove it and use a separate assertion message.",
    "FG03": "A comparison can return False and still be non-None. Use assertTrue for the condition.",
}


def scan(base):
    old = {}
    if base:
        revision = git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip().decode()
        changed = set(git("diff", "--no-ext-diff", "--no-renames", "--name-only",
                          "-z", revision, "--", "*.py").split(b"\0"))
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
        if not path or file.is_symlink() or any(p.is_symlink() for p in file.parents) or not file.is_file():
            continue
        data = file.read_bytes()
        prior = git("cat-file", "blob", old[path]) if path in old else b""
        if prior == data:
            continue
        count += 1
        try:
            seen = Counter((rule, key) for _, rule, key in assertions(prior, path))
        except SyntaxError:
            seen = Counter()
        for line, rule, key in assertions(data, path):
            if seen[rule, key] <= 0:
                hits.append((path, line, rule))
            seen[rule, key] -= 1
    return count, sorted(hits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--base", default=os.getenv("CHAINGUARD_BASE_REVISION"))
    mode.add_argument("--all", action="store_true", help="audit all tracked Python files")
    args = parser.parse_args()
    count, hits = scan(None if args.all else args.base)
    for i, (path, line, rule) in enumerate(hits):
        safe = re.sub(r"[^a-zA-Z0-9_./ +@-]", lambda m: "%%%02X" % ord(m[0]), path)
        if i >= len(hits) - 50:
            print(f"::error file={safe},line={line},title=FalseGreen {rule}::{FIX[rule]}")
        else:
            print(f"{safe}:{line} {rule} {FIX[rule]}")
    print("::sandbox-summary::")
    print(f"FalseGreen {'FAIL' if hits else 'PASS'} | {len(hits)} finding{'s' if len(hits) != 1 else ''} | "
          f"{count} Python file{'s' if count != 1 else ''} analyzed")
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
