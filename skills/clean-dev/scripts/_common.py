"""Shared by check_docs.py and phase_diff.py. Internal to this skill."""
from __future__ import annotations

import re
import subprocess
from collections.abc import Iterator
from pathlib import Path

VERSION = "6"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

CHECKLIST = re.compile(r"^- \[([ xX])\] (P\d{2,3}-T\d{2})\s+(.+?)\s*$")
_SEP = r"\s*[·|—–-]\s*"
_DATE = r"\d{4}-\d{2}-\d{2}"
LOG_PHASE = re.compile(rf"^### (Baseline|Changed|Decision|Ready|Review|Outcome)(?: for review| \d+)?{_SEP}{_DATE}\s*$")
LOG_TASK = re.compile(rf"^### (P\d{{2,3}}-T\d{{2}}){_SEP}(blocked|cleared|result){_SEP}{_DATE}\s*$")

# IDs that belong in records and commits, never in code. A bare P95 is a percentile, so it doesn't count.
RECORD_ID = re.compile(r"\bP\d{2,3}-T\d{2}\b|\bD\d{3}\b|\bI\d{2}\b|\b[Pp]hase \d+\b|\b[Mm]ilestone \d+\b")

LOCKFILE = (
    r"(^|/)(?:package-lock\.json|pnpm-lock\.yaml|yarn\.lock|bun\.lockb?|go\.sum|gradle\.lockfile)$|\.lock$"
)
GENERATED = re.compile(
    rf"(^|/)(node_modules|vendor|dist|build|\.next|target|kspCaches|generated)/"
    rf"|\.min\.\w+$|\.d\.ts$|\.gen\.\w+$|_pb2?\.\w+$|\.pb\.go$|_Impl\.kt$|{LOCKFILE}"
)
TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|androidTest|spec|e2e|fixtures?|testdata)/|[._-](test|spec)\.\w+$"
    r"|(^|/)test_[^/]+\.py$|_test\.go$|(?:Test|Tests|Spec)\.(?:kt|java|swift|cs)$"
)


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", check=True)
    return result.stdout


def read_blobs(root: Path, rev: str, paths: list[str]) -> dict[str, str]:
    """Each path's text at a revision, in one git call. Missing and very large files are left out."""
    if not paths:
        return {}
    request = "".join(f"{rev}:./{path}\n" for path in paths).encode("utf-8")
    out = subprocess.run(["git", "cat-file", "--batch"], input=request, cwd=root,
                         capture_output=True, check=True).stdout
    texts: dict[str, str] = {}
    at = 0
    for path in paths:
        end = out.index(b"\n", at)
        header = out[at:end].split()
        at = end + 1
        if header[-1] == b"missing":
            continue
        size = int(header[-1])
        if header[-2] == b"blob" and size <= 1_000_000:
            texts[path] = out[at:at + size].decode("utf-8", errors="replace")
        at += size + 1
    return texts


def added_lines(root: Path, base: str, end: str | None = None) -> Iterator[tuple[str, str]]:
    """(path, text) for each line added between two revisions, or up to the working tree without `end`."""
    path = None
    for line in git(root, "diff", "-U0", "--no-color", "--no-ext-diff", "--relative", base, *([end] if end else [])).splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("+") and path:
            yield path, line[1:]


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


def words(text: list[str] | str) -> int:
    return len((text if isinstance(text, str) else "\n".join(prose(text))).split())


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


def split_log(lines: list[str]) -> tuple[list[str], list[str]]:
    """A plan's lines above and below its `## Log` heading."""
    at = next((i for i, line in enumerate(lines) if line.strip() == "## Log"), len(lines))
    return lines[:at], lines[at + 1:]


def log_kind(line: str) -> str | None:
    """The kind of a Log heading: Baseline, Ready, Review, Outcome, blocked, cleared, result…"""
    phase, task = LOG_PHASE.match(line), LOG_TASK.match(line)
    return phase.group(1) if phase else task.group(2) if task else None


def approved_tasks(value: str) -> tuple[set[int], int | None] | None:
    """(task numbers, milestone) from an `Approved:` value, or None while pending. Raises ValueError."""
    if value == "pending":
        return None
    numbers: set[int] = set()
    milestone = None
    for group in value.split(";"):
        match = re.match(rf"^{_DATE}\s+(.+)$", group.strip())
        if not match:
            raise ValueError(f"cannot parse approval group '{group.strip()}'")
        for item in (part.strip() for part in match.group(1).split(",")):
            whole = re.match(r"^(?:all|milestone (\d+))$", item, re.I)
            span = re.match(r"^T(\d{2})(?:\s*[–-]\s*T(\d{2}))?$", item)
            if whole:
                numbers.update(range(1, 1000))
                milestone = int(whole.group(1)) if whole.group(1) else milestone
            elif span:
                numbers.update(range(int(span.group(1)), int(span.group(2) or span.group(1)) + 1))
            else:
                raise ValueError(f"cannot parse task range '{item}'")
    return numbers, milestone
