"""Who wrote what in a phase: builders tick their own box and log their own entries, approval comes
before code, and the Log is append-only."""
from __future__ import annotations

import re
from collections import Counter

from _common import CHECKLIST, approved_tasks, log_kind, read_blobs, split_log
from _history import Commit, Phase, files_in, show

ROADMAP = "docs/ROADMAP.md"
CLOSE_RECORDS = re.compile(r"^docs/(specs/|DECISIONS\.md$|ROADMAP\.md$|TARGET\.md$)")
NOT_BUILDERS = {"cleared", "Changed", "Decision", "Review", "Outcome"}


def ownership(phase: Phase) -> list[str]:
    issues = [f"{commit.label}: implementation committed before the first task ({phase.first_task})" for commit in phase.early_code]
    issues += approved_at_birth(phase)
    for commit in phase.commits:
        before = show(phase.root, f"{commit.sha}^", phase.plan_path)
        after = show(phase.root, commit.sha, phase.plan_path)
        found = [*log_issues(before, after, bool(commit.task))]
        if commit.task:
            was_approved = is_approved(before, commit.task)
            found += record_issues(phase, commit, was_approved)
            found += plan_issues(before, after, commit.task, was_approved)
        issues += [f"{commit.label}: {issue}" for issue in found]
    return issues


def approved_at_birth(phase: Phase) -> list[str]:
    value = approval(show(phase.root, phase.plan_added, phase.plan_path)) if phase.plan_added else "pending"
    return [] if value == "pending" else [f"the plan was committed already approved ('{value}'); commit it pending, and record the "
                                          "approval in a later commit"]


def approval(text: str | None) -> str:
    return next((line.split(":", 1)[1].strip() for line in (text or "").splitlines() if line.startswith("Approved:")), "pending")


def is_approved(text: str | None, tid: str) -> bool:
    try:
        parsed = approved_tasks(approval(text))
    except ValueError:
        return False  # check_docs reports the malformed line
    return parsed is not None and int(tid.split("-T")[1]) in parsed[0]


def record_issues(phase: Phase, commit: Commit, was_approved: bool) -> list[str]:
    """A task may touch one line of these records: its own phase turning approved."""
    records = [path for path in files_in(phase.root, commit.sha) if CLOSE_RECORDS.match(path)]
    if ROADMAP in records and not was_approved:
        before, after = (read_blobs(phase.root, rev, [ROADMAP]).get(ROADMAP, "") for rev in (f"{commit.sha}^", commit.sha))
        if after == re.sub(rf"(?m)^(\| *{phase.pid} *\|.*?\| *)planned( *\|)", r"\1approved\2", before):
            records.remove(ROADMAP)
    return [f"a task commit edits {', '.join(records)}; those change at Close"] if records else []


def plan_issues(before: str | None, after: str | None, tid: str, was_approved: bool) -> list[str]:
    issues = []
    if after is not None and not is_approved(after, tid):
        issues.append(f"{tid} isn't in the plan's Approved: range")
    if before is None or after is None:
        return issues
    above, now_above = split_log(before.splitlines())[0], split_log(after.splitlines())[0]
    if frozen(above, was_approved) != frozen(now_above, was_approved):
        issues.append("a task commit edits the plan above the Log; builders tick their box and record the approval")
    was_ticked, ticked = boxes(above), boxes(now_above)
    for other, done in ticked.items():
        if was_ticked.get(other) and not done:
            issues.append(f"reopens earlier ticked task {other}; a ticked task is never reopened")
        elif was_ticked.get(other) is False and done and other != tid:
            issues.append(f"ticks {other} instead of its own task {tid}")
    return issues


def frozen(lines: list[str], was_approved: bool) -> list[str]:
    """The plan text a builder may not change: everything but ticks, and the approval this task records."""
    return [re.sub(r"^- \[[xX]\]", "- [ ]", line) for line in lines if was_approved or not line.startswith("Approved:")]


def boxes(lines: list[str]) -> dict[str, bool]:
    return {item.group(2): item.group(1) != " " for item in map(CHECKLIST.match, lines) if item}


def log_issues(before: str | None, after: str | None, by_builder: bool) -> list[str]:
    if after is None or before == after:
        return []
    old, new = (nonblank(split_log((text or "").splitlines())[1]) for text in (before, after))
    issues = []
    if new[:len(old)] != old:
        issues.append("edits earlier Log entries; the Log is append-only")
    added = set(Counter(filter(None, map(log_kind, new))) - Counter(filter(None, map(log_kind, old))))
    if by_builder:
        issues += [f"a task commit writes a '{kind}' entry; the reviewer or planner owns it" for kind in sorted(added & NOT_BUILDERS)]
    if "Ready" in added and added & {"Review", "Outcome"}:
        issues.append("Ready for review and the review in one commit; review in a session that didn't build")
    return issues


def nonblank(lines: list[str]) -> list[str]:
    return [line.rstrip() for line in lines if line.strip()]
