import type { Register } from 'claude-code'

const PANE = 'studio-pane'
const COMMAND = 'studio-pane'
const TITLE = 'Studio'
const FIVE_H = 5 * 3600000
const SEVEN_D = 7 * 86400000
const REFRESH_MS = 5 * 60000

const COMMANDS: [string, string][] = [
  ['/studio', 'Pick a flow for a task'],
  ['/fix', 'Repro and fix a bug'],
  ['/feature', 'Add to an existing app'],
  ['/ui', 'Design or audit screens'],
  ['/build', 'Idea to a released MVP'],
  ['/overhaul', 'Assess and revive code'],
  ['/retro', 'Review a past session'],
]

type Window = { used: number; resetsAt?: number }
type Reading = { at: number; five?: Window; seven?: Window }
type Price = { input: number; output: number; read: number; write5m: number; write1h: number }

const CLAUDE_PRICES: Record<string, Price> = {
  'claude-fable-5-2': { input: 8, output: 40, read: 0.2, write5m: 10, write1h: 16 },
  'claude-opus-5-5': { input: 4, output: 20, read: 0.2, write5m: 5, write1h: 8 },
  'claude-sonnet-5-5': { input: 2, output: 10, read: 0.1, write5m: 2.5, write1h: 4 },
  'claude-haiku-5-5': { input: 0.1, output: 0.5, read: 0.01, write5m: 0.125, write1h: 0.2 },
}

const CODEX_PRICES: Record<string, Price> = {
  'gpt-6.2-astra': { input: 8, output: 40, read: 0.4, write5m: 10, write1h: 10 },
  'gpt-6.2-sol': { input: 2, output: 10, read: 0.1, write5m: 2.5, write1h: 2.5 },
  'gpt-6-luna': { input: 0.1, output: 0.5, read: 0.01, write5m: 0.125, write1h: 0.125 },
}

const AWK_LIB = `
function num(s, k,   i, r) { i = index(s, "\\"" k "\\":"); if (!i) return ""; r = substr(s, i + length(k) + 3); return r + 0 }
function str(s, k,   i, r) { i = index(s, "\\"" k "\\":\\""); if (!i) return ""; r = substr(s, i + length(k) + 4); return substr(r, 1, index(r, "\\"") - 1) }
`

const CLAUDE_AWK = `${AWK_LIB}
/"type":"assistant"/ && /"usage":/ {
  m = substr($0, index($0, "\\"message\\":"))
  u = substr($0, index($0, "\\"usage\\":"))
  print str($0, "timestamp") "\\t" str(m, "model") "\\t" str(m, "id") "\\t" num(u, "input_tokens") "\\t" num(u, "cache_read_input_tokens") "\\t" num(u, "output_tokens") "\\t" num(u, "ephemeral_5m_input_tokens") "\\t" num(u, "ephemeral_1h_input_tokens") "\\t" num(u, "cache_creation_input_tokens")
}`

const CODEX_AWK = `${AWK_LIB}
FNR == 1 { print "F" }
/"type":"turn_context"/ { print "M\\t" str($0, "model"); next }
/"type":"token_count"/ {
  t = index($0, "\\"total_token_usage\\"")
  tot = t ? substr($0, t) : ""
  p = index($0, "\\"primary\\":{"); pr = p ? substr($0, p) : ""
  s = index($0, "\\"secondary\\":{"); se = s ? substr($0, s) : ""
  print "T\\t" str($0, "timestamp") "\\t" (t ? num(tot, "input_tokens") : "") "\\t" (t ? num(tot, "cached_input_tokens") : "") "\\t" (t ? num(tot, "output_tokens") : "") "\\t" (t ? num(tot, "cache_write_input_tokens") : "") "\\t" (p ? num(pr, "used_percent") : "") "\\t" (p ? num(pr, "window_minutes") : "") "\\t" (p ? num(pr, "resets_at") : "") "\\t" (s ? num(se, "used_percent") : "") "\\t" (s ? num(se, "window_minutes") : "") "\\t" (s ? num(se, "resets_at") : "")
}`

type ClaudeData = { cost: number; readings: Reading[] }
type GeminiData = { readings: Reading[]; latest?: Reading; error?: string }
type CodexData = { seenAt?: number; model?: string; cost: number; latest?: Reading; readings: Reading[]; asOf?: number }

let claudeData: ClaudeData = { cost: 0, readings: [] }
let codexData: CodexData = { cost: 0, readings: [] }
let geminiData: GeminiData = { readings: [] }
let busy = false
let refreshing = false
let started = false
let agentsActive = false

const n = (s: string | undefined) => (s === undefined || s === '' ? undefined : Number(s))

const bar = (percent: number, cells: number) => {
  const filled = Math.max(0, Math.min(cells, Math.round((percent / 100) * cells)))
  return '█'.repeat(filled) + '░'.repeat(cells - filled)
}

const levelColor = (percent: number) =>
  percent >= 85 ? 'error' : percent >= 70 ? 'warning' : undefined

const span = (ms: number) => {
  const minutes = Math.max(0, Math.round(ms / 60000))
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  if (hours < 48) return `${hours}h ${minutes % 60}m`
  return `${Math.floor(hours / 24)}d ${hours % 24}h`
}

const localTime = (at: number) => {
  try {
    return new Date(at).toLocaleString(undefined, {
      weekday: 'short',
      hour: 'numeric',
      minute: '2-digit',
    })
  } catch {
    return new Date(at).toISOString().slice(5, 16).replace('T', ' ')
  }
}

const shortPath = (path: string) => path.replace(/^\/Users\/[^/]+/, '~')

const title = (w: string) => w.charAt(0).toUpperCase() + w.slice(1)

// claude-opus-5-5 -> Opus 5.5, gpt-6.2-astra -> Astra 6.2. Anything else stays as is.
const modelName = (id: string | undefined) => {
  if (!id) return 'unknown'
  const long = /\[1m\]$/i.test(id) ? ' 1M' : ''
  const bare = id.replace(/\[[^\]]*\]$/, '').trim()
  const claude = /^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$/i.exec(bare)
  if (claude) return `${title(claude[1]!)} ${claude[2]}${claude[3] ? '.' + claude[3] : ''}${long}`
  const gpt = /^gpt-(\d+(?:\.\d+)?)-([a-z]+)$/i.exec(bare)
  if (gpt) return `${title(gpt[2]!)} ${gpt[1]}${long}`
  return id
}

type Web = { url: string; host: string; path: string }

// git@host:owner/repo.git, ssh://git@host/owner/repo, https://host/owner/repo.git -> https://host/owner/repo
const webOf = (remote: string | null | undefined): Web | undefined => {
  if (!remote) return undefined
  const r = remote.trim().replace(/\.git$/, '').replace(/\/$/, '')
  const m =
    /^[\w.-]+@([^:/]+):(.+)$/.exec(r) ??
    /^(?:ssh|git|https?):\/\/(?:[^@/]+@)?([^/:]+)(?::\d+)?\/(.+)$/.exec(r)
  if (!m) return undefined
  return { url: `https://${m[1]}/${m[2]}`, host: m[1]!, path: m[2]! }
}

const branchUrl = (web: Web, branch: string) => {
  const b = encodeURI(branch)
  if (/github/.test(web.host)) return `${web.url}/tree/${b}`
  if (/gitlab/.test(web.host)) return `${web.url}/-/tree/${b}`
  if (/bitbucket/.test(web.host)) return `${web.url}/src/${b}`
  return undefined
}

const ago = (ms: number) => {
  const s = Math.max(0, Math.round(ms / 1000))
  if (s < 60) return `${s}s`
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`
  return span(ms)
}

const ACTIVE = ['pending', 'running', 'waiting', 'idle']
const GENERIC_TYPES = ['general-purpose', 'fork', 'teammate', 'claude']
const doneAt = new Map<string, number>()

const subscriptionOf = (model: string | undefined) =>
  !model ? 'Claude' : /^claude/i.test(model) ? 'Claude' : /^gpt|codex/i.test(model) ? 'Codex' : 'Other'

const money = (usd: number) => `$${usd.toFixed(2)}`

type Change = { mark: string; path: string }
type GitState = { staged: Change[]; unstaged: Change[]; untracked: Change[]; ahead?: number; behind?: number; upstream: boolean }

// `git status --porcelain=v1 -b`: "## main...origin/main [ahead 1, behind 2]", then "XY path".
const parseStatus = (out: string): GitState => {
  const g: GitState = { staged: [], unstaged: [], untracked: [], upstream: false }
  for (const line of out.split('\n')) {
    if (line.startsWith('## ')) {
      g.upstream = line.includes('...')
      g.ahead = g.upstream ? Number(/ahead (\d+)/.exec(line)?.[1] ?? 0) : undefined
      g.behind = g.upstream ? Number(/behind (\d+)/.exec(line)?.[1] ?? 0) : undefined
      continue
    }
    if (line.length < 4) continue
    const x = line[0]!
    const y = line[1]!
    const raw = line.slice(3)
    const path = (raw.includes(' -> ') ? raw.split(' -> ').pop()! : raw).replace(/^"|"$/g, '')
    if (x === '?' && y === '?') {
      g.untracked.push({ mark: '?', path })
      continue
    }
    if (x !== ' ') g.staged.push({ mark: x, path })
    if (y !== ' ') g.unstaged.push({ mark: y, path })
  }
  return g
}

const clipLeft = (t: string, max: number) => (t.length > max ? '…' + t.slice(t.length - Math.max(1, max - 1)) : t)

const AGENT_MARK: Record<string, [string, string | undefined]> = {
  pending: ['○', undefined],
  running: ['●', 'success'],
  waiting: ['◐', 'warning'],
  idle: ['◌', undefined],
  completed: ['✓', undefined],
  failed: ['✗', 'error'],
  killed: ['✗', 'error'],
}

const live = (w: Window | undefined, now: number): Window | undefined =>
  w && w.resetsAt !== undefined && w.resetsAt <= now ? { used: 0 } : w

const forecast = (
  readings: Reading[],
  pick: (r: Reading) => Window | undefined,
  lookback: number,
  now: number,
): number | undefined => {
  const current = readings.length ? pick(readings[readings.length - 1]!) : undefined
  if (!current || current.resetsAt === undefined || current.resetsAt <= now) return undefined
  const same = readings
    .filter(r => {
      const w = pick(r)
      return w && w.resetsAt !== undefined && Math.abs(w.resetsAt - current.resetsAt!) < 120000
    })
    .filter(r => r.at >= now - lookback)
  if (same.length < 2) return undefined
  const first = same[0]!
  const last = same[same.length - 1]!
  const dt = last.at - first.at
  const du = pick(last)!.used - pick(first)!.used
  if (dt < 10 * 60000 || du <= 0) return undefined
  const hit = last.at + ((100 - pick(last)!.used) / du) * dt
  return hit < current.resetsAt ? hit : undefined
}

const priceOf = (table: Record<string, Price>, model: string) =>
  table[model] ?? Object.entries(table).find(([k]) => model.startsWith(k))?.[1]

const readClaudeCost = async ($: any, windowStart: number) => {
  const root = `${(await $.process.run(['sh', '-c', 'printf %s "$HOME"'])).stdout}/.claude/projects`
  const run = await $.process.run(
    ['find', root, '-name', '*.jsonl', '-mmin', '-300', '-exec', 'awk', CLAUDE_AWK, '{}', '+'],
    { timeoutMs: 20000 },
  )
  const byId = new Map<string, string[]>()
  for (const line of run.stdout.split('\n')) {
    const f = line.split('\t')
    if (f.length < 9 || !f[2]) continue
    byId.set(f[2], f)
  }
  let cost = 0
  for (const f of byId.values()) {
    const at = Date.parse(f[0] ?? '')
    if (!(at >= windowStart)) continue
    const price = priceOf(CLAUDE_PRICES, f[1] ?? '')
    if (!price) continue
    const input = n(f[3]) ?? 0
    const read = n(f[4]) ?? 0
    const output = n(f[5]) ?? 0
    const w5 = n(f[6])
    const w1 = n(f[7])
    const created = n(f[8]) ?? 0
    const write5m = w5 ?? (w1 === undefined ? created : 0)
    const write1h = w1 ?? 0
    cost +=
      (input * price.input +
        read * price.read +
        output * price.output +
        write5m * price.write5m +
        write1h * price.write1h) /
      1e6
  }
  return cost
}

const readCodex = async ($: any, now: number): Promise<CodexData> => {
  const root = `${(await $.process.run(['sh', '-c', 'printf %s "$HOME"'])).stdout}/.codex/sessions`
  const exists = await $.fs.exists(root).catch(() => false)
  if (!exists) return { cost: 0, readings: [] }
  const run = await $.process.run(
    ['find', root, '-name', '*.jsonl', '-mtime', '-7', '-exec', 'awk', CODEX_AWK, '{}', '+'],
    { timeoutMs: 20000 },
  )
  const readings: Reading[] = []
  const events: { at: number; model: string; d: number[] }[] = []
  let model = ''
  let prev: number[] | undefined
  for (const line of run.stdout.split('\n')) {
    const f = line.split('\t')
    if (f[0] === 'F') {
      model = ''
      prev = undefined
    } else if (f[0] === 'M') {
      model = f[1] ?? model
    } else if (f[0] === 'T') {
      const at = Date.parse(f[1])
      if (!Number.isFinite(at)) continue
      const totals = [n(f[2]), n(f[3]), n(f[4]), n(f[5])]
      if (totals[0] !== undefined) {
        const cur = totals.map(v => v ?? 0)
        if (prev && cur[0]! >= prev[0]!) {
          const d = cur.map((v, i) => Math.max(0, v - prev![i]!))
          if (d.some(v => v > 0)) events.push({ at, model, d })
        } else if (!prev) {
          events.push({ at, model, d: cur })
        }
        prev = cur
      }
      const win = (used?: number, minutes?: number, resets?: number) =>
        used === undefined ? undefined : { minutes, w: { used, resetsAt: resets ? resets * 1000 : undefined } }
      const a = win(n(f[6]), n(f[7]), n(f[8]))
      const b = win(n(f[9]), n(f[10]), n(f[11]))
      const r: Reading = { at }
      for (const x of [a, b]) {
        if (x?.minutes === 300) r.five = x.w
        if (x?.minutes === 10080) r.seven = x.w
      }
      if (r.five || r.seven) readings.push(r)
    }
  }
  readings.sort((x, y) => x.at - y.at)
  const latest = readings[readings.length - 1]
  const fiveReset = latest?.five?.resetsAt
  const windowStart = fiveReset && fiveReset > now ? fiveReset - FIVE_H : now - FIVE_H
  let cost = 0
  let seenAt: number | undefined
  let lastModel: string | undefined
  for (const e of events) {
    if (e.at >= (seenAt ?? 0) && e.model) lastModel = e.model
    seenAt = Math.max(seenAt ?? 0, e.at)
    if (e.at < windowStart) continue
    const price = priceOf(CODEX_PRICES, e.model)
    if (!price) continue
    const [input = 0, cached = 0, output = 0, write = 0] = e.d
    const fresh = Math.max(0, input - cached - write)
    cost += (fresh * price.input + cached * price.read + write * price.write5m + output * price.output) / 1e6
  }
  return { seenAt, model: lastModel, cost, latest, readings, asOf: latest?.at }
}

// agy is the Antigravity CLI. Its installer puts it in ~/.local/bin, which a GUI-started session may lack on PATH.
const AGY_FIND = 'command -v agy 2>/dev/null || { [ -x "$HOME/.local/bin/agy" ] && printf %s "$HOME/.local/bin/agy"; }'

// `agy usage --json`: command.data.groups[].buckets[] with window '5h' or 'weekly', remaining_fraction and reset_time.
const readGemini = async ($: any, now: number, stored: Reading[]): Promise<GeminiData> => {
  const found = await $.process.run(['sh', '-c', AGY_FIND], { timeoutMs: 3000 }).catch(() => undefined)
  const agy = found?.stdout.trim()
  if (!agy) return { readings: stored, error: 'agy not found' }
  const failed = { readings: stored, error: 'agy usage failed' }
  const run = await $.process.run([agy, 'usage', '--json'], { timeoutMs: 20000 }).catch(() => undefined)
  if (!run || run.exitCode !== 0) return failed
  let data: any
  try {
    data = JSON.parse(run.stdout)
  } catch {
    return failed
  }
  const groups = data?.command?.data?.groups
  const group = Array.isArray(groups) ? groups.find((g: any) => /gemini/i.test(g?.name ?? '')) : undefined
  const win = (name: string): Window | undefined => {
    const b = Array.isArray(group?.buckets) ? group.buckets.find((x: any) => x?.window === name) : undefined
    if (typeof b?.remaining_fraction !== 'number') return undefined
    const reset = Date.parse(b.reset_time ?? '')
    return {
      used: Math.max(0, Math.min(100, (1 - b.remaining_fraction) * 100)),
      resetsAt: Number.isFinite(reset) ? reset : undefined,
    }
  }
  const latest: Reading = { at: now, five: win('5h'), seven: win('weekly') }
  if (!latest.five && !latest.seven) return failed
  return { readings: [...stored, latest], latest }
}

const claudeWindows = (usage: any): Reading => {
  const get = (kind: string): Window | undefined => {
    const r = usage.rateLimits.find((x: any) => x.kind === kind)
    return r ? { used: r.percentUsed, resetsAt: r.resetsAt ? Date.parse(r.resetsAt) : undefined } : undefined
  }
  return { at: 0, five: get('five_hour'), seven: get('seven_day') }
}

const refresh = async ($: any) => {
  if (refreshing) return
  refreshing = true
  try {
    const now = await $.clock.now()
    const usage = await $.session.usage()
    const cw = claudeWindows(usage)
    const stored = ((await $.store.get('claudeReadings')) as Reading[] | undefined) ?? []
    const readings = stored.filter(r => r.at >= now - SEVEN_D - 3600000)
    if (cw.five || cw.seven) readings.push({ at: now, five: cw.five, seven: cw.seven })
    await $.store.set('claudeReadings', readings.slice(-2500))
    const fiveReset = cw.five?.resetsAt
    const windowStart = fiveReset && fiveReset > now ? fiveReset - FIVE_H : now - FIVE_H
    const cost = await readClaudeCost($, windowStart).catch(() => claudeData.cost)
    claudeData = { cost, readings }
    codexData = await readCodex($, now).catch(() => codexData)
    // Draw Claude and Codex now, since agy can take up to 23 seconds to answer or time out.
    $.ui.invalidate('ui.render')
    const geminiStored = ((await $.store.get('geminiReadings')) as Reading[] | undefined) ?? []
    const gemini = await readGemini($, now, geminiStored.filter(r => r.at >= now - SEVEN_D - 3600000)).catch(
      (): GeminiData => ({ readings: geminiData.readings, error: 'agy usage failed' }),
    )
    // Like Codex, a failed read keeps the last good numbers, shown with their age.
    // After a restart nothing is in memory, so the last stored reading stands in.
    geminiData = gemini.latest ? gemini : { ...gemini, latest: geminiData.latest ?? gemini.readings.at(-1) }
    if (gemini.latest) await $.store.set('geminiReadings', gemini.readings.slice(-2500))
  } finally {
    refreshing = false
    $.ui.invalidate('ui.render')
  }
}

const open = ($: any) => $.ui.open({ id: PANE, title: TITLE, backgroundColor: 'transparent' })

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: COMMAND, description: 'Open the Studio side pane' })
    void open($)
    if (!started) {
      started = true
      $.clock.every(REFRESH_MS, () => void refresh($))
      $.clock.every(15000, () => $.ui.invalidate('ui.render'))
      $.clock.every(3000, () => {
        if (agentsActive) $.ui.invalidate('ui.render')
      })
      void refresh($)
    }
    return next(e)
  })

  on('command.run', { command: COMMAND }, async $ => {
    const isOpen = (await $.ui.panes()).some((p: any) => p.id === PANE)
    if (isOpen) {
      await $.ui.close({ id: PANE })
      return { text: 'Studio pane closed.' }
    }
    await open($)
    return { text: 'Studio pane opened.' }
  })

  on('turn.start', async ($, e, next) => {
    busy = true
    $.ui.invalidate('ui.render')
    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    busy = false
    $.ui.invalidate('ui.render')
    return next(e)
  })

  on('turn.abort', async ($, e, next) => {
    busy = false
    $.ui.invalidate('ui.render')
    return next(e)
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Link } = $.ui.resolve(e)
    const width = Math.max(26, Math.min(120, e.props?.bodyColumns ?? 34))
    const clip = (t: string, max: number) => (t.length > max ? t.slice(0, Math.max(1, max - 1)) + '…' : t)
    const fill = (head: string) => {
      const h = clip(head, width - 3)
      return h + ' ' + '─'.repeat(Math.max(2, width - h.length - 1))
    }

    const now = await $.clock.now()
    const [model, usage, repo, cwd, usageStored, agentsStored, tabStored, commandsStored, agents] = await Promise.all([
      $.session.model(),
      $.session.usage(),
      $.session.repo(),
      $.session.cwd(),
      $.store.get('open.usage'),
      $.store.get('open.agents'),
      $.store.get('usage.tab'),
      $.store.get('open.commands'),
      $.agent.list().catch(() => [] as any[]),
    ])
    const usageOpen = usageStored !== false
    const agentsOpen = agentsStored !== false
    const commandsOpen = commandsStored === true
    const tab = tabStored === 'codex' || tabStored === 'gemini' ? tabStored : 'claude'

    const branchRun = await $.process
      .run(['git', '-C', cwd, 'branch', '--show-current'], { timeoutMs: 2000 })
      .catch(() => undefined)
    const branch = branchRun && branchRun.exitCode === 0 ? branchRun.stdout.trim() || 'detached' : 'none'
    const percent = usage.context.percent ?? 0

    const statusRun = repo
      ? await $.process
          .run(['git', '-C', cwd, 'status', '--porcelain=v1', '-b'], { timeoutMs: 3000 })
          .catch(() => undefined)
      : undefined
    const git = statusRun && statusRun.exitCode === 0 ? parseStatus(statusRun.stdout) : undefined
    const tracked = git ? new Set([...git.staged, ...git.unstaged].map(c => c.path)).size : 0
    const branchNote = git
      ? [
          tracked ? `${tracked} changed` : 'clean',
          git.upstream ? `↑${git.ahead ?? 0}${git.behind ? ` ↓${git.behind}` : ''}` : 'not pushed',
        ].join(' · ')
      : undefined

    const web = webOf(repo?.remote)
    const repoName = web?.path.split('/').pop() ?? (repo ? repo.root.split('/').pop() : undefined)
    let branchLink: string | undefined
    if (web && branchRun?.exitCode === 0 && branch !== 'detached') {
      const pushed = await $.process
        .run(['git', '-C', cwd, 'rev-parse', '--verify', '--quiet', `refs/remotes/origin/${branch}`], { timeoutMs: 2000 })
        .catch(() => undefined)
      if (pushed?.exitCode === 0) branchLink = branchUrl(web, branch)
    }

    const row = (label: string, value: string, tint?: string) => (
      <Text>
        <Text dimColor>{label.padEnd(9)}</Text>
        <Text color={tint as any}>{value}</Text>
      </Text>
    )

    const linkRow = (label: string, value: string, href: string | undefined, note?: string) => (
      <Text>
        <Text dimColor>{label.padEnd(9)}</Text>
        {href ? <Link href={href}>{value}</Link> : <Text>{value}</Text>}
        {note ? <Text dimColor>{note}</Text> : null}
      </Text>
    )

    const limitRow = (label: string, w: Window | undefined) =>
      w ? (
        <Text>
          <Text dimColor>{label.padEnd(4)}</Text>
          <Text color={levelColor(w.used) as any}>
            {bar(w.used, 8)} {String(Math.round(w.used)).padStart(3)}%
          </Text>
          <Text dimColor>{w.resetsAt ? `  resets ${span(w.resetsAt - now)}` : ''}</Text>
        </Text>
      ) : (
        <Text dimColor>{label.padEnd(4)}no data</Text>
      )

    const paceRow = (hit: number | undefined) => {
      if (hit === undefined) return null
      const left = hit - now
      const tint = left < 3600000 ? 'error' : left < 86400000 ? 'warning' : undefined
      return (
        <Text color={tint as any}>
          {'    '}out {localTime(hit)} at this pace
        </Text>
      )
    }

    const sectionHeader = (key: string, name: string, isOpen: boolean, summary: string) => (
      <Button
        key={key}
        plain
        onPress={async () => {
          await $.store.set(`open.${key}`, !isOpen)
          $.ui.invalidate('ui.render')
        }}
      >
        <Text dimColor>{fill(`${isOpen ? '▾' : '▸'} ${name} ── ${summary}`)}</Text>
      </Button>
    )

    // Usage
    const cw = claudeWindows(usage)
    const cFive = live(cw.five, now)
    const cSeven = live(cw.seven, now)
    const claudeReadings = [...claudeData.readings, { at: now, five: cw.five, seven: cw.seven }]
    const xFive = live(codexData.latest?.five, now)
    const xSeven = live(codexData.latest?.seven, now)
    const codexRecent = codexData.seenAt !== undefined && now - codexData.seenAt < FIVE_H
    const pct = (w?: Window) => (w ? `${Math.round(w.used)}%` : '?')
    const gFive = live(geminiData.latest?.five, now)
    const gSeven = live(geminiData.latest?.seven, now)
    // "▾ Usage ── " takes 11 columns and fill() keeps 3 for its tail, so the summary gets width - 14.
    const fullSummary = `Claude ${pct(cFive)} · Codex ${pct(xFive)} · Gemini ${pct(gFive)}`
    const num = (w?: Window) => (w ? String(Math.round(w.used)) : '?')
    const shortSummary = `Cl ${pct(cFive)} Cx ${pct(xFive)} Ge ${pct(gFive)}`
    const usageSummary = [fullSummary, shortSummary].find(t => t.length <= width - 14) ??
      `Cl ${num(cFive)} Cx ${num(xFive)} Ge ${num(gFive)}`

    const tabButton = (key: 'claude' | 'codex' | 'gemini', label: string) => (
      <Button
        key={`tab-${key}`}
        plain
        onPress={async () => {
          await $.store.set('usage.tab', key)
          $.ui.invalidate('ui.render')
        }}
      >
        {tab === key ? <Text bold>[{label}]</Text> : <Text dimColor> {label} </Text>}
      </Button>
    )

    const modelLine = (name: string) => (
      <Text>
        <Text dimColor>{'Model '}</Text>
        {name}
      </Text>
    )

    const costLine = (usd: number) => (
      <Text>
        <Text dimColor>Cost (API price), 5h </Text>
        {money(usd)}
      </Text>
    )

    const claudeTab = (
      <Box flexDirection="column">
        {modelLine(modelName(model))}
        {limitRow('5h', cFive)}
        {paceRow(forecast(claudeReadings, r => r.five, 3600000, now))}
        {limitRow('7d', cSeven)}
        {paceRow(forecast(claudeReadings, r => r.seven, 86400000, now))}
        {costLine(claudeData.cost)}
      </Box>
    )

    const codexTab = (
      <Box flexDirection="column">
        {modelLine(codexData.model ? modelName(codexData.model) : 'unknown')}
        {limitRow('5h', xFive)}
        {paceRow(forecast(codexData.readings, r => r.five, 3600000, now))}
        {limitRow('7d', xSeven)}
        {paceRow(forecast(codexData.readings, r => r.seven, 86400000, now))}
        {costLine(codexData.cost)}
        {!codexRecent && <Text dimColor>No use in the last 5h</Text>}
        {codexRecent && codexData.asOf !== undefined && (
          <Text dimColor>as of {span(now - codexData.asOf)} ago</Text>
        )}
      </Box>
    )

    const geminiTab = (
      <Box flexDirection="column">
        {!geminiData.latest ? (
          <Text dimColor>
            {!geminiData.error
              ? 'Reading agy usage…'
              : `${geminiData.error}. ${geminiData.error === 'agy not found' ? 'See the README.' : 'Run agy usage to see why.'}`}
          </Text>
        ) : (
          <Box flexDirection="column">
            {limitRow('5h', gFive)}
            {paceRow(forecast(geminiData.readings, r => r.five, 3600000, now))}
            {limitRow('7d', gSeven)}
            {paceRow(forecast(geminiData.readings, r => r.seven, 86400000, now))}
            <Text dimColor>
              {geminiData.error ? `${geminiData.error}, ` : ''}as of {span(now - geminiData.latest.at)} ago
            </Text>
          </Box>
        )}
      </Box>
    )

    // Agents
    for (const a of agents as any[]) {
      if (!ACTIVE.includes(a.status) && !doneAt.has(a.id)) doneAt.set(a.id, now)
    }
    const running = (agents as any[]).filter(a => a.status === 'running' || a.status === 'pending')
    agentsActive = running.length > 0
    const totalCost = (agents as any[]).reduce((sum, a) => sum + (a.cost?.usd ?? 0), 0)
    const agentSummary =
      agents.length === 0
        ? 'none'
        : `${running.length ? `${running.length} running` : `${agents.length} done`} · ${money(totalCost)}`

    const ids = new Set((agents as any[]).map(a => a.id))
    const order = (a: any) => (ACTIVE.includes(a.status) ? 0 : 1)
    const sorted = [...(agents as any[])].sort((a, b) => order(a) - order(b) || b.startTime - a.startTime)
    const childrenOf = (id: string | undefined) =>
      sorted.filter(a => (id === undefined ? !a.parentId || !ids.has(a.parentId) : a.parentId === id))
    const flat: { a: any; depth: number }[] = []
    const walk = (id: string | undefined, depth: number) => {
      for (const a of childrenOf(id)) {
        flat.push({ a, depth })
        if (depth < 3) walk(a.id, depth + 1)
      }
    }
    walk(undefined, 0)
    const shown = flat.slice(0, 10)

    const agentRow = ({ a, depth }: { a: any; depth: number }) => {
      const [mark, tint] = AGENT_MARK[a.status] ?? ['·', undefined]
      const pad = depth === 0 ? '' : '  '.repeat(depth - 1) + '└ '
      const indent = '  '.repeat(depth) + '  '
      const role = a.type && !GENERIC_TYPES.includes(a.type) ? a.type : (a.name ?? a.description ?? a.type)
      const active = ACTIVE.includes(a.status)
      const time = active ? ago(now - a.startTime) : `took ${ago((doneAt.get(a.id) ?? now) - a.startTime)}`
      const head = `${pad}${mark} ${role}`
      const doing = (a.label || a.description || '').split('\n')[0]!.trim()
      const meta = `${subscriptionOf(a.model)} · ${modelName(a.model)}${a.cost ? ' · ' + money(a.cost.usd) : ''}`
      return (
        <Box key={`agent-${a.id}`} flexDirection="column">
          <Button
            key={`agent-${a.id}`}
            plain
            onPress={async () => {
              const r: any = await $.ui.view({ agentId: a.id }).catch(() => undefined)
              if (r?.deny) $.ui.toast(`Can't open this agent: ${r.deny}`)
            }}
          >
            <Text>
              <Text color={tint as any}>{clip(head, width - time.length - 1).padEnd(width - time.length)}</Text>
              <Text dimColor>{time}</Text>
            </Text>
          </Button>
          <Text dimColor>{clip(indent + meta, width)}</Text>
          {doing && doing !== role && <Text>{clip(indent + doing, width)}</Text>}
        </Box>
      )
    }

    return (
      <Box flexDirection="column">
        <Text dimColor>{fill('── Session')}</Text>
        <Box flexDirection="row">
          <Text>
            <Text dimColor>{'Context'.padEnd(9)}</Text>
            <Text color={levelColor(percent) as any}>
              {bar(percent, 10)} {Math.round(percent)}%
            </Text>{' '}
          </Text>
          <Button
            key="compact"
            label="Compact"
            variant={percent >= 70 && !busy ? 'primary' : 'secondary'}
            dimColor={busy}
            onPress={async () => {
              if (busy) {
                $.ui.toast('Compact is available once the current turn ends.')
                return
              }
              try {
                const result: any = await $.session.compact()
                if (result?.skip) $.ui.toast('Compact was skipped.')
              } catch {
                $.ui.toast('Compact is available once the current turn ends.')
              }
            }}
          />
        </Box>
        {row('Model', modelName(model))}
        {linkRow('Repo', repoName ?? 'none', web?.url)}
        {linkRow('Branch', branch, branchLink, branchNote ? ` · ${clip(branchNote, Math.max(4, width - 12 - branch.length))}` : undefined)}
        {row('Folder', clipLeft(shortPath(cwd), width - 9))}
        {row('Mode', 'none')}
        <Text> </Text>
        {sectionHeader('commands', 'Commands', commandsOpen, `${COMMANDS.length}${commandsOpen ? '' : ' · click to show'}`)}
        {commandsOpen && (
          <Box flexDirection="column">
            {COMMANDS.map(([name, what]) => (
              <Text key={`cmd-${name}`}>
                {name.padEnd(11)}
                <Text dimColor>{clip(what, width - 11)}</Text>
              </Text>
            ))}
          </Box>
        )}
        <Text> </Text>
        {sectionHeader('usage', 'Usage', usageOpen, usageSummary)}
        {usageOpen && (
          <Box flexDirection="column">
            <Box flexDirection="row">
              <Text>{'  '}</Text>
              {tabButton('claude', 'Claude')}
              <Text> </Text>
              {tabButton('codex', 'Codex')}
              <Text> </Text>
              {tabButton('gemini', 'Gemini')}
            </Box>
            {tab === 'claude' ? claudeTab : tab === 'codex' ? codexTab : geminiTab}
          </Box>
        )}
        <Text> </Text>
        {sectionHeader('agents', 'Agents', agentsOpen, agentSummary)}
        {agentsOpen && (
          <Box flexDirection="column">
            {shown.length === 0 && <Text dimColor>No agents running</Text>}
            {shown.map(agentRow)}
            {flat.length > shown.length && <Text dimColor>  and {flat.length - shown.length} more</Text>}
          </Box>
        )}
      </Box>
    )
  })
}
