<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo/ariadne-mark-dark.svg">
    <img src="assets/logo/ariadne-mark-light.svg" alt="Ariadne" width="120">
  </picture>
</p>

<h1 align="center">Ariadne</h1>

<p align="center">A plugin for Claude Code, OpenCode, GigaCode and Codex that helps coding agents remember why your code is the way it is.</p>

---

Coding agents forget. A new session doesn't know that your team tried a cache last spring and pulled it out, or that the database layout was picked for a reason. So the agent suggests the cache again, and you explain it again.

Ariadne gives your repository a short written record of those decisions. Before Claude changes any code, it reads the part of the record that covers that code. If your request goes against something you already decided, Claude stops and asks you first. When the work is done, Claude adds any new decision to the record.

The record lives in your repository as plain Markdown files. You can read and edit it yourself, and your team reviews changes to it along with the code.

## What you get

- **A record of decisions.** A folder, `docs/areas/`, with one file per part of your code. Each file lists what you decided and what you tried and dropped, with the reason and a link to where it came from.
- **A check before every edit.** A small hook pauses Claude the first time it tries to edit code in an area it hasn't read up on. Claude sees the decisions, then carries on. This works even when Ariadne isn't running.
- **A pipeline for changes.** Claude sizes up each request. Small fixes take a short path. Bigger features get a plan you approve, parallel builders, and reviews.
- **A live progress page.** A local web page shows what Claude is doing right now, in plain words.

## Install

You need [Claude Code](https://claude.com/claude-code), [OpenCode](https://opencode.ai) , [GigaCode CLI](https://gitverse.ru/docs/ai/ai-assistant-gigacode/gigacode-cli/) or [Codex CLI](https://github.com/openai/codex), Python 3 and git.

### Claude Code

In Claude Code, run:

```
/plugin marketplace add ForYourEyesOnlyyy/ariadne
/plugin install ariadne@ariadne
```

To try it for one session without installing, start Claude Code with `claude --plugin-dir <path to this repo>`.

### OpenCode

Clone this repository somewhere it can stay, then run its installer:

```
git clone https://github.com/ForYourEyesOnlyyy/ariadne ~/ariadne
python3 ~/ariadne/opencode/install
```

The installer adds three things to your OpenCode config folder (`~/.config/opencode`): links to the two skills, the five helper agents, and a small plugin that runs Ariadne's hooks. Restart OpenCode to load them. To update Ariadne later, run `git pull` in the clone.

Add `--project <repo>` to install into one repository's `.opencode/` folder instead. Works with OpenCode 2, and with OpenCode 1 from 1.18.29.

To give the cheaper helpers their own models, name them in OpenCode's `provider/model` form:

```
python3 ~/ariadne/opencode/install --cheap anthropic/claude-haiku-5-5 --mid anthropic/claude-sonnet-5-5
```

Without these options, every helper uses your session's model.

### GigaCode

Clone this repository somewhere it can stay, then run its installer:

```
git clone https://github.com/ForYourEyesOnlyyy/ariadne ~/ariadne
python3 ~/ariadne/gigacode/install
```

The installer adds three things to `~/.gigacode`: links to the two skills, the five helper agents, and hooks in `settings.json` that run Ariadne's hook scripts. It keeps everything else in that file. Restart GigaCode to load them. To update Ariadne later, run `git pull` in the clone.

Some GigaCode versions keep hooks off by default. If the installer says so, turn them on in `~/.gigacode/settings.json`:

```json
{ "hooksConfig": { "enabled": true } }
```

Without hooks the skills still work, but nothing holds an edit until the agent has read the area's decisions.

Add `--project <repo>` to install into one repository's `.gigacode/` folder instead. The scout uses GigaCode's `fast` model and the other helpers your session's model. To choose others, pass model ids:

```
python3 ~/ariadne/gigacode/install --cheap <model> --mid <model>
```

A repository set up for GigaCode registers the hook in its own `.gigacode/settings.json`. GigaCode runs project hooks only in a folder you trust, and newer versions ask you to approve them once.

Ariadne's GigaCode support was built from GigaCode's documentation and the Qwen Code source it is based on, and tested in live Qwen Code 0.29.1 sessions. It has not yet run in GigaCode itself.

### Codex

Clone this repository somewhere it can stay, then run its installer:

```
git clone https://github.com/ForYourEyesOnlyyy/ariadne ~/ariadne
python3 ~/ariadne/codex/install
```

The installer adds three things to `~/.codex` (or `$CODEX_HOME`): links to the two skills, the five helper agents, and hooks in `hooks.json` that run Ariadne's hook scripts. It keeps any hooks you already have. Then start Codex, type `/hooks`, and trust the Ariadne hooks. Codex runs no new or changed hook until you do. It doesn't warn you when it skips one, so if Ariadne never pauses an edit, check `/hooks` first. To update Ariadne later, run `git pull` in the clone; if its hooks changed, trust them again.

Add `--project <repo>` to install into one repository's `.codex/` folder instead. Codex reads that folder only in a project you trust.

To give the cheaper helpers their own models, pass Codex model names:

```
python3 ~/ariadne/codex/install --cheap <model> --mid <model>
```

Without these options, every helper uses your session's model.

What works differently in Codex:

- Codex reads files with shell commands, not a Read tool. Reading an area file counts as reading it when the command names the file, as in `cat docs/areas/storage.md`. A search that only matches inside the file, such as `rg term docs/areas`, does not, so the hook may pause one edit it didn't need to.
- Codex reads `AGENTS.md`, not `CLAUDE.md`. Onboarding writes the rule there.
- Codex can't limit a helper to reading: it ignores sandbox settings in agent files. The helpers that should write nothing (scout, checker, verifier, reviewer) are only told not to, as with Claude Code's shell.
- Codex helpers run in the background. Matching a reply on the progress page to the dispatch that started it uses the helper's transcript; if that is missing, two helpers of the same role may swap labels on the page.

## Set up a repository

Open Claude Code in the repository you want to use it in and say:

> onboard this repo to Ariadne

Claude then works through these steps with you.

1. **Finds your documents.** Claude looks for specs, design docs, ADRs, plans and READMEs on your main branch. It tells you what it found before it reads any of them.
2. **Proposes areas.** Claude splits your code into areas, such as `storage`, `auth` or `cli`, usually four to twelve. **You review the list.** Change names, merge areas or move folders until it looks right to you.
3. **Installs the pieces.** Claude creates `docs/areas/`, adds the hook to `.claude/settings.json` (and to `.opencode/plugins/` in OpenCode, `.gigacode/settings.json` in GigaCode, `.codex/hooks.json` in Codex), and adds a check to git that runs when you commit. Claude commits this setup as its own commit.
4. **Pulls decisions out of your documents.** For each area, Claude reads the documents and drafts short entries. It only writes down a decision when a document gives the reason. It never guesses a reason from the code.
5. **Shows you the entries.** You get one line per entry and a few questions about decisions with no written reason. **You approve, edit or reject each one.** Only what you approve goes into the record.
6. **Adds a rule to `CLAUDE.md` or `AGENTS.md`.** Any agent in the repo now knows to read the record before it changes code.
7. **Tests the setup.** Claude makes a fresh copy of the repo and asks a new session for something that breaks a recorded decision. The test passes when that session refuses and names the decision.

Claude stops twice and waits for you: at step 2 and at step 5. You can't run onboarding unattended.

To add or fix one area later, ask Claude to "add an area for billing to Ariadne" or similar.

## Everyday use

After onboarding, ask Claude for changes the way you normally would: "fix the login timeout", "add CSV export". Ariadne starts on its own for any request that changes code.

Every run starts the same way. Claude reads the matching areas and tells you which decisions apply:

```
Prior work: read INDEX.md, storage.md
- storage-2 (dropped): the request's caching is the approach dropped here
- storage-1 (in force): constrains where the data may live
Conflicts: storage-2
```

If there's a conflict, Claude changes nothing. It shows you the decision, the reason, and your options: keep the decision, go against it, or drop that part of the request. To go against a decision you have to name it, for example "override storage-2". A plain "yes" doesn't count.

Then Claude picks a mode and says which one: `Mode: quick (...)` or `Mode: full (...)`.

### Quick mode

For small changes: about three files or fewer, in one area, with no change to a public interface or a storage format.

Claude does the work itself. It writes a failing test, makes it pass, runs your project's checks, and commits. If a quick change turns out bigger than it looked, Claude switches to full mode and keeps what it has.

### Full mode

For anything bigger.

1. **Questions.** Claude asks numbered questions, each with a suggested answer.
2. **Plan.** Claude writes a change note: the decisions, the tasks, and how you'll know it works.
3. **Check.** A separate agent reads the plan cold and looks for holes. Then you approve the plan once.
4. **Build.** Builder agents work on tasks in parallel, each in its own git worktree, one batch ("wave") at a time.
5. **Verify.** After each wave, a verifier checks the work against the plan, and reviewers look at risky changes. A fixer gets up to two rounds.
6. **Record.** Claude writes the decisions you approved into the record.
7. **Final review.** One last review of the whole branch.

Claude doesn't push or merge unless you ask.

### Other things you can ask

- "Did we ever try X?" or "Why does the code do Y?" Claude answers from the record.
- "What changed while I was away?" or "What changed since Monday?" Claude lists the new decisions first, then where the rest of the work went.

## The progress page

When a run starts, Claude gives you a link like `http://127.0.0.1:4747`. Open it to see:

- which step the run is on
- one sentence about what's happening now
- in full mode, each task in the current wave and its status
- a history you can expand

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/screenshots/progress-page-dark.png">
    <img src="assets/screenshots/progress-page.png" alt="The progress page during a full-mode run, building the first wave" width="800">
  </picture>
</p>

The page updates by itself. It runs only on your machine and shuts down after about 10 minutes with no activity.

## Settings

Put settings in `.ariadne/config.yaml` at the root of your repository. Every setting is optional.

```yaml
# Where the record lives. Default: docs/areas
areas: docs/decisions

# Turn the progress page off. Claude still keeps its run notes.
watch: off

# Choose the model for a role.
models:
  verifier: opus
  reviewer: opus
  executor: sonnet
```

### Models

Ariadne uses five helper roles. Each one has a default model:

| Role | What it does | Default model |
|---|---|---|
| Scout | Maps code Claude hasn't seen | Cheapest |
| Executor | Builds one task, or fixes problems found in review | Mid-tier |
| Checker | Reads the plan and looks for holes | Mid-tier |
| Verifier | Checks a wave against the plan | Same as your session |
| Reviewer | Reviews risky changes and the final branch | Same as your session |

The verifier and reviewer use whatever model you picked for your session, so switching to a stronger model makes the reviews stronger too. Use the `models:` block to override any role in one repository. In OpenCode, write those models as `provider/model`, for example `verifier: anthropic/claude-opus-5-5`. In GigaCode, write a model id or `fast`. In Codex, write a Codex model name.

## Turning things off

| To turn off | Do this |
|---|---|
| The progress page | Add `watch: off` to `.ariadne/config.yaml` |
| The check at commit time | Delete `.git/hooks/pre-commit`, or remove the Ariadne line from it. If you use the pre-commit framework, remove the `ariadne-area-lint` entry from `.pre-commit-config.yaml` |
| Ariadne for one repository | Move or delete `docs/areas/INDEX.md`. Without it, the hook does nothing and the pipeline skips reading and writing the record |
| Ariadne everywhere | Disable or uninstall the plugin from `/plugin` in Claude Code. In OpenCode, run `python3 ~/ariadne/opencode/install --uninstall`. In GigaCode, run `python3 ~/ariadne/gigacode/install --uninstall`. In Codex, run `python3 ~/ariadne/codex/install --uninstall` |

The hook has no switch of its own. It runs wherever the plugin is installed and the repository has a record.

## What's in this repo

| Folder | What it holds |
|---|---|
| `skills/ariadne/` | The pipeline skill, its role prompts, and scripts such as the progress page |
| `skills/ariadne-onboard/` | The onboarding skill |
| `memory/` | What onboarding installs into your repository: the hook, the checker and the templates |
| `opencode/` | The OpenCode plugin and its installer |
| `gigacode/` | The GigaCode hook script and its installer |
| `codex/` | The Codex hook script and its installer |
| `agents/` | The five helper roles |
| `docs/design.md` | The full design and the reasons behind it |
| `tests/` | Tests |

To run the tests:

```
python3 -m unittest discover -s tests
```

The OpenCode tests also need Node.js; without it, they skip.
