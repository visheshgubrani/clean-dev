#!/usr/bin/env python3
"""Lint a project's clean-dev records.

Usage: python3 check_docs.py [project_root]
Prints ERROR/WARN lines and a phase summary. Exits 1 if there are errors.
Formats are defined in references/templates.md. docs/archive/ and docs/logs/ are ignored.

Errors are integrity problems: a missing record, a malformed ID, approval, route, or
citation. Warnings are flags to decide on: fix them, or say in one line why not.
Plans with 'Format: 5' get every check, 'Format: 4' plans the v4 checks, and older plans
are history: only their heading, Approved: line, and checkboxes are checked. Word
budgets apply to living records and to plans that are not built yet.
"""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

VERSION = "5"
STATUSES = {"planned", "approved", "built", "done", "dropped"}
NEEDS_APPROVAL = {"approved", "built", "done"}
ALL_TASKS_DONE = {"built", "done"}
ACTIVE = {"planned", "approved"}
KINDS = {4: {"feature": ["Requirements"], "fix": ["Bug", "Requirements"]},
         5: {"feature": ["Requirements"], "fix": ["Bug", "Requirements"], "research": ["Question"]}}
SECTIONS = ["Goal", "Tasks", "Acceptance"]
HEADER_LINES = {4: ["Depends on", "Touches"], 5: ["Depends on"]}
MAX_TASKS = 9
FIX_TASKS = 3
ENTRY_LINES = 8  # v4 Log entries and decisions
PLAN_LINES = 250  # v4 plans

# Word budgets (warnings). Mermaid blocks don't count.
AGENTS_WORDS = 700
AGENTS_LINE = 250
OWNER_BULLETS = 15
OWNER_PATHS = 2
OWNER_WORDS = 35
SECTION_BULLETS = 10
PLAN_WORDS = 1000
FIX_WORDS = 400
ITEM_WORDS = 60
MAX_C_ITEMS = 12
TITLE_WORDS = 10
READ_ITEMS = 6
ENTRY_WORDS = 80
REVIEW_LINE_WORDS = 50
RULE_WORDS = 60
SPEC_WORDS = 1200
SPEC_DIAGRAMS = 2
ARCH_WORDS = 1500
TARGET_WORDS = 3000
DECISION_WORDS = 120

DASH = r"\s*[·|—–-]\s*"
DATE = r"\d{4}-\d{2}-\d{2}"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
PLAN_NAME = re.compile(rf"^(P\d{{2,3}})-{SLUG}\.md$")
SPEC_NAME = re.compile(rf"^{SLUG}\.md$")
ROW = re.compile(r"^\|\s*(P[^|]*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")
MILESTONE = re.compile(r"^###\s+Milestone\s+(\d+)\b")
EXIT_RESULT = re.compile(rf"^Exit result:\s*(pending|passed|waived)\b(?:\s+({DATE}))?", re.I)
CHECKLIST = re.compile(r"^- \[([ xX])\] (P\d{2,3}-T\d{2})\s+(.+)$")
BAD_TASK_ID = re.compile(r"^- \[[ xX]\] (P\d{1,3}-T\d+(?:\.\d+|[a-z]+)\b)")
LOG_PHASE = re.compile(rf"^### (Baseline|Changed|Decision|Ready for review|Review \d+|Outcome|Manual){DASH}{DATE}\s*$")
LOG_TASK = re.compile(rf"^### (P\d{{2,3}}-T\d{{2}}){DASH}(blocked|cleared|result){DASH}{DATE}\s*$")
ROUTE = re.compile(r"(?:→|->)\s*(fixed|backlog|user|P\d{2,3}-T\d{2})\s*\.?\s*$")
MANUAL = re.compile(r"^Manual:\s*(none|passed|pending|waived)\b", re.I)
APPROVED_GROUP = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(.+)$")
TASK_RANGE = re.compile(r"^T(\d{2})(?:\s*[–-]\s*T(\d{2}))?$")
APPROVED_MILESTONE = re.compile(r"^milestone (\d+)$", re.I)
PATH_LINE = re.compile(r"\b[\w./-]+\.(?:ts|tsx|js|jsx|mjs|py|go|rs|rb|java|kt|swift|css|sql|vue|svelte):\d+\b")
BANNED_HEADING = re.compile(r"^#+\s*(?:(?:increment|unit|slice|batch|sub-?phase|step)\s+\d|track\s+[a-z0-9]\b)", re.I)
LETTERED = re.compile(r"^#+\s*(?:phase\s+)?\d{1,3}[a-z]\b", re.I)
DECISION = re.compile(r"^## (D\d{3})\b(.*)$")
DECISION_STATUS = re.compile(r"\b(proposed|accepted|superseded)\b", re.I)
PROPOSED_FOR = re.compile(r"\bproposed\s*\((P\d{2,3})\)", re.I)
PHASE_ID = re.compile(r"\bP\d{2,3}\b")
RULE = re.compile(r"^- (R\d+)\b")
INVARIANT = re.compile(r"^- (I\d{2,3})\b")
TAG = re.compile(rf"\[({SLUG}) (R\d+|new)\]")
SPEC_CITE = re.compile(rf"\b({SLUG}) (R\d+)\b")
CITED_ID = re.compile(r"\b(D\d{3}|I\d{2,3})\b")
OTHER_PLAN_C = re.compile(r"\b(P\d{2,3})(?:'s)?\s+C\d+\b")
BACKTICK = re.compile(r"`([^`\s]+)`")
STATUS_LINE = re.compile(r"^[-*]?\s*\**status\**:", re.I)
IN_PROGRESS = re.compile(r"\bin[ _]progress\b", re.I)
TEST_COUNT = re.compile(r"\b\d+ (?:tests?|passed|passing)\b")
RECORD_EDIT = re.compile(r"\b(?:docs/specs/|DECISIONS\b|ROADMAP\b|TARGET\b)")
TRACKER = re.compile(r"(gap|todo|known[-_ ]?issue|backlog)", re.I)
NOT_A_PATH = set("<>*?{}$|:=,;()[]'\"")
SOURCE_IDS = re.compile(r"\bP\d{1,3}-T\d{1,2}\b|\bD\d{3}\b|\bI\d{2}\b|\b[Pp]hase \d+\b|\b[Mm]ilestone \d+\b")
SOURCE_EXT = re.compile(r"\.(py|pyi|ts|tsx|js|jsx|mjs|cjs|go|rs|rb|java|kt|swift|vue|svelte|sql|toml|ya?ml|sh)$")
LOCKFILE = (
    r"(^|/)(?:package-lock\.json|pnpm-lock\.yaml|yarn\.lock|bun\.lockb?|Cargo\.lock|"
    r"Gemfile\.lock|poetry\.lock|uv\.lock|Pipfile\.lock|composer\.lock|flake\.lock|"
    r"Podfile\.lock|go\.sum|gradle\.lockfile)$|\.lock$"
)
SOURCE_SKIP = re.compile(
    rf"(^|/)(node_modules|vendor|dist|build|\.next|target|docs|kspCaches|generated)/"
    rf"|\.min\.\w+$|\.d\.ts$|_Impl\.kt$|{LOCKFILE}"
)
ABS_HOME_PATH = re.compile(r"(?:/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/)")


@dataclass
class Report:
    root: Path
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    summary: list[str] = field(default_factory=list)

    def err(self, path: Path, msg: str) -> None:
        self.errors.append(f"ERROR {self._rel(path)}: {msg}")

    def warn(self, path: Path, msg: str) -> None:
        self.warnings.append(f"WARN  {self._rel(path)}: {msg}")

    def _rel(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.root))
        except ValueError:
            return str(path)


@dataclass
class Phase:
    status: str
    target: str | None
    milestone: int | None


@dataclass
class Milestone:
    num: int
    result: str  # pending, passed, or waived


@dataclass
class Entry:
    kind: str  # Baseline, Changed, Ready, Review, Outcome, Manual, blocked, cleared, result
    title: str
    body: list[str]


@dataclass
class Plan:
    pid: str
    path: Path
    fmt: int  # 0 for history, 4, or 5
    kind: str | None
    approved: set[int] | None  # None means pending
    milestone: int | None  # set when approved as part of a milestone
    tasks: dict[str, bool]  # task id -> checked
    titles: dict[str, str]
    fields: dict[str, list[str]]  # task id -> indented field lines
    lines: list[str]  # the lines above ## Log
    log: list[Entry] = field(default_factory=list)

    @property
    def kinds(self) -> list[str]:
        return [entry.kind for entry in self.log]


def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def prose(lines: list[str]) -> list[str]:
    """Lines outside Mermaid blocks, which word budgets don't count."""
    out, mermaid = [], False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            mermaid = stripped.startswith("```mermaid") if not mermaid else False
            continue
        if not mermaid:
            out.append(line)
    return out


def words(lines: list[str] | str) -> int:
    text = lines if isinstance(lines, str) else "\n".join(prose(lines))
    return len(re.findall(r"\S+", text))


def sections(lines: list[str]) -> dict[str, list[str]]:
    """Map each `## ` heading to the lines under it."""
    out: dict[str, list[str]] = {}
    current = None
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            out[current] = []
        elif current is not None:
            out[current].append(line)
    return out


def header_value(lines: list[str], name: str) -> str | None:
    for line in lines:
        if line.startswith("## "):
            break
        if line.startswith(f"{name}:"):
            return line.split(":", 1)[1].strip()
    return None


def parse_approved(value: str) -> tuple[set[int], int | None] | None | str:
    """Return (approved task numbers, milestone), None for pending, or an error message."""
    if value == "pending":
        return None
    numbers: set[int] = set()
    milestone = None
    for group in re.split(r";", value):
        match = APPROVED_GROUP.match(group.strip())
        if not match:
            return f"cannot parse approval group '{group.strip()}'"
        for item in match.group(2).split(","):
            item = item.strip()
            by_milestone = APPROVED_MILESTONE.match(item)
            if item == "all" or by_milestone:
                numbers.update(range(1, 1000))
                milestone = int(by_milestone.group(1)) if by_milestone else milestone
                continue
            task = TASK_RANGE.match(item)
            if not task:
                return f"cannot parse task range '{item}'"
            start = int(task.group(1))
            end = int(task.group(2) or start)
            numbers.update(range(start, end + 1))
    return numbers, milestone


def check_text(path: Path, lines: list[str], r: Report, strict: bool) -> None:
    """Status, test counts, and line-number references don't belong in lasting records."""
    for line in lines:
        text = line.strip()
        if STATUS_LINE.match(text) or (strict and IN_PROGRESS.search(text)):
            r.warn(path, f"status belongs in docs/ROADMAP.md: '{text[:60]}'")
        elif TEST_COUNT.search(text):
            r.warn(path, f"test counts belong in commits: '{text[:60]}'")
        if PATH_LINE.search(line):
            r.warn(path, f"line-number reference goes stale: '{text[:60]}'")


# Lasting records

def check_agents(root: Path, r: Report) -> None:
    path = root / "AGENTS.md"
    if not path.is_file():
        r.err(path, "missing")
        return
    lines = read_lines(path)
    check_text(path, lines, r, strict=True)
    if any(ABS_HOME_PATH.search(line) for line in lines):
        r.warn(path, "hardcoded home path; use '~/' so every machine and agent can run it")
    if words(lines) > AGENTS_WORDS:
        r.warn(path, f"{words(lines)} words; keep it to {AGENTS_WORDS} (move detail to ARCHITECTURE, a spec, or generated help)")
    long_lines = [line for line in lines if len(line) > AGENTS_LINE]
    if long_lines:
        r.warn(path, f"{len(long_lines)} line(s) over {AGENTS_LINE} characters; split or generate them: "
                     f"'{long_lines[0].strip()[:50]}'")
    found = sections(lines)
    workflow = "\n".join(found.get("Workflow", []))
    if "clean-dev" not in workflow:
        r.err(path, "needs the '## Workflow' block naming clean-dev (templates.md), so every session follows it")
    owners = [line for line in found.get("Where things live", []) if line.startswith("- ")]
    if len(owners) > OWNER_BULLETS:
        r.warn(path, f"'Where things live' has {len(owners)} bullets; list concerns ({OWNER_BULLETS} or fewer), "
                     "and put modules in the ARCHITECTURE module table")
    wordy_owners = [line for line in owners if words(line) > OWNER_WORDS]
    if wordy_owners:
        r.warn(path, f"{len(wordy_owners)} owner line(s) exceed {OWNER_WORDS} words; keep each concern to one concise line: "
                     f"'{wordy_owners[0][:50]}'")
    crowded = [line for line in owners if len([t for t in BACKTICK.findall(line) if "/" in t or "." in t]) > OWNER_PATHS]
    if crowded:
        r.warn(path, f"{len(crowded)} owner line(s) name more than {OWNER_PATHS} paths; one concern has one owner: "
                     f"'{crowded[0][:50]}'")
    for sec in ("Patterns", "Gotchas"):
        items = [line for line in found.get(sec, []) if line.startswith("- ")]
        if len(items) > SECTION_BULLETS:
            r.warn(path, f"'{sec}' has {len(items)} bullets; prune stale or enforced entries to {SECTION_BULLETS} or fewer")
    for name in ("CLAUDE.md", "GEMINI.md"):
        pointer = root / name
        if pointer.is_file() and "AGENTS.md" not in pointer.read_text(encoding="utf-8"):
            r.warn(pointer, "should point at AGENTS.md (for example '@AGENTS.md'), so every agent reads the same rules")


def check_architecture(root: Path, r: Report) -> set[str]:
    path = root / "docs" / "ARCHITECTURE.md"
    invariants: set[str] = set()
    if not path.is_file():
        return invariants
    lines = read_lines(path)
    check_text(path, lines, r, strict=False)
    if words(lines) > ARCH_WORDS:
        r.warn(path, f"{words(lines)} words; keep it near {ARCH_WORDS}, with area behavior in specs")
    imports = [line for line in lines if line.startswith("Imports flow:")]
    if imports and not re.search(r"enforced by", imports[0], re.I):
        r.warn(path, "the 'Imports flow:' line names no check; add 'Enforced by <test or lint rule>'")
    for line in lines:
        match = INVARIANT.match(line)
        if match:
            if match.group(1) in invariants:
                r.err(path, f"duplicate invariant {match.group(1)}")
            invariants.add(match.group(1))
    return invariants


def check_specs(root: Path, r: Report) -> dict[str, set[str]]:
    specs: dict[str, set[str]] = {}
    folder = root / "docs" / "specs"
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if not SPEC_NAME.match(path.name):
            r.err(path, "filename must be a kebab-case area name, e.g. checkout.md")
            continue
        lines = read_lines(path)
        if not lines or not lines[0].startswith("# "):
            r.err(path, "first line must be '# <Area>'")
        if words(lines) > SPEC_WORDS:
            r.warn(path, f"{words(lines)} words; split a sub-area out past {SPEC_WORDS}")
        diagrams = sum(1 for line in lines if line.strip().startswith("```mermaid"))
        if diagrams > SPEC_DIAGRAMS:
            r.warn(path, f"{diagrams} diagrams; keep one per flow and replace it at close instead of adding another")
        check_text(path, lines, r, strict=False)
        found = sections(lines)
        if "Rules" not in found:
            r.err(path, "missing section '## Rules'")
        rules: set[str] = set()
        long_rules: list[str] = []
        for line in found.get("Rules", []):
            match = RULE.match(line)
            if match:
                if match.group(1) in rules:
                    r.err(path, f"duplicate rule {match.group(1)}")
                rules.add(match.group(1))
                if words(line) > RULE_WORDS:
                    long_rules.append(f"{match.group(1)} ({words(line)})")
            elif line.startswith("- "):
                r.warn(path, f"number each rule R<n>: '{line[:60]}'")
        if long_rules:
            r.warn(path, f"{len(long_rules)} rule(s) over {RULE_WORDS} words; split each into smaller rules: "
                         f"{', '.join(long_rules[:6])}")
        if "Rules" in found and not rules:
            r.warn(path, "has no rules yet; create a spec when its first phase closes, not as an empty placeholder")
        specs[path.stem] = rules
    return specs


def path_candidate(token: str) -> str | None:
    """A backticked token that looks like a repo path, or None."""
    if "/" not in token or any(c in NOT_A_PATH for c in token):
        return None
    if token.startswith(("/", "~", "@", "-", "..", "http")):
        return None
    token = token[2:] if token.startswith("./") else token
    if token.startswith("docs/"):
        return None
    return token


def check_paths(root: Path, paths: list[Path], r: Report) -> None:
    """Backticked code paths must exist. Tokens whose first segment isn't in the repo are skipped."""
    for path in paths:
        if not path.is_file():
            continue
        fenced = False
        for line in read_lines(path):
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if fenced:
                continue
            for token in BACKTICK.findall(line):
                candidate = path_candidate(token)
                if not candidate:
                    continue
                bases = [root, path.parent]
                first = candidate.split("/")[0]
                if not any((base / first).exists() for base in bases):
                    continue
                if not any((base / candidate).exists() for base in bases):
                    r.err(path, f"`{candidate}` does not exist; update or remove it")


def check_roadmap(root: Path, r: Report) -> tuple[dict[str, Phase], list[Milestone]]:
    path = root / "docs" / "ROADMAP.md"
    phases: dict[str, Phase] = {}
    milestones: list[Milestone] = []
    if not path.is_file():
        r.err(path, "missing")
        return phases, milestones
    current: Milestone | None = None
    unplanned: list[str] = []
    for line in read_lines(path):
        heading = MILESTONE.match(line)
        if heading:
            current = Milestone(int(heading.group(1)), "pending")
            milestones.append(current)
            continue
        if line.startswith("## "):
            current = None
        result = EXIT_RESULT.match(line.strip())
        if result and current:
            current.result = result.group(1).lower()
        row = ROW.match(line)
        if not row or row.group(1) == "ID":
            continue
        pid, _, status, plan_cell = row.groups()
        if not re.fullmatch(r"P\d{2,3}", pid):
            r.err(path, f"bad phase ID '{pid}' (use P01, P02…, never letters)")
            continue
        if pid in phases:
            r.err(path, f"duplicate phase {pid}")
        if status not in STATUSES:
            r.err(path, f"{pid} has status '{status}'; use one of {', '.join(sorted(STATUSES))}")
        link = re.search(r"\]\(([^)]+)\)", plan_cell)
        target = link.group(1) if link else None
        if target:
            if not (path.parent / target).is_file():
                r.err(path, f"{pid} links to missing file {target}")
            elif target.startswith("plans/") and not Path(target).name.startswith(pid + "-"):
                r.err(path, f"{pid} links to another phase's plan {target}")
        elif status == "planned":
            unplanned.append(pid)
        elif status != "dropped":
            r.err(path, f"{pid} is {status} but has no plan link")
        phases[pid] = Phase(status, target, current.num if current else None)
    if unplanned:
        one = len(unplanned) == 1
        r.warn(path, f"{', '.join(unplanned)} {'is' if one else 'are'} numbered but {'has' if one else 'have'} no plan; "
                     "keep outlines unnumbered under '## Next' and number a phase when its plan is written")
    for i, earlier in enumerate(milestones):
        if earlier.result != "pending":
            continue
        for later in milestones[i + 1:]:
            started = sorted(pid for pid, p in phases.items()
                             if p.milestone == later.num and p.status in NEEDS_APPROVAL)
            if started:
                r.warn(path, f"Milestone {later.num} has {', '.join(started)} under way while Milestone "
                             f"{earlier.num}'s exit is pending; record 'Exit result: passed|waived <date>' first")
        break
    return phases, milestones


# Plans

def check_plan(path: Path, phases: dict[str, Phase], r: Report) -> Plan | None:
    name = PLAN_NAME.match(path.name)
    if not name:
        r.err(path, "filename must be P<NN>-kebab-slug.md")
        return None
    pid = name.group(1)
    status = phases[pid].status if pid in phases else None
    closed = status in (ALL_TASKS_DONE | {"dropped"})
    lines = read_lines(path)
    if not lines or not re.match(rf"^# {pid}\s+\S", lines[0]):
        r.err(path, f"first line must be '# {pid} <title>'")
    raw_fmt = header_value(lines, "Format")
    if raw_fmt is not None and raw_fmt.isdigit() and int(raw_fmt) > int(VERSION):
        r.warn(path, f"uses 'Format: {raw_fmt}', newer than this script (v{VERSION}); update your clean-dev skill install")
        fmt = 0
    elif raw_fmt not in (None, "3", "4", "5"):
        r.err(path, f"unknown 'Format: {raw_fmt}' (write new plans as 'Format: 5')")
        fmt = 0
    else:
        fmt = int(raw_fmt) if raw_fmt in ("4", "5") else 0
    approved_raw = header_value(lines, "Approved")
    approved: set[int] | None = None
    milestone = None
    if approved_raw is None:
        r.err(path, "needs an 'Approved:' line")
    else:
        parsed = parse_approved(approved_raw)
        if isinstance(parsed, str):
            r.err(path, f"Approved: {parsed}")
        elif parsed is not None:
            approved, milestone = parsed

    log_at = next((i for i, line in enumerate(lines) if line.strip() == "## Log"), len(lines))
    body, log = lines[:log_at], lines[log_at + 1:]
    found = sections(body)
    kind = header_value(body, "Kind")
    plan = Plan(pid, path, fmt, kind, approved, milestone, {}, {}, {}, body)
    checklist(plan, found.get("Tasks", []), closed, r)
    if approved is not None:
        for tid, checked in plan.tasks.items():
            if checked and int(tid.split("-T")[1]) not in approved:
                r.err(path, f"{tid} is checked but outside the Approved: range")
    if fmt:
        check_structure(plan, found, log_at < len(lines), closed, r)
        plan.log = check_log(plan, log, closed, r)
    return plan


def checklist(plan: Plan, body: list[str], closed: bool, r: Report) -> None:
    """Checklist items with their indented fields. v4+ items need 'Done when:'."""
    current: str | None = None
    for line in body:
        bad = BAD_TASK_ID.match(line)
        if bad:
            r.err(plan.path, f"task ID {bad.group(1)}: number tasks T01, T02…; never decimal or lettered")
        item = CHECKLIST.match(line)
        if item:
            current = item.group(2)
            if current in plan.tasks:
                r.err(plan.path, f"duplicate task {current}")
            plan.tasks[current] = item.group(1) != " "
            plan.titles[current] = item.group(3)
            plan.fields.setdefault(current, [])
        elif current and line[:1] in (" ", "\t"):
            plan.fields[current].append(line.strip())
        elif line.strip():
            current = None
    if not plan.fmt:
        return
    for tid, lines in plan.fields.items():
        if not tid.startswith(plan.pid + "-"):
            r.err(plan.path, f"task {tid} does not belong to {plan.pid}")
        if tid.endswith("-T00"):
            r.err(plan.path, f"{tid}: number tasks from T01; never carry work into a phase as T00")
        if not any(line.startswith("Done when:") for line in lines):
            r.err(plan.path, f"{tid} needs an indented 'Done when:' line")
    if not closed and len(plan.tasks) > MAX_TASKS:
        r.warn(plan.path, f"{len(plan.tasks)} tasks; a phase is 8 tasks or fewer plus one review fix task, so split it")


def check_structure(plan: Plan, found: dict[str, list[str]], has_log: bool, closed: bool, r: Report) -> None:
    path, lines, kinds = plan.path, plan.lines, KINDS[plan.fmt]
    if plan.kind not in kinds:
        r.err(path, f"needs 'Kind: {' | '.join(kinds)}'")
    for name in HEADER_LINES[plan.fmt]:
        if header_value(lines, name) is None:
            r.err(path, f"needs a '{name}:' line")
    for section in SECTIONS + kinds.get(plan.kind or "", []):
        if section not in found:
            r.err(path, f"missing section '## {section}'")
    if not has_log:
        r.err(path, "missing section '## Log' (the plan's last section)")
    if not closed:
        if plan.fmt == 4 and len(lines) > PLAN_LINES:
            r.warn(path, f"{len(lines)} lines above the Log; keep plans near 200 by stating seams and outcomes, not implementation")
        for line in lines:
            if PATH_LINE.search(line):
                r.warn(path, f"line-number reference goes stale: '{line.strip()[:60]}'")
            if BANNED_HEADING.match(line) or LETTERED.match(line):
                r.warn(path, f"use tasks (PNN-TNN) or separate phases, not sub-units: '{line.strip()[:60]}'")


def check_log(plan: Plan, log: list[str], closed: bool, r: Report) -> list[Entry]:
    """Validate '### <entry> · <date>' entries and return them in order."""
    entries: list[Entry] = []
    current: Entry | None = None
    for line in log:
        if line.startswith("## "):
            r.err(plan.path, f"'## Log' must be the last section: '{line[:60]}'")
            break
        if not line.startswith("### "):
            if current and line.strip():
                current.body.append(line.strip())
            continue
        title = line[4:].strip()
        phase, task = LOG_PHASE.match(line), LOG_TASK.match(line)
        if phase:
            current = Entry(phase.group(1).split()[0], title, [])
        elif task:
            if task.group(1) not in plan.tasks:
                r.err(plan.path, f"log entry for unknown task {task.group(1)}")
            current = Entry(task.group(2), title, [])
        else:
            if not closed:
                r.warn(plan.path, f"unexpected log heading '{line[:60]}'")
            current = Entry("unknown", title, [])
        entries.append(current)
    kinds = [e.kind for e in entries]
    if kinds.count("Outcome") > 1:
        r.warn(plan.path, "more than one Outcome entry; the Log is append-only, so record later results as a Manual entry")
    if plan.fmt == 5 and not closed:
        if kinds.count("Review") > 1:
            r.warn(plan.path, "more than one Review entry; clean-dev is one review, one fix task, then close (no review→fix→review loop)")
        if kinds.count("Ready") > 1:
            r.warn(plan.path, "more than one 'Ready for review' entry; after the review fix task, close directly without a second review")
    for entry in entries:
        if plan.fmt == 4 and not closed and len(entry.body) > ENTRY_LINES:
            r.warn(plan.path, f"log entry '{entry.title}' is over {ENTRY_LINES} lines")
        if plan.fmt == 5:
            check_entry(plan, entry, closed, r)
    return entries


def check_entry(plan: Plan, entry: Entry, closed: bool, r: Report) -> None:
    """Format 5 rules for Review and Outcome entries."""
    if entry.kind == "Review":
        findings = [line for line in entry.body if line.startswith("- ")]
        if not closed and not findings and not any(s in " ".join(entry.body) for s in ("No findings.", "Waived by the user.")):
            r.warn(plan.path, f"'{entry.title}' lists no findings; write 'No findings.' or 'Waived by the user.'")
        fix_targets: set[str] = set()
        for line in findings:
            route = ROUTE.search(line)
            if not route:
                r.err(plan.path, f"review line needs one route (→ fixed | → {plan.pid}-TNN | → backlog | → user): '{line[:60]}'")
            elif route.group(1).startswith("P"):
                if route.group(1) not in plan.tasks:
                    r.err(plan.path, f"review line routes to {route.group(1)}, which is not a task of {plan.pid}")
                else:
                    fix_targets.add(route.group(1))
            if not closed and words(line) > REVIEW_LINE_WORDS:
                r.warn(plan.path, f"a {words(line)}-word review line; one finding per line, {REVIEW_LINE_WORDS} words or fewer")
        if len(fix_targets) > 1:
            r.err(plan.path, f"'{entry.title}' routes findings to multiple fix tasks ({', '.join(sorted(fix_targets))}); collect them into one fix task")
    elif entry.kind == "Outcome":
        text = "\n".join(entry.body)
        if not re.search(r"^Delivered:", text, re.M):
            r.err(plan.path, "the Outcome needs a 'Delivered:' line")
        if not any(MANUAL.match(line) for line in entry.body):
            r.err(plan.path, "the Outcome needs 'Manual: none | passed | pending: <which> | waived by the user: <which>'")


def check_plans(root: Path, phases: dict[str, Phase], r: Report) -> dict[str, Plan]:
    plans: dict[str, Plan] = {}
    folder = root / "docs" / "plans"
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        plan = check_plan(path, phases, r)
        if plan:
            if plan.pid in plans:
                r.err(path, f"second plan file for {plan.pid}")
            plans[plan.pid] = plan
    return plans


def check_budgets(plan: Plan, r: Report) -> None:
    """Size flags for a plan that is not built yet. Each is a decision: fix it, or say why not."""
    path = plan.path
    size = words(plan.lines)
    if size > PLAN_WORDS:
        r.warn(path, f"{size} words above the Log; aim near 500: cut private design, move design that spans "
                     f"phases into a spec or TARGET, or split the phase")
    if plan.kind == "fix" and (size > FIX_WORDS or len(plan.tasks) > FIX_TASKS):
        r.warn(path, f"a fix plan is {FIX_TASKS} tasks and {FIX_WORDS} words or fewer; a bigger change is a phase")
    c_count = 0
    for line in sections(plan.lines).get("Requirements", []):
        if re.match(r"^C\d+\.", line):
            c_count += 1
            if words(line) > ITEM_WORDS:
                r.warn(path, f"{line.split('.')[0]} is {words(line)} words; state one observable behavior in {ITEM_WORDS} or fewer")
    if plan.fmt == 5 and c_count > MAX_C_ITEMS:
        r.warn(path, f"{c_count} requirements; past {MAX_C_ITEMS} usually means two phases — consider splitting")
    read = [item for item in (header_value(plan.lines, "Read") or "").split(",") if item.strip()]
    if len(read) > READ_ITEMS:
        r.warn(path, f"Read: lists {len(read)} items; name the {READ_ITEMS} or fewer this phase can't be built without")
    for tid, title in plan.titles.items():
        if plan.fmt == 5 and words(title) > TITLE_WORDS:
            r.warn(path, f"{tid} title is {words(title)} words; one verb phrase of {TITLE_WORDS} or fewer, or split the task")
        if any(RECORD_EDIT.search(line) for line in plan.fields.get(tid, []) if line.startswith("Done when:")):
            r.warn(path, f"{tid} assigns record edits; specs, DECISIONS, ROADMAP, and TARGET change at Close")
    if plan.fmt == 5:
        for entry in plan.log:
            if entry.kind != "Review" and words("\n".join(entry.body)) > ENTRY_WORDS:
                r.warn(path, f"log entry '{entry.title}' is over {ENTRY_WORDS} words")


# Decisions, the target design, and stray trackers

def check_decisions(root: Path, r: Report) -> dict[str, str]:
    """Map decision ID -> heading. Legacy entries keep status in the body and skip the newer checks."""
    path = root / "docs" / "DECISIONS.md"
    if not path.is_file():
        return {}
    entries: list[tuple[str, str, list[str]]] = []
    for line in read_lines(path):
        match = DECISION.match(line)
        if match:
            entries.append((match.group(1), match.group(2), []))
        elif line.startswith("## "):
            entries.append(("", "", []))
        elif entries:
            entries[-1][2].append(line)
    out: dict[str, str] = {}
    for did, heading, body in entries:
        if not did:
            continue
        if did in out:
            r.err(path, f"duplicate decision {did}")
        out[did] = heading
        if DECISION_STATUS.search(heading):
            size = len([x for x in body if x.strip()])
            if size > ENTRY_LINES:
                r.warn(path, f"{did} is {size} lines; keep entries to {ENTRY_LINES}")
            if re.search(r"\bproposed\b", heading, re.I) and words(body) > DECISION_WORDS:
                r.warn(path, f"{did} is {words(body)} words; keep a decision to {DECISION_WORDS}")
            if not any(x.startswith("Rejected:") for x in body):
                r.warn(path, f"{did} needs a 'Rejected:' line (a choice with no viable alternative isn't a decision)")
            for x in body:
                if x.startswith("Revisit when:") and PHASE_ID.search(x) and not re.search(r"\d", PHASE_ID.sub("", x)):
                    r.warn(path, f"{did} 'Revisit when:' names a phase; give the measured threshold that would change it")
        elif not any(DECISION_STATUS.search(x) for x in body if "status" in x.lower()):
            r.err(path, f"{did} heading needs a status: proposed, accepted, or superseded by DNNN")
    return out


def check_target(root: Path, phases: dict[str, Phase], r: Report) -> None:
    """TARGET.md holds only what is not built yet: Close deletes what its phase built."""
    path = root / "docs" / "TARGET.md"
    if not path.is_file():
        return
    lines = read_lines(path)
    if words(lines) > TARGET_WORDS:
        r.warn(path, f"{words(lines)} words; keep the target to {TARGET_WORDS}, with reasons in DECISIONS")
    built = {pid for pid, p in phases.items() if p.status in ALL_TASKS_DONE}
    for line in lines:
        if line.startswith("## "):
            named = set(PHASE_ID.findall(line))
            if named and named <= built:
                r.err(path, f"section '{line[3:].strip()[:50]}' was built by {', '.join(sorted(named))}; "
                            "move what is true to ARCHITECTURE or a spec, and delete it here")
            elif named & built:
                r.warn(path, f"section '{line[3:].strip()[:50]}': trim what {', '.join(sorted(named & built))} built")
        elif line.startswith("|"):
            cells = {c.strip() for c in line.strip("|").split("|")}
            done = sorted(cells & built)
            if done:
                r.warn(path, f"a row for {', '.join(done)}, which is built; delete it: '{line.strip()[:50]}'")


def check_trackers(root: Path, r: Report) -> None:
    docs = root / "docs"
    candidates = [p for p in sorted(docs.rglob("*.md")) if "archive" not in p.relative_to(docs).parts
                  and p.parent.name not in ("plans", "specs", "logs", "reports")] if docs.is_dir() else []
    candidates += [p for p in (root / "TODO.md",) if p.is_file()]
    for path in candidates:
        if path.name != "ROADMAP.md" and TRACKER.search(path.stem):
            r.warn(path, "a separate list of open work drifts; fold it into the docs/ROADMAP.md Backlog")


def check_source_ids(root: Path, r: Report) -> None:
    """Plan, decision, and milestone IDs don't belong in code, tests, or config."""
    try:
        files = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True,
                               check=True).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        return
    hits: list[str] = []
    for rel in files:
        if not SOURCE_EXT.search(rel) or SOURCE_SKIP.search(rel):
            continue
        file = root / rel
        try:
            if file.stat().st_size > 1_000_000:
                continue
            for line in file.read_text(encoding="utf-8").splitlines():
                if SOURCE_IDS.search(line):
                    hits.append(f"{rel}: {line.strip()[:60]}")
        except (OSError, UnicodeDecodeError):
            continue
    if hits:
        r.warn(root, f"{len(hits)} source lines carry plan, decision, or milestone IDs; remove them "
                                   f"when a task touches the file. First: {'; '.join(hits[:3])}")


def check_legacy(root: Path, r: Report) -> None:
    legacy = [root / "docs" / "phases", root / "docs" / "plan", root / "docs" / "PLAN.md"]
    legacy += sorted(root.glob("phase*.md"))
    for path in legacy:
        if path.exists():
            r.warn(path, "legacy plan location; see references/foundations.md (archive under docs/archive/)")


# Cross-checks

def cross_check(root: Path, phases: dict[str, Phase], milestones: list[Milestone], plans: dict[str, Plan],
                decisions: dict[str, str], r: Report) -> None:
    roadmap = root / "docs" / "ROADMAP.md"
    known_milestones = {m.num: m for m in milestones}
    for pid, plan in plans.items():
        if pid not in phases:
            r.err(plan.path, f"{pid} is not listed in docs/ROADMAP.md")
            continue
        status = phases[pid].status
        open_tasks = sum(1 for done in plan.tasks.values() if not done)
        all_done = bool(plan.tasks) and not open_tasks
        if status in NEEDS_APPROVAL and plan.approved is None:
            r.err(roadmap, f"{pid} is {status} but its plan says 'Approved: pending'")
        if status in ALL_TASKS_DONE and open_tasks:
            r.err(roadmap, f"{pid} is {status} but {open_tasks} task(s) are unchecked")
        if status == "planned" and plan.approved is not None:
            r.warn(roadmap, f"{pid} plan is approved but ROADMAP still says planned")
        if plan.milestone is not None:
            milestone = known_milestones.get(plan.milestone)
            if milestone is None:
                r.err(plan.path, f"approved as part of milestone {plan.milestone}, which ROADMAP doesn't have")
            elif phases[pid].milestone != plan.milestone:
                r.err(plan.path, f"approved as part of milestone {plan.milestone}, but ROADMAP lists {pid} elsewhere")
        if status in ACTIVE:
            check_budgets(plan, r)
        if plan.fmt:
            kinds = plan.kinds
            if status in ALL_TASKS_DONE and "Review" not in kinds:
                r.err(plan.path, f"{pid} is {status} but its Log has no Review entry (a waived review is recorded as one)")
            if plan.fmt == 5 and status in ALL_TASKS_DONE and "Outcome" not in kinds:
                r.err(plan.path, f"{pid} is {status} but its Log has no Outcome entry")
            if "Outcome" in kinds and status not in ALL_TASKS_DONE:
                r.err(roadmap, f"{pid} has an Outcome entry but ROADMAP says {status}")
            if (status in ALL_TASKS_DONE or "Outcome" in kinds) and unresolved_user_findings(plan):
                r.err(plan.path, f"{pid} has an unresolved '→ user' finding; record the user's answer in a Changed or Decision entry before Outcome")
            if status == "approved" and all_done and "Ready" not in kinds:
                r.warn(plan.path, f"{pid} has every task checked but no 'Ready for review' entry")
            if status == "done" and manual_pending(plan):
                r.err(roadmap, f"{pid} is done but its manual checks are pending; append "
                               "'### Manual · <date>' with passed or waived first")
        elif status == "approved" and all_done:
            r.warn(roadmap, f"{pid} has every task checked but ROADMAP still says approved")
    for did, heading in decisions.items():
        match = PROPOSED_FOR.search(heading)
        if not match:
            continue
        phase = phases.get(match.group(1))
        if phase and phase.status in ALL_TASKS_DONE:
            r.warn(root / "docs" / "DECISIONS.md", f"{did} is still proposed but {match.group(1)} is built; mark it accepted")
        elif match.group(1) not in plans:
            r.warn(root / "docs" / "DECISIONS.md", f"{did} is proposed for {match.group(1)}, which has no plan; "
                                                    "record a decision when its phase is planned")


def manual_pending(plan: Plan) -> bool:
    """True when Outcome or a later Manual entry still leaves checks pending."""
    state = None
    for entry in plan.log:
        if entry.kind == "Outcome":
            for line in entry.body:
                match = MANUAL.match(line)
                if match:
                    state = "pending" if re.search(r"\bpending\b", line, re.I) else match.group(1).lower()
        elif entry.kind == "Manual":
            text = " ".join(entry.body)
            if re.search(r"\bpending\b", text, re.I):
                state = "pending"
            elif re.search(r"\b(passed|waived)\b", text, re.I):
                state = "passed"
    return state == "pending"


def unresolved_user_findings(plan: Plan) -> bool:
    """True if a Review routed a finding to user and no Changed or Decision entry settled it before Outcome."""
    pending_user = False
    for entry in plan.log:
        if entry.kind == "Review":
            for line in entry.body:
                if line.startswith("- "):
                    route = ROUTE.search(line)
                    if route and route.group(1) == "user":
                        pending_user = True
        elif entry.kind in ("Changed", "Decision"):
            pending_user = False
        elif entry.kind == "Outcome" and pending_user:
            return True
    return pending_user


def check_citations(root: Path, phases: dict[str, Phase], plans: dict[str, Plan],
                    decisions: dict[str, str], invariants: set[str], specs: dict[str, set[str]], r: Report) -> None:
    """Plans not yet built may cite only IDs, specs, and rules that exist."""
    for pid, plan in plans.items():
        if not plan.fmt or pid not in phases or phases[pid].status not in ACTIVE:
            continue
        missing: set[str] = set()
        for line in plan.lines:
            for cited in CITED_ID.findall(line):
                known = decisions if cited.startswith("D") else invariants
                if cited not in known:
                    missing.add(cited)
            for slug, rule in TAG.findall(line):
                if slug not in specs and rule != "new":
                    r.err(plan.path, f"[{slug} {rule}] names no spec docs/specs/{slug}.md")
                elif rule != "new" and rule not in specs[slug]:
                    r.err(plan.path, f"[{slug} {rule}]: docs/specs/{slug}.md has no rule {rule}")
            for slug, rule in SPEC_CITE.findall(line):
                if slug in specs and rule not in specs[slug] and f"[{slug} {rule}]" not in line:
                    r.err(plan.path, f"cites {slug} {rule}, which docs/specs/{slug}.md does not have")
            for other in OTHER_PLAN_C.findall(line):
                if other != pid:
                    r.warn(plan.path, f"cites {other}'s requirements; cite the spec rule instead (write the spec if there is none)")
        for cited in sorted(missing):
            home = "docs/DECISIONS.md" if cited.startswith("D") else "docs/ARCHITECTURE.md invariants"
            r.err(plan.path, f"cites {cited}, which is not in {home}")
        for item in (header_value(plan.lines, "Read") or "").split(","):
            item = item.strip()
            if re.fullmatch(SLUG, item) and item not in specs:
                r.err(plan.path, f"Read: '{item}' names no spec docs/specs/{item}.md")


def lint(root: Path) -> Report:
    r = Report(root)
    check_agents(root, r)
    invariants = check_architecture(root, r)
    specs = check_specs(root, r)
    spec_files = sorted((root / "docs" / "specs").glob("*.md"))
    check_paths(root, [root / "AGENTS.md", root / "docs" / "ARCHITECTURE.md", *spec_files], r)
    phases, milestones = check_roadmap(root, r)
    plans = check_plans(root, phases, r)
    decisions = check_decisions(root, r)
    cross_check(root, phases, milestones, plans, decisions, r)
    check_citations(root, phases, plans, decisions, invariants, specs, r)
    check_target(root, phases, r)
    check_trackers(root, r)
    check_source_ids(root, r)
    check_legacy(root, r)
    r.summary = summary(phases, plans)
    return r


def summary(phases: dict[str, Phase], plans: dict[str, Plan]) -> list[str]:
    out = []
    for pid, phase in phases.items():
        plan = plans.get(pid)
        line = f"{pid} {phase.status}"
        if plan:
            line += f" {sum(plan.tasks.values())}/{len(plan.tasks)} tasks"
            last = plan.kinds[-1] if plan.log else ""
            if phase.status == "approved" and last in ("Ready", "blocked"):
                line += ", ready for review" if last == "Ready" else ", blocked"
            if phase.status == "built" and manual_pending(plan):
                line += ", manual checks pending"
        out.append(line)
    return out


def main(argv: list[str]) -> int:
    root = Path(argv[1] if len(argv) > 1 else ".").resolve()
    report = lint(root)
    print(f"clean-dev check_docs v{VERSION}")
    for line in report.errors + report.warnings:
        print(line)
    for line in report.summary:
        print(line)
    print(f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
