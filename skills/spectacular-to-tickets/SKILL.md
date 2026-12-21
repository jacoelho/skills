---
name: spectacular-to-tickets
description: Turns the settled decisions under specs/ into a plan of ordered tickets. Checks each decision against the code with tests (tested, missing, wrong or partial), writes the big picture and vertical-slice tickets in build order, has acceptance Design lines written for every ticket, settles the gaps, tickets, lines and assumptions in one review with the owner, then builds one ticket at a time with its acceptance tests written and locked first, marking each done in the plan. Refuses while the specs in scope hold an open question. Use when asked to plan, slice, ticket or break down work from specs, or to find how much of a spec the code already does. Not for settling behaviour (use jacoelho:spectacular) or for test design alone (use jacoelho:testing).
argument-hint: "[spec file, directory or entry ID ...]"
---

# Spectacular to tickets

The plan lives in `.tickets/`: `PLAN.md` holds the big picture and links every ticket, and each ticket is one file. Every ticket traces to entries under `specs/` and carries the acceptance lines that say when it is done. `PLAN.md` marks each ticket done in the commit that finishes it.

Run the tool as `python3 "${CLAUDE_SKILL_DIR}/scripts/tickets.py" <command>` from the top of the repository. It needs Python 3.9 or later, git, and the `jacoelho:spectacular` skill beside this one, whose tool reads the specs. `check` reports what to fix, and warns about a test marked to skip in a ticket's `Tests:` directory; `next` prints the ticket to build next and the base commit for its tests. Act on what they print.

## 1. Gate

The scope is the spec files or entry IDs the user names, or every file under `specs/` when they name none. Run `tickets.py check <scope>`. It refuses while an entry in scope is an open question or any entry under `specs/` is malformed, and reports what else `jacoelho:spectacular` flags in scope: settle or fix those with `jacoelho:spectacular` and stop. Otherwise it prints how many entries are in scope.

## 2. Check each entry against the code

Reading code is not evidence. For each entry in scope, find an existing test that asserts what the entry says, or write a probe: a test through the boundary a consumer uses that asserts it, in a new file whose name contains `zz_probe_<n>` and follows the runner's convention, such as `zz_probe_1_test.go` or `test_zz_probe_1.py`. Run only that test, and classify by what it shows:

- **Tested**: it passes. Keep it as an ordinary test: rename the file and the test to fit the project, and `git add` it.
- **Missing**: it fails because the operation does not exist: an unknown command, a missing route, an unresolved symbol.
- **Partial**: some of what the entry says holds. Record what is missing.
- **Wrong**: the operation runs and does something else. Record what it does.

Delete each failing probe once its gap is recorded; `check` reports any probe left in the tree.

Probe every entry first. An assumption the code does differently (Wrong) overrides behaviour users may rely on, and nobody decided to change it. Turn each such assumption into a question with `jacoelho:spectacular`, all in one round: the assumption and what the code does are its options, and what the code does is its default. The gate then stops until the owner settles them; probe each again against the answer. A Rule is the owner's decision, so its gap stands, and the owner sees it in step 6.

## 3. Write the big picture

`.tickets/PLAN.md`:

```markdown
# Plan: <the goal in one line>

Specs: specs/imports.md

## Interface

The boundary the tests go through, the routes, commands or exported signatures every ticket's tests use, how to build and start the program and how a test finds it, and the directory for acceptance tests. Mark each detail no source states.

## Order

Why the tickets run in this order: prefactors, then the walking skeleton, then the rest.

## Journeys

Each flow that crosses tickets, naming the ticket that completes it. Its Design line lives in that ticket.

## Tickets

- [ ] [Import a recipe from a URL](01-import-from-url.md)
- [ ] [Refuse an unreachable host](02-unreachable-host.md)

## Gaps

- IMP-1 Missing
- IMP-2 Wrong: an unreachable host returns 500.
- IMP-3 Tested: imports_test.go TestImportOverOneMegabyteIsRefused
```

The Specs line names the scope as spec files, directories or entry IDs; when it names entry IDs, every entry the plan adds later goes on it too. A Tested line names the test file, then the test as that file defines it. Gap lines record the code as the plan found it and do not change as tickets finish.

## 4. Slice into tickets

- A ticket is a vertical slice: one path through every layer that can be shown working on its own, small enough for one fresh session.
- Only Missing, Wrong and Partial entries get tickets, and each of them is delivered by at least one.
- A change that makes a slice easy and alters no behaviour comes first, as its own ticket with `Delivers: none`. Its acceptance lines are characterisation: the expected value is what the code does before the plan.
- Tickets are built in number order, from 01. Number each after every ticket it needs.
- Describe behaviour, not files: no paths or code outside the Interface section and the `Tests:` line.

Name the directory for each ticket's acceptance tests on its `Tests:` line: one of its own, under the directory the Interface names. Leave `## Acceptance` empty; step 5 fills it. `.tickets/02-unreachable-host.md` once filled:

```markdown
# 02: Refuse an unreachable host

Delivers: IMP-2
Tests: tests/acceptance/02

What it adds, in a few sentences.

## Acceptance

1. Import from a host that does not answer - HTTP POST /imports; catches: a 500 or a hang; expected: 422 (IMP-2); doubles: none; reuse: none [IMP-2]

## Out of scope

Retries.
```

## 5. Design acceptance lines for the whole plan

Fill in [the acceptance brief](../testing/assets/acceptance-brief.md) for pass 1 and give it to one author subagent, so every line uses one interface and sees the whole plan:

- Request: `.tickets/`. Recorded decisions: the spec files in scope.
- Boundary, interface, how to start the program, and the directory: the Interface section. Each ticket's tests go in the directory its `Tests:` line names.
- Most Design lines: 40 in total, which `tickets.py check` enforces.
- Base commit: `HEAD`.
- Below the fields, add: "Group the Design lines by ticket number. End each line with the entry IDs it checks, in brackets. Put each journey's line in the ticket that completes it."

Put each ticket's lines under its `## Acceptance`, and run `tickets.py check` until it passes.

## 6. One round with the owner

Send one list, referring to each line as ticket and line number, such as 02.1, then end your turn:

1. the gaps: each Tested entry with its test, and each Wrong and Partial entry with what the code does;
2. each ticket: number, title and what it delivers;
3. each ticket's Design lines;
4. the author's questions, numbered Q1, Q2 and on, each with the answer it would pick;
5. the review list of `jacoelho:spectacular`, so the assumptions the plan builds on are settled before any ticket.

Apply the reply. Corrections change the lines they name. Record each answer to an author question as an entry with `jacoelho:spectacular`, and each question left unanswered as an assumption of the author's pick. Give each such entry a gap line as in step 2, and cite it from the lines it settles, in a ticket that delivers it unless it is Tested. Apply the reply to the review list as `jacoelho:spectacular` describes. A correction to an entry is a rewrite with `jacoelho:spectacular`; check that entry against the code again. Run `tickets.py check` and commit `.tickets/`, the kept probes and the spec changes together.

## 7. Build one ticket at a time

`tickets.py next` prints the ticket to build:

1. Give the author pass 2 with that ticket's approved lines, the owner's answers, the brief's fields as in step 5, and the base commit `next` prints.
2. Run `python3 "${CLAUDE_SKILL_DIR}/scripts/weak_tests.py" <directory>` on the ticket's `Tests:` directory, then `tickets.py check`, then the tests. `weak_tests.py` reports a test with an empty body or no assertion; `check` warns about a test marked to skip in the forms it knows, and the test run lists every test the runner skipped. Give each to the author in pass 2 with its report, unless the author shows that a helper the test calls fails it. `weak_tests.py` checks Go, Rust and TypeScript with ast-grep, and warns about tests in another language, which it leaves unchecked.
3. Commit the tests alone. That commit is the lock `jacoelho:testing` describes, and `check` reports any later change to the ticket's `Tests:` directory. A change the owner approves through the dispute route is committed with a trailer naming the disputed lines, such as `Dispute: 02.1`, and becomes the new lock. `check` trusts the trailer and cannot tell who approved the change, so the owner reviews each dispute commit, and the change is made outside the build session. Merge the build without squashing while `.tickets/` exists, so each lock commit still holds the tests alone. Commit shared test support, such as a harness or a dependency, before the lock, and ignore output the tests generate in `.gitignore`. A locked `Tests:` directory does not move. The deny rules below keep only file-edit tools off the tests; a dispute commit made from the build session through the shell is what the owner's review catches.
4. Build until they pass, keeping `specs/` true as `jacoelho:spectacular` describes. Build under the deny rules `next` prints, which keep file-edit tools off the ticket and its tests while `PLAN.md` stays editable; `check` reports a change made any other way that no `Dispute:` trailer covers: start the build session with `claude --disallowedTools '<rules>'`, or add them to `permissions.deny` in `.claude/settings.local.json` until the ticket is done.
5. In the commit that finishes the ticket, mark it `[x]` in `PLAN.md`. Run `tickets.py check` first.

`check` warns when an entry in scope changed after `.tickets/` was last committed, and names the lines of unfinished tickets that cite it. Check the entry against the code again. A change to the Interface goes into `PLAN.md` first; a locked test it breaks follows the dispute route of the lock. Any other change to an approved line, from a changed entry or the Interface, goes to the author in pass 1, then to the owner, before pass 2.

A new entry in scope that arises after step 6, from a gap found while building, is checked against the code as in step 2 and gets its gap line. An entry for a detail the current ticket needs is built in that ticket, and recorded Tested. Its acceptance line is added outside the build session, as the last sentence of this paragraph describes, and its test, a change to locked tests, is then committed with a trailer naming that line. Other new work goes in a ticket not yet started, one with no tests committed, or in a new ticket numbered where it must run, renumbering later tickets not yet started with `git mv` when no number is free. A finished ticket does not change, so new work on what it delivered goes in a new ticket. The author writes the new lines in pass 1, and the owner approves them before pass 2.

When `next` reports every ticket done, hand the owner the review list of `jacoelho:spectacular`, which now holds the assumptions made while building, and apply the reply. Then delete `.tickets/` in its own commit; the history keeps the plan. Under `jacoelho:spectacular --first`, close the spec after that, as `jacoelho:spectacular` describes.
