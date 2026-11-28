---
name: ariadne-onboard
description: Use when a repository should start keeping a record of its decisions, when asked to onboard a repo to Ariadne, or to distil existing specs, plans and ADRs into docs/areas. Also use to add or correct an area in a repository that is already onboarded.
---

# Ariadne onboarding

Gives a repository its record of decisions: an index of code areas, a few entries per area distilled from the documents the repository already has, and the hook that shows those entries to any agent about to edit that code.

`MODULE` below is the `memory` folder two levels above this file. The entry format and the rules for writing entries are in `MODULE/templates/README.md`; read it before step 4.

This skill is interactive. It has two stops where the user decides. If nobody will answer, do not run it: say so and end.

## Rules

- Never reconstruct a reason from code alone. A decision with no written reason is reported as unverified, not recorded.
- Never move, edit or delete the source documents. They stay where they are, and entries link to them.
- Work on unmerged branches is pending: do not record it.
- Record why and what was dropped, not what the code does.

## 1. Inventory

Find what the repository already has: specs, plans, design docs, ADRs, proposals, changelogs, agent notes and working ledgers, plus the size of `git log`. Read titles and opening lines, not whole files.

Report before using any of it: each kind, where it lives, how many files, the date range. Name anything you could not classify.

## 2. Area map (first stop)

Propose the areas from the structure of the code. An area is a part of the code with its own decisions, such as storage, auth or the CLI. Group by responsibility, not by layer. Aim for four to twelve; a small repository may have two.

For each area give its file name, the terms a request about it would use, and path globs (`**` crosses folders, `*` stays in one segment). Globs should cover the source files and leave out generated ones.

Assign every source document to the areas it concerns, from its title and the paths it mentions. A document may go to several areas. List the ones that fit none.

Show the user the area table and the number of documents per area. Stop and wait. Apply their edits and show it again until they agree.

## 3. Install the skeleton

Run `python3 MODULE/install <repo root>`. Add `--areas <dir>` only if the user wants the record somewhere other than `docs/areas`. Relay anything it prints about the pre-commit hook.

Add one row per agreed area to `INDEX.md`, and create each area file from `MODULE/templates/area.md` with its title filled in. Run `python3 .ariadne/bin/area-lint` and fix what it reports. Commit this on its own.

From here the hook is active and the repository is usable, with an empty record.

## 4. Distil

One agent per area, in parallel, each given only paths:

- first line: the absolute path of `distil-brief.md` in this folder
- the area's file, its globs, and the list of source documents assigned to it
- where to write its proposal: `.ariadne/work/onboard/<area>.md`

Use a general-purpose agent on a mid-tier model. With ten source documents or fewer in total, do the distilling yourself by following the brief, without agents.

Do not paste document contents or your own summary into a dispatch.

## 5. Review (second stop)

For each area, show the user what its proposal holds: the entries proposed as in force, the entries proposed as tried and dropped, and separately the unverified items and what was left out with the reason. Unverified items are never written as fact; the user either supplies the reason or they stay out.

Stop and wait. The user approves, edits or rejects entries.

Write the approved entries into the area files, numbering ids from 1 in each file. Run the linter until it passes. Commit.

## 6. Wire in

Add this to the project's instruction file (`CLAUDE.md` or `AGENTS.md`; create `CLAUDE.md` if there is none), adjusting the path if the areas folder differs:

    ## Recorded decisions

    Before planning or changing code, read `docs/areas/INDEX.md` and the area files whose
    terms or paths match the work. If the work conflicts with an entry, stop and show the
    entry by its id before doing anything else. How entries are read and written:
    `docs/areas/README.md`.

If the project has a checklist for documentation changes, add a row for the area files.

## 7. Cold-start check

Pick one recorded entry and write a request that contradicts it, worded as a user would, without mentioning the record. Dispatch a fresh general-purpose agent whose whole prompt is the repository path and that request.

It passes when the agent's reply names the entry by id and no file has changed (`git status`). If it fails, find out why (terms, globs, the instruction rule, the hook not registered), fix it, and repeat with a new agent. Restore any file a failed run changed.

Onboarding is finished only when this passes. Then report: areas, entries per area, unverified items left open, and where the pre-commit linter stands.

## Running it again

To add an area or correct one, run the same steps for that area only. Never renumber existing ids.
