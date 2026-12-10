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

function pane(surface: 'terminal' | 'vscode') {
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
      scroll: { offset: 0, bodyRows: 20 },
      view: {},
    },
  } as const
}

// The tests stand for the engine: they answer the module's state reads and writes, opens and closes.
function engine(on: Parameters<TestBody>[1], seed?: typeof LIST) {
  let stored: unknown = seed
  let version = seed ? 1 : 0
  const closes: unknown[] = []
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.register', (_, e) => ({ value: { tool: `mcp__harness__${e.name}` } }))
  on('state.get', () => ({ value: { value: stored, version } }))
  on('state.set', (_, e) => {
    stored = e.value
    version += 1

    return { value: { isSet: true, version } }
  })
  on('ui.close', (_, e) => {
    closes.push(e.value)

    return { value: undefined }
  })

  return { closes, stored: () => stored }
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

test('no panel here: the call answers unavailable at once', async ($, on) => {
  engine(on)
  on('ui.open', () => ({ value: { isPlaced: false, reason: 'no-surface' } }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: false })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_2', question: 'Which?', items: ITEMS })
  // Text, as the engine wants of a registered tool: an object result is refused there (not by this kit).
  expect(answer.result).toBe('{"status":"unavailable","reason":"no-surface"}')
})

test('Done: the call opens, then waits on the pane, and answers the ticks in list order', async ($, on) => {
  engine(on)
  const waits: boolean[] = []
  on('ui.open', (_, e) => {
    waits.push(e.wait === true)

    return { value: e.wait ? { isPlaced: true, origin: { kind: 'plugin' }, value: { picked: ['c', 'a'] } } : { isPlaced: true } }
  })
  await $.session.start({ cwd: '/', surface: 'vscode', isInteractive: true })

  const answer = await $.tool.call({ tool: TOOL, tool_use_id: 'toolu_4', question: 'Which?', items: ITEMS })
  expect(answer.result).toBe('{"status":"done","picked":["a","c"]}')
  expect(waits).toEqual([false, true])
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
