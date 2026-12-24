"""A phase's plan and commits, read from git only."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from _common import CHECKLIST, EMPTY_TREE, git

UNSIGNED = ["-c", "user.name=clean-dev", "-c", "user.email=clean-dev@localhost"]


class PhaseError(Exception):
    """The phase can't be read; the message says what to do."""


@dataclass(frozen=True)
class Commit:
    sha: str
    subject: str
    body: str
    task: str  # P07-T03, or empty for Plan, Review, and Close
    prep: bool  # a behavior-free reshape committed before its task
    pending: bool = False  # staged, not committed

    @property
    def label(self) -> str:
        return f"{'staged' if self.pending else self.sha[:8]} {self.subject[:50]}"


@dataclass
class Phase:
    root: Path
    pid: str
    commits: list[Commit]
    base: str = ""
    early_code: list[Commit] = field(default_factory=list)  # code committed before the first task

    @property
    def end(self) -> str:
        """The phase's last commit, so later work stays out of a finished phase."""
        return self.commits[-1].sha

    @property
    def tasks(self) -> list[Commit]:
        return [commit for commit in self.commits if commit.task]

    @property
    def first_task(self) -> str:
        return self.tasks[0].task

    @cached_property
    def plan_path(self) -> str:
        return find_plan(self.root, self.end, self.pid)

    @cached_property
    def plan(self) -> str:
        return show(self.root, self.end, self.plan_path) or ""

    @cached_property
    def plan_added(self) -> str:
        added = git(self.root, "log", "--diff-filter=A", "--format=%H", self.end, "--", self.plan_path).split() if self.plan_path else []
        return added[-1] if added else ""

    @cached_property
    def planned_tasks(self) -> dict[str, tuple[bool, str]]:
        """Each checklist task's box and title."""
        return checklist(self.plan)

    @cached_property
    def touches(self) -> list[str]:
        line = next((line for line in self.plan.splitlines() if line.startswith("Touches:")), "")
        return re.findall(r"`([^`]+)`", line)


def read_phase(root: Path, pid: str, staged: bool = False) -> Phase:
    commits = phase_commits(root, pid)
    if staged:
        commits.append(staged_commit(root, pid))
    phase = Phase(root, pid, commits)
    if not phase.tasks:
        raise PhaseError(f"no commits whose subject starts with '{pid}-T'; before the first one, stage the task and pass --staged")
    first = commits.index(phase.tasks[0])
    phase.early_code = [commit for commit in commits[:first] if touches_code(root, commit)]
    phase.base = parent(root, (phase.early_code or phase.tasks)[0].sha)
    return phase


def phase_commits(root: Path, pid: str) -> list[Commit]:
    log = git(root, "log", "--reverse", "--format=%H%x1f%s%x1f%b%x1e", "-E", f"--grep=^{pid}([ -]|$)")
    commits = []
    for record in filter(None, (part.strip("\n") for part in log.split("\x1e"))):
        sha, subject, body = record.split("\x1f", 2)
        if re.match(rf"{pid}([ -]|$)", subject):  # --grep also matches the body
            task = re.match(rf"({pid}-T\d{{2}})\b( prep:)?", subject)
            commits.append(Commit(sha, subject, body, task.group(1) if task else "", bool(task and task.group(2))))
    return commits


def staged_commit(root: Path, pid: str) -> Commit:
    """Wrap the staged files in a commit object that no branch points at, so every check can read it."""
    tree = git(root, "write-tree").strip()
    plan_path = find_plan(root, tree, pid)
    ticked = [(tid, title) for tid, (done, title) in checklist(show(root, tree, plan_path)).items()
              if done and not checklist(show(root, "HEAD", plan_path)).get(tid, (False, ""))[0]]
    if not ticked:
        raise PhaseError("no newly finished task is staged; tick its box in the plan, `git add` the task, and run this again")
    tid, title = ticked[0]
    sha = git(root, *UNSIGNED, "commit-tree", tree, "-p", "HEAD", "-m", f"{tid} {title}").strip()
    return Commit(sha, f"{tid} {title}", "", tid, prep=False, pending=True)


def unstaged_files(root: Path) -> list[str]:
    status = git(root, "status", "--porcelain", "--untracked-files=all").splitlines()
    return [line[3:] for line in status if line[1] != " "]


def find_plan(root: Path, rev: str, pid: str) -> str:
    listed = git(root, "ls-tree", "--name-only", rev, "docs/plans/").splitlines()
    return next((path for path in listed if path.startswith(f"docs/plans/{pid}-")), "")


def checklist(plan: str | None) -> dict[str, tuple[bool, str]]:
    return {item.group(2): (item.group(1) != " ", item.group(3)) for item in map(CHECKLIST.match, (plan or "").splitlines()) if item}


def show(root: Path, rev: str, path: str) -> str | None:
    """A file's text at a revision, or None when it isn't there."""
    try:
        return git(root, "show", f"{rev}:./{path}") if path else None
    except subprocess.CalledProcessError:
        return None


def parent(root: Path, sha: str) -> str:
    shas = git(root, "rev-list", "--parents", "-n", "1", sha).split()
    return shas[1] if len(shas) > 1 else EMPTY_TREE


def files_in(root: Path, sha: str) -> list[str]:
    return [path for path in git(root, "show", "--name-only", "--format=", "--relative", sha).splitlines() if path]


def is_record(path: str) -> bool:
    return path.startswith("docs/") or path.endswith(".md")


def touches_code(root: Path, commit: Commit) -> bool:
    """Early implementation. A repo's first commit may hold the plan and the starting code together."""
    return parent(root, commit.sha) != EMPTY_TREE and any(not is_record(path) for path in files_in(root, commit.sha))
