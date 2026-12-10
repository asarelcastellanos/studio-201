import { expect, mock, test } from 'claude-code/testing'

const NOW = Date.UTC(2026, 11, 9, 12)
const HOUR = 3600000

const pane = (bodyColumns: number) =>
  ({
    plugin: 'studio-pane',
    component: 'Pane',
    requestId: 'studio-pane',
    props: {
      title: 'Studio',
      isFocused: false,
      bodyColumns,
      placement: 'dock',
      scroll: { offset: 0, bodyRows: 60 },
      view: {},
    },
  }) as const

// What `agy usage --json` printed on 2026-12-09, with the times moved to NOW.
const AGY_USAGE = JSON.stringify({
  status: 'SUCCESS',
  command: {
    name: 'usage',
    data: {
      groups: [
        {
          name: 'Gemini Models',
          buckets: [
            { id: 'gemini-weekly', window: 'weekly', remaining_fraction: 0.91, reset_time: new Date(NOW + 72 * HOUR).toISOString() },
            { id: 'gemini-5h', window: '5h', remaining_fraction: 0.67, reset_time: new Date(NOW + 2 * HOUR).toISOString() },
          ],
        },
        {
          name: 'Claude and GPT models',
          buckets: [{ id: '3p-5h', window: '5h', remaining_fraction: 0.1 }],
        },
      ],
    },
  },
})

type Agy = 'ok' | 'missing' | 'fails' | 'garbage' | 'null' | 'nogemini'

// `agy` is read on each call, so a test can change it between refreshes.
const engine = (on: any, agy: Agy | { mode: Agy }, stored: Record<string, unknown> = {}, claudeUsed = 22) => {
  const mode = () => (typeof agy === 'string' ? agy : agy.mode)
  const clock = mock.clock(on, { now: NOW })
  mock.store(on, stored)
  on('command.register', () => ({ value: { command: 'studio-pane' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_: any, e: any) => ({ cwd: e.cwd }))
  on('session.model', () => ({ value: 'claude-opus-5-5' }))
  on('session.usage', () => ({
    value: {
      context: { percent: 41 },
      rateLimits: [{ kind: 'five_hour', percentUsed: claudeUsed, resetsAt: new Date(NOW + HOUR).toISOString() }],
    },
  }))
  on('session.repo', () => ({ value: null }))
  on('session.cwd', () => ({ value: '/tmp/repo' }))
  on('agent.list', () => ({ value: [] }))
  on('fs.exists', () => ({ value: false }))
  on('process.run', (_: any, e: any) => {
    const [cmd, , script] = e.argv as string[]
    const out = (stdout: string, exitCode = 0) => ({ value: { exitCode, stdout, stderr: '' } })
    if (cmd === 'sh' && script?.includes('command -v agy')) return mode() === 'missing' ? out('', 1) : out('/fake/bin/agy\n')
    if (cmd === 'sh') return out('/home/t')
    if (cmd === '/fake/bin/agy') {
      expect(e.argv.slice(1)).toEqual(['usage', '--json'])
      const m = mode()
      if (m === 'fails') return out('', 1)
      if (m === 'garbage') return out('not json')
      if (m === 'null') return out('null')
      if (m === 'nogemini') return out(JSON.stringify({ command: { data: { groups: [{ name: 'Claude and GPT models', buckets: [] }] } } }))
      return out(AGY_USAGE)
    }
    return out('', 1)
  })
  return clock
}

const start = ($: any) => $.session.start({ cwd: '/tmp/repo', surface: 'terminal', isInteractive: true })

const texts = async (ui: any) => (await ui.findAll({ type: 'Text' })).map((t: any) => t.text as string)

test('C1: the Gemini tab shows the 5h and 7d limits from agy usage', async ($, on) => {
  engine(on, 'ok')
  await start($)
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...pane(34), surface })
    await ui.press({ key: 'tab-gemini' })
    const all = await texts(ui)
    expect(all.some(t => /\[Gemini\]/.test(t))).toBe(true)
    expect(all.find(t => /^5h /.test(t))).toMatch(/33%\s+resets 2h 0m/)
    expect(all.find(t => /^7d /.test(t))).toMatch(/9%\s+resets 3d 0h/)
    expect(all.some(t => /Claude and GPT|90%/.test(t))).toBe(false)
    expect(all.some(t => /^as of 0m ago$/.test(t))).toBe(true)
    await ui.press({ key: 'tab-claude' })
    await ui.unmount()
  }
})

test('C2: the Usage header names Gemini and fits the pane width', async ($, on) => {
  engine(on, 'ok')
  await start($)
  const narrow = await $.ui.mount({ ...pane(34), surface: 'terminal' })
  const head = (await texts(narrow)).find(t => /[▸▾] Usage/.test(t))!
  expect(head).toMatch(/Ge 33/)
  expect(head.length).toBeLessThanOrEqual(34)
  await narrow.unmount()

  const wide = await $.ui.mount({ ...pane(60), surface: 'terminal' })
  const wideHead = (await texts(wide)).find(t => /[▸▾] Usage/.test(t))!
  expect(wideHead).toMatch(/Claude 22% · Codex \? · Gemini 33%/)
  expect(wideHead.length).toBeLessThanOrEqual(60)
  await wide.unmount()
})

for (const [agy, message] of [
  ['missing', /agy not found/],
  ['fails', /agy usage failed/],
  ['garbage', /agy usage failed/],
  ['null', /agy usage failed/],
  ['nogemini', /agy usage failed/],
] as const) {
  test(`C3: agy ${agy} shows a message and the other tabs still render`, async ($, on) => {
    engine(on, agy)
    await start($)
    const ui = await $.ui.mount({ ...pane(34), surface: 'terminal' })
    expect((await texts(ui)).find(t => /[▸▾] Usage/.test(t))).toMatch(/Ge \?/)
    await ui.press({ key: 'tab-gemini' })
    expect((await texts(ui)).some(t => message.test(t))).toBe(true)
    await ui.press({ key: 'tab-claude' })
    expect((await texts(ui)).find(t => /^5h /.test(t))).toMatch(/22%/)
    await ui.press({ key: 'tab-codex' })
    expect((await texts(ui)).some(t => /No use in the last 5h/.test(t))).toBe(true)
    await ui.unmount()
  })
}

test('C1: the Gemini tab shows a pace line from stored readings', async ($, on) => {
  // 30 minutes ago the 5h window was at 3%. It is at 33% now, so it runs out in about 67 minutes, before the reset in 2h.
  const earlier = { at: NOW - 30 * 60000, five: { used: 3, resetsAt: NOW + 2 * HOUR } }
  engine(on, 'ok', { geminiReadings: [earlier] })
  await start($)
  const ui = await $.ui.mount({ ...pane(34), surface: 'terminal' })
  await ui.press({ key: 'tab-gemini' })
  expect((await texts(ui)).some(t => /out .* at this pace/.test(t))).toBe(true)
  await ui.unmount()
})

test('C3: a failed refresh keeps the last Gemini numbers and says how old they are', async ($, on) => {
  const agy = { mode: 'ok' as Agy }
  const clock = engine(on, agy)
  await start($)
  await clock.settle()
  agy.mode = 'fails'
  await clock.advance(5 * 60000)
  const ui = await $.ui.mount({ ...pane(34), surface: 'terminal' })
  expect((await texts(ui)).find(t => /[▸▾] Usage/.test(t))).toMatch(/Ge 33%/)
  await ui.press({ key: 'tab-gemini' })
  const all = await texts(ui)
  expect(all.find(t => /^5h /.test(t))).toMatch(/33%/)
  expect(all.some(t => /^agy usage failed, as of 5m ago$/.test(t))).toBe(true)
  await ui.unmount()
})

test('C2: the short header keeps all three numbers when they are long', async ($, on) => {
  engine(on, 'ok', {}, 100)
  await start($)
  for (const [columns, want] of [
    [34, /Cl 100% Cx \? Ge 33% /],
    [31, /Cl 100 Cx \? Ge 33 /],
  ] as const) {
    const ui = await $.ui.mount({ ...pane(columns), surface: 'terminal' })
    const head = (await texts(ui)).find(t => /[▸▾] Usage/.test(t))!
    expect(head).toMatch(want)
    expect(head).not.toMatch(/…/)
    expect(head.length).toBeLessThanOrEqual(columns)
    await ui.unmount()
  }
})

test('C3: after a restart, a failed read shows the last stored numbers', async ($, on) => {
  const stored = { at: NOW - 10 * 60000, five: { used: 40, resetsAt: NOW + 2 * HOUR } }
  engine(on, 'fails', { geminiReadings: [stored] })
  await start($)
  const ui = await $.ui.mount({ ...pane(34), surface: 'terminal' })
  await ui.press({ key: 'tab-gemini' })
  const all = await texts(ui)
  expect(all.find(t => /^5h /.test(t))).toMatch(/40%/)
  expect(all.some(t => /^agy usage failed, as of 10m ago$/.test(t))).toBe(true)
  await ui.unmount()
})
