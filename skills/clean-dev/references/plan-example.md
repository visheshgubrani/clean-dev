# Plan examples

These show how much a plan says. The checkout spec already has:

```markdown
- R2 An order is captured at most once; a repeated capture returns the first result.
- R6 Captured orders can't change; staff cancel them instead.
```

## A phase

````markdown
# P07 Refunds

Format: 6
Kind: feature
Approved: pending
Depends on: P05
Read: checkout R2 R6, D012, I02

## Goal
Staff refund a captured order, in full or in part, from the order page.

In: staff refunds through the payment provider.
Out: store credit, buyer-initiated refunds, refund reasons.

## Requirements
C1. [checkout R6] Staff may refund a captured order; refunds never exceed captured minus earlier refunds → 422 `refund_exceeds_capture`.
C2. [checkout new] A repeated `Idempotency-Key` returns the first refund and moves no money.
C3. Of two concurrent refunds that together exceed the limit, exactly one succeeds; the other gets 422.
C4. Orders captured before this phase are refundable, with no backfill.
C5. A provider timeout leaves the refund `pending`, and the reconcile job settles it.
C6. The order page and the daily sales export both show the amount after refunds.
checkout R2 keeps holding.

## Design
`openapi.yaml`: add `POST /orders/{id}/refunds` → 201 `Refund` | 404 | 409 `order_not_captured` | 422
Migration: add `refunds(order_id fk, amount_cents > 0, status, idempotency_key unique)`
Owners: refund rules → `src/payments/refunds.ts` (new); money math stays in `src/lib/money.ts`.

| Question | Decision | Rejected | Why |
| --- | --- | --- | --- |
| C3 concurrency | Lock the order row, in I02's order | Optimistic retry | The provider call can't be repeated safely |
| Timeout | `pending` plus the reconcile job (D012) | Retry at once | A retry after a timeout could refund twice |

## Tasks
- [ ] P07-T01 Split capture out of the order service
  Done when: no behavior changes and the existing tests pass; `orders.ts` is 612 lines and refunds would add a second responsibility.
- [ ] P07-T02 Store refunds
  Done when: C4 holds against rows of the old shape.
- [ ] P07-T03 Add the refund endpoint
  Done when: C1–C3 and C5 hold, with a two-request race test and a provider-timeout test.
- [ ] P07-T04 Show refunds on the order page and export
  Done when: C6 holds; loading, error, and partly refunded states render.

## Acceptance
Auto:
- `pnpm test` → pass
Manual:
- Refund half an order on the provider's test account → the provider's dashboard shows it

## Log
````

**Left to the builder:** helper names, how the amount is parsed, indexes, component structure, copy, and fakes.

**At Close:** R6 is rewritten, C2 becomes R9, and C3–C6 stay in the plan because their tests enforce them. The manual step goes on ROADMAP's To check list. The next phase cites `checkout R6 R9` and never opens P07.

## A fix

````markdown
# P08 Late check-ins on the calendar

Format: 6
Kind: fix
Approved: pending
Depends on: P03
Read: streaks R1 R2

## Goal
A late check-in shows on its own day.

## Bug
Repro:
1. In New York, check in at 23:30, then open the habit page.
Expected: today's cell is checked.
Actual: tomorrow's cell is checked.
Cause: `src/routes.ts` `today` — takes the day from UTC; printing it at 23:30 gives the next date.

## Requirements
C1. [streaks R2] The calendar marks the check-in's own local day, at any hour. The API takes the client's day.
streaks R1 keeps holding.

## Design
`openapi.yaml`: `POST /habits/{id}/checkins` takes `day: YYYY-MM-DD`; without it → 400 `invalid_day`

## Tasks
- [ ] P08-T01 Mark late check-ins on their own day
  Done when: C1 holds in a 23:30 test that fails before the fix.

## Acceptance
Auto:
- `pnpm vitest run tests/streaks.test.ts` → pass

## Log
````
