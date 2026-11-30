import type { AgentStatus } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import type { AgentStore } from '../types'

import { EMPTY_STORE, MAIN_ID, addAgent, applyListing, dropMainTasks, endBackgroundTask, finishAgent, moveAgent, newAgent, releaseWorkflowHolds, rosterOf, startBackgroundTask, stateWordOf } from '../hooks/model'
import { countAgents } from '../hooks/layout'

const BAND = {
  plugin: 'harness-band',
  component: 'AbovePrompt',
  requestId: 'band',
  surface: 'terminal',
  props: {
    hasSurvey: false,
    isWorking: false,
    maxRows: 30,
    bodyColumns: 100,
    scroll: { offset: 0, bodyRows: 30 },
    view: {},
  },
} as const

const USAGE = {
  startedAt: 0,
  context: { window: 200000, tokens: 120000, percent: 60 },
  rateLimits: [{ kind: 'five_hour', percentUsed: 38, resetsAt: '1970-01-01T02:00:00Z' }],
}

const SPAWN = {
  tool_use_id: 'u1',
  prompt: 'go',
  description: 'scout the repo',
  subagentType: 'scout',
  provider: { plugin: 'engine', tier: 'core' },
  parentModel: 'm',
  background: true,
  fork: false,
  name: 'scout',
} as const

const TURN = { turnId: 't1', answer: '', durationMs: 1, isAborted: false } as const

const withAgent = (): AgentStore => addAgent(EMPTY_STORE, newAgent({ id: 'a', label: 'a', group: 'direct', groupLabel: 'direct agents', now: 0 }))

const liveOf = (store: AgentStore): number => countAgents(rosterOf(store).rows).live

test('an agent that reported with a background command running stays live until the command ends', () => {
  let store = startBackgroundTask(withAgent(), { owner: 'a', taskId: 'b1', now: 10 })
  store = finishAgent(store, { id: 'a', state: 'done', now: 20 })

  expect(liveOf(store)).toBe(1)
  expect(stateWordOf(store.rows[0]!, 30)).toBe('BG 1')

  store = endBackgroundTask(store, { taskId: 'b1', now: 40 })

  expect(liveOf(store)).toBe(0)
  expect(store.rows[0]?.state).toBe('done')
  expect(store.rows[0]?.endedAt).toBe(40)
})

test('an agent already done is revived by a later background command and counts the commands still running', () => {
  let store = finishAgent(withAgent(), { id: 'a', state: 'done', now: 5 })
  store = startBackgroundTask(store, { owner: 'a', taskId: 'b1', now: 10 })
  store = startBackgroundTask(store, { owner: 'a', taskId: 'b2', now: 11 })
  store = startBackgroundTask(store, { owner: 'a', taskId: 'b2', now: 12 })

  expect(stateWordOf(store.rows[0]!, 13)).toBe('BG 2')

  store = endBackgroundTask(store, { taskId: 'b1', now: 20 })

  expect(liveOf(store)).toBe(1)
  expect(stateWordOf(store.rows[0]!, 21)).toBe('BG 1')
})

test('a failed agent ends failed and drops its background commands', () => {
  let store = startBackgroundTask(withAgent(), { owner: 'a', taskId: 'b1', now: 10 })
  store = finishAgent(store, { id: 'a', state: 'failed', now: 20 })

  expect(store.rows[0]?.state).toBe('failed')
  expect(store.tasks?.['a']).toBeUndefined()
})

test('the main session shows its running background commands as a count and clears it when they end', () => {
  let store = startBackgroundTask(EMPTY_STORE, { owner: MAIN_ID, taskId: 'm1', now: 10 })
  store = startBackgroundTask(store, { owner: MAIN_ID, taskId: 'm2', now: 11 })

  expect(store.main).not.toBeNull()
  expect(stateWordOf(store.main!, 12)).toBe('BG 2')

  store = endBackgroundTask(store, { taskId: 'm1', now: 20 })
  expect(stateWordOf(store.main!, 21)).toBe('BG 1')

  store = endBackgroundTask(store, { taskId: 'm2', now: 22 })
  expect(stateWordOf(store.main!, 23)).toBe('IDLE')
})

test('a working agent with a background command keeps its own state word', () => {
  let store = startBackgroundTask(withAgent(), { owner: 'a', taskId: 'b1', now: 1 })
  store = moveAgent(store, { id: 'a', state: 'thinking', command: null, now: 2 })

  expect(stateWordOf(store.rows[0]!, 3)).not.toBe('BG 1')
})

test('through the hooks, a sub-agent that answered stays live while its background command runs, until the notice', async ($, on) => {
  const clock = mock.clock(on)
  const status: AgentStatus = 'running'
  on('session.start', (_, event) => ({ cwd: event.cwd }))
  on('session.usage', () => ({ value: USAGE }))
  on('config.list', () => ({ value: [] }))
  on('agent.list', () => ({ value: [{ id: 'sub1', type: 'scout', description: 'scout', status }] }))
  on('agent.spawn', () => ({ model: 'm', agentId: 'sub1' }))
  on('tool.call', () => ({ result: { backgroundTaskId: 'bg9', stdout: '', stderr: '', interrupted: false } }))
  on('turn.start', (_, event) => ({ turnId: event.turnId }))
  on('turn.complete', () => ({ text: '' }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn(SPAWN)
  await $.tool.call({ tool: 'Bash', command: 'sleep 99', run_in_background: true, agentId: 'sub1' })
  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 1 live' })).toBeDefined()

  await $.session.append({
    door: 'delivery',
    origin: { kind: 'task-notification' },
    uuid: 'notice-1',
    message: {
      type: 'user',
      content: [{ type: 'text', text: '<task-notification><task-id>bg9</task-id><status>completed</status></task-notification>' }],
    },
  })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})

test('through the hooks, a held sub-agent whose listing turns completed drops its background command with no session.append', async ($, on) => {
  const clock = mock.clock(on)
  let status: AgentStatus = 'running'
  on('session.start', (_, event) => ({ cwd: event.cwd }))
  on('session.usage', () => ({ value: USAGE }))
  on('config.list', () => ({ value: [] }))
  on('agent.list', () => ({ value: [{ id: 'sub1', type: 'scout', description: 'scout', status }] }))
  on('agent.spawn', () => ({ model: 'm', agentId: 'sub1' }))
  on('tool.call', () => ({ result: { backgroundTaskId: 'bg9', stdout: '', stderr: '', interrupted: false } }))
  on('turn.start', (_, event) => ({ turnId: event.turnId }))
  on('turn.complete', () => ({ text: '' }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn(SPAWN)
  await $.tool.call({ tool: 'Bash', command: 'sleep 99', run_in_background: true, agentId: 'sub1' })
  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(6000)
  expect(await ui.find({ type: 'Text', text: '● 1 live' })).toBeDefined()

  status = 'completed'
  await clock.advance(6000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})

test('the listing drops a held agent background commands once it is completed, and not while it runs', () => {
  const listing = (status: AgentStatus) => [{ id: 'a', type: 'scout', status }]
  let store = startBackgroundTask(withAgent(), { owner: 'a', taskId: 'b1', now: 10 })
  store = finishAgent(store, { id: 'a', state: 'done', now: 20 })
  store = applyListing(store, listing('running'), 30, new Set(['a']))

  expect(liveOf(store)).toBe(1)

  store = applyListing(store, listing('completed'), 40, new Set(['a']))

  expect(liveOf(store)).toBe(0)
  expect(store.tasks?.['a']).toBeUndefined()
})

const notice = (taskId: string, toolUseId: string): string => `<task-notification><task-id>${taskId}</task-id><tool-use-id>${toolUseId}</tool-use-id><status>completed</status></task-notification>`

const appendNotice = ($: { session: { append: (input: never) => Promise<unknown> } }, content: unknown): Promise<unknown> =>
  $.session.append({ door: 'delivery', origin: { kind: 'task-notification' }, uuid: 'n', message: { type: 'user', content } } as never)

const START_OUTCOME = { result: { backgroundTaskId: 'bg9', stdout: '', stderr: '', interrupted: false } }

type TestBodyArgs = Parameters<Extract<Parameters<typeof test>[1], (...args: never[]) => unknown>>

const startedByTool = (outcome: () => unknown) => ($: TestBodyArgs[0], on: TestBodyArgs[1]) => {
  const clock = mock.clock(on)
  on('session.start', (_, event) => ({ cwd: event.cwd }))
  on('session.usage', () => ({ value: USAGE }))
  on('config.list', () => ({ value: [] }))
  on('agent.list', () => ({ value: [{ id: 'sub1', type: 'scout', description: 'scout', status: 'running' as AgentStatus }] }))
  on('agent.spawn', () => ({ model: 'm', agentId: 'sub1' }))
  on('tool.call', () => outcome() as never)
  on('turn.start', (_, event) => ({ turnId: event.turnId }))
  on('turn.complete', () => ({ text: '' }))

  return clock
}

test('a workflow agent drops its background commands when it answers and ends done', () => {
  let store = addAgent(EMPTY_STORE, newAgent({ id: 'w', label: 'w', group: 'wf_1', groupLabel: 'workflow 1', now: 0 }))
  store = startBackgroundTask(store, { owner: 'w', taskId: 'b1', now: 10 })
  store = finishAgent(store, { id: 'w', state: 'done', now: 20 })

  expect(liveOf(store)).toBe(0)
  expect(store.rows[0]?.state).toBe('done')
  expect(store.rows[0]?.isHeld).toBeUndefined()
  expect(store.tasks?.['w']).toBeUndefined()

  store = startBackgroundTask(store, { owner: 'w', taskId: 'b2', now: 30 })

  expect(liveOf(store)).toBe(0)
  expect(store.tasks?.['w']).toBeUndefined()
})

test('a held workflow row from stored state is released to done, a held direct row is kept', () => {
  const held = (id: string, group: string) => {
    const row = addAgent(EMPTY_STORE, newAgent({ id, label: id, group, groupLabel: group, now: 0 }))

    return finishAgent(startBackgroundTask(row, { owner: id, taskId: 'b1', now: 5 }), { id, state: 'done', now: 6 })
  }
  const workflowStore = { ...held('w', 'wf_1'), tasks: { w: ['b1'] } }
  const stuck = moveAgent({ ...workflowStore, rows: workflowStore.rows.map(row => ({ ...row, isHeld: true })) }, { id: 'w', state: 'waiting', command: null, now: 7 })
  const released = releaseWorkflowHolds(stuck, 50)

  expect(released.rows[0]?.state).toBe('done')
  expect(released.rows[0]?.isHeld).toBeUndefined()
  expect(released.tasks?.['w']).toBeUndefined()
  expect(liveOf(releaseWorkflowHolds(held('a', 'direct'), 50))).toBe(1)
})

test('dropping the main count clears tasks and the shown count, and leaves a clean store alone', () => {
  const store = startBackgroundTask(EMPTY_STORE, { owner: MAIN_ID, taskId: 'm1', now: 10 })
  const dropped = dropMainTasks(store, 20)

  expect(stateWordOf(dropped.main!, 21)).toBe('IDLE')
  expect(dropped.tasks?.[MAIN_ID]).toBeUndefined()
  expect(dropMainTasks(dropped, 30)).toBe(dropped)
})

test('through the hooks, a sub-agent whose Bash result says it dies with the final answer is not held', async ($, on) => {
  const clock = startedByTool(() => ({ ...START_OUTCOME, text: 'Command running in background with ID: bg9. It is terminated when you give your final response and no notification can follow that' }))($, on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn(SPAWN)
  await $.tool.call({ tool: 'Bash', command: 'sleep 99', run_in_background: true, agentId: 'sub1' })
  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})

test('through the hooks, a workflow agent that answers is not held by its background command', async ($, on) => {
  const clock = startedByTool(() => START_OUTCOME)($, on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn({ ...SPAWN, workflow: { runId: 'wf_abcdef12', agentIndex: 1 } })
  await $.tool.call({ tool: 'Bash', command: 'sleep 99', run_in_background: true, agentId: 'sub1' })
  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})

test('through the hooks, a denied, failed or result-less background call starts nothing', async ($, on) => {
  let outcome: unknown = { deny: 'refused' }
  const clock = startedByTool(() => outcome)($, on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn(SPAWN)

  for (const next of [{ deny: 'refused' }, { isError: true, result: 'boom', text: 'boom' }, { result: undefined }]) {
    outcome = next
    await $.tool.call({ tool: 'Bash', command: 'sleep 99', run_in_background: true, agentId: 'sub1', tool_use_id: 'tu-bad' }).catch(() => undefined)
  }

  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})

test('through the hooks, a start with no task id in its result is matched and released by the notice tool use id', async ($, on) => {
  const clock = startedByTool(() => ({ result: { stdout: '', stderr: '', interrupted: false } }))($, on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn(SPAWN)
  await $.tool.call({ tool: 'Bash', command: 'sleep 99', run_in_background: true, agentId: 'sub1', tool_use_id: 'tu-7' })
  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 1 live' })).toBeDefined()

  await appendNotice($, [{ type: 'text', text: notice('other', 'tu-7') }])
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})

test('through the hooks, two notices in one text block release two tasks, and a plain string content is read', async ($, on) => {
  let serial = 0
  const clock = startedByTool(() => ({ result: { backgroundTaskId: `bg${(serial += 1)}`, stdout: '', stderr: '', interrupted: false } }))($, on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn(SPAWN)
  await $.tool.call({ tool: 'Bash', command: 'a', run_in_background: true, agentId: 'sub1' })
  await $.tool.call({ tool: 'Bash', command: 'b', run_in_background: true, agentId: 'sub1' })
  await $.tool.call({ tool: 'Bash', command: 'c', run_in_background: true, agentId: 'sub1' })
  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 1 live' })).toBeDefined()

  await appendNotice($, [{ type: 'text', text: `${notice('bg1', 'x')}\n${notice('bg2', 'y')}` }])
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 1 live' })).toBeDefined()

  await appendNotice($, notice('bg3', 'z'))
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})

test('through the hooks, an end notice that arrives before its start is remembered and the late start is not counted', async ($, on) => {
  const clock = startedByTool(() => START_OUTCOME)($, on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(BAND)

  await $.agent.spawn(SPAWN)
  await appendNotice($, [{ type: 'text', text: notice('bg9', 'tu-9') }])
  await $.tool.call({ tool: 'Bash', command: 'sleep 1', run_in_background: true, agentId: 'sub1', tool_use_id: 'tu-9' })
  await $.turn.complete({ ...TURN, agentId: 'sub1', reason: 'answer' })
  await clock.advance(2000)
  expect(await ui.find({ type: 'Text', text: '● 0 live' })).toBeDefined()
  await ui.unmount()
})
