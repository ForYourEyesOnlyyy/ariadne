# The change note

One file replaces spec and plan. You write it at the path `watch start` printed as `Note:`, which is `docs/changes/<date>-<slug>.md` unless the project set `notes: off`. It is committed once approved, and it stays in the repository as the reason this change was built the way it was.

If the change spans code you do not know, dispatch one scout first (`prompts/scout.md`) with the question and the paths, and write the note from its map.

## Format

    # <Change>

    Request: <the user's words, short>
    Prior work: <entry ids consulted; which are overridden, with the user's agreement>

    ## Decisions
    D-1: <decision> (user)
    D-2: <decision> (my call)   entry: <area>
    D-3: <decision> (assumed)

    ## Proposed entries
    ### <area>-new: <decision in one sentence> (YYYY-MM-DD)
    What: …
    Why: …
    Rejected: …
    Source: [<date>-<slug>](<link to this note, relative to the area file>)

    ## Discretion
    <what the builder may settle>

    ## Deferred
    <ideas that came up and are out of scope>

    ## Acceptance
    A-1: <an outcome someone could observe>

    ## Tasks

    Waves: 1 (T1, T2), 2 (T3, design-review: yes)

    ### T1: <name>   wave: 1   risk: normal   covers: D-1, A-1
    Files: <paths this task owns, comma-separated>
    Read first: <paths and entry ids the executor must read>
    Produces: <exact signatures, routes, names, inline in backticks>
    Consumes: <the same, for what it uses from earlier tasks>
    Do: <directive prose: what to build, edge behaviour, what to leave alone>
    Check: <a command, and the output that means it passed>
    Done: <condition>

    ## Outcome
    Built: <what was built, and where it went against the plan, by task id>
    Rulings: <the `Ruling:` lines from the ledger, or none>
    Verified: <per wave: passed, fix rounds, findings left as INFO>
    Final review: <its result, or skipped (one wave)>

## Rules

- **No code.** No fenced code inside a task. Signatures go inline in backticks; behaviour is prose. The executor writes the code once.
- **Decisions** say who made them: `(user)`, `(my call)` or `(assumed)`.
- **Proposed entries.** Mark a decision `entry: <area>` only if it passes the gate: hard to reverse, surprising without context, a real trade-off. Write its text under Proposed entries in the record's format. An agreed override appears here too, with what moves. Most notes propose none; then leave the section out. The user approves these with the note.
- **Acceptance** lines are observable outcomes, not activities.
- **Every D and A is covered** by at least one task's `covers:`.
- **Contracts.** `Produces` and `Consumes` carry exact names and signatures. Two tasks that meet at an interface must state it identically.
- **A task** is what one executor can finish in one sitting: usually five files or fewer, with one automated check.
- **Waves.** Tasks in a wave have no dependency on each other and no file in common. A task that consumes goes at least one wave after the task that produces. Within a wave each file has exactly one owner.
- **`risk: risky`** when a task changes an interface used outside the task, a persistence schema, security-relevant code or concurrency. Otherwise `normal`.
- **`design-review: yes`** on a wave in which a task changes a public interface.
- Tags may be raised during execution, never lowered.
- **Outcome** is written at Record, not before; leave the section out until then. It says what happened, not what was planned: a task built differently from its Do line names how and why. Keep it under fifteen lines.
- **Proposed entries** link `Source:` to this note when it is committed. With `notes: off`, link the branch or PR.
- **Once merged, the note is history.** Never edit it from a later change.

## Lint

Run `python3 SKILL/scripts/note-lint <note>` and fix every ERROR. Consider each WARNING. Then go to Check.
