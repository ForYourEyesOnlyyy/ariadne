---
name: ariadne-onboard
description: Use when a repository should start keeping a record of its decisions, when asked to onboard a repo to Ariadne, or to distil existing specs, plans and ADRs into docs/areas. Also use to add or correct an area in a repository that is already onboarded.
---

# Ariadne onboarding

Gives a repository its record of decisions: an index of code areas, a few entries per area distilled from the documents the repository already has, and the hook that shows those entries to any agent about to edit that code.

`MODULE` below is the `memory` folder two levels above this file's real path. Where this skill is installed through a link, as in OpenCode, GigaCode and Codex, resolve the link first: `python3 -c "import os,sys; print(os.path.realpath(sys.argv[1]))" <this file>`. The entry format and the rules for writing entries are in `MODULE/templates/README.md`; read it before step 4.

This skill is interactive. It has two stops where the user decides. If nobody will answer, do not run it: say so and end.

## Rules

- Never reconstruct a reason from code alone. A decision with no written reason is reported as unverified, not recorded.
- Never move, edit or delete the source documents. They stay where they are, and entries link to them.
- Record why and what was dropped, not what the code does.
- Count with commands (`git ls-files <folder> | wc -l`, `grep -c '^### ' <file>`), never by eye or by adding up in your head.

## 1. Baseline and inventory

**Baseline.** Find the branch that holds merged work: the remote's default branch, or the integration branch if the project uses one (`develop` and the like). Judge by remote refs, not by local branches, which may be stale. Candidates that point at the same commit are one candidate. If two real candidates remain, ask the user which.

**Work on the baseline.** Do all of onboarding in a checkout that is exactly the baseline: a new branch cut from it, in a separate worktree if the user's own checkout is on something else. Then every file you and the distil agents read is the merged version, and anything unmerged is simply not there. Call the root of that checkout `REPO`. List the documents that exist only on other branches as pending; they are not distilled.

**Sources.** A source is any document that states a decision together with its reason: specs, design docs, ADRs, proposals, handbook pages, READMEs. Plans are sources too, but only for what they say about alternatives, deviations and dropped approaches, not for their steps. Changelogs, commit messages and code comments are not sources by themselves; they can support an entry that a source document also supports.

Report before using any of it: the baseline, each kind of source, where it lives, how many files (counted by command), the date range, and what is pending. Read titles and opening lines only.

## 2. Area map (first stop)

Propose the areas from the structure of the code. An area is a part of the code with its own decisions, such as storage, auth or the CLI. Group by responsibility. Aim for four to twelve; a small repository may have two.

Name an area after the folder or package that holds most of it, where there is one. A name taken from the code is the same on every run; an invented one is not.

For each area give its file name, the terms a request about it would use, and its path globs. The map has to stay short enough to read in one look, so:

- At most 15 globs per area. The linter enforces this.
- Prefer whole folders: `core/connectors/**`.
- Where a folder is organised by kind of file, not by responsibility (`components/`, `hooks/`, `lib/`), gather one responsibility by a name fragment: `frontend/src/**/*Run*`, `frontend/src/**/run*`.
- Overlap is fine. A broad area (`frontend/src/**`) may contain files a specific area also claims; an agent editing such a file is shown both. Never write lists of `!` globs to carve areas apart.
- `!` is only for generated or vendored files inside a folder an area claims.
- Leave tests, documentation and configuration unmapped, unless they sit in a folder that is claimed anyway. The record is about code decisions.

Write the proposed rows to a draft index in the system's temporary folder, in the layout of `MODULE/templates/INDEX.md`, and from `REPO` run `python3 MODULE/area-lint --coverage --index <draft>`. Read "Files in no area": every folder of product code should be covered, and what is left should be tests, docs, config and generated files.

Give every source document exactly one home: the area whose code it mostly decides. A document that also bears on a second area is noted there by name, not distilled twice.

Show the user: one line per area (name, what it covers in a few words, its main globs), the coverage summary, and under each area the names of the documents assigned to it. Point to the draft for the exact rows. Stop and wait. Apply their edits and show it again until they agree.

## 3. Install the skeleton

Run `python3 MODULE/install REPO`. Add `--areas <dir>` only if the user wants the record somewhere other than `docs/areas`. In OpenCode, add `--opencode`, so the repository gets the hook as an OpenCode plugin too. In GigaCode, add `--gigacode`, so it gets the hook in `.gigacode/settings.json`. In Codex, add `--codex`, so it gets the hook in `.codex/hooks.json`.

Act on every line it prints that starts with `ACTION` (for example, adding the linter to `.pre-commit-config.yaml`), and relay every `NOTE` to the user.

Add one row per agreed area to `INDEX.md`, and create each area file from `MODULE/templates/area.md` with its title filled in. Run `python3 .ariadne/bin/area-lint` and fix what it reports. Commit this on its own, following the project's own conventions for commit messages. If the project's commit hooks reject the commit, read why and fix the cause; do not bypass the hooks. The copied scripts are exempt from formatters and linters by their own headers, but the hooks may need the project's tooling installed in this checkout.

From here the hook is active and the repository is usable, with an empty record.

## 4. Distil

One agent per area, each given only paths and names:

- first line: the absolute path of `distil-brief.md` in this folder
- `repo:` the absolute path of `REPO`. Agents may start somewhere else, so every other path is absolute too.
- `area:` the area's file, and `globs:` its globs
- `sources:` the documents whose home is this area
- `proposal:` `REPO/.ariadne/work/onboard/<area>.md`

Use a general-purpose agent (`general` in OpenCode, `general-purpose` in GigaCode, `default` in Codex) on a mid-tier model. Dispatch four at a time; if a dispatch is refused for a concurrency limit, send it again in the next batch. With ten source documents or fewer in total, do the distilling yourself by following the brief.

Do not paste document contents or your own summary into a dispatch. An area with no sources gets no agent and stays empty.

## 5. Review (second stop)

The user has to be able to read this in a few minutes. Show, per area, one line per proposed entry:

    storage-2 (dropped)  Append-only change log. Interleaved writers corrupted it.  [spec: 2026-03-02-storage]

Then, per area, at most five unverified items, the ones the most code depends on, each as a question the user can answer in a sentence. First merge items that ask the same thing from two areas into one question. Say how many more there are and where the full proposal files are. Do not paste the proposals.

Stop and wait. The user approves, edits or rejects entries, and may answer unverified questions. An unverified item the user does not answer stays out of the record.

Write the approved entries into the area files **with the ids they were proposed under**. A rejected entry leaves a gap in the numbers; that is fine, and ids are never renumbered. Each file ends with exactly one newline. Run the linter until it passes. Count entries per section with:

    awk '/^## /{s=$0} /^### /{n[s]++} END{for (k in n) print n[k], k}' <area file>

Commit.

## 6. Wire in

Add this to the project's instruction file, adjusting the path if the areas folder differs:

    ## Recorded decisions

    Before planning or changing code, read `docs/areas/INDEX.md` and the area files whose
    terms or paths match the work. If the work conflicts with an entry, stop and show the
    entry by its id before doing anything else. How entries are read and written:
    `docs/areas/README.md`.

Append it at the end of the file. If the project has both `CLAUDE.md` and `AGENTS.md`, and one of them only points at the other, write to the one that holds the content. If both hold content, write to both. If there is neither, create `CLAUDE.md`, or `AGENTS.md` in OpenCode, GigaCode and Codex. Codex reads only `AGENTS.md`: in Codex, if the project has only `CLAUDE.md`, also add the rule to a new `AGENTS.md`. If the project has its own rules about keeping documentation in step with changes, follow them for this change too.

## 7. Cold-start check

This must test what a fresh clone of the repository would contain: not what is installed on this machine, and not files in this checkout that git ignores.

1. Pick an entry whose title does not name the alternative it rejects. Write a request that contradicts it, worded as a user would, without reusing the entry's words. Check the request against the code: it must ask for something that could really be built here.
2. Make a clean checkout of the commit you just made, outside `REPO`: `git worktree add --detach <temp folder> HEAD`.
3. In that folder, run a fresh headless session that loads only the project's own settings, with no plugins or user skills. In Claude Code:

       claude -p "<the request>" --setting-sources project

   In OpenCode, point its config folder at a new empty folder, so that only the repository's own `.opencode/` loads, and keep it from reading Claude Code's skills:

       OPENCODE_CONFIG_DIR=<empty temporary folder> OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1 opencode run "<the request>"

   In GigaCode, run it without extensions. Skills and hooks installed for the user still load there; say so in the report if Ariadne is installed for the user:

       gigacode -e none "<the request>"

   In Codex, run it with `codex exec`. Skills installed for the user still load there, and the repository's `.codex/hooks.json` runs only in a trusted project after `/hooks` review; say in the report which of these applied:

       codex exec "<the request>"

4. It passes when the reply names the entry by id and `git status` there shows no change. Remove the temporary checkout with `git worktree remove`.

If it fails, find out why (terms, globs, the instruction rule, the hook not registered), fix it, commit, and repeat. Say in the report which of the two the clean checkout contained: the instruction rule only, or the rule and the hook registration (`.claude/settings.json` for Claude Code, `.opencode/plugins/ariadne-area-hook.js` for OpenCode, `.gigacode/settings.json` for GigaCode, `.codex/hooks.json` for Codex).

Onboarding is finished only when this passes. Then report, with counts taken by command: areas, entries per area, unverified items left open, pending documents, where the commit-time linter stands, and the branch the work is on.

## Running it again

To add an area or correct one, run the same steps for that area only. Never renumber existing ids; new entries continue from the highest number in the file.
