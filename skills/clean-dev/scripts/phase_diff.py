#!/usr/bin/env python3
"""Summarize one phase's changes, for the builder's pre-flight and the reviewer.

Usage: python3 phase_diff.py P07 [project_root] [--staged]

--staged includes the task you have staged but not committed, so you can fix what it finds first.
Prints the phase's BASE commit and flags what review usually finds:
- who wrote what: a task without approval, records or plan text a builder edited, a review in
  the builder's own commit; commits and files that don't belong to the phase;
- tasks with no Check: trailer, or that change logic without a test;
- large diffs, files, and functions, and long parameter lists;
- new names and bodies that something else already defines;
- debug statements, TODOs, plan or decision IDs in code, and Follow-up: trailers.
Each flag is a decision: fix it, or say in one line why not. It reads only git, and moves nothing.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

from _common import EMPTY_TREE, GENERATED, RECORD_ID, TEST_PATH, VERSION, added_lines, git, read_blobs
from _functions import Function, comparable, definition_name, family, functions, similar_bodies
from _history import Phase, PhaseError, files_in, is_record, read_phase, unstaged_files
from _ownership import ownership

LARGE_FILE = 400
FILE_GROWTH = 50
FUNCTION_LINES = 80
FUNCTION_GROWTH = 10
PARAMETERS = 7
TASK_LINES = 600
PHASE_LINES = 3000
UNTESTED_LINES = 20

CODE = re.compile(r"\.(py|ts|tsx|js|jsx|mjs|cjs|mts|cts|go|rs|java|kt|swift|c|cc|cpp|cs|rb|php)$")
NOT_CODE = re.compile(r"(^|/)migrations?/|\.(svg|map|png|jpg|gif|ico|woff2?|json|csv)$")
DEBUG = re.compile(r"console\.log\(|\bdebugger\b|\.only\(|\bdbg!\(|\bbreakpoint\(\)|\bpdb\.set_trace|\bTODO\b|\bFIXME\b")


@dataclass
class Added:
    """What the phase's new lines introduce."""
    names: dict[str, str] = field(default_factory=dict)  # name -> the file that defines it
    functions: set[tuple[str, str]] = field(default_factory=set)  # (path, name)
    debug: list[str] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)


def is_source(path: str) -> bool:
    """Production code: not tests, records, or generated files."""
    return bool(CODE.search(path)) and not any(skip.search(path) for skip in (GENERATED, NOT_CODE, TEST_PATH)) and not is_record(path)


def in_touches(path: str, touches: list[str]) -> bool:
    entries = [entry.rstrip("/") for entry in touches]
    return any(path == entry or path.startswith(entry + "/") or fnmatch(path, entry) for entry in entries)


def plain(title: str) -> str:
    return re.sub(r"[`*\"'“”‘’]", "", title).strip()


# The commits

def task_issues(phase: Phase) -> list[str]:
    issues = []
    planned = phase.planned_tasks
    for commit in phase.tasks:
        title = commit.subject.partition(" ")[2]
        if planned and commit.task not in planned:
            issues.append(f"{commit.task}: not a task in the plan")
        elif planned and not commit.prep and plain(title) != plain(planned[commit.task][1]):
            issues.append(f"{commit.task}: subject differs from the plan ('{planned[commit.task][1]}')")
        if not commit.pending and not re.search(r"^Check:\s*\S", commit.body, re.M):
            issues.append(f"{commit.task}: no Check: trailer")
    counts = Counter((commit.task, commit.prep) for commit in phase.tasks)
    for (tid, prep), count in counts.items():
        if count > 1:
            issues.append(f"{tid}: {count} prep commits; one reshape per task, or plan it as its own task" if prep else
                          f"{tid}: {count} commits share this task ID; keep one commit per task")
    issues += [f"{tid}: checked in the plan but has no commit" for tid, (done, _) in planned.items() if done and not counts[tid, False]]
    return issues


def changed_lines(numstat: str) -> int:
    rows = (line.split("\t") for line in numstat.splitlines())
    return sum(int(row[0]) + int(row[1]) for row in rows if len(row) == 3 and row[0].isdigit() and is_source(row[2]))


def task_sizes(phase: Phase) -> tuple[list[str], list[str]]:
    """Commits and phases too big to review well, and tasks that change logic without a test."""
    size, untested = [], []
    total = changed_lines(git(phase.root, "diff", "--numstat", "--no-renames", "--relative", phase.base, phase.end))
    if total > PHASE_LINES:
        size.append(f"the phase changes {total} non-test lines; past {PHASE_LINES}, split the next one")
    for commit in phase.tasks:
        if commit.prep:
            continue
        lines = changed_lines(git(phase.root, "show", "--numstat", "--format=", "--relative", commit.sha))
        if lines > TASK_LINES:
            size.append(f"{commit.task} changes {lines} non-test lines; aim for ~400 per task")
        if lines >= UNTESTED_LINES and not any(map(TEST_PATH.search, files_in(phase.root, commit.sha))):
            untested.append(f"{commit.task} changes {lines} lines of code and no test")
    return size, untested


# The code

def scan_added(phase: Phase) -> Added:
    added = Added()
    own_id = re.compile(rf"\b{phase.pid}\b")
    for path, text in added_lines(phase.root, phase.base, phase.end):
        if GENERATED.search(path) or NOT_CODE.search(path) or is_record(path):
            continue
        where = f"{path}: {text.strip()[:80]}"
        name = definition_name(text, path) if not TEST_PATH.search(path) else None
        if name:
            added.functions.add((path, name))
            if comparable(name, path):
                added.names.setdefault(name, path)
        if DEBUG.search(text):
            added.debug.append(where)
        if RECORD_ID.search(text) or own_id.search(text):
            added.ids.append(where)
    return added


def defined_elsewhere(names: dict[str, str], tree: dict[str, str]) -> dict[str, tuple[str, list[str]]]:
    """New names that another file in the same language already defines."""
    others: dict[str, list[str]] = {}
    for path, text in tree.items():
        defined = {definition_name(line, path) for line in text.splitlines()}
        for name in sorted(defined & names.keys()):
            if path != names[name] and family(path) == family(names[name]):
                others.setdefault(name, []).append(path)
    return {name: (names[name], paths) for name, paths in others.items()}


def growing_files(before: dict[str, str], after: dict[str, str]) -> list[str]:
    grown = []
    for path, text in after.items():
        now, was = len(text.splitlines()), len(before.get(path, "").splitlines())
        if now >= LARGE_FILE and (was < LARGE_FILE or now - was >= FILE_GROWTH):
            grown.append((now - was, f"{path} {was} → {now}"))
    return [text for _, text in sorted(grown, reverse=True)]


def function_flags(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Long functions and long parameter lists that this phase added or grew."""
    old = [f for path, text in before.items() for f in functions(path, text)]
    here = {(f.path, f.name): f for f in old}
    anywhere = {f.name: f for f in old}  # a function that only moved isn't new
    long, wide = [], []
    for new in (f for path, text in after.items() for f in functions(path, text)):
        was: Function | None = here.get((new.path, new.name)) or anywhere.get(new.name)
        if new.lines > FUNCTION_LINES and (was is None or new.lines - was.lines >= FUNCTION_GROWTH):
            change = f"is {was.lines} → {new.lines} lines" if was else f"is {new.lines} lines, new"
            long.append((new.lines, f"{new.name} {change}  {new.path}"))
        if new.params > PARAMETERS and (was is None or new.params > was.params):
            wide.append((new.params, f"{new.name} takes {new.params} parameters  {new.path}"))
    return [text for _, text in [*sorted(long, reverse=True), *sorted(wide, reverse=True)]]


def collect(root: Path, pid: str, staged: bool = False) -> dict:
    try:
        phase = read_phase(root, pid, staged)
    except PhaseError as error:
        return {"error": str(error)}
    span = phase.end if phase.base == EMPTY_TREE else f"{phase.base}..{phase.end}"
    touched = git(root, "diff", "--name-only", "--no-renames", "--relative", phase.base, phase.end).splitlines()
    sources = [path for path in touched if is_source(path)]
    before = {} if phase.base == EMPTY_TREE else read_blobs(root, phase.base, sources)
    after = read_blobs(root, phase.end, sources)
    tree = read_blobs(root, phase.end, [p for p in git(root, "ls-tree", "-r", "--name-only", phase.end).splitlines() if is_source(p)])
    added = scan_added(phase)
    size, untested = task_sizes(phase)
    followups = [line.split(":", 1)[1].strip() for commit in phase.commits for line in commit.body.splitlines() if line.startswith("Follow-up:")]
    return {
        "base": phase.base,
        "end": phase.end,
        "task_commits": len([commit for commit in phase.tasks if not commit.prep]),
        "stat": git(root, "diff", "--shortstat", phase.base, phase.end).strip(),
        "unstaged": unstaged_files(root) if staged else [],
        "ownership": ownership(phase),
        "other_commits": [line for line in git(root, "log", "--format=%h %s", span).splitlines() if not re.match(rf"\w+ {pid}([ -]|$)", line)],
        "outside_touches": [path for path in touched if phase.touches and not is_record(path) and not TEST_PATH.search(path)
                            and not in_touches(path, phase.touches)],
        "task_issues": task_issues(phase),
        "untested": untested,
        "size": size,
        "functions": function_flags(before, after),
        "growth": growing_files(before, after),
        "duplicates": defined_elsewhere(added.names, tree),
        "similar": similar_bodies(added.functions, tree),
        "debug": added.debug,
        "ids": added.ids,
        "followups": [text for text in followups if not re.fullmatch(r"(none|n/a|-)?\.?", text, re.I)],
    }


SECTIONS = {
    "unstaged": "Not staged, so not checked",
    "ownership": "Who wrote what (fix it, or say why in one line)",
    "other_commits": "Commits in the range that aren't this phase's",
    "outside_touches": "Files outside the plan's Touches",
    "task_issues": "Task commits",
    "untested": "Logic without a test (rules, calculations, state, and APIs need one)",
    "functions": "Long functions and parameter lists (split by step, or group what travels together)",
    "growth": f"Files that grew past {LARGE_FILE} lines (split before adding a responsibility)",
    "size": "Size",
    "duplicates": "New names already defined elsewhere (reuse the owner, or say why not)",
    "similar": "New bodies that match existing code (reuse the owner, or say why not)",
    "debug": "Debug statements and TODOs",
    "ids": "Plan or decision IDs in code",
    "followups": "Follow-ups",
}
SHOWN = 15


def print_report(pid: str, data: dict) -> None:
    print(f"clean-dev phase_diff v{VERSION}")
    print(f"{pid}: {data['task_commits']} task commit(s). BASE={data['base'][:12]}")
    print(f"Diff: git diff {data['base'][:12]} {data['end'][:12]}   ({data['stat']})")
    data = {**data, "duplicates": [f"{name}  {new}  also: {', '.join(paths)}" for name, (new, paths) in data["duplicates"].items()]}
    for key, title in SECTIONS.items():
        if data[key]:
            print(f"\n{title}:")
            print(*(f"  {item}" for item in data[key][:SHOWN]), sep="\n")
        if len(data[key]) > SHOWN:
            print(f"  … and {len(data[key]) - SHOWN} more")
    if not any(data[key] for key in SECTIONS):
        print("\nNothing to flag.")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Summarize one phase's changes.")
    parser.add_argument("phase", help="P07")
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--staged", action="store_true", help="include the task you have staged but not committed")
    args = parser.parse_args(argv[1:])
    if not re.fullmatch(r"P\d{2,3}", args.phase):
        print("the phase is an ID like P07")
        return 2
    try:
        data = collect(Path(args.root).resolve(), args.phase, args.staged)
    except subprocess.CalledProcessError as error:
        print(f"git failed: {error.stderr.strip() if isinstance(error.stderr, str) else error}")
        return 2
    if "error" in data:
        print(f"{args.phase}: {data['error']}")
        return 2
    print_report(args.phase, data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
