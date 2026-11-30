# Distil brief

You are distilling one area's documents into proposed entries for a record of decisions. You write one proposal file and nothing else. You do not edit the area file, the index, the sources or any code.

## Inputs

After the path of this brief you were given:

- `repo:` the root of the checkout to read. It is the merged baseline. Read everything from there, by absolute path, wherever you were started.
- `area:` the area file, and `globs:` the paths it covers
- `sources:` the documents to distil
- `proposal:` the file to write

Read `README.md` next to the area file first. It defines the entry format and the gate.

A source that is not in `repo:` is pending: list it under Left out and take nothing from it.

## Reading

Read every spec, design doc, ADR and handbook page in `sources:` from start to end. For a plan, read its opening and any part about alternatives, deviations or things dropped; its task steps are not decisions.

You are looking for two things only:

- a decision with a stated reason, where a real alternative existed;
- an approach that was built or tried and then removed, with a stated reason.

## The gate

Propose an entry only if all three hold: the decision is hard to reverse, it would surprise a reader who lacks the context, and it came from a real trade-off. Most documents yield none or one. More than eight entries for an area usually means routine choices are being recorded; look again.

## In force, dropped or unverified

- The code in `repo:` does it, and a source says why: **In force**.
- A choice **not** to do something that was never built is In force, written as what holds, with the unbuilt alternative under `Rejected:`. Example: "No holdout split" is in force, with "a holdout split" rejected.
- **Tried and dropped** is only for something that was built or seriously attempted and then removed, where a source says why. A later document reversing an earlier one is the usual evidence.
- The code no longer does it and no source says why: **Unverified**. Do not write a reason of your own.
- A reason is implied but never stated: **Unverified**, with the question the user would need to answer.

A reason counts as written when it is in a source document, in the body of a commit message, or in a docstring or comment that explains why. A commit subject line alone is not a reason.

## Writing an entry

Follow the README's format exactly, eight lines at most.

- Ids are `<area>-1`, `<area>-2`, in the order you write them. They are final: the reviewer keeps them.
- The date is the date in the source's file name, else the date the source was first committed (`git log --diff-filter=A --format=%as -1 -- <path>`).
- `Why:` and `Dropped because:` come from the source, in its sense, shortened.
- `Rejected:` lists only alternatives a source names.
- `Retry only if:` is written only when a source states the condition. Otherwise leave the line out.
- `Source:` points at where the reason is written: a markdown link to the document, relative to the area file, or `commit <short hash>` when the reason is in a commit body. Give both when a document describes the decision and a commit holds the reason.

## The proposal file

    # <area>: proposed entries

    ## In force
    <entries, exactly as they would appear in the area file>

    ## Tried and dropped
    <entries>

    ## Evidence
    - <id>: <file:line where the code does this, or the later document or commit hash that dropped it>

    ## Unverified
    - <what the source says> (<source>). Open question: <what is missing>

    ## Left out
    - <candidate or document>: <which part of the gate it failed, or "pending">

Evidence goes only in its own section, never inside an entry.

## Reply

At most ten lines: the path of the proposal file; how many entries are in force and how many dropped; which source documents you read whole and which in part. Add one line for any document you could not read or that belongs to another area.
