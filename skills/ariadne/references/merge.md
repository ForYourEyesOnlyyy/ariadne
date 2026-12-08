# Merging the record

Read this when a merge or rebase touches the areas folder, and before any branch that changed the record merges into the shared branch. The shared branch is the one the record lives on: the baseline onboarding chose (`develop`, `main`).

The record is the team's memory of why. A merge must never lose a teammate's entry, and must never settle a disagreement between two entries by itself.

## When git stops on a conflict

1. Resolve the code first, the usual way. Leave the areas folder for last.
2. From the repository root run:

       python3 .ariadne/bin/area-merge --shared <shared branch>

   It merges `INDEX.md` and each area file entry by entry and stages what it resolves:
   - an entry changed on one side only takes that side, a move between sections included;
   - two new entries that took the same id both stay: the one already on the shared branch keeps the id, the other takes the next free number, and the references its own side wrote follow it;
   - an index row changed on both sides keeps both sides' terms and globs, less any a side removed.
3. For every `RENUMBERED` line, run the `git grep` it prints and fix what the renumbered side wrote elsewhere: a `Related:` in another area file, a code comment, a PR description. Its commit messages stay as they are.
4. For every `CONFLICT` line, ask a person (below). Do not pick a side yourself.
5. Run `python3 .ariadne/bin/area-lint` and fix what it reports. A merge can leave a glob that matches nothing after the code moved: the glob follows the code.
6. Finish the merge or `git rebase --continue`. In a rebase, run `area-merge` again at each stop; it carries earlier renumberings into the later commits.

If `.ariadne/bin/area-merge` is missing (a record installed before it existed), run it from the skill's clone: `python3 <clone>/memory/area-merge`.

## Renumbering

Ids are never renumbered, with one exception: an entry that has not reached the shared branch yet. Nobody outside the branch can have cited it. Once an entry is on the shared branch its id is fixed, so the branch that merges second renumbers its own.

## A real conflict

Two sides changed the same entry in different ways, or one side removed an entry. Each is a decision. Send this and wait, one block per entry:

    Record conflict in billing.md: billing-4
    On develop (Anna, PR 41): narrowed What to refunds over 30 days
    On this branch: moved billing-4 to Tried and dropped, because <its Dropped because>
    Options:
    1. Keep develop's version, and add this branch's change as a new entry: <its text> (recommended)
    2. Keep this branch's version: <what develop's change loses>
    3. Combine: <the merged text>

Name who made each change and where, from `git log -1 --format='%an %s' <side> -- <file>`. Recommend the option that loses neither side's reason; usually that is a new entry with `Related:` to the old, by the README's three ways of changing an entry.

The answer goes in as written. Then run `area-merge` again for the rest of the file.

A removed entry is never accepted as a removal. Put it back, and if the removing side meant to retire it, move it under Tried and dropped with a `Dropped because:` the person confirms.

When nobody will answer, finish the code merge only if the shared branch's version of each conflicted entry can stand: keep it, leave this branch's version out, and list it in the report with its full text as a proposed record change. Do not push a merge that drops either side's text without saying so in the report.

## A clean merge can still be wrong

Git merges different lines without asking. After every merge that touched the areas folder, run the linter, even if git did not stop. It finds an id used twice and a `Related:` or `Supersedes:` that points nowhere.

Git cannot see a contradiction: develop recorded "refunds go through the ledger" while this branch's code pays refunds directly. Before a branch merges into the shared branch, check its changed files against the entries of their areas, as Prior work does, and treat a contradiction as a conflict (`SKILL.md`, Conflicts).

## Branches made before the record

A branch cut before the record existed has none of it, and its own decisions are not in it. When it merges the shared branch in, or merges into it, its own changes need a sync: the `ariadne-onboard` skill's "Syncing a branch" section. Check with:

    python3 .ariadne/bin/area-sync --onto <shared branch>

Its second line says whether the branch split before the record.
