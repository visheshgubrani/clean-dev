# Review and close

Run this when the plan's last Log entry is `Ready for review`, or when the user asks. Review the real diff once (`Review 1`), route each finding, execute the single consolidated fix task (if any), verify with automated checks, and close directly. Never run a second review loop.

## 0. Independence

- **Independence applies when entering `Review 1`.** If this session wrote any of the phase's planned implementation task commits (`T01..Tk`), stop and hand off (`Use $clean-dev to review P07.`, or spawn a fresh reviewer subagent with only that prompt). A review by the building session doesn't count.
- **Who counts as fresh:** a new session, or a subagent the builder starts with only that prompt. It sees the plan and the diff, not the builder's reasoning.
- **Once a fresh reviewer completes `Review 1`**, that same reviewer session executes `P07-T0N Fix review findings` (if any) and `P07 Close`—it does not disqualify itself by implementing the fix task.
- **If the user waives review,** append `### Review 1 · <date>` with `Waived by the user.` and close, so the skip is visible.
- *Seen:* last task, Ready, Review, and Close committed in the same minute. A second review later found 14 real issues, including a leaked database password.

## 1. Gather

```bash
python3 <skill>/scripts/phase_diff.py P07     # the Phase diff command in AGENTS.md
```

It prints the BASE commit and flags:
- who wrote what;
- the size of tasks and of the phase;
- files that grew past 400 lines;
- names and bodies that duplicate existing code;
- IDs in code and debug statements;
- files outside `Touches:`;
- task commits that don't match the plan;
- the `Follow-up:` trailers.

Then:
1. **Rerun the Full check and the Auto acceptance yourself.** The builder's `Check:` lines are claims; your run is evidence.
2. **Predict before you read.** From the requirements and the risk checklist, list the failure cases that must be tested.
3. **Read the diff file by file** (`git diff <BASE> <end>`), then the trail (`git log --format='%s%n%b' <BASE>..<end>`), then the tests, against your list.

## 2. Check

- **Coverage:** every C-item and every risk item that applies has a test or an acceptance step. Compare against your list, not the builder's.
- **Correctness:** the code does what the requirements say, including the edge cases.
- **Seams:** contracts match the Design exactly.
- **Architecture:**
  - owners are used;
  - imports follow ARCHITECTURE's direction;
  - edges stay thin, with no pass-through layers;
  - invariants hold, including lock order.
- **Duplication:** each Phase diff duplicate is either intended (say why) or a finding.
- **Complexity:**
  - the lean-code rules hold: no interface with one implementation, no dead code, no shims;
  - no formatting compressed to fit a budget;
  - no file that grew a second responsibility.
- **The builder's answers:** accept each `Choices:` line and each answer in `Ready for review`, or make it a finding. Reject vague growth answers (`"worth a look"`): require either a split in `P07-T0N` or a named single responsibility.
- **Records:**
  - the builder updated commands, owners, module rows, and stale comments;
  - it didn't edit records it doesn't own;
  - no IDs went into code.

## 3. Route each finding

Append `### Review 1 · <date>`, one finding per line, most severe first, each ending in exactly one route (the Docs check rejects anything else). Checked non-defects are not `- ` finding bullets—never invent `→ no change` (use a plain prose line outside bullet items if worth noting).

```
- `path` `symbol` — what is wrong — the fix → route
```

| Route | When | What you do |
| --- | --- | --- |
| `fixed` | Trivial and design-free: a dead export, a rename, a stale comment, a missing assert for an obvious case | Fix it yourself, run the Fast check, and commit `P07 Review 1` with `Check:` |
| `P07-T0N` | Anything else needed to make the approved requirements hold | Collect all of them into **one** new task, `P07-T0N Fix review findings`, whose `Done when:` points at this entry |
| `backlog` | Unrelated to this phase's requirements, or new scope | Add a Backlog line, with a severity for a defect |
| `user` | Fixing it would change approved scope, a contract, or a decision, or only the user can confirm it | Commit `P07 Review 1`, then ask the user before fixing or closing |

- **The fix task** needs no new approval and no `Changed` entry. `Approved: … all` already covers it. If `Approved:` lists ranges, the `P07 Review 1` commit appends `; <date> T0N`.
- **`fixed` items** are fixed in the `P07 Review 1` commit itself, before `P07-T0N` or Close.
- **No findings:** write `No findings.`, commit `P07 Review 1`, and proceed straight to step 5 Close.

## 4. Fix, then close

- **If any finding is routed `→ user`:** stop after committing `P07 Review 1` and present the user questions. Once the user answers, record the resolution in a `### Changed · <date>` (if plan/scope/contract changed) or `### Decision · <date>` (if confirmed as-is) entry before Outcome, run `P07-T0N` if needed, and close.
- **If `P07-T0N Fix review findings` was created (and no unresolved `→ user` findings):**
  1. Implement every finding routed to `P07-T0N` right away in this session, adding a regression test for every behavioral finding.
  2. Run the Full check, Auto acceptance, and Docs check (`0` new errors).
  3. Tick `P07-T0N` and commit `P07-T0N Fix review findings` with `Check:` and `Choices:`.
  4. Immediately proceed to step 5 Close. If blocked while fixing, resolve the blocker within `P07-T0N` (or escalate to the user if it needs a scope or contract change).
- **Never append a second `Ready for review` and never run `Review 2`.**

A `Kind: fix` plan follows the same single pass (`Review 1 → Fix if needed → Close`).

## 5. Close

1. **Specs:** fold each tagged C-item in, as built.
   - `[slug Rn]` rewrites or deletes Rn.
   - `[slug new]` adds a rule numbered one above the highest.
   - Enforce splitting on **changed rules and touched areas**: if a rule you modify would pass ~60 words, split it into smaller rules now; if a spec you touch crosses ~1,200 words from this area's growth, split the touched sub-area out rather than punting it to Backlog (avoid unrelated rewrites of untouched specs).
   - A flow diagram the phase drew replaces the old one rather than joining it.
2. **ARCHITECTURE:** update module rows, new invariants (each with "enforced by"), boundaries, import direction, and glossary terms, as they exist now.
3. **TARGET:** delete what this phase built, or move what is true to ARCHITECTURE or a spec. Delete ported rows.
4. **DECISIONS:** set this phase's entries `accepted (P07)`. Supersede an entry with a link; never rewrite one.
5. **AGENTS.md:**
   - verify the commands;
   - keep "Where things live" bullets concise (one concern per line, ≤ 35 words each);
   - add new exemplars to Patterns (prune superseded ones to stay near ~6);
   - add a Gotcha for each mistake that cost a fix or a block (specific traps only; retire ones now enforced by checks/tests to stay near ~8);
   - delete "When you change" lines a check now enforces, and move long CLI flag tables to `--help` or `docs/ops/`;
   - keep it to 700 words.
6. **Backlog:** add every `Follow-up:` and backlog-routed finding that isn't there yet, drop what is done or obsolete, and keep it grouped by area.
7. **ROADMAP:**
   - Set `done` only when there are no pending Manual checks (neither `pending:` alone nor `passed: … pending: …`), or they all passed or were waived; otherwise `built`.
   - Refresh the Next outlines this phase unblocks.
   - When the phase finishes a milestone, ask the user to run its exit test, then record `Exit result:`.
8. **Log:** append `### Outcome · <date>`:

   ```
   Delivered: <40 words or fewer>.
   Specs: checkout R6 changed, R9 added.
   Fix: P07-T04
   Manual: none | passed | pending: <which> | waived by the user: <which>
   Backlog: +N
   ```

   Leave out lines with nothing to say.
9. **Commit.** Run the Docs check and commit everything as `P07 Close`, with `Check:`.
10. **Later manual results:** when pending manual checks pass or are waived, append `### Manual · <date>`, set the phase `done`, and commit `P07 Done` (older `built` phases can be batch-closed the same way). Never edit the Outcome.

If the phase ran on its own branch, merge it without squashing, so the trailers survive, then remove its worktree.

## Blocks, checkpoints, and spikes

- **Blocked:** answer by editing the plan, append `### P07-T03 · cleared · <date>` with the resolution, and commit `P07 Clear T03`.
  - If the answer changes approved scope, ask the user first and add a `Changed` entry.
  - If the builder could have decided it alone, say so.
- **Checkpoint:** review that task's commit against step 2, then append `cleared` or route findings as in step 3. The user may clear one themselves; record "cleared by the user".
- **Spike outside its rule:** update the plan, add a `Changed` entry (with approval if scope changed), then `cleared`.
