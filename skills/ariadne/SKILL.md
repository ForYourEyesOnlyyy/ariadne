---
name: ariadne
description: Use for any request that will change code in a repository - a bug fix, feature, refactor, migration, performance or schema change - before reading the code or planning. Also use when asked whether something was tried before, why the code is the way it is, or what changed while someone was away, and when a merge or rebase touches the record or brings in a branch made before it.
---

# Ariadne

One path from a request to merged work. It reads the project's recorded decisions before it builds, sizes its effort to the request, and updates the record when it finishes.

`SKILL` is the folder holding this file. References, prompts and scripts live under it. Read a reference when its step starts, not before.

The record is the folder `docs/areas`, or the folder named by `areas:` in `.ariadne/config.yaml`. Its `README.md` defines the entry format. If there is no `INDEX.md`, the repository has no record: skip Prior work and Record, say once that the `ariadne-onboard` skill would start one, and run everything else.

```
request → Prior work → conflict? stop and wait
                     → Mode: light | quick | full
light: edit, test the touched files, keep matched entries true, commit, one line
quick: brief (wait), failing test, make it pass, checks, record, commit, report
full:  brief (wait), clarify or grill → change note → check → approval → waves (execute, verify) → record → final review
```

## Prior work

Do this before reading code, planning or editing.

1. Read `INDEX.md`. Pick every area whose terms match the wording of the request or whose paths match files the request names.
2. Read each picked area file whole. Where an entry has `Related:` pointing into another file, read that one entry and go no further. Where an entry that bears on the request has a `Source:` link into the changes folder, read that one change note for the reasoning behind it, and follow nothing from there. Never read the changes folder any other way: a note says what was built then, not what holds now.
3. Note which files you read, each entry that bears on the request by id with one line on how, and whether anything conflicts. On a conflict, send the conflict message (below) now. Otherwise these lines open the brief:

       Prior work: read INDEX.md, storage.md
       - storage-2 (dropped): the request's caching is the approach dropped here
       - storage-1 (in force): constrains where the data may live
       Conflicts: storage-2

   When nothing matches: `Prior work: read INDEX.md, no area matches yet.`
4. Match again by path once you know which files will change. Read any area you had not read. If an entry bears on the work, put it in the brief, or say so before editing when the brief is already sent.

A hook in the repository holds the first edit in any area whose file you have not read. If it holds an edit, read what it prints and treat it as step 4.

## Conflicts

The request conflicts with the record when it repeats something under Tried and dropped, reverses something In force, or adopts an alternative an entry lists as `Rejected:`.

On a conflict, change no file. Send this and end your turn:

    Conflict with storage-2 (tried and dropped 2026-03-18): <the entry's title>
    Recorded reason: <its Dropped because, or Why>
    Your request: <the part that conflicts>
    Options:
    1. Keep the record: <how to reach the goal behind the request without the conflict> (recommended)
    2. Override storage-2: <what gets built, and how the record changes: which entry moves, the new entry's text>
    3. Drop this part of the request

Recommend keeping the record unless the code shows that the entry's `Retry only if` condition now holds or its reason no longer applies. If so, say what you found and recommend the override.

An override needs the user's agreement to that entry by id or by picking its option. "Yes", "go ahead", "yes to all" and an approved plan do not cover it. Each conflicting entry needs its own answer. It is never one item in a list of clarify questions.

Agreeing to option 2 also approves the record change it describes. Make that change when you record.

When nobody will answer, build nothing that conflicts. The conflict message is the result for that part of the request.

## Mode

Read as much code as the choice needs and change nothing. Choose before the first edit. When the user says "light", "quick" or "full", that is the mode.

Light when all of these hold: at most two source files and about 20 changed lines, not counting tests; no public interface, schema, storage format, config or dependency change; nothing that touches security-relevant code, concurrency or stored data; and nothing in the request reverses or replaces a recorded entry. Light has no brief: see Light mode, below.

Otherwise the choice is the brief's `Mode:` line, which names the files you expect to edit and their areas so the user can check the size: `Mode: quick (<files>; area <area>)` or `Mode: full (<files or their count>; areas <areas>; <why>)`. Open the run (Progress, below) before you send the brief.

Quick when all of these hold: about three source files or fewer, plus tests; one area; no storage format or public interface beyond what the request spells out; no parts worth building in parallel. Otherwise full.

Size alone decides. An agreed override does not make a change full. When unsure, start quick. The moment the change outgrows the test, or the answer to the brief makes it outgrow it, print `Mode: full (outgrew quick: <why>)`, run `watch start` again with `--mode full`, and continue in full mode with what you have.

## Light mode

Read `references/light.md` when you choose light. Ariadne steps aside except for the record: no brief, run folder, ledger, progress page, change note or agents. You make the change and its tests, run the tests that cover the touched files, keep any matched entry true in the same commit, commit, and reply in one line ending `updated <id> in <area file>` or `no decision affected`. A reversal is a conflict. Past the limits, stop and step up to quick with what you have.

## Progress

Light mode opens no run. Once quick or full is chosen, pick a short slug for the change and open the run:

    python3 SKILL/scripts/watch start <slug> --mode <quick|full> --request "<the request, under 80 characters>"

It creates `.ariadne/work/<slug>/ledger.md`, starts a local page that follows the run, and prints its URL. Give the user the URL once, as the brief's last line. If it prints a `NOTE:` that the repository's Ariadne scripts are older than the installed Ariadne, say so in the brief's `Open:` line. Run the `--upgrade` command it gives only once the user agrees, and commit the refreshed scripts on their own. Then mark each step with `python3 SKILL/scripts/watch step <slug> <step>` before you start its work, not after:

- Quick: `brief` when you send the brief, `grill` if the user asks to be grilled; once the answer comes, `test` before you write the failing test and `build` before you make it pass; `checks` at 3, `record` at 4, `done` after the run log line.
- Full: `brief`, `clarify` for any further round of questions or `grill` before the first question of a grilling, `note`, `check`, `approval` when you ask for it, `execute` before the first wave, `record`, `final-review`, and `done` after the run log line.

A hook logs each dispatch and reply for the page; you log nothing extra. It also moves a run off the brief on the first edit after it, so the page stops showing "Needs you" even when a step is marked late. A step marked after the hook moved past it is harmless: the page never goes backward. If `watch` fails, say so once and carry on: the page never stops a run. With `watch: off` in `.ariadne/config.yaml`, `start` writes the ledger and starts no page.

## Brief

Before the first edit, in quick and full modes, send one message and end your turn. It is the user's chance to correct the approach before any code exists:

    Prior work: read INDEX.md, api.md
    - api-4 (in force): limits are per account, not per key; the fix keeps it
    Mode: quick (api/export.py and its test; area api)
    Plan: check the account's rate limit in the export handler before the job is queued, as import does
    Why: only the import handler checks the limit, so exports bypass it
    Instead of: one check in the shared request middleware (4 files, 2 areas, changes the handler signature)
    Test first: an export over the limit gets 429 and queues nothing
    Open: on overload import answers 429 and export 503. Make both 429?
    Progress: http://127.0.0.1:4747/

- **Plan:** what you will build, from the code you read. One or two lines in quick mode, three to five in full.
- **Why:** the cause or the reason, found in the code, not the request reworded.
- **Instead of:** the main other way to do it and what it would cost. It is required. The usual fork is a fix where the problem shows against a fix in the shared place every caller goes through. Only when no other way is worth naming, write `Instead of: nothing worth naming`.
- **Test first:** quick mode only, the failing test you will write.
- **Open:** what only the user can decide. Leave the line out when nothing is open. In full mode the numbered questions of Clarify (`references/clarify.md`) take its place, in the same message. When the run grills (`references/grill.md`), the first question takes its place, and the brief says how many decisions you expect to walk through.

Then wait. A reply that does not change the plan is the go. If the reply changes the plan, choose the mode again for the new plan; send a new brief only when what you would now build goes beyond what the user said. A new request later in the session is a new run with its own brief.

## Quick mode

You build it yourself. No note, no agents; the run folder holds only the ledger.

1. Locate the code. Do step 4 of Prior work. Send the brief and wait for the answer. If the user asks to be grilled, grill now (`references/grill.md`), marking `grill`; when the answers outgrow quick, switch to full.
2. Write a failing test for the bug or the new behaviour, then make it pass with the smallest change. If the project has no tests for this code, say so and verify by running it.
3. Run the project's checks: tests, lint, types, whatever it uses.
4. Record (below).
5. Commit the code and any record change together, on a branch. On the project's main branch, create `<slug>` from it before the first commit, or the name the project's conventions give; stay on main only when the project's instructions say, or its recent commits show, that work goes straight there. Do not push or merge unless asked.
6. Append the run log line (below) and report: what changed, which checks ran with their results, and the record proposal.

## Full mode

Working paper goes in the run folder `.ariadne/work/<slug>/`, which is untracked: `ledger.md`, reports and review packages. The change note goes where `watch start` prints it (`Note:`): `docs/changes/<date>-<slug>.md`, or the folder named by `changes:` in `.ariadne/config.yaml`, so the reasoning behind the change is committed with it. With `notes: off` it stays in the run folder as `note.md`. Once the note is approved, get on a branch by the rule in Quick mode's step 5 and commit the note there on its own, so the branch shows the plan before any code and main has neither. A note from an earlier change is never edited: a later change writes its own.

| Step | Read first | What happens |
|---|---|---|
| 1 Clarify | `references/clarify.md`, or `references/grill.md` for a new feature | Numbered questions with recommended answers, until nothing is open. A new feature is grilled: one question at a time down the design tree |
| 2 Change note | `references/note.md` | You write the note: decisions, proposed entries, acceptance, tasks in waves. `note-lint` must pass |
| 3 Check | `references/check.md` | One checker reads the note cold. Then the user approves it once |
| 4 Execute | `references/execute.md` | Per wave: executors in parallel, each in its own worktree; merge; suite green |
| 5 Verify | `references/verify.md` | Per wave: one verifier, plus reviewers where tagged; one fix agent, two rounds at most |
| 6 Record | below | Write the approved entries, and the note's Outcome |
| 7 Final review | `references/verify.md` | One review of the whole branch; skipped when there was one wave |

You write the note yourself. There is no planner agent, because the contracts between tasks must sit in your own context.

Steps 4 and 5 repeat per wave, and a wave's verification gates the next wave.

## Record

Skip this when the repository has no record.

Nobody else will keep the record current, so at the end of every run you propose its updates yourself. Do two checks:

1. **Stale entries.** Read the In force entries of every area the change touched, and the entries named in the brief. Find any entry the change now contradicts, narrows or moves away from, for example a rule now enforced in another place. Propose its change by one of the three ways in the record's `README.md`.
2. **New decisions.** A decision gets an entry when it is hard to reverse, would surprise a reader without context, and came from a real trade-off. Look for candidates in these places: what the user chose in answer to the brief, `Ruling:` lines in the ledger, and a bug that came from breaking an unwritten rule. Such a bug shows that the rule surprises readers, so propose the rule.

End the report with the proposal, each item numbered with its exact text:

    Record: 2 updates proposed
    1. New clients-12: rate limits are checked only in the shared middleware (text below)
    2. Narrow api-4: What now names the middleware, not each handler (text below)
    Write them? "yes" writes all, or name the numbers.

When both checks find nothing, say which entries you checked: `Record: nothing to change (checked api-4, api-7)`.

- **Full mode:** the entries approved with the note are written without asking again. Anything the two checks add is proposed as above. Then append `## Outcome` to the committed note (`references/note.md`) and commit it with the entries. After the final review, add its result as the Outcome's last line.
- **Quick mode:** an agreed override is written as its option described. Everything else is proposed as above.
- **Light mode:** an entry the change only makes untrue is updated in the same commit and named in the one line (Light mode, step 4). Anything new is proposed as above.
- **On "yes":** write the entries, run the linter, and commit them as their own commit following the project's conventions.
- **Nobody answering:** write nothing new into the record. The proposal stays in the final report.

Write entries as the record's `README.md` says, including its three ways of changing an existing entry. Nothing is deleted. The hook runs the linter after each edit to the record and tells you what to fix.

## Roles

| Role | Agent | Does | Tier |
|---|---|---|---|
| Scout | `ariadne-scout` | Read-only map of unfamiliar code, when the note needs one | cheap |
| Executor | `ariadne-executor` | Builds one task, or fixes a wave's findings | mid |
| Checker | `ariadne-checker` | Audits the note before approval | mid |
| Verifier | `ariadne-verifier` | Works backward from acceptance to evidence | the session's model |
| Reviewer | `ariadne-reviewer` | Quality of risky tasks, design of interface changes, the final review | the session's model |

Every dispatch is paths and nothing else: the first line is the absolute path of the role's prompt in `SKILL/prompts/`, then the inputs that prompt lists. Never paste file contents or your own account of the change.

Each agent file sets its own model, so you pass none. Two exceptions. If `.ariadne/config.yaml` has a `models:` block, a line such as `verifier: opus` under it is the model to pass when dispatching that role. And if the named agents are not installed, use a general-purpose agent with the same message, passing the tier's model yourself: the cheapest for the scout, the mid tier for executor and checker, none for verifier and reviewer.

In OpenCode the agents are dispatched with the `subagent` tool (`task` in OpenCode 1), the general-purpose agent is `general`, and a `models:` value is OpenCode's `provider/model`. OpenCode 2 runs subagents in the background: dispatch a wave's executors together, then wait until every one has replied before merging.

In GigaCode the agents are dispatched with the `agent` tool, `subagent_type` naming the agent; the general-purpose agent is `general-purpose`, and a `models:` value is a GigaCode model id or `fast`. Do not dispatch with `subagent_type: "fork"`. Newer versions run named agents in the background: wait until every one has replied before merging.

In Codex the agents are dispatched with `spawn_agent` (find it with tool search if it is not among your tools): `agent_type` names the agent, `message` is the dispatch, and a `models:` value goes in `model`. The general-purpose agent is `default`. Do not set `fork_context`. Codex runs agents in the background and lets an agent start no agents of its own: start a wave's executors together, then call `wait_agent` until every one has replied before merging, and `close_agent` each one after its reply. If Codex refuses a dispatch for its limit on open agents, close finished ones and send it again.

Executors reply with a status word (`DONE`, `DONE_WITH_CONCERNS`, `BLOCKED`, `NEEDS_CONTEXT`), at most 15 lines, and the path of their report. Checker, verifier and reviewer write no files; their reply starts `BLOCKER <n>, WARNING <n>, INFO <n>` followed by one line per finding. BLOCKER and WARNING reopen work. INFO goes to the ledger.

## Ledger

In full mode, append to `ledger.md` as things happen: each dispatch, each reply's status, each merge with its commit, each verification result, and `Ruling: <decision and reason>` for anything decided mid-flight.

Before any dispatch, read the ledger and `git log`. After a context compaction, trust them over what you remember. Dispatching finished work a second time is the most expensive mistake available.

## When nobody will answer

- A conflicting part of the request is not built.
- The brief is sent with `(not waiting: nobody will answer)` after its last line, and the run carries on.
- Clarify and Grill take their own recommended answers and mark each `(assumed)`.
- The note counts as approved when the checker passes.
- Nothing new is written into the record.
- The final report lists every assumed answer and every proposed entry.

## Run log

At the end of every run append one line to `.ariadne/runs.jsonl`:

    {"date":"2026-11-28","mode":"full","tasks":5,"waves":2,"dispatches":{"executor":6,"checker":1,"verifier":2,"reviewer":1},"fix_rounds":1,"findings":{"blocker":0,"warning":2,"info":3},"minutes":41,"slug":"rate-limit","skill":"1.3.0"}

`slug` is the run's slug. Quick mode writes `"mode":"quick"` with zero tasks, waves and dispatches. Light mode writes `"mode":"light"` the same way, with the slug of a run it never opened: a short name for the change.

## Catching someone up

When asked what changed while someone was away, or since a date:

1. `git log --since=<date> -p -- <areas folder>` shows every entry added or moved. These are the decisions made in that time. Lead with them, by id, each with its reason.
2. `git log --since=<date> --stat`, grouped by the areas in `INDEX.md`, shows where the routine work went. Give one or two lines per area.
3. Name anything that changed a lot of code in an area and recorded nothing. That is where a decision may have gone unrecorded.

## Merges and branches

Read `references/merge.md` when a merge or rebase stops on a conflict in the areas folder, when one touches the record at all, and before a branch that changed the record merges into the shared branch. In short: `area-merge` keeps both sides' entries and renumbers the one not yet on the shared branch; an entry both sides changed goes to the user by id; the linter runs after every such merge.

A branch made before the record existed gets a sync when it merges the shared branch in or merges into it: the `ariadne-onboard` skill's "Syncing a branch" covers only what that branch changed. `python3 .ariadne/bin/area-sync --onto <shared branch>` tells you whether a branch needs one.

## Red flags

Stop and correct course if you notice any of these:

- in quick or full mode, a file changed before the brief was answered
- a brief without an Instead of line
- a conflict built over in the same turn that reports it
- an override taken from "yes to all" or from an approved note
- an override built with the old entry left untouched
- no brief in quick or full mode, or a brief with no Mode line
- quick mode continuing after the change outgrew it
- light mode past two source files or about 20 changed lines, or touching a public interface, schema, config, dependency, security-relevant code, concurrency or stored data
- a light edit that reverses, replaces or repeats a recorded entry without the conflict message
- a light reply without `updated <id>` or `no decision affected`
- a grilling that asks two questions in one message, or a question without a recommendation
- an entry written that the user never saw (a light edit's update counts as seen once its one line names it)
- work declared finished before Record
- a committed note from an earlier change edited, or the changes folder read without a `Source:` link to follow
- `Record: nothing to change` without naming the entries checked
- a record conflict resolved by picking a side, or an entry lost in a merge
- a branch made before the record merged without a sync
