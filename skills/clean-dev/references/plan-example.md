# Plan examples

Use these to calibrate how much a plan says, and where each fact ends up. The first follows one phase from spec to close; the second is a fix plan.

## A phase: refunds

Staff of a small shop can refund a captured order, in full or in part. The checkout spec already exists:

```markdown
- R1 A zero-total order is rejected → 422 `empty_order`.
- R2 An order is captured at most once; a repeated capture returns the first result.
- R6 Captured orders can't change; staff cancel them instead.
```

### The plan (about 450 words)

````markdown
# P07 Refunds

Format: 5
Kind: feature
Approved: pending
Depends on: P05
Read: checkout, D012, I02

## Goal
Staff refund a captured order in full or in part from the order page.

In: staff refunds through the payment provider.
Out: store credit, buyer-initiated refunds, refund reasons.

## Requirements
C1. [checkout R6] Staff may refund a captured order; refunds never exceed captured minus earlier refunds → 422 `refund_exceeds_capture`.
C2. [checkout new] A repeated `Idempotency-Key` returns the first refund and moves no money.
C3. Two concurrent refunds that together exceed the limit: exactly one succeeds, the other gets 422.
C4. Orders captured before this phase are refundable with no backfill.
C5. A provider timeout leaves the refund `pending`; the existing reconcile job settles it. The provider key never appears in logs or errors.
checkout R1–R2 keep holding.

## Design
`openapi.yaml`: add `POST /orders/{id}/refunds` → 201 `Refund` | 404 | 409 `order_not_captured` | 422
Migration: add `refunds(order_id fk, amount_cents > 0, status, idempotency_key unique)`

```mermaid
sequenceDiagram
  Staff->>API: POST /orders/{id}/refunds
  API->>DB: lock order (I02), check C1
  API->>Provider: refund(amount, key)
  Provider-->>API: ok | timeout
  API->>DB: refund succeeded | pending
```

Owners: refund rules → `src/payments/refunds.ts` (new); money math stays in `src/lib/money.ts`; the provider client stays in `src/payments/provider.ts`.

| Question | Decision | Rejected | Why |
| --- | --- | --- | --- |
| C3 concurrency | Lock the order row in I02's order | Optimistic retry | The provider call can't be safely repeated |
| Timeout handling | `pending` plus the existing reconcile job (D012) | Synchronous retry | A retry after a timeout could refund twice |

## Tasks
- [ ] P07-T01 Store refunds
  Done when: C4 holds; the migration is tested against old-shape rows.
- [ ] P07-T02 Add the refund endpoint
  Done when: C1–C3 and C5 hold, including a two-request race test and a provider-timeout test.
  Checkpoint: first route on the new lock; later tasks copy it.
- [ ] P07-T03 Add refunds to the staff order page
  Done when: staff can refund from the order page; loading, error, and partial-refund states render.

## Acceptance
Auto:
- `pnpm test` → pass
Manual:
- On the provider's test account, refund half an order → the order shows "partially refunded" and the provider shows the refund.

## Log
````

The planner also adds D012 to DECISIONS as `proposed (P07)` and commits both as `P07 Plan`. After the user says "approve P07", a `P07 Approve` commit sets `Approved: 2026-11-12 all` and the ROADMAP row to `approved`, and the agent starts building T01 immediately in the same turn.

### What the planner left to the builder

- the refund module's internals: helper names, the lock helper, how the amount is parsed;
- the migration's columns beyond the seam, its indexes, and the status values;
- the UI component structure and its copy;
- test inputs, fakes, and patch targets.

### A task commit

```
P07-T02 Add the refund endpoint

The amount check runs inside the order lock, so two staff refunding at
once can't both pass C1.

Check: pnpm vitest run tests/refunds.test.ts → 14 passed
Choices: amount parsed in the route schema; reused `withTx` from src/db
Follow-up: `src/admin/format.ts` has a second cents formatter (outside Touches)
```

### The Log after review and close

```markdown
### P07-T02 · cleared · 2026-11-13
Checkpoint: lock and timeout handling match the Design.

### Ready for review · 2026-11-14
Full check → pass. Auto acceptance → pass. Docs check → 0 errors.
Phase diff: `src/payments/refunds.ts` grew to 410 lines, one responsibility (refund rules), left whole.

### Review 1 · 2026-11-14
- `src/staff/orders/refund.tsx` `RefundForm` — a 422 leaves the button spinning — show the error state → P07-T04
- `src/payments/refunds.ts` `fmtRefund` — duplicates `formatMoney` in `src/lib/money.ts` — use the owner → fixed
- no CSV export of refunds — new scope → backlog

### Outcome · 2026-11-15
Delivered: staff refunds, full and partial.
Specs: checkout R6 changed, R9 added.
Fix: P07-T04
Manual: pending: half refund on the provider's test account
Backlog: +2
```

- **Commits:** the review was its own commit (`P07 Review 1`), by a fresh session that didn't build the phase. That reviewer fixed `P07-T04` in its own commit (`P07-T04 Fix review findings` with regression tests and checks) and closed immediately—no second `Ready for review` and no `Review 2`.
- **Specs:** `checkout` R6 was rewritten and R9 added for the idempotency rule. The sequence diagram replaced the old flow. C3–C5 stayed in the plan, because their tests enforce them.
- **Next:** the next phase that touches checkout cites `checkout R6`, and never reads P07.
- **Manual check:** when the user runs it, a `### Manual · <date>` entry and a `P07 Done` commit finish the phase.

## A fix plan (about 150 words)

````markdown
# P08 Late check-ins on the calendar

Format: 5
Kind: fix
Approved: pending
Depends on: P03

## Goal
A check-in made late in the evening shows on that day in the calendar.

## Bug
Repro:
1. Check in at 23:30 local time, then open the habit page.
Expected: today's cell is checked.
Actual: tomorrow's cell is checked until midnight UTC.
Cause: unknown — diagnose within `src/streaks.ts`; collect the day string each step produces.

## Requirements
C1. [streaks R2] The calendar marks the check-in's own local day, at any hour.
streaks R1 keeps holding.

## Tasks
- [ ] P08-T01 Mark late check-ins on their own day
  Done when: C1 holds in a 23:30-local test that fails before the fix.

## Acceptance
Auto:
- `pnpm vitest run tests/streaks.test.ts` → pass

## Log
````

There is no Design section, because no contract changes. The light review reads the one commit and closes.
