"""Parse and check docs/plans/. The formats are defined in references/planning.md and review.md.

`Format: 6` plans get every check. Older plans are history: only their heading, approval, and
checkboxes are checked."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from _common import CHECKLIST, LOG_TASK, VERSION, approved_tasks, log_kind, sections, split_log, words
from _report import Report

KINDS = {"feature": ["Requirements"], "fix": ["Bug", "Requirements"], "research": ["Question"]}
SECTIONS = ["Goal", "Tasks", "Acceptance"]
MAX_TASKS = 9  # eight, plus one review fix task
MAX_REQUIREMENTS = 12
FIX_TASKS = 3

PLAN_WORDS = 1000
FIX_WORDS = 400
REQUIREMENT_WORDS = 60
TITLE_WORDS = 10
READ_ITEMS = 6
ENTRY_WORDS = 80
FINDING_WORDS = 50

SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
PLAN_NAME = re.compile(rf"^(P\d{{2,3}})-{SLUG}\.md$")
BAD_TASK_ID = re.compile(r"^- \[[ xX]\] (P\d{1,3}-T\d+(?:\.\d+|[a-z]+)\b)")
ROUTE = re.compile(r"(?:→|->)\s*(fixed|backlog|user|P\d{2,3}-T\d{2})\s*\.?\s*$")
REVIEWED_BY = re.compile(r"^By: (fresh subagent|fresh session|waived by the user)\b")
MANUAL = re.compile(r"^Manual:\s*(none|passed|waived|\d+ to check)\b", re.I)
PATH_LINE = re.compile(r"\b[\w./-]+\.(?:ts|tsx|js|jsx|mjs|py|go|rs|rb|java|kt|swift|css|sql|vue|svelte):\d+\b")
SUB_UNIT = re.compile(r"^#+\s*(?:(?:increment|unit|slice|batch|sub-?phase|step)\s+\d|track\s+[a-z0-9]\b"
                      r"|(?:phase\s+)?\d{1,3}[a-z]\b)", re.I)
RECORD_EDIT = re.compile(r"\b(?:docs/specs/|DECISIONS\b|ROADMAP\b|TARGET\b)")


@dataclass
class Entry:
    kind: str
    title: str
    body: list[str] = field(default_factory=list)


@dataclass
class Task:
    title: str
    checked: bool
    fields: list[str] = field(default_factory=list)


@dataclass
class Plan:
    pid: str
    path: Path
    fmt: int  # 0 when the header has none
    lines: list[str]  # the lines above ## Log
    kind: str | None = None
    approved: set[int] | None = None  # None means pending
    milestone: int | None = None  # set when approved as part of a milestone
    tasks: dict[str, Task] = field(default_factory=dict)
    log: list[Entry] = field(default_factory=list)

    @property
    def current(self) -> bool:
        """Written in this version's format. Anything older is history."""
        return self.fmt == int(VERSION)

    @property
    def kinds(self) -> list[str]:
        return [entry.kind for entry in self.log]

    @property
    def open_tasks(self) -> int:
        return sum(not task.checked for task in self.tasks.values())


def header_value(lines: list[str], name: str) -> str | None:
    for line in lines:
        if line.startswith("## "):
            break
        if line.startswith(f"{name}:"):
            return line.split(":", 1)[1].strip()
    return None


def read_plan(path: Path, r: Report) -> Plan | None:
    name = PLAN_NAME.match(path.name)
    if not name:
        r.err(path, "filename must be P<NN>-kebab-slug.md")
        return None
    pid = name.group(1)
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or not re.match(rf"^# {pid}\s+\S", lines[0]):
        r.err(path, f"first line must be '# {pid} <title>'")
    body, log = split_log(lines)
    plan = Plan(pid, path, read_format(path, body, r), body, header_value(body, "Kind"))
    read_approval(plan, r)
    found = sections(body)
    read_tasks(plan, found.get("Tasks", []), r)
    if plan.current:
        check_structure(plan, found, len(body) < len(lines), r)
        check_tasks(plan, r)
        read_log(plan, log, r)
        check_log(plan, r)
        check_size(plan, found, r)
    return plan


def read_format(path: Path, body: list[str], r: Report) -> int:
    value = header_value(body, "Format") or "0"
    if not value.isdigit():
        r.err(path, f"unknown 'Format: {value}' (write new plans as 'Format: {VERSION}')")
        return 0
    if int(value) > int(VERSION):
        r.warn(path, "newer format", f"uses 'Format: {value}', newer than this script (v{VERSION}); update your clean-dev skill install")
    return int(value)


def read_approval(plan: Plan, r: Report) -> None:
    value = header_value(plan.lines, "Approved")
    if value is None:
        r.err(plan.path, "needs an 'Approved:' line")
        return
    try:
        parsed = approved_tasks(value)
    except ValueError as error:
        r.err(plan.path, f"Approved: {error}")
        return
    if parsed:
        plan.approved, plan.milestone = parsed


def read_tasks(plan: Plan, body: list[str], r: Report) -> None:
    """Checklist items with their indented fields."""
    current: Task | None = None
    for line in body:
        bad, item = BAD_TASK_ID.match(line), CHECKLIST.match(line)
        if bad:
            r.err(plan.path, f"task ID {bad.group(1)}: number tasks T01, T02…; never decimal or lettered")
        if item:
            tid = item.group(2)
            if tid in plan.tasks:
                r.err(plan.path, f"duplicate task {tid}")
            current = plan.tasks[tid] = Task(item.group(3), item.group(1) != " ")
        elif current and line[:1] in (" ", "\t"):
            current.fields.append(line.strip())
        elif line.strip():
            current = None
    for tid, task in plan.tasks.items():
        if task.checked and plan.approved is not None and int(tid.split("-T")[1]) not in plan.approved:
            r.err(plan.path, f"{tid} is checked but outside the Approved: range")


def check_structure(plan: Plan, found: dict[str, list[str]], has_log: bool, r: Report) -> None:
    if plan.kind not in KINDS:
        r.err(plan.path, f"needs 'Kind: {' | '.join(KINDS)}'")
    if header_value(plan.lines, "Depends on") is None:
        r.err(plan.path, "needs a 'Depends on:' line")
    for section in SECTIONS + KINDS.get(plan.kind or "", []):
        if section not in found:
            r.err(plan.path, f"missing section '## {section}'")
    if not has_log:
        r.err(plan.path, "missing section '## Log' (the plan's last section)")
    for line in plan.lines:
        text = line.strip()[:60]
        if PATH_LINE.search(line):
            r.warn(plan.path, f"line number: {text}", f"line-number reference goes stale: '{text}'")
        if SUB_UNIT.match(line):
            r.warn(plan.path, f"sub-unit: {text}", f"use tasks (PNN-TNN) or separate phases, not sub-units: '{text}'")


def check_tasks(plan: Plan, r: Report) -> None:
    for tid, task in plan.tasks.items():
        if not tid.startswith(plan.pid + "-"):
            r.err(plan.path, f"task {tid} does not belong to {plan.pid}")
        if tid.endswith("-T00"):
            r.err(plan.path, f"{tid}: number tasks from T01; never carry work into a phase as T00")
        done_when = [line for line in task.fields if line.startswith("Done when:")]
        if not done_when:
            r.err(plan.path, f"{tid} needs an indented 'Done when:' line")
        if any(RECORD_EDIT.search(line) for line in done_when):
            r.warn(plan.path, f"{tid} records", f"{tid} assigns record edits; specs, DECISIONS, ROADMAP, and TARGET change at Close")
        if words(task.title) > TITLE_WORDS:
            r.warn(plan.path, f"{tid} title", f"{tid} title is {words(task.title)} words; one verb phrase of {TITLE_WORDS} or fewer, "
                   "or split the task", words(task.title))
    if len(plan.tasks) > MAX_TASKS:
        r.warn(plan.path, "task count", f"{len(plan.tasks)} tasks; a phase is 8 tasks or fewer plus one review fix task, so split it",
               len(plan.tasks))


def read_log(plan: Plan, log: list[str], r: Report) -> None:
    """Read '### <entry> · <date>' entries in order."""
    for line in log:
        if line.startswith("## "):
            r.err(plan.path, f"'## Log' must be the last section: '{line[:60]}'")
            return
        if line.startswith("### "):
            kind = log_kind(line)
            task = LOG_TASK.match(line)
            if kind is None:
                r.warn(plan.path, f"log heading: {line}", f"unexpected log heading '{line[:60]}'")
            elif task and task.group(1) not in plan.tasks:
                r.err(plan.path, f"log entry for unknown task {task.group(1)}")
            plan.log.append(Entry(kind or "unknown", line[4:].strip()))
        elif plan.log and line.strip():
            plan.log[-1].body.append(line.strip())


def check_log(plan: Plan, r: Report) -> None:
    for kind, advice in (("Outcome", "record later results as a chore commit"),
                         ("Review", "it is one review, one fix task, then close"),
                         ("Ready", "after the review fix task, close directly")):
        if plan.kinds.count(kind) > 1:
            label = "Ready for review" if kind == "Ready" else kind
            r.warn(plan.path, f"{kind} count", f"more than one '{label}' entry; {advice}", plan.kinds.count(kind))
    for entry in plan.log:
        if entry.kind == "Review":
            check_review(plan, entry, r)
            continue
        if entry.kind == "Outcome":
            check_outcome(plan, entry, r)
        size = words("\n".join(entry.body))
        if size > ENTRY_WORDS:
            r.warn(plan.path, f"entry {entry.title}", f"log entry '{entry.title}' is {size} words; keep it to {ENTRY_WORDS} and "
                   "put the detail in a commit body or docs/reports/", size)


def check_review(plan: Plan, entry: Entry, r: Report) -> None:
    by = REVIEWED_BY.match(entry.body[0]) if entry.body else None
    if not by:
        r.err(plan.path, f"'{entry.title}' must start with 'By: fresh subagent | fresh session | waived by the user'; "
                         "a review by the session that built the phase doesn't count")
    findings = [line for line in entry.body if line.startswith("- ")]
    waived = bool(by and by.group(1).startswith("waived"))
    if not findings and not waived and "No findings." not in " ".join(entry.body):
        r.warn(plan.path, f"empty {entry.title}", f"'{entry.title}' lists no findings; write 'No findings.'")
    fix_tasks: set[str] = set()
    for line in findings:
        route = ROUTE.search(line)
        if not route:
            r.err(plan.path, f"review line needs one route (→ fixed | → {plan.pid}-TNN | → backlog | → user): '{line[:60]}'")
        elif route.group(1).startswith("P"):
            fix_tasks.add(route.group(1))
            if route.group(1) not in plan.tasks:
                r.err(plan.path, f"review line routes to {route.group(1)}, which is not a task of {plan.pid}")
        if words(line) > FINDING_WORDS:
            r.warn(plan.path, f"finding: {line[:60]}", f"a {words(line)}-word review line; one finding per line, "
                   f"{FINDING_WORDS} words or fewer", words(line))
    if len(fix_tasks) > 1:
        r.err(plan.path, f"'{entry.title}' routes findings to multiple fix tasks ({', '.join(sorted(fix_tasks))}); "
                         "collect them into one fix task")


def check_outcome(plan: Plan, entry: Entry, r: Report) -> None:
    if not any(line.startswith("Delivered:") for line in entry.body):
        r.err(plan.path, "the Outcome needs a 'Delivered:' line")
    if not any(MANUAL.match(line) for line in entry.body):
        r.err(plan.path, "the Outcome needs 'Manual: none | passed | waived | <N> to check' "
                         "(list the open ones in ROADMAP under '## To check')")


def check_size(plan: Plan, found: dict[str, list[str]], r: Report) -> None:
    size = words(plan.lines)
    if size > PLAN_WORDS:
        r.warn(plan.path, "plan words", f"{size} words above the Log; aim near 500: cut private design, move design that spans "
               "phases into a spec or TARGET, or split the phase", size)
    if plan.kind == "fix" and (size > FIX_WORDS or len(plan.tasks) > FIX_TASKS):
        r.warn(plan.path, "fix size", f"a fix plan is {FIX_TASKS} tasks and {FIX_WORDS} words or fewer; a bigger change is a phase", size)
    requirements = [line for line in found.get("Requirements", []) if re.match(r"^C\d+\.", line)]
    for line in requirements:
        if words(line) > REQUIREMENT_WORDS:
            cid = line.split(".")[0]
            r.warn(plan.path, f"{cid} words", f"{cid} is {words(line)} words; state one observable behavior in "
                   f"{REQUIREMENT_WORDS} or fewer", words(line))
    if len(requirements) > MAX_REQUIREMENTS:
        r.warn(plan.path, "requirement count", f"{len(requirements)} requirements; past {MAX_REQUIREMENTS} usually means two phases",
               len(requirements))
    read = [item for item in read_items(plan) if not re.fullmatch(r"R\d+", item)]
    if len(read) > READ_ITEMS:
        r.warn(plan.path, "read count", f"Read: lists {len(read)} items; name the {READ_ITEMS} or fewer this phase can't be built without",
               len(read))


def read_items(plan: Plan) -> list[str]:
    return [item.strip() for item in (header_value(plan.lines, "Read") or "").split(",") if item.strip()]


def unresolved_user_finding(plan: Plan) -> bool:
    """True if a Review sent a finding to the user and nothing settled it before the Outcome."""
    waiting = False
    for entry in plan.log:
        if entry.kind == "Review":
            routes = [ROUTE.search(line) for line in entry.body if line.startswith("- ")]
            waiting = waiting or any(route and route.group(1) == "user" for route in routes)
        elif entry.kind in ("Changed", "Decision"):
            waiting = False
        elif entry.kind == "Outcome":
            return waiting
    return waiting
