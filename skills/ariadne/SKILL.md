---
name: ariadne
description: Use for any request that will change code in a repository - a bug fix, feature, refactor, migration, performance or schema change - before reading the code or planning. Also use when asked whether something was tried before, why the code is the way it is, or what changed while someone was away.
---

# Ariadne

One path from a request to merged work. It reads the project's recorded decisions before it builds, sizes its effort to the request, and updates the record when it finishes.

`SKILL` is the folder holding this file. References, prompts and scripts live under it. Read a reference when its step starts, not before.

The record is the folder `docs/areas`, or the folder named by `areas:` in `.ariadne/config.yaml`. Its `README.md` defines the entry format. If there is no `INDEX.md`, the repository has no record: skip Prior work and Record, say once that the `ariadne-onboard` skill would start one, and run everything else.

```
request → Prior work → conflict? stop and wait
                     → Mode: quick | full
quick: locate, failing test, make it pass, checks, record, commit, report
full:  clarify → change note → check → approval → waves (execute, verify) → record → final review
```

## Prior work

Do this before reading code, planning or editing.

1. Read `INDEX.md`. Pick every area whose terms match the wording of the request or whose paths match files the request names.
2. Read each picked area file whole. Where an entry has `Related:` pointing into another file, read that one entry and go no further.
3. Tell the user in a few lines which files you read, each entry that bears on the request by id with one line on how, and whether anything conflicts:

       Prior work: read INDEX.md, storage.md
       - storage-2 (dropped): the request's caching is the approach dropped here
       - storage-1 (in force): constrains where the data may live
       Conflicts: storage-2

   When nothing matches: `Prior work: read INDEX.md, no area matches yet.`
4. Match again by path once you know which files will change. Read any area you had not read, and if an entry bears on the work, say so before editing.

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

Read as much code as the choice needs, change nothing, then print one line: `Mode: quick (<why>)` or `Mode: full (<why>)`. Then open the run (Progress, below).

Quick when all of these hold: about three source files or fewer, plus tests; one area; no storage format or public interface beyond what the request spells out; no parts worth building in parallel. Otherwise full.

Size alone decides. An agreed override does not make a change full. When unsure, start quick. The moment the change outgrows the test, print `Mode: full (outgrew quick: <why>)`, run `watch start` again with `--mode full`, and continue in full mode with what you have.

## Progress

Right after the Mode line, pick a short slug for the change and open the run:

    python3 SKILL/scripts/watch start <slug> --mode <quick|full> --request "<the request, under 80 characters>"

It creates `.ariadne/work/<slug>/ledger.md`, starts a local page that follows the run, and prints its URL. Give the user the URL once, with the Mode line. Then mark each step as it starts with `python3 SKILL/scripts/watch step <slug> <step>`:

- Quick: `test` at step 2, `checks` at 3, `record` at 4, `done` after the run log line.
- Full: `clarify`, `note`, `check`, `approval` when you ask for it, `execute` before the first wave, `record`, `final-review`, and `done` after the run log line.

A hook logs each dispatch and reply for the page; you log nothing extra. If `watch` fails, say so once and carry on: the page never stops a run. With `watch: off` in `.ariadne/config.yaml`, `start` writes the ledger and starts no page.

## Quick mode

You build it yourself. No note, no agents; the run folder holds only the ledger.

1. Locate the code. Do step 4 of Prior work.
2. Write a failing test for the bug or the new behaviour, then make it pass with the smallest change. If the project has no tests for this code, say so and verify by running it.
3. Run the project's checks: tests, lint, types, whatever it uses.
4. Record (below).
5. Commit the code and any record change together, following the project's branch conventions. Do not push or merge unless asked.
6. Append the run log line (below) and report: what changed, which checks ran with their results, and what was recorded.

## Full mode

Working paper goes in the run folder `.ariadne/work/<slug>/`, which is untracked: `note.md`, `ledger.md`, reports and review packages.

| Step | Read first | What happens |
|---|---|---|
| 1 Clarify | `references/clarify.md` | Numbered questions with recommended answers, until nothing is open |
| 2 Change note | `references/note.md` | You write `note.md`: decisions, proposed entries, acceptance, tasks in waves. `note-lint` must pass |
| 3 Check | `references/check.md` | One checker reads the note cold. Then the user approves it once |
| 4 Execute | `references/execute.md` | Per wave: executors in parallel, each in its own worktree; merge; suite green |
| 5 Verify | `references/verify.md` | Per wave: one verifier, plus reviewers where tagged; one fix agent, two rounds at most |
| 6 Record | below | Write the approved entries |
| 7 Final review | `references/verify.md` | One review of the whole branch; skipped when there was one wave |

You write the note yourself. There is no planner agent, because the contracts between tasks must sit in your own context.

Steps 4 and 5 repeat per wave, and a wave's verification gates the next wave.

## Record

Skip this when the repository has no record.

Record a decision only when it is hard to reverse, would surprise a reader without context, and came from a real trade-off. Most changes record nothing. That is correct, and you say "Recorded: nothing" in the report.

- **Full mode:** write the entries the user approved with the note. A decision made mid-flight (a `Ruling:` in the ledger) that passes the gate is proposed to the user first.
- **Quick mode:** an agreed override is recorded as its option described. Any other entry is proposed in the final report with its exact text and written when the user approves.
- **Nobody answering:** write nothing new into the record. List the proposed entries in the final report.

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
- Clarify takes its own recommended answers and marks each `(assumed)`.
- The note counts as approved when the checker passes.
- Nothing new is written into the record.
- The final report lists every assumed answer and every proposed entry.

## Run log

At the end of every run append one line to `.ariadne/runs.jsonl`:

    {"date":"2026-11-28","mode":"full","tasks":5,"waves":2,"dispatches":{"executor":6,"checker":1,"verifier":2,"reviewer":1},"fix_rounds":1,"findings":{"blocker":0,"warning":2,"info":3},"minutes":41,"slug":"rate-limit","skill":"1.1.0"}

`slug` is the run's slug. Quick mode writes `"mode":"quick"` with zero tasks, waves and dispatches.

## Catching someone up

When asked what changed while someone was away, or since a date:

1. `git log --since=<date> -p -- <areas folder>` shows every entry added or moved. These are the decisions made in that time. Lead with them, by id, each with its reason.
2. `git log --since=<date> --stat`, grouped by the areas in `INDEX.md`, shows where the routine work went. Give one or two lines per area.
3. Name anything that changed a lot of code in an area and recorded nothing. That is where a decision may have gone unrecorded.

## Red flags

Stop and correct course if you notice any of these:

- a file changed before the prior-work message
- a conflict built over in the same turn that reports it
- an override taken from "yes to all" or from an approved note
- an override built with the old entry left untouched
- no Mode line
- quick mode continuing after the change outgrew it
- an entry written that the user never saw
- work declared finished before Record
