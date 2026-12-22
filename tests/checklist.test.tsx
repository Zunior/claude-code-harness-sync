import { expect, test } from 'claude-code/testing'
import type { TestBody } from 'claude-code/testing'

// The call waits for the person through `$.ui.open` with `wait`; here a `ui.open` hook answers for the engine, with the
// close the person's press would bring. The presses themselves are tested on the mounted pane.

const TOOL = 'mcp__harness__checklist'
const ID = 'checklist-toolu_1'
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
    plugin: 'harness',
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

// The row above the prompt, drawn while a checklist waits undrawn in a narrow terminal.
function band(hasSurvey = false) {
  return {
    plugin: 'harness',
    component: 'AbovePrompt',
    requestId: 'band',
    surface: 'terminal',
    props: { hasSurvey, isCollapsed: false, isWorking: true, maxRows: 10, bodyColumns: 80, scroll: { offset: 0, bodyRows: 10 }, view: {} },
  } as const
}

type Stored = typeof LIST & { note?: string; typed?: string; hint?: string }

// The tests stand for the engine: they answer the module's state reads and writes (each key and id kept apart: the
// checklists, and the one waiting above the prompt), opens and closes.
function engine(on: Parameters<TestBody>[1], seed?: Stored) {
  const store = new Map<string, { value: unknown; version: number }>()
  const at = (key: string, id?: string) => `${key}/${id ?? ''}`
  if (seed) store.set(at('checklist', ID), { value: seed, version: 1 })
  const closes: unknown[] = []
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.register', (_, e) => ({ value: { tool: `mcp__harness__${e.name}` } }))
  on('state.get', (_, e) => ({ value: store.get(at(e.key, e.id)) ?? { value: undefined, version: 0 } }))
  on('state.set', (_, e) => {
    const version = (store.get(at(e.key, e.id))?.version ?? 0) + 1
    store.set(at(e.key, e.id), { value: e.value, version })

    return { value: { isSet: true, version } }
  })
  on('ui.close', (_, e) => {
    closes.push(e.value)

    return { value: undefined }
  })

  return {
    closes,
    stored: (id = ID) => store.get(at('checklist', id))?.value as Stored | undefined,
    waiting: () => store.get(at('waiting'))?.value,
    wait: (value: unknown) => store.set(at('waiting'), { value, version: 1 }),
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
  engine(on)
  on('ui.open', () => ({ value: { isPlaced: false, reason: 'no-surface' } }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: false })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_2', question: 'Which?', items: ITEMS })
  // Text, as the engine wants of a registered tool: an object result is refused there (not by this kit).
  expect(answer.result).toBe('{"status":"unavailable","reason":"no-surface"}')
})

test('Done: the call opens, then waits on the pane, and answers the ticks in list order', async ($, on) => {
  const kit = engine(on)
  const waits: boolean[] = []
  on('ui.open', (_, e) => {
    waits.push(e.wait === true)

    return { value: e.wait ? { isPlaced: true, origin: { kind: 'plugin' }, value: { picked: ['c', 'a'] } } : { isPlaced: true } }
  })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_4', question: 'Which?', note: 'Read only.', items: ITEMS })
  expect(answer.result).toBe('{"status":"done","picked":["a","c"]}')
  expect(waits).toEqual([false, true])
  expect(kit.stored('checklist-toolu_4')?.note).toBe('Read only.')
  expect(kit.waiting()).toBeUndefined() // drawn at once: no row above the prompt
})

test('closed by the person: no value, so nothing picked', async ($, on) => {
  engine(on)
  on('ui.open', (_, e) => ({ value: e.wait ? { isPlaced: true, origin: { kind: 'person' } } : { isPlaced: true } }))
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
  const line = { type: 'Text', text: /fullscreen layout: run \/tui fullscreen/ } as const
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

// A terminal too narrow for a pane Claude opens: a row above the prompt offers it while the call waits.

test('narrow terminal: the call waits with the checklist offered above the prompt, then answers', async ($, on) => {
  const kit = engine(on)
  const offered: unknown[] = []
  on('ui.open', (_, e) => {
    if (!e.wait) return { value: { isPlaced: false, reason: 'opened unasked under 144 columns (100 now)' } }
    offered.push(kit.waiting())

    return { value: { isPlaced: true, origin: { kind: 'plugin' }, value: { picked: ['c'] } } }
  })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_6', title: 'Projects to scan', question: 'Which?', items: ITEMS })
  expect(answer.result).toBe('{"status":"done","picked":["c"]}')
  expect(offered).toEqual([{ id: 'checklist-toolu_6', title: 'Projects to scan', rows: 11 }])
  expect(kit.waiting()).toBeNull()
})

test('narrow terminal: the person chose the chat, so the call answers unavailable', async ($, on) => {
  const kit = engine(on)
  on('ui.open', (_, e) =>
    e.wait
      ? { value: { isPlaced: true, origin: { kind: 'plugin' }, value: { chat: true } } }
      : { value: { isPlaced: false, reason: 'opened unasked under 144 columns (100 now)' } },
  )
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_7', question: 'Which?', items: ITEMS })
  expect(answer.result).toBe('{"status":"unavailable","reason":"the person chose to answer in the chat"}')
  expect(kit.waiting()).toBeNull()
})

test('the row above the prompt: pressing Open opens the pane, and the row goes', async ($, on) => {
  const kit = engine(on)
  kit.wait({ id: ID, title: 'Projects to scan', rows: 11 })
  const opens: unknown[] = []
  on('ui.open', (_, e) => {
    opens.push({ id: e.id, wait: e.wait === true, rows: e.rows })

    return { value: { isPlaced: true } }
  })
  const ui = await $.ui.mount(band())
  expect((await ui.find({ type: 'Text', text: /waiting for your answer/ }))?.text).toBe('Projects to scan: waiting for your answer.')
  expect((await ui.find({ key: 'checklist-open' }))?.props.hotkey).toBe('1')
  await ui.press({ key: 'checklist-open' })

  expect(opens).toEqual([{ id: ID, wait: false, rows: 11 }])
  expect(kit.waiting()).toBeNull()
  await ui.unmount()
})

test('the row above the prompt: Answer in the chat closes the pane with that answer', async ($, on) => {
  const kit = engine(on)
  kit.wait({ id: ID, title: 'Projects to scan', rows: 11 })
  const ui = await $.ui.mount(band())
  await ui.press({ key: 'checklist-chat' })

  expect(kit.closes).toEqual([{ chat: true }])
  expect(kit.waiting()).toBeNull()
  await ui.unmount()
})

test('no row above the prompt when nothing waits, nor while a survey holds the band', async ($, on) => {
  const kit = engine(on)
  const idle = await $.ui.mount(band())
  expect(await idle.find({ key: 'checklist-open' })).toBeUndefined()
  await idle.unmount()
  kit.wait({ id: ID, title: 'Projects to scan', rows: 11 })
  const survey = await $.ui.mount(band(true))
  expect(await survey.find({ key: 'checklist-open' })).toBeUndefined()
  await survey.unmount()
})
