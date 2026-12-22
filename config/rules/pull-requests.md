# Pull requests

## Branches

- Never commit to the default branch unless asked. Create a branch first.

## Commit messages and PR descriptions

- Write commit messages and PR descriptions with the `jacoelho:technical-writing` skill, using its commit-message profile for both. Use the same text for the commit and the PR description.
- Title: Conventional Commits (`fix: ...`, `feat: ...`).
- Body: prose paragraphs, with a list only for three or more parallel items. No headings or hard wrapping.
- Do not report verification in either: no paragraph on which tests, linters, benchmarks or CI checks ran or passed. Report that in the conversation instead.

## Review before opening

- Choose the depth of review first, and name it in the conversation.
  - **Full process**, up to three rounds: any change that touches a public API or other external contract, persisted data, concurrency, or security, and any change that is not small.
  - **One round**: every other change. Small means one capability and at most about 200 changed lines outside tests and generated files. Run steps 1 to 4 once, then run the tests that cover the fixes, and skip step 5. Switch to the full process when a fix makes the change meet its conditions, or when a material finding is still open.
- When asked to open a PR, review the branch first, so the human reviewer does not spend a round on defects a review would catch. Skip any `/simplify` run in this section when every file in its scope is documentation (`*.md`, `*.mdx`, `*.rst`, `*.txt`).
  1. Run `/simplify`, naming the diff against the base branch as its scope in its arguments, so the review judges the cleaned-up code. Fold its changes into the branch's commits with a fixup or amend, so each commit still matches the PR description.
  2. Run `/jacoelho:code-review-proven medium --include-nits` on the diff against the base branch.
  3. Drop REFUTED and UNREACHABLE findings, and list them in the conversation with their evidence. For a NEEDS-DECISION finding, ask the user its question and keep the PR unopened until it is answered. Classify each remaining finding. Low severity means the finding cannot change behaviour, a contract, or data: naming, style, minor cleanup. Every other finding is material.
  4. Fix material findings whose fix is clear, and cheap low-severity ones in the same pass. Keep a CONFIRMED finding's proof as its regression test, renamed to fit the project's tests. In the third round, fix only low-severity findings: no review follows it, so a material finding stays open. Send `jacoelho:consultant` only the material findings you plan to reject or whose handling is uncertain, with the planned handling of each, because a rejected material finding is the one judgement nothing else checks. This is a standing exception to the consult-once rule in `CLAUDE.md`. Then, except in the third round, run `/simplify` on the fixes. Fold the changes into the branch's commits as in step 1.
  5. If step 4 changed code, run step 2 again on the new head and repeat from step 3. Judge every finding afresh, including those rejected earlier.
- Stop after three review rounds. A material finding still open then, or one that returns after two fixes, follows the second-failed-fix rule in `CLAUDE.md`; the PR stays unopened until it is resolved.
- Then open the PR, and report the remaining low-severity findings in the conversation.

## Merging

- After opening a PR in a repository owned by `jacoelho` on GitHub, merge it without asking once every check has passed on the current head and no material finding or question is open. Then update the local default branch and delete the merged branch.
- Ask before merging when the merge itself starts a release or a deployment, or when the change alters the format or content of persisted data. Read the workflows that run on a push to the default branch to find out.
- Do not use an administrator override to skip a failed, pending or missing check unless asked. When the repository has no checks, the repository's own test command passing on the head takes their place.
- In any other repository, open the PR and stop.
