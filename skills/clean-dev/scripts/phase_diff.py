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
from collections import Counter
from fnmatch import fnmatch
from pathlib import Path

VERSION = "5"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
LARGE_FILE = 400
GROWTH = 50
TASK_LINES = 600
PHASE_LINES = 3000
MIN_TOKENS = 12
FUZZY_TOKENS = 30
FUZZY_MATCH = 0.8
# Top-level definitions only: methods and local closures legitimately share names.
DEFINITION = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:pub(?:\([^)]*\))?\s+)?(?:abstract\s+)?(?:async\s+)?"
    r"(?:function\*?\s+(\w+)|def\s+(\w+)|class\s+(\w+)|fn\s+(\w+)|func\s+(\w+)"
    r"|(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*(?::[^=]+)?=>|\w+\s*=>))"
)
KT_MODS = r"(?:(?:public|private|internal|protected|open|final|sealed|data|value|enum|annotation|expect|actual|suspend|inline|operator|infix|tailrec)\s+)*"
KT_TOP = re.compile(rf"^{KT_MODS}(?:fun\s+(?:<[^>]+>\s+)?(?:\w+\.)?(\w+)\s*\(|(?:class|object)\s+(\w+))")
KT_MEMBER = re.compile(
    r"^\s+(?:(?:private|internal)\s+(?:(?:suspend|inline|operator|infix|tailrec)\s+)*"
    r"|(?:(?:suspend|inline|operator|infix|tailrec)\s+)+(?:private|internal)\s+)"
    r"fun\s+(?:<[^>]+>\s+)?(?:\w+\.)?(\w+)\s*\("
)
# Names that frameworks expect many files to define.
COMMON = {
    "main", "init", "setup", "teardown", "handler", "handle", "render", "constructor", "default",
    "test", "run", "new", "New", "String", "Error", "ServeHTTP", "toString", "get", "set", "load",
    "GET", "POST", "PUT", "PATCH", "DELETE", "loader", "action", "Page", "Layout", "middleware",
    "config", "up", "down", "__init__", "__str__", "__repr__",
}
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|e2e|fixtures?|testdata)/|[._-](test|spec)\.\w+$|(^|/)test_[^/]+\.py$|_test\.go$")
LOCKFILE = (
    r"(^|/)(?:package-lock\.json|pnpm-lock\.yaml|yarn\.lock|bun\.lockb?|Cargo\.lock|"
    r"Gemfile\.lock|poetry\.lock|uv\.lock|Pipfile\.lock|composer\.lock|flake\.lock|"
    r"Podfile\.lock|go\.sum|gradle\.lockfile)$|\.lock$"
)
SKIP_PATH = re.compile(
    rf"(^|/)(node_modules|vendor|dist|build|\.next|target|migrations?|kspCaches|generated)/"
    rf"|\.min\.\w+$|\.d\.ts$|\.gen\.\w+$|_pb2?\.\w+$|\.pb\.go$|_Impl\.kt$"
    rf"|{LOCKFILE}|\.(svg|map|png|jpg|gif|ico|woff2?|json|csv)$"
)
CODE = re.compile(r"\.(py|ts|tsx|js|jsx|mjs|cjs|mts|cts|go|rs|java|kt|swift|c|cc|cpp|cs|rb|php)$")
DEBUG = re.compile(r"console\.log\(|\bdebugger\b|\.only\(|\bdbg!\(|\bbreakpoint\(\)|\bpdb\.set_trace|\bTODO\b|\bFIXME\b")
IDS = re.compile(r"\bP\d{2,3}(?:-T\d{2})?\b|\b(?:D\d{3}|I\d{2})\b|\b[Pp]hase \d|\b[Mm]ilestone \d")
FAMILY = {"tsx": "ts", "js": "ts", "jsx": "ts", "mjs": "ts", "cjs": "ts", "mts": "ts", "cts": "ts"}
CHECKLIST = re.compile(r"^- \[([ xX])\] (P\d{1,3}-T\d{2})\s+(.+?)\s*$")
LOG_HEADING = re.compile(r"^### (?:(P\d{2,3}-T\d{2})\s*[·|—–-]\s*(blocked|cleared|result)|(Baseline|Changed|Decision|Ready for review|Review \d+|Outcome|Manual))\b")
OWNER_FILES = re.compile(r"^docs/(specs/|DECISIONS\.md$|ROADMAP\.md$|TARGET\.md$)")
NOT_BUILDERS = {"cleared", "Changed", "Decision", "Review", "Outcome", "Manual"}
TOKEN = re.compile(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`[^`]*`|\S")
KEYWORDS = {
    "return", "if", "else", "elif", "for", "while", "def", "func", "fn", "function", "const", "let", "var",
    "await", "async", "try", "except", "catch", "finally", "raise", "throw", "new", "in", "of", "not", "and",
    "or", "is", "None", "nil", "null", "undefined", "true", "false", "True", "False", "yield", "with", "as",
    "break", "continue", "switch", "case", "default", "struct", "type", "interface", "lambda", "pass",
    "range", "defer", "go", "match", "impl", "mut", "typeof", "instanceof", "delete", "void",
    "fun", "val", "when", "object", "suspend", "override", "private", "internal", "companion", "init",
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


def read_tree_files(root: Path, rev: str, paths: list[str]) -> dict[str, str]:
    """Read tracked blobs at rev in one git cat-file --batch call, skipping large/missing entries."""
    if not paths:
        return {}
    req = "".join(f"{rev}:{p}\n" for p in paths).encode("utf-8")
    out = subprocess.run(["git", "cat-file", "--batch"], input=req, cwd=root, capture_output=True, check=True).stdout
    files: dict[str, str] = {}
    pos = 0
    for path in paths:
        nl = out.find(b"\n", pos)
        if nl < 0:
            break
        header = out[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        parts = header.split()
        if len(parts) >= 3 and parts[1] == "blob":
            size = int(parts[2])
            blob = out[pos:pos + size]
            pos += size + 1
            if size <= 1_000_000:
                files[path] = blob.decode("utf-8", errors="replace")
        elif len(parts) >= 2 and parts[1] in ("tree", "commit", "tag"):
            size = int(parts[2]) if len(parts) >= 3 else 0
            pos += size + 1
    return files


def definition_name(line: str, path: str = "") -> str | None:
    if path.endswith(".kt"):
        if re.search(r"\b(?:override|abstract)\b", line):
            return None
        match = KT_TOP.match(line) or KT_MEMBER.match(line)
        if not match:
            return None
        return next(name for name in match.groups() if name)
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
    return re.sub(r"[`*\"'“”‘’]", "", title).strip()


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


def kotlin_body(lines: list[str], start_idx: int) -> str | None:
    """Extract a Kotlin function body whether brace-delimited (`{}`) or expression-bodied (`=`)."""
    chunk = "\n".join(lines[start_idx:start_idx + 40])
    open_paren = chunk.find("(")
    if open_paren < 0:
        return None
    pdepth, bdepth, adepth, quote = 0, 0, 0, ""
    after_params = -1
    for j in range(open_paren, len(chunk)):
        ch = chunk[j]
        if quote:
            if ch == quote and chunk[j - 1] != "\\":
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            pdepth += 1
        elif ch == ")":
            pdepth -= 1
            if pdepth == 0:
                after_params = j + 1
                break
    if after_params < 0:
        return None
    kind, kind_at = None, -1
    quote = ""
    for j in range(after_params, len(chunk)):
        ch = chunk[j]
        if quote:
            if ch == quote and chunk[j - 1] != "\\":
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in "([":
            bdepth += 1
        elif ch in ")]":
            bdepth -= 1
        elif ch == "<":
            adepth += 1
        elif ch == ">" and adepth > 0:
            adepth -= 1
        elif bdepth == 0 and adepth == 0:
            if ch == "{":
                kind, kind_at = "{", j
                break
            if ch == "=" and chunk[j:j + 2] != "==":
                kind, kind_at = "=", j
                break
    if kind is None:
        return None
    if kind == "{":
        full = "\n".join(lines[start_idx:start_idx + 400])
        depth, quote, end = 0, "", -1
        for j in range(kind_at, len(full)):
            ch = full[j]
            if quote:
                if ch == quote and full[j - 1] != "\\":
                    quote = ""
            elif ch in "\"'":
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = j
                    break
        return full[kind_at + 1:end] if end > 0 else None
    # Expression body `= ...`: consume the rest of the `=` line plus continuation lines.
    base_indent = len(lines[start_idx]) - len(lines[start_idx].lstrip())
    prefix_lines = chunk[:kind_at].count("\n")
    first_line = lines[start_idx + prefix_lines]
    col = kind_at - (chunk.rfind("\n", 0, kind_at) + 1)
    collected = [first_line[col + 1:]]
    depth, quote = 0, ""

    def scan_balance(text: str) -> None:
        nonlocal depth, quote
        for k, c in enumerate(text):
            if quote:
                if c == quote and (k == 0 or text[k - 1] != "\\"):
                    quote = ""
            elif c in "\"'":
                quote = c
            elif c in "({[":
                depth += 1
            elif c in ")}]":
                depth -= 1

    scan_balance(collected[0])
    for nxt in lines[start_idx + prefix_lines + 1:start_idx + 60]:
        stripped = nxt.strip()
        indent = len(nxt) - len(nxt.lstrip())
        if depth <= 0 and stripped and indent <= base_indent:
            break
        if depth <= 0 and not stripped and any(x.strip() for x in collected):
            break
        collected.append(nxt)
        scan_balance(nxt)
    body = "\n".join(collected).strip()
    return body or None


def functions(path: str, text: str) -> list[tuple[str, tuple[str, ...]]]:
    """Top-level (and private/internal Kotlin) functions in a file as (name, normalized body)."""
    python = path.endswith(".py")
    kotlin = path.endswith(".kt")
    lines = strip_comments(text, python).splitlines()
    out = []
    for i, line in enumerate(lines):
        name = definition_name(line, path)
        if not name or line.lstrip().startswith("class "):
            continue
        if kotlin:
            if not re.search(r"\bfun\b", line):
                continue
            body = kotlin_body(lines, i)
            if body:
                out.append((name, normalize(body)))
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
        if opening < 0 or len(head) > 4 or any(definition_name(h, path) for h in head):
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


def similar_bodies(new: set[tuple[str, str]], tree_texts: dict[str, str]) -> list[str]:
    """New functions whose bodies match an existing function in another file at the phase's end revision."""
    if not new:
        return []
    corpus: list[tuple[str, str, tuple[str, ...]]] = []
    for path, text in tree_texts.items():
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


def nonblank(lines: list[str]) -> list[str]:
    return [line.rstrip() for line in lines if line.strip()]


def boxes(lines: list[str]) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for line in lines:
        item = CHECKLIST.match(line)
        if item:
            out[item.group(2)] = item.group(1) != " "
    return out


def ownership(root: Path, pid: str, plan_path: str | None,
              commits: list[tuple[str, str, str, int]],
              pre_task_code: list[tuple[str, str, str, int]] | None = None,
              first_tid: str = "") -> list[str]:
    """Who wrote what: the Log is append-only, and builders write only their own entries."""
    issues: list[str] = []
    for sha, subject, _, _ in pre_task_code or []:
        issues.append(f"{sha[:8]} {subject[:50]}: implementation committed before the first task ({first_tid})")
    if plan_path:
        added = git(root, "log", "--diff-filter=A", "--format=%H", "--", plan_path).split()
        if added:
            first, _ = split_plan(show(root, added[-1], plan_path))
            approved = next((l.split(":", 1)[1].strip() for l in first if l.startswith("Approved:")), "pending")
            if approved != "pending":
                issues.append(f"the plan was committed already approved ('{approved}'); approval is its own `{pid} Approve` commit")
            elif any(re.match(rf"^{pid}-T\d{{2}}\b", c[1]) for c in commits):
                has_approve = any(re.match(rf"^{pid} Approve\b", c[1]) for c in commits)
                if not has_approve:
                    issues.append(f"missing standalone `{pid} Approve` commit")
    for sha, subject, _, _ in commits:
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
        nb_before, nb_after = nonblank(log_before), nonblank(log_after)
        if before_text is not None and nb_after[:len(nb_before)] != nb_before:
            issues.append(f"{short}: edits earlier Log entries; the Log is append-only")
            delta = Counter(log_kinds(nb_after)) - Counter(log_kinds(nb_before))
            new_kinds = list(delta.elements())
        else:
            new_kinds = log_kinds(nb_after[len(nb_before):])
        unticked = [re.sub(r"^- \[[xX]\]", "- [ ]", line) for line in above_before]
        if is_task and before_text is not None:
            if [re.sub(r"^- \[[xX]\]", "- [ ]", l) for l in above_after] != unticked:
                issues.append(f"{short}: a task commit edits the plan above the Log; builders only tick boxes")
            tid = subject.split(" ", 1)[0]
            before_boxes, after_boxes = boxes(above_before), boxes(above_after)
            for t, after_done in after_boxes.items():
                if t in before_boxes:
                    if before_boxes[t] and not after_done:
                        issues.append(f"{short}: reopens earlier ticked task {t}; a ticked task is never reopened")
                    elif not before_boxes[t] and after_done and t != tid:
                        issues.append(f"{short}: ticks {t} instead of its own task {tid}")
        if is_task:
            for kind in sorted(set(new_kinds) & NOT_BUILDERS):
                issues.append(f"{short}: a task commit writes a '{kind}' entry; the reviewer or planner owns it")
        if "Ready" in new_kinds and ({"Review", "Outcome"} & set(new_kinds)):
            issues.append(f"{short}: Ready for review and the review in one commit; review in a session that didn't build")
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
    first_task_sha = task_commits[0][0]
    first_tid = task_commits[0][1].split(" ", 1)[0]
    pre_task_code: list[tuple[str, str, str, int]] = []
    for c in commits:
        if c[0] == first_task_sha:
            break
        if re.match(rf"^{pid} Plan\b", c[1]) and len(git(root, "rev-list", "--parents", "-n", "1", c[0]).split()) <= 1:
            continue
        changed = git(root, "show", "--name-only", "--format=", c[0]).splitlines()
        if any(p and not is_docs(p) for p in changed):
            pre_task_code.append(c)
    anchor = pre_task_code[0][0] if pre_task_code else first_task_sha
    parents = git(root, "rev-list", "--parents", "-n", "1", anchor).split()
    base = parents[1] if len(parents) > 1 else EMPTY_TREE
    end = commits[-1][0]  # the phase's last commit, so later work stays out of a finished phase
    span = end if base == EMPTY_TREE else f"{base}..{end}"
    in_range = git(root, "log", "--format=%h %s", span).splitlines()
    plan_path, touches, tasks = read_plan(root, pid)

    touched = [p for p in git(root, "diff", "--name-only", base, end).splitlines() if p]
    outside = [p for p in touched if touches and not is_docs(p) and not TEST_PATH.search(p) and not in_touches(p, touches)]

    task_issues = []
    committed: Counter[str] = Counter()
    for _, subject, body, _ in task_commits:
        tid, _, title = subject.partition(" ")
        committed[tid] += 1
        if tasks and tid not in tasks:
            task_issues.append(f"{tid}: not a task in the plan")
        elif tasks and plain(title) != plain(tasks[tid][1]):
            task_issues.append(f"{tid}: subject differs from the plan ('{tasks[tid][1]}')")
        if not re.search(r"^Check:\s*\S", body, re.M):
            task_issues.append(f"{tid}: no Check: trailer")
    for tid, count in committed.items():
        if count > 1:
            task_issues.append(f"{tid}: {count} commits share this task ID; keep one commit per task")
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
        name = definition_name(text, current)
        if name and not TEST_PATH.search(current):
            new_functions.add((current, name))
            if comparable(name, current):
                new_defs.setdefault(name, current)
        if DEBUG.search(text):
            debug.append(f"{current}: {text.strip()[:80]}")
        if IDS.search(text):
            ids.append(f"{current}: {text.strip()[:80]}")

    source_paths = [
        path for path in git(root, "ls-tree", "-r", "--name-only", end).splitlines()
        if is_source(path) and not TEST_PATH.search(path)
    ]
    tree_texts = read_tree_files(root, end, source_paths) if (new_defs or new_functions) else {}

    duplicates: dict[str, list[str]] = {}
    if new_defs:
        for path, text in tree_texts.items():
            for line in text.splitlines():
                name = definition_name(line, path)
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
        "ownership": ownership(root, pid, plan_path, commits, pre_task_code, first_tid),
        "size": size,
        "growth": [text for _, text in sorted(growth, reverse=True)[:8]],
        "duplicates": {name: (new_defs[name], paths) for name, paths in duplicates.items()},
        "similar": similar_bodies(new_functions, tree_texts),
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
