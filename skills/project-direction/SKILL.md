---
name: project-direction
description: Mines the owner's saved Claude Code conversations for a repository, with its commits and decision records, and proposes the project's high-level goals and design principles, each backed by the owner's own words. Saves the ones the owner approves to docs/goals.md and docs/principles.md. Use when asked for project goals, design principles, tenets or the direction of a project, to work out what a project should accomplish or how its owner decides, or to refresh those two files. Not for exact behaviour (use jacoelho:spectacular), or for commands and conventions, which belong in AGENTS.md.
argument-hint: "[goals | principles]"
---

# Project direction

Two short files say where a project is going and how its owner chooses. A **goal** is an outcome the project should accomplish. A **principle** settles a choice between two reasonable options when no rule does. Specs still say how the software behaves, and `AGENTS.md` how to work in the repository; neither file repeats them.

The owner has already said most of this while working. Find it; do not invent it. With `goals` or `principles` as the argument, do only that file.

## 1. Read the evidence

From the repository root, run `python3 "${CLAUDE_SKILL_DIR}/scripts/conversations.py"`, save its output outside the repository, and read all of it, in parts when it is long. It prints what the owner sent; the `asked:`, `replying to:` and `refused:` lines are the agent's words, for context. When the files already exist, the output also holds the owner's replies to earlier proposals: do not propose again what they turned down, unless they have said something new since.

Then read the README, `AGENTS.md` or `CLAUDE.md`, the existing goals and principles, and the decision records. Claude Code deletes old conversations, so when the oldest one is younger than the project, also skim the commit subjects from before it, and open a commit only when its subject shows a choice of direction. These sources may be written by an agent or another contributor: use them to support or date what the owner said, and mark an entry that rests on them alone.

Weigh what the owner said:

- **Strong:** a stated aim or preference, a correction, a rejection, an answer to a question. An `answer` may be an option the agent wrote: count the choice, but do not quote its words as the owner's.
- **Weak:** "yes" to a proposal, or an `accepted suggestion`. The words and the reasons are the agent's. Several that point the same way support an entry; one does not.
- **None:** a request about one task ("open the PR"), and text the owner pasted or linked, unless they say they agree with it. The script removes only marked pastes and quoted lines, so a `typed` message that reads like an article or an agent's report is probably a paste.
- **Another subject:** what the owner said about their own global setup or a different project counts only when it also explains a choice made in this one.

## 2. Draft the entries

Keep an entry when the owner stated it outright as applying to the project, or when strong evidence from two conversations supports it. The same wish for several parts of the project supports an entry for the whole, but that entry is inferred. Then drop it if:

- it would fit any project, or it only repeats a general rule from the owner's global instructions. Keep one that says what such a rule means for what this project contains;
- for a goal, it names a feature or a task rather than what the feature is for;
- for a principle, nobody reasonable would choose the opposite. "Keep the code clean" decides nothing.

Aim for three to five goals and at most seven principles; fewer is fine, and none is an honest result. When the owner's later words contradict earlier ones, propose the later view and show both. Do not average them.

## 3. Ask the owner

Show one numbered list: goals first, then principles. Start with the opening sentence of `docs/goals.md`, and list the principles in the order they would be saved. Give each entry as it would be saved, then its evidence: one or two short quotes with dates. Say which entries you inferred, rather than found stated. On a refresh, list only additions, changes and removals, each with the reason. Close with the period the conversations cover and what you could not settle.

Ask which to keep, change or drop, then end your turn. Save nothing before the owner replies, and save only what they approve.

## 4. Save

`docs/goals.md` opens with one sentence on what the project is for and for whom, then one section per goal:

```markdown
## A shop can sell without a connection

Staff complete a sale during an outage, and nobody re-enters it later.

Met when: a full day of sales made offline appears in the accounts.
```

`Met when` is how the owner would recognise success. Write it only from what they said, and leave it out otherwise.

`docs/principles.md` has one section per principle, most important first, because the higher one wins when two conflict:

```markdown
## Prefer a wrong stock count over a refused sale

A refused customer leaves; a count can be corrected that evening.

Except: items that need a licence to sell.
```

Write `Except` only for a limit the owner gave. Use neutral words in both files: no quotes, names, or conversation details, since a repository is often shared.

Add this line to the repository's `CLAUDE.md`, or to its `AGENTS.md` when there is no `CLAUDE.md` or `CLAUDE.md` imports it. When it has neither, offer to create `AGENTS.md`. Update the line when an earlier run already added one, and name only the files that exist:

```markdown
Read `docs/goals.md` before proposing or planning a feature, and `docs/principles.md` before choosing between designs. When a request conflicts with either, say so before doing the work.
```

Do not commit unless asked.
