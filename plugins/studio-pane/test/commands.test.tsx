import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'studio-pane',
  component: 'Pane',
  requestId: 'studio-pane',
  props: {
    title: 'Studio',
    isFocused: false,
    bodyColumns: 34,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 60 },
    view: {},
  },
} as const

const COMMANDS = ['/studio', '/fix', '/feature', '/ui', '/build', '/overhaul', '/retro']

const engine = (on: any) => {
  on('clock.now', () => ({ value: Date.UTC(2026, 11, 9) }))
  on('session.model', () => ({ value: 'claude-opus-5-5' }))
  on('session.usage', () => ({ value: { context: { percent: 41 }, rateLimits: [] } }))
  on('session.repo', () => ({ value: null }))
  on('session.cwd', () => ({ value: '/tmp/repo' }))
  on('agent.list', () => ({ value: [] }))
  on('process.run', () => ({ value: { exitCode: 1, stdout: '', stderr: '' } }))
  const store = new Map<string, unknown>()
  on('store.get', (_: any, e: any) => ({ value: store.get(e.key) }))
  on('store.set', (_: any, e: any) => {
    store.set(e.key, e.value)
    return { value: undefined }
  })
}

test('the Commands section starts closed and opens to list every command', async ($, on) => {
  engine(on)

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })

    const header = await ui.find({ type: 'Text', text: /▸ Commands/ })
    expect(header).toBeDefined()

    const texts = (await ui.findAll({ type: 'Text' })).map((t: any) => t.text as string)
    const at = (re: RegExp) => texts.findIndex(t => re.test(t))
    expect(at(/── Session/)).toBeLessThan(at(/[▸▾] Commands/))
    expect(at(/[▸▾] Commands/)).toBeLessThan(at(/[▸▾] Usage/))
    expect(await ui.find({ type: 'Text', text: /\/overhaul/ })).toBeUndefined()

    await ui.press({ key: 'commands' })

    expect(await ui.find({ type: 'Text', text: /▾ Commands/ })).toBeDefined()
    for (const name of COMMANDS) {
      const row = await ui.find({ type: 'Text', text: new RegExp(`^${name} `) })
      expect(row).toBeDefined()
      expect(row!.text.length).toBeLessThanOrEqual(34)
    }

    await ui.press({ key: 'commands' })
    expect(await ui.find({ type: 'Text', text: /\/overhaul/ })).toBeUndefined()
    await ui.unmount()
  }
})
