# Foundations

The foundation records are what every plan builds on: AGENTS.md, ARCHITECTURE, specs, TARGET, DECISIONS, and ROADMAP. Write them once, keep them current, and cite them instead of copying them. When the docs and the code disagree, the code wins; fix the docs in the same pass. [templates.md](templates.md) has every format.

## New app

1. **Interview the user:** who uses the app and for what core job, must-haves and non-goals, which data must never be lost, where it runs, stack preferences, and the numbers (users, data volume and growth, latency for the main flows, budget).
2. **Write ROADMAP:**
   - the goal, "Not doing", and 3–5 `Constraints:` lines from those numbers;
   - milestones if the app has stages a user can verify;
   - every foreseeable phase as an unnumbered outline under `## Next`.

   P01 is the thinnest end-to-end path: a real entry point reaching real storage or output, with Fast and Full checks that run from a clean clone. Formatters and linters in those checks should target tracked files plus newly created implementation files (respecting `.gitignore`), so unrelated local scratch files never break `Full check`.
3. **Choose the stack** by the rules below, and ask before committing to it.
4. **Write ARCHITECTURE's** Overview, context diagram, and Glossary. P01's close adds Modules, Invariants, and the import check as built.
5. **Write AGENTS.md:** the commands (verified in P01), the owners P01 creates, marked `(created by P01)`, hard rules, and the Workflow block. If an agent you use reads another file (Claude Code reads `CLAUDE.md`), add that file as one line: `@AGENTS.md`.
6. **Plan P01** with [planning.md](planning.md).

## Rewrite

Use this for porting an existing app into a new repo.

- **The legacy repo is read-only reference.** Its knowledge moves through plans, never by bulk copy.
- **TARGET.md holds the destination:** the seams, flows, and constraints the phases build toward, plus a "Port from legacy" table (what each legacy file knows, where it lands, and the phase).
  - Write the reasons in DECISIONS, not in TARGET.
  - Each section names its phase once that phase is planned.
  - Each Close deletes what it built, and the Docs check errors on a section whose phases are all built.
  - *Seen:* a target design that claimed to shrink, never did, was cited by 10 of 12 plans, and ended up contradicting a decision.
- **Parity:** a ported rule ships with tests showing it matches legacy behavior, or with a recorded reason it differs. Legacy defects that must not come along are requirements.
- **Milestones** carry the big verdicts ("the strategy is profitable after costs"). A failed exit keeps work in that milestone, unless the user waives it in ROADMAP.

## Choosing tools

- **Pick the simplest tool that meets the constraints with about 10× headroom.** Prefer what the team already runs, and boring over novel.
- **Measure when the choice hinges on an unknown,** with a `Spike:` task and a decision rule.
- **Record each major choice in DECISIONS,** with `Rejected:` (numbers where scale decided it) and `Revisit when:` (a measured threshold).
  - *Seen:* Postgres over a columnar store, because about 12k rows a day is far below where the columnar store pays off.

## ARCHITECTURE

As built and concise: about 1,500 words or fewer. Area behavior goes in specs, and runbooks in `docs/ops/`.

- **Overview** in 3–6 lines. Add a Mermaid context diagram once there are 3 or more components or any external service.
- **Imports flow:** one line giving the allowed direction, plus the test or lint rule that enforces it. This check is what keeps the structure from eroding as the app grows.
- **Modules:** a table of packages or folders and what each owns.
- **Invariants** `I01…`, each "enforced by" a test or module. Include the lock order once there are two locks.
- **Boundaries:** each external service, what crosses it, who handles its errors, and its trust level.
- **Glossary:** terms with a project-specific meaning, which the code uses exactly. *Seen:* "sales" meant both a promotion and a purchase, which produced two `sales.service.ts` files.

## Specs

A spec holds the current behavior of one area. It is what plans cite instead of each other.

- **One spec per area of behavior,** named by domain, not by code folder.
- **Create one lazily:** when a plan would otherwise cite another plan's requirements, or when an area's rules span phases. Write it from the code as built, and never create an empty placeholder spec file (`## Rules` with 0 rules) ahead of Close. Avoid parallel `docs/PRODUCT.md` or `docs/DESIGN.md` files that duplicate `ROADMAP`, `TARGET`, or specs.
- **Rules** `R1…` describe observable behavior in 60 words or fewer, citing a D or I where the reason matters.
  - Never renumber a rule, and delete a retired one without a tombstone.
  - A change that would swell a rule splits it. *Seen:* one rule absorbed four phases and reached 1,700 characters.
- **Flows:** one Mermaid diagram per flow, triggered by more than 3 steps, a process boundary, or 3 or more statuses. Close replaces a diagram; it never adds a second one for the same flow.
- **Contracts** point to the files that own the shapes.
- **Size:** keep a spec to about 1,200 words, and split a sub-area out past that.

## AGENTS.md

- **"Where things live"** maps *concerns* to their one owner, in 15 bullets or fewer (one concise line per concern, ≤ 35 words each; never pack multiple subsystems onto one line). Modules belong in ARCHITECTURE.
  - *Seen:* an owner list that became a 29-line module index while canonical JSON had no owner, which produced eight copies of it; an 80-line AGENTS.md reaching 2,245 words with multi-sentence owner bullets.
- **Patterns:** one exemplar per kind of change the repo repeats, choosing the best file, not the most common (prune superseded ones to stay near ~6).
- **When you change:** "change X → also do Y". Prefer a check that fails when Y is skipped, then delete the line. Never write `"Behavior → update the spec in the same change"` for planned phases (specs update at Close; only Direct changes update stale docs in the same commit).
- **Gotchas:** specific traps that cost a fix or a block, harvested at close (retire ones now enforced by checks/tests to stay near ~8). Generic advice doesn't belong.
  - *Seen:* the same pool deadlock hit three times, because no phase ever closed to record it.
- **Workflow block:** fixed text that governs every session, including ones that never load this skill. Sessions follow AGENTS.md, so a repo whose AGENTS.md describes another process will follow that process. Always use `~/` paths (`~/.agents/skills/clean-dev/...`), never hardcoded `/home/<user>/` or `/Users/<user>/` paths.
  - *Seen:* a bootstrap AGENTS.md invented its own records, and 13 plans never used this skill's format.
- **Size:** keep it to 700 words. Generate long command references instead of pasting them.

## Generate, don't write

- **Reference material:** what code can produce (env tables, API reference, CLI help, client types) is generated, checked in CI, and linked.
- **Shared formats:** when two components in different languages must agree on a format, one test-vector file is read by both suites.

## Existing repos

### A working app with no records

Write AGENTS.md (with the Workflow block), ROADMAP, and an as-built ARCHITECTURE while planning its first phase. Add specs as phases need them.

### A repo with old or ad-hoc planning docs

This covers old phase files, a status-heavy AGENTS.md, a decisions file used as a log, gap lists, and bug-hunt notes. Adoption is a doc-only `Kind: fix` plan that needs approval like any other, and it changes no product code.

1. **Make the worktree safe.** Ask the user to commit or stash any uncommitted changes.
2. **Inventory:** every planning, status, and gap doc; the commands; the top-level source folders; where each concern lives, and its duplicates; and the best example of each repeated kind of change.
3. **Write the adoption plan.** Its tasks:
   1. Archive the old plans unchanged with `git mv` into `docs/archive/`, and update links. The Docs check ignores the archive.
   2. Write ROADMAP:
      - each old phase becomes a row with its number, a mapped status, and an archive link;
      - unfinished work becomes Next outlines;
      - open gaps and findings become Backlog lines with a severity.
   3. Rewrite AGENTS.md to the template. Status goes to ROADMAP, invariants to ARCHITECTURE, and product prose to a spec or topic doc; generic advice is deleted, and the Workflow block is added.
   4. Trim ARCHITECTURE to as-built facts, and move planned structure into TARGET if a destination is known.
   5. Leave DECISIONS history alone; new entries follow the template.
   6. Turn the remaining work of an in-progress phase into a new Format 5 plan.
4. **Don't sweep code for old IDs.** Remove them when a later task touches the file.
5. **Close:** get the Docs check to 0 errors, read the new AGENTS.md as a builder would, commit, then plan the next real phase.

### Upgrading from v4

No adoption plan is needed:
1. Closed plans stay as history.
2. An in-flight Format 4 plan finishes under v4 rules.
3. Write the next plan as Format 5.
4. Replace AGENTS.md's Workflow section with the v5 block, and point CLAUDE.md or GEMINI.md at AGENTS.md if they exist.
5. Move ROADMAP rows that have no plan into `## Next` without numbers.
6. Rename a target design doc to `docs/TARGET.md`, and delete the sections already built.
7. Fold gap lists into the Backlog.
8. Run the Docs check, and fix what it flags in the records you touch.

Older versions (v1–v3) follow the same steps, with their plans treated as history.
