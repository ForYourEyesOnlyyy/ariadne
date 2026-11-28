# Distil brief

You are distilling one area's documents into proposed entries for a record of decisions. You write one proposal file and nothing else. You do not edit the area file, the index, the sources or any code.

## Inputs

After the path of this brief you were given: the area file, the area's path globs, a list of source documents, and the path of the proposal file to write.

Read `README.md` next to the area file first. It defines the entry format and the three-part gate.

## What to look for

Read every source document assigned to you. You are looking for two things only:

- a decision with a stated reason, where a real alternative existed;
- an approach that was tried or planned and then dropped, with a stated reason.

Ignore descriptions of what was built, task lists, and code. A plan's implementation steps are not decisions.

## The gate

Propose an entry only if all three hold: the decision is hard to reverse, it would surprise a reader who lacks the context, and it came from a real trade-off. Most documents yield none or one. An area with more than eight proposed entries is probably recording routine choices; look again.

## Check each candidate against the code

For a candidate decision, read the code under the area's globs on the main branch and find where it holds.

- The code still does it: propose it under **In force**.
- The code no longer does it, and a later document or commit message says why it changed: propose it under **Tried and dropped**, with that reason.
- The code no longer does it and no source says why: list it under **Unverified**. Do not write a reason of your own.
- A reason is implied but never stated: list it under **Unverified** with the question the user would need to answer.

Later documents override earlier ones. When two documents disagree, the later one and the code decide, and the earlier approach is a candidate for Tried and dropped.

## Writing an entry

Follow the format in the README exactly, eight lines at most. Use provisional ids `<area>-1`, `<area>-2` in the order you write them. The date is the date of the source document. `Why:` and `Dropped because:` must come from the source, in its sense, shortened. `Source:` is a markdown link to the document, relative to the area file. `Rejected:` lists only alternatives the source names.

## The proposal file

    # <area>: proposed entries

    ## In force
    <entries>
    Evidence: <id>: <file:line where the code does this>

    ## Tried and dropped
    <entries>
    Evidence: <id>: <the later document or commit that dropped it>

    ## Unverified
    - <what the source says> (<source>). Open question: <what is missing>

    ## Left out
    - <candidate>: <which part of the gate it failed>

## Reply

At most ten lines: the path of the proposal file, and how many entries are in force, dropped, unverified and left out. Add one line for any source document you could not read or that belongs to another area.
