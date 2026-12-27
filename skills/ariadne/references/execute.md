# Execute

One wave at a time. Read the ledger and `git log` before every dispatch.

## Before the first wave

You are on the feature branch since the note was committed. With `notes: off` nothing is committed yet, so get on one now, by the rule in Quick mode's step 5 (`SKILL.md`). Record the branch and the commit it is on now in the ledger: `base: <sha>`.

## A wave

1. Note the wave's starting commit in the ledger: `wave <n> base: <sha>`.
2. A wave with one task runs on the feature branch itself, in the main checkout. A wave with several tasks gives each its own worktree:

       git worktree add .ariadne/work/<slug>/wt/T1 -b ariadne/<slug>/T1

3. Dispatch one `ariadne-executor` per task, all in one message so they run in parallel:

       <absolute path of SKILL/prompts/executor.md>
       note: <absolute path of note.md>
       task: T1
       workdir: <absolute path of the worktree, or of the repository>
       report: <absolute path of .ariadne/work/<slug>/T1-report.md>

4. Append each dispatch to the ledger, then each reply:
   - `DONE`: ready to merge.
   - `DONE_WITH_CONCERNS`: read the concerns in the report. Decide, and write a `Ruling:` line.
   - `NEEDS_CONTEXT`: answer with paths, to the same agent if it can be continued, otherwise in a new dispatch that adds `context: <paths>`.
   - `BLOCKED`: the note is wrong or incomplete. Fix the note, write a `Ruling:`, run `note-lint`, dispatch again. If the fix changes a decision the user made, ask the user.
5. Merge each task branch into the feature branch with `git merge --no-ff`. A merge conflict means two tasks shared a file: resolve it, and write a `Ruling:` naming the file's owner.
6. Run the project's whole test suite on the feature branch. If it fails, dispatch one executor with `findings: <path of a file holding the failure output>` in place of `task:`.
7. Remove the wave's worktrees and task branches: `git worktree remove`, `git branch -d`.
8. Go to Verify for this wave. The next wave starts only after it passes.

If a task turns out to touch an interface, a schema, security or concurrency that its tag did not expect, raise its tag in the note and write a `Ruling:`.
