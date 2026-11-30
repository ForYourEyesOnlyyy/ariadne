# Ariadne

A development pipeline for coding agents. It reads the project's recorded decisions before it builds, sizes its effort to the request, and updates the record when it finishes.

The design and its reasoning are in [docs/design.md](docs/design.md).

## What is here

| Path | What it is |
|---|---|
| `skills/ariadne/` | The pipeline: prior work, conflicts, quick and full mode, roles, recording |
| `skills/ariadne-onboard/` | Starts a repository's record from the specs, plans and ADRs it already has |
| `memory/` | The memory module that onboarding installs into a repository: the pre-edit hook, the linter and the templates |
| `agents/` | Thin named agents for the pipeline's roles |
| `tests/` | Tests for the scripts and for the skill files' size limits |

## How it works

A repository keeps a small record in `docs/areas`: an index of code areas, and per area the decisions in force and the approaches tried and dropped, a few lines each, linked to the document they came from.

- **The pipeline reads it first.** Before planning, the agent reads the matching areas and says what bears on the request. On a conflict it stops and waits for agreement to that entry by id.
- **A hook stands behind that.** If an agent is about to edit code in an area whose record it has not read, the tool holds that one edit and shows the entries. It is silent otherwise, and it works with no skill loaded.
- **A linter keeps the format.** It runs after an agent edits the record, at commit, and in CI.
- **You can watch a run.** Each run opens a small local page that shows, in plain words, which stage the change is at, what is happening right now and what is being built, updating live.
- **The record is plain markdown.** There are no commands to run. Reading is opening a file; writing is an edit reviewed with the code.

## Install

In Claude Code:

    /plugin marketplace add ForYourEyesOnlyyy/ariadne
    /plugin install ariadne --marketplace ForYourEyesOnlyyy/ariadne

Or for one session: `claude --plugin-dir <path to this repository>`.

Then, in the repository you want to work in, ask for onboarding once ("onboard this repo to Ariadne"). After that, ordinary requests to change code go through the pipeline.

Requires Python 3 and git. OpenCode is not supported yet.

## Tests

    python3 -m unittest discover -s tests
