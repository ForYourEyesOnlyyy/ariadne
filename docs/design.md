# Ariadne and Stadion: handoff

A self-contained description of two things, written so both can be rebuilt from scratch without the existing code:

- **Ariadne**: a skill (a set of instructions and small scripts) that drives an AI coding agent through implementation work. It reads the project's recorded decisions first, sizes its effort to the request, and leaves a record behind.
- **Stadion**: a benchmark that compares setups of a coding agent on the same fixed tasks, scoring correctness, cost, memory behaviour and implementation quality.

They are separate projects. Stadion is settled first and on its own; Ariadne is then measured with it and tuned from what it shows.

Naming: Ariadne gave Theseus the thread that let him find his way through the labyrinth; the recorded history is that thread. A stadion was both the Greek footrace and the fixed distance it was run over: every competitor runs the same course.

---

## Part 1. The problem

Observed on a real project that used a spec-then-plan pipeline (the superpowers plugin with a thin "waves" layer on top):

1. **No memory.** Each feature left a dated spec and a dated plan that no later feature read. There were about sixty such files with no index. To find out whether something had been tried, an agent had to grep, so in practice it went to the code and re-implemented things that had already been tried and dropped. The reasons existed but nothing led an agent to them.
2. **Token waste.** 29 plans totalled 22,319 lines. The largest was 2,503 lines, 1,700 of them inside code blocks: the planner wrote the code and the implementer wrote it again. A core task got two reviewers, a fix and a re-review; each wave added a design review. One feature left about 1.5 MB of briefs, reports and review packages.
3. **Ceremony goes unused.** Tools such as OpenSpec solve the memory problem on paper, but they need special commands and work best when adopted at the first line of code. On an existing repository, under time pressure, the commands are skipped.

Goal: one skill that owns the path from request to merged work, keeps a small durable record per area of the codebase, reads that record before it builds without anyone having to remember a command, and spends fewer tokens than the old stack for the same or better result. "Better" is measured, not asserted.

## Part 2. Design principles

- **Memory is a step of the pipeline, not a command.** Reading history is the first step of every request; writing it is the last. A step that only works if someone remembers it does not count.
- **Cost follows size.** A small change is built by the main agent alone. Only large changes get notes, subagents and reviews.
- **Record why, not what.** The project's own docs say what the system does. The record holds decisions, their reasons, and what was tried and dropped.
- **Few entries.** An entry is written only when a decision is hard to reverse, would surprise a reader without context, and came from a real trade-off. Most changes produce none. A record full of routine choices stops being read.
- **Plans hold no code.** A mechanical linter enforces it, because a written rule was already in the old tooling and was ignored.
- **Review effort follows risk.** One check before code, one verifier per wave, heavier review only where a task is tagged risky.
- **Small prompts.** The main file stays under about 250 lines; each reference loads only when its step runs; each role prompt is under 80 lines.
- **Plain files.** Markdown and a few scripts. No CLI, database, server, roadmap or milestone files.
- **Opt-in per repository.** The memory steps run only where the index file exists.

Rejected approaches: keep layering on the third-party plugin (it drifts, and the cost sits in parts you do not control); adopt GSD (artefacts organised by phase, so lookup is still a search; prompts of 12,000 to 93,000 characters; needs Node); adopt OpenSpec (ceremony, dated archive).

### What was borrowed, by mechanism

| Mechanism | Source | Where it lands |
|---|---|---|
| Rounds of numbered questions, each with a recommended answer worded so "yes" accepts it; facts are looked up, never asked | Matt Pocock's grilling skill | Clarify |
| "If everything is in the request, just do it"; approval before building | superpowers brainstorming | Clarify exit |
| Numbered decisions, discretion, deferred ideas | GSD context file | Top of the change note |
| Tasks as directive prose with files, a check and a done condition; no code blocks | GSD planner | Tasks in the change note |
| Signatures and assertions, not bodies | superpowers writing-plans | Contracts between tasks |
| One checker before code; BLOCKER / WARNING / INFO | GSD plan checker | Check |
| Status word, short reply, full report in a file | superpowers subagent-driven development | Executor contract |
| Goal-backward verification that does not trust reports | GSD verifier | Verify |
| Review from a diff package, never from a description | superpowers, earlier own work | Review package script |
| Entry gate: hard to reverse, surprising, real trade-off | Pocock's ADR gate | Record |
| Dependency-honest waves, one owner per shared file, a worktree per task | earlier own work | Execute |

Left behind: session-start hooks that inject text into every conversation, "1% chance" pressure wording, a reviewer for every mechanical task, rationalisation tables, roadmap and milestone files.

---

## Part 3. Project memory

Two kinds of file, in `docs/areas/` by default (configurable with one key, `areas:`, in `.ariadne/config.yaml`).

### The index: `docs/areas/INDEX.md`

One table row per area:

```markdown
| <area>.md | <terms a request would use, comma-separated> | <path globs> |
```

It is matched two ways: the wording of a request against the terms, and the paths of files about to change against the globs. The second lookup matters because a request's wording often matches nothing while its files do.

### An area file: `docs/areas/<area>.md`

```markdown
# <Area>

Paths: <same globs as the index row>
Updated: YYYY-MM-DD

## In force
### <area>-<n>: <decision in one sentence> (YYYY-MM-DD)
What: …
Why: …
Rejected: … (each alternative with its reason)
Supersedes: <id>
Related: <id>, <id>
Source: <change, PR or document>

## Tried and dropped
### <area>-<n>: <approach> (dropped YYYY-MM-DD)
Tried: …
Dropped because: …
Retry only if: …
Source: …

## Changes
- YYYY-MM-DD `<branch>`: one line.
```

Rules:

- An entry is about six lines at most.
- Ids are `<area>-<n>`, stable, never reused, never renumbered, because other entries and old notes point at them.
- `Related:` may point into other area files. A reader follows it one hop and no further. This gives a light graph without a graph tool.
- `Supersedes:` links a successor to what it replaced.
- "Changes" is a one-line log of every change that touched the area; it is how routine work is recorded without creating entries.

### Overrides

When a change goes against a recorded entry with the user's agreement:

- **Replaced entirely:** write the successor under In force with `Supersedes: <old id>`; move the old entry, id unchanged, to Tried and dropped, keeping its original What and Why and adding why it was changed.
- **Still holds for part of the code:** the old entry stays In force with its scope narrowed; the new entry says what it covers; they point at each other with `Related:`.
- **A dropped approach retried and kept:** new entry In force with `Supersedes: <dropped id>`, saying which "Retry only if" condition now holds; the dropped entry gains one line, `Retried as: <new id>`.

Nothing is deleted and nothing is edited to say the opposite.

### Known limits

- A record written on a feature branch is invisible from other branches until merge.
- Work done outside the pipeline relies on a rule in the project's instruction file ("read the area file before changing an area").

---

## Part 4. The pipeline

```
request
   │
   ▼
Step 0  Prior work  (always, before anything else)
   │      read index → matching area files → Related one hop
   │      tell the user what bears on the request
   │
   ├── conflict with a recorded entry?  → STOP, show the entry by id, wait
   │
   ▼
Choose mode by size  →  prints "Mode: quick (…)" or "Mode: full (…)"
   │
   ├── QUICK: the main agent builds it                 ├── FULL:
   │     locate code, re-match paths                   │   1 Clarify
   │     failing test → make it pass                   │   2 Change note (+ linter)
   │     project checks                                │   3 Check → user approves once
   │     Record (usually one Changes line)             │   4 Execute  ┐ per wave
   │     commit, run log, report                       │   5 Verify   ┘
   │                                                   │   6 Record
   │                                                   │   7 Final review, run log
```

### Step 0: prior work

Runs for every request. The agent reads the index, the matching area files, and the entries that could constrain the request, then tells the user in a few lines: which files it read, each relevant entry by id with one line on how it bears on the request, and whether there are conflicts.

### Conflicts

A request conflicts with the record when it repeats something under Tried and dropped, reverses something In force, or adopts an alternative an entry lists as Rejected.

The agent stops before changing any file, shows each conflicting entry by id with its reason, says what in the request conflicts, offers the choices with a recommendation, ends its turn and waits. Going against an entry needs the user's explicit agreement to that entry, named by id; it is never one item in a list of clarify questions, and "yes to all" does not cover it.

This is the behaviour the whole skill exists for. It is the one place the wording is deliberately strong.

### Choosing the mode

Size alone decides. Quick when one agent can hold the whole change, meaning all of: about three source files or fewer plus tests; one area; no storage format or public interface beyond what the request spells out; no parts worth building in parallel. Otherwise full. When unsure, start quick and switch, saying so, the moment the change outgrows the test.

An agreed override does not by itself force full mode. (The first draft did force it, which turned a one-line change into six subagent dispatches.)

### Full mode, step by step

1. **Clarify.** If the request leaves nothing open, say so and move on. Otherwise rounds of numbered questions, each with a recommended answer. Facts come from the code, never from the user. Ends by stating the shared understanding; it does not wait for a separate confirmation, because the note is the one approval.
2. **Change note.** One file replaces spec and plan (format below). The main agent writes it itself: the contracts between tasks must sit in its own context, so there is no planner agent.
3. **Check.** One checker reads the note cold: every decision and acceptance line covered by a task, dependencies and file ownership honest, every task has an automated check, tags plausible, no code. BLOCKER and WARNING force a revision, two rounds at most. Then the user approves.
4. **Execute.** Tasks in waves. A wave is a set of tasks with no dependencies among them and no file in common, dispatched in parallel, each in its own git worktree. A consumer goes one wave after its producer. Each shared file has exactly one owner. Worktrees and task branches are removed after the wave merges.
5. **Verify.** After a wave is merged and the test suite is green, one verifier works backward from the acceptance lines and decisions to evidence in the diff and by running checks. It marks each id MET, NOT MET, UNPROVEN or LATER. Tasks tagged risky also get a quality reviewer; waves tagged for design review get a design reviewer. One fix agent per wave, two fix rounds at most. A wave's verification gates the next wave.
6. **Record.** Collect the note's decisions and the ledger's `Ruling:` lines, apply the entry gate, write or move entries, append the Changes line, update the index.
7. **Final review.** One review of the whole branch for problems that span waves. Skipped on a one-wave branch, where the wave verification already read the same diff. Then the run log line.

### The change note

```markdown
# <Change>

Request: <the user's words, short>
Prior work: <entry ids consulted; which are overridden and why>

## Decisions
D-1: <decision> (user)
D-2: <decision> (my call)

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

Tags: a task is `risky` when it changes an interface used outside the task, a persistence schema, security-relevant code or concurrency. A wave is `design-review: yes` when a task changes a public interface. Tags can be raised during execution, never lowered.

### Roles

| Role | Does | Model tier |
|---|---|---|
| Orchestrator (main agent) | Prior work, clarify, writes the note, merges, records | the session's model |
| Scout | Read-only mapping of several areas at once | cheapest fast |
| Executor, fix agent | Builds one task; reads the note's header and its own task only | mid |
| Checker | Audits the note before approval | mid |
| Verifier | Goal-backward verification of a wave | most capable |
| Quality reviewer | Risky tasks; final review | most capable |
| Design reviewer | Waves tagged for design review | most capable |

Contracts:

- Every dispatch starts with the absolute path of the role's prompt file, then its inputs as paths. Paths, not pasted contents and not the orchestrator's account of the change.
- An executor replies with a status word (DONE, DONE_WITH_CONCERNS, BLOCKED, NEEDS_CONTEXT), at most 15 lines, and the path of its report.
- Checker, verifier and reviewers write no files. Their reply starts `BLOCKER <n>, WARNING <n>, INFO <n>`, then one line per finding. BLOCKER and WARNING reopen work; INFO goes to the ledger.
- Reviews are done from a diff package produced by a script, never from a description.
- Roles ship as named agents so a harness can count dispatches by role.

### Working paper and logs

- `.ariadne/work/<slug>/`: note, ledger, reports, review packages. Untracked, deletable when the branch is finished.
- Ledger: appended as things happen, including `Ruling:` lines for decisions made mid-flight. After a context compaction the agent trusts the ledger and `git log` over recollection; dispatching finished work twice is the most expensive mistake.
- Run log `.ariadne/runs.jsonl`: one JSON line per run with mode, tasks, waves, dispatches by role, fix rounds, findings by severity, wall time, skill version. This is the measure on real work, as opposed to the benchmark.

### Running unattended

When nobody will answer: a request that conflicts with a recorded entry is not built, and the conflict is the run's result; clarify takes its own recommended answers and records each as "my call"; the note counts as approved when the checker passes; the final report lists every assumed answer.

### Red flags the skill lists for itself

A file changed before the prior-work message; a conflict built over in the turn that reports it; an override taken from "yes to all"; an override built with the old entry left untouched; no Mode line; quick mode continuing after the change outgrew it; work declared finished before Record.

---

## Part 5. Onboarding an existing repository

A separate skill, `ariadne-onboard`, because it runs once per repository and can be repeated to add or correct.

1. **Inventory.** Find design docs, specs, plans, ADRs, proposals, changelogs, ledgers, agent notes and `git log`. Report what exists before using it.
2. **Area map.** Propose areas, their request terms and path globs from the code structure. The user confirms or edits. First stop.
3. **Skeleton.** Write the index and empty area files. The repository is usable from here.
4. **Distil.** One agent per area, from the sources assigned to it. Each entry cites its source and passes the entry gate. Before an entry goes under In force, the agent checks that the code on the integration branch still does what the entry says; otherwise it goes to Tried and dropped or is left out and reported.
5. **Review.** The user reads the In force lists. Second stop. Unverified items are listed separately, never written as fact.
6. **Wire in.** Add to the project's instruction file the rule for work outside the pipeline, and a row in its docs checklist if it has one.

It never reconstructs reasons from code alone, never moves or deletes its sources, refuses to run unattended, and treats work on unmerged branches as pending.

**Cold-start check** that ends it: given only the repository and a request that contradicts a recorded decision, a fresh agent reports the decision before proposing anything.

---

## Part 6. Packaging

```
skills/ariadne/SKILL.md            the pipeline, modes, roles, red flags
skills/ariadne/references/         one file per full-mode step: clarify, note, check, execute, verify, record; opencode
skills/ariadne/prompts/            executor, checker, verifier, reviewer (three lenses), scout
skills/ariadne/scripts/            note-lint, review-package, ariadne-model
skills/ariadne-onboard/            SKILL.md, distil brief, index and area templates
agents/claude/, agents/opencode/   thin files: name, model, tools, pointer to the prompt
tests/                             shell tests for the scripts
install.sh, plugin manifest, README, CHANGELOG
```

Runs on Claude Code and OpenCode. Model tiers, not model names, in the skill; a small script maps roles to models per project.

---
---

## Part 8. Order of work for a rebuild

1. **Stadion first.** Fixture, tasks with reference solutions, runner, scoring. Run the arms that already exist (`none`, `superpowers`, and any earlier skill). Read the results and the judged diffs by hand until the benchmark is trusted. Calibrate cost with one run per arm on each large task before deciding repetitions.
2. **Ariadne.** Memory format, then the main skill, then role prompts, then the linter and scripts, then onboarding. Review it two ways: against the design, and by a cold read that walks it through each benchmark request without seeing the design, to find where an agent would guess, skip the history, or do too much for a small change.
3. **Measure Ariadne with Stadion.** Then optimise from the results, one change at a time, re-running the affected tasks.
4. **Onboard a real repository** and run the cold-start check.

Keep the two apart while building. A skill written next to its benchmark drifts toward the benchmark's six tasks.

## Part 9. Open questions

- Is the quick/full boundary right? It is a judgement written as a test; the benchmark's `2-tags` and `5-planner` sit on either side of it.
- Fewer reviewers is a real risk. The risky tag, the checker and the benchmark are mitigations, not a guarantee.
- Does a third-party skill that is driven only by a session hook fire reliably on small requests? If not, that arm's small-task results mostly measure the bare model.
- The fixture is small and synthetic. It catches regressions and gross differences; behaviour on real work shows only in the run log.
- How many repetitions per arm are needed before a difference on the large tasks means something has not been established.
- OpenCode has not been exercised by the benchmark at all.
