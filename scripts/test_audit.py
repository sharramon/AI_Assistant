"""The test cleanup that needs no judgement (the `tests` skill, "Removing a feature").

Three lists:

1. Dead code kept alive by tests: a function or class under `src/` that no other source line
   names, only test files. Delete it with its tests, or say who uses it on its `def` line:
   `# audit: used by <what>`.
2. Tripwires past their date: a test file line `# tripwire: delete when <note> is archived`
   whose note is in `docs/next-steps/archive/`.
3. Slow tests: with `--junit <file>` (from `pytest --junitxml=<file>`), every test over
   `--slow` seconds (1.0) with no `# slow: <why>` comment in or just above it.

Exit code 1 if list 1 or 2 has an entry. List 3 is only printed: CI machines are slower.

    python scripts/test_audit.py [--junit junit.xml] [--slow 1.0]
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEEP = re.compile(r"#\s*audit: used by ")
TRIPWIRE = re.compile(r"#\s*tripwire: delete when (\S+?)(?:\.md)? is archived")
SLOW_NOTE = re.compile(r"#\s*slow:")
SKIPPED = {"workspace", "__pycache__", ".venv", "node_modules"}


def is_test_file(path: Path) -> bool:
    """A test file, a test helper beside the tests, or the shared test kit."""
    parts = path.parts
    return "tests" in parts or "testkit" in parts or path.name in ("conftest.py",)


def python_files(root: Path) -> tuple[list[Path], list[Path]]:
    """(`source`, `tests`): every `.py` under `src/` and `scripts/`, and every test file."""
    source: list[Path] = []
    tests: list[Path] = []
    for folder in ("src", "scripts", "tests"):
        for path in sorted((root / folder).rglob("*.py")) if (root / folder).is_dir() else []:
            if SKIPPED & set(path.relative_to(root).parts):
                continue
            (tests if is_test_file(path.relative_to(root)) else source).append(path)
    root_conftest = root / "conftest.py"
    if root_conftest.is_file():
        tests.append(root_conftest)
    return source, tests


def words(text: str) -> dict[str, int]:
    """How often each identifier-like word is in `text`."""
    found: dict[str, int] = {}
    for word in re.findall(r"[A-Za-z_]\w*", text):
        found[word] = found.get(word, 0) + 1
    return found


def test_only_code(root: Path) -> list[str]:
    """`path:line name` for each function or class that source names once (its own `def`) and a test names."""
    source, tests = python_files(root)
    texts = {path: path.read_text(encoding="utf-8-sig") for path in source}
    in_source: dict[str, int] = {}
    for text in texts.values():
        for word, count in words(text).items():
            in_source[word] = in_source.get(word, 0) + count
    in_tests = words("\n".join(path.read_text(encoding="utf-8-sig") for path in tests))
    found = []
    for path, text in texts.items():
        lines = text.splitlines()
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            name = node.name
            if name.startswith("__") or in_source.get(name, 0) > 1 or not in_tests.get(name):
                continue
            if node.decorator_list:  # registered by its decorator (a menu item, a route), not by name
                continue
            if KEEP.search(lines[node.lineno - 1]):
                continue
            found.append(f"{path.relative_to(root).as_posix()}:{node.lineno} {name}")
    return sorted(found)


def expired_tripwires(root: Path) -> list[str]:
    """`path:line note` for each tripwire comment whose note is archived."""
    archive = root / "docs" / "next-steps" / "archive"
    found = []
    for path in python_files(root)[1]:
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            match = TRIPWIRE.search(line)
            if match and (archive / f"{match[1]}.md").is_file():
                found.append(f"{path.relative_to(root).as_posix()}:{number} {match[1]}")
    return found


def slow_tests(root: Path, junit: Path, limit: float) -> list[str]:
    """`seconds test` for each test in the junit report over `limit` with no `# slow:` comment."""
    found = []
    for case in ET.parse(junit).getroot().iter("testcase"):
        seconds = float(case.get("time") or 0)
        if seconds <= limit:
            continue
        path = root / (str(case.get("classname")).replace(".", "/") + ".py")
        name = str(case.get("name")).partition("[")[0]
        if path.is_file() and _has_slow_note(path, name):
            continue
        found.append(f"{seconds:6.1f}s {path.relative_to(root).as_posix()}::{case.get('name')}")
    return sorted(found, reverse=True)


def _has_slow_note(path: Path, name: str) -> bool:
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            first = min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 2
            return any(SLOW_NOTE.search(line) for line in lines[max(first, 0):node.end_lineno])
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--junit", type=Path, help="a pytest --junitxml report, for the slow list")
    parser.add_argument("--slow", type=float, default=1.0, help="seconds a test may take (default 1.0)")
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    dead = test_only_code(args.root)
    tripwires = expired_tripwires(args.root)
    lists = [("Code only tests name (delete it with its tests, or mark it '# audit: used by <what>')", dead),
             ("Tripwires whose note is archived (delete the test)", tripwires)]  # fmt: skip
    if args.junit:
        lists.append((f"Tests over {args.slow:g} s with no '# slow: <why>' comment (not a failure)",
                      slow_tests(args.root, args.junit, args.slow)))  # fmt: skip
    for title, items in lists:
        print(f"{title}: {len(items)}")
        for item in items:
            print(f"  {item}")
    return 1 if dead or tripwires else 0


if __name__ == "__main__":
    sys.exit(main())
