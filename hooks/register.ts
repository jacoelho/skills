import type { EngineInterface, Register } from 'claude-code'

import { policyContext, register as commentPolicy } from './comment-policy/register'
import { decisionsSessionContext, decisionsSubagentContext, register as decisions, startDecisions } from './decisions/register'
import { register as handoff, startHandoff } from './handoff/register'

// The capabilities sharing a hook fail apart: one that rejects is logged and the
// others still count.
async function settled<T>($: EngineInterface, event: string, work: Promise<T>[]): Promise<T[]> {
  const results = await Promise.allSettled(work)
  return results.flatMap(r => {
    if (r.status === 'fulfilled') return [r.value]
    $.ui.log(`${event}: ${r.reason}`)
    return []
  })
}

// The engine loads one hooks module per plugin, and in it one hook per event
// without a matcher. Each capability registers its own hooks; the events that
// several of them need are hooked here.
export const register: Register = (on, options) => {
  handoff(on, options)
  commentPolicy(on, options)
  decisions(on, options)

  on('session.start', async ($, e, next) => {
    await settled($, 'session.start', [startHandoff($), startDecisions($)])
    return next(e)
  })

  on('classic.SessionStart', async ($, e, next) => {
    const r = await next(e)
    const added = await settled($, 'classic.SessionStart', [policyContext($, options.comment_policy), decisionsSessionContext($, e.source)])
    return { ...r, additionalContext: [...(r.additionalContext ?? []), ...added.flat()] }
  })

  on('classic.SubagentStart', async ($, e, next) => {
    const r = await next(e)
    const added = await settled($, 'classic.SubagentStart', [policyContext($, options.comment_policy), decisionsSubagentContext($, e.agent_id)])
    return { ...r, additionalContext: [...(r.additionalContext ?? []), ...added.flat()] }
  })
}
