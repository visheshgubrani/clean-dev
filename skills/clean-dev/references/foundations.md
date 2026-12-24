# Foundations

The records every plan builds on. Write them once, keep them true, and cite them instead of copying. When a record and the code disagree, the code wins: fix the record. Formats are in [templates.md](templates.md).

## A new app

1. **Ask the user:** who it's for and the one job it must do, what is out, which data must never be lost, where it runs, stack preferences, and the numbers (users, data, latency, budget).
2. **Write ROADMAP:** the goal, "Not doing", 3–5 constraints with those numbers, milestones if there are stages a user can verify, and one-line outlines in Next.
3. **Choose the stack.** Prefer what the team already runs, boring over new, and the simplest tool that has about 10× headroom. When the choice rests on an unknown, measure it with a spike. Record each major choice in DECISIONS, and ask before committing to it.
4. **Write ARCHITECTURE's** overview, diagram, and glossary. The first phase's Close adds modules and invariants as built.
5. **Write AGENTS.md.** For Claude Code, `CLAUDE.md` is one line: `@AGENTS.md`.
6. **Plan P01,** the thinnest path from a real entry point to real storage or output. It sets up the two checks everything else relies on:
   - **Fast check,** under about a minute: lint, types, unit tests. It runs before every commit.
   - **Full check:** everything a release needs, from a clean clone.

## A rewrite

- **The old repo is read-only reference.** Its knowledge moves through plans, never by bulk copy.
- **TARGET.md** holds the design you're building toward, and a table of what each old file knows and where it lands. Each Close deletes what it built, so the file shrinks to nothing.
- **A ported rule** ships with a test that shows it matches the old behavior, or a decision that says why it differs. Old bugs that must not come along are requirements.

## An existing repo

**With no records:** while planning its first phase, write AGENTS.md, ROADMAP, and ARCHITECTURE as built. Add specs when phases need them.

**With old planning docs:** adopt it through a `Kind: fix` plan that changes no product code:

1. Ask the user to commit or stash what's open.
2. Move old plans unchanged into `docs/archive/` with `git mv`. The Docs check skips it.
3. Write ROADMAP: a row for each old phase with its status and archive link, unfinished work in Next, and gaps in the Backlog.
4. Rewrite AGENTS.md from the template. Status goes to ROADMAP, invariants to ARCHITECTURE, and product rules to specs.
5. Turn whatever is half-built into a new plan.

Don't sweep the code for old IDs or mess. Each phase tidies what it touches.

## Keeping AGENTS.md small

Every session pays for every line, and agents follow a long file less well. Keep a line only if an agent would get something wrong without it.

- **Commands** that were run, not guessed. Long flag lists belong in `--help` or `docs/ops/`.
- **Where things live** maps a concern to its one owner, when the folder tree doesn't show it. Modules belong in ARCHITECTURE.
- **Patterns:** the best example of each kind of change, not the most common.
- **Gotchas:** traps that cost someone a fix. Once a test or lint rule catches one, delete it.
- **Paths** start with `~/`, never `/home/<name>/`.

**Give a folder its own `AGENTS.md`** (300 words) when it has rules the rest of the repo doesn't need. The builder is told to read it, because tools differ: some load it when a file there is opened, and some never do. If the repo has a root `CLAUDE.md`, put a `CLAUDE.md` with `@AGENTS.md` beside each one.

*Seen: one AGENTS.md that grew from 617 to 2,769 words over about 40 phases, loaded by every session.*

## Specs

- **One per area of behavior,** named for the domain, not the folder.
- **Create one** when a second phase needs its rules, and write it from the code as built. Never leave an empty placeholder.
- **A rule** is behavior someone could break without noticing, in 60 words or fewer. If a contract, type, or test already says it plainly, leave it there.
- **Never renumber.** A retired rule is deleted, and its number isn't reused.
- **Past 1,200 words,** cut what the code shows, then split a sub-area out.

## Decisions

Write one when a later planner might undo a choice without knowing why. It has a viable rejected alternative, with numbers where scale decided it, and a threshold that would reopen it. Nothing else is a decision.

## Architecture

As built, 1,500 words at most. The most useful line is `Imports flow:`, with the test or lint rule that enforces it. That check is what keeps the structure from eroding. Each invariant names what enforces it, and lock order is one as soon as there are two locks.

## Upgrading from v5

No plan is needed; do it in one `chore:` commit:

1. Replace AGENTS.md's Workflow section with the current block.
2. Run the Docs check. Older plans are history. For an open one, change its header to `Format: 6`, and fix what the check then finds.
3. Turn pending manual checks from `built` phases into `## To check` lines, and set those phases to `done`.
4. Leave existing long records alone, but know that they can't grow. The first phase that touches one trims it. AGENTS.md is worth trimming now, because every session loads it.

From v4 or older, also give plan-less ROADMAP rows no number and move them to Next, rename any target design to `docs/TARGET.md`, and fold gap lists into the Backlog.
