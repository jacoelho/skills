# jacoelho

A Claude Code plugin with my personal skills, subagents and hooks. This repository is both the plugin and its marketplace.

Skills live in `skills/`, agents in `agents/`, hooks modules in `hooks/`, and tests in `tests/`. Everything is namespaced by the plugin name: skills run as `/jacoelho:<name>` and agents are `jacoelho:<agent>`.

## Sharpen prompt

`/jacoelho:sharpen-prompt [--goal] [--consultant] <prompt>` turns an unclear prompt into one ready to copy. It maps the decisions the prompt leaves open, looks up the facts in the repository, decides any choice that is cheap to revert, other than outcome preferences such as scope, ambition and product choices, and records it as an assumption, and asks you about the rest in up to three rounds of at most four questions, then lists what it will assume for anything left. It makes the task deeper, not bigger: it asks what a top practitioner would do, the raw material they would start from, the methods and tools they would use, and what besides you or the agent would show the result is right, and writes those into the prompt. Choices an experiment can settle become prototypes the agent runs before recommending one; product and preference choices stay yours. It never carries out the prompt.

- `--goal` writes a [`/goal`](https://code.claude.com/docs/en/goal) command that points to a brief file under `.briefs/`, kept out of commits through the repository's local git exclude file, holding the context, scope, approach and assumptions; the condition itself states the check that shows it is met, a fallback minimum for open-ended work, the stop conditions and a turn bound.
- `--consultant` has `jacoelho:consultant` check the decision tree before the first round and the finished prompt before output.

## Reframe

`/jacoelho:reframe <rough description>` turns a description written in everyday words into a prompt that uses the expert terms for it. For each vague phrase it finds the term the repository uses, the established term in the field, or a more precise one from a neighbouring field, and shows them in a glossary with each term's meaning, source and nearest near-miss. It asks about phrases whose candidate terms would send the work in different directions, or whose only precise term commits to more than you said, then rewrites the prompt with the terms, defining uncommon ones, and adds no requirements, scope or steps. It never carries out the prompt; for a missing goal, scope or done condition it points to `/jacoelho:sharpen-prompt`.

## Project direction

`/jacoelho:project-direction [goals | principles]` works out a project's high-level goals and design principles from what you already said about it. A script reads the Claude Code conversations saved on this machine for the repository and prints the messages you sent and the answers you gave, without pasted text. Where your words need context, it adds the question you answered, the end of the agent message you replied to, or the start of the tool call you refused. The skill proposes each entry with your own words as evidence, and saves only the ones you approve.

- `docs/goals.md` says what the project should accomplish. It does not replace specs, which say how the software behaves.
- `docs/principles.md` says which option wins when two are reasonable, most important first.
- One line in `AGENTS.md` or `CLAUDE.md` says when to read them.

Claude Code deletes conversations after 30 days unless [`cleanupPeriodDays`](https://code.claude.com/docs/en/settings) says otherwise, so run it again before they go. A conversation belongs to the directory it started in. One that started elsewhere, such as in a parent folder, and moved here is not found, and one that started here and moved away is printed in full. A conversation from a removed worktree that was outside the repository is not found either.

## Context handoff

`hooks/handoff/` writes a handoff of a long chat so the work can continue in a fresh context instead of a compacted one. The model that writes it is a fork of the main thread: it sees the whole conversation and reads it from the prompt cache. It re-sends the last request, so it does not see the final assistant reply.

- **Offer:** after each turn, once the context reaches a percentage of the session's auto-compact threshold (the model's window when auto-compact is off), a row above the prompt box offers Write handoff or Not now. Not now keeps it away until the context drops below that point again.
- **Write:** the Write handoff button or `/handoff` saves the handoff to `<save folder>/<date>-<title>.md`, with common token formats (API keys, JWTs, private keys, bearer tokens) removed; a free-form password is not caught. That row then offers Continue fresh (runs `/clear` and sends the handoff as the first prompt; shown only while no turn runs), Copy and Close.
- **On compaction**, in `handoff` mode, manual and auto compaction write a handoff and the transcript becomes that message, followed by the newest assistant message and anything after it, which the fork did not see. Subagent compactions and idle precomputes always use Claude Code's own compaction, as does any compaction whose handoff fails; `handoff.log` in the save folder records why.

Set these in `/config` (stored under `pluginConfigs` in `settings.json`):

| Option | Default | Meaning |
|---|---|---|
| `handoff_offer_at` | `70` | Percent of the auto-compact threshold at which the row above the prompt box offers a handoff; `0` turns the offer off |
| `handoff_on_compact` | `core` | `core`: Claude Code compacts as usual. `handoff`: compaction becomes a handoff |
| `handoff_prompt_file` | bundled | The prompt, a plain text file; `{{cwd}}` is its one placeholder, and an unknown one fails with the file and placeholder named |
| `handoff_dir` | `~/.claude/handoffs` | Where handoffs and `handoff.log` are saved |

The bundled prompt is `hooks/handoff/prompts/handoff.md`; edit it in place or point `handoff_prompt_file` at your own copy.

## Comment policy

`hooks/comment-policy/` holds Claude to a comment policy: no comment by default, doc comments on public API where the language expects them, and no comment that restates the code. It is off by default. Set `comment_policy` in `/config` after installing `ast-grep` (`brew install ast-grep` or `npm i -g @ast-grep/cli`):

- `on`: the policy is added to every session's and subagent's context, and each turn's comments are reviewed.
- `review`: comments are reviewed, but nothing is added to the context. Use it when the policy already loads another way, such as a rules file.

With `on`, the policy text, `hooks/comment-policy/policy.md`, is added to the context of every session and subagent. Because a rule in context can still be ignored, the end of each main-loop turn also reviews the comments Claude added and sends the turn back once with any that break the policy.

- **What is reviewed:** comments Claude's turns wrote, in the main loop and in subagents. When a turn begins and no other turn is open, the hook records the commit checked out and the content of every reviewed file that differs from it, tracked or not, unless git ignores it. At the end of every turn, whether it answered, was interrupted or failed, it records them again, compares each changed file's two versions, and keeps the comments the turn added for review. A commit, a merge conflict or a sparse checkout in between makes no difference, and edits made with Edit, Write or a shell command count alike.
- **What is not the turn's:** comments already in the working tree when the turn began, committed or not; a comment whose text was in a line the turn removed, such as a `# noqa` on an edited import or a comment moved elsewhere; and, when the turn adds a line to an older comment block, the block's older lines.
- **When:** comments are judged at the end of each main-loop turn, the Stop, with those any subagent wrote since the last one; a subagent's comments are sent back to the main loop. A turn's Stop runs before its end event, and a turn sent back continues as the same turn, which ends after its second Stop; an interrupted turn ends with no Stop. A turn this hook already sent back once ends without another review; what it wrote while fixing is judged at the next prompt's Stop, and so is what an interrupted turn wrote. Edits the user makes while no turn is open are never reviewed. While the main loop is idle and background subagents run, a subagent that changed files only through Edit, Write or NotebookEdit is credited with the files those tools named, and the user's edits elsewhere are not reviewed; once a subagent runs a shell command or another tool that can write anywhere, the user's edits during its turn are counted as its own, and so are they while any such tool is still running.
- **Once:** each comment is reviewed once; one judged by a Stop that was interrupted before its findings reached Claude is judged again. A comment kept on purpose therefore does not stop every later turn. The fingerprints of reviewed comments are kept in the plugin's store, up to the newest 5,000, so a later session in the same repository does not review them again; when the store cannot be read, nothing is written to it.
- **Cost:** each turn end runs `git status`, hashes only the files whose size or modification time changed since they were last hashed (a file modified within 2 seconds of its hashing is hashed again, as git does), compares the changed files, and scans those with added lines. A collection gives up after 4 seconds of the engine clock and the next one covers its changes. A hook waiting behind other collections may spend its 10-second budget on the wait; a turn start that runs out collects the turn's changes from the last collection instead of starting afresh, so its first writes are kept. In the plugin test harness the wait did not use up the budget while the queued git calls ran. At most one collection runs and one waits, so a burst of subagent ends costs two.
- **Your index is untouched:** the hook reads the working tree with `git status --no-optional-locks` and `git hash-object`, never through an index. `hash-object` writes the changed files' blobs to the repository, which `git gc` removes.
- **How:** `ast-grep` finds the comments in Go, Rust, TypeScript, JavaScript, Python and Vue files, using the rules in `hooks/comment-policy/rules/`. In a Vue component it reads the template's HTML comments, the `<script>` blocks as JavaScript or, under `lang="ts"` or `lang="tsx"`, TypeScript, and plain CSS `<style>` blocks; a `<style>` in another language, such as SCSS, is not read. Adjacent whole-line comments are one block. Doc comments that the language's convention expects are exempt:
  - Go: the comment above the package clause, a declaration group holding an exported name, or an exported name, and a line comment after an exported name;
  - Rust: docs on `pub` items, the variants of a `pub` enum and the items of a `pub` trait;
  - JavaScript and TypeScript: a `/** */` block above an exported declaration, or above a public member of an exported class or interface, with decorators allowed between them.
  - Vue: a `/** */` block above a member of a component's props, emits or slots, whether declared with `defineProps`, `defineEmits` or `defineSlots`, a local interface or type named in one of them, or the `props` and `emits` of `defineComponent` or `export default`; and above a `defineModel` binding.

  Python, HTML and CSS comments, `export { a, b }` lists, `module.exports` and `export default` of an anonymous value have no exemption; the judge applies the policy to them. Comments a tool reads are never judged: build, lint, format, coverage, type-check and bundler directives, SPDX licence lines, and a Go example's `Output:` block. A TODO without a tracking reference and a linter suppression without a reason are reported without a model call; the finding shows the reason form the check accepts, such as `# noqa: E402  # reason`. The other comments go to Haiku with the policy and the code around each comment, in batches of 15, three at a time, up to 45 per review; the rest, and any batch the judge did not answer, wait for the next review. A waiting comment the user rewrites or deletes leaves the queue. Each finding must quote, from the source lines shown, the code the comment restates or the words that break the policy; a finding without such a quote is dropped. Spec rule ids are references the policy asks for, not tickets: the judge is told which ids in the comments name a heading under `specs/` (such as `## ORG-41`), and a finding that quotes one is dropped. An id no spec defines, such as `PROJ-42`, is judged as before. The judge's note is passed on as a quoted remark, since the judge read text that anyone with commit access could have written; this limits, but does not remove, the risk of a comment steering the agent through it.
- **Failure:** outside a git repository, without `ast-grep`, or when git or the scan fails, the review is skipped and the status line says why once; a failed or slow collection is retried by the next one, and the turns it covered stay open until then, so their changes are still credited to them and a new prompt does not discard them. A file that cannot be compared is skipped and counted. Generated Go files and turn ends with more than 200 changed files are not reviewed, and when 200 comments already wait, further ones are dropped with a notice. A pull, rebase or checkout during a turn counts the comments it brings in as the turn's.

Run `ast-grep test --skip-snapshot-tests` in `hooks/comment-policy/` after changing a rule; the rule tests state which code matches, so no output snapshots are kept. After changing the judge's instructions or the policy, run `bun hooks/comment-policy/eval/run.mjs 3`: it sends the labelled comments in `hooks/comment-policy/eval/cases.ts` to Haiku three times through `claude -p` and reports each verdict that differs from its label. It spends tokens, so the test suite does not run it.

## Decisions pane

`/decisions` opens a side pane that lists the taste and design decisions Claude makes that your prompt did not settle, each with the other options it considered and the reason. `hooks/decisions/` tells Claude to write each one in its reply as it decides, and copies those lines into the pane, newest first:

```
Decision: errors shown inline | Instead of: toast, modal | Why: they stay visible
```

- **When:** listing starts at the command, which also works while a turn runs, and lasts until `/clear`, which the handoff's **Continue fresh** also runs. Run it again to reopen a closed pane; the list is kept. A resume reopens the pane by itself, even if you had closed it, where the terminal is wide enough for a side pane; in a narrower one, run the command.
- **Copy:** the Copy button at the top of the pane, or `c` while the pane has the keyboard, copies the whole list as Markdown.
- **Artifact:** the Artifact button, or `a`, asks Claude to publish the list, as it is at the press, as a private page and give you the link. It uses a turn, and shows only while the `claude-artifacts` server is connected.
- **What is kept:** the newest 200 decisions, or fewer when they are very long. The list stays with the conversation through a resume or a compaction, and Claude is given the format again after a compaction.
- **Subagents:** those started after the command get the format too, and their decisions join the list.
- **Limits:** the list holds what Claude reports. A decision it did not notice, or forgot to write down, is missing. A line that leaves out the options or the reason is listed with "not given". Lines inside code blocks, quotes, headings and tables are ignored.

## Spectacular

`/jacoelho:spectacular` finds the behavioural decisions a brief, ticket or change request leaves open, asks you about the ones that need you, builds the rest on recorded assumptions, and gives you one list of those assumptions to review when the work is done. Every decision is kept under `specs/`: with `--anchored`, the default, for later changes to rewrite; with `--first`, for this task only, removed once every entry is settled and the work is committed. A decision nobody recorded becomes a rule the implementer invents, and it surfaces after the code exists.

1. **Sweep:** it checks every operation in scope against nine classes of gap, such as what counts as a duplicate, what an omitted input defaults to, and what happens to things that refer to a deleted item.
2. **Sort:** each gap becomes a question, when a wrong guess would be costly to undo or the options are real preferences, or an assumption, which it decides and builds. A whole product comes to about 20 questions.
3. **Ask:** a question carries a concrete case, the options, and the default it will build if you do not answer. A question that matters only under some answers of another waits until that one is answered, and an answer that rules it out removes it. Questions the existing code already answers are not asked; they come back in the review. You get the questions as numbered lists in up to three rounds, or a few at a time in the session. Reply in your own words, with an option letter, or with "your call".
4. **Build:** it has no implementation method. It asks only that a change to a recorded behaviour rewrites that entry in the same change.
5. **Review:** `spectacular.py review` prints everything decided on your behalf, one line each. Reply to the lines you want changed; the rest stand.

Each file under `specs/` holds one capability. The first label of a `## <ID> <title>` entry is its state: `Open` is a question waiting for you, `Assumed` was decided on your behalf and not yet reviewed, and `Rule` is settled by your answer or your review.

```markdown
## REC-4 Duplicate names

Assumed: The second recipe named "Pancakes" in a group is refused with 409.
Case: create "Pancakes" twice.
```

`python3 skills/spectacular/scripts/spectacular.py status` counts rules, assumptions and open questions, reports malformed entries, and warns about an assumption too long to read at a glance. `questions` and `review` print the two lists, `apply` applies your reply to either one, and `close` removes the entries a `--first` task added. Deleting `specs/` removes the method: nothing in the code or tests refers to an entry.

## Spectacular to tickets

`/jacoelho:spectacular-to-tickets` turns the settled entries under `specs/` into a plan you can follow one ticket at a time. It refuses while the specs in scope hold an open question.

1. **Gaps:** it checks each entry against the code with tests, as tested, missing, wrong or partial. Reading the code is not enough to call an entry tested, and an assumption the code contradicts becomes a question for you.
2. **Plan:** `.tickets/PLAN.md` holds the interface every ticket's tests use, the order, the flows that cross tickets, a linked list of the tickets, and the gap of each entry.
3. **Tickets:** one file per vertical slice, numbered in build order, each naming the entries it delivers and the directory for its tests.
4. **Acceptance:** one `jacoelho:testing` author designs the acceptance lines for every ticket, and you review the gaps, the tickets and the lines in one round.
5. **Build:** each ticket's tests are written and committed before its code, and `check` reports a later change to them that no commit with a `Dispute:` trailer covers. It trusts the trailer, so the owner reviews each dispute commit. The build runs under deny rules that keep file-edit tools off the ticket and its tests. The commit that finishes a ticket marks it done in `PLAN.md`.

`python3 skills/spectacular-to-tickets/scripts/tickets.py check` reports what the plan is missing, and `next` prints the ticket to build next. `check` also warns about a test marked to skip in a ticket's tests, in Go, Rust, TypeScript, JavaScript, Python, Java and Kotlin. It matches the common forms line by line, such as `t.Skip()`, `#[ignore]`, `it.skip`, `@pytest.mark.skip` and `@Disabled`, so it misses others, such as an imported `@mark.skip`, `@EnabledOnOs` or a runtime assumption; the test runner's list of skipped tests is the complete record.

Before the tests are committed, `python3 skills/spectacular-to-tickets/scripts/weak_tests.py <directory>` reports Go, Rust and TypeScript tests with an empty body or no assertion, and warns about tests in other languages. It needs [ast-grep](https://ast-grep.github.io). Its rules also run directly: `ast-grep scan --config skills/spectacular-to-tickets/scripts/weak-tests/sgconfig.yml <directory>`.

## Architecture

`/jacoelho:architecture` reviews a diff, branch or module for ownership, coupling and boundaries, and edits nothing. It maps what the reviewed boundaries must deliver to the modules that change with each requirement, and classifies the result as uncoupled, decoupled or coupled. Name facets or rules to focus it, in the skill's terms or your own ("single source of truth", "hidden state machines", "enforcement", "functional independence"): it searches for their signals first and opens findings only under them. Ask it to fix the findings, or pass `fix`, and it works through them in the same session, most severe first, inside a worktree on its own branch. Each fix starts with an acceptance check that must fail on the last commit and pass after the fix, and is committed alone; a type change that leaves no failing command is held to contract tests passing before and after. The budget is the ten most severe Critical and High findings, or with a focus the ten most severe it opens. Defects the fixes introduce are fixed or reverted whatever the budget. Findings that need an owner's decision are recorded with the question and skipped, and a finding whose second fix attempt fails is reverted and marked blocked. The run state lives in a ledger beside the worktree, so an interrupted run resumes from it. Before stopping it runs the repository's checks and reviews the boundaries its commits changed once, with every facet. Before stopping it asks `jacoelho:consultant` once to check the final diff.

```text
/jacoelho:architecture internal/billing
/jacoelho:architecture internal/billing fix
/jacoelho:architecture internal/billing hidden state machines fix
```

## Technical document

`/jacoelho:technical-document [path | topic | notes]` co-authors a design document, RFC, proposal or decision record with you. It settles what it can from local context, asks the rest in a few short rounds, and drafts the whole document with `jacoelho:technical-writing`. The Markdown file is the document: `scripts/render.mjs` renders it as a private artifact page you comment on in place, and each turn handles one batch of comments or edits to the file. A subagent that sees only the file checks it from a reader's side. See [`SKILL.md`](skills/technical-document/SKILL.md) for the workflow.

## Install

```bash
claude plugin marketplace add jacoelho/skills
claude plugin install jacoelho@jacoelho --scope user
```

Or declare it in `~/.claude/settings.json`, and Claude Code installs it at startup:

```json
{
  "extraKnownMarketplaces": {
    "jacoelho": { "source": { "source": "github", "repo": "jacoelho/skills" } }
  },
  "enabledPlugins": { "jacoelho@jacoelho": true }
}
```

Update with `claude plugin update jacoelho@jacoelho`, or turn on auto-update for the marketplace in `/plugin`. The plugin has no `version` field, so every commit is a new version.

## Develop

To try uncommitted edits, start a session with `claude --plugin-dir /path/to/skills`. It loads the checkout in place, and `/reload-plugins` picks up further edits. Run `claude plugin validate .`, `claude plugin test .`, `node --test tests/change-overview/*.check.mjs`, `node --test tests/technical-document/*.check.mjs`, `node --test tests/programming-go-performance/*.check.mjs`, `(for test in skills/*/scripts/test_*.py; do python3 "$test" || exit 1; done)`, `PW_DIR=<dir with playwright> node --test tests/app-screen-design/*.check.mjs` and `ast-grep test --skip-snapshot-tests` in `hooks/comment-policy/` before pushing. The geometry tests need a browser to lay pages out.

A machine can also install from the local checkout instead of GitHub:

```bash
claude plugin marketplace add /path/to/skills
claude plugin install jacoelho@jacoelho --scope user
```

That install is a copy in `~/.claude/plugins/cache`, versioned by the HEAD commit. After committing, refresh it with `claude plugin marketplace update jacoelho && claude plugin update jacoelho@jacoelho`.

## Authoring rules

- Agent `skills:` preloads must use the prefixed name (`jacoelho:testing`). A bare name loads a personal skill of the same name from `~/.claude/skills` instead.
- Refer to agents by their prefixed name (`jacoelho:consultant`) in skills, agents and `CLAUDE.md`.
- In skill bodies, reference bundled files with relative links, `${CLAUDE_SKILL_DIR}` or `${CLAUDE_PLUGIN_ROOT}`. These variables are not expanded in agent descriptions.
- Keep all referenced files inside the repository. The installed copy holds nothing else.

`CLAUDE.md`, rules, the status line and `settings.json` are not plugin components and are not stored here.
