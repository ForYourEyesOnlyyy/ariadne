# Light mode

The smallest changes: at most two source files and about 20 changed lines, not counting tests, and never security-relevant code, concurrency or stored data, however short the edit (Mode, in `SKILL.md`).

Ariadne steps aside except for the record. There is no brief, run folder, ledger, progress page or change note, and no agents. You build it yourself, straight away.

1. Do steps 1, 2 and 4 of Prior work by the files you will edit, without printing their lines. The area hook still holds the first edit in an area you have not read: read what it prints.
2. Make the change. Add or update tests for it.
3. Run the tests that cover the files you touched, not the whole suite. If one fails and the fix stays within the light limits, fix it and run them again.
4. Keep the record true. If the change makes an In force entry's text wrong without dropping its rule (a limit, a name, a path, a narrower scope), update that entry so it is true again, as the record's `README.md` says, in the same commit as the code. If the change would reverse an entry, repeat a dropped one or adopt a `Rejected:` alternative, it is a conflict: stop and send the conflict message (Conflicts, in `SKILL.md`). An agreed override continues in quick mode, or full by size. If the change makes a new decision worth an entry (Record, in `SKILL.md`), propose it in your reply and write it only on "yes".
5. Commit on a branch. On the project's main branch, create one first, named by the project's conventions; stay on main only when the project's instructions say, or its recent commits show, that work goes straight there. Do not push or merge unless asked.
6. Append the run log line (`SKILL.md`) and reply with one line: what changed, the tests run, and the record, ending with `updated <id> in <area file>` or `no decision affected`:

       Light: retry limit 3 → 5 in billing/retry.py; tests/test_retry.py passed; updated billing-4 in billing.md

**Stepping up.** The moment the change goes past two source files or about 20 lines, reaches security-relevant code, concurrency or stored data, or a failing test cannot be fixed within that, stop. Leave what you changed uncommitted, print `Mode: quick (outgrew light: <why>)`, open the run (Progress, in `SKILL.md`), and send the quick brief, whose Plan starts from the files already changed. From there it is a quick run, or full by size.

A light edit can move an older run that is still waiting on its brief, because the page follows the last run. When the user answered that brief with this new request instead, mark the old run `done` before the first edit.
