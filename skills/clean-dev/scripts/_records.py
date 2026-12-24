"""Parse and check the living records: AGENTS.md files, ARCHITECTURE, specs, ROADMAP, DECISIONS, and TARGET.

The formats are defined in references/templates.md."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from _common import GENERATED, prose, sections, words
from _plans import PATH_LINE, SLUG
from _report import Report

STATUSES = {"planned", "approved", "built", "done", "dropped"}  # built only appears in older phases
OPEN = {"planned", "approved"}
CLOSED = {"built", "done"}

AGENTS_WORDS = 500
AREA_WORDS = 300
ARCH_WORDS = 1500
SPEC_WORDS = 1200
TARGET_WORDS = 3000
DECISION_WORDS = 120
POINTER_WORDS = 40
RULE_WORDS = 60
OWNER_WORDS = 35
LINE_LENGTH = 250
DECISION_LINES = 8
OWNER_BULLETS = 15
OWNER_PATHS = 2
SECTION_BULLETS = 10
SPEC_DIAGRAMS = 2

SPEC_NAME = re.compile(rf"^{SLUG}\.md$")
ROW = re.compile(r"^\|\s*(P[^|]*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")
MILESTONE = re.compile(r"^###\s+Milestone\s+(\d+)\b")
EXIT_RESULT = re.compile(r"^Exit result:\s*(pending|passed|waived)\b", re.I)
TO_CHECK = re.compile(r"^- \[([ xX])\] (P\d{2,3}): \S.*(?:→|->)\s*\S")
PHASE_ID = re.compile(r"\bP\d{2,3}\b")
RULE = re.compile(r"^- (R\d+)\b")
INVARIANT = re.compile(r"^- (I\d{2,3})\b")
DECISION = re.compile(r"^## (D\d{3})\b(.*)$")
DECISION_STATUS = re.compile(r"\b(proposed|accepted|superseded)\b", re.I)
STATUS_LINE = re.compile(r"^[-*]?\s*\**status\**:", re.I)
IN_PROGRESS = re.compile(r"\bin[ _]progress\b", re.I)
TEST_COUNT = re.compile(r"\b\d+ (?:tests?|passed|passing)\b")
HOME_PATH = re.compile(r"(?:/home|/Users)/[A-Za-z0-9._-]+/")
BACKTICK = re.compile(r"`([^`\s]+)`")
NOT_A_PATH = set("<>*?{}$|:=,;()[]'\"")
TRACKER = re.compile(r"(gap|todo|known[-_ ]?issue|backlog)", re.I)


@dataclass
class Spec:
    rules: set[str]
    size: int


@dataclass
class Phase:
    status: str
    milestone: int | None


@dataclass
class Milestone:
    number: int
    result: str = "pending"  # or passed, or waived


@dataclass
class Roadmap:
    path: Path
    phases: dict[str, Phase] = field(default_factory=dict)
    milestones: list[Milestone] = field(default_factory=list)
    to_check: set[str] = field(default_factory=set)  # phases with a manual check left


def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.is_file() else []


def bullets(lines: list[str]) -> list[str]:
    return [line for line in lines if line.startswith("- ")]


def check_text(path: Path, lines: list[str], r: Report, strict: bool = False) -> None:
    """Status, test counts, and line numbers go stale in a lasting record."""
    for line in lines:
        text = line.strip()
        if STATUS_LINE.match(text) or (strict and IN_PROGRESS.search(text)):
            r.warn(path, f"status: {text}", f"status belongs in docs/ROADMAP.md: '{text[:60]}'")
        elif TEST_COUNT.search(text):
            r.warn(path, f"test count: {text}", f"test counts belong in commits: '{text[:60]}'")
        if PATH_LINE.search(line):
            r.warn(path, f"line number: {text}", f"line-number reference goes stale: '{text[:60]}'")


# AGENTS.md: one at the root, and one inside any folder that has rules of its own

def check_agents(root: Path, r: Report) -> list[Path]:
    """Check every AGENTS.md, and return their paths."""
    path = root / "AGENTS.md"
    if path.is_file():
        check_guide(path, AGENTS_WORDS, "move an area's detail to an AGENTS.md in its folder, and commands to --help or docs/ops/", r)
        found = sections(read_lines(path))
        if "clean-dev" not in "\n".join(found.get("Workflow", [])):
            r.err(path, "needs the '## Workflow' block naming clean-dev (templates.md), so every session follows it")
        check_owners(path, bullets(found.get("Where things live", [])), r)
        for name in ("Patterns", "Gotchas"):
            count = len(bullets(found.get(name, [])))
            if count > SECTION_BULLETS:
                r.warn(path, f"{name} count", f"'{name}' has {count} bullets; prune stale or enforced entries to {SECTION_BULLETS} or fewer", count)
    else:
        r.err(path, "missing")
    for name in ("CLAUDE.md", "GEMINI.md"):
        if (root / name).is_file() and not points_at_agents(root / name):
            r.warn(root / name, "pointer", "should point at AGENTS.md (for example '@AGENTS.md'), so every agent reads the same rules")
    areas = area_guides(root)
    for area in areas:
        check_guide(area, AREA_WORDS, "keep what someone editing this folder would get wrong", r)
        if (root / "CLAUDE.md").is_file() and not points_at_agents(area.parent / "CLAUDE.md"):
            r.warn(area, "pointer", "add a CLAUDE.md beside it containing '@AGENTS.md'; with a root CLAUDE.md, Claude Code doesn't load this file")
    return [path, *areas]


def area_guides(root: Path) -> list[Path]:
    found = []
    for folder, subfolders, files in os.walk(root):
        here = Path(folder)
        subfolders[:] = sorted(name for name in subfolders if not name.startswith(".")
                               and not GENERATED.search(f"{(here / name).relative_to(root)}/"))
        if here != root and "AGENTS.md" in files:
            found.append(here / "AGENTS.md")
    return found


def points_at_agents(path: Path) -> bool:
    return path.is_file() and "AGENTS.md" in path.read_text(encoding="utf-8")


def check_guide(path: Path, limit: int, advice: str, r: Report) -> None:
    lines = read_lines(path)
    r.budget(path, words(lines), limit, advice)
    check_text(path, lines, r, strict=True)
    if any(HOME_PATH.search(line) for line in lines):
        r.warn(path, "home path", "hardcoded home path; use '~/' so every machine and agent can run it")
    long = [line for line in lines if len(line) > LINE_LENGTH]
    if long:
        r.warn(path, "long lines", f"{len(long)} line(s) over {LINE_LENGTH} characters; split them or point at --help: "
               f"'{long[0].strip()[:50]}'", len(long))


def check_owners(path: Path, owners: list[str], r: Report) -> None:
    if len(owners) > OWNER_BULLETS:
        r.warn(path, "owner count", f"'Where things live' has {len(owners)} bullets; list the {OWNER_BULLETS} or fewer that the folder "
               "tree doesn't show, and put modules in the ARCHITECTURE table", len(owners))
    wordy = [line for line in owners if words(line) > OWNER_WORDS]
    if wordy:
        r.warn(path, "wordy owners", f"{len(wordy)} owner line(s) exceed {OWNER_WORDS} words; keep each concern to one line: "
               f"'{wordy[0][:50]}'", len(wordy))
    crowded = [line for line in owners if len([t for t in BACKTICK.findall(line) if "/" in t or "." in t]) > OWNER_PATHS]
    if crowded:
        r.warn(path, "crowded owners", f"{len(crowded)} owner line(s) name more than {OWNER_PATHS} paths; one concern has one owner: "
               f"'{crowded[0][:50]}'", len(crowded))


# ARCHITECTURE and the specs

def check_architecture(root: Path, r: Report) -> set[str]:
    """Return the invariants it defines."""
    path = root / "docs" / "ARCHITECTURE.md"
    lines = read_lines(path)
    r.budget(path, words(lines), ARCH_WORDS, "area behavior goes in specs")
    check_text(path, lines, r)
    imports = [line for line in lines if line.startswith("Imports flow:")]
    if imports and not re.search(r"enforced by", imports[0], re.I):
        r.warn(path, "imports", "the 'Imports flow:' line names no check; add 'Enforced by <test or lint rule>'")
    invariants: set[str] = set()
    for iid in (match.group(1) for match in map(INVARIANT.match, lines) if match):
        if iid in invariants:
            r.err(path, f"duplicate invariant {iid}")
        invariants.add(iid)
    return invariants


def check_specs(root: Path, r: Report) -> dict[str, Spec]:
    specs: dict[str, Spec] = {}
    for path in sorted((root / "docs" / "specs").glob("*.md")):
        if not SPEC_NAME.match(path.name):
            r.err(path, "filename must be a kebab-case area name, e.g. checkout.md")
            continue
        lines = read_lines(path)
        if not lines or not lines[0].startswith("# "):
            r.err(path, "first line must be '# <Area>'")
        r.budget(path, words(lines), SPEC_WORDS, "cut what contracts and tests already show, or split a sub-area out")
        check_text(path, lines, r)
        diagrams = sum(line.strip().startswith("```mermaid") for line in lines)
        if diagrams > SPEC_DIAGRAMS:
            r.warn(path, "diagrams", f"{diagrams} diagrams; keep one per flow and replace it at Close instead of adding another", diagrams)
        specs[path.stem] = Spec(check_rules(path, sections(lines), r), words(lines))
    return specs


def check_rules(path: Path, found: dict[str, list[str]], r: Report) -> set[str]:
    rules: set[str] = set()
    if "Rules" not in found:
        r.err(path, "missing section '## Rules'")
        return rules
    for line in bullets(found["Rules"]):
        match = RULE.match(line)
        if not match:
            r.warn(path, f"unnumbered rule: {line}", f"number each rule R<n>: '{line[:60]}'")
            continue
        rule = match.group(1)
        if rule in rules:
            r.err(path, f"duplicate rule {rule}")
        rules.add(rule)
        if words(line) > RULE_WORDS:
            r.warn(path, f"{rule} words", f"{rule} is {words(line)} words; split it into smaller rules of {RULE_WORDS} or fewer", words(line))
    if not rules:
        r.warn(path, "no rules", "has no rules yet; create a spec when its first phase closes, not as an empty placeholder")
    return rules


def check_paths(root: Path, records: list[Path], r: Report) -> None:
    """Backticked code paths must exist. Tokens whose first segment isn't in the repo are skipped."""
    for record in records:
        fenced = False
        for line in read_lines(record):
            if line.lstrip().startswith("```"):
                fenced = not fenced
            if fenced:
                continue
            for token in filter(is_repo_path, BACKTICK.findall(line)):
                bases = [base for base in (root, record.parent) if (base / Path(token).parts[0]).exists()]
                if bases and not any((base / token).exists() for base in bases):
                    r.err(record, f"`{token}` does not exist; update or remove it")


def is_repo_path(token: str) -> bool:
    return ("/" in token and not any(char in NOT_A_PATH for char in token)
            and not token.startswith(("/", "~", "@", "-", "..", "http", "docs/")) and not GENERATED.search(token + "/"))


# ROADMAP

def check_roadmap(root: Path, r: Report) -> Roadmap:
    roadmap = Roadmap(root / "docs" / "ROADMAP.md")
    if not roadmap.path.is_file():
        r.err(roadmap.path, "missing")
        return roadmap
    lines = read_lines(roadmap.path)
    unplanned: list[str] = []
    milestone: Milestone | None = None
    for line in lines:
        heading, result, row = MILESTONE.match(line), EXIT_RESULT.match(line.strip()), ROW.match(line)
        if heading:
            milestone = Milestone(int(heading.group(1)))
            roadmap.milestones.append(milestone)
        elif line.startswith("## "):
            milestone = None
        elif result and milestone:
            milestone.result = result.group(1).lower()
        elif row and row.group(1) != "ID":
            check_row(roadmap, row, milestone, unplanned, r)
    if unplanned:
        r.warn(roadmap.path, "unplanned", f"{', '.join(unplanned)} {'is' if len(unplanned) == 1 else 'are'} numbered but "
               f"{'has' if len(unplanned) == 1 else 'have'} no plan; keep outlines unnumbered under '## Next' and number a phase when "
               "its plan is written", len(unplanned))
    check_to_check(roadmap, sections(lines).get("To check", []), r)
    check_milestones(roadmap, r)
    return roadmap


def check_row(roadmap: Roadmap, row: re.Match[str], milestone: Milestone | None, unplanned: list[str], r: Report) -> None:
    pid, _, status, plan_cell = row.groups()
    if not re.fullmatch(r"P\d{2,3}", pid):
        r.err(roadmap.path, f"bad phase ID '{pid}' (use P01, P02…, never letters)")
        return
    if pid in roadmap.phases:
        r.err(roadmap.path, f"duplicate phase {pid}")
    if status not in STATUSES:
        r.err(roadmap.path, f"{pid} has status '{status}'; use one of planned, approved, done, dropped")
    link = re.search(r"\]\(([^)]+)\)", plan_cell)
    if link:
        target = link.group(1)
        if not (roadmap.path.parent / target).is_file():
            r.err(roadmap.path, f"{pid} links to missing file {target}")
        elif target.startswith("plans/") and not Path(target).name.startswith(pid + "-"):
            r.err(roadmap.path, f"{pid} links to another phase's plan {target}")
    elif status == "planned":
        unplanned.append(pid)
    elif status != "dropped":
        r.err(roadmap.path, f"{pid} is {status} but has no plan link")
    roadmap.phases[pid] = Phase(status, milestone.number if milestone else None)


def check_to_check(roadmap: Roadmap, lines: list[str], r: Report) -> None:
    """Manual checks nobody has run yet. A line goes away when its result is recorded."""
    for line in bullets(lines):
        match = TO_CHECK.match(line)
        if not match:
            r.warn(roadmap.path, f"to check: {line}", f"write it as '- [ ] P07: <action> → <expected>': '{line[:60]}'")
            continue
        ticked, pid = match.group(1) != " ", match.group(2)
        if pid not in roadmap.phases:
            r.err(roadmap.path, f"'To check' names {pid}, which has no row")
        elif ticked:
            r.warn(roadmap.path, f"checked: {line}", f"record the result in a chore commit and delete the line: '{line[:60]}'")
        else:
            roadmap.to_check.add(pid)


def check_milestones(roadmap: Roadmap, r: Report) -> None:
    for milestone in roadmap.milestones:
        left = sorted(pid for pid in roadmap.to_check if roadmap.phases[pid].milestone == milestone.number)
        if milestone.result == "passed" and left:
            r.err(roadmap.path, f"Milestone {milestone.number} passed, but {', '.join(left)} still has lines under '## To check'")
    pending = next((i for i, m in enumerate(roadmap.milestones) if m.result == "pending"), len(roadmap.milestones))
    for later in roadmap.milestones[pending + 1:]:
        started = sorted(pid for pid, phase in roadmap.phases.items()
                         if phase.milestone == later.number and phase.status in CLOSED | {"approved"})
        if started:
            r.warn(roadmap.path, f"milestone {later.number} early", f"Milestone {later.number} has {', '.join(started)} under way while Milestone "
                   f"{roadmap.milestones[pending].number}'s exit is pending; record 'Exit result: passed|waived <date>' first", len(started))


# DECISIONS, TARGET, and stray trackers

def check_decisions(root: Path, r: Report) -> dict[str, str]:
    """Map each decision ID to the rest of its heading."""
    path = root / "docs" / "DECISIONS.md"
    decisions: dict[str, str] = {}
    entries: list[tuple[str, str, list[str]]] = []
    for line in read_lines(path):
        match = DECISION.match(line)
        if match:
            entries.append((match.group(1), match.group(2), []))
        elif line.startswith("## "):
            entries.append(("", "", []))
        elif entries and line.strip():
            entries[-1][2].append(line)
    for did, heading, body in entries:
        if not did:
            continue
        if did in decisions:
            r.err(path, f"duplicate decision {did}")
        decisions[did] = heading
        status = DECISION_STATUS.search(heading)
        if status:
            check_decision(path, did, status.group(1).lower(), body, r)
        elif not any(DECISION_STATUS.search(line) for line in body if "status" in line.lower()):
            r.err(path, f"{did} heading needs a status: proposed, accepted, or superseded by DNNN")
    return decisions


def check_decision(path: Path, did: str, status: str, body: list[str], r: Report) -> None:
    size = words(body)
    if status == "superseded":
        if size > POINTER_WORDS:
            r.warn(path, f"{did} body", f"{did} is superseded; keep its heading and delete the body (git has it)", size)
        return
    if len(body) > DECISION_LINES:
        r.warn(path, f"{did} lines", f"{did} is {len(body)} lines; keep entries to {DECISION_LINES}", len(body))
    if status == "proposed" and size > DECISION_WORDS:
        r.warn(path, f"{did} words", f"{did} is {size} words; keep a decision to {DECISION_WORDS}", size)
    if not any(line.startswith("Rejected:") for line in body):
        r.warn(path, f"{did} rejected", f"{did} needs a 'Rejected:' line (a choice with no viable alternative isn't a decision)")
    revisit = next((line for line in body if line.startswith("Revisit when:")), "")
    if PHASE_ID.search(revisit) and not re.search(r"\d", PHASE_ID.sub("", revisit)):
        r.warn(path, f"{did} revisit", f"{did} 'Revisit when:' names a phase; give the measured threshold that would change it")


def check_target(root: Path, phases: dict[str, Phase], r: Report) -> None:
    """TARGET.md holds only what is not built yet: Close deletes what its phase built."""
    path = root / "docs" / "TARGET.md"
    lines = read_lines(path)
    if words(lines) > TARGET_WORDS:
        r.warn(path, "target words", f"{words(lines)} words; keep the target to {TARGET_WORDS}, with reasons in DECISIONS", words(lines))
    built = {pid for pid, phase in phases.items() if phase.status in CLOSED}
    for line in prose(lines):
        title = line[3:].strip()[:50]
        named = set(PHASE_ID.findall(line))
        if line.startswith("## ") and named and named <= built:
            r.err(path, f"section '{title}' was built by {', '.join(sorted(named))}; "
                        "move what is true to ARCHITECTURE or a spec, and delete it here")
        elif line.startswith("## ") and named & built:
            r.warn(path, f"partly built: {title}", f"section '{title}': trim what {', '.join(sorted(named & built))} built")
        elif line.startswith("|"):
            done = sorted({cell.strip() for cell in line.strip("|").split("|")} & built)
            if done:
                r.warn(path, f"built row: {line}", f"a row for {', '.join(done)}, which is built; delete it: '{line.strip()[:50]}'")


def check_strays(root: Path, r: Report) -> None:
    """Other lists of open work, and plans where older layouts kept them."""
    docs = root / "docs"
    skipped = {"archive", "plans", "specs", "logs", "reports"}
    files = [path for path in sorted(docs.rglob("*.md")) if not skipped & set(path.relative_to(docs).parts)]
    for path in [*files, root / "TODO.md"]:
        if path.is_file() and path.name != "ROADMAP.md" and TRACKER.search(path.stem):
            r.warn(path, "tracker", "a separate list of open work drifts; fold it into the docs/ROADMAP.md Backlog")
    for path in [docs / "phases", docs / "plan", docs / "PLAN.md", *sorted(root.glob("phase*.md"))]:
        if path.exists():
            r.warn(path, "legacy plan", "legacy plan location; archive it under docs/archive/ (foundations.md)")
