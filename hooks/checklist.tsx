import { atom, read, update } from 'claude-code'
import type { Register, UiOpenResult } from 'claude-code'

import type { Checklist, ChecklistItem } from '../types'

// A checklist the skills open for the person: which projects to scan, which may give practices to the library.
// One pane per call of the tool, its id starting with PREFIX; what it draws is kept in $.state. The person ticks rows by
// pressing them or by typing row numbers in the pane's field, the answers the list in the chat takes, on every surface.
const PREFIX = 'checklist-'
const TOOL = 'mcp__harness__checklist'
const CHECKLIST = { plugin: 'harness', key: 'checklist' } as const
// The pane a narrow terminal left undrawn, offered in a row above the prompt until the person opens it.
const WAITING = atom({ plugin: 'harness', key: 'waiting' } as const, null)
const CHAT = 'the person chose to answer in the chat'
const PLACEHOLDER = '1 3 5, 2-4, +2 -3, all, none; ok to confirm'
// A terminal on the classic layout passes no clicks to a pane; the fullscreen layout does.
const NO_CLICKS = "Clicking a row needs Claude Code's fullscreen layout: run /tui fullscreen. Here, type the numbers."

type Answer = { status: 'done'; picked: string[] } | { status: 'closed' }

// A registered tool answers with text: the engine refuses an object as its result.
const reply = (answer: Answer | { status: 'unavailable'; reason: string }) => ({ result: JSON.stringify(answer) })

const DESCRIPTION =
  'Shows the person a checklist in a panel and waits for their answer: rows they tick or untick by pressing them or ' +
  'by typing row numbers in the panel, All, None, Done and Cancel. Items marked picked start ticked. In a terminal ' +
  'too narrow for it, a row above the prompt lets the person open it. Answers with JSON text: ' +
  '{"status":"done","picked":[ids]} with the ids ticked in list order, {"status":"closed"} when the person closed ' +
  'the panel without Done, or {"status":"unavailable","reason":...} when no panel can be shown here (a run without a ' +
  'screen) or the person chose to answer in the chat: then ask with one numbered list in the chat instead.'

const INPUT_SCHEMA = {
  type: 'object',
  properties: {
    title: { type: 'string', description: 'The panel title, a few words.' },
    question: { type: 'string', description: 'One or two sentences above the list: what a tick means.' },
    note: { type: 'string', description: 'One sentence drawn in bold under the question: the limit the person must not miss.' },
    items: {
      type: 'array',
      minItems: 1,
      maxItems: 300,
      items: {
        type: 'object',
        properties: {
          id: { type: 'string', description: 'Returned when ticked; unique in the list.' },
          label: { type: 'string', description: 'The short name on the row.' },
          detail: { type: 'string', description: 'Dim text after the label, such as a path.' },
          picked: { type: 'boolean', description: 'Ticked when the list opens.' },
        },
        required: ['id', 'label'],
      },
    },
    confirm: { type: 'string', description: 'The confirm button label; "Done" when left out.' },
  },
  required: ['question', 'items'],
}

function parse(e: Record<string, unknown>): Checklist | string {
  if (typeof e.question !== 'string' || !e.question.trim()) return 'question must be a non-empty string'
  if (!Array.isArray(e.items) || e.items.length === 0) return 'items must be a non-empty list'
  const items: ChecklistItem[] = []
  const picked: string[] = []
  const seen = new Set<string>()
  for (const raw of e.items as unknown[]) {
    const it = raw as Record<string, unknown>
    if (!it || typeof it.id !== 'string' || typeof it.label !== 'string') return 'each item needs a string id and label'
    if (seen.has(it.id)) return `item id "${it.id}" appears twice`
    seen.add(it.id)
    items.push(typeof it.detail === 'string' ? { id: it.id, label: it.label, detail: it.detail } : { id: it.id, label: it.label })
    if (it.picked === true) picked.push(it.id)
  }
  const confirm = typeof e.confirm === 'string' && e.confirm.trim() ? e.confirm : 'Done'
  const note = typeof e.note === 'string' && e.note.trim() ? e.note : undefined
  return { question: e.question, ...(note ? { note } : {}), items, picked, confirm }
}

// What the person typed in the pane's field, read as the list in the chat reads its answers: row numbers set the ticks
// ("1 3 5", "2-4"), + and - change them ("+2 -3"), "all" and "none", and "ok" confirms. Rows count from 1.
type Typed = { picked: string[] } | { confirm: true } | { error: string }

function readTyped(list: Checklist, text: string): Typed | undefined {
  const said = text.trim().toLowerCase()
  if (!said) return undefined
  if (said === 'ok' || said === 'done') return { confirm: true }
  if (said === 'all') return { picked: list.items.map(it => it.id) }
  if (said === 'none') return { picked: [] }
  const count = list.items.length
  const row = (n: string) => (Number(n) >= 1 && Number(n) <= count ? Number(n) - 1 : -1)
  const missing = (n: string) => ({ error: `There is no row ${n}: the list has ${count}.` })
  const words = said.split(/[\s,;]+/).filter(Boolean)
  if (words.every(w => /^[+-]\d+$/.test(w))) {
    const picked = new Set(list.picked)
    for (const w of words) {
      const item = list.items[row(w.slice(1))]
      if (!item) return missing(w.slice(1))
      if (w.startsWith('+')) picked.add(item.id)
      else picked.delete(item.id)
    }
    return { picked: inOrder(list, [...picked]) }
  }
  if (words.every(w => /^\d+(-\d+)?$/.test(w))) {
    const ids: string[] = []
    for (const w of words) {
      const [from = '', to = from] = w.split('-')
      const [i, j] = [row(from), row(to)]
      if (i < 0 || j < 0) return missing(i < 0 ? from : to)
      for (const item of list.items.slice(Math.min(i, j), Math.max(i, j) + 1)) ids.push(item.id)
    }
    return { picked: inOrder(list, ids) }
  }
  return { error: 'Type row numbers ("1 3 5" or "2-4"), "+2 -3" to change ticks, "all", "none", or "ok" to confirm.' }
}

// Rows a text takes when wrapped at `columns`: words fill a row, a word wider than the row is cut across rows.
function rowsOf(text: string, columns: number): number {
  const width = Math.max(columns, 1)
  let rows = 1
  let used = 0
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const need = used ? used + 1 + word.length : word.length
    if (need <= width) {
      used = need
      continue
    }
    if (used) rows += 1
    rows += Math.ceil(word.length / width) - 1
    used = word.length % width || width
  }

  return rows
}

// Whether the whole list, with the question above it and the field and buttons below, fits the rows the pane has. A
// list that fits is drawn as it is, the buttons right under its last row; only a longer one scrolls in a part of its
// own, which takes every row the rest leaves and so pushes the buttons to the pane's foot. One row is kept spare for a
// guess short of what the surface wraps; if the guess is still short, the pane scrolls as a whole and nothing is lost.
function fits(list: Checklist, columns: number, bodyRows: number | undefined, noClicks = false): boolean {
  if (!bodyRows || bodyRows < 1) return false
  const number = '9'.repeat(String(list.items.length).length)
  const items = list.items.reduce(
    (sum, it) => sum + rowsOf(`${number}  [x] ${it.label}${it.detail ? `  ${it.detail}` : ''}`, columns - 1),
    0,
  )
  const head = rowsOf(list.question, columns) + (list.note ? rowsOf(list.note, columns) : 0)
  const field = rowsOf(`Type: ${PLACEHOLDER} set ticks`, columns) + (list.hint ? rowsOf(list.hint, columns) : 0)
  const foot = 1 + (noClicks ? rowsOf(NO_CLICKS, columns) : 0) + field + 1 + rowsOf(`All None [ ${list.confirm} ] Cancel`, columns)

  return head + 1 + items + foot + 1 <= bodyRows
}

function paneId(toolUseId: string | undefined): string {
  const tail = (toolUseId ?? `${Date.now()}`).replace(/[^A-Za-z0-9_-]/g, '')
  return (PREFIX + tail).slice(0, 64)
}

function inOrder(list: Checklist, ids: readonly string[]): string[] {
  const set = new Set(ids)
  return list.items.filter(it => set.has(it.id)).map(it => it.id)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.tool.register({
      name: 'checklist',
      title: 'Checklist',
      description: DESCRIPTION,
      inputSchema: INPUT_SCHEMA,
      searchHint: 'checklist panel tick pick projects repositories select several',
      whenToUse: 'A skill asks the person to tick several items, some already ticked from an earlier answer.',
    })

    return next(e)
  })

  on('tool.run', { tool: TOOL }, async ($, e, next) => {
    const list = parse(e as unknown as Record<string, unknown>)
    if (typeof list === 'string') return { deny: `checklist: ${list}` }
    const id = paneId(e.tool_use_id)
    const title = typeof (e as { title?: unknown }).title === 'string' ? String((e as { title?: unknown }).title) : 'Checklist'
    await $.state.set({ ...CHECKLIST, id }, list)
    const rows = Math.min(list.items.length + (list.note ? 10 : 8), 32)
    const pane = { id, title, focus: true, closeOnEscape: true, holdToasts: true, rows } as const
    // First open without waiting, to learn whether it is drawn.
    const opened = await $.ui.open(pane)
    let closed: UiOpenResult
    if (opened.isPlaced) {
      // Drawn: open the same id again with wait, which resolves at its close and doesn't count against the hook's time.
      closed = await $.ui.open({ ...pane, wait: true })
    } else {
      // Undrawn: a pane Claude opens is placed only in a terminal of 144 columns or more. A row above the prompt offers
      // it, and the person's press opens it at any width; the wait ends at its close. Where no surface places panes at
      // all, the wait answers at once, undrawn.
      await update($, WAITING, () => ({ id, title, rows }))
      try {
        closed = await $.ui.open({ ...pane, wait: true })
      } finally {
        await update($, WAITING, w => (w?.id === id ? null : w))
      }
      if (!closed.isPlaced) {
        await $.ui.close({ id })

        return reply({ status: 'unavailable', reason: String(closed.reason) })
      }
    }
    const value = closed.isPlaced ? (closed.value as { picked?: unknown; chat?: unknown } | undefined) : undefined
    if (value?.chat === true) return reply({ status: 'unavailable', reason: CHAT })
    if (!Array.isArray(value?.picked)) return reply({ status: 'closed' })

    return reply({ status: 'done', picked: inOrder(list, value.picked.map(String)) })
  }).catch(($, e, next) =>
    // A failed checklist must not leave the skill stuck: it asks with a list in the chat instead.
    reply({
      status: 'unavailable',
      reason: `the checklist panel failed (${next.error.kind}${next.error.message ? `: ${next.error.message}` : ''})`,
    }),
  )

  // The row above the prompt while a checklist waits undrawn. A bare digit typed in an empty prompt presses a band
  // Button, so it works without a mouse; a press opens the pane at any width.
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const waiting = await read($, WAITING)
    if (!waiting || e.props.hasSurvey) return next(e)
    const { Box, Text, Button } = $.ui.resolve(e)
    const open = async () => {
      const shown = await $.ui.open({ id: waiting.id, title: waiting.title, focus: true, closeOnEscape: true, holdToasts: true, rows: waiting.rows })
      if (shown.isPlaced) await update($, WAITING, w => (w?.id === waiting.id ? null : w))
    }
    const chat = async () => {
      await update($, WAITING, w => (w?.id === waiting.id ? null : w))
      await $.ui.close({ id: waiting.id, value: { chat: true } })
    }

    return (
      <Box flexDirection="row" gap={1}>
        <Text>{`${waiting.title}: waiting for your answer.`}</Text>
        <Button key="checklist-open" plain hotkey="1" onPress={() => void open()}>
          Open the checklist
        </Button>
        <Button key="checklist-chat" plain hotkey="2" onPress={() => void chat()}>
          Answer in the chat
        </Button>
      </Box>
    )
  })

  on('ui.render', { component: 'Pane' }, async ($, e, next) => {
    if (!e.requestId.startsWith(PREFIX)) return next(e)
    const { Box, Text, Button, Input } = $.ui.resolve(e)
    const ref = { ...CHECKLIST, id: e.requestId }
    const { value: list } = await $.state.get(ref)
    if (!list) return <Text dimColor>This checklist is closed.</Text>
    const ticked = new Set(list.picked)
    const change = (fn: (v: Checklist) => Checklist) => update($, ref, v => (v ? fn(v) : v) as Checklist)
    const toggle = (itemId: string) =>
      change(v => ({ ...v, picked: v.picked.includes(itemId) ? v.picked.filter(x => x !== itemId) : [...v.picked, itemId] }))
    const finish = async () => {
      const { value } = await $.state.get(ref)
      await $.ui.close({ id: e.requestId, value: { picked: value ? inOrder(value, value.picked) : [] } })
    }
    const submit = async (text: string) => {
      const { value } = await $.state.get(ref)
      const typed = value ? readTyped(value, text) : undefined
      if (!typed) return
      if ('confirm' in typed) return finish()
      // An answer it can't read keeps the text in the field, to be put right; one it reads empties the field.
      if ('error' in typed) return void (await change(v => ({ ...v, hint: typed.error })))
      await change(v => ({ ...v, picked: typed.picked, typed: '', hint: '' }))
    }

    const noClicks = e.surface === 'terminal' && e.viewport?.isFullscreen === false
    const scrolls = !fits(list, e.props.bodyColumns, e.props.scroll?.bodyRows, noClicks)
    const width = String(list.items.length).length

    return (
      <Box flexDirection="column">
        <Text>{list.question}</Text>
        {list.note ? <Text weight="bold">{list.note}</Text> : ''}
        <Box key={`${e.requestId}-list`} flexDirection="column" marginTop={1} {...(scrolls ? { overflowY: 'scroll' } : {})}>
          {list.items.map((it, i) => (
            <Button key={`${e.requestId}-i${i}`} plain onPress={() => void toggle(it.id)}>
              {`${String(i + 1).padStart(width)}  ${ticked.has(it.id) ? '[x]' : '[ ]'} `}
              {it.label}
              {it.detail ? <Text dimColor>{`  ${it.detail}`}</Text> : ''}
            </Button>
          ))}
        </Box>
        <Text dimColor>{`${ticked.size} of ${list.items.length} ticked`}</Text>
        {noClicks ? <Text dimColor>{NO_CLICKS}</Text> : ''}
        <Input
          key={`${e.requestId}-type`}
          label="Type: "
          placeholder={PLACEHOLDER}
          submitLabel="set ticks"
          value={list.typed ?? ''}
          autoFocus
          onInput={text => void change(v => ({ ...v, typed: text }))}
          onSubmit={text => void submit(text)}
        />
        {list.hint ? <Text>{list.hint}</Text> : ''}
        <Box flexDirection="row" gap={1} marginTop={1}>
          <Button key={`${e.requestId}-all`} hotkey="a" onPress={() => void change(v => ({ ...v, picked: v.items.map(it => it.id) }))}>
            All
          </Button>
          <Button key={`${e.requestId}-none`} hotkey="n" onPress={() => void change(v => ({ ...v, picked: [] }))}>
            None
          </Button>
          <Button key={`${e.requestId}-done`} variant="primary" hotkey="d" onPress={() => void finish()}>
            {list.confirm}
          </Button>
          <Button key={`${e.requestId}-cancel`} role="dismiss" onPress={() => void $.ui.close({ id: e.requestId })}>
            Cancel
          </Button>
        </Box>
      </Box>
    )
  })
}
