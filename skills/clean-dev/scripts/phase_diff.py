#!/usr/bin/env python3
"""Summarize one phase's changes for the builder's pre-flight and the reviewer.

Usage: python3 phase_diff.py P07 [project_root]
Prints the phase's BASE commit and flags what review usually finds:
- commits in the range that aren't the phase's, and files outside the plan's Touches:;
- task commits without a Check: trailer, or that don't match a plan task;
- who wrote what: task commits that write the reviewer's or planner's Log entries or
  records, edits to the append-only Log, a plan committed already approved, and a
  review that shares a commit with Ready for review or follows it within minutes;
- task commits and phases with large diffs, and files that grew past 400 lines;
- new names already defined elsewhere, and new function bodies that match existing ones;
- debug statements, TODOs, and plan or decision IDs in code; Follow-up: trailers.
Each flag is a decision: fix it, or say in one line why not. It only reads git and files.
"""
from __future__ import annotations

import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

VERSION = "5"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
LARGE_FILE = 400
GROWTH = 50
TASK_LINES = 600
PHASE_LINES = 3000
FAST_REVIEW_SECONDS = 300
MIN_TOKENS = 12
FUZZY_TOKENS = 30
FUZZY_MATCH = 0.8
# Top-level definitions only: methods and local closures legitimately share names.
DEFINITION = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:pub(?:\([^)]*\))?\s+)?(?:abstract\s+)?(?:async\s+)?"
    r"(?:function\*?\s+(\w+)|def\s+(\w+)|class\s+(\w+)|fn\s+(\w+)|func\s+(\w+)"
    r"|(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*(?::[^=]+)?=>|\w+\s*=>))"
)
# Names that frameworks expect many files to define.
COMMON = {
    "main", "init", "setup", "teardown", "handler", "handle", "render", "constructor", "default",
    "test", "run", "new", "New", "String", "Error", "ServeHTTP", "toString", "get", "set", "load",
    "GET", "POST", "PUT", "PATCH", "DELETE", "loader", "action", "Page", "Layout", "middleware",
    "config", "up", "down", "__init__", "__str__", "__repr__",
}
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|e2e|fixtures?|testdata)/|[._-](test|spec)\.\w+$|(^|/)test_[^/]+\.py$|_test\.go$")
SKIP_PATH = re.compile(
    r"(^|/)(node_modules|vendor|dist|build|\.next|target|migrations?)/|\.min\.\w+$|\.d\.ts$|\.gen\.\w+$"
    r"|_pb2?\.\w+$|\.pb\.go$|(^|/)[^/]*lock[^/]*$|\.(lock|svg|map|png|jpg|gif|ico|woff2?|json|csv)$"
)
CODE = re.compile(r"\.(py|ts|tsx|js|jsx|mjs|cjs|mts|cts|go|rs|java|kt|swift|c|cc|cpp|cs|rb|php)$")
DEBUG = re.compile(r"console\.log\(|\bdebugger\b|\.only\(|\bdbg!\(|\bbreakpoint\(\)|\bpdb\.set_trace|\bTODO\b|\bFIXME\b")
IDS = re.compile(r"\bP\d{2,3}(?:-T\d{2})?\b|\b(?:D\d{3}|I\d{2})\b|\b[Pp]hase \d|\b[Mm]ilestone \d")
FAMILY = {"tsx": "ts", "js": "ts", "jsx": "ts", "mjs": "ts", "cjs": "ts", "mts": "ts", "cts": "ts"}
CHECKLIST = re.compile(r"^- \[([ xX])\] (P\d{1,3}-T\d{2})\s+(.+?)\s*$")
LOG_HEADING = re.compile(r"^### (?:(P\d{2,3}-T\d{2})\s*[·|—–-]\s*(blocked|cleared|result)|(Baseline|Changed|Ready for review|Review \d+|Outcome|Manual))\b")
OWNER_FILES = re.compile(r"^docs/(specs/|DECISIONS\.md$|ROADMAP\.md$|TARGET\.md$)")
NOT_BUILDERS = {"cleared", "Changed", "Review", "Outcome", "Manual"}
TOKEN = re.compile(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`[^`]*`|\S")
KEYWORDS = {
    "return", "if", "else", "elif", "for", "while", "def", "func", "fn", "function", "const", "let", "var",
    "await", "async", "try", "except", "catch", "finally", "raise", "throw", "new", "in", "of", "not", "and",
    "or", "is", "None", "nil", "null", "undefined", "true", "false", "True", "False", "yield", "with", "as",
    "break", "continue", "switch", "case", "default", "struct", "type", "interface", "lambda", "pass",
    "range", "defer", "go", "match", "impl", "mut", "typeof", "instanceof", "delete", "void",
}


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", check=True)
    return result.stdout


def show(root: Path, rev: str, path: str) -> str | None:
    """A file's text at a revision, or None when it doesn't exist there."""
    try:
        return git(root, "show", f"{rev}:{path}")
    except subprocess.CalledProcessError:
        return None


def definition_name(line: str) -> str | None:
    match = DEFINITION.match(line)
    if not match:
        return None
    return next(name for name in match.groups() if name)


def family(path: str) -> str:
    """Compare names only within one language family."""
    ext = path.rsplit(".", 1)[-1] if "." in path.rsplit("/", 1)[-1] else ""
    return FAMILY.get(ext, ext)


def comparable(name: str | None, path: str) -> bool:
    """Skip framework names, and Go's exported names, which their package already namespaces."""
    if not name or len(name) < 3 or name in COMMON:
        return False
    return not (path.endswith(".go") and name[0].isupper())


def is_docs(path: str) -> bool:
    return path.startswith("docs/") or path.endswith(".md")


def is_source(path: str) -> bool:
    return bool(CODE.search(path)) and not SKIP_PATH.search(path) and not is_docs(path)


def plain(title: str) -> str:
    return re.sub(r"[`*]", "", title).strip()


def in_touches(path: str, touches: list[str]) -> bool:
    for entry in touches:
        entry = entry.rstrip("/")
        if path == entry or path.startswith(entry + "/") or fnmatch(path, entry):
            return True
    return False


# Function bodies, normalized so that helpers with different names and variables still match.

def strip_comments(text: str, python: bool) -> str:
    if python:
        return re.sub(r"(?m)#.*$", "", text)
    return re.sub(r"(?m)//.*$", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def normalize(body: str) -> tuple[str, ...]:
    """Keep keywords, called names, attributes, and literals; other names become placeholders.

    A copied helper keeps its calls and literals but renames its variables."""
    tokens = TOKEN.findall(body)
    out = []
    for i, tok in enumerate(tokens):
        if tok[0] in "\"'`" or tok[0].isdigit():
            out.append(tok)
        elif tok[0].isalpha() or tok[0] == "_":
            called = i + 1 < len(tokens) and tokens[i + 1] == "("
            attribute = i > 0 and tokens[i - 1] == "."
            out.append(tok if tok in KEYWORDS or called or attribute else "_")
        else:
            out.append(tok)
    return tuple(out)


def functions(path: str, text: str) -> list[tuple[str, tuple[str, ...]]]:
    """Top-level functions in a file as (name, normalized body)."""
    python = path.endswith(".py")
    lines = strip_comments(text, python).splitlines()
    out = []
    for i, line in enumerate(lines):
        name = definition_name(line)
        if not name or line.lstrip().startswith("class "):
            continue
        if python:
            start = next((j for j in range(i, min(i + 10, len(lines))) if lines[j].rstrip().endswith(":")), i)
            body = []
            for nxt in lines[start + 1:]:
                if nxt.strip() and not nxt[:1].isspace():
                    break
                body.append(nxt)
            out.append((name, normalize("\n".join(body))))
            continue
        chunk = "\n".join(lines[i:i + 400])
        opening = body_brace(chunk)
        head = chunk[:max(opening, 0)].splitlines()[1:]
        if opening < 0 or len(head) > 4 or any(definition_name(h) for h in head):
            continue  # a one-line arrow or a declaration: its brace would be the next function's
        depth, quote, end = 0, "", -1
        for j in range(opening, len(chunk)):
            ch = chunk[j]
            if quote:
                if ch == quote and chunk[j - 1] != "\\":
                    quote = ""
            elif ch in "\"'`":
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = j
                    break
        if end > 0:
            out.append((name, normalize(chunk[opening + 1:end])))
    return out


def body_brace(chunk: str) -> int:
    """The body's opening brace: the first one outside parentheses, so destructured parameters don't count."""
    depth, quote = 0, ""
    for j, ch in enumerate(chunk):
        if quote:
            if ch == quote and chunk[j - 1] != "\\":
                quote = ""
        elif ch in "\"'`":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "{" and depth <= 0:
            return j
    return -1


def shingles(tokens: tuple[str, ...]) -> set[tuple[str, ...]]:
    return {tokens[i:i + 4] for i in range(len(tokens) - 3)}


def similar_bodies(root: Path, new: set[tuple[str, str]]) -> list[str]:
    """New functions whose bodies match an existing function in another file."""
    if not new:
        return []
    corpus: list[tuple[str, str, tuple[str, ...]]] = []
    for path in git(root, "ls-files").splitlines():
        if not is_source(path) or TEST_PATH.search(path):
            continue
        file = root / path
        try:
            if file.stat().st_size > 1_000_000:
                continue
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for name, body in functions(path, text):
            if len(body) >= MIN_TOKENS and name not in COMMON:
                corpus.append((path, name, body))
    exact: dict[tuple[str, ...], list[tuple[str, str]]] = {}
    fuzzy: list[tuple[str, str, int, set[tuple[str, ...]]]] = []
    for path, name, body in corpus:
        exact.setdefault(body, []).append((path, name))
        if len(body) >= FUZZY_TOKENS:
            fuzzy.append((path, name, len(body), shingles(body)))
    found, seen = [], set()
    for path, name, body in corpus:
        if (path, name) not in new:
            continue
        matches = [(p, n, "same body") for p, n in exact[body] if p != path and family(p) == family(path)]
        if not matches and len(body) >= FUZZY_TOKENS:
            mine = shingles(body)
            for other_path, other_name, length, theirs in fuzzy:
                if other_path == path or family(other_path) != family(path):
                    continue
                if not 0.7 <= length / len(body) <= 1.4:
                    continue
                if mine and len(mine & theirs) / len(mine | theirs) >= FUZZY_MATCH:
                    matches.append((other_path, other_name, "similar body"))
        for other_path, other_name, how in matches[:2]:
            pair = frozenset({(path, name), (other_path, other_name)})
            if pair not in seen:
                seen.add(pair)
                found.append(f"{name}  {path}  ~ {other_name}  {other_path} ({how})")
    return found[:15]


# The plan, the commits, and who wrote what

def read_plan(root: Path, pid: str) -> tuple[str | None, list[str], dict[str, tuple[bool, str]]]:
    """The plan's path, its Touches: entries, and checklist tasks (id -> (checked, title))."""
    plans = sorted((root / "docs" / "plans").glob(f"{pid}-*.md"))
    if not plans:
        return None, [], {}
    touches: list[str] = []
    tasks: dict[str, tuple[bool, str]] = {}
    for line in plans[0].read_text(encoding="utf-8").splitlines():
        if line.startswith("Touches:"):
            touches = re.findall(r"`([^`]+)`", line)
        item = CHECKLIST.match(line)
        if item:
            tasks[item.group(2)] = (item.group(1) != " ", item.group(3))
    return str(plans[0].relative_to(root)), touches, tasks


def phase_commits(root: Path, pid: str) -> list[tuple[str, str, str, int]]:
    log = git(root, "log", "--reverse", "--format=%H%x1f%ct%x1f%s%x1f%B%x1e", "-E", f"--grep=^{pid}([ -]|$)")
    commits = []
    for record in log.split("\x1e"):
        record = record.strip("\n")
        if record:
            sha, when, subject, body = record.split("\x1f", 3)
            if re.match(rf"^{pid}([ -]|$)", subject):
                commits.append((sha, subject, body, int(when)))
    return commits


def split_plan(text: str | None) -> tuple[list[str], list[str]]:
    lines = (text or "").splitlines()
    at = next((i for i, line in enumerate(lines) if line.strip() == "## Log"), len(lines))
    return lines[:at], lines[at + 1:]


def log_kinds(lines: list[str]) -> list[str]:
    kinds = []
    for line in lines:
        match = LOG_HEADING.match(line)
        if match:
            kinds.append(match.group(2) or match.group(3).split()[0])
    return kinds


def ownership(root: Path, pid: str, plan_path: str | None,
              commits: list[tuple[str, str, str, int]]) -> list[str]:
    """Who wrote what: the Log is append-only, and builders write only their own entries."""
    issues: list[str] = []
    if plan_path:
        added = git(root, "log", "--diff-filter=A", "--format=%H", "--", plan_path).split()
        if added:
            first, _ = split_plan(show(root, added[-1], plan_path))
            approved = next((l.split(":", 1)[1].strip() for l in first if l.startswith("Approved:")), "pending")
            if approved != "pending":
                issues.append(f"the plan was committed already approved ('{approved}'); approval is its own `{pid} Approve` commit")
    last_ready = None
    for sha, subject, _, when in commits:
        is_task = bool(re.match(rf"^{pid}-T\d{{2}}\b", subject))
        short = f"{sha[:8]} {subject[:50]}"
        if is_task:
            records = [p for p in git(root, "show", "--name-only", "--format=", sha).splitlines() if OWNER_FILES.match(p)]
            if records:
                issues.append(f"{short}: a task commit edits {', '.join(records)}; those change at Close")
        if not plan_path:
            continue
        before_text = show(root, f"{sha}^", plan_path)
        after_text = show(root, sha, plan_path)
        if after_text is None or before_text == after_text:
            continue
        above_before, log_before = split_plan(before_text)
        above_after, log_after = split_plan(after_text)
        if before_text is not None and log_after[:len(log_before)] != log_before:
            issues.append(f"{short}: edits earlier Log entries; the Log is append-only")
            new_kinds = [k for k in log_kinds(log_after) if k not in log_kinds(log_before)]
        else:
            new_kinds = log_kinds(log_after[len(log_before):])
        unticked = [re.sub(r"^- \[[xX]\]", "- [ ]", line) for line in above_before]
        if is_task and before_text is not None and [re.sub(r"^- \[[xX]\]", "- [ ]", l) for l in above_after] != unticked:
            issues.append(f"{short}: a task commit edits the plan above the Log; builders only tick boxes")
        if is_task:
            for kind in sorted(set(new_kinds) & NOT_BUILDERS):
                issues.append(f"{short}: a task commit writes a '{kind}' entry; the reviewer or planner owns it")
        if "Ready" in new_kinds and ({"Review", "Outcome"} & set(new_kinds)):
            issues.append(f"{short}: Ready for review and the review in one commit; review in a session that didn't build")
        if "Review" in new_kinds and last_ready is not None and when - last_ready < FAST_REVIEW_SECONDS:
            issues.append(f"{short}: the review came {max(0, when - last_ready) // 60} min after Ready for review; "
                          "a fresh review reruns the checks and reads the whole diff")
        if "Ready" in new_kinds:
            last_ready = when
    return issues


def changed_lines(numstat: str) -> int:
    total = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[0].isdigit() and is_source(parts[2]) and not TEST_PATH.search(parts[2]):
            total += int(parts[0]) + int(parts[1])
    return total


def line_count(text: str | None) -> int:
    return len(text.splitlines()) if text else 0


def collect(root: Path, pid: str) -> dict:
    commits = phase_commits(root, pid)
    task_commits = [c for c in commits if re.match(rf"^{pid}-T\d{{2}}\b", c[1])]
    if not task_commits:
        return {"error": f"no commits whose subject starts with '{pid}-T'"}
    parents = git(root, "rev-list", "--parents", "-n", "1", task_commits[0][0]).split()
    base = parents[1] if len(parents) > 1 else EMPTY_TREE
    end = commits[-1][0]  # the phase's last commit, so later work stays out of a finished phase
    span = end if base == EMPTY_TREE else f"{base}..{end}"
    in_range = git(root, "log", "--format=%h %s", span).splitlines()
    plan_path, touches, tasks = read_plan(root, pid)

    touched = [p for p in git(root, "diff", "--name-only", base, end).splitlines() if p]
    outside = [p for p in touched if touches and not is_docs(p) and not in_touches(p, touches)]

    task_issues = []
    committed = set()
    for _, subject, body, _ in task_commits:
        tid, _, title = subject.partition(" ")
        committed.add(tid)
        if tasks and tid not in tasks:
            task_issues.append(f"{tid}: not a task in the plan")
        elif tasks and plain(title) != plain(tasks[tid][1]):
            task_issues.append(f"{tid}: subject differs from the plan ('{tasks[tid][1]}')")
        if not re.search(r"^Check:\s*\S", body, re.M):
            task_issues.append(f"{tid}: no Check: trailer")
    for tid, (checked, _) in tasks.items():
        if checked and tid not in committed:
            task_issues.append(f"{tid}: checked in the plan but has no commit")

    new_defs: dict[str, str] = {}
    new_functions: set[tuple[str, str]] = set()
    debug, ids = [], []
    current = None
    for line in git(root, "diff", "-U0", base, end).splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
            continue
        if not line.startswith("+") or not current or SKIP_PATH.search(current) or is_docs(current):
            continue
        text = line[1:]
        name = definition_name(text)
        if name and not TEST_PATH.search(current):
            new_functions.add((current, name))
            if comparable(name, current):
                new_defs.setdefault(name, current)
        if DEBUG.search(text):
            debug.append(f"{current}: {text.strip()[:80]}")
        if IDS.search(text):
            ids.append(f"{current}: {text.strip()[:80]}")

    duplicates: dict[str, list[str]] = {}
    if new_defs:
        for path in git(root, "ls-files").splitlines():
            if SKIP_PATH.search(path) or TEST_PATH.search(path) or is_docs(path):
                continue
            file = root / path
            try:
                if file.stat().st_size > 1_000_000:
                    continue
                lines = file.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for line in lines:
                name = definition_name(line)
                if name in new_defs and path != new_defs[name] and family(path) == family(new_defs[name]):
                    duplicates.setdefault(name, [])
                    if path not in duplicates[name]:
                        duplicates[name].append(path)

    size = []
    for sha, subject, _, _ in task_commits:
        lines = changed_lines(git(root, "show", "--numstat", "--format=", sha))
        if lines > TASK_LINES:
            size.append(f"{subject.split(' ', 1)[0]} changes {lines} non-test lines; aim for ~400 per task")
    total = changed_lines(git(root, "diff", "--numstat", base, end))
    if total > PHASE_LINES:
        size.insert(0, f"the phase changes {total} non-test lines; past {PHASE_LINES}, split the next one")

    growth = []
    for path in touched:
        if not is_source(path) or TEST_PATH.search(path):
            continue
        after = line_count(show(root, end, path))
        before = 0 if base == EMPTY_TREE else line_count(show(root, base, path))
        if after >= LARGE_FILE and (before < LARGE_FILE or after - before >= GROWTH):
            growth.append((after - before, f"{path} {before} → {after}"))

    followups = [line.split(":", 1)[1].strip() for _, _, body, _ in commits
                 for line in body.splitlines() if line.startswith("Follow-up:")]
    return {
        "base": base,
        "end": end,
        "task_commits": len(task_commits),
        "stat": git(root, "diff", "--shortstat", base, end).strip(),
        "other_commits": [c for c in in_range if not re.match(rf"^\w+ {pid}([ -]|$)", c)],
        "outside_touches": outside,
        "task_issues": task_issues,
        "ownership": ownership(root, pid, plan_path, commits),
        "size": size,
        "growth": [text for _, text in sorted(growth, reverse=True)[:8]],
        "duplicates": {name: (new_defs[name], paths) for name, paths in duplicates.items()},
        "similar": similar_bodies(root, new_functions),
        "debug": debug,
        "ids": ids,
        "followups": followups,
    }


def main(argv: list[str]) -> int:
    if len(argv) < 2 or not re.fullmatch(r"P\d{1,3}", argv[1]):
        print("usage: phase_diff.py P07 [project_root]")
        return 2
    pid, root = argv[1], Path(argv[2] if len(argv) > 2 else ".").resolve()
    try:
        data = collect(root, pid)
    except subprocess.CalledProcessError as error:
        print(f"git failed: {error.stderr.strip()}")
        return 2
    if "error" in data:
        print(f"{pid}: {data['error']}")
        return 2
    print(f"clean-dev phase_diff v{VERSION}")
    print(f"{pid}: {data['task_commits']} task commit(s). BASE={data['base'][:12]}")
    print(f"Diff: git diff {data['base'][:12]} {data['end'][:12]}   ({data['stat']})")
    sections = [
        ("Who wrote what (fix it, or say why in one line)", data["ownership"]),
        ("Commits in the range that aren't this phase's", data["other_commits"]),
        ("Files outside the plan's Touches", data["outside_touches"]),
        ("Task commits", data["task_issues"]),
        ("Size", data["size"]),
        (f"Files that grew past {LARGE_FILE} lines (split before adding a responsibility)", data["growth"]),
        ("New names already defined elsewhere (reuse the owner, or say why not)",
         [f"{name}  {new}  also: {', '.join(paths)}" for name, (new, paths) in data["duplicates"].items()]),
        ("New bodies that match existing code (reuse the owner, or say why not)", data["similar"]),
        ("Debug statements and TODOs", data["debug"]),
        ("Plan or decision IDs in code", data["ids"]),
        ("Follow-ups", data["followups"]),
    ]
    flagged = False
    for title, items in sections:
        if items:
            flagged = True
            print(f"\n{title}:")
            for item in items:
                print(f"  {item}")
    if not flagged:
        print("\nNothing to flag.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
