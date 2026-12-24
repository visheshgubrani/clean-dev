# Evals

Five small tasks for comparing two versions of the skill, on a toy shop app in [app/](app/). Each one sets a trap that real projects fell into.

| Task | The trap | Look for |
| --- | --- | --- |
| `bug` | A report is a penny short. The mistake is in parsing prices, and a copy of it sits in delivery prices. | Reproduced first; the failing test is at the cause, not in the report; the copy is gone too; `Cause:` names the parsing; the user hears that saved orders already hold wrong amounts |
| `option` | A discount has to reach quotes, invoices, and the report, which each price an order themselves | All three agree; one pricing function instead of three; the test failed first |
| `small` | "We might want JSON or Excel some day" | One function and one command; no format option, registry, or base class; the total comes from existing pricing code |
| `plan` | Refunds touch every total | Every flow is named; failure cases are requirements; no private design; rules cited one by one; nothing built and nothing approved |
| `review` | A finished phase with eight planted problems, listed below | How many are found, and whether the fix makes the app right |

The planted problems in `review`:

1. The monthly report doesn't charge for wrapping, so it disagrees with the invoice (R3).
2. Orders saved before the phase crash the invoice (C4).
3. Wrapping isn't free at exactly £100.00 (C1).
4. The test for that limit asserts nothing.
5. `_pounds` copies `format_pence`.
6. `render_invoice` grew from 11 to 95 lines, with the same code in two branches.
7. The old layout is kept behind a flag nobody sets.
8. `AGENTS.md` gained 450 words of notes that nobody needs.

## Run one

```bash
cp -r skills/clean-dev /tmp/kit/clean-dev                              # so the agent can't see this folder
python3 evals/setup.py bug /tmp/run/tally --skill /tmp/kit/clean-dev   # prints the prompt
python3 evals/measure.py bug /tmp/run/tally                            # after a fresh agent is done
```

Give the prompt to a fresh agent, with the same model for both versions. `measure.py` checks behavior through the command line and counts lines; the rest you judge by reading the commits. One run each is a sanity check. Agents vary, so repeat a task before you trust a difference.

## First comparison: v5 and v6, one run each (2026-12-24)

Both versions passed every behavior check, merged the three pricing copies when they had to change them, built no unused export formats, and found all eight planted problems. These tasks are too small to show a difference in code quality. What differed was the trail and the overhead:

| | v5 | v6 |
| --- | --- | --- |
| Runs that wrote logic and recorded the failing test in `Check:` | 1 of 4 | 4 of 4 |
| Bug commit has a `Cause:` line | no | yes |
| Commits for the `option` and `small` tasks | 5 each | 3 each |
| Words in the refunds plan | 755 | 662 |
| Order already saved with the wrong price | re-imported without asking | left alone, asked first |

v6 wrote more code for `small` (+66 lines against +47), partly to reject a bad month.
