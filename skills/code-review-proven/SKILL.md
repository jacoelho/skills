---
name: code-review-proven
description: Run /code-review with the same arguments, merge duplicate findings, then prove or refute each behavioural finding with a throwaway test against the real code and check each rule or style finding against its cited rule. Proven and rule-checked findings are reported as confirmed, and unproven or undecided ones as plausible. Use when asked for a code review whose findings are proven, reproduced or verified by tests.
argument-hint: "[low|medium|high|xhigh|max] [PR number | branch | path] [--max-findings <n>|all|default] [--fix] [--comment]"
---

# Code review, proven

A behavioural finding claims: through this entry point, with this input, the code does B where the contract says A. Each such claim gets a test that runs the real code. Reading the code again is not proof of a behavioural claim in either direction.

A static finding claims: this line breaks this written rule. It has no runtime behaviour to test, so it is checked by reading the rule and the line.

This skill writes and runs new tests during review, which `jacoelho:testing` reserves for implementation. The exception covers only the throwaway proof files below. Tracked files end the run as they started, unless `--fix` was passed.

## Review

Invoke the `code-review` skill with the arguments unchanged, except `--fix` and `--comment`: hold those back. A proof needs the unfixed code, and only triaged findings should be posted, and only CONFIRMED or VERIFIED ones fixed. Level, target and `--max-findings` pass through, including code-review's reuse of the last level when none is given.

When the review returns no findings, report that and stop.

## Proof tree

Proofs run against the code that was reviewed. A proof on different code proves nothing about the finding.

- Current diff or a path: the working tree.
- A PR or branch: resolve the reviewed commit, `gh pr view <n> --json headRefOid` for a PR or `git rev-parse <branch>` for a branch (fetch `refs/pull/<n>/head` first if it is missing locally). Use the working tree only if `HEAD` is that commit and `git status --porcelain` lists no tracked changes. Otherwise `git worktree add --detach` that commit at a path under `${TMPDIR:-/tmp}` and write proofs there. Never switch branches or stash in the working tree. Remove the worktree after cleanup.

State in the report which tree and commit the proofs ran on.

Record `git status --porcelain` of the proof tree before writing anything.

## Triage

Static checks read cited lines and repository rule files as they are on disk in the proof tree.

1. **Merge duplicates.** Findings that describe one defect, at the same line or in the same hunk, become one finding. Findings that share a root cause at different sites stay separate, each with its own proof and verdict, and the report notes the shared cause. Record which review findings were merged.
2. **Split.** A finding is static when its expected result comes from a written rule (`CLAUDE.md`, `REVIEW.md`, a rules file, a style guide) and the defect changes no runtime behaviour: comments, naming, formatting, docs, a forbidden construct. Every other finding is behavioural and goes to Per finding.
3. **Check static findings.** Before the brief, confirm each cited rule: read a repository file, or find the rule in this session's loaded instructions for a user-level source such as `~/.claude/CLAUDE.md` or `~/.claude/rules/`. A repository rule not found makes the finding REFUTED, with the sources searched. A user-level rule not in the loaded instructions makes it UNPROVEN, because the file may load only for some paths. Hand the rest to one subagent in a single brief that names the proof tree's path, and tell it to read files only there. Each item carries only the rule quoted verbatim with its source path, the cited `file:line`, and the claimed breach, with no reasoning from the review. The quoted rule is authoritative, and the subagent does not read rule files. It returns, for each item, VERIFIED with the line quoted against the rule, or REFUTED with the line and why the rule does not apply or is met.

## Per finding

Work through findings one at a time in this session: proofs share packages, and one proof that fails to build breaks every other proof run in its package.

1. **Claim.** State entry point, input, expected result with its source, and the predicted wrong result. Look for the source in this order and cite the first that settles it:
   - a contract: docs, doc comments, types, specs, `REVIEW.md` or `CLAUDE.md`;
   - an invariant every reasonable contract keeps: no data loss, no duplicated side effect, no panic or unhandled exception on input a caller can produce, no swallowed error, no leaked resource;
   - the change's intent: the PR description, commit messages, or tests added or changed in the diff;
   - the behaviour at the base commit, when the cited code existed there and nothing in the change's intent claims to change it, which makes the finding a regression. Read it with `git show <base>:<path>` and cite the base line and what it does. The base commit is the merge base of the reviewed commit and the base branch; for a current-diff target, the merge base of `HEAD` and the branch the review compared against; for a path target, the merge base of `HEAD` and the default branch;
   - callers that depend on the result, such as a caller that indexes the result without a length check, which depends on it being non-empty;
   - established practice: analogous code that handles the same case, such as sibling functions, other implementations of the same interface, or the same input handled elsewhere in the repository, together with their tests. Search for every such site, cite each one, and use the practice only when all of them agree. When they disagree, record the behaviours the sites show, with a `file:line` for each, and go on to the next source.

   When none settles it, the verdict is NEEDS-DECISION and no test is written. Its evidence is one question naming two concrete behaviours, taken from disagreeing sites when there are any, plus the sources checked, for example: "Should `Parse("")` return `ErrEmpty` or a zero `Config`? Checked: doc comment, PR description, base behaviour (also zero `Config`), 3 callers (none handle empty), 2 sibling parsers (one returns `ErrEmpty`, one zero value)."
2. **Reachability.** Trace from a production entry point, or an exported API for a library, to the defect. Test inputs must be ones a caller can produce. Do not bypass validation, build values the constructor rejects, or call an unexported helper with inputs its callers never pass. A guard on every path makes the verdict UNREACHABLE: cite the guard as `file:line`. A failing helper-level test may still be shown as evidence of a latent defect, labelled as such.
3. **Test.** Write the smallest test at the highest boundary that reaches the defect. Assert the correct behaviour, so the test fails exactly when the defect is real. Apply the Oracle, Boundary and Isolation criteria from `jacoelho:testing`. Put it in a new file named with a `zz_proof_<n>` prefix where the project's runner discovers it, for example `zz_proof_3_test.go` in the package directory for Go. Prefix test and helper names with `Proof<n>` so proofs in one package do not collide. Do not edit existing files; the temporary probe in step 5 and fix in step 6, each restored afterwards, are the only exceptions.
   - Races: run with the race detector and a bounded repeat count, or force the interleaving with a controlled schedule.
   - Resource or efficiency claims: assert a measurable bound (allocations, call counts, query counts). Timing alone is UNPROVEN.
4. **Run** only that test, with a timeout of 2 minutes, for example `go test -run '^TestProof3' -count=1 ./pkg/x`. No network, shared environments, real services, golden-file updates or full-suite runs.
5. **Classify.**
   - Fails with the predicted wrong result: CONFIRMED.
   - Fails another way (build error, setup panic, a different value): the test is wrong. Fix it, at most two attempts, then UNPROVEN.
   - Passes: first show the test executed the line the finding cites, with line coverage from the same run (for Go, `-coverprofile`, plus `-coverpkg` when that line is in another package, and a block covering the line with a count above zero). Without a coverage tool, add a temporary panic or throw at that line and see the test hit it, then restore the file as in step 6. Then REFUTED. A passing assertion alone shows only that the assertion ran, not which path the test took. Not reached: rewrite the test, sharing the two attempts above, then UNPROVEN. A run that selected no test proves nothing.
   - Needs what step 4 forbids, or more than the timeout: UNPROVEN, with the reason.
6. **Counterfactual** for CONFIRMED, only when the fix is a few local lines: copy the file outside the repository, apply the fix, rerun and expect a pass, restore the copy and check with `cmp`. Skip otherwise and say so.

## Cleanup

Move every proof file to `${TMPDIR:-/tmp}/code-review-proven/<repo>-<timestamp>/`, keeping relative paths. Check that `git status --porcelain` matches the snapshot; report any difference. Then remove any worktree this run added.

## Report

One row per finding, in review order:

| # | Finding | Verdict | Evidence |
|---|---|---|---|

Evidence is the command and the observed failure line (CONFIRMED), the rule and the quoted line (VERIFIED), the passing run and how the path was shown to be reached, the compliant line, or the sources searched for a missing rule (REFUTED), the guard `file:line` (UNREACHABLE), the question and sources checked (NEEDS-DECISION), or the blocker (UNPROVEN).

List merged findings under the finding that absorbed them, or, when reporting through `ReportFindings`, in that finding's `failure_scenario`.

If the review reported through `ReportFindings`, call it again with CONFIRMED and VERIFIED findings as `CONFIRMED` and UNPROVEN and NEEDS-DECISION as `PLAUSIBLE`, each with its evidence in `failure_scenario`. That tool forbids also printing reported findings as text, so the table then lists only the findings it drops.

End with the folder of saved proofs. A CONFIRMED proof is a ready regression test for the fix.

## Held-back flags

- `--comment`: add CONFIRMED, VERIFIED, UNPROVEN and NEEDS-DECISION findings to one pending review on the PR, written as in Comment format. Post nothing else, and never submit the review: the user reads, edits and submits it on GitHub. Without a PR target, post nothing and say so.
  1. GitHub allows one pending review per user per PR. List reviews with `gh api repos/{owner}/{repo}/pulls/<n>/reviews` and look for one in state `PENDING` by `gh api user --jq .login`. If one exists, post nothing, report its URL and print the comments in the reply so the user can add them; never delete or submit it.
  2. Write a JSON file under `${TMPDIR:-/tmp}` with `commit_id` (the reviewed commit from Proof tree) and `comments`, each with `path`, `line`, `side: "RIGHT"` and `body`, and no `event` field: without `event` GitHub creates the review as `PENDING`. A finding whose line is not in the diff goes in the review's `body` with its `path:line`, because GitHub rejects the whole request when any inline comment falls outside the diff.
  3. Post it with `gh api -X POST repos/{owner}/{repo}/pulls/<n>/reviews --input <file>`, check the response has `state` `PENDING`, and report the review's `html_url`.

## Comment format

A comment on a behavioural finding is a question that names the case, then the claim from step 1: the cited line and its wrong result, and how a caller's input reaches it. A comment on a static finding is a question naming the line and the rule, then the rule quoted with its source. A comment on a NEEDS-DECISION finding is its question, then the sources checked.

> Could this fail when `items` is empty? `items[0]` on line 42 would panic, and the handler passes the request body through without checking it.

- Ask a question even for CONFIRMED findings. Follow the question with the evidence so it does not read as a quiz: for CONFIRMED, the proof's run command and failure line; for VERIFIED, the rule quoted against the line; for UNPROVEN, what blocked the proof.
- Propose no fix: no suggested code, no suggestion block, no "consider". The fix belongs to the author.
- Address the code, not the author: "this", "line 42", never "you".
- No severity label, praise or preamble.
- `--fix`: only when the proof tree is the working tree; fixes made in a temporary worktree would be deleted with it. Otherwise apply nothing, say why, and name the command to check out the reviewed commit and rerun. When allowed, apply fixes to the working tree for CONFIRMED and VERIFIED findings only, then copy each fixed behavioural finding's proof back, run it, report whether it now passes, and move it out again unless asked to keep it.
