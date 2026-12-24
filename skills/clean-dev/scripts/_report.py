"""What a lint run found, and how it compares with the records at the last Close."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    """A warning. `kind` stays the same while the numbers move, so two runs can be compared."""
    path: str
    kind: str
    size: int
    message: str

    def __str__(self) -> str:
        return f"WARN  {self.path}: {self.message}"


@dataclass
class Report:
    root: Path
    errors: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    older: list[Finding] = field(default_factory=list)  # already there at the last Close
    open_plans: set[str] = field(default_factory=set)
    budgets: dict[str, tuple[int, int]] = field(default_factory=dict)  # path -> (words, limit)
    summary: list[str] = field(default_factory=list)

    @property
    def warnings(self) -> list[str]:
        return [str(finding) for finding in self.findings]

    def err(self, path: Path, message: str) -> None:
        self.errors.append(f"ERROR {self._rel(path)}: {message}")

    def warn(self, path: Path, kind: str, message: str, size: int = 1) -> None:
        self.findings.append(Finding(self._rel(path), kind, size, message))

    def budget(self, path: Path, size: int, limit: int, advice: str) -> None:
        """A record that may be over its limit, but may not grow while it is."""
        self.budgets[self._rel(path)] = (size, limit)
        if size > limit:
            self.warn(path, "budget", f"{size} words; keep it to {limit} ({advice})", size)

    def _rel(self, path: Path) -> str:
        return str(path.relative_to(self.root))


def compare(now: Report, base: Report) -> None:
    """Move findings that `base` already had to `now.older`, and turn growth past a budget into errors.

    An open plan is current work, so its findings always stay. A record that didn't exist in `base` only warns, so splitting an oversized one is never punished."""
    before: dict[tuple[str, str], int] = {}
    for old in base.findings:
        before[old.path, old.kind] = max(old.size, before.get((old.path, old.kind), 0))
    found, now.findings = now.findings, []
    for finding in found:
        was, _ = base.budgets.get(finding.path, (None, 0)) if finding.kind == "budget" else (None, 0)
        if was is not None and finding.size > was:
            limit = now.budgets[finding.path][1]
            now.errors.append(f"ERROR {finding.path}: grew from {was} to {finding.size} words since the last Close; get it to "
                              f"{max(was, limit)} or fewer by deleting or moving detail, not by compressing it")
        elif finding.path in now.open_plans or finding.size > before.get((finding.path, finding.kind), 0):
            now.findings.append(finding)
        else:
            now.older.append(finding)
