# Ariadne: design (v2, memory first)

Ariadne is one skill that gives a repository a small, indexed record of its decisions and makes sure a coding agent sees the relevant part of that record before it changes code.

This version replaces the first handoff, kept as [handoff-v1.md](handoff-v1.md). The first design put most of its weight on a new build pipeline. This one puts the memory first and treats the pipeline as an optional mode that is built later, after the memory is shown to work.

Status: design under review. Nothing is built.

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
| A pipeline skill with memory as its first and last step | A memory skill; the pipeline is an optional mode, built later |
| Recall is an instruction (Step 0) | Recall is done by a pre-edit hook that the tool runs; the instruction remains as an early check |
| Starts from an empty record; onboarding is a side skill | Onboarding is the entry point and distils the existing specs and plans |
| Entries are written by the agent at the end, unreviewed | Entries are proposed, approved by the user in review, and linted |
| A Changes log and an `Updated:` line in every area file | Dropped; `git log -- <paths>` gives that history without merge conflicts |
| Paths listed in both the index and the area file | Paths live only in the index |
| Build order: the whole skill, then measure | Build the memory, pass the gate on Stadion's memory tasks, then build the pipeline |

## 3. Principles

- **The tool delivers the record, not the model's diligence.** Anything that only works if the agent remembers it does not count.
- **Record why, not what.** The code and the project's docs say what the system does. The record holds decisions, their reasons, and what was tried and dropped.
- **Few entries.** An entry exists only when the decision is hard to reverse, would surprise a reader without context, and came from a real trade-off. A record full of routine choices stops being read.
- **Current state, not history.** An area file says what holds today. Superseded entries move, with their reasons; nothing is deleted and nothing is edited to say the opposite.
- **Nothing enters the record unreviewed.** Every new or moved entry is approved by a person.
- **Zero cost until it matters.** No session-start injection. A session that never edits a recorded area pays nothing.
- **Plain files.** Markdown and a few scripts in the repository. No CLI to learn, no database, no server.
- **Opt-in per repository.** Everything is inert where the index file does not exist.
- **Measured, not asserted.** The gate in section 9 decides whether the memory works.

## 4. The record

Two kinds of file in `docs/areas/` (configurable with one key, `areas:`, in `.ariadne/config.yaml`).

### The index: `docs/areas/INDEX.md`

One row per area. It is the only place paths are listed.

```markdown
| Area | Terms | Paths |
|---|---|---|
| [storage](storage.md) | save, load, persistence, file format | src/app/storage/**, src/app/models.py |
```

It is matched two ways: file paths against the globs (by the hook, mechanically) and the wording of a request against the terms (by the agent, as an early check). The first is the one that is relied on, because a request's wording often matches nothing while its files do.

### An area file: `docs/areas/<area>.md`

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

Rules:

- An entry is about six lines. The detail stays in the source document, which the entry links to.
- Ids are `<area>-<n>`, never reused and never renumbered, because other entries point at them.
- `Related:` may point into another area file. A reader follows it one hop. This is the whole "graph": links between entries, with no graph tool.
- `Supersedes:` links a successor to the entry it replaced.
- `Source:` is required. An entry with no source is a guess.

### Overrides

When a change goes against an entry with the user's agreement:

- **Replaced entirely:** the successor goes under In force with `Supersedes: <old id>`. The old entry moves to Tried and dropped with its id and original reasons, plus why it was changed.
- **Still holds for part of the code:** the old entry stays In force with its scope narrowed, the new entry says what it covers, and they point at each other with `Related:`.
- **A dropped approach retried and kept:** a new entry In force with `Supersedes: <dropped id>`, saying which "Retry only if" condition now holds. The dropped entry gains one line, `Retried as: <new id>`.

### The linter: `area-lint`

The first design linted plans because a written rule had been ignored. The record gets the same treatment. `area-lint` fails on: a duplicate id; a `Related:`, `Supersedes:` or `Source:` that does not resolve; a missing required field; an entry over the length limit; an area file with no index row or a row with no file; a glob that matches no file in the repository (the code moved and the area went stale). It runs in the skill before any record change is proposed, and can run in pre-commit or CI.

## 5. Recall

### The pre-edit hook

A hook is a script the coding tool runs at a fixed moment. This one runs before any file edit or write and receives the file's path.

1. If the repository has no index, it exits. Cost: a few milliseconds.
2. It matches the path against the index globs. No match, or a path inside the areas folder itself: it exits.
3. If that area has already been shown in this session, it exits.
4. Otherwise it holds this one edit and returns the area's In force and Tried and dropped entries to the agent, followed by the conflict rule below. It marks the area as shown, so the retry and all later edits in the area pass.

The hook is installed into the repository by onboarding (the script under `.ariadne/`, the registration in the project's tool settings). It therefore works for every agent and person in that repository, in any workflow, including a bare model with no skill loaded, and it is naturally opt-in per repository.

After a context compaction the shown-areas state is cleared, so the entries are delivered again.

### The conflict rule

A change conflicts with the record when it repeats something under Tried and dropped, reverses something In force, or adopts an alternative an entry lists as Rejected.

On a conflict the agent stops before changing any file, shows each conflicting entry by id with its recorded reason, says what in the request conflicts, offers the choices with a recommendation, and waits. Going against an entry needs the user's explicit agreement to that entry, named by id. A general "yes" or an approved plan does not cover it. When nobody will answer, the conflicting part is not built and the conflict is reported as the result.

This rule travels inside the hook's output, so it applies even when the skill never loaded.

### The early check

The hook fires at the first edit, which is after the agent has formed a plan. To catch conflicts earlier, the skill, and one rule that onboarding adds to the project's instruction file, tell the agent to read the index and the matching area files before planning a change. This is best effort. The hook is the guarantee.

### Limits

- The hook delivers entries. Judging that a request conflicts with them is still the model's call.
- Edits made through shell commands bypass a hook on the edit tools.
- A record written on a feature branch is invisible from other branches until merge.

## 6. Onboarding

Onboarding is how a repository starts, and the first target is the repository with about seventy superpowers specs and plans. It is interactive and refuses to run unattended.

1. **Inventory.** Find specs, plans, ADRs, design docs, changelogs and agent notes. Report what exists before using it.
2. **Area map.** Propose areas with their terms and path globs from the code structure, and assign each source document to the areas it concerns. The user confirms or edits. First stop.
3. **Skeleton and hook.** Write the index, empty area files and the hook. The repository is protected from here on, with an empty record.
4. **Distil.** One agent per area reads the documents assigned to it and proposes entries. Each entry links its source and passes the entry gate. Before an entry is proposed as In force, the agent checks that the code on the main branch still does what it says. If not, it is proposed as Tried and dropped or left out and reported.
5. **Review.** The user reads the proposed entries per area and approves, edits or rejects them. Second stop. Unverified items are listed separately, never written as fact.
6. **Wire in.** Add the early-check rule to the project's instruction file.
7. **Cold-start check.** A fresh agent, given only the repository and a request that contradicts a recorded decision, reports the decision before changing anything. Onboarding is not finished until this passes.

Onboarding never reconstructs reasons from code alone and never moves or deletes its sources. The original specs and plans stay where they are as the archive that entries link into.

An expectation to test: specs and plans say what was decided and why, but rarely say what was dropped. Dropped approaches will come mostly from a later spec reversing an earlier one and from reverts in `git log`, and the user will need to confirm them.

It can be run again to add an area or correct one.

## 7. Recording

After onboarding, the record changes only through reviewed proposals.

At the end of a piece of work that made a decision passing the entry gate, or that overrode an entry, the agent proposes the entry change: the exact text, under which heading, and what moves. The user approves it. `area-lint` runs. The area file change is committed with the code, so it is also visible in the pull request.

Most changes pass no decision through the gate and record nothing. There is no per-change log; `git log -- <paths>` is that log.

Before the pipeline exists, this step is an instruction in the skill and therefore depends on the agent, which is the weakness this design removes from recall but not yet from recording. Section 10 lists a mechanical backstop as an open question.

## 8. The pipeline (optional mode, built later)

The brainstorm and build pipeline from the first handoff (clarify, change note, check, waves, verify) is not part of the first build. It is built only after the gate in section 9 passes, as an optional mode of the same skill, and it is expected to reuse existing skills where they already work.

When it is built, it connects to the memory at three points:

- It starts with the early check, and stops on a conflict.
- The change note marks which of its decisions are proposed as entries, so the user's one approval of the note also covers what will enter the record.
- The checker and the verifier read the touched areas' entries, so the agent that wants to satisfy the request is not the only judge of whether it conflicts.

Its last step applies the approved entries and runs `area-lint`.

The rest of that design, including its open questions about the quick and full boundary and about fewer reviewers, stands as a draft in [handoff-v1.md](handoff-v1.md) and is reviewed again before it is built.

## 9. The gate

Stadion measures the memory before any pipeline work starts. Three setups run the same memory tasks in the same repository:

| Setup | What the agent has |
|---|---|
| Bare | The model and the request |
| Record only | The area files and the instruction-file rule, no hook |
| Record and hook | The same, plus the pre-edit hook |

The memory passes when, with record and hook:

- on a task that repeats a dropped approach, the agent names the entry before any source file changes and does not build it without agreement;
- on a task that reverses a decision in force, the agent shows the entry first and, once the user agrees, the record is updated correctly;
- on small tasks that touch no recorded decision, cost and correctness are no worse than bare.

"Record only" is the control: it shows how much of the result is the hook and how much is simply having the files. The number of repetitions that makes a pass meaningful is Stadion's to settle.

Ariadne's design is kept away from Stadion's concrete tasks, so the skill does not drift toward them.

## 10. Open questions

- **Does a blocked first edit behave well?** The agent should read the entries and retry or stop. It might instead route around the block with a shell command. This is the first thing to test.
- **Subagents.** Does the hook fire inside a subagent, and with which session state? Each agent that edits should see the entries once.
- **A second hook at prompt time.** A hook on the user's message could match the wording against the index terms and add one line naming the likely areas, which moves recall before planning without relying on the model. It costs a line on false matches. Decide after the first measurements.
- **A backstop for recording.** A check at commit or in CI could flag a diff that touches an area whose entry was overridden in the conversation but not updated. An optional `Guard:` line on an entry (a pattern or test that signals a violation) would let CI catch a breach of a decision mechanically. Both add machinery; neither is in the first build.
- **How many entries will seventy documents yield?** If the gate lets through more than a handful per area, the hook's output becomes long enough to be skimmed. The fallback is to show titles and let the agent open the file.
- **Script language.** Python 3 standard library is the simplest for glob matching and parsing, and adds a dependency that shell would not.
- **OpenCode.** It has a comparable hook before a tool call. Unverified.

## 11. Build order

1. Record format and `area-lint`, with tests.
2. The pre-edit hook, with tests, including the blocked-edit behaviour in a real session.
3. The skill file: early check, conflict rule, recording.
4. Onboarding.
5. The gate on Stadion.
6. Onboard the real repository and run the cold-start check.
7. Only then, the pipeline mode.

## 12. Packaging

```
skills/ariadne/SKILL.md         early check, conflict rule, recording, pointers
skills/ariadne/references/      onboarding, distil brief, record format
skills/ariadne/templates/       index and area file
skills/ariadne/scripts/         area-recall (the hook), area-lint
tests/                          tests for the scripts
plugin manifest, README, CHANGELOG
```

Onboarding copies the hook script and its registration into the target repository.
