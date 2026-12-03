// Runs the judge over the labelled cases with the real model, through `claude -p`,
// in the batches the hook would send, checked against its timeout and token cap,
// and reports each case's verdict and each batch's time and tokens. It spends
// tokens, so it is run by hand after a change to the judge's instructions or the
// policy, never by the test suite:
//
//   bun hooks/comment-policy/eval/run.mjs [runs]
//
// A .mjs file, so the plugin's type check, which knows only the engine's
// globals, leaves this Bun script alone.
import { readFileSync } from 'node:fs'

import { JUDGE_EFFORT, JUDGE_MAX_TOKENS, JUDGE_MODEL, JUDGE_TIMEOUT_MS, MAX_JUDGED, batchesOf, blocks, citedSpecs, judgeItems, judgePrompt, judgeSystem, needsJudge, parseVerdicts } from '../review.ts'
import { CASES, SPEC_IDS } from './cases.ts'

const runs = Number(process.argv[2] ?? 1)
if (!Number.isInteger(runs) || runs < 1) throw new Error(`runs must be a positive whole number, not ${process.argv[2]}`)
const policy = readFileSync(new URL('../policy.md', import.meta.url), 'utf8')

// The line-comment marker of each language the cases use. The eval reads line
// comments only, as the hook's blocks() joins them; a case in another language
// would be read wrongly, so it is refused.
const LINE_MARKERS = { go: '//', rust: '//', typescript: '//', python: '#' }
// A case's comment is the block the hook would form around its line: every
// comment line of the source goes through the hook's own joining, and the
// block holding the case's line must span exactly its lines. A directive, or a
// comment a fixed rule settles, is refused, since the hook does not judge it;
// the doc comments the hook exempts are not detected, so no case should be one.
const comments = CASES.map(c => {
  const marker = LINE_MARKERS[c.language]
  if (!marker) throw new Error(`case ${c.name}: the eval reads no comments in ${c.language}`)
  const source = c.source.split('\n')
  const end = c.end ?? c.line
  if (c.line < 1 || end < c.line || end > source.length) throw new Error(`case ${c.name}: lines ${c.line} to ${end} are not in its source`)
  const lineComments = source.flatMap((l, i) => {
    const at = l.indexOf(marker)
    return at < 0 ? [] : [{ path: c.path, language: c.language, startLine: i, endLine: i, text: l.slice(at).trimEnd(), isWholeLine: l.slice(0, at).trim() === '' }]
  })
  const block = blocks(lineComments).find(b => b.startLine <= c.line - 1 && c.line - 1 <= b.endLine)
  if (!block) throw new Error(`case ${c.name}: line ${c.line} holds no comment`)
  if (block.startLine !== c.line - 1 || block.endLine !== end - 1) throw new Error(`case ${c.name}: the hook would judge lines ${block.startLine + 1} to ${block.endLine + 1} as one comment, not ${c.line} to ${end}`)
  if (!needsJudge(block)) throw new Error(`case ${c.name}: the hook settles this comment without the judge`)
  return block
})
const sources = new Map()
for (const c of CASES) {
  if (sources.has(c.path)) throw new Error(`case ${c.name}: another case already uses the path ${c.path}`)
  sources.set(c.path, c.source.split('\n'))
}

// Each group is what one review of the hook judges at once.
const groups = []
for (let g = 0; g < comments.length; g += MAX_JUDGED) {
  let first = g
  groups.push(batchesOf(comments.slice(g, g + MAX_JUDGED)).map(batch => {
    const b = { first, items: judgeItems(batch, p => sources.get(p)), cited: citedSpecs(batch, SPEC_IDS) }
    first += batch.length
    return b
  }))
}
const batches = groups.flat()

// How long a `claude -p` run, start-up included, may take before it is
// stopped; the hook's own timeout is checked against the API time it reports.
const KILL_MS = 2 * JUDGE_TIMEOUT_MS
// Output tokens past this share of the cap leave too little headroom, so the
// batch is reported.
const TOKEN_WARNING = 0.75 * JUDGE_MAX_TOKENS

async function judge(batch) {
  const child = Bun.spawn(
    ['claude', '-p', '--model', JUDGE_MODEL, '--effort', JUDGE_EFFORT, '--output-format', 'json', '--tools', '', '--no-session-persistence', '--setting-sources', '', '--system-prompt', judgeSystem(policy)],
    { stdin: new TextEncoder().encode(judgePrompt(batch.items, batch.cited)), stdout: 'pipe', stderr: 'pipe' },
  )
  let killed = false
  const timer = setTimeout(() => {
    killed = true
    child.kill()
  }, KILL_MS)
  const [stdout, stderr, exitCode] = await Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text(), child.exited])
  clearTimeout(timer)
  if (killed) throw new Error(`claude -p did not finish within ${KILL_MS} ms`)
  let reply
  try {
    reply = JSON.parse(stdout)
  } catch {
    throw new Error(`claude -p wrote no JSON (exit ${exitCode}): ${(stdout || stderr).slice(0, 500)}`)
  }
  if (exitCode !== 0) throw new Error(`claude -p failed (exit ${exitCode}, API status ${reply.api_error_status ?? 'none'}): ${String(reply.result).slice(0, 500)}`)
  const { result, duration_api_ms: ms } = reply
  const tokens = reply.usage?.output_tokens
  if (typeof result !== 'string' || typeof ms !== 'number' || typeof tokens !== 'number') throw new Error(`claude -p output lacks result, duration_api_ms or usage.output_tokens: ${stdout.slice(0, 500)}`)
  if (ms > JUDGE_TIMEOUT_MS) throw new Error(`took ${ms} ms, longer than the hook's ${JUDGE_TIMEOUT_MS} ms`)
  if (tokens > JUDGE_MAX_TOKENS) throw new Error(`wrote ${tokens} tokens, more than the hook's ${JUDGE_MAX_TOKENS}`)
  let verdicts
  try {
    verdicts = parseVerdicts(result, batch.items, SPEC_IDS)
  } catch (e) {
    throw new Error(`${e.message}; the reply began: ${result.slice(0, 500)}`)
  }
  return { ms, tokens, findings: verdicts.map(f => ({ ...f, id: batch.first + f.id })) }
}

// A finding whose reason starts by finding the comment compliant: the judge
// contradicting itself. A heuristic with false positives and misses, so it is
// reported for reading, and the exit status leaves it out.
const CONCEDES = /^\s*(the comment |this comment |it |this )?(already )?(complies|is compliant|is acceptable|is fine|should stay|stays as is|needs no change|should not be flagged|is not a finding)(?![-\w])/i
const concedes = reason => CONCEDES.test(reason)

let misses = 0
let contradictions = 0
let failures = 0
let judgedCases = 0
for (let run = 1; run <= runs; run++) {
  const settled = []
  for (const group of groups) settled.push(...(await Promise.allSettled(group.map(judge))))
  const judged = settled.flatMap((s, b) => (s.status === 'fulfilled' ? [{ ...s.value, first: batches[b].first }] : []))
  const failed = new Set()
  settled.forEach((s, b) => {
    if (s.status === 'fulfilled') return
    failures++
    console.log(`run ${run}: batch from case ${batches[b].first + 1} failed: ${s.reason?.message ?? s.reason}`)
    batches[b].items.forEach((_, k) => failed.add(batches[b].first + k + 1))
  })
  const flagged = new Map(judged.flatMap(j => j.findings).map(f => [f.id, f]))
  const conceded = [...flagged.values()].filter(f => concedes(f.reason)).length
  contradictions += conceded
  console.log(`run ${run}: batches from cases ${judged.map(j => `${j.first + 1} took ${j.ms} ms and ${j.tokens} tokens${j.tokens > TOKEN_WARNING ? ` (over ${TOKEN_WARNING}, near the cap)` : ''}`).join(', ')}; ${conceded} findings whose reason finds the comment compliant`)
  CASES.forEach((c, i) => {
    if (failed.has(i + 1)) {
      console.log(`  FAIL ${c.expected.padEnd(4)} -    ${c.name}`)
      return
    }
    judgedCases++
    const f = flagged.get(i + 1)
    const got = f ? 'flag' : 'keep'
    if (got !== c.expected) misses++
    console.log(`  ${got === c.expected ? 'ok  ' : 'MISS'} ${c.expected.padEnd(4)} ${got.padEnd(4)} ${c.name}${f ? `: ${f.verdict}: ${f.reason}` : ''}`)
  })
}
console.log(`${misses} misses, ${contradictions} self-contradicting findings and ${failures} failed batches in ${judgedCases} verdicts`)
process.exit(misses === 0 && failures === 0 ? 0 : 1)
