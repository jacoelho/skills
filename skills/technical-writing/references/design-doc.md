# Design document profile

A design document asks its readers to agree to, or decide on, one way of doing something. This covers design documents, RFCs, proposals and decision records.

## Questions it must answer

Use these to find gaps. The order is advisory.

1. What does the document ask of its readers: a decision, an approval or objections, and by when?
2. What problem does it solve, and what happens if nothing changes?
3. What binds the solution: requirements, existing systems, deadlines, budget?
4. What is proposed, concretely enough that a reader could build it or object to it?
5. Which alternatives were considered, and which constraint or trade-off rejected each one?
6. What does the proposal cost or put at risk, and how will the team know it works?
7. What is still open, and who settles it?

## Rules

- Open with the ask and the proposal in two sentences or fewer, before any background.
- State the status the source gives: draft, proposed, accepted or superseded. A decision record calls something decided only when the source says it was decided. "We will use Kafka" in a document still under review reads as settled: write "We propose".
- Give each rejected alternative the constraint or trade-off that rejected it. An alternative without a reason invites a reader to propose it again.
- Describe each alternative as strongly as the source does. One described with less care than the proposal reads as a decision made in advance.
- Keep costs and risks next to the part of the proposal that causes them, with the mitigation the source gives. When the source gives none, say so. Migration, operations, on-call load and work for other teams come from the source. When it omits them, report the gap.
- Put open questions in their own section, each with its owner when the source names one.
- Include background only when the reader needs it to judge the proposal. Link to history instead of retelling it.
- When the repository keeps behavioural requirements under `specs/`, link to the rule instead of restating it.

## Traps

- **Agreement assumed.** A stakeholder's concern in the source stays visible, even when the proposal answers it.
