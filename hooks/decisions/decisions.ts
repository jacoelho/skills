import type { Decision, DecisionLog } from '../../types'

const MAX_DECISIONS = 200
const MAX_SUBAGENTS = 200
// The engine refuses a value kept with the conversation past 100,000 characters.
const MAX_CHARACTERS = 90_000
const MAX_PART_CHARACTERS = 2_000
export const NOT_GIVEN = 'not given'

export const EMPTY: DecisionLog = { isRecording: false, decisions: [], subagents: [] }

export const INSTRUCTION = `The user has a pane open that lists the taste and design decisions made along the way. For the rest of this conversation, each time you settle a taste or design question that your instructions left open, write one line in your reply when you decide, before you act on it:

Decision: <what you chose> | Instead of: <the other options you considered> | Why: <the reason>

- Count choices such as naming, layout, wording, defaults, structure, libraries and scope. Leave out what the instructions, the project's conventions or its existing code already settle.
- Name only options you did consider, and write "none" when there were none.
- Keep each decision on a line of its own, as plain text outside code blocks.
- When you change a decision, write a new line that names the earlier choice under "Instead of".
- The pane collects these lines from your replies, so do not repeat the list at the end.
- When a reply must have an exact format, such as JSON only, keep to that format and leave these lines out.
- A behavioural decision that belongs in an entry under specs/ goes there, not here.`

const LIST_MARK = /^\s*(?:(?:[-*+]|\d+[.)])\s+)?/
const DECISION = /^\**Decision\**:\**\s*(?=\S)/i
const PART = /\s*\|\s*\**(Instead of|Why)\**:\**\s*/i
const BOLD_PAST_LABEL = /\*\*(?:Decision|Instead of|Why):(?!\*)/i
// The engine draws no pane whose text holds a control character.
const COLOUR_SEQUENCE = /\x1b\[[0-9;]*m/g
const CONTROL_CHARACTER = /\p{Cc}/gu
// A line of backticks with another backtick after them is inline code.
const FENCE = /^(`{3,}(?=[^`]*$)|~{3,})/

export function parseDecisions(text: string): Decision[] {
  const found: Decision[] = []
  let fence: string | null = null
  for (const raw of text.split('\n')) {
    if (fence !== null) {
      const end = raw.trim()
      if (end.startsWith(fence) && end === FENCE.exec(end)?.[1]) fence = null
      continue
    }
    const line = raw.replace(COLOUR_SEQUENCE, '').replace(CONTROL_CHARACTER, ' ').replace(LIST_MARK, '').trimEnd()
    fence = FENCE.exec(line)?.[1] ?? null
    if (fence !== null || !DECISION.test(line)) continue
    const decision = parseLine(line)
    if (decision) found.push(decision)
  }
  return found
}

function parseLine(line: string): Decision | null {
  // Splitting on a captured label gives: choice, label, text, label, text.
  const split = line.replace(DECISION, '').split(PART)
  if (BOLD_PAST_LABEL.test(line)) dropClosingBold(split)
  const [choice, ...rest] = split.map(shortened)
  if (!choice) return null
  const parts = new Map<string, string>()
  for (let i = 0; i < rest.length; i += 2) parts.set(rest[i]!.toLowerCase(), rest[i + 1]!)
  return { choice, insteadOf: parts.get('instead of') || null, why: parts.get('why') || null }
}

// Bold that opened before a label and runs past it closes at the end of one part.
function dropClosingBold(split: string[]) {
  const i = split.findIndex(part => part.endsWith('**') && part.split('**').length % 2 === 0)
  if (i !== -1) split[i] = split[i]!.slice(0, -2).trimEnd()
}

function shortened(part: string): string {
  return part.length > MAX_PART_CHARACTERS ? `${part.slice(0, MAX_PART_CHARACTERS)}…` : part
}

export function asMarkdown(decisions: readonly Decision[]): string {
  return decisions.map(d => `- ${d.choice}\n  - Instead of: ${d.insteadOf ?? NOT_GIVEN}\n  - Why: ${d.why ?? NOT_GIVEN}\n`).join('')
}

// Only a word-for-word repeat replaces its earlier entry: two questions can share a
// choice, its options or its reason, and dropping one of them would go unnoticed.
// A subagent started before /clear may still reply after it, so its decisions count
// only while the log knows it.
export function record(log: DecisionLog, found: readonly Decision[], subagent: string | undefined): DecisionLog {
  if (!log.isRecording || (subagent !== undefined && !log.subagents.includes(subagent))) return log
  let decisions = log.decisions
  for (const d of found) decisions = [d, ...decisions.filter(old => !isSame(old, d))]
  return { ...log, decisions: newestThatFit(decisions) }
}

export function admit(log: DecisionLog, subagent: string): DecisionLog {
  if (!log.isRecording || log.subagents.includes(subagent)) return log
  return { ...log, subagents: [subagent, ...log.subagents].slice(0, MAX_SUBAGENTS) }
}

function isSame(a: Decision, b: Decision): boolean {
  return a.choice === b.choice && a.insteadOf === b.insteadOf && a.why === b.why
}

function newestThatFit(decisions: readonly Decision[]): Decision[] {
  const kept: Decision[] = []
  let room = MAX_CHARACTERS
  for (const d of decisions.slice(0, MAX_DECISIONS)) {
    room -= JSON.stringify(d).length + 1
    if (room < 0) break
    kept.push(d)
  }
  return kept
}
