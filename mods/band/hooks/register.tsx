import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, Timer, TurnCompleteReason, TurnUsage } from 'claude-code'

import type { AgentState, AgentStore, Gauges, Range, Roster } from '../types'

import { type TurnTokens, ZERO_TOKENS, addTokens, isEmptyTokens, remainderTokens } from './cost'
import { type OpenCall, activityOf, withCall, withoutCall } from './calls'
import { bandRefreshMs } from './desktop'
import { EMPTY_GAUGES, countCompactionsInTranscript, isSameGauges, projectSlugOf, withCache, withCompaction, withCompactionCount, withTurn, withUsage } from './gauges'
import { DIRECT_GROUP, DIRECT_LABEL, EMPTY_ROSTER, EMPTY_STORE, type MainActivity, addAgent, type PendingUsage, applyPendingUsage, agentTypeName, closeOpen, upgradeStore, endRequest, lastEventAt, startRequest, applyListing, MAIN_ID, endBackgroundTask, dropMainTasks, finishAgent, hasBackgroundTask, releaseWorkflowHolds, startBackgroundTask, isSameRoster, moveAgent, OWNER_QUESTION_TOOLS, moveMain, nextQuietChangeMs, newAgent, noteAgentKind, recordTurnUsage, rosterOf, sessionTotal } from './model'
import { nextLeaveMs } from './layout'
import { terminalSchemeOf, themeOf } from './format'
import { TICK_MS, frameAt } from './paint'
import { columnsToWidth } from './svg-band'
import { type Actions, type Painter, type Rows, buildBand } from './view'
import { buildDesktopBand } from './view-desktop'

const RECONCILE_MS = 1000

type TurnEnd = { state: 'done' | 'failed' | 'stopped'; reason?: string }

const TURN_END: Record<TurnCompleteReason, TurnEnd> = { answer: { state: 'done' }, aborted: { state: 'stopped', reason: 'aborted' }, refusal: { state: 'failed', reason: 'refused' }, error: { state: 'failed', reason: 'error' } }

const isFolded = atom({ plugin: 'harness-band', key: 'isFolded' } as const, false, { shape: 'isFolded-2' })
const range = atom({ plugin: 'harness-band', key: 'range' } as const, '1m')
const foldedGroups = atom({ plugin: 'harness-band', key: 'foldedGroups' } as const, [], { shape: 'foldedGroups-2' })
const agents = atom({ plugin: 'harness-band', key: 'agents' } as const, EMPTY_STORE, { shape: 'agents-3' })
const roster = atom({ plugin: 'harness-band', key: 'roster' } as const, EMPTY_ROSTER, { shape: 'roster-1' })
const gauges = atom({ plugin: 'harness-band', key: 'gauges' } as const, EMPTY_GAUGES, { shape: 'gauges-4' })
const turnStartedAt = atom({ plugin: 'harness-band', key: 'turnStartedAt' } as const, null)
const promptAt = atom({ plugin: 'harness-band', key: 'promptAt' } as const, null)
const scheme = atom({ plugin: 'harness-band', key: 'scheme' } as const, 'light')

const isOwnerPrompt = (text: string): boolean => !text.includes('<task-notification>') && !text.includes('<agent-message ')

const describeCall = (call: { tool: string } & Record<string, unknown>): string => {
  const command = call['command']

  if (typeof command === 'string') {
    return command.split('\n')[0] ?? command
  }

  for (const field of ['file_path', 'path', 'pattern', 'url', 'description']) {
    const value = call[field]

    if (typeof value === 'string') {
      return `${call.tool} ${value}`
    }
  }

  return call.tool
}

const reportFailure = ($: EngineInterface, where: string, cause: unknown): void => {
  $.ui.log(`harness-band ${where}: ${cause instanceof Error ? cause.message : String(cause)}`, { to: 'debug' })
}

type Runtime = {
  painters: Map<string, Painter>
  requestId: string | null
  isTicking: boolean
  isReconciling: boolean
  timers: Timer[]
  store: AgentStore | null
  roster: Roster | null
  queue: Promise<void>
  refreshAt: number | null
  isDrawnByTree: boolean
  isClearing: boolean
  listedIds: Set<string>
  openCalls: Map<string, readonly OpenCall[]>
  callSerial: number
  loadedAt: number | null
  pendingUsage: PendingUsage[]
  steppedTokens: Map<string, TurnTokens>
  pendingRequests: Map<string, number>
  isRefreshingGauges: boolean
  isGaugeRefreshQueued: boolean
  isMainCountFresh: boolean
  earlyEnds: Set<string>
}

const indexRows = (store: AgentStore | null): Rows => new Map([...(store?.main ? [store.main] : []), ...(store?.rows ?? [])].map(row => [row.id, row]))

const settlePendingUsage = async ($: EngineInterface, runtime: Runtime): Promise<void> => {
  const queued = [...runtime.pendingUsage]

  if (queued.length === 0) {
    return
  }

  let applied: readonly PendingUsage[] = []
  await mutateAgents($, runtime, (store, now) => {
    const result = applyPendingUsage(store, queued, now)
    applied = result.applied

    return result.store
  })
  runtime.pendingUsage = runtime.pendingUsage.filter(entry => !applied.includes(entry))
}

const settlePendingRequests = async ($: EngineInterface, runtime: Runtime): Promise<void> => {
  const queued = [...runtime.pendingRequests]

  if (queued.length === 0) {
    return
  }

  await mutateAgents($, runtime, store => {
    const known = queued.filter(([owner]) => store.rows.some(row => row.id === owner))

    return known.reduce((current, [owner, startedAt]) => startRequest(current, { id: owner, now: startedAt }), store)
  })

  const written = runtime.store

  for (const [owner, startedAt] of queued) {
    if (written?.rows.some(row => row.id === owner) === true && runtime.pendingRequests.get(owner) === startedAt) {
      runtime.pendingRequests.delete(owner)
    }
  }
}

const mutateAgents = async ($: EngineInterface, runtime: Runtime, change: (store: AgentStore, now: number) => AgentStore): Promise<void> => {
  const run = async (): Promise<void> => {
    const now = await $.clock.now()

    if (runtime.store !== null && change(runtime.store, now) === runtime.store) {
      return
    }

    let written: AgentStore = EMPTY_STORE
    await update($, agents, current => {
      written = change(upgradeStore(current), now)
      return written
    })

    runtime.store = written

    if (runtime.isDrawnByTree) {
      $.ui.invalidate('ui.render')
    }

    const wanted: Roster = rosterOf(written)

    if (runtime.roster === null || !isSameRoster(runtime.roster, wanted)) {
      runtime.roster = wanted
      await update($, roster, () => wanted)
    }
  }
  const queued = runtime.queue.then(run)
  runtime.queue = queued.catch(cause => reportFailure($, 'agents', cause))

  return queued
}

const setAgentState = ($: EngineInterface, runtime: Runtime, change: { id: string; state: AgentState; command: string | null; from?: AgentState }): Promise<void> => mutateAgents($, runtime, (store, now) => moveAgent(store, { ...change, now }))

const setMainActivity = ($: EngineInterface, runtime: Runtime, change: { activity: MainActivity; from?: AgentState }): Promise<void> => mutateAgents($, runtime, (store, now) => moveMain(store, { ...change, now }))

const writeGauges = async ($: EngineInterface, next: (current: Gauges) => Gauges): Promise<void> => {
  const current = await read($, gauges)
  const value = next(current)

  if (!isSameGauges(current, value)) {
    await update($, gauges, () => value)
  }
}

const findTranscriptPath = async ($: EngineInterface): Promise<string | null> => {
  const configRoot = (await $.env.get('CLAUDE_CONFIG_DIR')) ?? `${await $.env.get('HOME')}/.claude`
  const projectsRoot = `${configRoot}/projects`
  const fileName = `${await $.session.id()}.jsonl`
  const ownPath = `${projectsRoot}/${projectSlugOf(await $.session.cwd())}/${fileName}`

  if (await $.fs.exists(ownPath)) {
    return ownPath
  }

  const folders = await $.fs.list(projectsRoot)
  const candidates = folders.map(folder => `${projectsRoot}/${folder.name}/${fileName}`)
  const found = await Promise.all(candidates.map(candidate => $.fs.exists(candidate)))

  return candidates.find((_, index) => found[index]) ?? null
}

const readTranscriptCompactions = async ($: EngineInterface): Promise<number | null> => {
  try {
    const transcriptPath = await findTranscriptPath($)

    return transcriptPath === null ? null : await countCompactionsInTranscript(transcriptPath, argv => $.process.run(argv))
  } catch {
    return null
  }
}

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null

const DIES_WITH_ANSWER = /terminated when you give your final response/

const outcomeTextOf = (outcome: Record<string, unknown>): string => (typeof outcome['text'] === 'string' ? outcome['text'] : '')

const backgroundTaskIdOf = (call: Record<string, unknown>, outcome: unknown): string | null => {
  if (call['tool'] !== 'Bash' || call['run_in_background'] !== true || !isRecord(outcome)) {
    return null
  }

  if (outcome['deny'] !== undefined || outcome['isError'] === true) {
    return null
  }

  const output = outcome['result']

  if (!isRecord(output)) {
    return null
  }

  if (typeof output['backgroundTaskId'] === 'string') {
    return output['backgroundTaskId']
  }

  return typeof call['tool_use_id'] === 'string' ? call['tool_use_id'] : null
}

const diesWithAnswer = (outcome: unknown): boolean => isRecord(outcome) && DIES_WITH_ANSWER.test(outcomeTextOf(outcome))

const stoppedTaskIdOf = (call: Record<string, unknown>): string | null => {
  if (call['tool'] !== 'TaskStop' && call['tool'] !== 'KillShell') {
    return null
  }

  for (const field of ['task_id', 'shell_id']) {
    const value = call[field]

    if (typeof value === 'string') {
      return value
    }
  }

  return null
}

const FINISHED_NOTICE = /<status>\s*(completed|failed|killed|stopped)\s*<\/status>/
const NOTICE_TASK_ID = /<task-id>\s*([^<\s]+)\s*<\/task-id>/
const NOTICE_TOOL_USE_ID = /<tool-use-id>\s*([^<\s]+)\s*<\/tool-use-id>/

const textsOf = (content: unknown): string[] => {
  if (typeof content === 'string') {
    return [content]
  }

  if (!Array.isArray(content)) {
    return []
  }

  return content.flatMap((block: unknown) => (isRecord(block) && typeof block['text'] === 'string' ? [block['text']] : []))
}

const finishedIdsOfNotice = (notice: string): string[] => {
  const isFinished = FINISHED_NOTICE.test(notice) || !notice.includes('<status>')
  const ids = [NOTICE_TASK_ID.exec(notice)?.[1], NOTICE_TOOL_USE_ID.exec(notice)?.[1]]

  return isFinished ? ids.filter(id => id !== undefined) : []
}

const finishedIdsOf = (content: unknown): string[] => {
  const notices = textsOf(content).flatMap(text => text.split('<task-notification').slice(1))

  return notices.flatMap(finishedIdsOfNotice)
}

const noteBackgroundStart = async ($: EngineInterface, runtime: Runtime, input: { owner: string; call: Record<string, unknown>; outcome: unknown }): Promise<void> => {
  const taskId = backgroundTaskIdOf(input.call, input.outcome)

  if (taskId === null || (input.owner !== MAIN_ID && diesWithAnswer(input.outcome))) {
    return
  }

  const toolUseId = input.call['tool_use_id']
  const names = typeof toolUseId === 'string' ? [taskId, toolUseId] : [taskId]
  const hasEnded = names.some(name => runtime.earlyEnds.has(name))

  for (const name of names) {
    runtime.earlyEnds.delete(name)
  }

  if (!hasEnded) {
    await mutateAgents($, runtime, (store, now) => startBackgroundTask(store, { owner: input.owner, taskId, now }))
  }
}

const noteBackgroundEnds = async ($: EngineInterface, runtime: Runtime, ids: readonly string[]): Promise<void> => {
  await mutateAgents($, runtime, (store, now) => {
    for (const id of ids) {
      if (!hasBackgroundTask(store, id)) {
        runtime.earlyEnds.add(id)
      }
    }

    return ids.reduce((current, id) => endBackgroundTask(current, { taskId: id, now }), store)
  })
}

const dropStaleMainCount = ($: EngineInterface, runtime: Runtime): void => {
  if (runtime.isMainCountFresh) {
    return
  }

  runtime.isMainCountFresh = true
  void mutateAgents($, runtime, (store, now) => dropMainTasks(store, now)).catch(cause => reportFailure($, 'stale count', cause))
}

const reconcile = async ($: EngineInterface, runtime: Runtime): Promise<void> => {
  if (runtime.isReconciling) {
    return
  }

  runtime.isReconciling = true

  try {
    const list = await $.agent.list()
    await mutateAgents($, runtime, (store, now) => releaseWorkflowHolds(applyListing(store, list, now, runtime.listedIds), now))

    for (const info of list) {
      runtime.listedIds.add(info.id)
    }

    await settlePendingUsage($, runtime)
    await settlePendingRequests($, runtime)
  } finally {
    runtime.isReconciling = false
  }
}

const refreshGauges = async ($: EngineInterface, runtime: Runtime): Promise<void> => {
  if (runtime.isRefreshingGauges) {
    runtime.isGaugeRefreshQueued = true

    return
  }

  runtime.isRefreshingGauges = true

  try {
    do {
      runtime.isGaugeRefreshQueued = false
      const usage = await $.session.usage()
      await writeGauges($, current => withUsage(current, usage))
    } while (runtime.isGaugeRefreshQueued)
  } finally {
    runtime.isRefreshingGauges = false
  }
}

const addOwnerUsage = async ($: EngineInterface, runtime: Runtime, input: { owner: string; tokens: TurnTokens; model: string }): Promise<void> => {
  if (input.owner === MAIN_ID) {
    await mutateAgents($, runtime, (store, now) => recordTurnUsage(store, { id: MAIN_ID, tokens: input.tokens, model: input.model, now }))

    return
  }

  runtime.pendingUsage.push({ id: input.owner, tokens: input.tokens, model: input.model })
  await settlePendingUsage($, runtime)
}

const steppedKeyOf = (owner: string, turnId: string): string => `${owner}:${turnId}`

const noteStepUsage = async ($: EngineInterface, runtime: Runtime, input: { owner: string; turnId: string; usage: TurnUsage }): Promise<void> => {
  const key = steppedKeyOf(input.owner, input.turnId)
  runtime.steppedTokens.set(key, addTokens(runtime.steppedTokens.get(key) ?? ZERO_TOKENS, input.usage))
  await addOwnerUsage($, runtime, { owner: input.owner, tokens: input.usage, model: input.usage.model })
}

const settleTurnUsage = async ($: EngineInterface, runtime: Runtime, input: { owner: string; turnId: string; usage: TurnUsage | undefined }): Promise<void> => {
  const key = steppedKeyOf(input.owner, input.turnId)
  const counted = runtime.steppedTokens.get(key) ?? ZERO_TOKENS
  runtime.steppedTokens.delete(key)

  if (input.usage === undefined) {
    return
  }

  const rest = remainderTokens(input.usage, counted)

  if (!isEmptyTokens(rest)) {
    await addOwnerUsage($, runtime, { owner: input.owner, tokens: rest, model: input.usage.model })
  }
}

const showOpenCalls = async ($: EngineInterface, runtime: Runtime, input: { owner: string; isEnd: boolean }): Promise<void> => {
  const activity = activityOf(runtime.openCalls.get(input.owner) ?? [])

  if (input.owner !== MAIN_ID) {
    await setAgentState($, runtime, { id: input.owner, ...activity, ...(input.isEnd ? { from: 'tool' as const } : {}) })

    return
  }

  for (const from of input.isEnd ? (['tool', 'waiting'] as const) : [undefined]) {
    await setMainActivity($, runtime, { activity, ...(from === undefined ? {} : { from }) })
  }
}

const stopTimers = (runtime: Runtime): void => {
  for (const timer of runtime.timers.splice(0)) {
    timer.cancel()
  }
}

const tick = async ($: EngineInterface, runtime: Runtime): Promise<void> => {
  const requestId = runtime.requestId

  if (runtime.isTicking || requestId === null) {
    return
  }

  runtime.isTicking = true

  try {
    const now = await $.clock.now()
    const frame = frameAt(now)

    if (runtime.refreshAt !== null && now >= runtime.refreshAt) {
      $.ui.invalidate('ui.render')
    }

    const store = upgradeStore(await read($, agents))
    runtime.store = runtime.store ?? store
    const rows = indexRows(store)

    for (const [key, painter] of runtime.painters) {
      const cells = painter.paint(frame, rows)

      if (cells !== painter.last) {
        painter.last = cells
        await $.ui.blit({ requestId, key, cells })
      }
    }
  } finally {
    runtime.isTicking = false
  }
}

const startClocks = ($: EngineInterface, runtime: Runtime): void => {
  dropStaleMainCount($, runtime)

  if (runtime.timers.length > 0) {
    return
  }

  runtime.timers.push($.clock.every(TICK_MS, () => void tick($, runtime).catch(cause => reportFailure($, 'tick', cause))))
  runtime.timers.push($.clock.every(RECONCILE_MS, () => void reconcile($, runtime).catch(cause => reportFailure($, 'reconcile', cause))))
}

export const register: Register = on => {
  const runtime: Runtime = {
    painters: new Map(),
    requestId: null,
    isTicking: false,
    isReconciling: false,
    timers: [],
    store: null,
    roster: null,
    queue: Promise.resolve(),
    refreshAt: null,
    isDrawnByTree: false,
    isClearing: false,
    listedIds: new Set(),
    pendingUsage: [],
    steppedTokens: new Map(),
    pendingRequests: new Map(),
    isRefreshingGauges: false,
    isGaugeRefreshQueued: false,
    isMainCountFresh: false,
    earlyEnds: new Set(),
    openCalls: new Map(),
    callSerial: 0,
    loadedAt: null,
  }

  on('session.start', async ($, event, next) => {
    runtime.loadedAt ??= await $.clock.now()
    const result = await next(event)

    if (!runtime.isClearing) {
      await mutateAgents($, runtime, (store, now) => closeOpen(releaseWorkflowHolds(store, now), store.main === null ? now : lastEventAt(store.main)))
    }

    runtime.isClearing = false
    const usage = await $.session.usage()
    await writeGauges($, current => withUsage(current, usage))
    const transcriptCompactions = await readTranscriptCompactions($)
    await writeGauges($, current => withCompactionCount(current, transcriptCompactions, current.compactions))
    const rows = await $.config.list()
    await update($, scheme, () => themeOf(rows.find(row => row.key === 'theme')?.value))
    startClocks($, runtime)

    return result
  })

  on('session.end', async ($, event, next) => {
    runtime.isClearing = event.reason === 'clear'

    if (event.reason === 'clear') {
      return next(event)
    }

    stopTimers(runtime)
    runtime.steppedTokens.clear()
    runtime.pendingRequests.clear()
    runtime.earlyEnds.clear()
    await mutateAgents($, runtime, (store, now) => closeOpen(store, now))
    await update($, turnStartedAt, () => null)

    return next(event)
  })

  on('config.set', { key: 'theme' }, async ($, event, next) => {
    const result = await next(event)
    const rows = await $.config.list()
    await update($, scheme, () => themeOf(rows.find(row => row.key === 'theme')?.value))

    return result
  })

  on('agent.spawn', async ($, event, next) => {
    startClocks($, runtime)
    const result = await next(event)

    if (result.agentId !== undefined) {
      const id = result.agentId
      const group = event.workflow === undefined ? DIRECT_GROUP : event.workflow.runId
      const groupLabel = event.workflow === undefined ? DIRECT_LABEL : `workflow ${event.workflow.runId.replace(/^wf_/, '').slice(0, 8)}`

      const type = agentTypeName(event.subagentType)
      const model = typeof result.model === 'string' ? result.model : undefined

      await mutateAgents($, runtime, (store, now) => noteAgentKind(addAgent(store, newAgent({ id, label: `${event.name ?? type}-${sessionTotal(store) + 1}`, group, groupLabel, now })), { id, type, model }))
    }

    await settlePendingUsage($, runtime)
    await settlePendingRequests($, runtime)

    return result
  })

  on('turn.start', async ($, event, next) => {
    startClocks($, runtime)

    if (event.agentId === undefined) {
      const now = await $.clock.now()
      await update($, turnStartedAt, () => now)

      if (isOwnerPrompt(event.text)) {
        await update($, promptAt, () => now)
      }

      await setMainActivity($, runtime, { activity: { state: 'thinking', command: null } })
    } else {
      await setAgentState($, runtime, { id: event.agentId, state: 'thinking', command: null })
    }

    return next(event)
  })

  on('tool.call', async ($, event, next) => {
    startClocks($, runtime)
    const stoppedId = stoppedTaskIdOf(event)

    if (stoppedId !== null) {
      const outcome = await next(event)
      await mutateAgents($, runtime, (store, now) => endBackgroundTask(store, { taskId: stoppedId, now })).catch(cause => reportFailure($, 'background stop', cause))

      return outcome
    }

    const owner = event.agentId ?? MAIN_ID
    runtime.callSerial += 1
    const call: OpenCall = { token: runtime.callSerial, command: describeCall(event), isQuestion: owner === MAIN_ID && OWNER_QUESTION_TOOLS.includes(event.tool) }
    runtime.openCalls.set(owner, withCall(runtime.openCalls.get(owner) ?? [], call))
    await showOpenCalls($, runtime, { owner, isEnd: false }).catch(cause => reportFailure($, 'tool start', cause))

    try {
      const outcome = await next(event)
      await noteBackgroundStart($, runtime, { owner, call: event, outcome }).catch(cause => reportFailure($, 'background start', cause))

      return outcome
    } finally {
      runtime.openCalls.set(owner, withoutCall(runtime.openCalls.get(owner) ?? [], call.token))
      await showOpenCalls($, runtime, { owner, isEnd: true }).catch(cause => reportFailure($, 'tool end', cause))
    }
  })

  on('turn.step', async function* ($, event, next) {
    startClocks($, runtime)
    const owner = event.agentId ?? MAIN_ID
    void mutateAgents($, runtime, (store, now) => {
      if (owner !== MAIN_ID && !store.rows.some(row => row.id === owner)) {
        runtime.pendingRequests.set(owner, now)
      }

      return startRequest(store, { id: owner, now })
    }).catch(cause => reportFailure($, 'request start', cause))

    try {
      const result = yield* next(event)

      if (result.usage !== null) {
        const usage = result.usage
        void noteStepUsage($, runtime, { owner, turnId: event.turnId, usage }).catch(cause => reportFailure($, 'step usage', cause))
      }

      void refreshGauges($, runtime).catch(cause => reportFailure($, 'gauges', cause))

      return result
    } finally {
      runtime.pendingRequests.delete(owner)
      void mutateAgents($, runtime, store => endRequest(store, owner)).catch(cause => reportFailure($, 'request end', cause))
    }
  })

  on('turn.complete', async ($, event, next) => {
    startClocks($, runtime)

    if (event.agentId === undefined) {
      await update($, turnStartedAt, () => null)
      await setMainActivity($, runtime, { activity: null })
      const usage = event.usage
      const calledAt = await $.clock.now()
      await writeGauges($, current => withTurn(usage === undefined ? current : withCache(current, usage, calledAt)))

      await mutateAgents($, runtime, store => endRequest(store, MAIN_ID))
      await settleTurnUsage($, runtime, { owner: MAIN_ID, turnId: event.turnId, usage })
    } else {
      const agentId = event.agentId
      const usage = event.usage
      const { state, reason } = TURN_END[event.reason]

      await settleTurnUsage($, runtime, { owner: agentId, turnId: event.turnId, usage })

      await mutateAgents($, runtime, (store, now) => finishAgent(store, { id: agentId, state, now, ...(reason === undefined ? {} : { reason }) }))
    }

    return next(event)
  })

  on('session.append', async ($, event, next) => {
    const ids = finishedIdsOf(event.message.content)

    if (ids.length > 0) {
      await noteBackgroundEnds($, runtime, ids).catch(cause => reportFailure($, 'background end', cause))
    }

    return next(event)
  })

  on('session.measure', async ($, event, next) => {
    startClocks($, runtime)
    await writeGauges($, current => withUsage(current, event))

    return next(event)
  })

  on('session.compact', async ($, event, next) => {
    const result = await next(event)

    if (event.trigger !== 'precompute' && result.messages !== undefined && event.agentId === undefined) {
      const tokensBefore = result.tokensBefore
      const transcriptCompactions = await readTranscriptCompactions($)
      await writeGauges($, current => ({ ...withCompaction(current, tokensBefore), compactions: Math.max(transcriptCompactions ?? 0, current.compactions + 1) }))
    }

    return result
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, event, next) => {
    if (event.props.hasSurvey) {
      return next(event)
    }

    startClocks($, runtime)
    const ui = $.ui.resolve(event)
    const hasRaster = 'Raster' in ui
    const [folded, rangeValue, groups, rosterValue, gaugeValues, startedAt, promptValue, schemeValue] = await Promise.all([read($, isFolded), read($, range), read($, foldedGroups), read($, roster), read($, gauges), read($, turnStartedAt), read($, promptAt), read($, scheme)])
    const store = hasRaster ? runtime.store : upgradeStore(await read($, agents))
    const now = await $.clock.now()
    runtime.loadedAt ??= now
    const actions: Actions = {
      toggleFold: () => void update($, isFolded, current => !current),
      setRange: (chosen: Range) => void update($, range, () => chosen),
      toggleGroup: (id: string) => void update($, foldedGroups, current => (current.includes(id) ? current.filter(item => item !== id) : [...current, id])),
    }
    const rowIndex = indexRows(store)

    if (event.surface !== 'terminal') {
      const svgInput = {
        width: columnsToWidth(event.props.bodyColumns),
        columns: event.props.bodyColumns,
        now,
        isFolded: folded,
        range: rangeValue,
        foldedGroups: groups,
        roster: rosterValue,
        rows: rowIndex,
        gauges: gaugeValues,
        isWorking: event.props.isWorking,
        turnStartedAt: startedAt,
        promptAt: promptValue,
        scheme: schemeValue,
        loadedAt: runtime.loadedAt,
      }
      const wait = bandRefreshMs({ rows: rowIndex, roster: rosterValue, range: rangeValue, now, isFolded: folded, isWorking: event.props.isWorking })
      runtime.refreshAt = wait === null ? null : now + wait
      runtime.painters = new Map()
      runtime.requestId = event.requestId
      runtime.isDrawnByTree = true

      return buildDesktopBand({ ui: $.ui.resolve(event), input: svgInput, actions })
    }

    const nextPainters = new Map<string, Painter>()
    const terminalInput = {
      ui,
      columns: event.props.bodyColumns,
      now,
      isFolded: folded,
      range: rangeValue,
      foldedGroups: groups,
      roster: rosterValue,
      rows: rowIndex,
      gauges: gaugeValues,
      isWorking: event.props.isWorking,
      turnStartedAt: startedAt,
      promptAt: promptValue,
      scheme: terminalSchemeOf(schemeValue),
      actions,
    }
    const tree = buildBand(terminalInput, nextPainters)

    const leaveWait = nextLeaveMs(rowIndex.values(), rangeValue, now, folded)
    const quietWait = nextQuietChangeMs(rowIndex.values(), now)
    const waits = [leaveWait, quietWait].filter(wait => wait !== null)
    runtime.refreshAt = waits.length === 0 ? null : now + Math.min(...waits)
    runtime.painters = nextPainters
    runtime.requestId = event.requestId
    runtime.isDrawnByTree = false

    return tree
  })
}
