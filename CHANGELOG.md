# Changelog

## 0.1.1 (unreleased)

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
