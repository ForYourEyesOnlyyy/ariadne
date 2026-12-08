# Clarify

Settle what the request leaves open, at the lowest cost to the user.

This is the form for fixes, refactors and migrations. A new feature or new behaviour is grilled instead, one question at a time (`references/grill.md`), and so is any request where the user asks to be grilled or to brainstorm.

The first round goes in the brief's message, after its lines (see Brief in the skill). Later rounds are messages of their own.

If the request and the code leave nothing open, the brief says `Nothing open.` in place of questions, and the answer to the brief takes you to the change note.

Otherwise ask in rounds:

- Number the questions. Five at most in a round.
- Give each a recommended answer, worded so that "yes" accepts it: `2. Should deleted notes be recoverable? Recommended: no, delete is final, as it is for tags today.`
- "Yes" or "ok" to a round accepts every recommendation in it.
- Ask only what the user alone can decide: behaviour, scope, priorities. Facts come from the code, the record and the docs. Never ask the user something you can look up.
- Stop asking when the remaining unknowns are ones the builder can settle. Those go under Discretion in the note.

A conflict with a recorded entry is never a clarify question. It has its own message and its own answer (see Conflicts in the skill).

Ideas that come up and are out of scope go under Deferred in the note. Do not build them.

End by stating the shared understanding as a short list of decisions, then start the note. Do not wait for a separate confirmation: the note is the one approval.

When nobody will answer, take each recommended answer yourself and mark the decision `(assumed)`.
