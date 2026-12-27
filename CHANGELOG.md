# Changelog

## 1.4.0 (2026-12-27)

Light mode
- A third mode below quick, for a couple of lines in one or two source files plus tests: at most two source files and about 20 changed lines, tests not counted, with no public interface, schema, config or dependency change and nothing that touches security-relevant code, concurrency or stored data. Ariadne steps aside except for the record: no brief, run folder, ledger, progress page or change note (`references/light.md`).
- The area hook stays on, so the decisions of any area the edit touches are still shown before it lands. An entry the change only makes untrue is updated in the same commit; a reversal is a conflict, and an agreed override continues in quick mode.
- The agent runs the tests covering the touched files, commits, and replies in one line ending `updated <id> in <area file>` or `no decision affected`. The run log gets a `"mode":"light"` line.
- An edit that grows past the limit, or a failing test that can't be fixed within it, stops, keeps its changes uncommitted, and continues as a quick run. "light", "quick" or "full" picks the mode outright.

Shell writes are guarded too
- The pre-edit hook now also holds Bash commands that write into an area: `>` and `>>` redirects, `tee`, `sed -i`, `perl -i`, `mv`, `cp`, `install`, `ln`, `rm`, `touch`, `truncate` and `dd of=`, including inside `bash -c '...'` and after a `cd` in the same command. Globs are expanded and a folder counts as the files in it. A command that only reads, or writes outside every area, passes untouched, as do paths built from variables, which cannot be known before the command runs.
- In OpenCode the plugin does the same for the `bash` tool, honouring its `workdir`.
- The Claude Code matcher is now `Edit|Write|MultiEdit|NotebookEdit|Bash`, in the plugin and in the template. Running `install` again updates an older registration in `.claude/settings.json`.

Edits in worktrees and subfolders are guarded
- The hook checks each file against the record of the checkout it is in, not of the folder the session started in. A wave's tasks edit in worktrees, and until now none of those edits was shown a decision. In a worktree without a record, the main checkout's applies. Codex, GigaCode and OpenCode get the same.
- A session started below the repository's root finds the record.
- The plugin's copy of the hook, and the Codex, GigaCode and OpenCode checkout copies, stand aside only when the repository's own copy is registered and its script is there. In Claude Code it must also be registered in the folder the session started in, since Claude Code reads no other.

Keeping copied scripts current
- Every script `install` copies into a repository (`.ariadne/bin/*`, the OpenCode plugin, the Codex and GigaCode hooks) now carries an `Ariadne-Version:` line naming the Ariadne it came from.
- `install <repo> --check` lists the copied scripts that are older than the installed Ariadne, or carry no version, and exits 1 if there are any.
- `install <repo> --upgrade` rewrites those scripts in place and adds helpers `.ariadne/bin` gained since. It adds no adapter the repository did not have, leaves a script from a newer Ariadne alone, and touches no record, setting or git hook.
- `watch start` runs the check, so a pipeline run prints a `NOTE:` when the repository's scripts are behind. The agent raises it in the brief and runs the upgrade only once the user agrees.

Seen state in the repository
- What each session has read is kept in `.ariadne/state/seen/` instead of the system temp folder, so it survives the temp folder being cleared and stays with the repository. The folder ignores itself in git, and sessions untouched for two weeks are dropped. `ARIADNE_STATE_DIR` still overrides the location.
- The worktrees of a repository share the main checkout's, so a compaction clears them together.

Continuous integration
- GitHub Actions runs the test suite on every pull request and push to `main`: Python 3.9 (what macOS ships as `python3`) on Ubuntu 24.04, and Python 3.14 on the latest Ubuntu and macOS, with Node.js for the OpenCode plugin tests.
- The Codex role-file checks skip on Python before 3.11, which has no `tomllib`. The hooks themselves still run on 3.9.

License
- Ariadne is under the MIT license.

Fixed
- A checkout without the hook script had its edits refused, because Python exits 2 when it cannot open a file and 2 is how a hook blocks a call. Every registered command now checks for its script first.
- Running `install` again keeps `.ariadne/config.yaml`. With `--areas` it replaced the file, dropping `models:` and `watch:`; without it, it started a second record in `docs/areas` for a repository that keeps its own elsewhere. Lines added to `.ariadne/.gitignore` stay too.
- Full mode committed the approved note before it made the branch, so the note could land on `main`. Every mode now gets on a branch before its first commit, unless the project commits straight to `main`.
- The reviewer agent's frontmatter was not valid YAML, so a strict parser refused it. A test checks every agent and skill.
- The progress page could show a wave that hit its fix limit as passed instead of stopped, when a clean review from before the fixes was still the latest of its kind. Only reviews with findings decide now. This also made a progress-page test fail at random.
- `watch start` could say the page did not start on a Mac, because Python looked up the server's name first and that took longer than the wait. It no longer looks it up.
- The README said the hook checks before every edit. It holds the first edit in each area, once per session.

Upgrading
- Run `install` again in a repository onboarded before this release. It refreshes the scripts and updates the hook's matcher and commands in the settings; `--upgrade` refreshes the scripts only.
- In Codex, trust the changed hooks again with `/hooks`. If you installed from a checkout, rerun `codex/install` or `gigacode/install`.
- Scripts copied before this release have no version line, so `--check` reports them all as unstamped until the first `--upgrade`.

Known limits
- Writes made by a program the hook cannot read, such as `python -c`, a script, `git checkout -- file` or `git mv`, are not guarded. Codex and GigaCode still guard only their patch and edit tools.

## 1.3.0 (2026-12-08)

Committed change notes
- A full run's note is now written to `docs/changes/<date>-<slug>.md` and committed on its own once approved, so the plan sits in the PR from the first commit and the reasoning behind a change outlives its branch. `watch start --mode full` names the path as a `note:` line in the ledger and prints it. `changes:` in `.ariadne/config.yaml` picks another folder; `notes: off` keeps the note untracked in the run folder, as before.
- At Record the note gets an `## Outcome` section: what was built against the plan, the rulings, how verification went, and the final review's result. It is committed with the record entries.
- Proposed entries link `Source:` to the note, relative to the area file, so the link works after the branch is deleted. Prior work reads a note only by following such a link from an entry that bears on the request, one hop. The changes folder is never read any other way, and a note is never edited by a later change.
- Quick mode commits no note: its brief and commit message carry the reasoning.
- The progress page and the progress hook read the note from the ledger's path.

Grill for new features
- A new feature or new behaviour is clarified by interview (`references/grill.md`): one question at a time, ordered so a decision others depend on comes first, each with a recommended answer, the other ways weighed and what they cost, and an honest running count. Facts the code or the record can answer are looked up, not asked. Bug fixes, refactors and migrations keep numbered rounds.
- "grill me", "brainstorm" or "talk it through" asks for it on any change, quick mode included. "enough" or "your call on the rest" ends it, and the remaining recommendations are taken and marked `(assumed)`.
- Each answer is logged to the ledger as `Decision: D-n ...`. The interview closes with the design in one message, which becomes the note's Decisions and Deferred.
- When nobody will answer, nothing is grilled.
- The progress page has a Grill step, shows "Needs you" while it waits for an answer, and counts the decisions made.

Motion on the progress page
- A thread runs along the rail from the current step toward the next, and the current step breathes. A step waiting on you breathes slower, in orange.
- Check marks draw themselves when a step or a wave finishes, and the line between waves fills downward.
- Rows being built shimmer, in orange while being fixed. A thin bar sweeps under the "now" line while work is going on.
- "What's being built" has a bar that fills as pieces are done, and the summary card gets a single sheen when the run finishes.
- Every loop takes its phase from the clock, so a page update never restarts it. With reduced motion set, all of it is off.

## 1.2.1 (2026-12-08)

Merging the record
- `memory/area-merge` resolves merge and rebase conflicts in the areas folder by entry instead of by line. An entry changed on one side takes that side. Two new entries that took the same id both stay: the one already on the shared branch keeps it, the other gets the next free number, and the references its side wrote follow. Index rows merge their terms and globs. An entry both sides changed, or one a side removed, is left for a person. In a rebase, renumbering carries into the later commits.
- The pipeline's new `references/merge.md` says how agents handle a record conflict: run the helper, fix what a renumbering touched elsewhere, put each real conflict to the user by entry id with who changed what, and run the linter after every merge that touched the record, clean or not.
- The record's `README.md` template gets a short Merging section, so agents without Ariadne know the rule too.

Syncing branches made before the record
- `memory/area-sync --onto <branch>` lists what one branch changed since it split off, by area, with files in no area, the documents it added and its authors. `--merge <commit>` does the same for a branch already merged.
- Onboarding gets a "Syncing a branch" section: when a branch cut before onboarding merges the shared branch in, Ariadne checks its changes against the record, maps its unmapped folders, distils the documents it added, and commits the result with an `Ariadne-Synced:` trailer. The rest of the repository is not onboarded again.
- `memory/install` vendors both helpers to `.ariadne/bin`. A repository onboarded earlier gets them by running `install` again, which never overwrites its record or settings.

Progress page in quick mode
- The page no longer shows "Needs you" on the brief while the change is being built. Only the agent's own `watch step test` moved a quick run past the brief, and quick mode starts no agents for the hook to see, so a step marked late left the page behind the work. The progress hook now also runs after each edit: the first edit after the brief moves a quick run to Failing test when the file looks like a test, and to Build otherwise.
- Quick mode has a Build step between Failing test and Checks.
- In full mode, the first edit to the run's `note.md` moves the run to Change note, and the first executor dispatched after the note moves it to Waves.
- The page shows the furthest step reached, so a step the agent marks after the hook moved past it never sends the page backward.
- The skill tells the agent to mark each step before starting its work.
- OpenCode, Codex and GigaCode send their edits to the progress hook too. Rerun `codex/install` or `gigacode/install` to register it; OpenCode picks it up from the clone.

Progress page: waves stuck on Fixing
- A wave no longer stays on "The checks found a problem. Fixing it" after the run has moved on. When the last logged check had findings and no clean recheck followed (the orchestrator ruled a finding wrong or fixed it itself), its pieces stayed on Fixing and never counted as done. The pipeline only moves past a wave once it passes, so the page now counts such a wave as passed. A wave that stopped after two fix rounds keeps its stopped state.
- A wave whose pieces have not started reads "Getting ready to build" instead of "Building".

## 1.2.0 (2026-12-01)

Brief before the first edit
- Before it changes any file, the pipeline now sends a brief and waits for an answer: prior work, the Mode line with the files and areas it expects to touch, the plan, why, the main alternative it passed over ("Instead of", required), and in quick mode the failing test it will write. Any reply that keeps the plan is the go. In full mode the brief carries the first round of clarifying questions.
- A reply that picks the alternative makes the run size itself again, and the choice is put to the record's gate as a candidate entry.
- Nobody answering: the brief is sent and the run carries on.
- The progress page has a Brief step in both modes and shows "Needs you" while the brief waits.

Record proposal at the end of every run
- Every run ends by proposing record updates with their exact text: entries in the touched areas that the change made stale (by the README's three ways of changing an entry), and new decisions found in the answer to the brief, rulings, or an unwritten rule a bug broke. "yes" writes them as their own commit.
- "Nothing to change" now names the entries checked.

GigaCode support
- `gigacode/install` installs Ariadne into GigaCode CLI from a clone of this repository: links to both skills, the five roles as GigaCode agents, and hooks merged into `~/.gigacode/settings.json`. `--project` installs into one repository, `--cheap`, `--mid` and `--top` set models (the scout defaults to GigaCode's `fast` model), `--uninstall` removes it all and leaves the rest of `settings.json` as it was.
- `gigacode/hook` runs the same Python hooks as Claude Code on GigaCode's hook events: it holds the first edit in an area, counts reads of the record, reports a record that fails its checks, forgets what was seen after a compaction, and logs subagent dispatches and replies for the progress page.
- Read-only roles get only GigaCode's reading tools and the shell.
- `memory/install --gigacode` vendors the hook as `.ariadne/bin/gigacode-hook` and registers it in `.gigacode/settings.json`. It does this on its own when the repository already has `.gigacode/` or `GIGACODE.md`. The copy run from the clone stands aside where the repository has its own.
- The skills name GigaCode's tools and agents where they differ.
- Tested in live Qwen Code 0.29.1 sessions, which GigaCode is forked from: held edits, reads, the record check, and a background agent's dispatch and reply. Not yet run in GigaCode itself.
- Logs a background agent's reply when it stops, as newer versions run named agents in the background.

Codex support
- `codex/install` installs Ariadne into Codex CLI from a clone of this repository: links to both skills, the five roles as Codex agent roles (`agents/*.toml`), and hooks merged into `hooks.json` in `$CODEX_HOME` (default `~/.codex`). `--project` installs into one repository's `.codex/`, `--cheap`, `--mid` and `--top` set models, `--uninstall` removes it all and keeps other hooks. Codex runs the hooks once the user trusts them with `/hooks`.
- `codex/hook` runs the same Python hooks as Claude Code on Codex's hook events: it holds the first `apply_patch` in an area, counts a shell command that names an area file as reading it, reports a record that fails its checks, forgets what was seen after a compaction, and logs `spawn_agent` dispatches and their replies (from SubagentStop) for the progress page.
- `memory/install --codex` vendors the hook as `.ariadne/bin/codex-hook` and registers it in `.codex/hooks.json`. It does this on its own when the repository already has `.codex/`. The copy run from the clone stands aside where the repository has its own.
- The skills name Codex's tools and agents where they differ, onboarding writes `AGENTS.md` in Codex, and its cold-start check runs with `codex exec` there.
- Tested with Codex CLI 0.172.0 driven by a scripted stand-in model: the edit hold, shell reads, the lint report, subagent logging, the repository's own hook and the clone's copy standing aside. Not yet run with a real model.

## 1.1.0 (2026-12-01)

OpenCode support
- `opencode/install` installs Ariadne into OpenCode from a clone of this repository: links to both skills, the five roles as OpenCode agents, and a plugin. `--project` installs into one repository, `--cheap` and `--mid` set models for the cheaper roles, `--uninstall` removes it all.
- `opencode/ariadne.js` runs the same Python hooks as Claude Code on OpenCode's tool calls: it holds the first edit in an area, counts reads of the record, reports a record that fails its checks, forgets what was seen after a compaction, and logs subagent dispatches and replies for the progress page. It supports OpenCode 2's plugin API and OpenCode 1's object form.
- Read-only roles get `edit: deny` in OpenCode.
- `memory/install --opencode` vendors the plugin as `.opencode/plugins/ariadne-area-hook.js`, so the repository guards edits for anyone using OpenCode. It does this on its own when the repository already has `.opencode/` or `opencode.json`. The copy loaded from the clone stands aside where the repository has its own.
- The skills name OpenCode's tools and agents where they differ, and onboarding writes `AGENTS.md` and runs its cold-start check with `opencode run` there.

Progress page
- A part built by a background agent no longer shows as built the moment it is dispatched. Claude Code returns a background Agent call as soon as the agent starts, and the hook took that return for the reply, so every task in a wave read "Built" after a few seconds and its time stayed near 0:00. The hook now logs that return as a launch and writes the reply when SubagentStop fires for the agent, so status and durations follow the agent's real finish. The plugin registers the hook on SubagentStop.
- An agent that hands its report back with SubagentHandback, as in auto mode, has its status and finding counts read from that report instead of from its closing words.

## 1.0.0 (2026-11-30)

First official release.

Model tiers
- Verifier and reviewer run on the session's own model instead of a named one, so the top tier follows whatever the user chose. Scout stays on the cheapest model, executor and checker on the mid tier.
- A project can override a role's model with a `models:` block in `.ariadne/config.yaml`. There is no script for this.

Live progress page
- `scripts/watch` serves a local page that follows a run as it happens, in plain language: the stage it is at, one sentence on what is happening now, each part being built with its status, and a collapsed history. Standard library only, bound to 127.0.0.1, it exits on its own once runs go idle.
- Both modes open a run folder with `watch start` and mark steps with `watch step`. Quick mode now keeps a ledger.
- A plugin hook on the Agent tool logs each role dispatch and reply to `events.jsonl` in the run folder.
- The run log line carries the run's slug.

## 0.1.2 (2026-11-30, not tagged)

Fixes from a rerun of the onboarding trial on 0.1.1.

Area map
- 0.1.1 asked for every file in exactly one area, which produced an index of 17 KB and 413 globs on a frontend laid out by kind of file. Overlap between a broad area and a specific one is now allowed, name fragments gather a responsibility across layer folders, tests and docs stay unmapped, and `!` is only for generated files.
- `area-lint` rejects an area with more than 15 globs and a record file that does not end with exactly one newline. `--coverage` groups unmapped files two folders deep.
- Areas are named after the folder or package that holds most of them, so names repeat between runs.

Onboarding
- Runs in a checkout of the merged baseline, so unmerged documents and code are simply absent. Baseline candidates are judged by remote refs, and candidates at one commit count as one.
- Every dispatch carries the repository root, and all paths are absolute.
- `Source:` may cite a commit where the reason is in a commit body.
- Open questions repeated across areas are merged before the second stop.
- The cold-start check runs in a clean checkout of the commit, and its request is checked against the code first.

## 0.1.1 (2026-11-29, not tagged)

Fixes from a trial of onboarding run three times on one real repository.

Installer
- The copied scripts carry headers that exempt them from the host's formatter and linters, and a lint finding in `area-lint` is fixed.
- The commit-time linter is installed through git's own hooks path, so it works in a linked worktree, and it stands aside in checkouts without a record.
- With the pre-commit framework, the installer prints the hook to add and installs no git hook.
- It says when the hook registration is ignored by git.

Hook
- The plugin now registers the hook too. It stands aside where the repository has its own copy, so a repository that ignores `.claude/` is still guarded for anyone with the plugin.

Record format
- A glob starting with `!` excludes paths. `area-lint --coverage` reports files per area, files in more than one area and files in none.
- In force covers a choice not to build something; Tried and dropped is only for what was built and removed. `Retry only if:` is written only when known.

Onboarding
- Establishes the merged baseline first and passes it to every distil agent; work ahead of it is pending.
- Defines what a source document is, and what counts as a written reason.
- Each document has one home area. Proposal ids are final. Evidence sits outside entries.
- The second stop shows one line per entry and at most five open questions per area.
- The cold-start check runs in a session that loads only the project's own settings.

## 0.1.0 (2026-11-28)

First release, built from the v2 design.

- Memory module: area file format, templates, `area-lint`, the pre-edit `area-hook`, and an installer.
- `ariadne-onboard` skill with a distil brief.
- `ariadne` pipeline skill: prior work, conflicts, quick and full mode, recording, catch-up.
- Full-mode references, five role prompts and named agents, `note-lint`, `review-package`.
