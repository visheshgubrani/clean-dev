# Review and close

Run this when the plan's last Log entry is `Ready for review`, or when the user asks. Review the real diff once, route each finding, and close the phase. At most one fix round follows.

## 0. Independence

- **If this session wrote any of the phase's task commits, stop.** Hand off with `Use $clean-dev to review P07.` A review by the building session doesn't count.
- **Who counts as fresh:** a new session, or a subagent the builder starts with only that prompt. It sees the plan and the diff, not the builder's reasoning.
- **If the user waives review,** append `### Review N · <date>` with `Waived by the user.` and close, so the skip is visible.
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
- **The builder's answers:** accept each `Choices:` line and each answer in `Ready for review`, or make it a finding.
- **Records:**
  - the builder updated commands, owners, module rows, and stale comments;
  - it didn't edit records it doesn't own;
  - no IDs went into code.

## 3. Route each finding

Append `### Review N · <date>`, one finding per line, most severe first, each ending in exactly one route (the Docs check rejects anything else):

```
- `path` `symbol` — what is wrong — the fix → route
```

| Route | When | What you do |
| --- | --- | --- |
| `fixed` | Trivial and design-free: a dead export, a rename, a stale comment, a missing assert for an obvious case | Fix it yourself, run the Fast check, and commit `P07 Review N` with `Check:` |
| `P07-T0N` | Anything else needed to make the approved requirements hold | Collect them into **one** new task, `P07-T0N Fix review findings`, whose `Done when:` points at this entry |
| `backlog` | Unrelated to this phase's requirements, or new scope | Add a Backlog line, with a severity for a defect |
| `user` | Fixing it would change approved scope, a contract, or a decision, or only the user can confirm it | Commit the review, then ask the user before any fix task is built |

- **The fix task** needs no new approval and no `Changed` entry. `Approved: … all` already covers it. If `Approved:` lists ranges, the `P07 Review N` commit appends `; <date> T0N`.
- **`fixed` items** are fixed in the `P07 Review N` commit itself, before any fix task is built.
- **No findings:** write `No findings.`, commit `P07 Review N`, and close.
- **Otherwise,** give the builder prompt `Use $clean-dev to build P07 T0N.`

## 4. Verify the fix task

When `Ready for review` follows the fix task, read only that task's commit (`git show <sha>`) against the findings routed to it.

- **Every finding fixed** → close.
- **A miss** → fix it inline, or add one more task in a `Review N+1` entry.
- **Never re-review the whole phase.** A new problem goes to the Backlog, unless it is about security or data loss.

**A fix plan** gets this light review: one pass over its whole diff, using steps 1–3, then close.

## 5. Close

1. **Specs:** fold each tagged C-item in, as built.
   - `[slug Rn]` rewrites or deletes Rn.
   - `[slug new]` adds a rule numbered one above the highest.
   - A rule that would pass 60 words splits into new rules.
   - A flow diagram the phase drew replaces the old one rather than joining it.
2. **ARCHITECTURE:** update module rows, new invariants (each with "enforced by"), boundaries, import direction, and glossary terms, as they exist now.
3. **TARGET:** delete what this phase built, or move what is true to ARCHITECTURE or a spec. Delete ported rows.
4. **DECISIONS:** set this phase's entries `accepted (P07)`. Supersede an entry with a link; never rewrite one.
5. **AGENTS.md:**
   - verify the commands;
   - add new exemplars to Patterns;
   - add a Gotcha for each mistake that cost a fix or a block (specific traps only);
   - delete "When you change" lines a check now enforces;
   - keep it to 700 words.
6. **Backlog:** add every `Follow-up:` and backlog-routed finding that isn't there yet, drop what is done or obsolete, and keep it grouped by area.
7. **ROADMAP:**
   - Set `done` when there are no Manual steps, or they passed or were waived; otherwise `built`.
   - Refresh the Next outlines this phase unblocks.
   - When the phase finishes a milestone, ask the user to run its exit test, then record `Exit result:`.
8. **Log:** append `### Outcome · <date>`:

   ```
   Delivered: <40 words or fewer>.
   Specs: checkout R6 changed, R9 added.
   Fix verified: P07-T04
   Manual: none | passed | pending: <which> | waived by the user: <which>
   Backlog: +N
   ```

   Leave out lines with nothing to say.
9. **Commit.** Run the Docs check and commit everything as `P07 Close`, with `Check:`.
10. **Later manual results:** when pending manual checks pass, append `### Manual · <date>`, set the phase `done`, and commit `P07 Done`. Never edit the Outcome.

If the phase ran on its own branch, merge it without squashing, so the trailers survive, then remove its worktree.

## Blocks, checkpoints, and spikes

- **Blocked:** answer by editing the plan, append `### P07-T03 · cleared · <date>` with the resolution, and commit `P07 Clear T03`.
  - If the answer changes approved scope, ask the user first and add a `Changed` entry.
  - If the builder could have decided it alone, say so.
- **Checkpoint:** review that task's commit against step 2, then append `cleared` or route findings as in step 3. The user may clear one themselves; record "cleared by the user".
- **Spike outside its rule:** update the plan, add a `Changed` entry (with approval if scope changed), then `cleared`.
