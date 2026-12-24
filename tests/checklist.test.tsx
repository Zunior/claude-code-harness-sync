import { expect, test } from 'claude-code/testing'
import type { TestBody } from 'claude-code/testing'

// The call waits for the person through `$.ui.open` with `wait`; here `engine` answers for Claude Code, with the close the
// person's press would bring. The presses themselves are tested on the mounted pane.

const TOOL = 'mcp__harness-toolkit__checklist'
const ID = 'checklist'
const ITEMS = [
  { id: 'a', label: 'alpha', detail: 'C:/work/alpha', picked: true },
  { id: 'b', label: 'beta' },
  { id: 'c', label: 'gamma', picked: true },
]
const LIST = {
  question: 'Which projects?',
  items: [{ id: 'a', label: 'alpha', detail: 'C:/work/alpha' }, { id: 'b', label: 'beta' }, { id: 'c', label: 'gamma' }],
  picked: ['a', 'c'],
  confirm: 'Done',
}

function pane(surface: 'terminal' | 'vscode', bodyRows = 20) {
  return {
    plugin: 'harness-toolkit',
    component: 'Pane',
    requestId: ID,
    surface,
    props: {
      title: 'Projects to scan',
      isFocused: true,
      bodyColumns: 70,
      placement: 'dock',
      scroll: { offset: 0, bodyRows },
      view: {},
    },
  } as const
}

type Stored = typeof LIST & { note?: string; typed?: string; hint?: string }

type Opened = { wait: boolean; rows?: number; title?: string; list?: Stored }

// The tests stand for the engine: they answer the module's state reads and writes, opens and closes. A pane is placed as
// a real terminal places it (seen in 2.1.355): from 144 columns, at any width while a command the person typed runs, and
// for as long as it stays open. Undrawn, an open answers at once, `wait` or not. `answer` is the person's: the value
// their close carries.
function engine(on: Parameters<TestBody>[1], seed?: Stored, screen: { columns?: number; answer?: unknown } = {}) {
  const { columns = 200, answer } = screen
  const store = new Map<string, { value: unknown; version: number }>()
  const at = (key: string, id?: string) => `${key}/${id ?? ''}`
  if (seed) store.set(at('checklist', ID), { value: seed, version: 1 })
  const closes: unknown[] = []
  const opens: Opened[] = []
  const panes = new Map<string, boolean>()
  const stored = () => store.get(at('checklist', ID))?.value as Stored | null | undefined
  let typing = false
  on('ui.panes', () => ({ value: [...panes].map(([id, isPlaced]) => ({ id, title: id, isPlaced, isFocused: false, isShown: isPlaced })) }))
  on('ui.open', (_, e) => {
    opens.push({ wait: e.wait === true, rows: e.rows, title: e.title, list: stored() ?? undefined })
    const isPlaced = panes.get(e.id) === true || typing || columns >= 144
    panes.set(e.id, isPlaced)
    if (!isPlaced) return { value: { isPlaced, reason: `unasked below 144 columns (${columns} now)` } }
    if (!e.wait) return { value: { isPlaced } }
    panes.delete(e.id)

    return { value: { isPlaced, origin: { kind: answer === undefined ? 'person' : 'plugin' }, ...(answer === undefined ? {} : { value: answer }) } }
  })
  on('command.run', () => ({ text: '' }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.register', (_, e) => ({ value: { tool: `mcp__harness-toolkit__${e.name}` } }))
  on('state.get', (_, e) => ({ value: store.get(at(e.key, e.id)) ?? { value: undefined, version: 0 } }))
  on('state.set', (_, e) => {
    const version = (store.get(at(e.key, e.id))?.version ?? 0) + 1
    store.set(at(e.key, e.id), { value: e.value, version })

    return { value: { isSet: true, version } }
  })
  on('ui.close', (_, e) => {
    closes.push(e.value)
    panes.delete(e.id)

    return { value: undefined }
  })

  return {
    closes,
    opens,
    stored,
    isOpen: () => panes.has(ID),
    open: () => panes.set(ID, true),
    type: async ($: Parameters<TestBody>[0], command: string, kind = 'composer') => {
      typing = kind === 'composer'
      await $.command.run({ command, args: '', origin: { kind }, presentation: { isFullscreen: true, columns } } as never)
      typing = false
    },
    endTurn: ($: Parameters<TestBody>[0], agentId?: string) =>
      $.turn.complete({ answer: '', durationMs: 1, isAborted: false, turnId: 't', reason: 'answer', ...(agentId ? { agentId } : {}) } as never),
  }
}

for (const surface of ['terminal', 'vscode'] as const) {
  test(`${surface}: earlier picks start ticked; presses toggle; Done closes with the ticks in list order`, async ($, on) => {
    const kit = engine(on, LIST)
    const ui = await $.ui.mount(pane(surface))
    expect((await ui.find({ type: 'Text', text: /ticked/ }))?.text).toBe('2 of 3 ticked')

    await ui.press({ key: `${ID}-i1` }) // tick beta
    await ui.press({ key: `${ID}-i0` }) // untick alpha
    expect((kit.stored() as typeof LIST).picked).toEqual(['c', 'b'])
    await ui.press({ key: `${ID}-done` })

    expect(kit.closes).toEqual([{ picked: ['b', 'c'] }])
    await ui.unmount()
  })
}

test('All, None, and Cancel closes with no value', async ($, on) => {
  const kit = engine(on, LIST)
  const ui = await $.ui.mount(pane('terminal'))
  await ui.press({ key: `${ID}-all` })
  expect((kit.stored() as typeof LIST).picked).toEqual(['a', 'b', 'c'])
  await ui.press({ key: `${ID}-none` })
  expect((kit.stored() as typeof LIST).picked).toEqual([])
  await ui.press({ key: `${ID}-cancel` })

  expect(kit.closes).toEqual([undefined])
  await ui.unmount()
})

test('a list that fits a tall dock has no scroll part, so the buttons sit right under it; the note is bold', async ($, on) => {
  engine(on, { ...LIST, note: 'Nothing changes unless you approve it.' })
  const ui = await $.ui.mount(pane('terminal', 60))
  expect((await ui.find({ key: `${ID}-list` }))?.props.overflowY).toBeUndefined()
  expect((await ui.find({ type: 'Text', text: 'Nothing changes unless you approve it.' }))?.props.weight).toBe('bold')
  await ui.unmount()
})

test('a list longer than the pane scrolls in a part of its own, the buttons kept in view', async ($, on) => {
  const items = Array.from({ length: 30 }, (_, i) => ({ id: `p${i}`, label: `project-${i}`, detail: `C:/work/project-${i}` }))
  engine(on, { ...LIST, items, picked: [] })
  const ui = await $.ui.mount(pane('terminal', 20))
  expect((await ui.find({ key: `${ID}-list` }))?.props.overflowY).toBe('scroll')
  expect(await ui.find({ key: `${ID}-done` })).toBeDefined()
  await ui.unmount()
})

test('rows that wrap in a narrow dock count as more than one', async ($, on) => {
  const items = Array.from({ length: 8 }, (_, i) => ({ id: `p${i}`, label: `project-${i}`, detail: `C:/Users/someone/source/repos/project-${i}` }))
  engine(on, { ...LIST, items, picked: [] })
  // 8 rows of about 50 cells: whole at 70 columns in 20 rows, two rows each at 30 columns.
  const wide = await $.ui.mount(pane('terminal', 20))
  expect((await wide.find({ key: `${ID}-list` }))?.props.overflowY).toBeUndefined()
  await wide.unmount()
  const narrow = await $.ui.mount({ ...pane('terminal', 20), props: { ...pane('terminal', 20).props, bodyColumns: 30 } })
  expect((await narrow.find({ key: `${ID}-list` }))?.props.overflowY).toBe('scroll')
  await narrow.unmount()
})

test('no panel here: the call answers unavailable at once', async ($, on) => {
  const kit = engine(on, undefined, { columns: 120 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: false })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_2', question: 'Which?', items: ITEMS })
  // Text, as the engine wants of a registered tool: an object result is refused there (not by this kit).
  expect(answer.result).toBe('{"status":"unavailable","reason":"unasked below 144 columns (120 now)"}')
  expect(kit.isOpen()).toBe(false)
  expect(kit.stored()).toBeNull()
})

test('Done: the call opens, then waits on the pane, and answers the ticks in list order', async ($, on) => {
  const kit = engine(on, undefined, { answer: { picked: ['c', 'a'] } })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_4', question: 'Which?', note: 'Read only.', items: ITEMS })
  expect(answer.result).toBe('{"status":"done","picked":["a","c"]}')
  expect(kit.opens.map(o => o.wait)).toEqual([false, true])
  expect(kit.opens[0]?.list?.note).toBe('Read only.')
  expect(kit.stored()).toBeNull()
})

test('closed by the person: no value, so nothing picked', async ($, on) => {
  engine(on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_5', question: 'Which?', items: ITEMS })
  expect(answer.result).toBe('{"status":"closed"}')
})

test('a bad list is refused', async ($, on) => {
  engine(on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_3', question: 'Which?', items: [] })
  expect(JSON.stringify(answer)).toMatch(/non-empty list/)
})

// Typing: the same answers on every surface, read as the list in the chat reads them.

for (const surface of ['terminal', 'vscode'] as const) {
  test(`${surface}: every row shows its number, and the field takes the typing`, async ($, on) => {
    engine(on, LIST)
    const ui = await $.ui.mount(pane(surface))
    expect((await ui.find({ key: `${ID}-i0` }))?.text).toMatch(/^1 {2}\[x\] alpha/)
    expect((await ui.find({ key: `${ID}-i1` }))?.text).toMatch(/^2 {2}\[ \] beta/)
    expect((await ui.find({ key: `${ID}-type` }))?.props.autoFocus).toBe(true)
    await ui.unmount()
  })
}

test('typed row numbers set the ticks, + and - change them, ranges and all / none work; the field empties', async ($, on) => {
  const kit = engine(on, LIST)
  const ui = await $.ui.mount(pane('terminal'))
  const type = (text: string) => ui.input({ key: `${ID}-type`, text })

  await ui.input({ key: `${ID}-type`, text: '+2 -1', kind: 'change' })
  expect(kit.stored()?.typed).toBe('+2 -1')
  await type('+2 -1')
  expect(kit.stored()?.picked).toEqual(['b', 'c'])
  expect(kit.stored()?.typed).toBe('')
  await type('1, 3')
  expect(kit.stored()?.picked).toEqual(['a', 'c'])
  await type('2-3')
  expect(kit.stored()?.picked).toEqual(['b', 'c'])
  await type('3-1')
  expect(kit.stored()?.picked).toEqual(['a', 'b', 'c'])
  await type('none')
  expect(kit.stored()?.picked).toEqual([])
  await type(' ALL ')
  expect(kit.stored()?.picked).toEqual(['a', 'b', 'c'])
  expect(kit.closes).toEqual([])
  await ui.unmount()
})

test('a typed answer it cannot read keeps the ticks and the text, and says why', async ($, on) => {
  const kit = engine(on, LIST)
  const ui = await $.ui.mount(pane('terminal'))
  await ui.input({ key: `${ID}-type`, text: '1 9', kind: 'change' })
  await ui.input({ key: `${ID}-type`, text: '1 9' })
  expect(kit.stored()?.picked).toEqual(['a', 'c'])
  expect(kit.stored()?.typed).toBe('1 9')
  expect(kit.stored()?.hint).toBe('There is no row 9: the list has 3.')
  await ui.input({ key: `${ID}-type`, text: '1 +2' })
  expect(kit.stored()?.hint).toMatch(/^Type row numbers/)
  await ui.input({ key: `${ID}-type`, text: 'maybe' })
  expect(kit.stored()?.hint).toMatch(/^Type row numbers/)
  expect(kit.stored()?.picked).toEqual(['a', 'c'])
  await ui.unmount()
})

test('a terminal on the classic layout gets a line on clicks; fullscreen and VS Code do not', async ($, on) => {
  engine(on, LIST)
  const line = { type: 'Text', text: /arrow keys and Enter.*fullscreen layout: \/tui fullscreen/ } as const
  const classic = await $.ui.mount({ ...pane('terminal'), viewport: { columns: 100, rows: 40, isFullscreen: false } })
  expect(await classic.find(line)).toBeDefined()
  await classic.unmount()
  const fullscreen = await $.ui.mount({ ...pane('terminal'), viewport: { columns: 100, rows: 40, isFullscreen: true } })
  expect(await fullscreen.find(line)).toBeUndefined()
  await fullscreen.unmount()
  const vscode = await $.ui.mount(pane('vscode'))
  expect(await vscode.find(line)).toBeUndefined()
  await vscode.unmount()
})

test('the hint is drawn under the field', async ($, on) => {
  engine(on, { ...LIST, hint: 'There is no row 9: the list has 3.' })
  const ui = await $.ui.mount(pane('vscode'))
  expect(await ui.find({ type: 'Text', text: 'There is no row 9: the list has 3.' })).toBeDefined()
  await ui.unmount()
})

test('typing ok confirms with the ticks in list order', async ($, on) => {
  const kit = engine(on, { ...LIST, picked: ['c', 'a'] })
  const ui = await $.ui.mount(pane('terminal'))
  await ui.input({ key: `${ID}-type`, text: 'ok' })
  expect(kit.closes).toEqual([{ picked: ['a', 'c'] }])
  await ui.unmount()
})

// A terminal too narrow for a pane Claude opens: the command the person typed opens it, and the call fills it.

for (const command of ['scan-and-repair', 'scan-and-repair-advanced', 'library-update', 'show-company-plugins']) {
  test(`narrow terminal: typing /harness-toolkit:${command} opens the pane, and the call fills it and waits`, async ($, on) => {
    const kit = engine(on, undefined, { columns: 90, answer: { picked: ['c'] } })
    await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
    await kit.type($, `harness-toolkit:${command}`)
    expect(kit.isOpen()).toBe(true)
    expect(kit.stored()).toBeNull()
    const ui = await $.ui.mount(pane('terminal'))
    expect((await ui.find({ type: 'Text' }))?.text).toBe('The checklist opens here as soon as Claude has the list.')
    await ui.unmount()

    const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_6', title: 'Projects to scan', question: 'Which?', items: ITEMS })
    expect(answer.result).toBe('{"status":"done","picked":["c"]}')
    expect(kit.opens.map(({ wait, rows }) => ({ wait, rows }))).toEqual([{ wait: false, rows: 3 }, { wait: false, rows: 11 }, { wait: true, rows: 11 }])
    expect(kit.opens[2]?.title).toBe('Projects to scan')
  })
}

test('other commands open nothing, nor does one that was not typed in a terminal', async ($, on) => {
  const kit = engine(on, undefined, { columns: 90 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await kit.type($, 'compact')
  await kit.type($, 'harness-toolkit:scan-and-repair', 'sdk')
  expect(kit.opens).toEqual([])
})

test('a turn that ends without a list closes the pane; the end of a subagent does not', async ($, on) => {
  const kit = engine(on, undefined, { columns: 90 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await kit.type($, 'harness-toolkit:scan-and-repair')
  await kit.endTurn($, 'agent-1')
  expect(kit.isOpen()).toBe(true)
  await kit.endTurn($)
  expect(kit.isOpen()).toBe(false)
})

test('a command typed while a list waits leaves the list alone, and a second call gets no pane', async ($, on) => {
  const kit = engine(on, LIST, { columns: 200 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  kit.open()
  await kit.type($, 'harness-toolkit:scan-and-repair')
  expect(kit.stored()).toEqual(LIST)
  await kit.endTurn($)
  expect(kit.isOpen()).toBe(true)

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_8', question: 'Which?', items: ITEMS })
  expect(answer.result).toBe('{"status":"unavailable","reason":"another checklist is still open"}')
  expect(kit.stored()).toEqual(LIST)
})
