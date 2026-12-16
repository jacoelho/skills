---
name: technical-writing
description: Write, improve, reorganise, review or lint READMEs, guides, tutorials, runbooks, articles, blog posts, design documents, RFCs, decision records, PR descriptions and commit messages, from notes, a diff or existing text. Use when asked to draft, edit or restructure one of these documents, or to check it with Vale. Not for requirements or acceptance criteria, API reference, or settling what software should do (use jacoelho:spectacular). To co-author a design document with the user through rounds of in-document feedback, use jacoelho:technical-document.
argument-hint: "[document path | notes | diff]"
---

# Technical writing

Produce text a reader can follow and act on, saying what the source material says and nothing more. The user's explicit instructions and repository conventions, including PR templates and Vale configuration, take precedence over this workflow.

## Select the route

- **Draft:** from notes, a diff or sources. Follow all steps.
- **Improve:** existing text, when asked to improve, edit, tidy or polish it. Follow steps 1, 2, 4, 5, 6 and 7. Edit only what would mislead the reader or make their task fail. Keep the structure, headings, lists, voice and first-person asides. Profile rules and the reader pass find problems. Report the rest as findings, including density problems: long sentences and paragraphs, and clauses the Remove rule covers.
- **Reorganise:** existing text, when asked to restructure it or improve its organisation. Follow all steps, using the existing text as the source material. Report each claim left out as not needed as a finding.
- **Review:** when asked to review or check a document. Follow steps 1, 2, 4 and 5, and return findings only. Do not rewrite unless asked.
- **Lint:** when asked to run Vale or lint a document. Follow [Vale review](references/vale-review.md) only.

Good text is a valid result: when a document already does its job, leave it alone and say so. Do not change wording to show that a review happened.

## Contract

These rules apply on every route and outrank every other rule in this skill.

1. **Keep the kind of each claim.** Observation, report, inference, assumption, proposal, decision, requirement, forecast, risk, unknown and action stay what they are. A proposal does not become a decision, a report does not become an observation, and a forecast does not become a guarantee.
2. **Keep what limits a claim.** Conditions, exceptions, scope, negation, actors, timing, quantities and uncertainty stay attached to the claim they limit. A length limit does not excuse dropping one: cut something else, or report that the content does not fit.
3. **Keep frequency separate from certainty.** "Often fails" is stronger than "can fail" and weaker than "always fails". Keep supplied frequency, including qualitative frequency. Add a frequency or prevalence word only when the source supports it.
4. **Add no substance.** No new facts, causes, mechanisms, numbers, commands, test results or first-person experience. A connective such as "therefore" or "because" needs support in the source. Two facts placed side by side are not a cause.
5. **Surface what is missing.** When sources conflict or a required fact is absent, leave the gap visible and report it. Never choose a side silently or fill the gap with something plausible.
6. **Change the writing, not the subject.** Editorial directions shape the text and never appear in it. Do not narrate them, rebut them or turn them into claims. The document contains no notes to the writer, revision summaries or session references.

Text about a reader-facing subject is not leakage: a scope statement that helps the reader stays, and an article about editing can discuss editorial notes.

## Steps

1. **Select one profile** and read it, plus [organisation rules](references/organisation.md):
   - [README](references/readme.md)
   - [Guide](references/guide.md)
   - [Article](references/article.md)
   - [Design document](references/design-doc.md)
   - [PR description](references/pr-description.md)
   - [Commit message](references/commit-message.md)

   If the document is none of these, use the organisation rules alone and say so.
2. **Inventory the source.** Identify the reader, their task, the claims and their kinds, which claims the reader needs for that task (always breaking changes, actions the reader must take, risks, known limitations and open questions), and what is missing or in conflict. Keep this inventory out of the document.
3. **Draft or reorganise.** Use the profile's required questions to find gaps, not as a template to fill. Omit a section when the source has nothing true to put in it. Write each paragraph in layers, with sentences within the length limit in the organisation rules: what the reader sees first, then one new idea per sentence.
4. **Reader pass.** Read the text as someone who has only the text. State what it actually establishes. Look for unstated premises, unclear references, terms used before they are explained and transitions that assert something unproven. This pass is same-context self-review: prior knowledge remains, so do not describe it as blind or independent. Then read only the shape: the headings and where the paragraph breaks fall should follow the argument in order. Record a mismatch as a finding. Step 6 repairs it as a connections problem. Last, mark each sentence that adds more than one new idea or term, and each paragraph over the paragraph limit in the organisation rules. Step 6 splits them as density problems. Also mark each clause the Remove rule in the organisation rules covers. Step 6 cuts it as a density problem. On Improve, step 6 leaves density problems alone and the output reports them as findings.
5. **Fidelity pass.** Check that each claim the reader needs from the source is present. Then check each claim the text keeps, with its conditions and examples, against the source for anything the source does not support. A keyword match is not coverage. The relationship and its qualification must survive. So must the way it points: "only if" is not "if", and "A depends on B" is not "B depends on A". Also check the document against itself. A title, summary or lead claims no more than the body. A repeated fact agrees in value and unit, and each computed figure matches its inputs. An example matches the sentence that introduces it. A mismatch the source resolves is a meaning problem for step 6. One it cannot resolve falls under contract rule 5, surface what is missing. On Review, report either as a finding.
6. **Repair in order:** meaning, connections, density, surface. Correct the claim itself rather than appending a contradicting caveat. Change the smallest coherent passage. Then apply the repair check in the organisation rules. Stop after two repair rounds and report what remains. [Examples](references/examples.md) show repairs on PR and commit text.
7. **Lint** with [Vale review](references/vale-review.md) when a command tool is available, after substantive repairs. If Vale cannot run, continue without it and report that separately.

## Output

Return the document alone, in the requested format. Put findings, unverified claims and "Vale not run" after it, under a separate label, and never inside it. The one exception is a conflict the text cannot settle: keep a single reader-facing marker at the affected claim, plus a finding. Omit that section when there is nothing to report. Do not add a process summary, a rating or an offer of further work.

For a review, return findings ordered by effect on the reader. Quote the passage, state the problem and name the repair. If there are none, say so.
