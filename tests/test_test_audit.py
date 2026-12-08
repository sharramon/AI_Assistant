"""scripts/test_audit.py: the cleanup lists that need no judgement (the `tests` skill)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "test_audit.py"
spec = importlib.util.spec_from_file_location("test_audit_script", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_code_only_a_test_names_is_listed_and_fails_the_run(tmp_path, capsys):
    write(tmp_path, "src/app/tools.py", (
        "def used():\n    return 1\n\n"
        "def only_tested():\n    return 2\n\n"
        "def kept():  # audit: used by the loader, by name\n    return 3\n\n"
        "def untested():\n    return used()\n"))  # fmt: skip
    write(tmp_path, "src/app/tests/test_tools.py", "from app.tools import kept, only_tested, used\n")
    assert audit.test_only_code(tmp_path) == ["src/app/tools.py:4 only_tested"]
    assert audit.main(["--root", str(tmp_path)]) == 1
    assert "only_tested" in capsys.readouterr().out
    write(tmp_path, "src/app/other.py", "from app.tools import only_tested\n")  # a real user: no longer dead
    assert audit.main(["--root", str(tmp_path)]) == 0


def test_a_tripwire_is_listed_once_its_note_is_archived(tmp_path):
    write(tmp_path, "tests/test_move.py", "# tripwire: delete when the-move is archived\ndef test_moved():\n    pass\n")
    write(tmp_path, "docs/next-steps/the-move.md", "# The move\n")
    assert audit.expired_tripwires(tmp_path) == []
    write(tmp_path, "docs/next-steps/archive/the-move.md", "# The move\n")
    assert audit.expired_tripwires(tmp_path) == ["tests/test_move.py:1 the-move"]
    assert audit.main(["--root", str(tmp_path)]) == 1


def test_a_slow_test_is_listed_unless_it_says_why(tmp_path):
    write(tmp_path, "tests/test_speed.py", (
        "def test_quick():\n    pass\n\n"
        "def test_slow():\n    pass\n\n"
        "# slow: starts the real server\ndef test_slow_with_a_reason():\n    pass\n"))  # fmt: skip
    cases = "".join(f'<testcase classname="tests.test_speed" name="{name}" time="{time}"/>'
                    for name, time in (("test_quick", 0.1), ("test_slow[a]", 2.5), ("test_slow_with_a_reason", 3.0)))  # fmt: skip
    write(tmp_path, "junit.xml", f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
    assert audit.slow_tests(tmp_path, tmp_path / "junit.xml", 1.0) == ["   2.5s tests/test_speed.py::test_slow[a]"]
    assert audit.main(["--root", str(tmp_path), "--junit", str(tmp_path / "junit.xml")]) == 0  # slow never fails it
