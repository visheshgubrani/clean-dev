# Clean Dev

An agent skill for building software that people can still maintain when agents write the code. It works in small approved steps, tests first, finds the cause of a bug before fixing it, and keeps the code simple. Git and a few short records say why everything is the way it is.

- **Test first where it counts.** Rules, calculations, state changes, APIs, and every bug start with a test that fails. The commit records red, then green.
- **Simple, then consolidated.** Structure is added when something needs it today. Each task ends by moving old callers and deleting what it replaced, so the code doesn't collect copies.
- **Root causes.** Reproduce the bug, trace it to the first wrong value, prove the theory, then fix. After three failed theories the agent stops and tells you what it ruled out.
- **Small context.** Each kind of work loads under 3,000 words of skill. Plans point at single rules, not whole documents, and records can't grow past their budgets unnoticed.
- **An audit trail you can read.** One commit per task, with the check that ran and the choices made. A reviewer who didn't build it reads the diff once.

## Install

With [Vercel's Skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add visheshgubrani/clean-dev --skill clean-dev -g
```

It links one shared install into the coding agents you choose. Leave out `-g` to install it in one project. The scripts need Python 3.9+ and git, and nothing else.

## How work flows

| Lane | For | What happens |
| --- | --- | --- |
| Direct | One small change or a bug with a clear cause | Test, fix, one commit |
| Fix | A contract change, or a cause that needs a real search | A short plan, your approval, a review |
| Phase | One outcome you could demo | A plan of about 500 words, your approval, a commit per task, a review |

```mermaid
flowchart LR
  P[Plan] --> A{You approve} --> B[Build: a commit per task] --> R[Fresh reviewer]
  R -->|findings| F[One fix task] --> C[Close]
  R -->|clean| C
  R -->|needs a decision| U[You] --> F
```

Each task goes the same way: understand the code, make room if it won't fit cleanly, write a failing test, make it pass, tidy, commit.

| To… | Say |
| --- | --- |
| Start an app | `Use $clean-dev to start <idea>. Write the foundations and plan P01.` |
| Plan the next thing | `Use $clean-dev to plan <what you want>.` |
| Approve and build | `Build P07`, `build P07 T01–T04`, or `approve milestone 3` for a longer run |
| Fix a bug | `Use $clean-dev to fix <symptom>.` |
| Answer a question with data | `Use $clean-dev to plan a study: <question>.` |
| Rewrite an app | `Use $clean-dev to rewrite <old repo> as <new repo>.` |
| Bring in an existing repo | `Use $clean-dev to adopt this repo.` |

The builder hands each finished phase to a fresh subagent for review. Checks only you can do wait on a list in ROADMAP, and a milestone can't pass until its list is empty. When a repo has a remote, each session syncs first, plans cut a branch (`p07-slug`) with a draft PR, handoffs push automatically, and Close marks the PR ready for a non-squash merge.

## The records

| Record | Holds |
| --- | --- |
| `AGENTS.md` | Commands, rules, and gotchas. 500 words, because every session loads it. A folder with its own rules can have its own. |
| `docs/ROADMAP.md` | Goal, constraints, phases and their status, checks for you, and the only list of open work |
| `docs/ARCHITECTURE.md` | The code as built: modules, import direction, invariants |
| `docs/specs/<area>.md` | The current rules of one area |
| `docs/DECISIONS.md` | Lasting choices, and what was rejected |
| `docs/plans/P07-slug.md` | Requirements, tasks, acceptance, and an append-only Log |
| `docs/TARGET.md` | For rewrites: the design not built yet |

## The scripts

```bash
python3 <skill>/scripts/check_docs.py [root] [--all]
python3 <skill>/scripts/phase_diff.py P07 [root] [--staged]
```

**`check_docs.py`** lints the records. Errors are broken facts: a citation of a rule that doesn't exist, a phase marked done with open tasks, a review that doesn't say who did it, or an oversized record that grew since the last phase closed. Everything else is a warning to fix or answer. Old warnings are only counted, so new ones stand out.

**`phase_diff.py`** reads a phase from git and flags what reviews usually find: helpers that already exist (even renamed), long functions and parameter lists, logic with no test, work without approval, and debug code. `--staged` checks the last task before it's committed.

Both only read your project.

## What v6 changes, and why

v4 and v5 built three real apps: 79 plans and 525 task commits. An audit of their history and code showed where the skill fell short.

| What happened | What v6 does |
| --- | --- |
| Every diff was tidy, but nobody consolidated: the same flow existed three or four times | A make-room step before each task and a tidy step after it; the review asks about it first |
| One function reached 407 lines, one reasonable branch at a time | The Phase diff measures functions and parameters, not only files |
| 8 of 525 task commits mentioned a failing test | A red-green loop, with both recorded in `Check:` |
| Most `fix:` commits never said what the cause was | A short bug guide, and a required `Cause:` line |
| One `AGENTS.md` grew from 617 to 2,769 words | Records over budget can't grow; folders can have their own file |
| Three phases in a row were self-reviewed or waived, with no findings | Every review says who did it, and self-review isn't an option |
| Most phases never reached "done", waiting on manual checks | Those checks moved to one list, and phases close |

The skill itself went from 11,900 words to under 8,000.

**Upgrading from v5:** replace the Workflow section of your `AGENTS.md`, and carry on. Old plans stay as history. The details are in [foundations.md](skills/clean-dev/references/foundations.md).

## Working on the skill

- **Tests:** `python3 -m unittest discover -s tests`. They also hold the skill to its own word budgets and function limits.
- **Evals:** [evals/](evals/README.md) has five small tasks for comparing two versions of the skill.

Issues and pull requests are welcome, ideally with an example of where the workflow got in the way.

## License

[MIT](LICENSE). Copyright 2026 Vishesh Gubrani.
