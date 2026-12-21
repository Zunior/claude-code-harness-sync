import { update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Checklist, ChecklistItem } from '../types'

// A checklist the skills open for the person: which projects to scan, which may give practices to the library.
// One pane per call of the tool, its id starting with PREFIX; what it draws is kept in $.state.
const PREFIX = 'checklist-'
const TOOL = 'mcp__harness__checklist'
const CHECKLIST = { plugin: 'harness', key: 'checklist' } as const

type Answer = { status: 'done'; picked: string[] } | { status: 'closed' }

// A registered tool answers with text: the engine refuses an object as its result.
const reply = (answer: Answer | { status: 'unavailable'; reason: string }) => ({ result: JSON.stringify(answer) })

const DESCRIPTION =
  'Shows the person a checklist in a panel and waits for their answer: rows they tick or untick, All, None, ' +
  'Done and Cancel. Items marked picked start ticked. Answers with JSON text: {"status":"done","picked":[ids]} ' +
  'with the ids ticked in list order, {"status":"closed"} when the person closed the panel without Done, or ' +
  '{"status":"unavailable","reason":...} when no panel can be shown here (a run without a screen, a narrow ' +
  'terminal): then ask with one numbered list in the chat instead.'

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

// Whether the whole list, with the question above it and the buttons below, fits the rows the pane has. A list that
// fits is drawn as it is, the buttons right under its last row; only a longer one scrolls in a part of its own, which
// takes every row the rest leaves and so pushes the buttons to the pane's foot. One row is kept spare for a guess
// short of what the surface wraps; if the guess is still short, the pane scrolls as a whole and nothing is lost.
function fits(list: Checklist, columns: number, bodyRows: number | undefined): boolean {
  if (!bodyRows || bodyRows < 1) return false
  const items = list.items.reduce(
    (sum, it, i) => sum + rowsOf(`${i < 9 ? '9: ' : ''}[x] ${it.label}${it.detail ? `  ${it.detail}` : ''}`, columns - 1),
    0,
  )
  const head = rowsOf(list.question, columns) + (list.note ? rowsOf(list.note, columns) : 0)
  const foot = 1 + 1 + rowsOf(`All None [ ${list.confirm} ] Cancel`, columns)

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
    const rows = Math.min(list.items.length + (list.note ? 8 : 6), 30)
    const pane = { id, title, focus: true, closeOnEscape: true, holdToasts: true, rows } as const
    // First open without waiting: a pane left undrawn (a narrow terminal) would hold a waiting call until it is drawn.
    const opened = await $.ui.open(pane)
    if (!opened.isPlaced) {
      await $.ui.close({ id })

      return reply({ status: 'unavailable', reason: String(opened.reason) })
    }
    // Drawn: open the same id again with wait, which resolves at its close and doesn't count against the hook's time.
    const closed = await $.ui.open({ ...pane, wait: true })
    const value = closed.isPlaced ? (closed.value as { picked?: unknown } | undefined) : undefined
    if (!Array.isArray(value?.picked)) return reply({ status: 'closed' })

    return reply({ status: 'done', picked: inOrder(list, value.picked.map(String)) })
  }).catch(($, e, next) =>
    // A failed checklist must not leave the skill stuck: it asks with a list in the chat instead.
    reply({
      status: 'unavailable',
      reason: `the checklist panel failed (${next.error.kind}${next.error.message ? `: ${next.error.message}` : ''})`,
    }),
  )


  on('ui.render', { component: 'Pane' }, async ($, e, next) => {
    if (!e.requestId.startsWith(PREFIX)) return next(e)
    const { Box, Text, Button } = $.ui.resolve(e)
    const ref = { ...CHECKLIST, id: e.requestId }
    const { value: list } = await $.state.get(ref)
    if (!list) return <Text dimColor>This checklist is closed.</Text>
    const ticked = new Set(list.picked)
    const change = (fn: (picked: string[]) => string[]) =>
      update($, ref, v => (v ? { ...v, picked: fn(v.picked) } : v) as Checklist)
    const toggle = (itemId: string) =>
      change(picked => (picked.includes(itemId) ? picked.filter(x => x !== itemId) : [...picked, itemId]))
    const finish = async () => {
      const { value } = await $.state.get(ref)
      await $.ui.close({ id: e.requestId, value: { picked: value ? inOrder(value, value.picked) : [] } })
    }

    const scrolls = !fits(list, e.props.bodyColumns, e.props.scroll?.bodyRows)

    return (
      <Box flexDirection="column">
        <Text>{list.question}</Text>
        {list.note ? <Text weight="bold">{list.note}</Text> : ''}
        <Box key={`${e.requestId}-list`} flexDirection="column" marginTop={1} {...(scrolls ? { overflowY: 'scroll' } : {})}>
          {list.items.map((it, i) => (
            <Button
              key={`${e.requestId}-i${i}`}
              plain
              hotkey={i < 9 ? String(i + 1) : undefined}
              onPress={() => void toggle(it.id)}
            >
              {ticked.has(it.id) ? '[x] ' : '[ ] '}
              {it.label}
              {it.detail ? <Text dimColor>{`  ${it.detail}`}</Text> : ''}
            </Button>
          ))}
        </Box>
        <Text dimColor>{`${ticked.size} of ${list.items.length} ticked`}</Text>
        <Box flexDirection="row" gap={1} marginTop={1}>
          <Button key={`${e.requestId}-all`} hotkey="a" onPress={() => void change(() => list.items.map(it => it.id))}>
            All
          </Button>
          <Button key={`${e.requestId}-none`} hotkey="n" onPress={() => void change(() => [])}>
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
