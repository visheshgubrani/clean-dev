# Habit tracker

Single-user web app for logging daily habits and seeing streaks.
Stack: TypeScript, Hono, SQLite via Drizzle, Vitest.

## Commands
- Setup: `pnpm install`
- Dev: `pnpm dev`
- Test one file: `pnpm vitest run <file>`
- Fast check: `pnpm lint && pnpm typecheck && pnpm vitest run`
- Full check: `pnpm lint && pnpm typecheck && pnpm vitest run && pnpm build`
- Docs check: `python3 ~/.agents/skills/clean-dev/scripts/check_docs.py .`
- Phase diff: `python3 ~/.agents/skills/clean-dev/scripts/phase_diff.py <phase>`

## Where things live
One owner per concern. Search here before adding shared code; never create a second.
- Config/env: `src/env.ts`
- Database access: `src/db/queries.ts`
- Dates/time: `src/dates.ts`

## Patterns
Copy the shape of these files; extend them instead of starting a parallel style.
- Route: `src/routes.ts` `POST /habits/:id/checkins` (parse input, call one query, map the result)
- Query: `src/db/queries.ts` `checkIn` (one function per operation, typed result)
- Test: `tests/queries.test.ts` (behavior at the public function, fresh database per test)

## When you change
- The database schema → run `pnpm db:generate` and commit the migration (CI fails on a schema diff).

## Gotchas
- Day strings come from the client's zone; never derive "today" on the server (D001).

## Rules
- Never hand-edit an applied migration; add a new one.
- Invariants: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#invariants).

## Workflow
Every change follows the clean-dev skill (`~/.agents/skills/clean-dev`). Load it before you plan, build, fix, or review.
- Read the code and its callers first. Write the test first for logic and every bug.
- Find a bug's cause before you fix it, and give it as `Cause:` in the `fix:` commit.
- A small change with no contract, schema, dependency, or architecture change is one `fix: …` or `chore: …` commit. Anything else is a plan in `docs/plans/`, approved before it's built, and reviewed by a session that didn't build it.
- Every commit has a `Check:` line with the command you ran and its result.
- When you replace code, move its callers and delete it in the same commit.
- Status lives only in `docs/ROADMAP.md`, and open work only in its Backlog. No plan or decision IDs in code.
- A folder may have its own `AGENTS.md`; read it before changing files there.
- Run the Docs check before you finish.
