# Code

Read this before you write code, and again when you review it. The aim is code that a colleague could change next year without asking you anything. The "seen" lines come from real projects built this way.

## Make the change easy, then make the easy change

Look at where your change will land. If it would add any of these, reshape first, with the tests green and no change in behavior:

- a third copy of something;
- one more parameter on a list that is already long (about 5);
- another branch in a function past ~80 lines;
- a second responsibility in a file past ~400 lines.

The numbers are prompts, not caps. A long table or a flat list of cases can stay whole; say so. *Seen: a selector that arrived at 319 lines and grew to 407, one reasonable branch at a time.*

## Add structure only when it earns its place

Go up one step when its condition is true now, not later:

1. **Inline code.** The default.
2. **A function in the same file,** when the code needs a name or appears twice.
3. **A function in the module that owns the concern,** when a second file needs it.
4. **A new shared module,** when no module owns it yet.
5. **An interface or registry,** when a second real implementation exists. A test fake counts.
6. **A package or service,** when something outside this app uses it.

Build nothing for later: no unused options, stubs, or folders. A new dependency needs approval, so first ask whether 30 lines would do.

## Functions read as steps

```python
def run_backtest(request, market):
    sessions = load_sessions(market, request.period)
    trades = simulate(sessions, request.strategy)
    return summarize(trades, request.costs)
```

- **One level of detail.** A function either tells the story or does one step of it. If you want a comment to title a block, that block is a function.
- **Group values that travel together** into one named object (`ExitPolicy`, not eight arguments).
- **Keep decisions pure.** Rules and calculations take data and return data. The database, network, clock, and files stay at the edges, and routes, commands, and screens parse, call one function, and show the result.
- **Name things** in the words the user and the glossary use.

## Leave one version of everything

- **Search before you add.** Grep for the concept, not only your name for it, and extend the module that owns it.
- **Extracting a helper includes moving its old callers.** Otherwise you've added a copy. *Seen: one AI pre-flight check in four places, and three versions of the same session handling.*
- **A new option reaches every flow that needs it.** List the callers and the parallel flows (live, backtest, report, preview). Pass it through each, or say why one doesn't need it.
- **Replacing means deleting,** in the same task: the old path, its flag, its tests and mocks, and code that only tests still call.
- **No aliases, re-exports, or layers that only forward.** Update the imports.
- **Export only what another file imports.**

## Trust the inside, check the edges

- **Validate once, where data enters:** env, requests, external APIs, model output, files. Use the project's schema library, and trust the types after that.
- **Production dependencies are required parameters.** A real client, clock, or database hidden in a default value is one a test can forget and a caller can't see. Never make one nullable just so a test can leave it out.
- **Handle an error where something can be done about it.** Otherwise let it rise. Never swallow one, and add an error class only when a caller catches it.
- **Read the environment only in the config module.** Add a setting when the user needs to change that value, not before.
- **One data-access layer, and imports that flow one way,** with a test or lint rule that enforces the direction.

## Comments say why

Explain a reason, a constraint, or a surprise. Don't narrate the code, and don't cite plans, tasks, or decisions: `// The provider rejects amounts under 50 cents`, not `// per D012`.

## Tests

- **Test behavior through the public function or endpoint,** one behavior per test, with a name that states it. Use a table for variants.
- **Cover the failures the requirements name,** not only the happy path.
- **See each new test fail for the reason you expect.** One that has never failed proves nothing.
- **Build test data and fakes in one shared place,** so a new required field changes one file. *Seen: production dependencies made nullable so that old test setups would keep working.*
- **Assert what matters to a caller:** results, stored state, what was sent. Not class names, UI copy, call order, or file layout.
- **Wait on a condition with a deadline,** never a sleep. Pass the clock in.
- **Keep tests that need real services out of the Fast check.**

## Reread the diff

Before you commit, read it as the person who has to change it next. What would they ask? What could go? Would they find the two places that must stay in step? Fix that now, while it's cheap.
