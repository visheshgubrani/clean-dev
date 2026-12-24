#!/usr/bin/env python3
"""Lint a project's clean-dev records.

Usage: python3 check_docs.py [project_root] [--all]

Prints what is wrong now, then the open phases. Exits 1 if there are errors.
- ERROR: a record is broken (a missing file, a bad ID, approval, route, or citation), or a
  record that is over its word budget grew since the last `P07 Close` commit.
- WARN: a flag to decide on. Fix it, or say in one line why not. Warnings that the last
  Close already had are only counted; --all prints them too.
Plans with 'Format: 6' get every check. Older plans are history.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from _common import EMPTY_TREE, GENERATED, RECORD_ID, VERSION, added_lines, git, read_blobs
from _plans import SLUG, Plan, read_items, read_plan, unresolved_user_finding
from _records import (CLOSED, OPEN, Roadmap, Spec, check_agents, check_architecture, check_decisions, check_paths,
                      check_roadmap, check_specs, check_strays, check_target)
from _report import Report, compare

WHOLE_SPEC_WORDS = 500

CLOSE = re.compile(r"^P\d{2,3} Close\b")
RECORD_FILE = re.compile(r"^[^/]+\.md$|(^|/)(AGENTS|CLAUDE|GEMINI)\.md$|^docs/(?!archive/|logs/).+\.md$")
SOURCE = re.compile(r"\.(py|pyi|ts|tsx|js|jsx|mjs|cjs|go|rs|rb|java|kt|swift|vue|svelte|sql|toml|ya?ml|sh)$")
PROPOSED_FOR = re.compile(r"\bproposed\s*\((P\d{2,3})\)", re.I)
TAG = re.compile(rf"\[({SLUG}) (R\d+|new)\]")
SPEC_CITE = re.compile(rf"\b({SLUG})((?:(?: |, ?| ?[–-] ?)R\d+)+)")
CITED_ID = re.compile(r"\b(D\d{3}|I\d{2,3})\b")
OTHER_PLAN_C = re.compile(r"\b(P\d{2,3})(?:'s)?\s+C\d+\b")


def check_plans(root: Path, r: Report) -> dict[str, Plan]:
    plans: dict[str, Plan] = {}
    for path in sorted((root / "docs" / "plans").glob("*.md")):
        plan = read_plan(path, r)
        if plan:
            if plan.pid in plans:
                r.err(path, f"second plan file for {plan.pid}")
            plans[plan.pid] = plan
    return plans


# Checks across records

def check_status(plan: Plan, roadmap: Roadmap, r: Report) -> None:
    """A plan's approval, tasks, and Log must agree with its ROADMAP row."""
    phase = roadmap.phases.get(plan.pid)
    if not phase:
        r.err(plan.path, f"{plan.pid} is not listed in docs/ROADMAP.md")
        return
    pid, status, all_done = plan.pid, phase.status, bool(plan.tasks) and not plan.open_tasks
    if status in CLOSED | {"approved"} and plan.approved is None:
        r.err(roadmap.path, f"{pid} is {status} but its plan says 'Approved: pending'")
    if status in CLOSED and plan.open_tasks:
        r.err(roadmap.path, f"{pid} is {status} but {plan.open_tasks} task(s) are unchecked")
    if status == "planned" and plan.approved is not None:
        r.warn(roadmap.path, f"{pid} planned", f"{pid} plan is approved but ROADMAP still says planned")
    if plan.milestone is not None and plan.milestone not in {m.number for m in roadmap.milestones}:
        r.err(plan.path, f"approved as part of milestone {plan.milestone}, which ROADMAP doesn't have")
    elif plan.milestone is not None and phase.milestone != plan.milestone:
        r.err(plan.path, f"approved as part of milestone {plan.milestone}, but ROADMAP lists {pid} elsewhere")
    if plan.current:
        check_closing(plan, status, roadmap, r)
        if status == "approved" and all_done and "Ready" not in plan.kinds:
            r.warn(plan.path, "not ready", f"{pid} has every task checked but no 'Ready for review' entry")
    elif status == "approved" and all_done:
        r.warn(roadmap.path, f"{pid} finished", f"{pid} has every task checked but ROADMAP still says approved")
    if status in OPEN:
        r.open_plans.add(str(plan.path.relative_to(r.root)))
        if plan.fmt < int(VERSION):
            r.warn(plan.path, "older format", f"an open plan in an older format; switch its header to 'Format: {VERSION}' so it gets every check")


def check_closing(plan: Plan, status: str, roadmap: Roadmap, r: Report) -> None:
    pid = plan.pid
    if status in CLOSED:
        for kind in ("Review", "Outcome"):
            if kind not in plan.kinds:
                r.err(plan.path, f"{pid} is {status} but its Log has no {kind} entry")
    elif "Outcome" in plan.kinds:
        r.err(roadmap.path, f"{pid} has an Outcome entry but ROADMAP says {status}")
    if (status in CLOSED or "Outcome" in plan.kinds) and unresolved_user_finding(plan):
        r.err(plan.path, f"{pid} has an unresolved '→ user' finding; record the user's answer in a Decision entry before the Outcome")


def check_proposed(root: Path, roadmap: Roadmap, plans: dict[str, Plan], decisions: dict[str, str], r: Report) -> None:
    """A proposed decision is accepted when the phase it was proposed for closes."""
    path = root / "docs" / "DECISIONS.md"
    for did, heading in decisions.items():
        match = PROPOSED_FOR.search(heading)
        pid = match.group(1) if match else ""
        if pid in roadmap.phases and roadmap.phases[pid].status in CLOSED:
            r.warn(path, f"{did} proposed", f"{did} is still proposed but {pid} is built; mark it accepted")
        elif pid and pid not in plans:
            r.warn(path, f"{did} early", f"{did} is proposed for {pid}, which has no plan; record a decision when its phase is planned")


def check_citations(plan: Plan, specs: dict[str, Spec], ids: set[str], r: Report) -> None:
    """An open plan may cite only the IDs, specs, and rules that exist."""
    text = "\n".join(plan.lines)
    for cited in sorted(set(CITED_ID.findall(text)) - ids):
        home = "docs/DECISIONS.md" if cited.startswith("D") else "docs/ARCHITECTURE.md invariants"
        r.err(plan.path, f"cites {cited}, which is not in {home}")
    for slug, rule in TAG.findall(text):
        if rule != "new" and slug not in specs:
            r.err(plan.path, f"[{slug} {rule}] names no spec docs/specs/{slug}.md")
        elif rule != "new" and rule not in specs[slug].rules:
            r.err(plan.path, f"[{slug} {rule}]: docs/specs/{slug}.md has no rule {rule}")
    for slug, cited in SPEC_CITE.findall(TAG.sub("", text)):
        for rule in expand_rules(cited) if slug in specs else []:
            if rule not in specs[slug].rules:
                r.err(plan.path, f"cites {slug} {rule}, which docs/specs/{slug}.md does not have")
    for other in sorted(set(OTHER_PLAN_C.findall(text)) - {plan.pid}):
        r.warn(plan.path, f"cites {other}", f"cites {other}'s requirements; cite the spec rule instead (write the spec if there is none)")
    for item in read_items(plan):
        match = re.fullmatch(rf"({SLUG})((?:[ –-]+R\d+)*)", item)
        if match and match.group(1) not in specs:
            r.err(plan.path, f"Read: '{match.group(1)}' names no spec docs/specs/{match.group(1)}.md")
        elif match and not match.group(2) and specs[item].size > WHOLE_SPEC_WORDS:
            r.warn(plan.path, f"whole {item}", f"Read: cites all of {item} ({specs[item].size} words); name its rules, like '{item} R3 R17'",
                   specs[item].size)


def expand_rules(cited: str) -> list[str]:
    """' R1 R4–R6' → R1, R4, R5, R6."""
    rules = []
    for first, last in re.findall(r"R(\d+)(?:\s*[–-]\s*R(\d+))?", cited):
        rules += [f"R{number}" for number in range(int(first), int(last or first) + 1)]
    return rules


# What changed since the last Close

def last_close(root: Path) -> str | None:
    try:
        log = git(root, "log", "--format=%H %s")
    except subprocess.CalledProcessError:
        return None  # no commits yet
    commits = (line.partition(" ") for line in log.splitlines())
    return next((sha for sha, _, subject in commits if CLOSE.match(subject)), None)


def records_at(root: Path, rev: str) -> Report:
    """Lint the records as they were at a revision."""
    paths = [path for path in git(root, "ls-tree", "-r", "--name-only", rev).splitlines() if RECORD_FILE.search(path)]
    with tempfile.TemporaryDirectory() as folder:
        for path, text in read_blobs(root, rev, paths).items():
            copy = Path(folder) / path
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_text(text, encoding="utf-8")
        return lint_records(Path(folder))


def check_added_ids(root: Path, since: str, r: Report) -> None:
    """Plan, decision, and milestone IDs belong in records and commits, not in code, tests, or config."""
    hits = [f"{path}: {line.strip()[:60]}" for path, line in added_lines(root, since)
            if RECORD_ID.search(line) and SOURCE.search(path) and not GENERATED.search(path) and not path.startswith("docs/")]
    if hits:
        r.warn(root, "ids in code", f"{len(hits)} added line(s) carry plan, decision, or milestone IDs; say what the code does instead. "
               f"First: {'; '.join(hits[:3])}", len(hits))


def check_fix_causes(root: Path, since: str, r: Report) -> None:
    missing = []
    for record in git(root, "log", "--format=%h %s%x1f%b%x1e", f"{since}..HEAD").split("\x1e"):
        subject, _, body = record.strip().partition("\x1f")
        if re.match(r"\w+ fix(\([^)]*\))?:", subject) and not re.search(r"^Cause:\s*\S", body, re.M):
            missing.append(subject[:60])
    if missing:
        r.warn(root, "no cause", f"{len(missing)} fix commit(s) since the last Close have no 'Cause:' line; add one to every fix from now on "
               f"(a doc typo is a chore). First: {missing[0]}", len(missing))


def lint_records(root: Path) -> Report:
    """Every check that needs only the files."""
    r = Report(root)
    guides = check_agents(root, r)
    invariants = check_architecture(root, r)
    specs = check_specs(root, r)
    check_paths(root, [*guides, root / "docs" / "ARCHITECTURE.md", *sorted((root / "docs" / "specs").glob("*.md"))], r)
    roadmap = check_roadmap(root, r)
    plans = check_plans(root, r)
    decisions = check_decisions(root, r)
    for plan in plans.values():
        check_status(plan, roadmap, r)
        if plan.current and plan.pid in roadmap.phases and roadmap.phases[plan.pid].status in OPEN:
            check_citations(plan, specs, invariants | set(decisions), r)
    check_proposed(root, roadmap, plans, decisions, r)
    check_target(root, roadmap.phases, r)
    check_strays(root, r)
    r.summary = summarize(roadmap, plans)
    return r


def lint(root: Path) -> Report:
    report = lint_records(root)
    try:
        git(root, "rev-parse", "--git-dir")
    except (OSError, subprocess.CalledProcessError):
        return report  # not a git repo, so there is nothing to compare with
    close = last_close(root)
    check_added_ids(root, close or EMPTY_TREE, report)
    if close:
        check_fix_causes(root, close, report)
        compare(report, records_at(root, close))
    return report


def summarize(roadmap: Roadmap, plans: dict[str, Plan]) -> list[str]:
    """One line for each open phase, then the totals."""
    out = []
    for pid, phase in roadmap.phases.items():
        plan = plans.get(pid)
        if phase.status in OPEN and plan:
            last = plan.kinds[-1] if plan.log else ""
            note = {"Ready": ", ready for review", "blocked": ", blocked"}.get(last, "") if phase.status == "approved" else ""
            out.append(f"{pid} {phase.status} {len(plan.tasks) - plan.open_tasks}/{len(plan.tasks)} tasks{note}")
    counts = Counter(phase.status for phase in roadmap.phases.values())
    out.append(f"{len(roadmap.phases)} phases: " + ", ".join(f"{count} {status}" for status, count in sorted(counts.items())))
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Lint a project's clean-dev records.")
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--all", action="store_true", help="also print warnings the last Close already had")
    args = parser.parse_args(argv[1:])
    report = lint(Path(args.root).resolve())
    print(f"clean-dev check_docs v{VERSION}")
    for line in [*report.errors, *report.warnings, *(map(str, report.older) if args.all else [])]:
        print(line)
    print(*report.summary, sep="\n")
    older = f", {len(report.older)} older (--all)" if report.older else ""
    print(f"{len(report.errors)} error(s), {len(report.warnings)} warning(s){older}")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
