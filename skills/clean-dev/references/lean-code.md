# Lean code

Simple code is the cheapest code to plan, build, review, and change. These are the long forms of the ten rules in SKILL.md, and each comes from a pattern that kept recurring in apps built with this workflow. `scripts/phase_diff.py` flags the mechanical ones: names and bodies that duplicate existing code, growing files, large diffs, and IDs in code. Builders apply the rules to every internal choice, planners when placing owners and seams, and reviewers to every diff.

## The complexity ladder

Move up one step only when its condition is true now. Builders take steps 1–4 themselves, recording step 4 in `Choices:` and adding the new module to AGENTS.md owners. Steps 5–6, or any step that changes a seam, need a row in the plan's Choices table.

1. **Inline code.** The default.
2. **A private function** in the same file, once the code needs a name or appears twice.
3. **A function in the owning module,** when a second file needs it.
4. **A shared module,** when a second module would otherwise copy it.
5. **An interface, base class, or registry,** once a second real implementation exists. A test fake counts.
6. **A package or service,** only for a separate deploy target or an outside consumer.

## Rules

### 1. One owner per concern

AGENTS.md "Where things live" names one module per cross-cutting concern. Use it, and add missing helpers to it.

- *Seen:*
  - a sha256 token hash written 7 times under 4 names (`hash`, `tokenHash`, `hashToken`, `Hash`);
  - canonical JSON written 8 times, in an app whose owner list didn't name serialization;
  - three money formatters with different rounding.
- **Do:** search the owners and `grep -rn "<concept>"` before adding a helper. A second copy inside your scope moves to the owner, with every caller updated. Outside your scope, add a `Follow-up:`. The Phase diff compares function bodies, so a renamed copy still shows up.

### 2. Size is a prompt, not a cap

A file crossing ~400 lines, or a function past ~80, is a reason to ask whether it holds a second responsibility. Generated, vendored, data, lock, and migration files don't count.

- *Seen:*
  - an engine file flagged in every phase while it grew from 344 to 1,224 lines;
  - under a hard cap, a file compressed to 393 lines that got harder to read and no simpler.
- **Do:**
  - Split along the responsibility before adding one, as a no-behavior-change step.
  - Put a new responsibility in a new module.
  - Never reformat to fit a number. The Phase diff flags growth past 400, not mere size.

### 3. Variants share one core; old paths die

- *Seen:* a second experiment pipeline with seven copied private functions; v1 and v2 pipelines kept alive behind a flag.
- **Do:** pass the differences in as data or a small parameter. The phase that replaces a path deletes it, along with its flag and tests.

### 4. No shims, aliases, or pass-through layers

- *Seen:*
  - old modules kept as two-line re-exports after a move;
  - a store wrapper of 36 one-line methods forwarding to repositories, so each operation was defined three times.
- **Do:** update every import in the same task. A layer must decide, translate, or enforce something, or it goes. Shims are for published packages only.

### 5. Validate at trust boundaries only

The trust boundaries are env, request input, external API responses, model output, and files from disk. Parse each one once with the project's schema library, then trust the types.

- *Seen:* 55 hand-written guards re-checking the app's own responses, and 28–30 custom error classes per app.
- **Do:** use one schema per boundary, with the type inferred from it. Add a custom error class only when some caller catches it.

### 6. No interface before two implementations

- *Seen:*
  - an abstract broker base class with one broker;
  - six store and history protocols, each with one implementation and no fake.
- **Seen, good:** a browser-driver interface with Playwright and a test fake.
- **Do:** write the concrete code. Introduce the seam in the task that adds the second implementation.

### 7. Export only what is imported; delete dead code; no scaffolding

- *Seen:* about 1,000 lines of unused components; public functions used only by tests, waiting for a later phase.
- **Do:**
  - Keep a symbol private until another file imports it.
  - The task that makes code unused deletes it.
  - Never add folders, stubs, flags, or config for later phases.

### 8. Comments explain why

- *Seen:* 573 source lines citing phases, tasks, decisions, and bug-hunt findings; one cited the wrong decision.
- **Do:** state the reason, constraint, or invariant in plain words. The commit carries the task ID.

### 9. One data-access layer; thin edges

- *Seen, good:* no file outside `lib/db` imports the ORM, and routes stay under 120 lines.
- *Seen, bad:* 50 files import the ORM, and routes run 600–1,000 lines.
- **Do:** queries live in the data-access module. Routes, handlers, CLI commands, and components parse input, call one function, and map the result.

### 10. Pure core, I/O at the edges, one-way imports

- *Seen, good:* fill, cost, and metric calculations as pure modules tested directly, with an import test that fails when the core imports an adapter.
- **Do:** decisions and calculations take data and return data. Network, database, filesystem, and clock access sit in thin adapters, and the import direction has a check.

## Tests

- **Test behavior** at the public function or endpoint, not the implementation.
- **Each failure case in the requirements gets a test,** and every bug fix starts with a failing one.
- **Fakes:** one shared fake per external boundary, and no mocking library beyond the language's built-ins.
- **Wait on conditions with a deadline,** never a sleep or a fixed poll.
- **Assert contracts, not incidental state.**
  - *Seen:* five flaky end-to-end fixes, caused by walking a data directory, 20 ms polling, delivery order, and changed UI copy.
- **Keep fast tests apart from tests that need real services,** so the Fast check stays fast. Exit tests that outlive their phase are named by behavior.

## Dependencies and config

- **A new dependency** needs approval through a Choices row that names the current need, with "write ~30 lines ourselves" among the alternatives. Builders block rather than add one.
- **Read the environment in the config owner only.**
- **Add a config option only when the user needs to change that value now.**
