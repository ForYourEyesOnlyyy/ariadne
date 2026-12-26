# Check

One agent reads the note cold, before any code exists.

1. Dispatch `ariadne-checker` with:

       <absolute path of SKILL/prompts/checker.md>
       note: <absolute path of note.md>
       repo: <absolute path of the repository>

2. Its reply starts `BLOCKER <n>, WARNING <n>, INFO <n>`. Append INFO lines to the ledger. For each BLOCKER and WARNING, revise the note, or write one line in the ledger saying why it does not apply. Run `note-lint` again.
3. If you revised, dispatch the checker once more, adding `previous: <path of a file holding its first findings>`. Two rounds at most. A BLOCKER still standing after the second round goes to the user with the note.
4. A conflict the checker reports against a recorded entry is handled as a conflict: its own message, its own answer.

## Approval

Show the user:

- the path of the note
- the decisions, each with who made it
- the proposed record entries, in full
- the acceptance lines
- the waves, one line per task

Ask for one approval. It covers the plan and the proposed entries. Changes the user asks for go into the note, through `note-lint`, and are shown again.

Once approved, commit the note on a branch (Full mode, in `SKILL.md`).

When nobody will answer, the note is approved when the checker reports no BLOCKER and no WARNING. Proposed entries stay proposals.
