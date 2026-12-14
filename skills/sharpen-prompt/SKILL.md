---
name: sharpen-prompt
description: Turns an unclear prompt into one that is ready to copy and send. Maps the decisions the prompt leaves open, looks up the facts in the repository, decides the trivial ones, and interviews the user about the rest in up to three rounds, states its assumptions for whatever remains, then writes the prompt with goal, context, scope, done criteria, boundaries and report. --goal writes it as a Claude Code /goal command whose condition carries the checks and stop conditions. --consultant has jacoelho:consultant check the decisions and the finished prompt. Use when asked to sharpen, clarify, improve or rewrite a prompt or a brief for an agent, when the result wanted is that prompt rather than recorded decisions. Does not carry out the prompt. Not for pinning down product behaviour in specs (use jacoelho:spectacular), or for putting a rough description into the right terms (use jacoelho:reframe).
argument-hint: "[--goal] [--consultant] <prompt>"
---

# Sharpen prompt

The output is a prompt someone will paste into a fresh session or hand to an agent. Its reader has the repository but not this conversation, and fills every gap with a guess. A prompt is ready when a capable engineer who never saw this conversation could start from it, and would know when to stop and what to hand back.

Do not start the work the prompt describes, even when its intent is clear. The result is the prompt.

## Arguments

- `--goal`: write a `/goal` command (see Goal form). Without it, write the task form.
- `--consultant`: `jacoelho:consultant` checks the decisions before the first round and the prompt before output (see Consultant).
- Everything else is the prompt. With no prompt, ask for it and stop.

## 1. Map the decisions

Read the prompt against each section of the output form and list what its reader would have to guess: the outcome, what counts as done, the scope, what it may change, what to hand back, and with `--goal` when to stop. Add words with more than one reading in this repository ("review", "clean up", "the API") and parts that contradict each other.

Arrange these as a **design tree**: each decision branches into the decisions that depend on it. "Review the architecture" branches into which part, and the answer decides which modules the scope and boundaries name.

## 2. Look up the facts

Finding facts is your job, never the user's. For each node, check whether the repository settles it: code, tests, specs, docs, `CLAUDE.md`, recent history, the current branch's diff. Run cheap read-only commands; dispatch a subagent only for a sweep too large to do in a few calls. A fact found is not a question: record it with its source (`file:line`, or command and output) for the prompt's Context.

## 3. Decide the trivial ones

Decide a node yourself when all of these hold, and record it under Assumptions with a one-line reason:

- One option is clearly best given the repository's conventions or the prompt's evident intent.
- A wrong choice is cheap to undo and touches nothing outside the repository.
- It is not a preference about the outcome: how ambitious to be, what may be changed, what may be published, and whether to stop for approval are never trivial.

Two more kinds of node never become questions:

- One where every option would produce the same prompt. Drop it.
- One whose answer depends on what the work will uncover, such as which of several causes is real. Put it in Approach as a choice the reader makes on evidence and states in its Report.

Everything else is the user's decision. A never-trivial node stays the user's whatever else holds: if it depends on what the work uncovers, or the interview ends with it open, it becomes a **stop point** rather than a guess. In the task form a stop point goes in Boundaries as a place the reader stops and asks; in the goal form it goes in Impossible when, since a goal run cannot stop to ask.

## 4. Interview in rounds

Work the remaining tree in rounds. The **frontier** is every open decision whose prerequisites are settled: the questions you can ask now without guessing at answers you have not heard. Ask at most four questions a round, then wait. A question whose answer depends on another question still open in this round belongs to a later round.

A question may also be a **pivot**: one proposal that bundles two or three frontier decisions, none of them never trivial, and names each with the option it proposes, such as "Treat this as a quick fix: patch the failing path and skip the refactor?" In the text form, its Alternatives line gives the alternatives per decision, not per combination. Accepting it settles exactly the decisions it names, as the user's answers. Declining it settles nothing: its decisions stay on the frontier, each asked on its own from then on, and the pivot is not offered again. An answer in the user's own words settles only the decisions it states; the rest stay on the frontier, each asked on its own. Nothing is inferred from a pivot.

Pick first the decisions step 3 calls never trivial (ambition, what may change, publishing, approval), each asked on its own, then the rest. Within each group, prefer the question whose plausible answers close the most open decisions on average: count, for each answer, the branches under the options it rules out and the decisions it settles, each once. Rank a pivot like any other question, by the average of its accepted case and its declined case, which closes nothing. Break ties by the higher cost of getting it wrong. The rest of the frontier waits for the next round, by when an answer may have settled it.

Ask each round with the `AskUserQuestion` tool, one question per decision or pivot, up to its limit of four:

- **header**: a short title of at most 12 characters.
- **question**: standing on its own, since the user may see only the dialog: name what it is about. Put the evidence for the recommendation in the Recommended option's description. Ask a single decision neutrally ("Which part should the review cover?"), so the options answer it; ask a pivot as the proposal.
- **options**: two to four, the recommendation first with " (Recommended)" at the end of its label, each with a description saying what it would mean for the work. For a decision whose answer is a set, such as which modules are in scope, set `multiSelect`, list the recommended members first and mark each " (Recommended)"; the set the user selects is their answer, and an empty selection leaves the decision open. For a pivot, exactly two options: accept the bundle as proposed (Recommended), or decline it and take its decisions one at a time, with the decline option's description naming each bundled decision's alternatives. The user can always pick Other and type an answer.

If the user dismisses the dialog and writes in chat, read that message as the round's answers, or as a request for the prompt now; a message that changes the original prompt sends you back to step 1. If they dismiss it with no message, it does not count as a round: ask the same round once as text.

When `AskUserQuestion` is not available, or a decision in the round has more than four real options, ask the whole round as text instead:

```
**Q1. <title>**: <one proposal, phrased as your recommendation, such as "Limit the review to internal/billing?"> Alternatives: <each other option and what it would mean for the work>

Recommended: <your recommended answer, and the evidence for it>

---

**Q2. ...**

**Answer each question by number, or reply yes to accept every recommendation.**
```

In the text form, word each question so that "yes" accepts the recommendation; a bare "yes" to a round accepts every recommendation in it. Apart from "your call" (below), any answer the user gives, accepting the recommendation (yes in the text form, the Recommended option in the dialog) or choosing another option, settles the decisions it names as the user's answers. Each round's answers settle decisions and open the ones that hung off them: recompute the frontier, look up any new facts, decide any new trivial nodes, then ask the next round, up to three rounds in all. A question left unanswered rejoins the frontier and is ranked with the rest.

The interview ends when the frontier is empty, or after the closing block below. Do not fill an open decision with invented content; a made-up constraint steers the reader as firmly as a real one.

If decisions are still open once the third round's answers arrive, send one closing block listing the open frontier decisions, never-trivial ones excluded, and wait for one reply; no round follows it:

```
I will assume these unless you object:

1. <decision>: <your recommendation>
2. ...

**Reply with a number and your choice to change one, or yes to accept all.**
```

An item the user accepts, in any words, or changes is settled as their answer. An item they do not mention goes under Assumptions with your recommendation, marked unconfirmed. Decide the decisions below the frontier, and any the reply opens, from the settled answers, and record them the same way. Every never-trivial decision still open becomes a stop point.

The user can settle a question without deciding it. "Your call" adopts your recommendation, recorded under Assumptions; for a never-trivial decision it counts as the user's choice. When the user asks for the prompt before the frontier is empty, write it: make each open never-trivial decision a stop point, and list each other open decision under Assumptions with the recommendation the prompt follows, marked unconfirmed.

## Task form

The default output, for work a session does while the user is around. Sections in this order; leave out any that would be empty.

- **Goal.** The outcome in one or two sentences, and why it is wanted, so the reader can make the calls the prompt did not foresee.
- **Context.** What the reader needs and would not find quickly: absolute paths with line numbers, exact error text, the facts from step 2 with their sources, what was tried and ruled out. Quote evidence rather than summarising it into a conclusion the reader cannot check. Carry every fenced or pasted block from the original prompt over unchanged, byte for byte.
- **Scope.** What is in and out.
- **Approach.** Only in two cases. When the user chose a method, or a skill or agent owns one, name it rather than restating it. When step 3 left a choice to what the work uncovers, name the choice and the evidence that decides it.
- **Done when.** A result the reader can check without asking: a command that passes, a question answered with evidence, a file with stated content.
- **Boundaries.** What it may change and what it must not, every irreversible or outward-facing action it may not take (pushing, deleting, publishing, messaging people), and any point where it must stop for approval.
- **Assumptions.** The trivial decisions from step 3, the "your call" answers and the unconfirmed decisions from step 4, one line each, so the user can correct them before sending.
- **Report.** What to hand back: the answer first, evidence for each claim, each choice made on evidence and the evidence, what was not done and why.

## Goal form

With `--goal`, the output is a `/goal <condition>` command (https://code.claude.com/docs/en/goal). Setting it starts work at once with the condition as the directive; after every turn a separate small model judges, from the conversation alone, whether the condition is met, impossible, or not yet met, and Claude keeps working until it is met or impossible. The evaluator runs no commands and reads no files, so every check must be something the worker's own output can show.

Write the condition with these parts, in this order:

- **Goal.** The outcome and why, as in the task form.
- **Met when.** One measurable end state and the check that shows it, as output the worker must print: "`go test ./...` exits 0, with its final output shown", "the plan file exists and its content is shown". Add the constraints that must still hold at the end, such as "no exported API outside internal/billing changed, shown by `git diff --stat`".
- **Minimum.** For hard or open-ended work: the smaller result that also counts as met when the target is out of reach, as checkable as the target, and how the worker must show the target was attempted. Without it, a hard goal ends as impossible and the work done on the way is not handed back.
- **Impossible when.** The stop conditions: a boundary would have to be crossed, a decision belongs to the user, the evidence contradicts the goal's premise. The worker must state which one occurred and its evidence, so the evaluator can judge it.
- **Bound.** A turn limit, `or stop after N turns`, sized to the work; when the size is unclear, make it an interview question. The worker reports progress against it each turn.
- **Context, Scope, Approach, Boundaries, Assumptions** as in the task form, kept short.
- **Report.** What the final turn must print: the result against Met when, the minimum reached, the stop condition with evidence, or, when the turn bound ends the work, what was done, what remains and the Met when check as it stands, saying plainly that the target was not reached. In every case, each choice made on evidence and the evidence.

The condition holds at most 4,000 characters. When it would be longer, move Context and Approach into a first message to send before the goal, ending with "Read this and reply only with questions; the work starts with the /goal that follows", and keep the goal's condition to the remaining parts. If it is still too long, move Assumptions and the detail of Scope there too, and shorten the rest; Met when, Minimum, Impossible when and Bound always stay in the condition. Remind the user that unattended goal turns need auto mode, since a goal does not change the permission mode.

## Writing

- Self-contained: no "as discussed", "the bug", "our approach". Define any term this conversation coined.
- Give the outcome and the constraints, not a step-by-step script, unless the steps are themselves the requirement.
- Leave out what any capable agent knows, such as how to run tests. Every line should be something the reader would otherwise get wrong.
- State difficulty as a fact where it matters; praise and encouragement add no information.
- Write in the language of the original prompt.

Before output, read the prompt as its reader and confirm: every noun phrase points to something the prompt defines or the reader can open; Done when, or Met when, can be checked without asking anyone; the reader knows what it must not do and when to stop.

## Consultant

With `--consultant`, you do every step and `jacoelho:consultant` checks your work at two points, as a second opinion within its usual short reply.

1. After step 3, send it the original prompt, the repository root, the path `${CLAUDE_SKILL_DIR}/SKILL.md`, whether `--goal` was given, and your design tree: the facts with their sources, the trivial decisions with reasons, the nodes dropped or left to evidence, and the open decisions with your recommendations. Ask which facts are wrong, which trivial decisions belong to the user, which open decision is missing, and which recommendation it would change.
2. Check each source it cites before acting on its advice, then adjust the tree and start the rounds.
3. Before output, send it the finished prompt with the same context and ask what its reader would still have to guess. Fix what it finds, and apply the checks in Writing again.

## Output

The prompt in one `markdown` block, ready to copy, fenced with at least four backticks and one more than the longest run of backticks inside it, so a code block inside does not end it; with `--goal` and a long condition, the first message and the `/goal` command in two blocks, in sending order. After them, outside the blocks, at most three lines: the facts the repository settled, and any assumption that would be costly if wrong. With `--goal`, add one more line: unattended goal turns need auto mode.
