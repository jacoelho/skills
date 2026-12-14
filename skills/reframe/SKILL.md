---
name: reframe
description: Turns a rough description written in everyday words into a prompt that uses the exact expert terms for what it describes. Finds each vague phrase, looks up the term the repository uses for it and the established term in its field or a neighbouring one, teaches each term in a short glossary with its source and the near-miss it is not, then rewrites the prompt with those terms. Use when the user says they lack the words for something, describes a problem loosely ("the thing where it keeps redoing stuff"), or asks to reframe or put a description into the right terms or vocabulary. Does not carry out the prompt. Not for filling in a prompt's missing goal, scope or done criteria (use jacoelho:sharpen-prompt).
argument-hint: "<rough description>"
---

# Reframe

The user knows what they mean but not what it is called. A model reading their words fills the gap with the most common reading, which is often not theirs. An expert term carries a definition both sides already share, so the right word replaces a paragraph of explanation and removes the wrong readings. The result has two parts: a glossary that teaches the user the terms, and the prompt rewritten with them.

Do not start the work the description asks for, even when its intent is clear. The result is the glossary and the prompt. With no description in the arguments, ask for it and stop.

## 1. Find the vague phrases

Read the description and list each phrase that names a concept indirectly: a description of symptoms ("it keeps doing it twice"), a placeholder ("the thing", "that stuff"), a vague verb ("clean up", "fix the flow"), a colloquial word for something that has a technical name ("laggy", "jumpy", "stale"), or a word that has a different meaning in this repository. Leave alone phrases that are already precise and words that carry the user's preference rather than a concept ("simple", "nice"). When no phrase needs a term, say the description already uses precise terms and stop, pointing to `/jacoelho:sharpen-prompt` if it lacks a goal, scope or done condition.

## 2. Find the term for each

Look in all three places. The prompt uses the repository's term when there is one; otherwise the field's term, unless a neighbouring field names the same mechanism more precisely. The glossary gives each term that adds something, since the field's term is the one the user can search for outside this codebase:

1. **The repository.** Identifiers, types, package and module names, docs, specs, ADRs, glossaries, `CLAUDE.md`, test names and recent commit messages. A term the codebase already uses is the one its reader will recognise and search for. Record it with `file:line`.
2. **The field.** The established term in the discipline the description belongs to: an RFC, a standard, a framework's documentation, or the term practitioners use for it. Record the field and the defining source, citing a document (an RFC number, a specification section) only when you know it defines the term: a wrong citation sends the user to check something that is not there.
3. **A neighbouring field.** When the concept is better named elsewhere, borrow that name and say where it comes from. A retry that must not charge a card twice is "idempotency" from distributed systems; a page that shifts while loading is "layout shift" from web performance; a value two systems each keep their own copy of needs a "single source of truth" from data management. Borrow only when the neighbouring term describes the same mechanism, not a loose analogy.

Use a term only when you can state its definition and know it is established. When you are unsure a term is standard, report it after the prompt (see Output) rather than present it as settled; an invented or misremembered term misleads the reader more than the user's own words did.

Three cases need a decision:

- **The repository and the field disagree.** Use the repository's term in the prompt, since its reader works in this code, and give the field's term in the glossary. When the repository uses the field's term for a different concept, never use that word bare in the prompt: qualify it ("HTTP session, not the `Session` database transaction type") and explain the collision in the glossary, since it is the confusion this repository's reader is most likely to fall into.
- **A precise term commits to more than the user said.** "Make it faster" becomes "reduce p99 latency" only if tail latency is what they meant; the term chooses a metric for them. When a term narrows the meaning and the user's words do not settle it, the phrase is open: step 3 asks about it. A repository that tracks one metric is evidence for it, not a settlement.
- **A phrase fits terms that would send the work in different directions.** "It shows old data" could be cache invalidation, a stale read from a replica, or a UI that does not re-render. Check the repository first: it often rules out all but one. Ask about what it does not settle.

## 3. Ask about what the repository does not settle

Ask about the phrases left open by step 2: those whose candidate terms would send the work in different directions, and those where the only precise term narrows what the user said. Ask once, with the `AskUserQuestion` tool, up to four questions, one per phrase; with more than four, ask about the four whose wrong reading would change the work most. Each question quotes the user's phrase and asks which they meant. Its `header` is the phrase shortened to at most 12 characters. Each option's label is a term, with " (Recommended)" at the end of the first, your recommendation; its description gives the term's meaning and what the prompt would ask for under it. The tool takes two to four options: when a phrase has one candidate term, the second option is "Keep my words", which leaves the phrase open; when it has more than four, ask that phrase as text. An answer typed under Other that names a term is used when you can define it; otherwise the phrase stays open. If the user dismisses the dialog and writes in chat, read that message as the answers; if they dismiss it with no message, ask the same questions once as text. When the tool is not available, ask them as a numbered list, each naming the recommended term and its meaning, say that replying yes accepts every recommendation, and wait for the reply. A phrase not asked about, or still open after the answers, keeps the user's words in the prompt and is reported as open. If no phrase is open, skip this step.

## 4. Rewrite the prompt

Replace each vague phrase with its term, keeping the user's intent, order, tone and language. Where a term is uncommon, define it in the prompt in a few words, since the prompt's reader may not know it either. Carry every fenced or pasted block over unchanged, byte for byte. Add no requirements, scope or steps the user did not give: when the description lacks a goal, a done condition or boundaries, the rewrite still uses the right words for what is there, and the closing line suggests `/jacoelho:sharpen-prompt` for the rest.

Before output, read the rewritten prompt as a reader who never saw the original: every term should be one that reader can look up or that the prompt defines, and the prompt should ask for no more and no less than the original did.

## Output

First, the glossary as a table, one row per term:

| Your words | Term | Meaning | Source | Not to be confused with |
|---|---|---|---|---|

Meaning is one plain sentence. Source is `file:line` for a repository term, or the field and, where one exists, the defining document for the others. The last column names the nearest term with a different meaning, so the user learns where the edge is; leave it empty when there is none worth naming.

Then the rewritten prompt in one `markdown` block, ready to copy, fenced with at least four backticks and one more than the longest run of backticks inside it.

After the block, one line for each term you were unsure is standard, one line for each open phrase with its candidate terms, and one line pointing to `/jacoelho:sharpen-prompt` when the prompt still lacks a goal, scope or done condition. Omit the lines that have nothing to report.
