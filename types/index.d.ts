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

declare module 'claude-code' {
  interface PluginState {
    'harness-toolkit': { checklist: StateFamily<Checklist | null> }
  }
}
