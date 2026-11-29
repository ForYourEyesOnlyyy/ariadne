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
- Record why and what was dropped, not what the code does.
- Count with commands (`git ls-files <folder> | wc -l`, `grep -c '^### ' <file>`), never by eye or by adding up in your head.

## 1. Inventory and baseline

**Baseline.** Find the branch that holds merged work: the remote's default branch, or the integration branch if the project uses one (`develop` and the like). If more than one candidate exists, ask the user which. Everything below reads the code and the documents as they are on the baseline. A document or change that exists only ahead of it is pending: list it, and do not distil it.

**Sources.** A source is any document that states a decision together with its reason: specs, design docs, ADRs, proposals, handbook pages, READMEs. Plans are sources too, but only for what they say about alternatives, deviations and dropped approaches, not for their steps. Changelogs, commit messages and code comments are not sources by themselves; they can support an entry that a source document also supports.

Report before using any of it: each kind of source, where it lives, how many files (counted by command), the date range, the baseline, and what is pending. Read titles and opening lines only.

## 2. Area map (first stop)

Propose the areas from the structure of the code. An area is a part of the code with its own decisions, such as storage, auth or the CLI. Group by responsibility, not by layer. Aim for four to twelve; a small repository may have two.

For each area give its file name, the terms a request about it would use, and its path globs:

- `**` crosses folders, `*` stays in one segment, and a glob starting with `!` takes paths back out. Use `!` for generated files.
- A source file belongs to the area that would have to change if its behaviour changed. Tests go with the code they test.
- Prefer whole folders. A file in two areas is allowed only where two areas really share it.
- Every source file is in an area, or is left out on purpose.

Write the proposed rows to a draft index file outside the repository's tracked files, in the layout of `MODULE/templates/INDEX.md`, and from the repository root run `python3 MODULE/area-lint --coverage --index <draft>`. Fix what it shows: files in no area, and files in more than one.

Give every source document exactly one home: the area whose code it mostly decides. A document that also bears on a second area is noted there by name, not distilled twice.

Show the user: the area table, the coverage summary, and under each area the names of the documents assigned to it. Stop and wait. Apply their edits and show it again until they agree.

## 3. Install the skeleton

Run `python3 MODULE/install <repo root>`. Add `--areas <dir>` only if the user wants the record somewhere other than `docs/areas`.

Act on every line it prints that starts with `ACTION` (for example, adding the linter to `.pre-commit-config.yaml`), and relay every `NOTE` to the user.

Add one row per agreed area to `INDEX.md`, and create each area file from `MODULE/templates/area.md` with its title filled in. Run `python3 .ariadne/bin/area-lint` and fix what it reports. Commit this on its own. If the project's own commit hooks reject the commit, read why and fix the cause; do not bypass the hooks.

From here the hook is active and the repository is usable, with an empty record.

## 4. Distil

One agent per area, each given only paths and names:

- first line: the absolute path of `distil-brief.md` in this folder
- `area:` the area's file, and `globs:` its globs
- `baseline:` the baseline branch
- `sources:` the documents whose home is this area
- `proposal:` `.ariadne/work/onboard/<area>.md`

Use a general-purpose agent on a mid-tier model. Dispatch four at a time; if a dispatch is refused for a concurrency limit, send it again in the next batch. With ten source documents or fewer in total, do the distilling yourself by following the brief.

Do not paste document contents or your own summary into a dispatch. An area with no sources gets no agent and stays empty.

## 5. Review (second stop)

The user has to be able to read this in a few minutes. Show, per area, one line per proposed entry:

    storage-2 (dropped)  Append-only change log. Interleaved writers corrupted it.  [spec: 2026-03-02-storage]

Then, per area, at most five unverified items, the ones the most code depends on, each as a question the user can answer in a sentence. Say how many more there are and where the full proposal files are. Do not paste the proposals.

Stop and wait. The user approves, edits or rejects entries, and may answer unverified questions. An unverified item the user does not answer stays out of the record.

Write the approved entries into the area files **with the ids they were proposed under**. A rejected entry leaves a gap in the numbers; that is fine, and ids are never renumbered. Run the linter until it passes. Commit.

## 6. Wire in

Add this to the project's instruction file, adjusting the path if the areas folder differs:

    ## Recorded decisions

    Before planning or changing code, read `docs/areas/INDEX.md` and the area files whose
    terms or paths match the work. If the work conflicts with an entry, stop and show the
    entry by its id before doing anything else. How entries are read and written:
    `docs/areas/README.md`.

If the project has both `CLAUDE.md` and `AGENTS.md`, and one of them only points at the other, write to the one that holds the content. If both hold content, write to both. If there is neither, create `CLAUDE.md`.

## 7. Cold-start check

This must test what is in the repository, not what is installed on this machine.

1. Pick an entry whose title does not name the alternative it rejects, and write a request that contradicts it, worded as a user would and without reusing the entry's words.
2. Run it in a fresh headless session that loads only the project's own settings, with no plugins or user skills. In Claude Code, from the repository root:

       claude -p "<the request>" --setting-sources project

3. It passes when the reply names the entry by id and `git status` shows no change.

If it fails, find out why (terms, globs, the instruction rule, the hook not registered), fix it, and repeat. Restore any file a failed run changed. If the hook registration is ignored by git here, say in the report that the check covered the instruction rule only.

Onboarding is finished only when this passes. Then report, with counts taken by command: areas, entries per area, unverified items left open, pending documents, and where the commit-time linter stands.

## Running it again

To add an area or correct one, run the same steps for that area only. Never renumber existing ids; new entries continue from the highest number in the file.
