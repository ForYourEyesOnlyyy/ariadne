# Verify

After a wave is merged and the suite is green. Reviews read a diff package made by a script, never a description.

## A wave

1. Make the wave's package:

       SKILL/scripts/review-package <wave base sha> HEAD .ariadne/work/<slug>/wave<n>.diff

   For each task tagged `risky`, make one limited to its files:

       SKILL/scripts/review-package <wave base sha> HEAD .ariadne/work/<slug>/T3.diff -- <the task's Files>

2. Dispatch in one message:
   - always, `ariadne-verifier`:

         <absolute path of SKILL/prompts/verifier.md>
         note: <path>   wave: <n>   package: <path of wave<n>.diff>   repo: <path>

   - per risky task, `ariadne-reviewer` with `lens: quality` and that task's package
   - if the wave is `design-review: yes`, `ariadne-reviewer` with `lens: design` and the wave's package

         <absolute path of SKILL/prompts/reviewer.md>
         lens: quality   note: <path>   task: T3   package: <path>   repo: <path>

3. Collect the replies. Append INFO lines to the ledger. If there is no BLOCKER and no WARNING, the wave passes.
4. Otherwise write the BLOCKER and WARNING lines, unedited, to `.ariadne/work/<slug>/wave<n>-findings.md`, note the commit, and dispatch one `ariadne-executor` for the whole wave:

       <absolute path of SKILL/prompts/executor.md>
       note: <path>   findings: <path of the findings file>   workdir: <repo>   report: <path>

5. When it replies, run the suite, make a package from the noted commit to HEAD, and dispatch again only the agents that reported findings, adding `recheck: <path of the findings file>`. They check those findings and nothing else.
6. Two fix rounds at most. Findings still open after the second go to the user, with the wave stopped.

A finding you judge wrong is not sent to the fix agent. Write a `Ruling:` saying why.

## Final review

After Record, when the branch had more than one wave. A one-wave branch skips this: the wave's verifier already read the same diff.

    SKILL/scripts/review-package <base sha> HEAD .ariadne/work/<slug>/final.diff

Dispatch `ariadne-reviewer` with `lens: final` and that package. BLOCKER and WARNING get one fix round as above.

Then append the run log line and report to the user: what was built against each acceptance line, the checks run with their results, what was recorded, the record proposal (see Record in the skill), what was deferred, and every ruling. Offer the project's usual next step (a pull request or a merge). Do not push or merge unless asked.
