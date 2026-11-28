import { expect, mock, test } from 'claude-code/testing'

import type { TurnStepChunk, TurnStepResult } from 'claude-code'
import type { TestBody } from 'claude-code/testing'

import { SETTLE_MS } from './settle'

import { remainderTokens } from '../hooks/cost'
import { EMPTY_STORE, QUIET_AFTER_MS, addAgent, closeOpen, endRequest, moveAgent, nextQuietChangeMs, newAgent, quietMs, startRequest, stateWordOf } from '../hooks/model'

const MINUTE = 60_000

const BAND = {
  plugin: 'harness-band',
  component: 'AbovePrompt',
  requestId: 'band',
  surface: 'desktop',
  props: { hasSurvey: false, isWorking: true, maxRows: 30, bodyColumns: 100, scroll: { offset: 0, bodyRows: 30 }, view: {} },
} as const

const SPAWN = {
  tool_use_id: 'u1',
  prompt: 'go',
  description: 'scout the repo',
  subagentType: 'harness:scout',
  provider: { plugin: 'engine', tier: 'core' },
  parentModel: 'm',
  background: false,
  fork: false,
} as const

const tokensOf = (input: number, output: number, model = 'claude-haiku-4-5') => ({ input_tokens: input, output_tokens: output, cache_read_input_tokens: 0, cache_creation_input_tokens: 0, model })

const STEP = { turnId: 't1', index: 0, model: 'm', messageCount: 1 } as const

const CHUNKS: readonly TurnStepChunk[] = [
  { kind: 'thinking', index: 0, text: 'hm' },
  { kind: 'text', index: 1, text: 'hi' },
]

const resultOf = (usage: ReturnType<typeof tokensOf> | null): TurnStepResult => ({ turnId: 't1', index: 0, answer: 'hi', toolUses: [], stopReason: 'end_turn', usage })

type Setup = { costUsd: number; gate: Promise<void> | null; isFailing?: boolean }

const setup = (on: Parameters<typeof mock.clock>[0], state: Setup, usage: ReturnType<typeof tokensOf> | null) => {
  on('session.start', (_, event) => ({ cwd: event.cwd }))
  on('session.end', (_, event) => ({ sessionId: event.sessionId }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { window: 200000, tokens: 1000, percent: 1 }, rateLimits: [], cost: { usd: state.costUsd } } }))
  on('config.list', () => ({ value: [] }))
  on('agent.list', () => ({ value: [] }))
  on('agent.spawn', () => ({ model: 'claude-haiku-4-5', agentId: 'a1' }))
  on('turn.start', (_, event) => ({ turnId: event.turnId }))
  on('turn.complete', () => ({ text: '' }))
  on('turn.step', async function* () {
    yield* CHUNKS

    if (state.isFailing === true) {
      throw new Error('model request failed')
    }

    if (state.gate !== null) {
      await state.gate
    }

    return resultOf(usage)
  })
}

type Found = { find: (query: { key: string }) => Promise<{ text: string } | undefined> }

const textOf = async (ui: Found, key: string): Promise<string | undefined> => (await ui.find({ key }))?.text

type Drained = { chunks: TurnStepChunk[]; result: TurnStepResult | undefined }

const drain = async (stream: AsyncGenerator<TurnStepChunk, TurnStepResult>): Promise<Drained> => {
  const chunks: TurnStepChunk[] = []

  for (;;) {
    const step = await stream.next()

    if (step.done === true) {
      return { chunks, result: step.value }
    }

    chunks.push(step.value)
  }
}

const agentRow = (store = EMPTY_STORE) => addAgent(store, newAgent({ id: 'a1', label: 'a1', group: 'direct', groupLabel: 'direct agents', now: 0 }))

test('a request in flight is thinking with its age, never quiet, and quiet still shows with no request', () => {
  const thinking = moveAgent(agentRow(), { id: 'a1', state: 'thinking', command: null, now: 0 })
  const requested = startRequest(thinking, { id: 'a1', now: 1000 })
  const inFlight = requested.rows[0]
  const idle = thinking.rows[0]

  expect(inFlight && stateWordOf(inFlight, 1000 + QUIET_AFTER_MS - 1)).toBe('THINKING')
  expect(inFlight && stateWordOf(inFlight, 1000 + 6 * MINUTE)).toBe('thinking 6m')
  expect(inFlight && quietMs(inFlight, 1000 + 6 * MINUTE)).toBeNull()
  expect(idle && stateWordOf(idle, 6 * MINUTE)).toBe('quiet 6m')
})

test('the redraw wait for a request in flight counts from the request start, not the last state change', () => {
  const thinking = moveAgent(agentRow(), { id: 'a1', state: 'thinking', command: null, now: 0 })
  const inFlight = startRequest(thinking, { id: 'a1', now: 50_000 }).rows[0]

  expect(inFlight && nextQuietChangeMs([inFlight], 50_000 + 30_000)).toBe(QUIET_AFTER_MS - 30_000)
})

test('ending a request, finishing the agent and closing the session each clear the request', () => {
  const thinking = moveAgent(agentRow(), { id: 'a1', state: 'thinking', command: null, now: 0 })
  const requested = startRequest(startRequest(thinking, { id: 'a1', now: 10 }), { id: 'main', now: 10 })

  expect(endRequest(requested, 'a1').rows[0]?.requestStartedAt).toBeUndefined()
  expect(endRequest(requested, 'main').main?.requestStartedAt).toBeUndefined()
  expect(closeOpen(requested, 99).rows[0]?.requestStartedAt).toBeUndefined()
  expect(closeOpen(requested, 99).main?.requestStartedAt).toBeUndefined()
  expect(requested.rows[0]?.requestStartedAt).toBe(10)
})

test('the remainder of a turn is taken per field and never negative', () => {
  const rest = remainderTokens({ input_tokens: 10, output_tokens: 5, cache_read_input_tokens: 0, cache_creation_input_tokens: 7 }, { input_tokens: 4, output_tokens: 9, cache_read_input_tokens: 3, cache_creation_input_tokens: 7 })

  expect(rest).toEqual({ input_tokens: 6, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 })
})

test('a step passes its chunks and result through unchanged', async ($, on) => {
  mock.clock(on)
  setup(on, { costUsd: 1, gate: null }, tokensOf(100, 10))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const drained = await drain($.turn.step(STEP))

  expect(drained.chunks).toEqual([...CHUNKS])
  expect(drained.result).toEqual(resultOf(tokensOf(100, 10)))
})

test('a step usage shows on the agent row mid-turn and turn.complete adds only the remainder', async ($, on) => {
  const clock = mock.clock(on)
  setup(on, { costUsd: 1, gate: null }, tokensOf(100, 10))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount(BAND)
  await $.agent.spawn(SPAWN)
  await $.turn.start({ text: '', turnId: 't1', agentId: 'a1' })
  await clock.advance(SETTLE_MS)

  expect(await textOf(ui, 'tokens-a1')).toBe('first request…')
  await drain($.turn.step({ ...STEP, agentId: 'a1' }))
  await clock.advance(SETTLE_MS)
  expect(await textOf(ui, 'tokens-a1')).toBe('100↓ 10↑')

  await $.turn.complete({ turnId: 't1', answer: '', durationMs: 1, isAborted: false, agentId: 'a1', reason: 'answer', usage: tokensOf(130, 25) })
  await clock.advance(SETTLE_MS)
  expect(await textOf(ui, 'tokens-a1')).toBe('130↓ 25↑')
  await ui.unmount()
})

test('a turn whose steps were not seen takes its whole usage at turn.complete, on main and on an agent', async ($, on) => {
  const clock = mock.clock(on)
  setup(on, { costUsd: 1, gate: null }, null)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount(BAND)
  await $.agent.spawn(SPAWN)
  await $.turn.complete({ turnId: 't9', answer: '', durationMs: 1, isAborted: false, agentId: 'a1', reason: 'answer', usage: tokensOf(130, 25) })
  await $.turn.complete({ turnId: 't8', answer: '', durationMs: 1, isAborted: false, reason: 'answer', usage: tokensOf(70, 5) })
  await clock.advance(SETTLE_MS)

  expect(await textOf(ui, 'tokens-a1')).toBe('130↓ 25↑')
  expect(await textOf(ui, 'tokens-main')).toBe('70↓ 5↑')
  await ui.unmount()
})

test('main tokens grow mid-turn from a step and are not counted twice at turn.complete', async ($, on) => {
  const clock = mock.clock(on)
  setup(on, { costUsd: 1, gate: null }, tokensOf(100, 10))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount(BAND)
  await $.turn.start({ text: '', turnId: 't1' })
  await drain($.turn.step(STEP))
  await clock.advance(SETTLE_MS)
  expect(await textOf(ui, 'tokens-main')).toBe('100↓ 10↑')

  await $.turn.complete({ turnId: 't1', answer: '', durationMs: 1, isAborted: false, reason: 'answer', usage: tokensOf(100, 10) })
  await clock.advance(SETTLE_MS)
  expect(await textOf(ui, 'tokens-main')).toBe('100↓ 10↑')
  await ui.unmount()
})

test('the session cost is refreshed after a step ends', async ($, on) => {
  const clock = mock.clock(on)
  const state: Setup = { costUsd: 1, gate: null }
  setup(on, state, tokensOf(100, 10))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount(BAND)
  await clock.advance(SETTLE_MS)
  expect(await textOf(ui, 'cost-main')).toBe('~$1.00')

  state.costUsd = 2.5
  await drain($.turn.step(STEP))
  await clock.advance(SETTLE_MS)
  expect(await textOf(ui, 'cost-main')).toBe('~$2.50')
  await ui.unmount()
})

const LONG_MS = 130_000
const LONG_TEST_MS = 60_000

const startedAgent = async ($: Parameters<TestBody>[0], clock: ReturnType<typeof mock.clock>) => {
  const ui = await $.ui.mount(BAND)
  await $.agent.spawn(SPAWN)
  await $.turn.start({ text: '', turnId: 't1', agentId: 'a1' })
  await clock.advance(SETTLE_MS)

  return ui
}

test('a mounted agent in a request older than 2 minutes shows its age and no quiet', { timeoutMs: LONG_TEST_MS }, async ($, on) => {
  const clock = mock.clock(on)
  setup(on, { costUsd: 1, gate: null }, null)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await startedAgent($, clock)
  const stream = $.turn.step({ ...STEP, agentId: 'a1' })
  await stream.next()
  await clock.advance(LONG_MS)

  expect(await textOf(ui, 'detail-a1')).toBe('2m')
  expect(await textOf(ui, 'state-a1')).not.toContain('quiet')
  await stream.return(resultOf(null))
  await ui.unmount()
})

test('an abandoned step, stream.return() after its first chunk, leaves no request in flight', { timeoutMs: LONG_TEST_MS }, async ($, on) => {
  const clock = mock.clock(on)
  setup(on, { costUsd: 1, gate: null }, null)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await startedAgent($, clock)
  const stream = $.turn.step({ ...STEP, agentId: 'a1' })
  await stream.next()
  await stream.return(resultOf(null))
  await clock.advance(LONG_MS)

  expect(await textOf(ui, 'detail-a1')).toBe('quiet 2m')
  await ui.unmount()
})

test('a failed step, the bottom of the chain throwing, leaves no request in flight', { timeoutMs: LONG_TEST_MS }, async ($, on) => {
  const clock = mock.clock(on)
  setup(on, { costUsd: 1, gate: null, isFailing: true }, null)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await startedAgent($, clock)
  await expect(drain($.turn.step({ ...STEP, agentId: 'a1' }))).rejects.toThrow()
  await clock.advance(LONG_MS)

  expect(await textOf(ui, 'detail-a1')).toBe('quiet 2m')
  await ui.unmount()
})

test('a request that starts before its agent row exists is counted from its start once the row appears', { timeoutMs: LONG_TEST_MS }, async ($, on) => {
  const clock = mock.clock(on)
  setup(on, { costUsd: 1, gate: null }, null)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount(BAND)
  const stream = $.turn.step({ ...STEP, agentId: 'a1' })
  await stream.next()
  await $.agent.spawn(SPAWN)
  await clock.advance(LONG_MS)

  expect(await textOf(ui, 'detail-a1')).toBe('2m')
  await stream.return(resultOf(null))
  await ui.unmount()
})
