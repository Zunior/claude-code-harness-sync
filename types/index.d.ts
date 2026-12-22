export type ChecklistItem = { id: string; label: string; detail?: string }

/**
 * One open checklist: what the pane draws, and the ids ticked so far. `note` is drawn in bold under the question;
 * `typed` is the text in the pane's field, `hint` the line under it after an answer the pane couldn't read.
 */
export type Checklist = {
  question: string
  note?: string
  items: ChecklistItem[]
  picked: string[]
  confirm: string
  typed?: string
  hint?: string
}

/** A checklist pane a narrow terminal left undrawn, offered in a row above the prompt: its id, title and rows. */
export type ChecklistWaiting = { id: string; title: string; rows: number }

declare module 'claude-code' {
  interface PluginState {
    harness: { checklist: StateFamily<Checklist>; waiting: ChecklistWaiting | null }
  }
}
