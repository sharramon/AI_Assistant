"""Replay the eval cases in `evals/` on a fresh helper session each, with today's prompts, and
say pass or fail per case: run it by hand before and after a prompt change.

    python scripts/replay_tasks.py                 every case, on the real `claude` (spends tokens)
    python scripts/replay_tasks.py --case fix-bug  one case
    python scripts/replay_tasks.py --keep          keep each run's folder (its files and transcript)
    python scripts/replay_tasks.py --program <program> [<argument> ...]   another program for `claude`

A case is a folder: `task.md` (the task's text), an optional `workspace/` (its starting files) and
`check.toml`:

    files = ["out.md"]               # must exist afterwards, in the working folder
    result_contains = ["done"]       # text the agent's final reply must contain
    max_questions = 0                # a ceiling on questions asked (default 0)
    max_tokens = 300000              # a ceiling on tokens (none without it)
    run = ["python", "-m", "pytest", "-q"]  # a command that must exit 0 there ("python": this Python)
    [[file_contains]]                # text a file must contain
    file = "out.md"
    text = ["## Decisions"]

Each case runs through the app's own parts: its workspace is copied to a temp folder, and a
`ProfileAgent` (the part every task agent is built from) is started there with the `helper` kind's
config from task_agents' `module.toml` and its prompt (`helper_prompt`), so the session gets the
same command line, tools, shared prompt block and access section as a helper in the app. It works
in Manual with `acceptEdits`: edits inside its folder ask nothing, and it may run this Python
(for a case's tests). There is no app around it: no module door, no Hub, no user. A question
(`NEED:`) therefore ends the case, and a tool outside its rules is denied at once and counted.
Never part of the test suite's real runs: the tests point `--program` at the fake `claude`.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from assistant.contracts import TURN_DONE, ReportKind, ReportTask, Result, SessionUsage, Task
from assistant.core import loader
from assistant.core.logs import SessionLogs
from assistant.infra import ProfileAgent, UsageLedger
from assistant.modules.task_agents.module import TaskAgentsModule, helper_prompt, kind_configs

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
KIND = "helper"  # the kind of helper replayed (task_agents' module.toml)
AGENT_ID = "replay"
TRANSCRIPT = "replay.jsonl"
SHELL = "PowerShell" if os.name == "nt" else "Bash"  # the tool `AgentProfile` writes its command rules for
RUN_TIMEOUT = 300.0  # seconds a case's `run` command gets
ENDS = {ReportKind.DONE: "done", ReportKind.FAILED: "failed", ReportKind.NEED: "asked"}

log = logging.getLogger("replay")


@dataclass
class Case:
    """One eval case, read from its folder."""

    name: str
    task: str
    workspace: Path
    check: dict[str, Any]


@dataclass
class Outcome:
    """How one case's run went, and what its checks found (`problems` empty: it passed)."""

    name: str
    ended: str  # done, failed, asked (it ended on a question), refused, or timed out
    seconds: float
    tokens: int
    questions: int
    cards: int
    result: str
    problems: list[str] = field(default_factory=list)
    folder: Path | None = None  # the run's folder, when kept

    @property
    def passed(self) -> bool:
        return not self.problems


def load_cases(folder: Path, only: str | None = None) -> list[Case]:
    """Every case folder in `folder` (one holding a `task.md`), by name; `only`: that one."""
    found = sorted(p for p in folder.iterdir() if (p / "task.md").is_file()) if folder.is_dir() else []
    cases = []
    for path in found:
        if only is not None and path.name != only:
            continue
        check = path / "check.toml"
        cases.append(Case(path.name, (path / "task.md").read_text(encoding="utf-8").strip(), path / "workspace",
                          tomllib.loads(check.read_text(encoding="utf-8")) if check.is_file() else {}))  # fmt: skip
    return cases


def helper_config(workspace: Path, program: list[str]) -> dict[str, Any]:
    """The `helper` kind's config as the app ships it, working in `workspace`: nothing else to read
    or write, no Chrome and no module door, plus a shell that may run this Python."""
    kind = kind_configs(loader.module_defaults(TaskAgentsModule))[KIND]
    return {**kind, "workspace": str(workspace), "read_dirs": [], "write_dirs": [], "program": program,
            "tools": f"{kind['tools']},{SHELL}", "python": sys.executable, "chrome": False, "door": False,
            "edit_note": False, "transcript": TRANSCRIPT}  # fmt: skip


class ReplayContext:
    """What one `ProfileAgent` needs of a module's context when no app is around it. It stands
    in for the Hub: the agent's reports end the case (`done`, `failed`, or a question nobody is
    there to answer), a turn that ends is done, and a permission request is denied at once.
    Tokens are tallied from the agent's `SessionUsage`, its sub-agents' included."""

    module_id = "replay"  # no such module: the agent gets no module folder

    def __init__(self, logs: SessionLogs) -> None:
        self.log = log
        self.logs = logs
        self.ledger = UsageLedger()
        self.done = asyncio.Event()
        self.ended, self.result = "", ""
        self.questions = self.cards = 0
        self.deny: Any = None  # set by the runner: answers the agent's open permission request with no
        self._answers: set[asyncio.Task] = set()

    def get_one(self, contract: type) -> None:
        return None  # no agent names to claim, no door, no page opener

    def publish(self, event: Any) -> None:
        if isinstance(event, SessionUsage):
            self.ledger.add(event)

    async def send(self, command: Any, timeout: float | None = None) -> Result:
        if not isinstance(command, ReportTask):
            return Result.not_available("the replay has no app around it")
        if command.kind is ReportKind.TURN_END:
            return Result.ok(TURN_DONE)  # nothing to wait on: no child tasks, and cards are denied at once
        if command.kind is ReportKind.PERMISSION:
            self.cards += 1
            answer = asyncio.create_task(self.deny(command.task_id))
            self._answers.add(answer)
            answer.add_done_callback(self._answers.discard)
        elif command.kind in ENDS:
            self.questions += command.kind is ReportKind.NEED
            self.ended, self.result = ENDS[command.kind], command.text
            self.done.set()
        return Result.ok()

    @property
    def tokens(self) -> int:
        return self.ledger.total()["used_tokens"]


def check(spec: dict[str, Any], work: Path, outcome: Outcome) -> list[str]:
    """What `spec` (a case's check.toml) finds wrong with a run; [] when it passed."""
    problems = []
    if outcome.ended not in ("done", "asked"):  # a question is judged by its ceiling below
        problems.append(f"the task ended {outcome.ended}" + (f": {outcome.result[:200]}" if outcome.result else ""))
    problems += [f"{name} is missing" for name in spec.get("files", []) if not (work / name).is_file()]
    problems += [f"the result doesn't contain {text!r}" for text in spec.get("result_contains", [])
                 if text not in outcome.result]  # fmt: skip
    for entry in spec.get("file_contains", []):
        file = work / entry["file"]
        content = file.read_text(encoding="utf-8", errors="replace") if file.is_file() else None
        if content is None:
            problems.append(f"{entry['file']} is missing")
        else:
            problems += [f"{entry['file']} doesn't contain {text!r}" for text in entry.get("text", []) if text not in content]
    ceiling = spec.get("max_questions", 0)
    if outcome.questions > ceiling:
        problems.append(f"it asked {outcome.questions} question(s), over the ceiling of {ceiling}: {outcome.result[:200]}")
    if "max_tokens" in spec and outcome.tokens > spec["max_tokens"]:
        problems.append(f"it used {outcome.tokens:,} tokens, over the ceiling of {spec['max_tokens']:,}")
    if run := spec.get("run"):
        problems += run_check(list(run), work)
    return problems


def run_check(command: list[str], work: Path) -> list[str]:
    """Run a case's `run` command in the working folder; a problem unless it exits 0."""
    shown = " ".join(command)
    program = sys.executable if command[0] == "python" else command[0]
    try:
        done = subprocess.run([program, *command[1:]], cwd=work, capture_output=True, text=True, timeout=RUN_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [f"`{shown}` couldn't finish: {exc}"]
    if done.returncode == 0:
        return []
    last = (done.stdout.strip() or done.stderr.strip()).splitlines()[-1:] or [""]
    return [f"`{shown}` exited {done.returncode}: {last[0]}"]


async def run_case(case: Case, program: list[str], timeout: float, keep: bool = False) -> Outcome:
    """Run one case in a temp copy of its workspace and apply its checks."""
    root = Path(tempfile.mkdtemp(prefix=f"replay-{case.name}-"))
    work = root / "workspace"
    if case.workspace.is_dir():
        shutil.copytree(case.workspace, work)
    else:
        work.mkdir()
    ctx = ReplayContext(SessionLogs(root=root / "logs"))  # its transcript: <root>/logs/replay.jsonl
    config = helper_config(work, program)
    agent = ProfileAgent(ctx, AGENT_ID, config, helper_prompt(AGENT_ID, config))
    ctx.deny = lambda task_id: agent.agent.answer_permission(task_id, False)
    started = time.monotonic()
    try:
        await agent.start()
        assigned = await agent.agent.assign(Task(id=uuid4().hex[:8], text=case.task))
        if not assigned.is_ok:
            ctx.ended, ctx.result = "refused", assigned.error or ""
        else:
            try:
                await asyncio.wait_for(ctx.done.wait(), timeout)
            except TimeoutError:
                ctx.ended = f"timed out after {timeout:g} s"
    finally:
        await agent.stop()
    outcome = Outcome(case.name, ctx.ended, time.monotonic() - started, ctx.tokens, ctx.questions, ctx.cards,
                      ctx.result, folder=root if keep else None)  # fmt: skip
    outcome.problems = check(case.check, work, outcome)
    if not keep:
        shutil.rmtree(root, ignore_errors=True)
    return outcome


def line(outcome: Outcome, width: int) -> str:
    """One case's printed line, and under it what its checks found."""
    cards = f"  {outcome.cards} denied tool request(s)" if outcome.cards else ""
    head = (f"{'PASS' if outcome.passed else 'FAIL'}  {outcome.name.ljust(width)}  {outcome.seconds:7.1f} s  "
            f"{outcome.tokens:>10,} tokens  {outcome.questions} question(s){cards}")
    kept = [f"      kept in {outcome.folder}"] if outcome.folder else []
    return "\n".join([head, *(f"      - {problem}" for problem in outcome.problems), *kept])


async def replay(cases: list[Case], program: list[str], timeout: float, keep: bool) -> list[Outcome]:
    """Run the cases one after another, printing each as it ends."""
    width = max(len(case.name) for case in cases)
    outcomes = []
    for case in cases:
        outcomes.append(await run_case(case, program, timeout, keep))
        print(line(outcomes[-1], width), flush=True)
    return outcomes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay the eval cases on a fresh helper session each")
    parser.add_argument("--evals", default=str(EVALS), help="the folder of cases (default: evals/)")
    parser.add_argument("--case", help="run only this case (its folder's name)")
    parser.add_argument("--program", nargs="+", default=["claude"], help="the claude program and its first arguments")
    parser.add_argument("--timeout", type=float, default=900.0, help="seconds one case may take (default 900)")
    parser.add_argument("--keep", action="store_true", help="keep each run's folder and print where it is")
    args = parser.parse_args(argv)
    cases = load_cases(Path(args.evals), args.case)
    if not cases:
        print(f"No case{f' {args.case!r}' if args.case else ''} in {args.evals}")
        return 2
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    outcomes = asyncio.run(replay(cases, list(args.program), args.timeout, args.keep))
    passed = sum(outcome.passed for outcome in outcomes)
    print(f"\n{passed} of {len(outcomes)} passed")
    return 0 if passed == len(outcomes) else 1


if __name__ == "__main__":
    sys.exit(main())
