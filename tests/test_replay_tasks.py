"""scripts/replay_tasks.py against the fake `claude` (never the real one): a case that passes, a
case that fails with its reasons and a non-zero exit, and the three starter cases as they load."""

import importlib.util
import sys
from pathlib import Path

from assistant.testkit import FAKE

ROOT = Path(__file__).resolve().parents[1]


def script():
    spec = importlib.util.spec_from_file_location("replay_tasks", ROOT / "scripts" / "replay_tasks.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look their module up by name
    spec.loader.exec_module(module)
    return module


def case(evals: Path, name: str, task: str, check: str, files: dict[str, str] | None = None) -> None:
    folder = evals / name
    folder.mkdir(parents=True)
    (folder / "task.md").write_text(task, encoding="utf-8")
    (folder / "check.toml").write_text(check, encoding="utf-8")
    for path, text in (files or {}).items():
        (folder / "workspace" / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / "workspace" / path).write_text(text, encoding="utf-8")


def test_a_case_passes_on_the_fake_claude(tmp_path, capsys):
    replay = script()
    evals = tmp_path / "evals"
    # The fake's reply is the task's own text, and it writes nothing: the file is one it started with.
    case(evals, "echo", "Say the word marmalade", files={"notes/start.txt": "here from the start"},
         check='files = ["notes/start.txt"]\nresult_contains = ["marmalade"]\nmax_questions = 0\nmax_tokens = 5000\n'
               'run = ["python", "-c", "import pathlib; assert pathlib.Path(\'notes/start.txt\').is_file()"]\n'
               '[[file_contains]]\nfile = "notes/start.txt"\ntext = ["from the start"]\n')  # fmt: skip
    assert replay.main(["--evals", str(evals), "--program", *FAKE]) == 0
    out = capsys.readouterr().out
    assert "PASS  echo" in out and "0 question(s)" in out and "1 of 1 passed" in out
    tokens = int(next(line for line in out.splitlines() if line.startswith("PASS")).split(" tokens")[0].split()[-1].replace(",", ""))
    assert 0 < tokens <= 5000  # the fake's one turn, tallied from its SessionUsage


def test_a_failing_case_names_what_failed_and_exits_non_zero(tmp_path, capsys):
    replay = script()
    evals = tmp_path / "evals"
    case(evals, "ask", "ASKME before you start", check='files = ["made.txt"]\nmax_questions = 0\n')
    case(evals, "tokens", "Say hello", check='result_contains = ["goodbye"]\nmax_tokens = 10\nrun = ["python", "-c", "raise SystemExit(3)"]\n')
    assert replay.main(["--evals", str(evals), "--program", *FAKE]) == 1
    out = capsys.readouterr().out
    assert "FAIL  ask" in out and "made.txt is missing" in out
    assert "it asked 1 question(s), over the ceiling of 0" in out and "Which style?" in out
    assert "FAIL  tokens" in out and "the result doesn't contain 'goodbye'" in out
    assert "over the ceiling of 10" in out and "exited 3" in out and "0 of 2 passed" in out
    # --case runs one; an unknown one runs nothing.
    assert replay.main(["--evals", str(evals), "--program", *FAKE, "--case", "tokens"]) == 1
    assert "0 of 1 passed" in capsys.readouterr().out
    assert replay.main(["--evals", str(evals), "--program", *FAKE, "--case", "nope"]) == 2


def test_the_three_starter_cases_load_and_need_only_their_own_files():
    replay = script()
    cases = {c.name: c for c in replay.load_cases(ROOT / "evals")}
    assert set(cases) == {"fix-bug", "slugify", "summarise"}
    for found in cases.values():
        assert found.task and found.workspace.is_dir() and found.check.get("max_questions") == 0
        assert found.check.get("max_tokens", 0) > 0 and found.check.get("files")
        assert "http" not in found.task  # no network, no outside service
    assert cases["fix-bug"].check["run"] == ["python", "-m", "pytest", "-q"]
    # The replayed helper: the shipped kind's tools plus a shell for this Python, no Chrome, no door.
    config = replay.helper_config(ROOT / "anywhere", ["claude"])
    assert config["tools"].startswith("Read,Write,Edit,Glob,Grep,") and config["python"] == sys.executable
    assert config["chrome"] is False and config["door"] is False and config["permission_mode"] == "acceptEdits"
