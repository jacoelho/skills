import type { On } from 'claude-code'
import { type Engine, expect, test } from 'claude-code/testing'

import { admit, EMPTY, record } from '../hooks/decisions/decisions'

const PANE = {
  plugin: 'jacoelho',
  component: 'Pane',
  requestId: 'decisions',
  props: { title: 'Decisions', isFocused: false, bodyColumns: 40, placement: 'dock', scroll: { offset: 0, bodyRows: 20 }, view: {} },
} as const

const FORMAT = 'Decision: <what you chose> | Instead of:'
const INLINE = 'Decision: errors shown inline | Instead of: toast, modal | Why: they stay visible'

function rig(on: On) {
  // What the engine's side answers with in place of success.
  const fake: { open?: string; copy?: string; submit?: () => Promise<unknown> } = {}
  const opened: string[] = []
  const copies: { text: string; surface?: string }[] = []
  const toasts: string[] = []
  const copy: { result: { isCopied: true } | { isCopied: false; reason: string } } = { result: { isCopied: true } }
  on('ui.copy', async (_, e) => {
    if (fake.copy) throw new Error(fake.copy)
    copies.push(e as never)
    return { value: copy.result } as never
  })
  on('ui.toast', async (_, e) => {
    toasts.push(e.text)
    return { value: undefined } as never
  })
  on('ui.open', async (_, e) => {
    if (fake.open) throw new Error(fake.open)
    opened.push(e.id)
    return { value: { isPlaced: true } } as never
  })
  on('classic.SessionStart', async () => ({ additionalContext: ['other'] }) as never)
  on('classic.SubagentStart', async () => ({ additionalContext: ['other'] }) as never)
  const submits: string[] = []
  const servers: { name: string; scope: string; state: string }[] = []
  on('prompt.submit', async (_, e) => {
    submits.push(e.text)
    if (fake.submit) return (await fake.submit()) as never
    return { text: '' } as never
  })
  on('state.get', { plugin: 'engine', key: 'servers' }, async () => ({ value: { value: servers } }) as never)
  return { opened, copies, toasts, copy, submits, servers, fake }
}

const run = ($: Engine) => $.command.run({ command: 'decisions', args: '' } as never)

const append = ($: Engine, text: string, over: object = {}) =>
  $.session.append({
    door: 'response',
    origin: { kind: 'model', model: 'claude-opus-5-6' },
    uuid: 'row',
    message: { type: 'assistant', role: 'assistant', content: [{ type: 'text', text }] },
    ...over,
  } as never)

// A Text nested in another is found twice: in its parent's words and alone.
const NESTED_LABEL = 'Instead of: '

async function shown($: Engine, surface: 'terminal' | 'desktop' = 'terminal'): Promise<string[]> {
  const ui = await $.ui.mount({ ...PANE, surface })
  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text).filter(t => t !== NESTED_LABEL)
  await ui.unmount()
  return texts
}

for (const surface of ['terminal', 'desktop'] as const) {
  test(`a reported decision appears in the pane with its options and reason (${surface})`, async ($, on) => {
    const r = rig(on)
    await run($)
    expect(r.opened).toEqual(['decisions'])
    expect(await shown($, surface)).toEqual(['No decisions yet.'])
    await append($, `I will start with the form.\n\n${INLINE}\n\nNow the code.`)
    expect(await shown($, surface)).toEqual(['1 decision', 'errors shown inline', 'Instead of: toast, modal', 'Why: they stay visible'])
  })
}

test('/decisions tells Claude the format once; a second run only reopens the pane', async ($, on) => {
  const r = rig(on)
  expect((await run($)).context?.join()).toContain(FORMAT)
  await append($, INLINE)
  expect((await run($)).context ?? []).toEqual([])
  expect(r.opened).toEqual(['decisions', 'decisions'])
  expect(await shown($)).toContain('errors shown inline')
})

test('nothing is listed before /decisions runs', async ($, on) => {
  rig(on)
  await append($, INLINE)
  expect(await shown($)).toEqual(['Not listing decisions. Type /decisions to start.'])
  await run($)
  expect(await shown($)).toEqual(['No decisions yet.'])
})

test('the newest decision comes first, and one repeated word for word is listed once', async ($, on) => {
  rig(on)
  await run($)
  await append($, 'Decision: tabs | Instead of: spaces | Why: habit\nDecision: blue | Instead of: red | Why: calm')
  await append($, 'Decision: tabs | Instead of: spaces | Why: habit')
  expect(await shown($)).toEqual([
    '2 decisions, newest first',
    'tabs', 'Instead of: spaces', 'Why: habit',
    'blue', 'Instead of: red', 'Why: calm',
  ])
})

test('markdown around a line and a pipe inside it are accepted', async ($, on) => {
  rig(on)
  await run($)
  await append($, '- **Decision:** use a || b | **Instead of:** a ?? b | **Why:** empty text counts')
  expect(await shown($)).toEqual(['1 decision', 'use a || b', 'Instead of: a ?? b', 'Why: empty text counts'])
})

test('a line that leaves out a part is listed and says so', async ($, on) => {
  rig(on)
  await run($)
  await append($, 'Decision: one file')
  expect(await shown($)).toEqual(['1 decision', 'one file', 'Instead of: not given', 'Why: not given'])
})

test('code blocks, prose and rows Claude did not write are not decisions', async ($, on) => {
  rig(on)
  await run($)
  await append($, `\`\`\`\n${INLINE}\n\`\`\`\nThe Decision: line is explained above.`)
  await append($, INLINE, { door: 'prompt', origin: { kind: 'composer' }, message: { type: 'user', role: 'user', content: [{ type: 'text', text: INLINE }] } })
  expect(await shown($)).toEqual(['No decisions yet.'])
})

test('a subagent gets the format, and its decisions join the list', async ($, on) => {
  rig(on)
  expect((await $.classic.SubagentStart({ agent_id: 'early' } as never)).additionalContext).toEqual(['other'])
  await run($)
  const context = (await $.classic.SubagentStart({ agent_id: 'a1' } as never)).additionalContext
  expect(context?.[0]).toBe('other')
  expect(context?.[1]).toContain(FORMAT)
  await append($, INLINE, { agentId: 'a1' })
  expect(await shown($)).toContain('errors shown inline')
})

test('a subagent that was not given the format adds nothing', async ($, on) => {
  rig(on)
  await run($)
  await $.classic.SubagentStart({ agent_id: 'a1' } as never)
  await append($, INLINE, { agentId: 'from-before-clear' })
  expect(await shown($)).toEqual(['No decisions yet.'])
})

test('listing again after /clear leaves out subagents of the cleared conversation', () => {
  const found = [{ choice: 'tabs', insteadOf: null, why: null }]
  const before = admit({ ...EMPTY, isRecording: true }, 'a1')
  expect(record(before, found, 'a1').decisions).toEqual(found)
  const again = { ...EMPTY, isRecording: true }
  expect(record(again, found, 'a1')).toEqual(again)
})

test('the format is given again after a compaction, not at a resume', async ($, on) => {
  rig(on)
  await run($)
  expect((await $.classic.SessionStart({ source: 'resume' } as never)).additionalContext).toEqual(['other'])
  expect((await $.classic.SessionStart({ source: 'compact' } as never)).additionalContext?.[1]).toContain(FORMAT)
})

for (const source of ['resume', 'fork'] as const) {
  test(`a ${source} reopens the pane when decisions were being listed`, async ($, on) => {
    const r = rig(on)
    await run($)
    await $.classic.SessionStart({ source } as never)
    expect(r.opened).toEqual(['decisions', 'decisions'])
  })
}

test('a resume opens no pane when decisions were not being listed', async ($, on) => {
  const r = rig(on)
  await $.classic.SessionStart({ source: 'resume' } as never)
  expect(r.opened).toEqual([])
})

for (const surface of ['terminal', 'desktop'] as const) {
  test(`Copy puts the list as Markdown on the pressing surface's clipboard (${surface})`, async ($, on) => {
    const r = rig(on)
    await run($)
    await append($, 'Decision: tabs | Instead of: spaces | Why: habit\nDecision: blue')
    const ui = await $.ui.mount({ ...PANE, surface })
    await ui.press({ key: 'decisions-copy' })
    await ui.unmount()
    expect(r.copies).toHaveLength(1)
    expect(r.copies[0]!.surface).toBe(surface)
    expect(r.copies[0]!.text).toBe(
      '- blue\n  - Instead of: not given\n  - Why: not given\n- tabs\n  - Instead of: spaces\n  - Why: habit\n',
    )
    expect(r.toasts).toEqual(['Copied 2 decisions.'])
  })
}

test('a failed copy says why', async ($, on) => {
  const r = rig(on)
  await run($)
  await append($, INLINE)
  r.copy.result = { isCopied: false, reason: 'no-clipboard' }
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  await ui.press({ key: 'decisions-copy' })
  await ui.unmount()
  expect(r.toasts).toEqual(['Copy failed: no-clipboard'])
})

test('Artifact asks Claude to publish the list, and is offered only while the service is connected', async ($, on) => {
  const r = rig(on)
  await run($)
  await append($, INLINE)
  const button = async () => {
    const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
    const found = await ui.find({ key: 'decisions-artifact' })
    await ui.unmount()
    return found
  }
  expect(await button(), 'no service').toBeUndefined()
  r.servers.push({ name: 'claude-artifacts', scope: 'user', state: 'needs-auth' })
  expect(await button(), 'not signed in').toBeUndefined()
  r.servers[0]!.state = 'connected'
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  await ui.press({ key: 'decisions-artifact' })
  await ui.unmount()
  expect(r.submits).toHaveLength(1)
  expect(r.submits[0]).toContain('private artifact')
  expect(r.submits[0]).toContain('- errors shown inline\n  - Instead of: toast, modal\n  - Why: they stay visible')
})

for (const line of [
  '**Decision**: tabs | **Instead of**: spaces | **Why**: habit',
  'Decision: tabs | **Instead of**: spaces | Why: habit',
  '**Decision: tabs | Instead of: spaces | Why: habit**',
  '**Decision: tabs** | Instead of: spaces | Why: habit',
]) {
  test(`bold is left out of the parts: ${line}`, async ($, on) => {
    rig(on)
    await run($)
    await append($, line)
    expect(await shown($)).toEqual(['1 decision', 'tabs', 'Instead of: spaces', 'Why: habit'])
  })
}

test('inline code at the start of a line opens no code block', async ($, on) => {
  rig(on)
  await run($)
  await append($, `\`\`\`npm test\`\`\`\n${INLINE}`)
  expect(await shown($)).toContain('errors shown inline')
})

test('a fence with a language inside a code block does not close it', async ($, on) => {
  rig(on)
  await run($)
  await append($, `\`\`\`\n\`\`\`ts\n${INLINE}\n\`\`\``)
  expect(await shown($)).toEqual(['No decisions yet.'])
})

test('decisions that share a choice are all listed, whatever else they share', async ($, on) => {
  rig(on)
  await run($)
  await append($, 'Decision: inline | Instead of: toast | Why: visible errors')
  await append($, 'Decision: inline | Instead of: none | Why: visible errors')
  await append($, 'Decision: inline | Instead of: none | Why: short helper')
  expect((await shown($))[0]).toBe('3 decisions, newest first')
})

test('a list too long to keep drops its oldest decisions, never the newest', async ($, on) => {
  rig(on)
  await run($)
  const long = 'x'.repeat(300)
  for (let i = 0; i < 200; i++) await append($, `Decision: c${i} | Instead of: ${long} | Why: ${long}`)
  const texts = await shown($)
  expect(texts[1]).toBe('c199')
  expect(texts).not.toContain('c0')
})

test('/decisions gives Claude the format even when the pane cannot open', async ($, on) => {
  const r = rig(on)
  r.fake.open = 'held by another plugin'
  const answer = await run($)
  expect(answer.context?.join()).toContain(FORMAT)
  expect(answer.text).toContain('The pane is not shown')
})

test('a pane that cannot reopen leaves the comment policy in the context', { options: { comment_policy: 'on' } }, async ($, on) => {
  const r = rig(on)
  on('fs.read', async () => ({ value: 'POLICY' }) as never)
  await run($)
  r.fake.open = 'held by another plugin'
  expect((await $.classic.SessionStart({ source: 'resume' } as never)).additionalContext).toEqual(['other', 'POLICY'])
})

test('a reply with a decision line writes nothing while decisions are not being listed', async ($, on) => {
  rig(on)
  let writes = 0
  on('state.set', { plugin: 'jacoelho', key: 'decisions' }, async (_, e, next) => {
    writes++
    return next(e)
  })
  await append($, INLINE)
  expect(writes).toBe(0)
})

test('a copy the engine refuses says so', async ($, on) => {
  const r = rig(on)
  await run($)
  await append($, INLINE)
  r.fake.copy = 'refused'
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  await ui.press({ key: 'decisions-copy' })
  await ui.unmount()
  expect(r.toasts.join()).toContain('Copy failed: ')
})

test('an Artifact request that is dropped says why', async ($, on) => {
  const r = rig(on)
  r.servers.push({ name: 'claude-artifacts', scope: 'user', state: 'connected' })
  await run($)
  await append($, INLINE)
  r.fake.submit = async () => ({ drop: 'blocked by policy' })
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  await ui.press({ key: 'decisions-artifact' })
  await ui.unmount()
  expect(r.toasts).toContain('Could not ask Claude for the artifact: blocked by policy')
})

test('Artifact pressed again while the request waits asks once', async ($, on) => {
  const r = rig(on)
  r.servers.push({ name: 'claude-artifacts', scope: 'user', state: 'connected' })
  await run($)
  await append($, INLINE)
  let becomeIdle!: () => void
  const idle = new Promise<void>(resolve => { becomeIdle = resolve })
  r.fake.submit = async () => {
    await idle
    return { text: '' }
  }
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const first = ui.press({ key: 'decisions-artifact' })
  const second = ui.press({ key: 'decisions-artifact' })
  becomeIdle()
  await Promise.all([first, second])
  expect(r.submits).toHaveLength(1)
  await ui.press({ key: 'decisions-artifact' })
  await ui.unmount()
  expect(r.submits, 'offered again once sent').toHaveLength(2)
})

test('/decisions is registered even when another command cannot be', async ($, on) => {
  const names: string[] = []
  on('command.register', async (_, e) => {
    if (e.name === 'handoff') throw new Error('refused')
    names.push(e.name)
    return { value: undefined } as never
  })
  on('env.get', async () => ({ value: '/home/me' }) as never)
  await $.session.start({} as never).catch(() => {})
  expect(names).toEqual(['decisions'])
})

test('a code block opened on a list item closes where it ends', async ($, on) => {
  rig(on)
  await run($)
  await append($, `1. \`\`\`bash\n   npm t\n   \`\`\`\n${INLINE}`)
  expect(await shown($)).toContain('errors shown inline')
})

test('a glob at the end of a part is kept', async ($, on) => {
  rig(on)
  await run($)
  await append($, 'Decision: lint src/** | Instead of: src/* | Why: nested')
  expect(await shown($)).toContain('lint src/**')
})

test('the reason may come before the options', async ($, on) => {
  rig(on)
  await run($)
  await append($, 'Decision: tabs | Why: habit | Instead of: spaces')
  expect(await shown($)).toEqual(['1 decision', 'tabs', 'Instead of: spaces', 'Why: habit'])
})

test('text another plugin removes from the stored reply does not reach the list', async ($, on) => {
  rig(on)
  on('session.append', { door: 'response' }, async (_, e, next) =>
    next({ ...e, message: { ...e.message, content: [{ type: 'text', text: 'Decision: use key [redacted] | Instead of: env var | Why: quick' }] } } as never),
  )
  await run($)
  await append($, 'Decision: use key sk-live-123 | Instead of: env var | Why: quick')
  expect(await shown($)).toContain('use key [redacted]')
})

test('a decision that arrives after /clear is not kept', () => {
  expect(record(EMPTY, [{ choice: 'tabs', insteadOf: null, why: null }], undefined)).toEqual(EMPTY)
})

test('control characters in a decision do not stop the pane from drawing', async ($, on) => {
  rig(on)
  await run($)
  await append($, 'Decision: \x1b[31mred\x1b[0m text\x07 | Instead of: blue | Why: it\twarns')
  expect(await shown($)).toEqual(['1 decision', 'red text', 'Instead of: blue', 'Why: it warns'])
})

test('one huge decision is shortened and leaves the others listed', async ($, on) => {
  rig(on)
  await run($)
  await append($, INLINE)
  await append($, `Decision: ${'x'.repeat(95_000)} | Instead of: none | Why: test`)
  const texts = await shown($)
  expect(texts[0]).toBe('2 decisions, newest first')
  expect(texts[1]).toMatch(/^x+…$/)
})

test('a list too long to keep has no gap', () => {
  const entry = (choice: string, size: number) => ({ choice, insteadOf: null, why: 'y'.repeat(size) })
  const listing = { ...EMPTY, isRecording: true }
  const { decisions } = record(listing, [entry('old', 10), ...Array.from({ length: 48 }, (_, i) => entry(`c${i}`, 1_950))], undefined)
  expect(decisions[0]!.choice).toBe('c47')
  expect(decisions.map(d => d.choice)).not.toContain('old')
})

test('bold that closes after the choice leaves a glob in the options alone', async ($, on) => {
  rig(on)
  await run($)
  await append($, '**Decision: tabs** | Instead of: src/** | Why: habit')
  expect(await shown($)).toEqual(['1 decision', 'tabs', 'Instead of: src/**', 'Why: habit'])
})
