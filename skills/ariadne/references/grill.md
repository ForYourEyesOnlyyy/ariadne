# Grill

Clarify by interview. Use it for a new feature or new behaviour in full mode, and in either mode when the user asks to be grilled, to brainstorm, or to talk the design through. Bug fixes, refactors and migrations use rounds (`references/clarify.md`) unless the user asks.

The point is a design the user can see being made. Every choice that shapes the feature is put to the user one at a time, with your recommendation, before the note exists.

## Before the first question

Read the code and the record until you can name the decisions the feature needs: what it does at the edges, where it lives, what it stores, what it exposes, what it leaves out. Order them as a tree: a decision that others depend on comes first. Anything the code, the record or the docs can answer is not a question. Look it up.

## One question at a time

Mark the step once with `watch step <slug> grill`, then ask. The brief carries the first question in place of `Open:`; every later question is a message of its own.

    Q3 of about 7: Should a limited export be retried for the user, or fail at once?
    Recommended: fail at once with 429 and a Retry-After header, as import does (api-4 keeps limits per account)
    Other ways: queue and retry later (hides the limit, needs a job table); retry in the client (each client would differ)
    Depends on: Q1 (limits are per account)

- Give each question a number and an honest running total, updated as the tree grows or shrinks.
- Always recommend, with the reason in a few words. Name the other ways you weighed and what each costs.
- "yes" or "ok" takes the recommendation. Any other answer is the decision, in the user's words.
- Follow the answer down its branch before moving on. A new branch is a new question, not an assumption.
- When an answer reverses an earlier one, say which decision it reopens and ask that one again.
- A conflict with a recorded entry stops the interview: send the conflict message (see Conflicts in the skill) and wait.
- Ideas that come up and are out of scope go under Deferred. Say so in one line and do not ask about them.

After each answer, append one line to the ledger, so the page and a reader after a compaction can follow:

    Decision: D-3 a limited export fails at once with 429 and Retry-After (user)

## Ending

Stop when no branch is open, or when the user says to stop ("enough", "your call on the rest"). Then take your recommendation for each question left, mark it `(assumed)`, and list them.

Close with the design in one message: each decision by id with its reason, the main alternative rejected for each, and what is deferred. These become the note's Decisions, Deferred, and the candidates for Proposed entries. Do not wait for a separate confirmation: the note is the one approval.

When nobody will answer, do not grill. Take your own recommendations as Clarify does and mark each `(assumed)`.
