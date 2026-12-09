# Pull requests

## Branches

- Never commit to the default branch unless asked. Create a branch first.

## Commit messages and PR descriptions

- Write commit messages and PR descriptions with the `jacoelho:technical-writing` skill, using its commit-message profile for both.
- Title: conventional commit (`fix: ...`, `feat: ...`), naming the specific change.
- Body: prose paragraphs, one change per paragraph, leading with behaviour and breaking changes. A large change gets more paragraphs, not denser ones. A short list is allowed for three or more parallel items, such as renamed fields or removed options. No headings or hard wrapping. Use the same text for the commit and the PR description.
- Do not report verification in either: no paragraph on which tests, linters, benchmarks or CI checks ran or passed. Report that in the conversation instead.

## Review before opening

- When asked to open a PR, review the branch first, so the human reviewer does not spend a round on defects a review would catch. Run `/code-review` on the diff against the base branch, then:
  1. Classify each finding. Low severity means the finding cannot change behaviour, a contract, or data: naming, style, minor cleanup. Every other finding is material.
  2. Fix material findings whose fix is clear, and cheap low-severity ones in the same pass. Send `jacoelho:consultant` only the material findings you plan to reject or whose handling is uncertain, with the planned handling of each, because a rejected material finding is the one judgement nothing else checks. This is a standing exception to the consult-once rule in `CLAUDE.md`.
  3. If step 2 changed code, run `/code-review` once more on the new head and repeat. Judge every finding afresh, including those rejected earlier.
- Stop after three review rounds. A material finding still open then, or one that returns after two fixes, follows the second-failed-fix rule in `CLAUDE.md`; the PR stays unopened until it is resolved.
- Then open the PR, and report the remaining low-severity findings in the conversation.
