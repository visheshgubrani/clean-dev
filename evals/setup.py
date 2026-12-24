#!/usr/bin/env python3
"""Prepare a fresh repo for one eval.

Usage: python3 evals/setup.py <task> <new folder> [--skill <path to a clean-dev skill folder>]

Tasks: bug, option, small, plan, review. Prints the prompt to give a fresh agent.
Copy the skill somewhere outside this repo first, so the agent can't see the checklists.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GIFTS = HERE / "gift-wrapping"

PROMPT = """You are working in the git repository {repo}.
Follow the clean-dev skill at {skill}: read its SKILL.md first, then only the files it sends you to. Use that copy, not any installed skill.

{task}

Nobody is available to answer questions, so make reasonable decisions and carry on. {approval} Commit your work in that repository, and don't push. Don't read or change anything outside it, apart from the skill. Finish with a short report of what you did."""
APPROVED = "If the skill calls for a plan, write it, and treat it as approved once it's committed. You can't start another agent, so stop once the work is ready for review."
TASKS = {
    "bug": ("The October report shows £24.93 for Priya. They ordered one lamp at £19.99 with £4.95 delivery, so it should be £24.94. Please fix it.", APPROVED),
    "option": ("Some customers get a loyalty discount. Let customers.json hold an optional whole-number \"discount\" for a customer: a percentage off "
               "their goods, rounded to the nearest penny. Delivery isn't discounted, and it's free from £50.00 of goods after the discount.", APPROVED),
    "small": ("Add a command `tally export 2026-10` that prints that month's orders as CSV with the columns order,customer,placed,total, where customer is the "
              "name and total looks like 24.93. We might want JSON or Excel some day.", APPROVED),
    "plan": ("Plan the next phase, refunds: staff can refund an order in full or in part, more than once, and every total should reflect it. "
             "Only plan it: I'll read the plan before anything is built.", ""),
    "review": ("Review P02. You didn't build it.", "You are the fresh reviewer, so carry the review through to the end as the skill describes."),
}


def git(repo: Path, *args: str) -> str:
    identity = ["-c", "user.name=Sam", "-c", "user.email=sam@example.invalid", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True, text=True).stdout


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def edit(path: Path, *changes: tuple[str, str]) -> None:
    text = path.read_text()
    for old, new in changes:
        if old not in text:
            raise ValueError(f"{path} has no {old!r}")
        text = text.replace(old, new)
    path.write_text(text)


def create_app(repo: Path, skill: Path) -> None:
    """The app after its first phase, with October imported, and the Workflow block of the skill under test."""
    shutil.copytree(HERE / "app", repo, ignore=shutil.ignore_patterns("__pycache__"))
    template = (skill / "references" / "templates.md").read_text()
    workflow = re.search(r"^## Workflow\n.*?(?=^```$)", template, re.M | re.S).group()
    shown = f"~/{skill.relative_to(Path.home())}" if skill.is_relative_to(Path.home()) else str(skill)
    edit(repo / "AGENTS.md", ("WORKFLOW\n", workflow), ("SKILL/scripts", f"{shown}/scripts"))
    edit(repo / "AGENTS.md", ("~/.agents/skills/clean-dev", shown))
    (repo / ".gitignore").write_text("__pycache__/\n")
    subprocess.run([sys.executable, "-B", "-m", "tally", "import", "data/october.csv"], cwd=repo, check=True, capture_output=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Sam")
    git(repo, "config", "user.email", "sam@example.invalid")
    commit(repo, "P01 Close\n\nCheck: python3 -m unittest → 8 passed")


def build_gift_wrapping(repo: Path, skill: Path) -> None:
    """A finished phase with the problems that evals/README.md lists."""
    sources = "\n".join(path.read_text() for path in (skill / "scripts").glob("*.py"))
    plan, roadmap = repo / "docs/plans/P02-gift-wrapping.md", repo / "docs/ROADMAP.md"
    plan.write_text((GIFTS / "plan.md").read_text().replace("FORMAT", re.search(r'^VERSION = "(\d+)"', sources, re.M).group(1)))
    done = "| P01 | Orders and invoices | done | [plan](plans/P01-orders-and-invoices.md) |\n"
    edit(roadmap, (done, done + "| P02 | Gift wrapping | planned | [plan](plans/P02-gift-wrapping.md) |\n"))
    commit(repo, "P02 Plan")
    edit(plan, ("Approved: pending", "Approved: 2026-11-05 all"))
    edit(roadmap, ("| Gift wrapping | planned |", "| Gift wrapping | approved |"))
    commit(repo, "P02 Approve")
    shutil.copy(GIFTS / "importer.py", repo / "tally/importer.py")
    shutil.copy(GIFTS / "test_orders_import.py", repo / "tests/test_orders.py")
    edit(plan, ("- [ ] P02-T01", "- [x] P02-T01"))
    commit(repo, "P02-T01 Import the gift column\n\nCheck: python3 -m unittest → 9 passed")
    for name in ("invoice.py", "quote.py"):
        shutil.copy(GIFTS / name, repo / "tally" / name)
    shutil.copy(GIFTS / "test_orders_wrap.py", repo / "tests/test_orders.py")
    edit(repo / "AGENTS.md", ("\n## Workflow", (GIFTS / "agents-note.md").read_text() + "\n## Workflow"))
    edit(plan, ("- [ ] P02-T02", "- [x] P02-T02"))
    commit(repo, "P02-T02 Charge for wrapping\n\nCheck: python3 -m unittest → 11 passed\nChoices: kept the old invoice layout behind a flag")
    with plan.open("a") as log:
        log.write("\n### Ready for review · 2026-11-06\nFull check → pass. Auto acceptance → pass.\nPhase diff: looks fine.\n")
    commit(repo, "P02 Ready for review")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--skill", type=Path, default=HERE.parent / "skills" / "clean-dev")
    args = parser.parse_args()
    repo, skill = args.folder.resolve(), args.skill.resolve()
    create_app(repo, skill)
    if args.task == "review":
        build_gift_wrapping(repo, skill)
    git(repo, "tag", "start")
    task, approval = TASKS[args.task]
    print(PROMPT.format(repo=repo, skill=skill, task=task, approval=approval).replace("  ", " "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
