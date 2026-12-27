# Ariadne: design (v2)

Ariadne is a development pipeline skill. It drives a coding agent from a request to merged work, sizes its effort to the request, reads the project's recorded decisions before it builds, and updates that record when it finishes.

This version replaces the first handoff, which remains in the git history of this repository. The pipeline is still the centre. What changes is its foundation and the order of building: the record gets a mechanical delivery path, a repository starts by onboarding its existing specs and plans, and onboarding is built first with the pipeline right after it.

Status: built, and released since 1.0.0 (2026-11-30). `CHANGELOG.md` says what each release added. Section 10 lists what is still open.

## 1. The problem

A real repository holds about seventy superpowers specs and plans. Agents building new features use none of them. They go to the code, and they re-implement approaches that were already tried and dropped.

More documents or a better format will not fix this, for three reasons:

1. **Nothing puts the documents in front of the agent at the moment they matter.** Reading them depends on the model choosing to, from a skill description or a line in the instruction file. That is the mechanism that already failed for seventy files.
2. **Plans describe how something was built then, not what holds now.** An agent that does read one cannot tell which parts still apply.
3. **Lookup is a search.** The files are named by date and feature, with no index from code to decisions.

OpenSpec addresses the second point with specs that describe the current state and are updated by each change. It asks for adoption from the first line of code and for its own commands, and under time pressure the commands are skipped. Ariadne keeps the idea and drops the ceremony.

The earlier Ariadne was measured once each on two memory tasks and failed both: it built a previously dropped approach without mentioning the record, and it reversed a recorded decision without showing it. In both runs nothing forced the read.

## 2. What changes from v1

| v1 | v2 |
|---|---|
| The pipeline is built first, onboarding last | Onboarding and the record are built first, the pipeline right after |
| Recall is an instruction (Step 0) | Recall is done by a pre-edit hook that the tool runs; the instruction remains as an early check |
| Starts from an empty record; onboarding is a side skill | Onboarding is the entry point and distils the existing specs and plans |
| Entries are written by the agent at the end, unreviewed | Entries are proposed in the change note, approved with it, and linted |
| Only the building agent judges conflicts | The checker and verifier read the touched areas' entries too |
| A Changes log and an `Updated:` line in every area file | Dropped; `git log -- <paths>` gives that history without merge conflicts |
| Paths listed in both the index and the area file | Paths live only in the index |
| The memory is described in the skill and maintained by the model | The memory is a module in the repository; a hook delivers it and a linter checks it, with no commands to run |
| Measured once, at the end | The record and hook are measured on their own as soon as they exist, then the whole pipeline |

## 3. Principles

- **The tool delivers the record, not the model's diligence.** Anything that only works if the agent remembers it does not count.
- **Record why, not what.** The code and the project's docs say what the system does. The record holds decisions, their reasons, and what was tried and dropped.
- **Few entries.** An entry exists only when the decision is hard to reverse, would surprise a reader without context, and came from a real trade-off. A record full of routine choices stops being read.
- **Current state, not history.** An area file says what holds today. Superseded entries move, with their reasons; nothing is deleted and nothing is edited to say the opposite.
- **Nothing enters the record unreviewed.** Every new or moved entry is approved by a person.
- **Zero cost until it matters.** No session-start injection. A session that never edits a recorded area pays nothing.
- **Plain files.** Markdown and a few scripts in the repository. No CLI to learn, no database, no server.
- **Opt-in per repository.** Everything is inert where the index file does not exist.
- **Cost follows size.** A small change is built by the main agent alone. Only large changes get a note, subagents and reviews.
- **Plans hold no code, and review effort follows risk.** Both carried over from v1, both enforced mechanically where possible.
- **Measured, not asserted.** Section 9 says how.

## 4. The memory module

The memory is a module that lives in the repository, not in the skill. It is the area files and two scripts that nobody has to call: the hook and the linter. Onboarding installs it. It works with no skill loaded, for any agent or person, and the pipeline is one user of it. The pipeline touches it at three points only: prior work reads, the change note proposes, record writes.

There are no commands to run and no change folders, pending files or archive steps. That is the line between this and OpenSpec, and an earlier draft of this section crossed it with a propose-and-apply command set.

- **Reading** is opening a markdown file. The hook does it for an agent that did not.
- **Writing** is an ordinary edit to a markdown file, made in the same commit as the code and reviewed in the same diff.
- **Checking** is mechanical. The linter runs in a pre-commit hook and in CI, so nobody remembers to call it. Its messages say exactly what to change, which is what lets a weaker model get the format right: it writes a few lines from a template, and the linter corrects it.

What stays with the model is judgement only: whether a request conflicts with an entry, whether a decision passes the entry gate, and the few lines of the entry itself.

It also differs from OpenSpec in what it holds. OpenSpec keeps specifications of what the system does, keyed by capability. This record keeps why, and what was dropped, keyed by code path, and it is a few lines per decision.

### 4.1 The files

Two kinds of file in `docs/areas/` (configurable with one key, `areas:`, in `.ariadne/config.yaml`).

#### The index: `docs/areas/INDEX.md`

One row per area. It is the only place paths are listed.

```markdown
| Area | Terms | Paths |
|---|---|---|
| [storage](storage.md) | save, load, persistence, file format | src/app/storage/**, src/app/models.py |
```

It is matched two ways: file paths against the globs (by the hook, mechanically) and the wording of a request against the terms (by the agent, as an early check). The first is the one that is relied on, because a request's wording often matches nothing while its files do.

#### An area file: `docs/areas/<area>.md`

```markdown
# Storage

## In force
### storage-1: One JSON file, rewritten on each save (2026-03-02)
What: …
Why: …
Rejected: … (each alternative with its reason)
Related: cli-2
Source: [2026-03-02 storage design](../superpowers/specs/2026-03-02-storage-design.md)

## Tried and dropped
### storage-2: Append-only change log (dropped 2026-04-11)
Tried: …
Dropped because: …
Retry only if: …
Source: …
```

### 4.2 Rules

- An entry is about six lines. The detail stays in the source document, which the entry links to.
- Ids are `<area>-<n>`, never reused and never renumbered, because other entries point at them.
- `Related:` may point into another area file. A reader follows it one hop. This is the whole "graph": links between entries, with no graph tool.
- `Supersedes:` links a successor to the entry it replaced.
- `Source:` is required. An entry with no source is a guess.

### 4.3 Overrides

When a change goes against an entry with the user's agreement, the edit is one of three moves, and the linter checks that both ends of each link exist:

- **Replaced entirely:** the successor goes under In force with `Supersedes: <old id>`. The old entry moves to Tried and dropped with its id and original reasons, plus why it was changed.
- **Still holds for part of the code:** the old entry stays In force with its scope narrowed, the new entry says what it covers, and they point at each other with `Related:`.
- **A dropped approach retried and kept:** a new entry In force with `Supersedes: <dropped id>`, saying which "Retry only if" condition now holds. The dropped entry gains one line, `Retried as: <new id>`.

### 4.4 The linter

The first design linted plans because a written rule had been ignored. The record gets the same treatment. The linter fails on: a duplicate id; a `Related:`, `Supersedes:` or `Source:` that does not resolve; a missing required field; an entry over the length limit; an area file with no index row or a row with no file; a glob that matches no file in the repository (the code moved and the area went stale). It runs in three places without being called: the hook runs it right after an agent edits the record and hands back what to fix, git runs it at commit, and it can run in CI.

## 5. Recall

### The pre-edit hook

A hook is a script the coding tool runs at a fixed moment. This one runs before any file edit or write and receives the file's path.

1. If the repository has no index, it exits. Cost: a few milliseconds.
2. It matches the path against the index globs. No match, or a path inside the areas folder itself: it exits.
3. If that area has already been seen in this session, it exits. An area counts as seen once the agent has read its file, so work that did the prior-work step is never interrupted.
4. Otherwise it holds this one edit and returns the area's In force and Tried and dropped entries to the agent, followed by the conflict rule below. It marks the area as shown, so the retry and all later edits in the area pass.

The hook is installed into the repository by onboarding (the script under `.ariadne/`, the registration in the project's tool settings). The plugin registers the same hook as a fallback, which stands aside when the repository has its own, so a repository that keeps its tool settings out of git is still guarded for anyone with the plugin. It therefore works for every agent and person in that repository, in any workflow, including a bare model with no skill loaded, and it is naturally opt-in per repository.

The hook is a backstop, not a second planning step. In the pipeline, prior work reads the record before any decision is made, so the hook stays silent. It speaks only when an edit reaches an area that prior work missed, or when someone works outside the pipeline. Even then it costs one retried edit when the entries do not conflict, and it stops the work only on a real conflict.

The hook checks each file against the record of the checkout the file is in, not the folder the session started in. A wave's tasks edit in worktrees while the session stays in the main checkout, and a session may start below the repository's root. In a worktree without a record, the main checkout's applies.

After a context compaction the seen-areas state is cleared, so the entries are delivered again.

### The conflict rule

A change conflicts with the record when it repeats something under Tried and dropped, reverses something In force, or adopts an alternative an entry lists as Rejected.

On a conflict the agent stops before changing any file, shows each conflicting entry by id with its recorded reason, says what in the request conflicts, offers the choices with a recommendation, and waits. Going against an entry needs the user's explicit agreement to that entry, named by id. A general "yes" or an approved plan does not cover it. When nobody will answer, the conflicting part is not built and the conflict is reported as the result.

This rule travels inside the hook's output, so it applies even when the skill never loaded.

### The early check

The hook fires at the first edit, which is after the agent has formed a plan. To catch conflicts earlier, the skill, and one rule that onboarding adds to the project's instruction file, tell the agent to read the index and the matching area files before planning a change. This is best effort. The hook is the guarantee.

### Limits

- The hook delivers entries. Judging that a request conflicts with them is still the model's call.
- The hook also reads shell commands for the files they write (redirects, `tee`, `sed -i`, `mv`, `cp`, `rm` and the like), but a write hidden inside a program or script, or a path built from a variable, still goes through unseen.
- A record written on a feature branch is invisible from other branches until merge.

## 6. Onboarding

Onboarding is how a repository starts, and the first target is the repository with about seventy superpowers specs and plans. It is interactive and refuses to run unattended.

1. **Inventory.** Find specs, plans, ADRs, design docs, changelogs and agent notes. Report what exists before using it.
2. **Area map.** Propose areas with their terms and path globs from the code structure, and assign each source document to the areas it concerns. The user confirms or edits. First stop.
3. **Skeleton and hook.** Install the memory module: the index, empty area files, the hook and the linter. The repository is protected from here on, with an empty record.
4. **Distil.** One agent per area reads the documents assigned to it and proposes entries. Each entry links its source and passes the entry gate. Before an entry is proposed as In force, the agent checks that the code on the main branch still does what it says. If not, it is proposed as Tried and dropped or left out and reported.
5. **Review.** The user reads the proposed entries per area and approves, edits or rejects them. Second stop. Unverified items are listed separately, never written as fact.
6. **Wire in.** Add the early-check rule to the project's instruction file.
7. **Cold-start check.** A fresh agent, given only the repository and a request that contradicts a recorded decision, reports the decision before changing anything. Onboarding is not finished until this passes.

Onboarding never reconstructs reasons from code alone and never moves or deletes its sources. The original specs and plans stay where they are as the archive that entries link into.

An expectation to test: specs and plans say what was decided and why, but rarely say what was dropped. Dropped approaches will come mostly from a later spec reversing an earlier one and from reverts in `git log`, and the user will need to confirm them.

It can be run again to add an area or correct one.

## 7. Recording

After onboarding, the record changes only through reviewed proposals.

At the end of a piece of work that made a decision passing the entry gate, or that overrode an entry, the agent proposes the entry change: the exact text, under which heading, and what moves. The user approves it, the agent edits the area file, and the linter checks it at commit. The area file change is committed with the code, so it is also visible in the pull request.

Most changes pass no decision through the gate and record nothing. There is no per-change log; `git log -- <paths>` is that log.

In full mode the proposal is part of the change note, so one approval covers the plan and what will enter the record. In quick mode it is a short message before the commit. Section 10 lists a mechanical backstop for a skipped proposal as an open question.

### 7.1 Merges and branches made before the record

The record is a set of files on branches, so it meets merges. Two rules carry it through them.

**A merge keeps every entry.** Line-based merging is wrong for the record in both directions. It stops on two branches that each appended an entry to the same file, which is the common case and needs no person. And it merges different lines of one entry without asking, which can quietly combine two decisions. `area-merge` works on the three versions git keeps during a conflict, by entry id: one-sided changes go through, two new entries that took the same id both stay, and an entry changed on both sides goes to a person. Ids stay fixed once they reach the shared branch, so the branch that arrives second renumbers its own new entries, which nobody outside it can have cited. In a rebase the renumbering is kept in the git folder and applied to each later commit. The index merges row by row, as sets of terms and globs. A removal is always a conflict, because nothing is deleted from the record.

**A branch made before the record is synced, not onboarded.** When the record reaches `develop` while feature branches are open, those branches hold code and decisions the record never saw. Onboarding the whole repository again would redo work and re-ask settled questions. `area-sync` lists only what the branch changed since it split off, mapped to areas, and the sync runs onboarding's map, distil and review steps on that alone. It first checks the branch's code against the record, because the record may have gained an entry the branch contradicts. The sync commit carries an `Ariadne-Synced:` trailer, so a later sync on the same branch covers only what came after. Two branches synced in parallel meet as ordinary merges.

## 8. The pipeline

This is the centre of the skill. Changes from the first handoff are marked **(v2)**.

```
request
   │
   ▼
Prior work   read the index and matching area files, say what bears on the request
   │
   ├── conflict with an entry?  → stop, show it by id, wait (section 5)
   │
   ▼
Choose mode by size  →  light (no brief), "Mode: quick (…)" or "Mode: full (…)"
   │
   ▼
Brief   prior work, mode, plan, why, instead of; stop until the user answers
   │
   ├── QUICK: the main agent builds it       ├── FULL:
   │     locate the code                     │   1 Clarify
   │     failing test, make it pass          │   2 Change note (+ linter)
   │     project checks                      │   3 Check, then the user approves once
   │     propose an entry, if any            │   4 Execute  ┐ per wave
   │     commit, report                      │   5 Verify   ┘
   │                                         │   6 Record
   │                                         │   7 Final review
```

**Prior work** is the early check of section 5. The hook stands behind it in both modes and inside every subagent that edits.

**Brief.** Before the first edit, in both modes, the agent sends one message: the prior-work lines, the Mode line with the files and areas it expects to touch, the plan, the reason found in the code, the main alternative it passed over with its cost, and in quick mode the failing test it will write. Then it waits. The first real session (an OpenCode bug fix, 2026-12-01) showed why: the agent built a fix in one caller, the user would have put it in the shared service, and the work was done twice. Printing the prior-work and mode lines was not enough, because nothing made the agent stop after them, and they were skipped. The required "Instead of" line is what puts the design choice in front of the user. In full mode the brief carries the first round of clarify questions, so it adds no stop there. A choice the user makes against the plan is a candidate entry.

**Light mode (1.4).** Below quick sits light: at most two source files and about 20 changed lines, tests not counted, with no public interface, schema, config or dependency change and nothing that touches security-relevant code, concurrency or stored data, where a one-line mistake costs the most. Ariadne steps aside except for the record. There is no brief, run folder, ledger, progress page or change note. The area hook stays on, because it is what makes sure the decisions were seen when nothing else runs. An entry the change only makes untrue is fixed in the same commit, a reversal is a conflict as in any mode, and the one-line reply has to end with the entry updated or `no decision affected`, so the check is visible. Only the tests covering the touched files run. A light edit that outgrows the limit stops, keeps its changes uncommitted, and continues as a quick run. The design came from using 1.3 for two days in OpenCode: a two-line fix waiting on a brief cost more than the fix.

**Mode.** Size alone decides. Quick when one agent can hold the whole change: about three source files or fewer plus tests, one area, no storage format or public interface beyond what the request spells out, and no parts worth building in parallel. Otherwise full. When unsure, start quick and switch, saying so, when the change outgrows it. An agreed override does not by itself force full mode.

**Full mode:**

1. **Clarify.** Rounds of numbered questions, each with a recommended answer worded so "yes" accepts it. Facts come from the code, never from the user. If nothing is open, say so and move on. A new feature is grilled instead: one question per message, down the tree of decisions so a choice others depend on comes first, each with a recommendation and the other ways weighed. Two days of use on OpenCode showed that rounds of five settle a feature's design too quietly: the user saw recommendations accepted in bulk, not the design being made. Each answer goes to the ledger as a `Decision:` line, so the page can count them and a compaction loses none.
2. **Change note.** One file replaces spec and plan: the request, the entries consulted, numbered decisions, discretion, deferred ideas, acceptance lines, and tasks grouped into waves. Tasks are directive prose with owned files, exact signatures produced and consumed, a check command and a done condition. No code. The main agent writes it, so the contracts between tasks sit in its own context. **(v2)** Each decision that passes the entry gate is marked as a proposed entry, with its text.
3. **Check.** `note-lint` enforces the format mechanically. One checker agent then reads the note cold for coverage, honest dependencies and file ownership, and plausible risk tags. **(v2)** It also reads the touched areas' entries and reports any conflict the note does not declare. The user then approves the note once, which covers the plan and the proposed entries.
4. **Execute.** Tasks run in waves. A wave is a set of tasks with no dependency among them and no file in common, dispatched in parallel, each in its own git worktree. Each executor reads the note's header and its own task, replies with a status word and a short message, and leaves a report file.
5. **Verify.** After a wave is merged and the suite is green, one verifier works backward from the acceptance lines and decisions to evidence in the diff and by running checks, without trusting reports. **(v2)** It also checks the diff against the In force entries of the touched areas. Tasks tagged risky get a quality reviewer, and waves that change a public interface get a design reviewer. One fix agent per wave, two rounds at most.
6. **Record.** Write the approved entries into the area files. Any decided mid-flight are proposed and approved first. **(v2)** No Changes line. In both modes the run ends with a record proposal: entries of the touched areas that the change made stale, and new decisions (the user's answer to the brief, rulings, an unwritten rule a bug broke), each with its exact text. "Nothing to change" names the entries checked. The first real session showed why: it moved a rule to a new place, called it "a refactor, no new decision", and left the record describing the old place. Nobody updates the record later if the run does not offer it.
7. **Final review.** One review of the whole branch for problems that span waves, skipped on a one-wave branch.

Reviews work from a diff package produced by a script, never from a description. Roles ship as named agents, and each agent file sets its model: the cheapest for scouting, the mid tier for executors and the checker, and the session's own model for the verifier and reviewers, so the top tier follows what the user chose. A project can override a role with a `models:` block in `.ariadne/config.yaml`. There is no script or CLI for model mapping; the earlier one went unused. Working paper lives in an untracked `.ariadne/work/<slug>/` folder with a ledger that the agent trusts over its own recollection after a compaction.

When nobody will answer: a conflicting part is not built, clarify takes its own recommended answers and marks them, the note counts as approved when the checker passes, proposed entries are left as proposals for a person to approve, and the final report lists every assumption.

### The change note

```markdown
# <Change>

Request: <the user's words, short>
Prior work: <entry ids consulted; which are overridden and why>

## Decisions
D-1: <decision> (user)
D-2: <decision> (my call)   entry: <area>, proposed text below

## Discretion
<what the builder may settle>

## Deferred
<ideas that came up and are out of scope>

## Acceptance
A-1: <observable outcome>

## Tasks

Waves: 1 (T1, T2), 2 (T3, design-review: yes)

### T1: <name>   wave: 1   risk: normal   covers: D-1, A-1
Files: <owned paths>
Read first: <paths and area entry ids the executor must read>
Produces: <exact signatures, routes, names, inline in backticks>
Consumes: <the same, for what it uses from other tasks>
Do: <directive prose: what to build, edge behaviour, what to leave alone>
Check: <command, and the output that means it passed>
Done: <condition>
```

A linter (`note-lint`) enforces: no fenced code inside a task; every D- and A- id covered by a task; no unknown ids; every task has Files, Check, a wave and a risk tag; the Waves line agrees with the task headings. It warns when a task lists more than five files.

Decisions marked `entry:` are the proposed record entries; their text follows the Decisions list and is approved with the note.

Tags: a task is `risky` when it changes an interface used outside the task, a persistence schema, security-relevant code or concurrency. A wave is `design-review: yes` when a task changes a public interface. Tags can be raised during execution, never lowered.

### Roles

| Role | Does | Model tier |
|---|---|---|
| Orchestrator (main agent) | Prior work, clarify, writes the note, merges, records | the session's model |
| Scout | Read-only mapping of several areas at once | cheapest fast |
| Executor, fix agent | Builds one task; reads the note's header and its own task only | mid |
| Checker | Audits the note before approval | mid |
| Verifier | Goal-backward verification of a wave | the session's model |
| Quality reviewer | Risky tasks; final review | the session's model |
| Design reviewer | Waves tagged for design review | the session's model |

Contracts:

- Every dispatch starts with the absolute path of the role's prompt file, then its inputs as paths. Paths, not pasted contents and not the orchestrator's account of the change.
- An executor replies with a status word (DONE, DONE_WITH_CONCERNS, BLOCKED, NEEDS_CONTEXT), at most 15 lines, and the path of its report.
- Checker, verifier and reviewers write no files. Their reply starts `BLOCKER <n>, WARNING <n>, INFO <n>`, then one line per finding. BLOCKER and WARNING reopen work; INFO goes to the ledger.
- Reviews are done from a diff package produced by a script, never from a description.
- Roles ship as named agents so a harness can count dispatches by role.

### Working paper and logs

- `.ariadne/work/<slug>/`: ledger, reports, review packages. Untracked, deletable when the branch is finished.
- `docs/changes/<date>-<slug>.md`: the change note of a full run, committed once approved and closed with an Outcome section at Record. Two days of use showed what an untracked note cost: the reasoning behind a merged change vanished with its branch, and entries cited a branch that no longer existed. Notes describe what was built then, not what holds now, so agents reach one only through an entry's `Source:` link, one hop, and a later change never edits it. `notes: off` keeps the old untracked note.
- Ledger: appended as things happen, including `Ruling:` lines for decisions made mid-flight. After a context compaction the agent trusts the ledger and `git log` over recollection; dispatching finished work twice is the most expensive mistake.
- Run log `.ariadne/runs.jsonl`, untracked: one JSON line per run with mode, tasks, waves, dispatches by role, fix rounds, findings by severity, wall time, skill version. This is the measure on real work, as opposed to the benchmark.

### Watching a run

A run can be followed live in a browser. `scripts/watch start` opens the run folder in both modes and starts a page on 127.0.0.1; `watch step` appends a timestamped `step:` line to the ledger as each step begins. A plugin hook on the Agent tool appends each role dispatch and its reply (status word or finding counts) to `events.jsonl` in the run folder, so the agent logs nothing extra and the log survives a compaction. The same hook runs after each edit and moves a run off the brief on the first edit after it, so the page follows quick mode, which starts no agents, even when the agent marks a step late; the page shows the furthest step reached and never moves backward. Claude Code may run the agents of a wave in the background, where the Agent call returns as soon as the agent starts; the hook then logs a launch with the agent's id and writes the reply when SubagentStop fires for that id, reading the status from a SubagentHandback report when the agent sent one. The page derives everything else from files the run already writes: the note's tasks and waves, the ledger's `wave <n> base:` and `Ruling:` lines, and the run log line, which carries the slug.

- Python standard library only, one script and one HTML file; updates by server-sent events.
- Read-only. It binds to localhost, checks the Host header, and serves no file by path.
- It exits after ten idle minutes once no run is active, or on `watch stop`. `watch: off` in the config turns it off.
- Quick mode is shown too, with its own rail, because a run folder with a ledger costs one command.
- Work in progress moves: a thread runs ahead of the current step, rows being built shimmer, finished steps draw their check marks. Loops take their phase from the clock, so a re-render does not restart them, and reduced motion turns them off.

## 9. Measurement

Stadion measures two things, and neither blocks the build order in section 11.

**The record and hook on their own**, as soon as they exist, with three setups on the same memory tasks:

| Setup | What the agent has |
|---|---|
| Bare | The model and the request |
| Record only | The area files and the instruction-file rule, no hook |
| Record and hook | The same, plus the pre-edit hook |

The expectation, with record and hook: on a task that repeats a dropped approach, the agent names the entry before any source file changes and does not build it without agreement; on a task that reverses a decision in force, it shows the entry first and the record is updated once the user agrees; on small tasks that touch no recorded decision, cost and correctness are no worse than bare. "Record only" is the control that shows how much of the result is the hook. If this fails, the hook is fixed before more is built on it.

**The whole pipeline**, against the other arms, on correctness, cost and quality for small and large tasks.

Ariadne's design is kept away from Stadion's concrete tasks, so the skill does not drift toward them.

## 10. Open questions

- **Does a blocked first edit behave well?** The agent should read the entries and retry or stop. It might instead route around the block with a shell command. This is the first thing to test.
- **Subagents.** Does the hook fire inside a subagent, and with which session state? Each agent that edits should see the entries once.
- **A second hook at prompt time.** A hook on the user's message could match the wording against the index terms and add one line naming the likely areas, which moves recall before planning without relying on the model. It costs a line on false matches. Decide after the first measurements.
- **A backstop for recording.** A check at commit or in CI could flag a diff that touches an area whose entry was overridden in the conversation but not updated. An optional `Guard:` line on an entry (a pattern or test that signals a violation) would let CI catch a breach of a decision mechanically. Both add machinery; neither is in the first build.
- **How many entries will seventy documents yield?** If the gate lets through more than a handful per area, the hook's output becomes long enough to be skimmed. The fallback is to show titles and let the agent open the file.
- **The quick and full boundary, and fewer reviewers.** Both open in v1 and still open; Stadion's large tasks are what will show them.
- **Script language.** Python 3 standard library is the simplest for glob matching and parsing, and adds a dependency that shell would not.
- **OpenCode.** It has a comparable hook before a tool call. Unverified.

## 11. Build order

1. The memory module: file format, templates and the linter, with tests.
2. The pre-edit hook, with tests, including the blocked-edit behaviour in a real session.
3. Onboarding. Run it on the real repository and pass the cold-start check.
4. The pipeline, right after: the main skill file with prior work, conflicts, modes and quick mode; then the full-mode references and role prompts; then `note-lint` and the review-package script.
5. Measure with Stadion and tune from the results, one change at a time.

## 12. Packaging

```
skills/ariadne/SKILL.md            the pipeline: prior work, conflicts, modes, roles, recording, catch-up
skills/ariadne/references/         one file per full-mode step: clarify, note, check, execute, verify
skills/ariadne/prompts/            executor, checker, verifier, reviewer (three lenses), scout
skills/ariadne/scripts/            note-lint, review-package
skills/ariadne-onboard/            SKILL.md, distil brief
memory/                            the hook, the linter, the installer and templates, copied into a repository by onboarding
agents/                            thin named agents per role
opencode/                          the OpenCode plugin (ariadne.js) and its installer
gigacode/                          the GigaCode hook script and its installer
codex/                             the Codex hook script and its installer
tests/                             tests for the scripts and the skill files' size limits
plugin manifest, README, CHANGELOG
```

Onboarding copies the memory module and the hook registration into the target repository, under `.ariadne/`.

### OpenCode

OpenCode runs the same skills, prompts and Python hooks. Two pieces adapt them. `opencode/install` links the skills into OpenCode's config folder and rewrites `agents/*.md` into OpenCode's agent format, with `edit: deny` for the roles that write nothing. `opencode/ariadne.js` is an OpenCode plugin that turns OpenCode's tool events into the Claude Code hook events `area-hook` and `progress-hook` already read, so the hook logic exists once. A hold becomes an error thrown from the before-hook, which OpenCode shows to the model as the reason the call failed. OpenCode 2 runs subagents in the background, so the plugin logs a role's reply when the child session goes idle.

The same plugin file serves as the repository's own copy, `.opencode/plugins/ariadne-area-hook.js`. It finds `area-hook` next to itself when loaded from a clone and in `.ariadne/bin` when vendored, and the clone's copy stands aside for a vendored one, as the Claude Code plugin's hook does for `.claude/settings.json`.

### GigaCode

GigaCode CLI, a fork of Qwen Code, also runs the same skills, prompts and Python hooks. Its hooks are command hooks in Claude Code's shape, configured in `settings.json`, so no plugin is needed: `gigacode/hook` is a short script that renames GigaCode's tools (`write_file`, `edit`, `read_file`, `agent`) and arguments to Claude Code's before it runs `area-hook` or `progress-hook`. A hold stays exit code 2. A report after an edit is returned as `additionalContext`, because exit code 2 after a tool can mark a finished edit as failed. `gigacode/install` links the skills into `~/.gigacode`, rewrites `agents/*.md` into GigaCode's agent format with GigaCode's read-only tools for the roles that write nothing, and merges the hooks into `settings.json`, keeping everything else there.

`memory/install --gigacode` copies the same script to `.ariadne/bin/gigacode-hook` and registers it in the repository's `.gigacode/settings.json`. The clone's copy stands aside where that registration exists.

### Codex

Codex CLI runs the same skills, prompts and Python hooks. Its hooks are command hooks in Claude Code's shape, read from `hooks.json` in Codex's home folder or a trusted project's `.codex/`, so no plugin is needed. Its tools are what differ: every edit is one `apply_patch` call carrying the patch text, files are read through the shell, and subagents start with `spawn_agent` and report through `wait_agent`. `codex/hook` turns these into the events `area-hook` and `progress-hook` already read: one Edit event per file in a patch, a Read event for each Markdown file a shell command names, an Agent dispatch for `spawn_agent`. `spawn_agent` gets no PostToolUse event, so the hook keeps the dispatches it has seen and, on SubagentStop, logs the reply against the dispatch whose message appears in the agent's transcript, else the oldest one of the same role. A hold stays exit code 2. A report after an edit is returned as `additionalContext`, because exit code 2 after a tool counts as a block in Codex.

Codex runs a new or changed hook only after the user trusts it with `/hooks`; Ariadne does not get around that. `codex/install` links the skills into Codex's home folder, writes `agents/*.md` as Codex agent role files with the agent body as `developer_instructions` (Codex ignores a role's sandbox setting, so the read-only roles rely on their instructions), and merges the hooks into `hooks.json`, keeping everything else there. `memory/install --codex` copies the same script to `.ariadne/bin/codex-hook` and registers it in the repository's `.codex/hooks.json`. The clone's copy stands aside where that registration exists.
