# How this record works

This folder records why the code is the way it is: decisions that are in force, and approaches that were tried and dropped. It does not describe what the code does.

## Reading

`INDEX.md` maps each area to the paths it covers (`**` crosses folders, `*` stays in one segment, a glob starting with `!` takes paths back out). A file may fall in more than one area; read each of them. An area has at most 15 globs. Before changing code under those paths, read the area's file. Follow a `Related:` id into another area file once, and no further. A `Source:` link into `docs/changes` leads to the change note that made the decision; read it when you need the full reasoning, and follow nothing from there. Change notes are history: read them only through such a link, and never edit one from a later change.

A change conflicts with the record when it repeats something under "Tried and dropped", reverses something under "In force", or adopts an alternative an entry lists as `Rejected:`. On a conflict, stop before changing any file. Show the entry by id with its recorded reason, say what conflicts, offer the choices with a recommendation, and wait. Going against an entry needs the user's agreement to that entry, named by id.

## Writing

Add an entry only when the decision is hard to reverse, would surprise a reader without context, and came from a real trade-off. Most changes add none. Propose the entry to the user before writing it.

An entry under `## In force`:

    ### <area>-<n>: <the decision in one sentence> (YYYY-MM-DD)
    What: <what holds>
    Why: <the reason>
    Rejected: <each alternative, with its reason>
    Related: <ids>
    Source: <link to the spec, plan, change note or PR it came from, or `commit <hash>` where the reason is written>

An entry under `## Tried and dropped`:

    ### <area>-<n>: <the approach> (dropped YYYY-MM-DD)
    Tried: <what was tried>
    Dropped because: <the reason>
    Retry only if: <what would have to change>
    Source: <link>

Under In force goes what holds today, including a choice not to do something that was never built: write what holds, and put the unbuilt alternative under `Rejected:`. Under Tried and dropped goes only what was built or seriously attempted and then removed.

`<n>` is the next unused number in that file. Ids are never reused or renumbered. An entry is at most 8 lines. `What`, `Why` and `Source` are required in force; `Tried` (or the original `What`), `Dropped because` and `Source` are required when dropped. Write `Retry only if:` only when the condition is known; never invent one.

## Changing an entry

Nothing is deleted, and nothing is edited to say the opposite.

- Replaced entirely: add the successor under In force with `Supersedes: <old id>`. Move the old entry under Tried and dropped with its id, its original lines, and a `Dropped because:` line.
- Still holds for part of the code: narrow the old entry's `What:`, add the new entry, and give each a `Related:` to the other.
- A dropped approach retried and kept: add a new entry under In force with `Supersedes: <dropped id>`, saying which `Retry only if` condition now holds. Add `Retried as: <new id>` to the dropped entry.

To add an area, add a row to `INDEX.md` and a file with the two headings.

## Merging

A merge never loses an entry and never settles two different versions of one entry by itself. When git stops on a conflict in this folder, run `python3 .ariadne/bin/area-merge --shared <the branch this record lives on>`. It keeps both sides' entries and gives the next free number to a new entry that took an id the shared branch already uses. An id on the shared branch never changes. It prints what is left for a person: an entry both sides changed, or one a side removed. Run the linter after every merge that touched this folder, even a clean one.

The linter checks all of this at commit and says what to fix.
