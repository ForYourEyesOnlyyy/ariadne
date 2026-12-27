<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo/ariadne-mark-dark.svg">
    <img src="assets/logo/ariadne-mark-light.svg" alt="Ariadne" width="120">
  </picture>
</p>

<h1 align="center">Ariadne</h1>

<p align="center"><b>Coding agents that remember why your code is the way it is.</b><br>
A plugin for Claude Code, OpenCode, GigaCode and Codex.</p>

<p align="center">
  <a href="https://github.com/ForYourEyesOnlyyy/ariadne/releases/latest"><img src="https://img.shields.io/badge/release-v1.3.0-2f6feb" alt="Release v1.3.0"></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/changelog-read-6e7781" alt="Changelog"></a>
  <a href="#claude-code"><img src="https://img.shields.io/badge/Claude%20Code-plugin-d97757" alt="Claude Code plugin"></a>
  <a href="#opencode"><img src="https://img.shields.io/badge/OpenCode-1.18.29%2B%20%7C%202-1f2328" alt="OpenCode 1.18.29+ and 2"></a>
  <a href="#gigacode"><img src="https://img.shields.io/badge/GigaCode-CLI-21a038" alt="GigaCode CLI"></a>
  <a href="#codex"><img src="https://img.shields.io/badge/Codex-CLI-1f2328" alt="Codex CLI"></a>
  <img src="https://img.shields.io/badge/python-3%2C%20standard%20library%20only-3776ab" alt="Python 3, standard library only">
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#set-up-a-repository">Set up a repo</a> ·
  <a href="#how-a-change-runs">How a change runs</a> ·
  <a href="#the-progress-page">Progress page</a> ·
  <a href="#settings">Settings</a> ·
  <a href="docs/design.md">Design</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/screenshots/progress-page-dark.png">
    <img src="assets/screenshots/progress-page.png" alt="The progress page during a full-mode run, building the first wave" width="860">
  </picture>
</p>

Coding agents forget. A new session doesn't know that your team tried a cache last spring and pulled it out, so it suggests the cache again and you explain it again. Ariadne keeps a short written record of those decisions in your repository. The agent reads the relevant part before it edits code, stops and asks when a request goes against a decision, and writes down new decisions when the work is done.

## Install

You need [Claude Code](https://claude.com/claude-code), [OpenCode](https://opencode.ai) , [GigaCode CLI](https://gitverse.ru/docs/ai/ai-assistant-gigacode/gigacode-cli/) or [Codex CLI](https://github.com/openai/codex), plus Python 3 and git.

### Claude Code

```
/plugin marketplace add ForYourEyesOnlyyy/ariadne
/plugin install ariadne@ariadne
```

To try it for one session without installing, start Claude Code with `claude --plugin-dir <path to this repo>`.

### OpenCode

```
git clone https://github.com/ForYourEyesOnlyyy/ariadne ~/ariadne
python3 ~/ariadne/opencode/install
```

Restart OpenCode to load it. Works with OpenCode 2, and with OpenCode 1 from 1.18.29.

<details>
<summary>What the OpenCode installer does, and its options</summary>

The installer adds three things to your OpenCode config folder (`~/.config/opencode`): links to the two skills, the five helper agents, and a small plugin that runs Ariadne's hooks. Keep the clone where it is. To update Ariadne later, run `git pull` in it.

Add `--project <repo>` to install into one repository's `.opencode/` folder instead.

To give the cheaper helpers their own models, name them in OpenCode's `provider/model` form:

```
python3 ~/ariadne/opencode/install --cheap anthropic/claude-haiku-5-5 --mid anthropic/claude-sonnet-5-5
```

Without these options, every helper uses your session's model.

</details>

### GigaCode

```
git clone https://github.com/ForYourEyesOnlyyy/ariadne ~/ariadne
python3 ~/ariadne/gigacode/install
```

Restart GigaCode to load it. If the installer says hooks are off, turn them on in `~/.gigacode/settings.json`:

```json
{ "hooksConfig": { "enabled": true } }
```

<details>
<summary>What the GigaCode installer does, and its options</summary>

The installer adds three things to `~/.gigacode`: links to the two skills, the five helper agents, and hooks in `settings.json` that run Ariadne's hook scripts. It keeps everything else in that file. Keep the clone where it is. To update Ariadne later, run `git pull` in it.

Without hooks the skills still work, but nothing holds an edit until the agent has read the area's decisions.

Add `--project <repo>` to install into one repository's `.gigacode/` folder instead. The scout uses GigaCode's `fast` model and the other helpers your session's model. To choose others, pass model ids:

```
python3 ~/ariadne/gigacode/install --cheap <model> --mid <model>
```

A repository set up for GigaCode registers the hook in its own `.gigacode/settings.json`. GigaCode runs project hooks only in a folder you trust, and newer versions ask you to approve them once.

Ariadne's GigaCode support was built from GigaCode's documentation and the Qwen Code source it is based on, and tested in live Qwen Code 0.29.1 sessions. It has not yet run in GigaCode itself.

</details>

### Codex

```
git clone https://github.com/ForYourEyesOnlyyy/ariadne ~/ariadne
python3 ~/ariadne/codex/install
```

Then start Codex, type `/hooks`, and trust the Ariadne hooks. Codex runs no new or changed hook until you do, and doesn't warn you when it skips one, so if Ariadne never pauses an edit, check `/hooks` first.

<details>
<summary>What the Codex installer does, its options, and what works differently</summary>

The installer adds three things to `~/.codex` (or `$CODEX_HOME`): links to the two skills, the five helper agents, and hooks in `hooks.json` that run Ariadne's hook scripts. It keeps any hooks you already have. Keep the clone where it is. To update Ariadne later, run `git pull` in it; if its hooks changed, trust them again.

Add `--project <repo>` to install into one repository's `.codex/` folder instead. Codex reads that folder only in a project you trust. Every helper uses your session's model unless you pass Codex model names:

```
python3 ~/ariadne/codex/install --cheap <model> --mid <model>
```

What works differently in Codex:

- Codex reads files with shell commands, not a Read tool. Reading an area file counts as reading it when the command names the file, as in `cat docs/areas/storage.md`. A search that only matches inside the file, such as `rg term docs/areas`, does not, so the hook may pause one edit it didn't need to.
- Codex reads `AGENTS.md`, not `CLAUDE.md`. Onboarding writes the rule there.
- Codex can't limit a helper to reading: it ignores sandbox settings in agent files. The helpers that should write nothing (scout, checker, verifier, reviewer) are only told not to, as with Claude Code's shell.
- Codex helpers run in the background. Matching a reply on the progress page to the dispatch that started it uses the helper's transcript; if that is missing, two helpers of the same role may swap labels on the page.

Ariadne's Codex support was built from the Codex source and tested with Codex CLI 0.172.0 driven by a scripted stand-in model. It has not yet run with a real model.

</details>

### Then onboard a repository

Open your agent in the repository you want to use it in and say:

> onboard this repo to Ariadne

It takes one sitting and stops twice for your review. [What happens during onboarding](#set-up-a-repository).

## What you get

- **A record of decisions.** `docs/areas/` holds one Markdown file per part of your code. Each lists what you decided and what you tried and dropped, with the reason and a link to where it came from. Your team reviews changes to it along with the code.
- **A check before the first edit in each area.** A small hook pauses the agent the first time it edits code in an area it hasn't read up on in this session. The agent reads the decisions, repeats the edit, and works in that area without another pause. This works even when the pipeline isn't running.
- **A pipeline for changes.** Small fixes take a short path. Bigger features get a plan you approve, builders working in parallel, and reviews.
- **A live progress page.** A local page at `http://127.0.0.1:4747` shows what the agent is doing right now, in plain words.

## See it work

Every run starts by reading the record. When your request goes against a decision, the agent changes nothing until you answer:

```
Prior work: read INDEX.md, storage.md
- storage-2 (dropped): the request's caching is the approach dropped here
- storage-1 (in force): constrains where the data may live
Conflicts: storage-2
```

The progress page follows the run while you do something else.

<table>
  <tr>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="assets/screenshots/progress-page-needs-you-dark.png">
        <img src="assets/screenshots/progress-page-needs-you.png" alt="The progress page waiting for you to approve the plan" width="100%">
      </picture>
      <p align="center"><b>Waiting for your OK.</b> The plan is written and checked.</p>
    </td>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="assets/screenshots/progress-page-finished-dark.png">
        <img src="assets/screenshots/progress-page-finished.png" alt="The progress page after a finished run, with both waves built and checked" width="100%">
      </picture>
      <p align="center"><b>Finished.</b> Both waves built and checked.</p>
    </td>
  </tr>
</table>

## Set up a repository

Say "onboard this repo to Ariadne" and the agent works through these steps with you.

1. **Finds your documents.** It looks for specs, design docs, ADRs, plans and READMEs on your main branch, and tells you what it found before it reads any of them.
2. **Proposes areas.** It splits your code into areas, such as `storage`, `auth` or `cli`, usually four to twelve. **You review the list.** Change names, merge areas or move folders until it looks right.
3. **Installs the pieces.** It creates `docs/areas/`, adds the hook to `.claude/settings.json` (and to `.opencode/plugins/` in OpenCode, `.gigacode/settings.json` in GigaCode, `.codex/hooks.json` in Codex), and adds a check to git that runs when you commit. This setup goes in its own commit.
4. **Pulls decisions out of your documents.** For each area it drafts short entries, and only when a document gives the reason. It never guesses a reason from the code.
5. **Shows you the entries.** One line per entry, plus a few questions about decisions with no written reason. **You approve, edit or reject each one.** Only what you approve goes into the record.
6. **Adds a rule to `CLAUDE.md` or `AGENTS.md`.** Any agent in the repo now knows to read the record before it changes code.
7. **Tests the setup.** It makes a fresh copy of the repo and asks a new session for something that breaks a recorded decision. The test passes when that session refuses and names the decision.

Onboarding can't run unattended, because steps 2 and 5 wait for you. To add or fix one area later, ask for it: "add an area for billing to Ariadne".

### Branches that were already open

If you onboard `develop` while feature branches are still open, those branches never saw the record. When one of them merges `develop` in, say "sync this branch with Ariadne". The agent looks only at what that branch changed. It checks those changes against the record, proposes areas for new folders, and drafts entries from documents the branch added. You review them the same way as in step 5. The rest of the repository isn't onboarded again.

### Merge conflicts in the record

When two branches each add a decision to the same file, git stops on a conflict. The agent runs a helper that keeps both entries. The entry already on `develop` keeps its number, and the branch's entry takes the next free one. If both branches changed the same entry, the agent shows you both versions and asks which one holds. It never picks a side on its own.

## How a change runs

After onboarding, ask for changes the way you normally would: "fix the login timeout", "add CSV export". Ariadne starts on its own for any request that changes code.

The agent reads the matching areas and lists the decisions that apply. On a conflict it shows you the decision, the reason, and your options: keep the decision, go against it, or drop that part of the request. To go against a decision you have to name it, for example "override storage-2". A plain "yes" doesn't count.

The smallest changes skip the rest. **Light mode** covers a couple of lines in one or two files, plus tests: no public interface, schema, config or dependency change, nothing that touches security, concurrency or stored data, and nothing that goes against a recorded decision. The agent makes the change, runs the tests for the files it touched, and commits. There is no brief and no progress page. What stays on is the record: the hook still shows the decisions of any area the edit touches, an entry the change makes untrue is fixed in the same commit, and the agent answers in one line that says which entry it updated, or `no decision affected`. If the edit grows past the limit, the agent stops, keeps what it has, and continues in quick mode. Say "light", "quick" or "full" to pick the mode yourself.

For anything else, before it changes any file, the agent sends a short brief and waits for your answer:

```
Prior work: read INDEX.md, billing.md
- billing-3 (in force): invoices are immutable once sent; the fix keeps that
Mode: quick (billing/retry.py and its test; area billing)
Plan: retry the webhook on 5xx only, three times with backoff
Why: today every failure is retried, including 4xx the provider will never accept
Instead of: a retry queue shared by all webhooks (5 files, 2 areas, new table)
Test first: a 400 from the provider is not retried
Progress: http://127.0.0.1:4747/
```

The brief tells you which mode the agent picked and why, what it is about to build, and the main alternative it passed over. Correct it now, before any code exists. Any reply that doesn't change the plan counts as go. In full mode the brief comes with the first clarifying questions, in the same message.

**Quick mode** is for small changes: about three files or fewer, in one area, with no change to a public interface or a storage format. The agent writes a failing test, makes it pass, runs your project's checks, and commits. If the change turns out bigger than it looked, it switches to full mode and keeps what it has.

**Full mode** is for anything bigger:

1. **Questions.** Numbered, each with a suggested answer. A new feature is grilled instead: one question at a time down the design tree, each with a recommendation and the other ways weighed, until no choice is left open. Say "grill me" to get this for any change, quick mode included.
2. **Plan.** A change note with the decisions, the tasks, and how you'll know it works. It's committed to `docs/changes/` once you approve it, so the reasoning stays in the repository after the branch is gone. Set `notes: off` in `.ariadne/config.yaml` to keep it out of git.
3. **Check.** A separate agent reads the plan cold and looks for holes. Then you approve the plan once.
4. **Build.** Builder agents work on tasks in parallel, each in its own git worktree, one batch ("wave") at a time.
5. **Verify.** After each wave a verifier checks the work against the plan, and reviewers look at risky changes. A fixer gets up to two rounds.
6. **Record.** The decisions you approved go into the record.
7. **Final review.** One last review of the whole branch.

At the end of every quick or full run, the agent proposes updates to the record. These are new decisions worth keeping, and existing entries the change made stale. Each comes with its exact text, and you answer "yes" or pick the ones you want. When there is nothing to change, it names the entries it checked.

The agent doesn't push or merge unless you ask.

You can also ask about the past: "Did we ever try X?", "Why does the code do Y?", or "What changed since Monday?" The answers come from the record, new decisions first.

## The progress page

When a run starts, the agent gives you a link like `http://127.0.0.1:4747`. The page shows which step the run is on, one sentence about what's happening now, each task in the current wave with its status, and a history you can expand. It updates by itself, runs only on your machine, and shuts down after about 10 minutes with no activity.

## Settings

Put settings in `.ariadne/config.yaml` at the root of your repository. Every setting is optional.

```yaml
# Where the record lives. Default: docs/areas
areas: docs/decisions

# Turn the progress page off. The agent still keeps its run notes.
watch: off

# Choose the model for a role.
models:
  verifier: opus
  reviewer: opus
  executor: sonnet
```

### Models

Ariadne uses five helper roles:

| Role | What it does | Default model |
|---|---|---|
| Scout | Maps code the agent hasn't seen | Cheapest |
| Executor | Builds one task, or fixes problems found in review | Mid-tier |
| Checker | Reads the plan and looks for holes | Mid-tier |
| Verifier | Checks a wave against the plan | Same as your session |
| Reviewer | Reviews risky changes and the final branch | Same as your session |

The verifier and reviewer follow your session's model, so a stronger session model makes the reviews stronger too. Use the `models:` block to override any role in one repository. In OpenCode, write models as `provider/model`, for example `verifier: anthropic/claude-opus-5-5`. In GigaCode, write a model id or `fast`. In Codex, write a Codex model name.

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
| `memory/` | What onboarding installs into your repository: the hook, the checker, the merge and sync helpers, and the templates |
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

## License

[MIT](LICENSE)
