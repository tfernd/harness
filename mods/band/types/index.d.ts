export type AgentState = 'launched' | 'thinking' | 'tool' | 'waiting' | 'done' | 'failed' | 'stopped'

export type Range = '1m' | '5m' | '15m' | '1h' | 'session'

export type Scheme = 'light' | 'dark'

export type ThemeSetting = Scheme | 'auto'

export type Segment = { state: AgentState; from: number; to: number | null }

export type AgentUsage = { input: number; output: number; cacheRead: number; cacheWrite: number }

export type AgentRow = {
  id: string
  label: string
  group: string
  groupLabel: string
  state: AgentState
  command: string | null
  startedAt: number
  endedAt: number | null
  segments: Segment[]
  background?: number
  isHeld?: true
  type?: string
  model?: string
  usage?: AgentUsage
  requestStartedAt?: number
  failReason?: string
}

export type AgentStore = {
  rows: AgentRow[]
  main: AgentRow | null
  evictedDone: number
  evictedFailed: number
  evictedStopped?: number
  tasks?: Record<string, string[]>
}

export type Phase = 'live' | 'done' | 'failed' | 'stopped'

export type RosterRow = { id: string; label: string; group: string; groupLabel: string; phase: Phase }

export type Roster = { rows: RosterRow[]; evictedDone: number; evictedFailed: number; evictedStopped?: number }

export type Limit = { percent: number; resetsAt: number | null }

export type NamedLimit = { kind: string; name: string; percent: number; resetsAt: number | null }

export type Gauges = {
  contextPercent: number | null
  contextTokens: number | null
  contextWindow: number | null
  compactedFrom: number | null
  compactions: number
  cachePercent: number | null
  fiveHour: Limit | null
  sevenDay: Limit | null
  limits: NamedLimit[]
  costUsd: number | null
  turns: number
  sessionStartedAt: number | null
  lastCallAt: number | null
  isSubscription: boolean
}

declare module 'claude-code' {
  interface PluginState {
    "harness-band": {
      isFolded: Shaped<boolean>
      range: Range
      foldedGroups: Shaped<string[]>
      agents: Shaped<AgentStore>
      roster: Shaped<Roster>
      gauges: Shaped<Gauges>
      turnStartedAt: number | null
      promptAt: number | null
      scheme: ThemeSetting
    }
  }
}
